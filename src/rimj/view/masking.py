"""遮蔽占位（F-060 / FP-031）。

口径（U2）：他家手牌既不能下发真实牌面，也不能塌陷成 `null` 或空数组——
必须给出**明确的遮蔽标记**，前端据此渲染牌背。
"""

#: 单张牌的遮蔽占位（前端按牌背渲染）。
MASK_TILE = "?"


def placeholder():
    return MASK_TILE


def placeholders(n):
    """生成 n 张遮蔽占位；`n<0` 抛 ValueError（设计 IF-P31）。"""
    if not isinstance(n, int):
        raise ValueError("n must be int, got %r" % (type(n).__name__,))
    if n < 0:
        raise ValueError("n must be non-negative, got %d" % (n,))
    return [MASK_TILE] * n


def masked_player(seat, concealed_count=None):
    """一个他家座位的遮蔽表示。

    * `concealed_count` 已知 → 返回等长占位数组（牌背）；
    * 未知 → 显式 `concealed_count=None` + `masked=True`，**不编造张数**、不塌陷为 null 玩家。
    """
    return {
        "seat": seat,
        "masked": True,
        "concealed_count": concealed_count,
        "tiles": placeholders(concealed_count or 0),
    }
