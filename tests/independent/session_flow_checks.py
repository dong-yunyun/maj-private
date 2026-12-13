"""会话层与接线独立补盲（TC-008 / TC-009 / TC-011 / TC-013 / TC-022 / TC-023 / TC-029 / TC-053）。

这些用例**不需要引擎进程**：用假桥接（回执脚本化）直接驱动 `Match` 的状态机分支，
因此能精确区分「会话层行为」与「引擎行为」，也便于把超时/拒绝/锁定的分支一条条打出来。

覆盖的四类「开发视角容易漏掉」的点：
  * `Locked` 之后是否**立即 break** 出座位循环（REQ-202 / W3），以及同一窗口内
    多座位 pending 是否**逐个**被询问（REQ-203）；
  * `rejected` 是否真的「不产 invariant、不推 seq、只重试 1 次」（D-P2-09 / REQ-204）；
  * 机器座位 3s 超时是否**真的会兜底**（REQ-205：实现只把 deadline_ms 传给决策方，
    没有任何强制中断——本用例用 4s 的慢决策方把它变成可观察事实）；
  * 座位类型（heuristic / external）是否**接线到生产路径**（REQ-502 / REQ-503）；
  * 上帝视角留痕是否落到 `godmode.jsonl` 而不是污染 `events.jsonl`（REQ-903）。
"""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, HERE)

from _harness import case, env_path, run_all  # noqa: E402
from rimj.bots.heuristic_bot import HeuristicBot  # noqa: E402
from rimj.config import Config, ConfigError, parse_argv  # noqa: E402
from rimj.records.writer import RecordWriter  # noqa: E402
from rimj.server.router import PortInUse, RimjHttpServer  # noqa: E402
from rimj.session.match import FAILED, FINISHED, Match, auto_choice  # noqa: E402


class ScriptedHuman:
    def choose(self, seat, window_id, options, deadline):
        return auto_choice(options)


class SlowBot:
    """故意比 3s 门槛慢的机器座位（用来暴露「超时无强制兜底」）。"""

    def __init__(self, seconds=4.0):
        self.seconds = seconds

    def choose(self, options, deadline_ms=None):
        time.sleep(self.seconds)
        return auto_choice(options)


class FakeBridge:
    """假桥接：`receipts` 按顺序出队，`submitted`/`asked` 记录真实调用次序。"""

    def __init__(self, choices=None):
        self.choices = choices or ["dahai 1m", "riichi 1m", "pass"]
        self.receipts = []
        self.submitted = []
        self.asked = []

    # ---- 生命周期 ------------------------------------------------
    def start(self):
        return self

    def alive(self):
        return True

    def close(self):
        return None

    def new_game(self, **kwargs):
        return {"t": "ready", "schema": 1, "engine": "fake-bridge", "record_lines": []}

    # ---- 请求 ----------------------------------------------------
    def options(self, seat):
        self.asked.append(seat)
        return {"t": "options", "window_id": 0,
                "choices": [{"index": index, "text": text, "label": ""}
                            for index, text in enumerate(self.choices)],
                "responses": []}

    def submit(self, window_id, seat, choice_text=None, choice_index=None):
        self.submitted.append((int(window_id), seat, choice_text))
        if not self.receipts:
            raise AssertionError("假桥接回执已用尽（提交=%r）" % (self.submitted,))
        item = self.receipts.pop(0)
        if callable(item):
            return item(window_id, seat, choice_text)
        return item

    def view(self, seat, kind="player"):
        return {"t": "view", "view": {
            "schema_version": 1, "seat": seat, "hand": ["1m", "2m"], "drawn": "3m",
            "melds": [], "discards": [], "scores": [25000] * 4,
            "wall_remaining": 69, "phase": "action", "concealed_count": 2,
        }}

    def fingerprint(self):
        return {"t": "fingerprint", "digest": "00" * 32, "invariant_seq": 0}


def _config(players=None, seed=7):
    return Config(port=0, seed=seed, preset="majsoul",
                  players=list(players or ["human", "random", "random", "random"]),
                  records_dir=".", bridge_bin="unused")


def _match(bridge, players=None, writer=None):
    match = Match(_config(players), bridge, bots={}, human_policy=ScriptedHuman(),
                  writer=writer)
    match.state = "running"
    return match


def _receipt(status, seq, pending, kind="choose", window_id=5):
    return {"t": "step", "status": status,
            "invariant": {"seq": seq, "failed": None},
            "next": {"kind": kind, "window_id": window_id, "pending": pending},
            "digest": "aa" * 32, "records": [], "chain": {"n": seq, "digest": "bb" * 32}}


@case("TC-008", "Locked 立即 break 出座位循环，不再询问其余 pending 座位（REQ-202/W3）")
def tc008():
    bridge = FakeBridge()
    match = _match(bridge)
    match._current = {"kind": "choose", "window_id": 5, "pending": [True, True, False, False]}
    bridge.receipts = [
        _receipt("accepted", 1, [False, True, False, False], window_id=5),
        _receipt("locked", 2, [False, False, False, False], kind="await_wall", window_id=6),
    ]
    match._respond_window()
    assert len(bridge.submitted) == 2, "应提交 2 次（座位 0 accepted + 座位 1 locked），实际=%r" % (
        bridge.submitted,)
    assert [seat for _, seat, _ in bridge.submitted] == [0, 1], "提交座位次序=%r" % (
        [seat for _, seat, _ in bridge.submitted],)
    # locked 之后必须回外层 next()：当前节点是 await_wall（窗口 6），不是继续问剩余座位。
    assert match._current["kind"] == "await_wall", "locked 后未回到 next()：%r" % (match._current,)
    assert match._current["window_id"] == 6, "窗口未推进：%r" % (match._current,)
    assert match._current["pending"] == [False, False, False, False], (
        "locked 后 pending 未按回执重算（W3）：%r" % (match._current["pending"],))
    return "submitted=%r -> next=%r" % (
        [(w, s) for w, s, _ in bridge.submitted], match._current["kind"])


@case("TC-009", "多座位同窗口：每个 pending=true 的座位都取 options 并提交（REQ-203）")
def tc009():
    bridge = FakeBridge()
    match = _match(bridge)
    match._current = {"kind": "choose", "window_id": 9, "pending": [True, True, False, False]}
    bridge.receipts = [
        _receipt("accepted", 1, [False, True, False, False], window_id=9),
        _receipt("accepted", 2, [False, False, False, False], window_id=10),
    ]
    match._respond_window()
    seats_asked = sorted(set(bridge.asked))
    assert seats_asked == [0, 1], "两个 true 座位都应被询问，实际=%r" % (seats_asked,)
    assert [seat for _, seat, _ in bridge.submitted] == [0, 1], "提交座位=%r" % (
        [seat for _, seat, _ in bridge.submitted],)
    assert 2 not in bridge.asked and 3 not in bridge.asked, (
        "pending=false 的座位不应被询问: %r" % (bridge.asked,))
    return "asked=%r submitted=%r" % (seats_asked, [s for _, s, _ in bridge.submitted])


@case("TC-011", "rejected：invariant 为 null、seq 不变、只重试 1 次（D-P2-09/REQ-204）")
def tc011():
    bridge = FakeBridge()
    match = _match(bridge)
    match.window_id = 5
    rejected = {"t": "step", "status": "rejected", "reject": "IllegalChoice",
                "invariant": None,
                "next": {"kind": "choose", "window_id": 5,
                         "pending": [True, False, False, False]},
                "digest": "aa" * 32, "records": [], "chain": {"n": 0, "digest": "cc" * 32}}
    bridge.receipts = [dict(rejected), dict(rejected)]
    receipt = match._submit_with_guards(5, 0, "dahai 9z")
    assert receipt is None, "W4 用尽应返回 None: %r" % (receipt,)
    assert match.state == FAILED, "W4 用尽应转 Failed: %r" % (match.state,)
    assert match.failure_code == "ILLEGAL_ACTION", "failure_code=%r" % (match.failure_code,)
    assert len(bridge.submitted) == 2, "只允许重试 1 次（共 2 次提交），实际=%d" % (
        len(bridge.submitted),)
    assert bridge.submitted[1][2] in ("dahai 1m", "riichi 1m", "pass"), (
        "重试应取 options 首个合法项，实际=%r" % (bridge.submitted[1][2],))
    assert match.invariant_seq == 0, "rejected 不得推进 invariant_seq: %r" % (
        match.invariant_seq,)
    assert match.invariant_failures == 0, "rejected 不得被当成不变量失败: %r" % (
        match.invariant_failures,)
    return "submitted=%r state=%s seq=%d" % (
        [text for _, _, text in bridge.submitted], match.state, match.invariant_seq)


@case("TC-013", "机器座位 3s 超时必须自动兜底（REQ-205）")
def tc013():
    bridge = FakeBridge()
    match = Match(_config(), bridge, bots={1: SlowBot(4.0)},
                  human_policy=ScriptedHuman(), writer=None)
    match.state = "running"
    match._current = {"kind": "choose", "window_id": 3, "pending": [False, True, False, False]}
    bridge.receipts = [_receipt("accepted", 1, [False] * 4, kind="finished", window_id=0)]
    started = time.time()
    match._respond_window()
    elapsed = time.time() - started
    assert elapsed < 3.2, (
        "机器座位决策耗时 %.2fs ≥ 3s 门槛且没有任何兜底动作（REQ-205 要求到点自动"
        "摸切/PASS 并继续）：本会话只是在等决策方自己返回" % (elapsed,))
    assert match.timeouts >= 1, "未记录超时事件: timeouts=%r" % (match.timeouts,)
    assert match.last_timeout_elapsed_ms is not None, "未记录已耗时: %r" % (
        match.last_timeout_elapsed_ms,)
    return "elapsed=%.2fs timeouts=%d elapsed_ms=%r" % (
        elapsed, match.timeouts, match.last_timeout_elapsed_ms)


@case("TC-023", "座位类型 heuristic 必须真实接线（REQ-502）")
def tc023():
    from rimj.main import build_match

    config = _config(players=["human", "heuristic", "random", "random"])
    match = build_match(config, human_policy=ScriptedHuman())
    kinds = {seat: type(bot).__name__ for seat, bot in match.bots.items()}
    assert isinstance(match.bots.get(1), HeuristicBot), (
        "players[1]=heuristic 未注册启发式决策方（bots=%r）：该座位会退化成 "
        "auto_choice，REQ-502 的「综合向听数 + 有效牌 + 立直/防守策略」实际不生效" % (kinds,))
    return "bots=%r" % (kinds,)


@case("TC-029", "外部子进程座位必须可由启动参数启用（REQ-503）")
def tc029():
    try:
        config = parse_argv(["--players", "human,external,random,random"])
    except ConfigError as error:
        raise AssertionError(
            "`--players` 不接受 external（%s）：REQ-503 的「外部决策方以 mjai JSONL 走 stdio "
            "子进程接入」在生产启动路径上不可达（config.py VALID_BOT_KINDS 缺 external）"
            % (error,))
    assert config.players[1] == "external", "players=%r" % (config.players,)
    return "players=%r" % (config.players,)


@case("TC-053", "上帝视角留痕落 godmode.jsonl，且不污染 events.jsonl（REQ-903）")
def tc053():
    probe_root = env_path("RIMJ_PROBE_DIR", "pwsh 必须预建探针目录")
    seed = 424242
    writer = RecordWriter(probe_root, seed, "majsoul").open()
    directory = os.path.join(probe_root, str(seed))
    try:
        match = Match(_config(seed=seed), FakeBridge(), bots={},
                      human_policy=ScriptedHuman(), writer=writer)
        match.lock_godmode(0, session_id="tc-053")
        # 写入一条合法 RecordLine 作为对照，避免把「events 为空」误判成通过。
        writer.append_line('{"message_received":{"id":1}}')
    finally:
        writer.close()

    godmode_path = os.path.join(directory, "godmode.jsonl")
    with open(os.path.join(directory, "events.jsonl"), "r", encoding="utf-8") as handle:
        lines = [line for line in handle.read().splitlines() if line.strip()]
    polluted = [line for line in lines if "godmode" in line or "\"kind\"" in line]

    assert os.path.exists(godmode_path), (
        "未生成 godmode.jsonl（REQ-903 要求留痕可查，/replay/list.has_godmode 也依赖它）")
    with open(godmode_path, "r", encoding="utf-8") as handle:
        entries = [line for line in handle.read().splitlines() if line.strip()]
    assert entries, "godmode.jsonl 为空"
    payload = json.loads(entries[0])
    assert payload.get("session_id") == "tc-053", "留痕缺 session_id: %r" % (payload,)
    assert payload.get("seat") == 0, "留痕缺 seat: %r" % (payload,)
    assert not polluted, (
        "events.jsonl 混入了非 RecordLine 行（留痕被写进了事件流，会打乱重放的 "
        "message_processed 计数）：%r" % (polluted[:1],))
    return "godmode.jsonl lines=%d events_lines=%d" % (len(entries), len(lines))


@case("TC-022", "端口被占用时抛 PortInUse 并给出非 0 退出（REQ-401）")
def tc022():
    import socket

    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    config = Config(port=port, seed=7, preset="majsoul",
                    players=["human", "random", "random", "random"],
                    records_dir=".", bridge_bin="unused")
    first = RimjHttpServer(config, status_provider=None)
    try:
        try:
            second = RimjHttpServer(config, status_provider=None)
        except PortInUse:
            observed = "PortInUse"
        except OSError as error:
            observed = "OSError(%s)" % (error,)
            raise AssertionError(
                "同端口 %d 第二次绑定抛的是 %r，不是 PortInUse：`RimjHttpServer.__init__` 没有把 "
                "bind 失败转成 PortInUse，`main.py::serve` 的 `except PortInUse` 因此是死分支，"
                "REQ-401 的「提示换端口 + 非 0 退出」永远不会走到" % (port, observed))
        else:
            actual = second.port
            second.shutdown()
            first.shutdown()
            first = None
            raise AssertionError(
                "同端口 %d 被第二个服务端**成功绑定**（实际 port=%d）："
                "`http.server.HTTPServer.allow_reuse_address=1`（Windows 上等价 SO_REUSEADDR）"
                "使 PortInUse 永不触发，两个服务端会争抢同一端口" % (port, actual))
    finally:
        if first is not None:
            first.shutdown()

    source_path = os.path.join(ROOT, "src", "rimj", "main.py")
    with open(source_path, "r", encoding="utf-8") as handle:
        source = handle.read()
    assert "except PortInUse" in source, "main.py 未捕获 PortInUse"
    assert "return 3" in source, "main.py 未把端口占用映射为非 0 退出码"
    assert "指定其他端口" in source, "缺「请用 --port 指定其他端口」提示文案"
    return "按需端口=%d 复现=%s；main.py 退出码=3 且带换端口提示" % (port, observed)


def main():
    print("[independent-session] 假桥接驱动（不启动引擎进程）")
    return run_all("independent-session")


if __name__ == "__main__":
    sys.exit(main())
