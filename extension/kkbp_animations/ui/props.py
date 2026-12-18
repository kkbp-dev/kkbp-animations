"""The extension's preferences, kept with Blender's own (D21): the game and output folders, the NSFW option
and the tag languages Set Up uses, and the library and catalogs the N-panel's Build Catalogs builds."""

from __future__ import annotations

import functools

import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty

from ..builder.names import LANGUAGES, NameTables
from ..builder.plan import leaf_choices

KINDS = [
    ("pose", "Poses", "Build catalogs of the Pose Library: one frame of every Clip, the middle one"),
    ("animation", "Animations", "Build catalogs of the Animation Library: every Clip, frame for frame"),
]
# KKBP's languages besides English, which every library has (D13). Blender's two Portuguese share a table.
LANGUAGE_NAMES = {"de_DE": "German", "es": "Spanish", "fr_FR": "French", "id_ID": "Indonesian", "ja_JP": "Japanese",
                  "pt_BR": "Portuguese", "ru_RU": "Russian", "th_TH": "Thai", "zh_HANS": "Chinese (Simplified)"}
TAG_LANGUAGES = [(code, name, f"Tag words in {name} too, besides English") for code, name in LANGUAGE_NAMES.items()]


def interface_language() -> set[str]:
    """Blender's interface language, as a tag language, when it is one of KKBP's (D13's default)."""
    try:
        code = bpy.context.preferences.view.language
    except AttributeError:
        return set()
    table = LANGUAGES.get(code)
    return {table} if table in LANGUAGE_NAMES else set()


@functools.cache
def leaf_items(game: str = "KK") -> list[tuple[str, str, str, bool]]:
    """(leaf, its name, a description, NSFW) for every catalog leaf of the Game's libraries (D12, D21). The
    preference holding the ticked leaves is made from KK's, which every Game's Name Tables have the same of."""
    out = []
    choices = leaf_choices(NameTables.load(game))
    for leaf, nsfw in choices:
        parts = leaf.removesuffix(".blend").split("/")
        whole = " and its sub-catalogs" if any(other.startswith(leaf.removesuffix(".blend") + "/")
                                               for other, _ in choices) else ""
        out.append((leaf, parts[-1], f"Build the {parts[0]} catalog {' › '.join(parts[1:])}{whole}", nsfw))
    return out


def _game_changed(self, context):
    from .session import session

    session().detect(self.game_folder)


class KKBPAnimationsPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__.rpartition(".")[0]

    game_folder: StringProperty(name="Game Folder", subtype="DIR_PATH", update=_game_changed,
                                description="The folder of your KK install, the one that holds Koikatu_Data and abdata")
    output_folder: StringProperty(
        name="Output Folder", subtype="DIR_PATH",
        description="Where the libraries (in KKBP Animations, one asset library for every Game) and their Clip "
                    "Bundles go")
    kind: EnumProperty(name="Library", items=KINDS, default="pose",
                       description="The library whose catalogs Build Catalogs builds")
    nsfw: BoolProperty(name="NSFW", default=False,
                       description="Include the H animations and story mode's NSFW states. They go in their own "
                                   "NSFW catalogs, and take longer and more disk")
    leave_out: BoolProperty(name="Leave Out What Other Games Have", default=True,
                            description="Leave out the assets another Game's library in the same asset library "
                                        "already has, such as KK's poses that KKS has too. Set Up again after "
                                        "setting up the other Game")

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "game_folder")
        layout.prop(self, "output_folder")
        from .panel import draw_problems
        draw_problems(layout)


CLASSES = (KKBPAnimationsPreferences,)


def preferences(context=None) -> KKBPAnimationsPreferences:
    context = context or bpy.context
    return context.preferences.addons[KKBPAnimationsPreferences.bl_idname].preferences


def register():
    # The tag languages' default is the interface language, so it is filled in at registration.
    KKBPAnimationsPreferences.__annotations__["languages"] = EnumProperty(
        name="Tag Languages", items=TAG_LANGUAGES, options={"ENUM_FLAG"}, default=interface_language(),
        description="Languages the assets' tags are written in besides English, so the Asset Browser's search "
                    "finds them in yours")
    # The catalog leaves Build Catalogs builds whole (D21): none by default, since Apply and Build Poses
    # build what is wanted.
    items = leaf_items()
    KKBPAnimationsPreferences.__annotations__["leaves"] = EnumProperty(
        name="Catalogs", items=[(i, n, d) for i, n, d, _ in items], options={"ENUM_FLAG"},
        default=set(), description="The catalogs to build whole")
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
