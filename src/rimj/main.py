"""组装方（F-041 / FP-016）：参数 → 建 Match → 起 HTTP/WS 服务 → 驱动对局。

批次 6 打通最后一公里：`http.server` 上做 **WebSocket Upgrade**，把连接交给
`ws_server.WsServer`（单连接一席位），后端线程持续 `Match.advance()`。

用法：
    python -X utf8 -m rimj.main --port 8765 --seed 20261214 --preset majsoul \
        --players human,random,random,random
"""

import os
import sys
import threading

from rimj.bots.random_bot import RandomBot
from rimj.bridge.client import BridgeClient, BridgeUnavailable
from rimj.config import ConfigError, parse_argv, validate
from rimj.contracts.errors import RimjError
from rimj.records.writer import RecordWriteFailed, RecordWriter
from rimj.server import ws_frame, ws_server
from rimj.server.router import RimjHttpServer, PortInUse
from rimj.session.match import FAILED, FINISHED, Match


class ScriptedHuman:
    """无头场景下的「真人」：立刻在合法集里取一个动作。"""

    def choose(self, seat, window_id, options, deadline):
        for preferred in ("tsumo", "ron", "pass"):
            if preferred in options:
                return preferred
        for option in options:
            if option.startswith("dahai "):
                return option
        return options[0] if options else "pass"


def build_match(config, human_policy=None, writer=None):
    client = BridgeClient([config.bridge_bin])
    bots = {}
    for seat, kind in enumerate(config.players):
        if kind == "random":
            bots[seat] = RandomBot(config.seed + seat)
    return Match(config, client, bots, human_policy=human_policy or ScriptedHuman(), writer=writer)


# --------------------------------------------------------------------------
# WebSocket Upgrade 串联
# --------------------------------------------------------------------------
def make_upgrade_handler(match, sessions):
    """返回 `handler(request_handler) -> None`：完成握手并把帧循环交给 ws_server。"""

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

        def send(text):
            raw.sendall(ws_frame.encode(ws_frame.OPCODE_TEXT, text.encode("utf-8")))

        def close(payload):
            try:
                raw.sendall(ws_frame.encode(ws_frame.OPCODE_CLOSE, payload))
            except Exception:
                pass

        server = sessions["ws"]
        try:
            conn = server.attach(send, close)
        except RimjError as error:
            close(ws_frame.close_payload(1008, error.code))
            return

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
                        raw.sendall(ws_frame.encode(ws_frame.OPCODE_PONG, frame.payload))
                        continue
                    if frame.opcode == ws_frame.OPCODE_TEXT:
                        server.on_text(conn, frame.payload.decode("utf-8"))
        except Exception as error:  # 单连接异常不外溢
            server.isolated_errors.append({"conn": conn.conn_id, "stage": "loop", "error": repr(error)})
        finally:
            server.detach(conn)
            request_handler.close_connection = True

    return upgrade


# --------------------------------------------------------------------------
# 服务
# --------------------------------------------------------------------------
def serve(config, writer=None, human_policy=None):
    """起服务并驱动对局。返回实际端口；端口占用抛 `PortInUse`。"""
    match = build_match(config, human_policy=human_policy, writer=writer)
    match.start()

    sessions = {"ws": ws_server.WsServer(match)}
    httpd = RimjHttpServer(config, status_provider=match)
    httpd._httpd.upgrade_handler = make_upgrade_handler(match, sessions)
    port = httpd.port

    def drive():
        try:
            match.run_to_end()
        except Exception as error:  # 驱动线程异常不得掀翻服务
            match._fail("INTERNAL_ERROR", repr(error))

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
