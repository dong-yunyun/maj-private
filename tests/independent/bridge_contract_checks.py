"""桥接协议层独立补盲（TC-005 / TC-010 / TC-016 / TC-018）。

为什么不复用既有资产：既有用例都从 `Match` / WS 往下看，会话层的「默认动作 + 重试」
会把桥接的字段语义掩盖掉。本文件**直接对 `engine-bridge` 的 JSONL stdio 下断言**，
只驱动引擎本身（4 个随机座位、choice_index=0），因此下面四件事都是原始可观察量：

  * `pong.commit_seq` 与 `pong.invariant_seq` 是否各自代表自己的量（评审观察 1）；
  * `invariant.seq == accepted + locked`（D-P2-02）在真实对局里是否成立；
  * 运行中 `view` 是否恰好 22 字段且不含 `invariant{}`（REQ-301）；
  * 终局 `view` 是否仍被 Python 侧契约 `validate_view` 接受（评审观察 2 / 契约单一来源）；
  * 无法映射的上行是否**不产 `invariant{}`、不推 `seq`、不改局面**（D-P2-04 / REQ-204）。

需要 `RIMJ_BRIDGE_BIN`（`scripts/test.ps1 -Suite functional` 已导出）。
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, HERE)

from _harness import case, run_all  # noqa: E402
from rimj.bridge.client import BridgeClient  # noqa: E402
from rimj.config import default_bridge_bin  # noqa: E402
from rimj.contracts.view_schema import VIEW_FIELDS, validate_view  # noqa: E402

SEED = 20261214
MAX_STEPS = 4000
PLAYERS = ["random", "random", "random", "random"]

CONTRACT = {
    "mid_view": None,
    "finished_view": None,
    "stats": None,
}


def _drive():
    """把一局打到 finished（或 MAX_STEPS 上界），过程中抓运行中视图与终局视图。

    结果缓存：四条用例共用同一次真实对局，避免重复启动引擎进程。
    """
    if CONTRACT["stats"] is not None:
        return CONTRACT["stats"]

    client = BridgeClient([default_bridge_bin()]).start()
    stats = {
        "accepted": 0,
        "locked": 0,
        "rejected": 0,
        "steps": 0,
        "choose_windows": 0,
        "multi_pending_windows": 0,
        "finished": False,
        "invariant_max_seq": 0,
        "invariant_failed": 0,
        "unmappable": None,
        "pong": None,
        "fingerprint": None,
    }
    try:
        ready = client.new_game(SEED, preset="majsoul", mode="four_player", players=PLAYERS)
        assert ready.get("t") == "ready", "new 未返回 ready: %r" % (ready,)
        nxt = {"kind": "await_wall", "window_id": 0, "pending": [False] * 4}
        round_index = 0
        unmappable_done = False

        while stats["steps"] < MAX_STEPS:
            kind = nxt.get("kind")
            if kind == "finished":
                stats["finished"] = True
                break
            if kind == "await_wall":
                response = client.wall(int(nxt.get("window_id") or 0), round_index, source="seed")
                round_index += 1
            elif kind == "choose":
                window_id = int(nxt.get("window_id") or 0)
                pending = [bool(item) for item in (nxt.get("pending") or [])]
                stats["choose_windows"] += 1
                if sum(1 for item in pending if item) > 1:
                    stats["multi_pending_windows"] += 1

                # 一次「无法映射的上行」探针：必须在桥接层被拒且不改变局面（D-P2-04）。
                if not unmappable_done:
                    seat = pending.index(True)
                    fp_before = client.fingerprint()
                    seq_before = client.ping().get("invariant_seq")
                    bad = client.submit(window_id, seat, choice_text="dahai 0z")
                    fp_after = client.fingerprint()
                    seq_after = client.ping().get("invariant_seq")
                    stats["unmappable"] = {
                        "payload": bad,
                        "fingerprint_equal": fp_before.get("digest") == fp_after.get("digest"),
                        "seq_before": seq_before,
                        "seq_after": seq_after,
                    }
                    unmappable_done = True

                response = None
                for seat, is_pending in enumerate(pending):
                    if not is_pending:
                        continue
                    options = client.options(seat)
                    wires = options.get("choices") or options.get("responses") or []
                    if not wires:
                        continue
                    response = client.submit(window_id, seat, choice_index=0)
                    break
                if response is None:
                    raise AssertionError(
                        "窗口 %d 的 pending=%r 无任何可提交座位" % (window_id, pending))
            else:
                raise AssertionError("未知 next.kind=%r" % (kind,))

            if response.get("t") == "error":
                raise AssertionError("桥接返回错误（第 %d 步）: %r" % (stats["steps"], response))

            status = response.get("status")
            if status == "accepted":
                stats["accepted"] += 1
            elif status == "locked":
                stats["locked"] += 1
            elif status == "rejected":
                stats["rejected"] += 1
            else:
                raise AssertionError("未知 status=%r" % (status,))

            invariant = response.get("invariant")
            if invariant:
                stats["invariant_max_seq"] = max(
                    stats["invariant_max_seq"], int(invariant.get("seq") or 0))
                if invariant.get("failed"):
                    stats["invariant_failed"] += 1

            stats["steps"] += 1
            nxt = response.get("next") or {}

            # 运行中抓一次视图（不取第 1 步，避免阶段仍处配牌）。
            if CONTRACT["mid_view"] is None and stats["steps"] == 60:
                view_response = client.view(0)
                CONTRACT["mid_view"] = view_response.get("view")

        if stats["finished"]:
            view_response = client.view(0)
            CONTRACT["finished_view"] = view_response.get("view")

        stats["pong"] = client.ping()
        stats["fingerprint"] = client.fingerprint()
        CONTRACT["stats"] = stats
        return stats
    finally:
        client.close()


@case("TC-005", "invariant.seq == accepted + locked（且 0 次断言失败）")
def tc005():
    stats = _drive()
    expected = stats["accepted"] + stats["locked"]
    observed = int(stats["invariant_max_seq"])
    assert observed == expected, (
        "invariant.seq 最大值=%d ≠ accepted+locked=%d（accepted=%d locked=%d rejected=%d）"
        % (observed, expected, stats["accepted"], stats["locked"], stats["rejected"]))
    assert stats["invariant_failed"] == 0, "出现 %d 次断言失败" % (stats["invariant_failed"],)
    return "accepted=%d locked=%d rejected=%d steps=%d seq=%d finished=%s" % (
        stats["accepted"], stats["locked"], stats["rejected"], stats["steps"],
        observed, stats["finished"])


@case("TC-010", "无法映射的上行 → ILLEGAL_ACTION(unmappable)，不产 invariant、不改局面")
def tc010():
    stats = _drive()
    probe = stats["unmappable"]
    assert probe is not None, "整局未取到可提交窗口，探针未执行"
    payload = probe["payload"]
    assert payload.get("t") == "error", "无法映射的上行未返回 error: %r" % (payload,)
    assert payload.get("code") == "ILLEGAL_ACTION", "code=%r（应为 ILLEGAL_ACTION）" % (
        payload.get("code"),)
    assert payload.get("reason") == "unmappable", "reason=%r" % (payload.get("reason"),)
    assert payload.get("fatal") is False, "fatal=%r（不得终止会话）" % (payload.get("fatal"),)
    assert probe["fingerprint_equal"] is True, "被拒的上行改变了局面（state digest 变化）"
    assert probe["seq_before"] == probe["seq_after"], (
        "被拒的上行推进了 invariant.seq: %r -> %r"
        % (probe["seq_before"], probe["seq_after"]))
    return "code=%s reason=%s fatal=False digest_equal=True seq=%r->%r" % (
        payload.get("code"), payload.get("reason"), probe["seq_before"], probe["seq_after"])


@case("TC-016", "运行中 view 恰好 22 字段，且不含 invariant{}")
def tc016():
    _drive()
    view = CONTRACT["mid_view"]
    assert isinstance(view, dict), "未取到运行中 view: %r" % (view,)
    actual = set(view)
    expected = set(VIEW_FIELDS)
    assert actual == expected, (
        "运行中 view 字段不一致: missing=%s extra=%s"
        % (sorted(expected - actual), sorted(actual - expected)))
    assert "invariant" not in view, "invariant{} 出现在下发视图里（红线）"
    blob = json.dumps(view, ensure_ascii=False)
    for forbidden in ("wall_order", "wall_tiles", "wall_sequence"):
        assert forbidden not in blob, "视图含牌山字段 %r（V2）" % (forbidden,)
    return "fields=%d schema_version=%r hand=%d" % (
        len(view), view.get("schema_version"), len(view.get("hand") or []))


@case("TC-018", "终局 view 仍被 Python 契约 validate_view 接受（单一来源）")
def tc018():
    stats = _drive()
    assert stats["finished"], "本局未打到 finished（steps=%d），无法取终局视图" % (stats["steps"],)
    view = CONTRACT["finished_view"]
    assert isinstance(view, dict), "未取到终局 view: %r" % (view,)
    extra = sorted(set(view) - set(VIEW_FIELDS))
    missing = sorted(set(VIEW_FIELDS) - set(view))
    # 契约单一来源：桥接产出的视图必须能通过 Python 侧同一份白名单校验。
    try:
        validate_view(view)  # 字段集合不是恰好 22 时抛 ViewSchemaError
    except Exception as error:
        raise AssertionError(
            "终局 view 未通过 Python validate_view：%s（extra=%r missing=%r；"
            "REQ-301 要求恰好 22 字段）" % (error, extra, missing))
    return "finished fields=%d schema_version=%r extra=%r missing=%r" % (
        len(view), view.get("schema_version"), extra, missing)


@case("TC-006", "pong.invariant_seq 与 pong.commit_seq 各自代表自己的量（字段语义）")
def tc006():
    stats = _drive()
    pong = stats["pong"] or {}
    assert pong.get("t") == "pong", "ping 未返回 pong: %r" % (pong,)
    assert "invariant_seq" in pong and "commit_seq" in pong, "pong 缺字段: %r" % (pong,)
    assert int(pong["invariant_seq"]) == stats["accepted"] + stats["locked"], (
        "pong.invariant_seq=%r ≠ accepted+locked=%d"
        % (pong.get("invariant_seq"), stats["accepted"] + stats["locked"]))
    # `commit_seq` 是「引擎实际应用并改变状态的已提交步数」（= accepted 次数，D-P2-02 的迁移集合
    # 去掉 locked 的窗口结算），与 invariant_seq 不是同一个量；两者只有在从未出现 locked 时才相等。
    if stats["locked"] > 0:
        assert int(pong["commit_seq"]) == stats["accepted"], (
            "pong.commit_seq=%r ≠ accepted=%d（locked=%d）：该字段被写成了 invariant_seq"
            % (pong.get("commit_seq"), stats["accepted"], stats["locked"]))
    return "pong=%r accepted=%d locked=%d" % (
        {"invariant_seq": pong.get("invariant_seq"), "commit_seq": pong.get("commit_seq")},
        stats["accepted"], stats["locked"])


def main():
    if not os.environ.get("RIMJ_BRIDGE_BIN") and default_bridge_bin() == "riichi-bridge":
        print("FAIL: RIMJ_BRIDGE_BIN 未设置（pwsh 必须先构建并导出桥接可执行文件）",
              file=sys.stderr)
        return 1
    print("[independent-bridge] bridge_bin=%s seed=%d" % (default_bridge_bin(), SEED))
    return run_all("independent-bridge")


if __name__ == "__main__":
    sys.exit(main())
