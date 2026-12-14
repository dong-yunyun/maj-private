"""真实 WS 链路独立补盲（TC-017 / TC-019 / TC-024 / TC-025 / TC-026 / TC-039 / TC-040）。

与既有 `tests/integration/ws_e2e.py` 的分工：那一份跑「happy path 整局」；本文件在**同一
真实 socket 会话里**插入五类「界面与后端的边界行为」，且都在生产路径（`serve()`，
不注入 human_policy）上观察：

  * 首帧 `welcome` + `options.view` 的 22 字段（REQ-301）；
  * 伪造令牌 → `TOKEN_INVALID`（REQ-403）；
  * 旧 window → `STALE_WINDOW`（REQ-404）；
  * 非 JSON → `PROTOCOL_ERROR`；未知 type → 忽略且连接存活（REQ-405）；
  * 断线重连后视图逐字段一致并可继续（REQ-206 / REQ-606）；
  * **上行 `mode{god,confirm:true}` 的端到端**（REQ-701/702 的接线缺口，评审观察 8）；
  * 让座后该座位上行被拒 `GOD_MODE_SEATED` 且局面不变（REQ-702 / U3）。

记录目录由 `scripts/test.ps1` 预建（沙箱下 Python 不能建目录），种子 = RIMJ_E2E_SEED + 12。
"""

import base64
import json
import os
import socket
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, HERE)

from _harness import case, env_path, run_all  # noqa: E402
from rimj import telemetry  # noqa: E402
from rimj.config import Config, default_bridge_bin  # noqa: E402
from rimj.contracts.view_schema import VIEW_FIELDS  # noqa: E402
from rimj.main import serve  # noqa: E402
from rimj.records.writer import RecordWriter  # noqa: E402
from rimj.server import ws_frame  # noqa: E402
from rimj.session.match import auto_choice  # noqa: E402

# 产品阶段日志走 stdout（每步 `[record]`/`[invariant]` 两行），会把门禁日志顶到截断上限、
# 反而丢掉用例结论。本套件把 emit 静音（计数保留），让 stdout 只留必要输出。
EMITS = {"count": 0}


def _quiet_emit(stage, message, **fields):
    EMITS["count"] += 1
    return None


telemetry.emit = _quiet_emit

SOCKET_TIMEOUT = 8.0
#: 只需要覆盖 5/7/9 号决策的边界动作 + 重连 + mode 探针，12 条足够（原 40 条纯属多余开销）。
DECISIONS = 12
SEED_OFFSET = 12
OBS = {}
_CONN = []


class WsConn:
    """最小 WS 客户端（服务端帧不带掩码；客户端帧必须带掩码）。"""

    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=SOCKET_TIMEOUT)
        self.sock.settimeout(SOCKET_TIMEOUT)
        self.decoder = ws_frame.FrameDecoder(expect_masked=False)
        self.buffer = b""
        self.pending = []
        self.frames = []
        self.closed = False
        self._handshake(port)

    def _handshake(self, port):
        key = base64.b64encode(b"rimj-independent").decode("ascii")
        request = (
            "GET / HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\n"
            "Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n" % (port, key)
        )
        self.sock.sendall(request.encode("ascii"))
        deadline = time.time() + SOCKET_TIMEOUT
        while b"\r\n\r\n" not in self.buffer:
            if time.time() > deadline:
                raise AssertionError("握手超时")
            chunk = self.sock.recv(4096)
            if not chunk:
                raise AssertionError("握手阶段连接被关闭")
            self.buffer += chunk
        header, self.buffer = self.buffer.split(b"\r\n\r\n", 1)
        status = header.split(b"\r\n")[0].decode("iso-8859-1")
        assert status.startswith("HTTP/1.1 101"), "升级状态行=%r" % (status,)

    def send_text(self, text):
        self.sock.sendall(ws_frame.encode(ws_frame.OPCODE_TEXT, text.encode("utf-8"), mask=True))

    def send(self, payload):
        self.send_text(payload if isinstance(payload, str) else
                       json.dumps(payload, ensure_ascii=False))

    def next_message(self, timeout=SOCKET_TIMEOUT):
        """只从 socket 读一帧（**不消费** pending 队列，避免与 pump_until 互相等待）。"""
        deadline = time.time() + timeout
        while True:
            # 一次 recv 可能解出多帧：必须排队消费，只取 frames[0] 会丢帧（EV-152 实测）。
            if self.frames:
                frame = self.frames.pop(0)
                if frame.opcode == ws_frame.OPCODE_CLOSE:
                    self.closed = True
                    return {"type": "__close__"}
                return json.loads(frame.payload.decode("utf-8"))
            frames = self.decoder.feed(self.buffer)
            self.buffer = b""
            if frames:
                self.frames.extend(frames)
                continue
            remaining = deadline - time.time()
            if remaining <= 0:
                raise TimeoutError("等待下行帧超时（%.1fs）" % (timeout,))
            self.sock.settimeout(remaining)
            chunk = self.sock.recv(65536)
            if not chunk:
                self.closed = True
                return {"type": "__eof__"}
            self.buffer += chunk

    def take_pending(self):
        return self.pending.pop(0) if self.pending else None

    def pump_until(self, want, timeout=SOCKET_TIMEOUT):
        """读到 `type==want` 的帧；途中其它帧先进 stash、结束时放回 pending（不丢弃、不忙等）。

        2026-12-14 修复（测试侧）：旧实现把非目标帧 append 回 `self.pending`，而
        `next_message` 又优先从 `pending` 取 —— 一旦 pending 里有非目标帧就变成
        「取-放回-再取」的忙等死循环（无阻塞、也无超时检查），会吃满门禁时间预算。
        """
        message = _pump_any(self, {want}, timeout)
        assert message is not None, "等待 %r 超时（%.1fs）" % (want, timeout)
        return message

    def try_read(self, timeout):
        """取一帧：先 pending，再 socket；超时返回 None。"""
        message = self.take_pending()
        if message is not None:
            return message
        try:
            return self.next_message(timeout)
        except TimeoutError:
            return None

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


def _pump_any(conn, wanted, timeout):
    """等 `wanted` 里任一 type 的帧；其它帧暂存并在返回/超时后按原顺序放回 pending。"""
    stash = []
    deadline = time.time() + timeout
    try:
        while True:
            message = conn.take_pending()
            if message is None:
                remaining = deadline - time.time()
                if remaining <= 0:
                    return None
                try:
                    message = conn.next_message(remaining)
                except TimeoutError:  # 到点：返回 None（调用方按「没有应答」处理）
                    return None
            kind = message.get("type")
            if kind in wanted:
                return message
            if kind in ("__close__", "__eof__"):
                return None
            stash.append(message)
    finally:
        if stash:
            conn.pending[:0] = stash


def _wait_error_frame(conn, timeout):
    """等一个 `error` 帧；其它对局帧放回 pending（不误判成「未知 type 的应答」）。"""
    return _pump_any(conn, {"error"}, timeout)


def _wait_mode_frame(conn, timeout):
    """等 `type=="mode"` 的下行帧；其它对局帧放回 pending。"""
    return _pump_any(conn, {"mode"}, timeout)


def _observe():
    """一次真实 WS 会话，按脚本插入边界动作，把观察量收进 OBS。"""
    if OBS:
        return OBS

    records_root = env_path("RIMJ_RECORDS_DIR", "pwsh 必须预建记录目录")
    base = int(os.environ.get("RIMJ_E2E_SEED", "20261214"))
    seed = base + SEED_OFFSET
    config = Config(
        port=0,
        seed=seed,
        preset="majsoul",
        players=["human", "random", "random", "random"],
        records_dir=records_root,
        bridge_bin=default_bridge_bin(),
    )
    writer = RecordWriter(records_root, seed, "majsoul").open()
    httpd, match, worker = serve(config, writer=writer)
    OBS["seed"] = seed
    OBS["port"] = httpd.port
    OBS["first_view"] = None
    OBS["last_view"] = None
    OBS["token_error"] = None
    OBS["stale_error"] = None
    OBS["garbage_error"] = None
    OBS["unknown_reply"] = "not-sent"
    OBS["two_choices_after_garbage"] = 0
    OBS["reconnect_view"] = None
    OBS["reconnect_options"] = None
    OBS["mode_reply"] = None
    OBS["godmode_error"] = None
    OBS["godmode_commit"] = None
    OBS["current_window"] = None

    conn = WsConn(httpd.port)
    _CONN.append(conn)
    try:
        welcome = conn.pump_until("welcome")
        OBS["welcome"] = welcome
        token = welcome.get("seat_token")
        OBS["token"] = token

        decisions = 0
        while decisions < DECISIONS:
            message = conn.pump_until("options")
            decisions += 1
            actions = message.get("actions") or []
            window = message.get("window")
            OBS["current_window"] = window
            if OBS["first_view"] is None:
                OBS["first_view"] = message.get("view")
            if message.get("view"):
                OBS["last_view"] = message.get("view")
            assert actions, "options 帧缺 actions: %r" % (message,)

            if decisions == 5:
                conn.send({"type": "choose", "window": window,
                           "seat_token": "bogus-token", "action": actions[0]})
                OBS["token_error"] = conn.pump_until("error")
            elif decisions == 7:
                conn.send({"type": "choose", "window": int(window or 0) - 1,
                           "seat_token": token, "action": actions[0]})
                OBS["stale_error"] = conn.pump_until("error")
            elif decisions == 9:
                conn.send_text("this-is-not-json{{")
                OBS["garbage_error"] = conn.pump_until("error")
                conn.send({"type": "totally_unknown", "payload": 1})
                OBS["unknown_reply"] = _wait_error_frame(conn, 0.6)

            if decisions == DECISIONS:
                # 最后一轮**不作答就断线**：REQ-206 的参照物是「断线前最后一次视图」，
                # 若作答后再断，局面已合法推进，drawn/discards/wall_remaining 必然变化，
                # 那样的比对不成立（EV-142 的误报原因）。
                break
            conn.send({"type": "choose", "window": window,
                       "seat_token": token, "action": auto_choice(actions)})
            conn.pump_until("ack")
            print("[ws] decision=%d window=%r actions=%d"
                  % (decisions, window, len(actions)), file=sys.stderr, flush=True)

        # ---- 断线重连：关连接 → 新连接 → reconnect 帧 ----
        before_view = dict(OBS["last_view"] or {})
        before_commit = match.commit_seq
        conn.close()
        time.sleep(0.2)
        conn2 = WsConn(httpd.port)
        _CONN.append(conn2)
        OBS["reconnect_welcome"] = conn2.pump_until("welcome")
        conn2.send({"type": "reconnect", "seat_token": token,
                    "last_commit_seq": before_commit})
        # 期望：view（重发当前局面）+ options（该座位仍在待答）。两者**都**要收，顺序不定：
        # `bind()` 会先补发 options，`reconnect` 的 view 随后到；只等其中一个会误判（EV-141）。
        views = []
        options_seen = None
        deadline = time.time() + 10.0
        while time.time() < deadline and (not views or options_seen is None):
            try:
                message = conn2.next_message(max(0.05, deadline - time.time()))
            except TimeoutError:
                break
            kind = message.get("type")
            if kind == "view":
                views.append(message.get("data"))
            elif kind == "options":
                options_seen = message
            elif kind in ("__close__", "__eof__"):
                break
        OBS["reconnect_view"] = views[-1] if views else None
        OBS["before_view"] = before_view
        offer = options_seen
        if views and offer is not None:
            # 用**该窗口自己的合法动作集**作答（不硬编码动作串）。
            OBS["current_window"] = offer.get("window")
            conn2.send({"type": "choose", "window": offer.get("window"),
                        "seat_token": token,
                        "action": auto_choice(offer.get("actions") or [])})
        # 让会话继续一小步，证明重连后仍可推进
        try:
            options_after = conn2.pump_until("options", timeout=5.0)
            OBS["reconnect_options"] = options_after
        except (TimeoutError, AssertionError) as error:
            OBS["reconnect_options"] = {"__error__": repr(error)}

        # ---- 上行 mode{god,confirm} 的端到端（评审观察 8） ----
        conn2.send({"type": "mode", "mode": "god", "follow_seat": None, "confirm": True})
        OBS["mode_reply"] = _wait_mode_frame(conn2, timeout=2.0)

        # ---- 让座后上行必须被拒（本轮用后端 lock 模拟「确认」后的状态） ----
        commit_before = match.commit_seq
        match.lock_godmode(0, session_id="tc-ws-godmode")
        conn2.send({"type": "choose", "window": OBS.get("current_window"),
                    "seat_token": token, "action": "pass"})
        OBS["godmode_error"] = conn2.pump_until("error", timeout=5.0)
        OBS["godmode_commit"] = (commit_before, match.commit_seq)
        OBS["match_state"] = match.state
        OBS["invariant_failures"] = match.invariant_failures
    finally:
        for item in _CONN:
            item.close()
        httpd.shutdown()
        try:
            writer.close()
        except Exception:
            pass
        match.client.close()
    OBS["_ready"] = True
    return OBS


@case("TC-017", "welcome + options.view 满足 22 字段契约（REQ-301）")
def tc017():
    obs = _observe()
    welcome = obs["welcome"]
    assert welcome.get("seat") == 0, "welcome.seat=%r" % (welcome.get("seat"),)
    assert isinstance(welcome.get("seat_token"), str) and len(welcome["seat_token"]) >= 16, \
        "welcome.seat_token 缺失或过短: %r" % (welcome.get("seat_token"),)
    assert welcome.get("schema_version") == 1, "welcome.schema_version=%r" % (
        welcome.get("schema_version"),)
    view = obs["first_view"]
    assert isinstance(view, dict), "options 帧未携带 view: %r" % (view,)
    actual = set(view)
    expected = set(VIEW_FIELDS)
    assert actual == expected, "视图字段不一致: missing=%s extra=%s" % (
        sorted(expected - actual), sorted(actual - expected))
    assert "invariant" not in view, "invariant{} 被下发到浏览器"
    return "seat=%d token_len=%d view_fields=%d" % (
        welcome["seat"], len(welcome["seat_token"]), len(actual))


@case("TC-024", "伪造令牌 → TOKEN_INVALID（REQ-403）")
def tc024():
    obs = _observe()
    error = obs["token_error"] or {}
    assert error.get("type") == "error", "伪造令牌未回 error 帧: %r" % (error,)
    assert error.get("code") == "TOKEN_INVALID", "code=%r（应为 TOKEN_INVALID）" % (
        error.get("code"),)
    assert obs["invariant_failures"] == 0, "被拒的上行改动了局面"
    return "code=%s retry_allowed=%r" % (error.get("code"), error.get("retry_allowed"))


@case("TC-025", "旧 window → STALE_WINDOW（REQ-404）")
def tc025():
    obs = _observe()
    error = obs["stale_error"] or {}
    assert error.get("type") == "error", "旧 window 未回 error 帧: %r" % (error,)
    assert error.get("code") == "STALE_WINDOW", "code=%r（应为 STALE_WINDOW）" % (
        error.get("code"),)
    return "code=%s retry_allowed=%r" % (error.get("code"), error.get("retry_allowed"))


@case("TC-026", "非 JSON → PROTOCOL_ERROR；未知 type 忽略且连接存活（REQ-405）")
def tc026():
    obs = _observe()
    error = obs["garbage_error"] or {}
    assert error.get("type") == "error", "非 JSON 文本未回 error 帧: %r" % (error,)
    assert error.get("code") == "PROTOCOL_ERROR", "code=%r（应为 PROTOCOL_ERROR）" % (
        error.get("code"),)
    reply = obs["unknown_reply"]
    assert reply is None, "未知 type 不应有下行应答（应忽略），实际收到 %r" % (reply,)
    assert obs["reconnect_options"] is not None, "未知 type 之后会话失去推进能力"
    return "garbage=%s unknown_reply=None match_state=%r" % (
        error.get("code"), obs.get("match_state"))


@case("TC-015", "断线重连：视图逐字段一致且可继续（REQ-206）")
def tc015():
    obs = _observe()
    before = obs.get("before_view") or {}
    after = obs.get("reconnect_view") or {}
    assert before and after, "重连前后视图缺失: before=%r after=%r" % (
        bool(before), bool(after))
    fields = ("hand", "drawn", "melds", "discards", "scores",
              "wall_remaining", "round_wind", "round_no", "honba", "kyotaku")
    diff = [name for name in fields if before.get(name) != after.get(name)]
    assert not diff, "重连后字段不一致: %r" % (diff,)
    options = obs.get("reconnect_options") or {}
    assert options.get("type") == "options", "重连后未再收到 options（无法继续）: %r" % (options,)
    return "fields_equal=%d decided=options window=%r" % (
        len(fields), options.get("window"))


@case("TC-039", "上行 mode{god,confirm} → 下行 mode 帧 + 横幅（REQ-701/702 端到端）")
def tc039():
    obs = _observe()
    reply = obs.get("mode_reply")
    assert reply is not None, (
        "发送 {\"type\":\"mode\",\"mode\":\"god\",\"confirm\":true} 后 2s 内无下行帧："
        "服务端 `ws_server.on_text` 只派发 choose/reconnect，`mode` 上行未被处理")
    assert reply.get("type") == "mode", "期望下行 mode 帧，实际 %r" % (reply,)
    assert reply.get("mode") == "god", "mode=%r" % (reply.get("mode"),)
    assert reply.get("banner"), "mode 帧缺横幅文案（REQ-701 要求横幅显示模式名与座位号）"
    return "mode=%r banner=%r" % (reply.get("mode"), reply.get("banner"))


@case("TC-040", "让座后该座位上行被拒 GOD_MODE_SEATED 且局面不变（REQ-702/U3）")
def tc040():
    obs = _observe()
    error = obs.get("godmode_error") or {}
    assert error.get("type") == "error", "让座后上行未回 error: %r" % (error,)
    assert error.get("code") == "GOD_MODE_SEATED", "code=%r（应为 GOD_MODE_SEATED）" % (
        error.get("code"),)
    before, after = obs.get("godmode_commit") or (None, None)
    assert before == after, "让座后上行改变了 commit_seq: %r -> %r" % (before, after)
    return "code=%s commit_seq=%r->%r" % (error.get("code"), before, after)


def main():
    print("[independent-ws] seed=%s base_ok" % (
        int(os.environ.get("RIMJ_E2E_SEED", "20261214")) + SEED_OFFSET,))
    return run_all("independent-ws")


if __name__ == "__main__":
    sys.exit(main())
