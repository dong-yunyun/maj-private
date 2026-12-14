"""组装方（F-041 / FP-016）：参数 → 建 Match → 起 HTTP/WS 服务 → 驱动对局。

批次 6 打通最后一公里：`http.server` 上做 **WebSocket Upgrade**，把连接交给
`ws_server.WsServer`（单连接一席位），后端线程持续 `Match.advance()`。

用法：
    python -X utf8 -m rimj.main --port 8765 --seed 20261214 --preset majsoul \
        --players human,random,random,random
"""

import json
import os
import sys
import threading

from rimj.bots import registry as bot_registry
from rimj.bots.random_bot import RandomBot
from rimj.bridge.client import BridgeClient, BridgeUnavailable
from rimj.config import ConfigError, parse_argv, validate
from rimj.contracts.errors import RimjError
from rimj.records.writer import RecordWriteFailed, RecordWriter
from rimj.server import ws_frame, ws_server
from rimj.server.router import RimjHttpServer, PortInUse
from rimj.session.human import HumanGateway
from rimj.session.match import FAILED, FINISHED, Match, auto_choice


class ScriptedHuman:
    """无头压测用的「真人」：只在测试/压测路径使用，**不进入 `serve()` 生产路径**。

    默认动作走 `rimj.session.match.auto_choice`（唯一实现），此类别名逻辑。
    """

    def choose(self, seat, window_id, options, deadline):
        return auto_choice(options)


def build_match(config, human_policy=None, writer=None, human_gateway=None):
    client = BridgeClient([config.bridge_bin])
    bots = {}
    for seat, kind in enumerate(config.players):
        if kind in ("random", "heuristic"):
            # 单一注册表（F-069）：random / heuristic 都经 registry.make 构造。
            bots[seat] = bot_registry.make(kind, seat, config.seed)
        elif kind == "external":
            # 外部决策方 argv 由环境注入（本机无默认命令时保持未注册，按自动兜底）。
            argv = os.environ.get("RIMJ_EXTERNAL_ARGV", "").split()
            if argv:
                bot = bot_registry.make(kind, seat, config.seed, external_argv=argv)
                bot.spawn()
                bots[seat] = bot
    policy = human_policy
    if policy is None and human_gateway is None:
        policy = ScriptedHuman()  # 兜底：仅测试/压测无网关时使用
    match = Match(config, client, bots, human_policy=policy, writer=writer)
    match.human_gateway = human_gateway
    return match


# --------------------------------------------------------------------------
# WebSocket Upgrade 串联
# --------------------------------------------------------------------------
def make_upgrade_handler(match, sessions):
    """返回 `handler(request_handler) -> None`：完成握手并把帧循环交给 ws_server。

    升级成功后**先下发 `welcome`**（含 `seat` 与 `seat_token`），再把该座位的发送函数
    绑定到真人网关（`sessions["human"]`）：此后会话线程的下行帧只经这一条通道，
    且用同一把发送锁串行化——WS 线程与会话线程不会交错写帧。
    """

    def upgrade(request_handler):
        key = request_handler.headers.get("Sec-WebSocket-Key")
        try:
            accept = ws_frame.accept_key(key)
        except ws_frame.FrameError as error:
            request_handler._send_json(400, {"type": "error", "code": "PROTOCOL_ERROR",
                                             "detail": error.detail})
            return

        request_handler.send_response(101, "Switching Protocols")
        request_handler.send_header("Upgrade", "websocket")
        request_handler.send_header("Connection", "Upgrade")
        request_handler.send_header("Sec-WebSocket-Accept", accept)
        request_handler.end_headers()
        request_handler.wfile.flush()

        # 升级后**必须**用裸 socket：BaseHTTPRequestHandler 的 wfile/rfile 带缓冲，
        # 用 wfile.write() 写帧会表现为「已发出但客户端收不到」；rfile 的预读还可能吞掉首帧。
        raw = request_handler.connection
        send_lock = threading.Lock()

        def send_bytes(data):
            with send_lock:
                raw.sendall(data)

        def send(text):
            send_bytes(ws_frame.encode(ws_frame.OPCODE_TEXT, text.encode("utf-8")))

        def send_frame(payload):
            wire = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            send_bytes(ws_frame.encode(ws_frame.OPCODE_TEXT, wire.encode("utf-8")))

        def close(payload):
            try:
                send_bytes(ws_frame.encode(ws_frame.OPCODE_CLOSE, payload))
            except Exception:
                pass

        server = sessions["ws"]
        gateway = sessions.get("human")
        try:
            conn = server.attach(send, close)
        except RimjError as error:
            close(ws_frame.close_payload(1008, error.code))
            return

        if conn.seat is not None:
            # F-036：开局即下发座位与令牌；令牌是后续 `choose` 的唯一凭据。
            send_frame({
                "type": "welcome",
                "seat": conn.seat,
                "seat_token": match.token_for(conn.seat),
                "schema_version": 1,
            })
            if gateway is not None and not conn.spectator:
                gateway.bind(conn.seat, send_frame)

        decoder = ws_frame.FrameDecoder()
        try:
            while True:
                chunk = raw.recv(4096)
                if not chunk:
                    break
                try:
                    frames = decoder.feed(chunk)
                except ws_frame.FrameError as error:
                    close(ws_frame.close_payload(error.code, error.detail))
                    break
                for frame in frames:
                    if frame.opcode == ws_frame.OPCODE_CLOSE:
                        code, reason = ws_frame.parse_close(frame.payload)
                        close(ws_frame.close_payload(code or 1000, reason))
                        return
                    if frame.opcode == ws_frame.OPCODE_PING:
                        send_bytes(ws_frame.encode(ws_frame.OPCODE_PONG, frame.payload))
                        continue
                    if frame.opcode == ws_frame.OPCODE_TEXT:
                        server.on_text(conn, frame.payload.decode("utf-8"))
        except Exception as error:  # 单连接异常不外溢
            server.isolated_errors.append({"conn": conn.conn_id, "stage": "loop", "error": repr(error)})
        finally:
            if gateway is not None and conn.seat is not None:
                gateway.unbind(conn.seat, send_frame)
            server.detach(conn)
            request_handler.close_connection = True

    return upgrade


# --------------------------------------------------------------------------
# 服务
# --------------------------------------------------------------------------
class ReplayVerdict(tuple):
    """`(ok, actual, expected)` 三元组 + `.view`（第 n 步 22 字段视图，REQ-703）。

    保持 3 元解包兼容既有调用方，同时把 IF-B11 的第 n 步视图带给 HTTP 响应体（IF-H05）。
    """

    def __new__(cls, ok, actual, expected, view=None):
        verdict = super().__new__(cls, (ok, actual, expected))
        verdict.view = view
        return verdict


def make_replay_verifier(config):
    """构造 `/replay/<seed>?step=n` 的真实对账函数（F-037 / REQ-703）。

    起**独立**桥接进程（不与对局客户端抢单飞锁）→ 调 `replay{path,step}` 重放
    `events.jsonl` 到第 n 步 → 与 `settlement.replay_chain.steps[n]` 比较。
    记录缺 `replay_chain`（旧格式）或无可重放记录 → 返回 None（调用方标 `chain_state=absent`）。
    """

    def verify(seed, step):
        directory = os.path.join(config.records_dir, str(seed))
        events_path = os.path.join(directory, "events.jsonl")
        settlement_path = os.path.join(directory, "settlement.json")
        if not (os.path.exists(events_path) and os.path.exists(settlement_path)):
            return None
        try:
            with open(settlement_path, "r", encoding="utf-8") as handle:
                settlement = json.load(handle)
        except (OSError, ValueError):
            return None
        chain = (settlement or {}).get("replay_chain") or {}
        entry = None
        for item in chain.get("steps") or []:
            if isinstance(item, dict) and int(item.get("n") or 0) == int(step):
                entry = item
                break
        if entry is None:
            return None
        expected = entry.get("state") or entry.get("digest")
        if not expected:
            return None
        client = BridgeClient([config.bridge_bin])
        try:
            client.start()
            response = client.replay(events_path, int(step))
        except BridgeUnavailable:
            return None
        finally:
            client.close()
        if response.get("t") != "replay":
            return ReplayVerdict(False, None, expected)
        actual = response.get("digest")
        state_ok = actual == expected
        # 链环摘要也要对得上（防篡改第二证据源；旧记录无该字段时只比状态指纹）。
        chain_ok = True
        if entry.get("digest") and response.get("chain_digest"):
            chain_ok = response.get("chain_digest") == entry.get("digest")
        # IF-B11 第 n 步视图（22 字段）随重放结果返回，供 IF-H05 透出。
        view = response.get("view")
        return ReplayVerdict(bool(state_ok and chain_ok), actual, expected, view=view)

    return verify


def serve(config, writer=None, human_policy=None):
    """起服务并驱动对局（事件驱动：真人座位阻塞等 WS 上行）。

    **生产路径不使用 `ScriptedHuman`**：未注入 `human_policy` 时挂 `HumanGateway`，
    真人座位由 `Match._decide_human` 阻塞等待 `choose` 帧。测试/压测可显式注入策略。
    返回实际端口；端口占用抛 `PortInUse`。
    """
    gateway = None
    if human_policy is None:
        gateway = HumanGateway()
    match = build_match(config, human_policy=human_policy, writer=writer, human_gateway=gateway)
    match.start()

    sessions = {"ws": ws_server.WsServer(match), "human": gateway}
    httpd = RimjHttpServer(config, status_provider=match,
                           replay_verifier=make_replay_verifier(config))
    httpd._httpd.upgrade_handler = make_upgrade_handler(match, sessions)
    port = httpd.port

    def drive():
        try:
            match.run_session()
        except Exception as error:  # 驱动线程异常不得掀翻服务
            match._fail("INTERNAL_ERROR", repr(error))
        finally:
            if gateway is not None:
                # 终局帧：客户端据此结束回放/展示结算。
                gateway.emit(match.human_seat, {
                    "type": "end",
                    "state": match.state,
                    "commit_seq": match.commit_seq,
                    "invariant_seq": match.invariant_seq,
                    "steps": match.steps,
                    "final_scores": match.final_scores,
                })

    worker = threading.Thread(target=drive, name="match-driver", daemon=True)
    worker.start()

    print("[server] listening http://127.0.0.1:%d" % (port,), flush=True)
    print("[server] ws endpoint ws://127.0.0.1:%d" % (port,), flush=True)
    print("[server] seed=%d preset=%s players=%s"
          % (config.seed, config.preset, ",".join(config.players)), flush=True)

    # 真正开始 accept：只 bind 不 serve_forever 会让所有请求挂到超时。
    # `serving` 由 `RimjHttpServer.serve_forever` 自己置位，`shutdown()` 据此判断是否已启动。
    httpd_thread = threading.Thread(
        target=httpd.serve_forever, name="http-accept", daemon=True
    )
    httpd_thread.start()
    return httpd, match, worker


def main(argv):
    try:
        config = validate(parse_argv(argv))
    except ConfigError as error:
        print("[main] config error: %s" % (error,), file=sys.stderr)
        return 2

    records_dir = os.environ.get("RIMJ_RECORDS_DIR") or config.records_dir
    try:
        writer = RecordWriter(records_dir, config.seed, config.preset).open()
    except RecordWriteFailed as error:
        print("[record] %s" % (error,), file=sys.stderr)
        return 6

    try:
        httpd, match, worker = serve(config, writer=writer)
    except PortInUse as error:
        print("[server] %s" % (error,), file=sys.stderr)
        print("[server] 端口被占用，请用 --port 指定其他端口", file=sys.stderr)
        return 3
    except BridgeUnavailable as error:
        print("[bridge] %s" % (error,), file=sys.stderr)
        print("[bridge] 请人工重启服务（不做自动重启自愈）", file=sys.stderr)
        return 4
    except RimjError as error:
        print("[session] %s" % (error,), file=sys.stderr)
        return 5

    try:
        worker.join()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.shutdown()
        try:
            writer.close()
        except RecordWriteFailed:
            pass
        match.client.close()

    state = match.state
    print("[session] state=%s steps=%d commit_seq=%d invariant_seq=%d invariant_failures=%d"
          % (state, match.steps, match.commit_seq, match.invariant_seq, match.invariant_failures))
    print("[session] scores=%r" % (match.final_scores,))
    if state == FAILED:
        print("[fault] code=%s detail=%s" % (match.failure_code, match.failure_detail), file=sys.stderr)
        return 1
    return 0 if state == FINISHED else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
