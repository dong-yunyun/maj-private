"""真实 socket 的真人端到端用例（F-036 / REQ-504/506/606）。

生产路径（**不**注入 ScriptedHuman）起服务 → WS 升级 → 收 `welcome{seat_token}` →
收 `options{window,actions,view}` → 发 `choose` → 收 `view`/下一个 `options` → … → `end`。

日志逐次打印「在等客户端 choose」，可直接看出服务端是**阻塞等待真人输入**而不是脚本顶替。
"""

import base64
import hashlib
import json
import os
import socket
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))

from rimj.config import Config, default_bridge_bin  # noqa: E402
from rimj.main import serve  # noqa: E402
from rimj.records.writer import RecordWriter  # noqa: E402
from rimj.server import ws_frame  # noqa: E402
from rimj.session.match import auto_choice  # noqa: E402

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
SEED = int(os.environ.get("RIMJ_E2E_SEED", "20261214"))
FRAME_TIMEOUT = 15.0
TOTAL_TIMEOUT = 120.0


def log(message):
    print(message, flush=True)


class WsClient:
    """最小 WS 客户端：握手 + 帧收发（服务端帧不带掩码）。"""

    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=FRAME_TIMEOUT)
        self.sock.settimeout(FRAME_TIMEOUT)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        request = (
            "GET / HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\n"
            "Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n" % (port, key)
        )
        self.sock.sendall(request.encode("ascii"))
        buffer = b""
        while b"\r\n\r\n" not in buffer:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise AssertionError("handshake closed")
            buffer += chunk
        header, self.pending = buffer.split(b"\r\n\r\n", 1)
        expected = base64.b64encode(
            hashlib.sha1((key + WS_GUID).encode("ascii")).digest()
        ).decode("ascii")
        assert header.startswith(b"HTTP/1.1 101"), "upgrade status=%r" % (header.split(b"\r\n")[0],)
        assert expected.encode("ascii") in header, "bad Sec-WebSocket-Accept"
        self.decoder = ws_frame.FrameDecoder(expect_masked=False)
        self.queue = []

    def send(self, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.sock.sendall(ws_frame.encode(ws_frame.OPCODE_TEXT, data, mask=True))

    def next_message(self, deadline):
        while not self.queue:
            if time.time() > deadline:
                raise AssertionError("no downstream frame within %.0fs" % TOTAL_TIMEOUT)
            frames = self.decoder.feed(self.pending)
            self.pending = b""
            if frames:
                for frame in frames:
                    self.queue.append(json.loads(frame.payload.decode("utf-8")))
                break
            self.pending = self.sock.recv(65536)
            if not self.pending:
                raise AssertionError("connection closed before end")
        return self.queue.pop(0)

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


def main():
    records_root = os.environ.get("RIMJ_RECORDS_DIR") or tempfile.mkdtemp(prefix="rimj-ws-")
    bridge_bin = default_bridge_bin()
    writer = RecordWriter(records_root, SEED, "majsoul").open()
    config = Config(
        port=0,
        seed=SEED,
        preset="majsoul",
        players=["human", "random", "random", "random"],
        records_dir=records_root,
        bridge_bin=bridge_bin,
    )
    # 生产路径：不给 human_policy → serve 内建 HumanGateway，真人座位阻塞等 WS 上行。
    httpd, match, worker = serve(config, writer=writer)
    log("[ws-e2e] serving http://127.0.0.1:%d (production path: no ScriptedHuman)" % (httpd.port,))
    client = WsClient(httpd.port)
    try:
        deadline = time.time() + TOTAL_TIMEOUT
        welcome = client.next_message(deadline)
        assert welcome.get("type") == "welcome", "first frame=%r" % (welcome,)
        assert welcome.get("seat") == 0, "seat=%r" % (welcome.get("seat"),)
        token = welcome.get("seat_token")
        assert isinstance(token, str) and len(token) >= 16, "seat_token missing: %r" % (token,)
        log("[ws-e2e] welcome seat=%d schema=%s token=%s…" % (welcome["seat"], welcome.get("schema_version"), token[:8]))

        decisions = 0
        views = 0
        hints = 0
        first_view_seen = False
        while True:
            message = client.next_message(deadline)
            kind = message.get("type")
            if kind == "view":
                views += 1
                if message.get("data"):
                    first_view_seen = True
                continue
            if kind == "hint":
                hints += 1
                continue
            if kind == "ack":
                continue
            if kind == "error":
                raise AssertionError("unexpected error frame: %r" % (message,))
            if kind == "end":
                assert message.get("state") == "finished", "end state=%r" % (message.get("state"),)
                log("[ws-e2e] end state=%s steps=%s commit_seq=%s invariant_seq=%s"
                    % (message.get("state"), message.get("steps"),
                       message.get("commit_seq"), message.get("invariant_seq")))
                break
            if kind != "options":
                raise AssertionError("unknown downstream frame: %r" % (message,))
            decisions += 1
            actions = message.get("actions") or []
            assert actions, "options frame without actions: %r" % (message,)
            view = message.get("view")
            assert view and view.get("hand") is not None, "options frame without view: %r" % (view,)
            if not first_view_seen:
                first_view_seen = True
            if decisions <= 3 or decisions % 100 == 0:
                log("[ws-e2e] #%d window=%d actions=%d -> 等客户端 choose（服务端阻塞中）"
                    % (decisions, message.get("window"), len(actions)))
            client.send({
                "type": "choose",
                "window": message.get("window"),
                "seat_token": token,
                "action": auto_choice(actions),
            })
            if decisions == 1:
                log("[ws-e2e] #1 sent choose action=%r" % (auto_choice(actions),))

        worker.join(timeout=60)
        assert match.state == "finished", "session state=%r failure=%s/%s" % (
            match.state, match.failure_code, match.failure_detail)
        assert match.invariant_failures == 0, "invariant failures=%d" % (match.invariant_failures,)
        assert first_view_seen, "never received a view"
        assert decisions > 50, "too few human decisions: %d" % (decisions,)
        log("[ws-e2e] RESULT: PASS decisions=%d views=%d hints=%d commit_seq=%d invariant_seq=%d"
            % (decisions, views, hints, match.commit_seq, match.invariant_seq))
        return 0
    finally:
        client.close()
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
    except Exception as error:
        print("FAIL (%s): %s" % (type(error).__name__, error), file=sys.stderr)
        sys.exit(1)
