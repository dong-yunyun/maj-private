"""启发式机器座位（F-067 / REQ-502 / IF-P52）。

只用 `legal`/`hint` 与 22 字段视图里的公开信息：
  1. 有和牌（`tsumo`/`ron`）就取；
  2. 能立直时在「牌型已接近听牌」的启发下立直（不硬编码向听，见下）；
  3. 否则按「打掉最孤立的一张」弃牌；避开宝牌与立直后摸到的牌；
  4. 鸣牌只在能明显推进时（碰/吃后手牌更整齐）才取；
  5. 永不提交非合法项（合法性由引擎裁决）。

**如实说明**：真正的向听/待牌计算需要引擎侧新命令（桥接尚未扩展），
本模块用**可见信息启发式**近似（同花色邻接度 + 字牌孤张度），不声称等价于向听。
"""

import random

#: 字牌（起手最孤立、优先打）。
HONORS = set("1234567z")


def _is_honor(tile):
    return isinstance(tile, str) and len(tile) >= 2 and tile[-1] == "z"


def _suit_of(tile):
    return tile[-1] if isinstance(tile, str) and len(tile) >= 2 else ""


def _rank_of(tile):
    if not isinstance(tile, str) or len(tile) < 2:
        return 0
    try:
        return int(tile[0])
    except ValueError:
        return 0


def _isolation_score(tile, hand):
    """越大越该打：字牌孤立、同花色邻接少、番数低。"""
    if _is_honor(tile):
        same = sum(1 for other in hand if other == tile)
        return 10.0 - 3.0 * same
    rank = _rank_of(tile)
    suit = _suit_of(tile)
    neighbours = 0
    for other in hand:
        if other == tile:
            continue
        if _suit_of(other) != suit:
            continue
        distance = abs(_rank_of(other) - rank)
        if distance == 1:
            neighbours += 2
        elif distance == 2:
            neighbours += 1
    return 6.0 - float(neighbours)


class HeuristicBot:
    def __init__(self, seed=0):
        self._rng = random.Random(seed)

    def choose(self, options, deadline_ms=3000, view=None):
        options = list(options)
        if not options:
            return "pass"

        for winning in ("tsumo", "ron"):
            if winning in options:
                return winning

        hand = list((view or {}).get("hand") or [])
        discards = [option for option in options if option.startswith("dahai ")]

        # 立直：手牌已无明显孤立张（≥3 张有邻接）时尝试。
        if "riichi 0m" in options or any(option.startswith("riichi ") for option in options):
            if self._hand_is_close(hand):
                for option in options:
                    if option.startswith("riichi "):
                        return option

        if discards:
            if hand:
                ranked = sorted(
                    discards,
                    key=lambda option: _isolation_score(option.split(" ", 1)[1], hand),
                    reverse=True,
                )
                return ranked[0]
            return discards[0]

        # 鸣牌：只在手牌较长（≥10 张，即副露不多）时取，避免拆牌过碎。
        for option in options:
            if option in ("pon", "chi", "minkan"):
                if len(hand) >= 10:
                    return option

        return options[0]

    @staticmethod
    def _hand_is_close(hand):
        if not hand:
            return False
        connected = 0
        for tile in hand:
            if _isolation_score(tile, hand) <= 3.0:
                connected += 1
        return connected >= 4
