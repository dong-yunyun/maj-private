"""U5（澄清件 §2 定义）：界面提交非法动作被拒后**局面不变**，并回到当前可行动作集（REQ-604）。

判定方式（全部可证伪）：用假桥接**在每次 submit 被调用时快照 `commit_seq`/`invariant_seq`**，
于是可以证明「被拒的那一次提交没有推进局面」这件事本身——而不是只看最终状态：
* 第 1 次提交（非法 `dahai 9z`）→ 引擎回 `ILLEGAL_ACTION`；
* 第 2 次提交（W4 降级取首个合法项）发起**之前**的计数器必须仍是 (0, 0)；若实现把被拒提交
  当成有效迁移，这里会看到 (1, ·)，用例立即失败；
* 之后只有合法动作推进 `commit_seq == 1`、`invariant_seq == 1`。

真实引擎上的同一判据由 `tests/independent/bridge_contract_checks.py::TC-010`
（`fingerprint.digest` 前后相等 + `invariant.seq` 不变）覆盖，属 functional 槽。
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))

from rimj.config import Config  # noqa: E402
from rimj.session.match import RUNNING, Match, auto_choice  # noqa: E402


class CountingBridge:
    """假桥接：记录每次 submit 前的 `(commit_seq, invariant_seq)` 快照。"""

    OPTIONS = ["dahai 1m", "riichi 1m"]

    def __init__(self):
        self.match = None
        self.snapshots = []
        self.submitted = []
        self.receipts = []

    def options(self, seat):
        return {"t": "options", "window_id": 0,
                "choices": [{"index": i, "text": text, "label": ""}
                            for i, text in enumerate(self.OPTIONS)],
                "responses": []}

    def submit(self, window_id, seat, choice_text=None, choice_index=None):
        self.snapshots.append((self.match.commit_seq, self.match.invariant_seq))
        self.submitted.append(choice_text)
        assert self.receipts, "假桥接回执已用尽"
        return self.receipts.pop(0)


class ScriptedHuman:
    def choose(self, seat, window_id, options, deadline):
        return auto_choice(options)


def main():
    config = Config(port=0, seed=1, preset="majsoul",
                    players=["human", "random", "random", "random"],
                    records_dir=".", bridge_bin="unused")
    bridge = CountingBridge()
    match = Match(config, bridge, bots={}, human_policy=ScriptedHuman(), writer=None)
    bridge.match = match
    match.state = RUNNING
    match.window_id = 5

    bridge.receipts = [
        {"t": "error", "code": "ILLEGAL_ACTION",
         "detail": "unmappable choice_text=\"dahai 9z\"", "fatal": False},
        {"t": "step", "status": "accepted",
         "invariant": {"seq": 1, "failed": None},
         "next": {"kind": "choose", "window_id": 6,
                  "pending": [True, False, False, False]},
         "digest": "aa" * 32, "records": [], "chain": {"n": 1, "digest": "bb" * 32}},
    ]

    receipt = match._submit_with_guards(5, 0, "dahai 9z")
    assert receipt is not None, "W4 降级后应拿到合法回执: %r" % (receipt,)
    assert bridge.submitted == ["dahai 9z", "dahai 1m"], (
        "提交序列必须是「非法动作 → 首个合法项」，实际=%r" % (bridge.submitted,))
    assert match.retries == 1, "只允许重试 1 次: retries=%r" % (match.retries,)

    # 核心断言：被拒的那次提交没有改变局面（重试发起前计数器仍为 0）。
    assert bridge.snapshots[0] == (0, 0), "初始局面快照异常: %r" % (bridge.snapshots[0],)
    assert bridge.snapshots[1] == (0, 0), (
        "非法动作被拒后局面已推进（第二次提交前 commit_seq/invariant_seq=%r）："
        "REQ-604/U5 要求被拒后局面不变" % (bridge.snapshots[1],))
    # 只有合法动作推进局面。
    assert (match.commit_seq, match.invariant_seq) == (1, 1), (
        "合法动作后计数器应为 (1, 1)，实际=(%r, %r)"
        % (match.commit_seq, match.invariant_seq))
    assert match.state == RUNNING, "降级成功后不应终止会话: %r" % (match.state,)
    assert match.invariant_failures == 0, "被拒提交不得被当成不变量失败"
    return 0


if __name__ == "__main__":
    sys.exit(main())
