"""The Golden Clips of each Game: the fixed Source List entries the tests extract and compare
(D25, ADR 0005). Each selector matches an entry whose fields hold all of its values; an H entry brings
its whole H Position. One list for every tool."""

GOLDEN = {
    "KK": [
        {"source": "maker", "no": 0},                                    # Stand_D_00: streamed, dense, constant
        {"source": "studio", "group": 0, "category": 9},                 # 食べる: Height Blends
        {"source": "studio", "group": 0, "category": 14, "no": 0},       # 男: a male Clip
        {"source": "studio", "group": 8, "category": 42, "no": 0},       # バトル: a male cut-in
        {"source": "studio", "group": 11, "category": 10},               # サマー: both sexes in one category
        {"source": "studio_hand", "hand": "left", "no": 1},              # goo, on the left hand's bones
        {"source": "studio_hand", "hand": "right", "no": 1},
        {"source": "story", "personality": None, "state": "Idle"},
        {"source": "story", "personality": None, "state": "Locomotion"},  # the walk-to-run Variants
        {"source": "story", "personality": None, "state": "Lesbian3"},   # both characters' heights (NSFW)
        {"source": "story", "personality": 30},                          # a DLC personality's own Clips
        {"source": "studio_h", "list": "HAnime_00_04_142"},              # 正常位, with its male Partner list
        {"source": "studio_h", "list": "HAnime_00_02_111"},              # 前待機: four states named Idle
        {"source": "studio_h", "list": "HAnime_13_13_194"},              # a three-character position
        {"source": "studio_h", "list": "HAnime_00_01_100"},              # caress: one character
        {"source": "studio_h", "list": "HAnime_04_09_180"},              # lesbian: motion1 Variants
    ],
}
GAME_FOLDERS = {"KK": "Koikatsu", "KKS": "Koikatsu Sunshine", "SVS": "Summer Vacation Scramble"}


def selector(game: str):
    """A function telling whether an entry record is a Golden Clip's."""
    wanted = GOLDEN[game]

    def select(record: dict) -> bool:
        return any(all(record.get(k) == v for k, v in w.items()) for w in wanted)
    return select
