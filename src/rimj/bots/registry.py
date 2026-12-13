"""机器座位注册表与接管策略（F-069 / IF-P51 / REQ-503）。

**接管范围（硬约束）**：只有机器座位可被接管；**真人座位不适用接管**。
真人掉线走 `Paused` + 300s 重连口径，绝不代打。
"""

from rimj.bots.external import BotCrashed, ExternalBot
from rimj.bots.heuristic_bot import HeuristicBot
from rimj.bots.random_bot import RandomBot

#: 允许被替换/接管的座位类型（真人不在其中，且永远不在）。
TAKEOVER_ALLOWED = frozenset({"random", "heuristic", "external"})

#: 真人座位的类型名。
HUMAN_KIND = "human"


def is_takeover_allowed(kind):
    """真人不适用接管：任何情况下都返回 False。"""
    return kind in TAKEOVER_ALLOWED


def make(kind, seat, seed=0, external_argv=None):
    """`kind` → 决策方实例。"""
    if kind == "random":
        return RandomBot(seed + seat)
    if kind == "heuristic":
        return HeuristicBot(seed + seat)
    if kind == "external":
        if not external_argv:
            raise ValueError("external seat requires external_argv")
        return ExternalBot(external_argv)
    if kind == HUMAN_KIND:
        return None
    raise ValueError("unknown bot kind %r" % (kind,))


def fallback_for(kind, seat, seed=0):
    """接管时使用的替代决策方（真人座位到此即抛错，不允许静默代打）。"""
    if not is_takeover_allowed(kind):
        raise ValueError("seat kind %r is not eligible for takeover" % (kind,))
    return RandomBot(seed + seat)


def takeover(match, seat, kind, seed=0):
    """把失效的机器座位换成随机决策方，返回替代实例。

    真人座位调用本函数会抛 `ValueError` —— 这是刻意的：真人掉线只能等重连。
    """
    replacement = fallback_for(kind, seat, seed)
    match.bots[seat] = replacement
    return replacement


__all__ = [
    "TAKEOVER_ALLOWED",
    "HUMAN_KIND",
    "BotCrashed",
    "is_takeover_allowed",
    "make",
    "fallback_for",
    "takeover",
]
