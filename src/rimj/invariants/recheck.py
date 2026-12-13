"""REQ-803 会话层 I1~I5 交叉校验（F-074 / design-p2 §12.5 R4~R6）。

职责边界（ESC-003，硬约束）：
  * **只读** 6 个公开聚合量，**只告警**，不写回、不写状态；
  * `mode="visible"`：I3 只统计**可见**牌（牌河 + 公开副露），不碰他家手牌；
  * 不参与放行裁决 —— 放行/中止只按桥接的 `failed` 执行；
  * 独立 `recheck_*` 命名空间，与 Rust 侧六项实现不共享任何符号。

命名空间是**闭合**的：模块级只允许 `RECHECK_ITEMS` / `RECHECK_MODE` / `RecheckReport` /
`recheck_i1..i5` / `recheck_all` / `__all__`（R2 断言），因此阈值一律内联在函数里。
"""

from dataclasses import dataclass

RECHECK_ITEMS = ("I1", "I2", "I3", "I4", "I5")
RECHECK_MODE = "visible"


@dataclass(frozen=True)
class RecheckReport:
    """一次可见版交叉校验的结果：只含结论，不含任何裁决动作。"""

    seq: int
    mode: str
    failed: object
    detail: str


def recheck_i1(obs):
    """I1 点数守恒：四家点数之和 == 起配总额（4 人 × 25000）。

    供托另计，不含在 `scores` 里，故此处只比对点数之和。
    """
    scores = obs["scores"]
    total = sum(scores)
    if total == 100000:
        return None
    return "scores_sum=%d expected=100000" % (total,)


def recheck_i2(obs):
    """I2 牌数：牌山剩余 + 门清 + 公开副露 + 牌河 不超过一副牌（136 张）。"""
    wall_remaining = obs["wall_remaining"]
    concealed_count = obs["concealed_count"]
    melds_public = obs["melds_public"]
    discards = obs["discards"]
    if wall_remaining < 0:
        return "wall_remaining=%d is negative" % (wall_remaining,)
    accounted = wall_remaining + concealed_count + 3 * len(melds_public) + len(discards)
    if accounted > 136:
        return "accounted=%d exceeds 136" % (accounted,)
    return None


def recheck_i3(obs):
    """I3（可见版）每种牌不超过 4 张：只统计牌河 + 公开副露。"""
    discards = obs["discards"]
    melds_public = obs["melds_public"]
    counts = {}
    for token in discards:
        counts[token] = counts.get(token, 0) + 1
    for meld in melds_public:
        for token in meld:
            counts[token] = counts.get(token, 0) + 1
    for token in sorted(counts):
        if counts[token] > 4:
            return "visible copies of %r = %d" % (token, counts[token])
    return None


def recheck_i4(obs):
    """I4 门清张数符合阶段：13 张常态，14 张仅在自己回合（action/draw）。"""
    concealed_count = obs["concealed_count"]
    phase = obs["phase"]
    if phase in ("action", "draw"):
        if 13 <= concealed_count <= 14:
            return None
        return "concealed_count=%d out of [13,14] in phase=%r" % (concealed_count, phase)
    if concealed_count == 13:
        return None
    return "concealed_count=%d expected 13 in phase=%r" % (concealed_count, phase)


def recheck_i5(obs):
    """I5 副露结构：每组公开副露为 3 张（吃/碰）或 4 张（杠），且不超过 4 组。"""
    melds_public = obs["melds_public"]
    if len(melds_public) > 4:
        return "meld count=%d exceeds 4" % (len(melds_public),)
    for index, meld in enumerate(melds_public):
        if len(meld) not in (3, 4):
            return "meld[%d] has %d tiles" % (index, len(meld))
    return None


def recheck_all(obs, seq):
    """跑 I1~I5，返回首个失败项；全过则 `failed=None`。只告警，不写回。"""
    checks = (
        ("I1", recheck_i1),
        ("I2", recheck_i2),
        ("I3", recheck_i3),
        ("I4", recheck_i4),
        ("I5", recheck_i5),
    )
    details = []
    first = None
    for item, check in checks:
        outcome = check(obs)
        if outcome is not None:
            if first is None:
                first = item
            details.append("%s: %s" % (item, outcome))
    return RecheckReport(seq=seq, mode=RECHECK_MODE, failed=first, detail="; ".join(details))
