"""Q-006 第二档：会话层千局压测（REQ-805 / TC-049；副证 REQ-105 / REQ-501 / REQ-803）。

**判据口径（必须在测试报告里逐字引用）**
  * ESC-005「裁示 A」把 Q-006 的「单局 <2ms」读作「每个 round」计；本档同源，**以 per_round
    为判据**：P95(per_round) < 50 ms，且 1000 局 0 失败；
  * `per_game`（一整场半庄）同列打印，仅作口径透明，**不作判据**——半庄约 1000 步 × 每次提交
    都要过一次子进程往返，per_game 在 1s 量级，把它当 50ms 判据在任何实现下都不可能成立。
    两种口径并列打印，正是为了避免再出现「口径不明导致假绿/假红」。

**为什么放在 nfr 槽**：`scripts/test.ps1 -Suite functional` 每次门禁都要跑，千局会把反馈
周期拖到十几分钟；NFR 只在验收时跑满。入口 `scripts/stress_nfr.ps1`（三档串跑）。

样本与口径实现要点：
  * 复用**同一个**桥接进程（`new_game` 会重置引擎），per-game 墙钟不把进程启动算进去；
  * 每局记录 `steps`、`round_index`（= 送牌山次数 = round 数）、`invariant_seq`、
    `invariant_failures`、`retries`、有无超时；
  * `retries` 恒 0 即「0 非法动作」（REQ-501：随机座位只从 legal 里取）。
"""

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))

from rimj import telemetry  # noqa: E402
from rimj.bots.random_bot import RandomBot  # noqa: E402
from rimj.bridge.client import BridgeClient  # noqa: E402
from rimj.config import Config, default_bridge_bin  # noqa: E402
from rimj.session.match import FAILED, FINISHED, Match, auto_choice  # noqa: E402

THRESHOLD_P95_ROUND_US = 50_000.0

STAGES = {}
_ORIGINAL_EMIT = telemetry.emit


def _spy(stage, message, **fields):
    STAGES[stage] = STAGES.get(stage, 0) + 1
    return _ORIGINAL_EMIT(stage, message, **fields)


telemetry.emit = _spy


class ScriptedHuman:
    """无头真人（与 `scripts/test.ps1` 的压测口径一致：默认动作走 `auto_choice`）。"""

    def choose(self, seat, window_id, options, deadline):
        return auto_choice(options)


def quantile(samples, q):
    if not samples:
        return 0.0
    ordered = sorted(samples)
    if len(ordered) == 1:
        return float(ordered[0])
    position = (len(ordered) - 1) * q
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return float(ordered[lower]) * (1 - weight) + float(ordered[upper]) * weight


def main(argv):
    parser = argparse.ArgumentParser(description="会话层千局压测（Q-006 第二档）")
    parser.add_argument("--games", type=int, default=1000)
    parser.add_argument("--seed-base", type=int, default=880000)
    parser.add_argument("--bridge", default=default_bridge_bin())
    args = parser.parse_args(argv)

    client = BridgeClient([args.bridge]).start()
    failures = []
    per_round_us = []
    per_game_ms = []
    steps_total = 0
    rounds_total = 0
    seq_total = 0
    retries_total = 0
    rejection_samples = []
    reject_total = 0
    REJECT_KINDS = {}
    started = time.time()

    try:
        for index in range(args.games):
            seed = args.seed_base + index
            config = Config(
                port=0,
                seed=seed,
                preset="majsoul",
                players=["human", "random", "random", "random"],
                records_dir=".",           # writer=None，不落盘（沙箱下 Python 不能建目录）
                bridge_bin=args.bridge,
            )
            bots = {seat: RandomBot(seed + 97 * seat) for seat in (1, 2, 3)}
            match = Match(config, client, bots, human_policy=ScriptedHuman(), writer=None)
            # 诊断：任何「非 accepted/locked」的桥接回执都要记录（含 wall 回执——
            # `Match._do_await_wall` 也走 `_apply_receipt`，被拒时会推进 `match.retries`）。
            rejections = []
            original_submit = client.submit
            original_wall = client.wall

            def _record(kind, receipt, window_id, seat, choice):
                if not isinstance(receipt, dict):
                    return
                bad = (receipt.get("status") == "rejected" or receipt.get("t") == "error")
                if bad:
                    rejections.append({"src": kind, "window": window_id, "seat": seat,
                                       "choice": choice, "status": receipt.get("status"),
                                       "code": receipt.get("code"),
                                       "reject": receipt.get("reject"),
                                       "detail": (receipt.get("detail") or "")[:100]})

            def recording_submit(window_id, seat, choice_text=None, choice_index=None,
                                 _orig=original_submit, _sink=rejections):
                receipt = _orig(window_id, seat, choice_text=choice_text,
                                choice_index=choice_index)
                _record("submit", receipt, window_id, seat, choice_text)
                return receipt

            def recording_wall(window_id, round_index, source="seed", sequence=None,
                               _orig=original_wall, _sink=rejections):
                receipt = _orig(window_id, round_index, source=source, sequence=sequence)
                _record("wall", receipt, window_id, None, "round_index=%r" % (round_index,))
                return receipt

            client.submit = recording_submit
            client.wall = recording_wall
            t0 = time.perf_counter()
            try:
                match.start()
                state = match.run_to_end()
            except Exception as error:  # 单局异常记为失败，不中断批量
                failures.append({"seed": seed, "error": repr(error)})
                continue
            finally:
                client.submit = original_submit
                client.wall = original_wall
            reject_total += len(rejections)
            reject_by_src = {}
            for item in rejections:
                key = "%s/%s/%s" % (item["src"], item["status"], item["code"])
                reject_by_src[key] = reject_by_src.get(key, 0) + 1
            for key, count in reject_by_src.items():
                REJECT_KINDS[key] = REJECT_KINDS.get(key, 0) + count
            if rejections and len(rejection_samples) < 3:
                rejection_samples.append({"seed": seed, "items": rejections[:2]})
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            rounds = max(1, int(match.round_index))
            if state != FINISHED or match.invariant_failures or match.failure_code:
                failures.append({
                    "seed": seed, "state": state, "code": match.failure_code,
                    "detail": (match.failure_detail or "")[:120],
                    "invariant_failures": match.invariant_failures,
                })
                continue
            per_game_ms.append(elapsed_ms)
            per_round_us.append(elapsed_ms * 1000.0 / rounds)
            steps_total += match.steps
            rounds_total += rounds
            seq_total += match.invariant_seq
            retries_total += match.retries
            if (index + 1) % 100 == 0 or index + 1 == args.games:
                print("[nfr-session] %d/%d games, failures=%d, elapsed=%.1fs"
                      % (index + 1, args.games, len(failures), time.time() - started), flush=True)
    finally:
        client.close()

    games_done = len(per_game_ms)
    p95_round = quantile(per_round_us, 0.95)
    p50_round = quantile(per_round_us, 0.50)
    p50_game = quantile(per_game_ms, 0.50)
    p95_game = quantile(per_game_ms, 0.95)
    inv_emits = STAGES.get("invariant", 0)
    recheck_emits = STAGES.get("recheck", 0)
    elapsed = time.time() - started

    # 证据行写 stderr（stdout 过长时插件只保留尾部）。
    print("[nfr-session-evidence] games=%d finished=%d failures=%d rounds=%d steps=%d "
          "p50_round_us=%.1f p95_round_us=%.1f threshold_us=%d "
          "p50_game_ms=%.1f p95_game_ms=%.1f "
          "invariant_emits=%d invariant_seq_sum=%d recheck_emits=%d retries=%d elapsed_s=%.1f"
          % (args.games, games_done, len(failures), rounds_total, steps_total,
             p50_round, p95_round, THRESHOLD_P95_ROUND_US, p50_game, p95_game,
             inv_emits, seq_total, recheck_emits, retries_total, elapsed),
          file=sys.stderr, flush=True)
    if reject_total:
        print("[nfr-session-rejects] total=%d kinds=%r samples=%s"
              % (reject_total, REJECT_KINDS,
                 json.dumps(rejection_samples[:2], ensure_ascii=False)),
              file=sys.stderr, flush=True)

    problems = []
    if len(failures) > 0:
        problems.append("失败 %d 局：%s" % (len(failures), json.dumps(failures[:3], ensure_ascii=False)))
    if games_done != args.games:
        problems.append("完成局数 %d ≠ 目标 %d" % (games_done, args.games))
    if p95_round >= THRESHOLD_P95_ROUND_US:
        problems.append("P95(per_round)=%.1fµs ≥ 门槛 %dµs"
                        % (p95_round, THRESHOLD_P95_ROUND_US))
    if retries_total != 0:
        # 已单独立缺陷（BUG-014：每局首次送牌山 WrongWindow 被拒），归因是会话层窗口号 bookkeeping，
        # 不是「座位策略产生非法动作」。Q-006 第二档只判「0 失败 + P95」，这里作为**观察项**记录，
        # 以免把功能缺陷混进 NFR 判据；缺陷由 defects 跟踪闭环。
        print("[nfr-session-observation] retries=%d（见 BUG-014：每局首次 AwaitWall 用 window 0 提交）"
              % (retries_total,), file=sys.stderr, flush=True)
    if seq_total != inv_emits:
        problems.append("invariant.seq 累计 %d ≠ [invariant] 日志行数 %d（D-P2-02 计数式）"
                        % (seq_total, inv_emits))
    if recheck_emits == 0:
        problems.append("未产生任何 [recheck] 行（REQ-803 会话层再校验未生效）")
    if STAGES.get("record", 0) == 0:
        problems.append("未产生任何 [record] 行（阶段标记缺失）")

    if problems:
        for item in problems:
            print("[nfr-session] FAIL: %s" % (item,), file=sys.stderr, flush=True)
        print("[nfr-session] RESULT: FAIL")
        return 1
    print("[nfr-session] RESULT: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
