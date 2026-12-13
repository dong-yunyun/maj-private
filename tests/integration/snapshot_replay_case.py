"""快照恢复 + 复盘对账（REQ-902 / REQ-703 / F-037 验收）。

1. B 局：同 seed 跑到第 300 步 → `snapshot_to()` 落盘 → **关闭桥接进程**（模拟崩溃）→
   新进程 `restore{path,expect_digest}` → 摘要必须命中 → 继续打到终局。
2. A 局：同 seed 全跑到终局（不中断基线）→ 与 B 的最终点数逐项相等、`invariant_failures=0`。
3. 复盘：对 A 的 `events.jsonl` 取首/中/末三个跳转点，独立桥接进程 `replay{path,step}`
   重放到第 n 步，与 `settlement.replay_chain.steps[n]` 指纹逐一致；并验证 `main.make_replay_verifier`
   （即 `/replay/<seed>?step=n` 的后端）给出同样的结论。

记录目录由 pwsh 预建（沙箱下 Python 不能建目录），经 `RIMJ_RECORDS_DIR` 注入。
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))

from rimj.bots.random_bot import RandomBot  # noqa: E402
from rimj.bridge.client import BridgeClient  # noqa: E402
from rimj.config import Config, default_bridge_bin  # noqa: E402
from rimj.main import make_replay_verifier  # noqa: E402
from rimj.records.writer import RecordWriter  # noqa: E402
from rimj.session.match import FINISHED, Match, auto_choice  # noqa: E402

SEED = int(os.environ.get("RIMJ_E2E_SEED", "20261214"))
SNAPSHOT_AT = 300


def log(message):
    print(message, flush=True)


class ScriptedHuman:
    """确定性真人：默认动作走 `rimj.session.match.auto_choice`（单一实现）。"""

    def choose(self, seat, window_id, options, deadline):
        return auto_choice(options)


def make_config(records_root):
    return Config(
        port=0,
        seed=SEED,
        preset="majsoul",
        players=["human", "random", "random", "random"],
        records_dir=records_root,
        bridge_bin=default_bridge_bin(),
    )


def make_match(records_root):
    config = make_config(records_root)
    writer = RecordWriter(records_root, SEED, config.preset).open()
    bots = {seat: RandomBot(SEED + 17 * seat) for seat in (1, 2, 3)}
    match = Match(
        config,
        BridgeClient([config.bridge_bin]),
        bots,
        human_policy=ScriptedHuman(),
        writer=writer,
    )
    return config, match, writer


def main():
    records_root = os.environ.get("RIMJ_RECORDS_DIR")
    if not records_root:
        print("FAIL: RIMJ_RECORDS_DIR not set (pwsh must pre-create it)", file=sys.stderr)
        return 1

    # ---- B 局：快照 → 杀进程 → 恢复 → 打到终局 ----
    config, match_b, writer_b = make_match(records_root)
    match_b.start()
    while match_b.steps < SNAPSHOT_AT and match_b.state == "running":
        match_b.advance()
    snapshot_path, digest_before = match_b.snapshot_to()
    assert os.path.exists(snapshot_path), "snapshot.json 未落盘: %s" % (snapshot_path,)
    log("[snapshot] steps=%d digest=%s path=%s"
        % (match_b.steps, digest_before, snapshot_path))
    match_b.client.close()
    assert not match_b.client.alive(), "恢复前桥接进程必须已结束（模拟崩溃）"
    match_b.client = BridgeClient([config.bridge_bin]).start()
    digest_after = match_b.restore_from(snapshot_path, expect_digest=digest_before)
    assert digest_after == digest_before, "restore 摘要不符: %s != %s" % (digest_after, digest_before)
    log("[restore] before=%s after=%s equal=True" % (digest_before, digest_after))
    state_b = match_b.run_session()
    assert state_b == FINISHED, "恢复后续打未到终局: %r (%s/%s)" % (
        state_b, match_b.failure_code, match_b.failure_detail)
    assert match_b.invariant_failures == 0, "恢复路径出现不变量失败: %d" % (match_b.invariant_failures,)
    scores_b = list(match_b.final_scores or [])
    assert len(scores_b) == 4, "恢复路径 final_scores 异常: %r" % (scores_b,)
    writer_b.close()
    match_b.client.close()

    # ---- A 局：同 seed 不中断基线（会截断同目录记录，故放在最后）----
    _, match_a, writer_a = make_match(records_root)
    match_a.start()
    state_a = match_a.run_session()
    assert state_a == FINISHED, "基线未到终局: %r" % (state_a,)
    assert match_a.invariant_failures == 0, "基线出现不变量失败: %d" % (match_a.invariant_failures,)
    scores_a = list(match_a.final_scores or [])
    assert scores_a == scores_b, "恢复路径与不中断路径点数不一致: restored=%r baseline=%r" % (
        scores_b, scores_a)
    log("[restore] final_scores restored=%r baseline=%r equal=True invariant_failures=0"
        % (scores_b, scores_a))

    paths = writer_a.paths()
    with open(paths["events"], "r", encoding="utf-8") as handle:
        first_line = handle.readline()
    header = json.loads(first_line)
    assert "header" in header, "events.jsonl 首行必须是引擎 RecordLine::Header: %r" % (header,)
    log("[record] first_line=%s" % json.dumps(header, ensure_ascii=False)[:100])

    settlement = match_a.settlement or {}
    chain = settlement.get("replay_chain") or {}
    steps = list(chain.get("steps") or [])
    assert chain.get("algo") == "sha256-chain", "replay_chain.algo=%r" % (chain.get("algo"),)
    assert steps and chain.get("tip") == steps[-1]["digest"], "replay_chain.tip 不是最后一环"
    log("[record] replay_chain algo=%s steps=%d tip=%s…"
        % (chain["algo"], len(steps), chain["tip"][:16]))
    writer_a.close()

    # ---- 复盘对账：首 / 中 / 末 三个跳转点 ----
    picks = [1, max(1, len(steps) // 2), len(steps)]
    for step in picks:
        entry = steps[step - 1]
        expected = entry["state"]
        client = BridgeClient([config.bridge_bin])
        client.start()
        try:
            response = client.replay(paths["events"], step)
        finally:
            client.close()
        assert response.get("t") == "replay", "replay 失败: %r" % (response,)
        actual = response.get("digest")
        assert actual == expected, "第 %d 步状态指纹不一致: %s != %s" % (step, actual, expected)
        assert response.get("chain_digest") == entry["digest"], (
            "第 %d 步链环摘要不一致: %r != %r" % (step, response.get("chain_digest"), entry["digest"]))
        log("[replay] step=%d ok=True state=%s chain=%s"
            % (step, actual[:16], str(response.get("chain_digest"))[:16]))

    # 与 HTTP `/replay/<seed>?step=n` 后端同一函数（`make_replay_verifier`）。
    verifier = make_replay_verifier(config)
    for step in picks:
        ok, actual, expected = verifier(str(SEED), step)
        assert ok is True and actual == expected, "verifier(seed, %d) -> %r" % (step, (ok, actual, expected))
        log("[replay-http] seed=%s step=%d chain_ok=True" % (SEED, step))

    match_a.client.close()
    log("[snapshot-replay] RESULT: PASS")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as error:
        print("FAIL: %s" % (error,), file=sys.stderr)
        sys.exit(1)
    except Exception as error:
        print("FAIL (%s): %s" % (type(error).__name__, error), file=sys.stderr)
        sys.exit(1)
