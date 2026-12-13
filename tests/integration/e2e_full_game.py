"""端到端功能用例（批次 3 主交付）：1 真人（脚本模拟）+ 3 机器打完一整局。

断言：
  1. 对局到达 `Finished`；
  2. 结算点数守恒（四家总和 + 未分配供托 = 起始 100000）；
  3. 记录目录三件齐全（meta.json / events.jsonl / settlement.json）；
  4. `invariant_failures == 0`；
  5. 断线重连：300s 内重连 → 视图与断线前一致 → 仍能打到终局；
  6. 伪造令牌 / 过期窗口号被正确拒绝。

记录目录默认落 TMP（仓库当前只读），可由 `RIMJ_RECORDS_DIR` 覆盖。
桥接可执行文件由 `RIMJ_BRIDGE_BIN` 指定。
"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "src"))

from rimj.bots.random_bot import RandomBot  # noqa: E402
from rimj.bridge.client import BridgeClient  # noqa: E402
from rimj.config import Config, default_bridge_bin  # noqa: E402
from rimj.contracts.errors import RimjError  # noqa: E402
from rimj.records.writer import RecordWriter  # noqa: E402
from rimj.session.match import FINISHED, Match  # noqa: E402

SEED = int(os.environ.get("RIMJ_E2E_SEED", "20261214"))
START_TOTAL = 100000


class ScriptedHuman:
    """脚本化真人：首个请求**故意超时一次**（验证到点自动动作不中断会话），其后立即应答。"""

    def __init__(self):
        self.calls = 0

    def choose(self, seat, window_id, options, deadline):
        self.calls += 1
        if self.calls == 1 and options:
            raise TimeoutError("scripted human timeout (case: human-timeout)")
        for preferred in ("tsumo", "ron", "pass"):
            if preferred in options:
                return preferred
        for option in options:
            if option.startswith("dahai "):
                return option
        return options[0] if options else "pass"


def make_match(records_dir, seed=SEED):
    config = Config(
        port=0,
        seed=seed,
        preset="majsoul",
        players=["human", "random", "random", "random"],
        records_dir=records_dir,
        bridge_bin=default_bridge_bin(),
    )
    writer = RecordWriter(records_dir, seed, config.preset).open()
    bots = {seat: RandomBot(seed + 17 * seat) for seat in (1, 2, 3)}
    match = Match(config, BridgeClient([config.bridge_bin]), bots, human_policy=ScriptedHuman(), writer=writer)
    return match, writer


def check_conservation(scores):
    total = sum(scores)
    leftover = START_TOTAL - total
    if leftover < 0 or leftover % 1000 != 0:
        raise AssertionError(
            "点数不守恒: scores=%r total=%d leftover=%d（未分配供托必须是整千）" % (scores, total, leftover)
        )
    return leftover // 1000


def run_full_game(records_dir):
    match, writer = make_match(records_dir)
    match.start()
    state = match.run_to_end()
    try:
        writer.close()
    except Exception:
        pass
    finally:
        match.client.close()

    assert state == FINISHED, "对局未到达 Finished: state=%s failure=%s/%s" % (
        state,
        match.failure_code,
        match.failure_detail,
    )
    assert match.invariant_failures == 0, "不变量失败 %d 次: %s/%s" % (
        match.invariant_failures,
        match.failure_code,
        match.failure_detail,
    )
    scores = match.final_scores or []
    assert len(scores) == 4, "final_scores 异常: %r" % (scores,)
    sticks = check_conservation(scores)

    paths = writer.paths()
    for key in ("events", "meta", "settlement"):
        assert os.path.exists(paths[key]), "记录缺失 %s: %s" % (key, paths[key])
    with open(paths["events"], "r", encoding="utf-8") as handle:
        event_lines = sum(1 for _ in handle)
    assert event_lines > 0, "events.jsonl 为空"

    print("[e2e] seed=%d state=%s steps=%d commit_seq=%d invariant_seq=%d invariant_failures=%d"
          % (SEED, state, match.steps, match.commit_seq, match.invariant_seq, match.invariant_failures))
    print("[e2e] human_timeouts=%d retries=%d" % (match.timeouts, match.retries))
    print("[e2e] final_scores=%r sum=%d unallocated_sticks=%d" % (scores, sum(scores), sticks))
    print("[e2e] records=%s" % (paths["directory"],))
    print("[e2e] events_lines=%d" % (event_lines,))
    with open(paths["settlement"], "r", encoding="utf-8") as handle:
        settlement = json.load(handle)
    print("[e2e] settlement=%s" % (json.dumps(
        {key: settlement.get(key) for key in ("seed", "preset", "steps", "invariant_failures", "final_scores")},
        ensure_ascii=False,
    ),))
    return match


def run_reconnect_case():
    records_dir = os.environ.get("RIMJ_RECORDS_DIR") or tempfile.mkdtemp(prefix="rimj-reconnect-")
    match, writer = make_match(records_dir, seed=SEED + 1)
    match.start()
    for _ in range(40):
        if match.advance() in (FINISHED, "failed"):
            break

    before = match.fingerprint()
    token = match.token_for(0)
    match.disconnect(0)
    result = match.reconnect(0, token)
    after = match.fingerprint()
    assert result["ok"] is True, "300s 内重连应成功: %r" % (result,)
    assert before == after, "重连后视图与断线前不一致: %s != %s" % (before, after)
    try:
        match.reconnect(0, "forged-token")
    except RimjError as error:
        assert error.code == "TOKEN_INVALID", "伪造令牌应得 TOKEN_INVALID，实得 %s" % (error.code,)
    else:
        raise AssertionError("伪造令牌未被拒绝")

    state = match.run_to_end()
    try:
        writer.close()
    except Exception:
        pass
    finally:
        match.client.close()
    assert state == FINISHED, "重连后未打到终局: %s" % (state,)
    print("[reconnect] ok=True before=%s after=%s state=%s token_reject=TOKEN_INVALID"
          % (before[:16], after[:16], state))


def run_stale_window_case():
    records_dir = os.environ.get("RIMJ_RECORDS_DIR") or tempfile.mkdtemp(prefix="rimj-stale-")
    match, writer = make_match(records_dir, seed=SEED + 2)
    match.start()
    for _ in range(5):
        match.advance()
    try:
        # 窗口号 +999 必然不匹配 → STALE_WINDOW，且局面不变。
        response = match.client.submit(match.window_id + 999, 0, choice_text="dahai 1m")
        code = response.get("code")
        assert code == "STALE_WINDOW", "过期窗口号应得 STALE_WINDOW，实得 %r" % (code,)
    finally:
        try:
            writer.close()
        except Exception:
            pass
        match.client.close()
    print("[stale-window] code=STALE_WINDOW ok")


def main():
    records_dir = os.environ.get("RIMJ_RECORDS_DIR") or tempfile.mkdtemp(prefix="rimj-records-")
    bridge_bin = default_bridge_bin()
    print("[e2e] bridge_bin=%s" % (bridge_bin,))
    if not os.path.exists(bridge_bin):
        print("[e2e] FAIL: bridge binary not found: %s" % (bridge_bin,), file=sys.stderr)
        return 1

    run_full_game(records_dir)
    run_reconnect_case()
    run_stale_window_case()
    print("[e2e] RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
