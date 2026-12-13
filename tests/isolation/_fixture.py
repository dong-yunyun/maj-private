"""隔离测试共用夹具（不是测试文件：runner 只收集 `test_*.py`）。"""


def sample_view(seat=0):
    """一个合法的 PlayerViewV1（22 字段，足以覆盖前端/隔离断言）。"""
    return {
        "schema_version": 1,
        "seat": seat,
        "round_wind": "east",
        "seat_wind": "east",
        "round_no": 1,
        "honba": 0,
        "kyotaku": 0,
        "scores": [25000, 25000, 25000, 25000],
        "wall_remaining": 70,
        "hand": ["1m", "2m", "3m", "4m", "5m", "6m", "7m", "8m", "9m", "1p", "2p", "3p", "4p"],
        "drawn": "5p",
        "melds": [],
        "furiten": False,
        "riichi": False,
        "discards": ["1s"],
        "melds_public": [],
        "riichi_flags": [False, False, False, False],
        "ippatsu_flags": [False, False, False, False],
        "dora_indicators": ["5s"],
        "turn": 0,
        "phase": "action",
        "legal": ["dahai 5p"],
    }
