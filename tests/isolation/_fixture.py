"""隔离测试共用夹具（不是测试文件：runner 只收集 `test_*.py`）。

**遮蔽断言的单一实现（F-059）**：`follow` 载荷里「他家手牌必须是占位牌、张数等于
`concealed_count`」这组断言原先在 4 个文件各写一遍，且遮蔽占位符存在 `MASK_TILE` 与
字面量 `"?"` 两套表示。现在统一收敛到 `assert_masked_opponents()`，占位符一律取
`rimj.view.masking.MASK_TILE`；改遮蔽符号只需改一处。
"""

from rimj.view.masking import MASK_TILE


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


def assert_masked_opponents(follow, expected_counts=None):
    """断言跟随视角中**每个**对手都遮蔽，且占位张数 == `concealed_count`。

    返回 `{seat: concealed_count}`，供调用方再做额外断言（如张数分布、座位集合）。
    `expected_counts` 给定时还要求张数映射逐项相等（`None` 表示「未知张数、不编造」）。
    """
    assert isinstance(follow, dict), "follow 载荷必须是 dict: %r" % (follow,)
    opponents = follow.get("opponents")
    assert isinstance(opponents, list) and opponents, (
        "follow 载荷缺 opponents（他家必须逐个给出遮蔽信息）: %r" % (follow,))
    counts = {}
    for opponent in opponents:
        assert isinstance(opponent, dict), "opponent 必须是 dict: %r" % (opponent,)
        seat = opponent.get("seat")
        assert opponent.get("masked") is True, "座位 %r 的手牌未标记遮蔽: %r" % (seat, opponent)
        assert "hand" not in opponent, "他家手牌字段不得下发（座位 %r）: %r" % (seat, opponent)
        count = opponent.get("concealed_count")
        counts[seat] = count
        expected_tiles = [MASK_TILE] * (count or 0)
        assert opponent.get("tiles") == expected_tiles, (
            "座位 %r 的占位张数与 concealed_count 不符: tiles=%r expected=%r"
            % (seat, opponent.get("tiles"), expected_tiles))
        for tile in opponent.get("tiles") or []:
            assert tile == MASK_TILE, (
                "遮蔽占位必须统一取 MASK_TILE=%r，实际出现 %r（座位 %r）"
                % (MASK_TILE, tile, seat))
    if expected_counts is not None:
        assert counts == dict(expected_counts), (
            "遮蔽张数必须沿用真实张数: 实际=%r 期望=%r" % (counts, dict(expected_counts)))
    return counts
