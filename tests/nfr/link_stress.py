"""Q-006 第三档：WS 链路端到端 100 局 0 失败（REQ-805 / TC-050）。

与第一档（进程内直连引擎）、第二档（会话层、不含网络）的区别：本档**必须**走真实链路——
`serve()` 生产路径 + 真实 socket + RFC6455 帧 + 真人网关，因此它同时覆盖：

  * REQ-401 单命令启动后可被客户端连上；
  * REQ-405 上下行帧契约（welcome/options/view/ack/end 的字段都在真实链路上出现）；
  * REQ-504 1 真人 + 3 机器打完整局（每局都要收到 `end{state:"finished"}`）。

判据：100 局全部 finished 且 0 失败（不设延迟门槛——延迟由第二档判）。
记录不落盘（`writer=None`）：本档判的是链路，不判记录；REQ-901 的记录由功能用例覆盖。
"""

import argparse
import base64
import json
import os
import socket
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))

from rimj.config import Config, default_bridge_bin  # noqa: E402
from rimj import telemetry  # noqa: E402
from rimj.main import serve  # noqa: E402
from rimj.server import ws_frame  # noqa: E402
from rimj.session.match import auto_choice  # noqa: E402

# 产品每步两行阶段日志会把门禁日志顶到截断上限（EV-145 实测），本档静音（计数保留）。
EMITS = {"count": 0}


def _quiet_emit(stage, message, **fields):
    EMITS["count"] += 1
    return None


telemetry.emit = _quiet_emit

SOCKET_TIMEOUT = 30.0
DECISION_LIMIT = 20000


class WsClient:
    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=SOCKET_TIMEOUT)
        self.sock.settimeout(SOCKET_TIMEOUT)
        self.decoder = ws_frame.FrameDecoder(expect_masked=False)
        self.buffer = b""
        self.frames = []
        self._handshake(port)

    def _handshake(self, port):
        key = base64.b64encode(b"rimj-nfr-link").decode("ascii")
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

    def send(self, payload):
        text = json.dumps(payload, ensure_ascii=False)
        self.sock.sendall(ws_frame.encode(ws_frame.OPCODE_TEXT, text.encode("utf-8"), mask=True))

    def next_message(self, timeout=SOCKET_TIMEOUT):
        deadline = time.time() + timeout
        while True:
            # 队列优先：一次 recv 可能解出**多帧**，旧写法只取 frames[0] 会丢掉后续帧，
            # 表现为「等一帧已经到达的帧」→ 30s 超时（EV-152 的 8 次 failed 即此原因）。
            if self.frames:
                frame = self.frames.pop(0)
                if frame.opcode == ws_frame.OPCODE_CLOSE:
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
                return {"type": "__eof__"}
            self.buffer += chunk

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


def play_one(seed, bridge_bin):
    """跑一局：返回 (ok, detail)。"""
    config = Config(
        port=0,
        seed=seed,
        preset="majsoul",
        players=["human", "random", "random", "random"],
        records_dir=".",      # 不落盘：本档只判链路
        bridge_bin=bridge_bin,
    )
    httpd, match, worker = serve(config, writer=None)
    client = None
    try:
        client = WsClient(httpd.port)
        welcome = client.next_message()
        if welcome.get("type") != "welcome":
            return False, "首帧不是 welcome: %r" % (welcome,)
        token = welcome.get("seat_token")
        decisions = 0
        views = 0
        while decisions < DECISION_LIMIT:
            message = client.next_message()
            kind = message.get("type")
            if kind == "view":
                views += 1
                continue
            if kind in ("hint", "ack", "mode", "event"):
                continue
            if kind == "error":
                return False, "出现 error 帧: %r" % (message,)
            if kind == "end":
                if message.get("state") != "finished":
                    return False, "end state=%r" % (message.get("state"),)
                final = message.get("final_scores")
                if not isinstance(final, list) or len(final) != 4:
                    return False, "end.final_scores=%r" % (final,)
                break
            if kind != "options":
                return False, "未知下行帧: %r" % (message,)
            decisions += 1
            actions = message.get("actions") or []
            if not actions:
                return False, "options 帧无 actions: %r" % (message,)
            client.send({"type": "choose", "window": message.get("window"),
                         "seat_token": token, "action": auto_choice(actions)})
        else:
            return False, "步数超过上限 %d 仍未结束" % (DECISION_LIMIT,)
        worker.join(timeout=30)
        final_state = match.state
        # 引擎侧记录行（RecordBook）只在匹配到记录时才有；这里用引擎已有事件与 steps 作旁证，
        # 不强制要求记录行存在（writer=None）。
        if final_state != "finished":
            return False, "会话状态=%r code=%s detail=%s" % (
                final_state, match.failure_code, match.failure_detail)
        if match.invariant_failures:
            return False, "invariant_failures=%d" % (match.invariant_failures,)
        return True, "decisions=%d views=%d steps=%d commit_seq=%d invariant_seq=%d" % (
            decisions, views, match.steps, match.commit_seq, match.invariant_seq)
    finally:
        if client is not None:
            client.close()
        httpd.shutdown()
        try:
            match.client.close()
        except Exception:
            pass


def main(argv):
    parser = argparse.ArgumentParser(description="WS 链路百局压测（Q-006 第三档）")
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument("--seed-base", type=int, default=770000)
    parser.add_argument("--bridge", default=default_bridge_bin())
    args = parser.parse_args(argv)

    failures = []
    decisions_total = 0
    started = time.time()
    for index in range(args.games):
        seed = args.seed_base + index
        try:
            ok, detail = play_one(seed, args.bridge)
        except Exception as error:
            ok, detail = False, "exception %r" % (error,)
        if ok:
            decisions_total += int(detail.split("decisions=")[1].split()[0])
        else:
            failures.append({"seed": seed, "detail": detail})
            # 逐条立即写 stderr：日志被平台截断时仍能保住失败明细（EV-151 的教训）。
            print("[nfr-link] FAIL seed=%r %s" % (seed, detail), file=sys.stderr, flush=True)
        if (index + 1) % 10 == 0 or index + 1 == args.games:
            print("[nfr-link] %d/%d games, failures=%d, elapsed=%.1fs"
                  % (index + 1, args.games, len(failures), time.time() - started), flush=True)

    elapsed = time.time() - started
    print("[nfr-link-evidence] games=%d failures=%d decisions=%d elapsed_s=%.1f"
          % (args.games, len(failures), decisions_total, elapsed),
          file=sys.stderr, flush=True)
    if failures:
        for item in failures[:3]:
            print("[nfr-link] FAIL seed=%r %s" % (item["seed"], item["detail"]),
                  file=sys.stderr, flush=True)
        print("[nfr-link] RESULT: FAIL")
        return 1
    print("[nfr-link] RESULT: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
