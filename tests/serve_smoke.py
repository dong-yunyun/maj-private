"""服务启动冒烟（批次 6）：真实 HTTP 监听 + 真实 socket 的 WS Upgrade 串联。

每一步都有超时上界，任何一步不满足即 FAIL（不挂住）。
"""

import base64
import hashlib
import json
import os
import socket
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from rimj.config import Config, default_bridge_bin  # noqa: E402
from rimj.main import ScriptedHuman, serve  # noqa: E402
from rimj.records.writer import RecordWriter  # noqa: E402
from rimj.server import ws_frame  # noqa: E402

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
SOCKET_TIMEOUT = 6.0


def log(message):
    print(message, flush=True)


def expected_accept(key):
    return base64.b64encode(hashlib.sha1((key + WS_GUID).encode("ascii")).digest()).decode("ascii")


def ws_connect(port, key):
    sock = socket.create_connection(("127.0.0.1", port), timeout=SOCKET_TIMEOUT)
    sock.settimeout(SOCKET_TIMEOUT)
    request = (
        "GET / HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\n"
        "Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
        "Sec-WebSocket-Version: 13\r\n\r\n" % (port, key)
    )
    sock.sendall(request.encode("ascii"))

    buffer = b""
    deadline = time.time() + SOCKET_TIMEOUT
    while b"\r\n\r\n" not in buffer:
        if time.time() > deadline:
            raise AssertionError("handshake timed out")
        chunk = sock.recv(4096)
        if not chunk:
            raise AssertionError("connection closed during handshake")
        buffer += chunk
    header, rest = buffer.split(b"\r\n\r\n", 1)
    lines = header.decode("iso-8859-1").split("\r\n")
    headers = {}
    for line in lines[1:]:
        if ":" in line:
            name, value = line.split(":", 1)
            headers[name.strip().lower()] = value.strip()
    return sock, lines[0], headers, rest


def read_frames(sock, rest=b""):
    """读一帧（带总时限）。解析的是**服务端帧**，故 expect_masked=False。"""
    decoder = ws_frame.FrameDecoder(expect_masked=False)
    buffer = rest
    received = len(rest)
    deadline = time.time() + SOCKET_TIMEOUT
    while time.time() < deadline:
        frames = decoder.feed(buffer)
        if frames:
            log("[serve-smoke] recv %d byte(s) -> frame opcode=0x%x len=%d"
                % (received, frames[0].opcode, len(frames[0].payload)))
            return frames[0]
        buffer = sock.recv(4096)
        if not buffer:
            return None
        received += len(buffer)
    return None


def health(port):
    with urllib.request.urlopen("http://127.0.0.1:%d/healthz" % (port,), timeout=5) as response:
        return json.loads(response.read().decode("utf-8"))


def main():
    bridge_bin = default_bridge_bin()
    records_root = os.environ.get("RIMJ_RECORDS_DIR")
    if not records_root:
        print("FAIL: RIMJ_RECORDS_DIR not set (pwsh must pre-create it)", file=sys.stderr)
        return 1
    writer = RecordWriter(records_root, 20261214, "majsoul").open()
    config = Config(
        port=0,
        seed=20261214,
        preset="majsoul",
        players=["human", "random", "random", "random"],
        records_dir=records_root,
        bridge_bin=bridge_bin,
    )

    httpd, match, worker = serve(config, writer=writer, human_policy=ScriptedHuman())
    port = httpd.port
    log("[serve-smoke] http://127.0.0.1:%d" % (port,))
    try:
        early = health(port)
        assert "invariant_seq" in early, "healthz 缺 invariant_seq"

        key = "dGhlIHNhbXBsZSBub25jZQ=="
        sock, status, headers, rest = ws_connect(port, key)
        try:
            assert status.startswith("HTTP/1.1 101"), "upgrade status=%r" % (status,)
            assert headers.get("sec-websocket-accept") == expected_accept(key), (
                "accept=%r expected=%r"
                % (headers.get("sec-websocket-accept"), expected_accept(key))
            )
            log("[serve-smoke] upgrade 101 accept=%s" % (headers.get("sec-websocket-accept"),))

            # F-036 契约：升级成功后服务端先下发 welcome（座位 + 令牌）。
            welcome_frame = read_frames(sock, rest)
            assert welcome_frame is not None, "welcome 帧缺失"
            welcome = json.loads(welcome_frame.payload.decode("utf-8"))
            assert welcome.get("type") == "welcome", "首帧应为 welcome: %r" % (welcome,)
            assert welcome.get("seat") == 0, "welcome.seat=%r" % (welcome.get("seat"),)
            assert welcome.get("seat_token"), "welcome 必须下发 seat_token"
            log("[serve-smoke] welcome seat=%d token=%s…"
                % (welcome["seat"], welcome["seat_token"][:8]))

            payload = json.dumps(
                {"type": "choose", "window": 1, "seat_token": "bogus", "action": "dahai 1m"}
            ).encode("utf-8")
            client_frame = ws_frame.encode(ws_frame.OPCODE_TEXT, payload, mask=True)
            log("[serve-smoke] send choose(bogus) frame bytes=%d" % (len(client_frame),))
            sock.sendall(client_frame)
            frame = read_frames(sock)
            assert frame is not None, "ws_server 未回帧"
            assert frame.opcode == ws_frame.OPCODE_TEXT, "expected text, got %r" % (frame,)
            error = json.loads(frame.payload.decode("utf-8"))
            assert error.get("type") == "error", "expected error frame, got %r" % (error,)
            assert error.get("code") == "TOKEN_INVALID", "code=%r" % (error.get("code"),)
            log("[serve-smoke] ws choose(bogus token) -> error code=%s" % (error.get("code"),))
        finally:
            sock.close()

        sock2, status2, headers2, rest2 = ws_connect(port, "AQIDBAUGBwgJCgsMDQ4PEC==")
        try:
            welcome_frame = read_frames(sock2, rest2)
            assert welcome_frame is not None, "第二个连接缺 welcome 帧"
            sock2.sendall(ws_frame.encode(ws_frame.OPCODE_BINARY, b"\x00\x01", mask=True))
            frame = read_frames(sock2)
            assert frame is not None, "二进制负载未触发关闭帧"
            assert frame.opcode == ws_frame.OPCODE_CLOSE, "expected close, got %r" % (frame,)
            code, _ = ws_frame.parse_close(frame.payload)
            assert code == 1003, "expected 1003, got %r" % (code,)
            log("[serve-smoke] binary payload -> close %d" % (code,))
        finally:
            sock2.close()

        worker.join(timeout=120)
        assert match.state == "finished", "对局未结束: %s (%s/%s)" % (
            match.state, match.failure_code, match.failure_detail)
        final = health(port)
        assert final["invariant_seq"] > 0, "invariant_seq=%r" % (final["invariant_seq"],)
        log(
            "[serve-smoke] healthz invariant_seq=%d commit_seq=%d state=%s steps=%d"
            % (final["invariant_seq"], final["commit_seq"], match.state, match.steps)
        )
        log("[serve-smoke] RESULT: PASS")
        return 0
    finally:
        httpd.shutdown()
        try:
            writer.close()
        except Exception:
            pass
        match.client.close()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as error:
        print("FAIL: %s" % (error,), file=sys.stderr)
        sys.exit(1)
    except Exception as error:  # 超时/连接错误也必须显式失败，不挂住
        print("FAIL (%s): %s" % (type(error).__name__, error), file=sys.stderr)
        sys.exit(1)
