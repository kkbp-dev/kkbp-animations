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
    "KKS": [
        {"source": "maker", "no": 0},                                    # Stand_D_00
        {"source": "maker", "no": 42},                                   # GSit_00: KK's maker no 32 (reordered)
        {"source": "studio", "group": 0, "category": 9},                 # 食べる: Height Blends, as in KK
        {"source": "studio", "group": 17, "category": 14, "no": 0},      # サンシャイン 男: a male category
        {"source": "studio", "group": 12, "category": 66},               # アクション1: both sexes in one category
        {"source": "studio", "group": 17, "category": 4, "no": 23},      # ツーショットキス: KKS's own Clips
        {"source": "studio_hand", "hand": "left", "no": 1},
        {"source": "studio_hand", "hand": "right", "no": 1},
        {"source": "story", "personality": None, "state": "Idle"},
        {"source": "story", "personality": None, "state": "Locomotion"},  # the walk-to-run Variants
        {"source": "story", "personality": None, "state": "Lesbian3"},   # both characters' heights (NSFW)
        {"source": "story", "personality": None, "state": "Masturbation10"},  # a story NSFW state of KKS's
        {"source": "story", "personality": 39},                          # a KKS personality's own Clips
        {"source": "studio_h", "list": "HAnime_00_04_142"},              # 正常位, as in KK
        {"source": "studio_h", "list": "HAnime_01_21_234"},              # a new insertion group: sex by group
        {"source": "studio_h", "list": "HAnime_71_26_279"},              # H EX: service by the position table
        {"source": "studio_h", "list": "HAnime_71_26_285"},              # H EX: one character, special
        {"source": "studio_h", "list": "HAnime_71_27_287"},              # H EX: a three-character set
        {"source": "studio_h", "list": "HAnime_01_24_269"},              # a three-character position, unnamed in the game
    ],
}
GAME_FOLDERS = {"KK": "Koikatsu", "KKS": "Koikatsu Sunshine", "SVS": "Summer Vacation Scramble"}


def selector(game: str):
    """A function telling whether an entry record is a Golden Clip's."""
    wanted = GOLDEN[game]

    def select(record: dict) -> bool:
        return any(all(record.get(k) == v for k, v in w.items()) for w in wanted)
    return select
