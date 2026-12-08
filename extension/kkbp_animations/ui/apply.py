"""Apply's interface (D15): "Apply to Selected Character" in the Asset Browser's context menu and as a
button in its sidebar, and a "KKBP" asset shelf in the 3D View whose assets apply on a click and in its
context menu. Blender's own pose library shelf keeps blending and flipping Poses (D19); its context
menu can't take more entries, hence a shelf of our own.
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from types import SimpleNamespace

import bpy

from .. import kkbp
from ..apply.blender import apply as applying
from ..jobs import driver
from . import operators
from .session import session

REPEAT = "kkbp_animations_repeat"   # the sidebar's Repeat, remembered for the session


@contextmanager
def asset_action(asset):
    """The action an asset representation stands for: the file's own, or appended from its library for as
    long as Apply needs it, with the Height Blend members it brings, and removed afterwards."""
    if asset.local_id is not None:
        yield asset.local_id
        return
    before = set(bpy.data.actions)
    with bpy.data.libraries.load(asset.full_library_path, link=False) as (_, dst):
        dst.actions = [asset.name]
    appended = [a for a in bpy.data.actions if a not in before]
    try:
        found = dst.actions[0] if dst.actions and dst.actions[0] is not None else None
        if found is None:
            raise applying.ApplyError(f"{asset.name} couldn't be read from {asset.full_library_path}")
        yield found
    finally:
        for a in appended:   # the asset and its members: Apply made the character's action anew
            bpy.data.actions.remove(a)


class KKBP_ANIMATIONS_OT_apply(bpy.types.Operator):
    """Put this Pose or Animation on the selected KKBP characters, fitted to each one's height"""
    bl_idname = "kkbp_animations.apply"
    bl_label = "Apply to Selected Character"
    bl_options = {"REGISTER", "UNDO"}

    repeat: bpy.props.BoolProperty(name="Repeat", default=False,
                                   description="Make a looping Animation cycle beyond its frame range")

    @classmethod
    def poll(cls, context):
        asset = getattr(context, "asset", None)
        if asset is None or asset.id_type != "ACTION":
            cls.poll_message_set("Select a Pose or Animation asset")
            return False
        problem = kkbp.problem()   # D23: without KKBP, or with one too old, Apply says why
        if problem:
            cls.poll_message_set(problem)
            return False
        return True

    def invoke(self, context, event):
        if operators.stand_in(context.asset):
            return self._build_first(context)
        return self.execute(context)

    def execute(self, context):
        if operators.stand_in(context.asset):   # no events to wait with: the Build is queued, nothing applied
            item = self._queue(context)
            if item is None:
                return {"CANCELLED"}
            self.report({"INFO"}, f"Building {context.asset.name}: apply it again once it is built")
            return {"FINISHED"}
        try:
            chars = applying.characters(context)
            with asset_action(context.asset) as action:
                done = [applying.apply(context.scene, ch, action, repeat=self.repeat) for ch in chars]
        except (applying.ApplyError, kkbp.KKBPError) as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        self._said(done)
        return {"FINISHED"}

    def _said(self, done):
        for d in done:
            how = "estimated, no card" if d.estimated else "from the card"
            extra = f"; {d.note}" if d.note else ""
            self.report({"INFO"}, f"{d.action.name}: height {d.height:.2f} ({how}){extra}")

    # --- a Stand-in: build it, then apply it ---

    def _queue(self, context):
        """The Build of the clicked Stand-in: one already queued by this Blender for Apply, or a new one."""
        found = operators.asset_key(context, context.asset)
        if found is None:
            self.report({"ERROR"}, f"{context.asset.name} isn't built, and isn't in the libraries of the output "
                                   f"folder in the KKBP Animations panel: pick that folder, or run Set Up")
            return None
        kind, key = found
        s = session()
        s.watch(operators.builds_folder(context))
        for item in s.queue:
            if item.apply and item.kind == kind and item.keys == [key]:
                return item
        item = operators.queue_build(context, kind, keys=[key], apply=True)
        if item is None:
            self.report({"ERROR"}, "Run Set Up first")
        return item

    def _build_first(self, context):
        try:
            self._characters = [ch.key for ch in applying.characters(context)]
        except (applying.ApplyError, kkbp.KKBPError) as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        item = self._queue(context)
        if item is None:
            return {"CANCELLED"}
        self._item, self._folder = item.id, session().folder
        self._asset = SimpleNamespace(local_id=None, name=context.asset.name,
                                      full_library_path=context.asset.full_library_path)
        self._area = context.area
        self._started = time.time()
        self._timer = context.window_manager.event_timer_add(0.25, window=context.window)
        context.window_manager.modal_handler_add(self)
        self._header(f"Building {self._asset.name}…")
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type == "ESC" and event.value == "PRESS":
            driver.cancel(self._folder, self._item)
            self._end(context)
            self.report({"INFO"}, f"Cancelled building {self._asset.name}")
            return {"CANCELLED"}
        if event.type != "TIMER" or event.timer is not self._timer:
            return {"PASS_THROUGH"}
        outcome = driver.result(self._folder, self._item)
        if outcome is None:
            self._header(self._progress())
            return {"PASS_THROUGH"}
        self._end(context)
        if outcome.get("status") != "done":
            why = outcome.get("message") or outcome.get("status")
            self.report({"ERROR"}, f"{self._asset.name} wasn't built: {why}")
            return {"CANCELLED"}
        refresh_libraries(context)
        try:
            api = kkbp.api()
            chars = [api.Character(k) for k in self._characters]
            with asset_action(self._asset) as action:
                done = [applying.apply(context.scene, ch, action, repeat=self.repeat) for ch in chars]
        except (applying.ApplyError, kkbp.KKBPError) as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        self._said(done)
        return {"FINISHED"}

    def _progress(self) -> str:
        s = session()
        waited = f"{time.time() - self._started:.0f} s"
        state = s.state if s.folder == self._folder else driver.State.load(self._folder)
        if state is not None and state.item == self._item and state.status == "running":
            current = state.current()
            what = "importing the Reference Characters" if current and current.id == "stage" else "building"
            return f"Building {self._asset.name}: {what}, {waited}. Esc to cancel"
        return f"Building {self._asset.name}: waiting for the work before it, {waited}. Esc to cancel"

    def _header(self, text):
        try:
            if self._area is not None:
                self._area.header_text_set(text)
        except ReferenceError:   # the area was closed
            self._area = None

    def _end(self, context):
        context.window_manager.event_timer_remove(self._timer)
        self._header(None)


def refresh_libraries(context):
    """Has Blender read the asset libraries again, so the built asset replaces its Stand-in on screen."""
    done = False
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            space = area.spaces.active
            if area.type == "FILE_BROWSER" and getattr(space, "browse_mode", None) == "ASSETS":
                with context.temp_override(window=window, area=area):
                    try:
                        bpy.ops.asset.library_refresh()
                        done = True
                    except RuntimeError:
                        pass
    if not done:
        try:
            bpy.ops.asset.library_refresh()
        except RuntimeError:
            pass


def _menu(self, context):
    asset = getattr(context, "asset", None)
    if asset is None or asset.id_type != "ACTION":
        return
    layout = self.layout
    layout.separator()
    layout.operator(KKBP_ANIMATIONS_OT_apply.bl_idname).repeat = getattr(context.window_manager, REPEAT, False)


class ASSETBROWSER_PT_kkbp_animations_apply(bpy.types.Panel):
    bl_space_type = "FILE_BROWSER"
    bl_region_type = "TOOL_PROPS"
    bl_label = "KKBP Apply"

    @classmethod
    def poll(cls, context):
        space = context.space_data
        asset = getattr(context, "asset", None)
        return getattr(space, "browse_mode", None) == "ASSETS" and asset is not None and asset.id_type == "ACTION"

    def draw(self, context):
        layout = self.layout
        problem = kkbp.problem()
        if problem:
            layout.label(text=problem, icon="ERROR")
        layout.prop(context.window_manager, REPEAT)
        op = layout.operator(KKBP_ANIMATIONS_OT_apply.bl_idname)
        op.repeat = getattr(context.window_manager, REPEAT)


class VIEW3D_AST_kkbp_animations(bpy.types.AssetShelf):
    """The library's Poses and Animations, shown while a KKBP character is active."""
    bl_space_type = "VIEW_3D"
    bl_activate_operator = KKBP_ANIMATIONS_OT_apply.bl_idname
    bl_default_preview_size = 96
    filter_action = True

    @classmethod
    def poll(cls, context):
        if context.mode not in {"OBJECT", "POSE"}:
            return False
        try:
            return kkbp.api().Character.of(context.active_object) is not None
        except kkbp.KKBPError:
            return False

    @classmethod
    def asset_poll(cls, asset):
        return asset.id_type == "ACTION"

    @classmethod
    def draw_context_menu(cls, context, asset, layout):
        layout.operator(KKBP_ANIMATIONS_OT_apply.bl_idname).repeat = False
        layout.operator(KKBP_ANIMATIONS_OT_apply.bl_idname, text="Apply with Repeat").repeat = True


CLASSES = (KKBP_ANIMATIONS_OT_apply, ASSETBROWSER_PT_kkbp_animations_apply, VIEW3D_AST_kkbp_animations)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    setattr(bpy.types.WindowManager, REPEAT, bpy.props.BoolProperty(
        name="Repeat", default=False, description="Make a looping Animation cycle beyond its frame range"))
    bpy.types.ASSETBROWSER_MT_context_menu.append(_menu)


def unregister():
    bpy.types.ASSETBROWSER_MT_context_menu.remove(_menu)
    delattr(bpy.types.WindowManager, REPEAT)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
