"""What each Game's animation data looks like, as data.

Game differences live here, not as checks of a Game's id in the code (CLAUDE.md). So do the names the
game gives as the only marker of something: the skeleton's root, the blend parameters, the Studio
List's column headers, the male Studio categories, the NSFW story states and maker poses
(docs/design/games.md, kk-spike.md). Only KK is filled in; KKS and SVS are known well enough to be
detected and refused until their phases.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Columns:
    """A Studio list's columns, found by their header text: (header, which occurrence) per field."""
    fields: tuple[tuple[str, str, int], ...]

    def find(self, header: list[str]) -> dict[str, int]:
        out = {}
        for name, text, nth in self.fields:
            hits = [i for i, h in enumerate(header) if h == text]
            if len(hits) <= nth:
                raise ValueError(f"the list's header {header} has no column {text!r} (#{nth + 1}) for {name}")
            out[name] = hits[nth]
        return out


@dataclass(frozen=True)
class CharacterData:
    """Where a Game keeps what the Reference Characters are made from (ADR 0003, 0008)."""
    cards: str = ""                       # the Built-in Cards' folder in the extension's cards/
    body_bundle: str = ""                 # the body skeletons, body prefabs and shape keys
    body_prefabs: tuple[tuple[str, str], ...] = ()   # sex -> body prefab
    body_mesh: str = ""
    head_skeleton: str = ""
    head_parent: str = ""                 # the body bone the head skeleton sits under, at identity
    face_mesh: str = ""
    shape_keys: str = ""                  # TextAsset in body_bundle
    shape_list_bundle: str = ""
    shape_categories: str = ""            # TextAsset in shape_list_bundle
    item_lists: str = ""                  # folder of the character item lists
    head_category: int = 0
    hair_categories: tuple[int, ...] = ()    # back, front, side, extension, in the card's order
    hair_parent: str = ""                 # the head bone the hair sits under
    clothes_categories: tuple[int, ...] = ()  # top, bottom, bra, shorts, gloves, pantyhose, socks, shoes
    # The card's outfit slots the Reference Characters wear: SFW assets are shown in the first, NSFW
    # ones in the second (D10).
    outfits: tuple[int, ...] = (0, 1)
    # A composite school top (its list item is a placeholder): its Kind to the lists of its three
    # sub-parts, which the card's subPartsId picks from.
    top_sub_parts: dict = field(default_factory=dict)
    # The nodes a clothes prefab keeps its half-off states under (the game's NUGE objects); the fully
    # worn state is under the `_a` node.
    alternate_state_nodes: str = ""


@dataclass(frozen=True)
class Game:
    id: str
    data_folder: str                  # the player's <Name>_Data folder, which marks an install
    asset_folder: str = "abdata"
    supported: bool = False

    # The body skeleton every Clip binds to, and the low-poly one whose extra paths Clips also bind.
    skeleton_bundle: str = ""
    skeleton_root: str = ""
    low_poly_root: str = ""

    # Blend parameters (kk-spike.md 6): the character's height, the other character's height, and the
    # parameters whose members are Variants, to their name in the contract's variant-parameter set.
    height_parameter: str = "height"
    other_height_parameter: str = "height1"
    variant_parameters: tuple[tuple[str, str], ...] = ()
    other_height_at: float = 0.5      # D5: the other character's height is fixed at M

    # The Studio List.
    studio_info: str = ""             # folder of the Studio List bundles
    anime_columns: Columns = Columns(())
    h_columns: Columns = Columns(())
    hand_columns: Columns = Columns(())
    group_columns: Columns = Columns(())
    category_columns: Columns = Columns(())
    # HandAnime_<hand>_<n>: the list's first number to the hand.
    hands: tuple[tuple[int, str], ...] = ()
    # Studio categories whose Clips are male, as (group, category); in `mixed` categories a Clip whose
    # name starts with one of `male_clip_prefixes` is male. Everything else in the Studio List is female.
    male_categories: frozenset = frozenset()
    mixed_categories: frozenset = frozenset()
    male_clip_prefixes: tuple[str, ...] = ()
    # The H groups (HAnime lists): group number to the contract's h-group (the position's kind), the characters in one of its
    # H Positions, and how its lists make positions: "shared", the characters' lists have the position's
    # number (female and male service and insertion); "consecutive", each character's list has a number
    # of its own, the position's lists numbered one after another (kk-spike.md 6).
    # A list's sex is its HAnime rows' Clip bundle folder: `h_sex_folders`.
    h_groups: tuple[tuple[int, str, int, str], ...] = ()
    h_sex_folders: tuple[tuple[str, str], ...] = ()
    h_lists: str = ""                 # folder of the H scene's lists (AnimationInfo_*)

    # The maker's poses: the list bundle, the list's name, and its columns by position (no header).
    maker_list: str = ""
    maker_list_name: str = ""
    maker_columns: tuple[tuple[str, int], ...] = ()
    maker_nsfw_states: frozenset = frozenset()   # the maker's poses that are NSFW, by state (ADR 0024)

    # Story mode (kk-spike.md 5).
    story_animators: str = ""          # folder of action/animator/NN bundles
    story_personalities: str = ""      # folder of the personality lists
    story_actions: str = ""            # the bundle holding the action list
    story_actions_list: str = ""
    story_action_columns: Columns = Columns(())
    story_shared_bundle: str = ""      # the bundle whose controllers are the shared ones
    story_controllers: tuple[tuple[str, str], ...] = ()   # shared controller name to its Clips' sex
    story_nsfw_states: frozenset = frozenset()

    characters: CharacterData = CharacterData()


KK_ANIME = Columns((("no", "管理番号", 0), ("group", "大きい項目", 0), ("category", "中間項目", 0),
                    ("name", "表示名", 0), ("bundle", "バンドルパス", 0), ("controller", "ファイル名", 0),
                    ("state", "クリップ名", 0)))

KK = Game(
    id="KK",
    data_folder="Koikatu_Data",
    supported=True,
    skeleton_bundle="chara/oo_base.unity3d",
    skeleton_root="p_cf_body_bone",
    low_poly_root="p_cf_body_bone_low",
    # motion1: the second girl's motion pattern in the lesbian positions.
    variant_parameters=(("motion", "motion"), ("motion1", "motion"), ("Speed", "speed")),
    studio_info="studio/info",
    anime_columns=KK_ANIME,
    h_columns=Columns((("no", "管理番号", 0), ("group", "大きい項目", 0), ("category", "中間項目", 0),
                       ("name", "表示名", 0), ("bundle", "バンドルパス", 0), ("controller", "ファイル名", 0),
                       ("position_bundle", "バンドルパス", 1), ("position_controller", "ファイル名", 1),
                       ("state", "クリップ名", 0))),
    hand_columns=Columns((("no", "管理番号", 0), ("name", "表示名", 0), ("bundle", "バンドルパス", 0),
                          ("controller", "ファイル名", 0), ("state", "クリップ名", 0))),
    group_columns=Columns((("no", "グループ番号", 0), ("name", "名称", 0))),
    category_columns=Columns((("no", "カテゴリー番号", 0), ("name", "名称", 0))),
    hands=((0, "left"), (1, "right")),
    male_categories=frozenset({(0, 14)} | {(8, c) for c in range(42, 60)}),
    mixed_categories=frozenset({(11, 10)}),
    male_clip_prefixes=("m_",),
    h_groups=((1, "caress", 1, "shared"), (2, "service", 2, "shared"), (3, "service", 2, "shared"),
              (4, "insertion", 2, "shared"), (5, "insertion", 2, "shared"), (6, "special", 1, "shared"),
              (9, "lesbian", 2, "consecutive"), (13, "multiple_girls", 3, "consecutive"),
              (16, "darkness", 3, "consecutive")),
    h_sex_folders=(("h/anim/female/", "female"), ("h/anim/male/", "male")),
    h_lists="h/list",
    maker_list="custom/customscenelist.unity3d",
    maker_list_name="cus_pose",
    maker_columns=(("no", 0), ("bundle", 1), ("controller", 2), ("name", 3), ("state", 4)),
    # The H poses Ｈ１ to Ｈ５: the game lists them with the others, but they are sexual poses (ADR 0024).
    maker_nsfw_states=frozenset({"Pose_H_00", "Pose_H_01", "Pose_H_02", "Pose_H_03", "Pose_H_04"}),
    story_animators="action/animator",
    story_personalities="action/list/chara",
    story_actions="action/actioncontrol/00.unity3d",
    story_actions_list="actiontime_00",
    story_action_columns=Columns((("id", "ID", 0), ("label", "ラベル", 0), ("state", "モーション", 0))),
    story_shared_bundle="action/animator/00.unity3d",
    story_controllers=(("base", "female"), ("player", "male")),
    # The lesbian states, and the solo states whose Clips Studio's Special H Positions also play
    # (ADR 0024). Lesbian3 and Lesbian3_sub blend by both characters' heights (kk-spike.md 5);
    # tests/game checks every state that does is listed here, and that every state listed is in the game.
    story_nsfw_states=frozenset({"Lesbian", "Lesbian_sub", "Lesbian2", "Lesbian2_sub", "Lesbian3", "Lesbian3_sub",
                                 "Masturbation", "Masturbation2", "Masturbation3", "Masturbation4",
                                 "Shower", "Toilet"}),
    characters=CharacterData(
        cards="KK",
        body_bundle="chara/oo_base.unity3d",
        body_prefabs=(("female", "p_cf_body_00"), ("male", "p_cm_body_00")),
        body_mesh="o_body_a",
        head_skeleton="p_cf_head_bone",
        head_parent="cf_s_head",
        face_mesh="cf_O_face",
        shape_keys="cf_anmShapeBody",
        shape_list_bundle="list/customshape.unity3d",
        shape_categories="cf_custombody",
        item_lists="list/characustom",
        head_category=100,
        hair_categories=(101, 102, 103, 104),
        hair_parent="cf_J_FaceUp_ty",
        clothes_categories=(105, 106, 107, 108, 109, 110, 111, 112),
        top_sub_parts={1: (200, 201, 202), 2: (210, 211, 212)},
        alternate_state_nodes=r"^n_[a-z]+_[b-z]$",
    ),
)

KKS = Game(id="KKS", data_folder="KoikatsuSunshine_Data")
SVS = Game(id="SVS", data_folder="SamabakeScramble_Data")

GAMES = (KK, KKS, SVS)


class NotAGameFolder(ValueError):
    pass


class UnsupportedGame(ValueError):
    pass


@dataclass(frozen=True)
class Install:
    game: Game
    root: Path

    @property
    def assets(self) -> Path:
        return self.root / self.game.asset_folder

    def asset(self, relative: str) -> Path:
        """A file under the asset folder, from a path with forward slashes as the game's lists give it."""
        return self.assets.joinpath(*relative.split("/"))

    def relative(self, path: Path) -> str:
        """A path in the install as a Manifest source names it: relative, with forward slashes."""
        return Path(path).resolve().relative_to(self.root.resolve()).as_posix()

    def asset_relative(self, path: Path) -> str:
        """A path relative to the asset folder, as the game's lists name bundles."""
        return Path(path).resolve().relative_to(self.assets.resolve()).as_posix()


def detect(folder, *, require_supported: bool = True) -> Install:
    """The Game installed in `folder`, which may also be its asset folder (abdata)."""
    folder = Path(folder).expanduser()
    candidates = [folder, folder.parent] if folder.name.lower() == "abdata" else [folder]
    for root in candidates:
        for game in GAMES:
            if (root / game.data_folder).is_dir() and (root / game.asset_folder).is_dir():
                if require_supported and not game.supported:
                    raise UnsupportedGame(f"{root} holds {game.id}, which the Extractor doesn't support yet")
                return Install(game, root)
    raise NotAGameFolder(f"{folder} isn't the folder of a KK, KKS or SVS install: it should hold "
                         f"{' or '.join(g.data_folder for g in GAMES)} and abdata")
