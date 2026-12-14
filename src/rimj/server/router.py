"""HTTP 静态与路由（F-061/F-064 / IF-H01~H06 / FP-016）。

路由：`/`（index.html）、`/assets/<相对路径>`（映射到 `web/` 根，如 `/assets/css/tiles.css` →
`web/css/tiles.css`）、`/healthz`、`/replay/list`、`/replay/<seed>`、`/replay/<seed>?step=n`；
非 GET 的 `/replay/*` 与一切 POST → **405**；不存在的 seed → **404 + `REPLAY_NOT_FOUND`**。
端口占用 → 抛 `PortInUse`，由 `main` 以非 0 退出并提示换端口。
"""

import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from rimj import telemetry

RECORDS_EVENTS = "events.jsonl"
RECORDS_META = "meta.json"
RECORDS_SETTLEMENT = "settlement.json"

#: seed 白名单（**只允许纯数字、≤12 位**）：拒绝 `..`、绝对路径、URL 编码与分隔符绕过。
#: 用 `\Z` 而非 `$`：`$` 会放过尾随换行（`"2026\n"` 也算匹配）。
SEED_PATTERN = re.compile(r"^[0-9]{1,12}\Z")

MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
}


class PortInUse(Exception):
    code = "PORT_IN_USE"

    def __init__(self, port):
        super().__init__("%s: port %d is in use; use -Port to pick another" % (self.code, port))
        self.port = port


def _read_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def list_replays(records_dir):
    """只列三件齐全的目录（`IF-H03` / `reader.list_matches` 口径）。"""
    if not os.path.isdir(records_dir):
        return []
    entries = []
    for name in sorted(os.listdir(records_dir)):
        directory = os.path.join(records_dir, name)
        if not os.path.isdir(directory):
            continue
        events = os.path.join(directory, RECORDS_EVENTS)
        meta = os.path.join(directory, RECORDS_META)
        settlement = os.path.join(directory, RECORDS_SETTLEMENT)
        if not (os.path.exists(events) and os.path.exists(meta) and os.path.exists(settlement)):
            continue
        payload = {
            "seed": int(name) if name.isdigit() else name,
            "has_settlement": True,
            "has_godmode": os.path.exists(os.path.join(directory, "godmode.jsonl")),
            "steps": 0,
        }
        try:
            meta_payload = _read_json(meta)
            payload["preset"] = meta_payload.get("preset")
            payload["started_at"] = meta_payload.get("started_at")
        except (OSError, ValueError):
            pass
        try:
            payload["steps"] = _read_json(settlement).get("steps", 0)
        except (OSError, ValueError):
            pass
        entries.append(payload)
    return entries


def load_replay(records_dir, seed):
    seed_text = str(seed)
    # 第二道防线：即使调用方没做白名单，也不允许 seed 参与路径穿越。
    if not SEED_PATTERN.match(seed_text):
        return None
    directory = os.path.join(records_dir, seed_text)
    if not os.path.isdir(directory):
        return None
    meta_path = os.path.join(directory, RECORDS_META)
    events_path = os.path.join(directory, RECORDS_EVENTS)
    settlement_path = os.path.join(directory, RECORDS_SETTLEMENT)
    if not all(os.path.exists(p) for p in (meta_path, events_path, settlement_path)):
        return None
    events = []
    with open(events_path, "r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    return {
        "meta": _read_json(meta_path),
        "events": events,
        "settlement": _read_json(settlement_path),
    }


def make_handler(config, status_provider=None, web_root=None, replay_verifier=None):
    """构造 handler；`status_provider` 只需提供 `invariant_seq` 等只读字段（鸭子类型）。

    `replay_verifier(seed, step) -> (ok, actual_digest, expected_digest) | None`：
    由 `main.serve` 注入（起独立桥接进程重放 `events.jsonl` 到第 n 步并与 `replay_chain` 对账）。
    `None` 表示该记录没有链证据（旧记录），如实标 `chain_state=absent`，**不冒充通过**。
    """

    root = web_root or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))))), "web")

    class Handler(BaseHTTPRequestHandler):
        server_version = "rimj/0.1"
        # RFC6455 要求 Upgrade 走 HTTP/1.1；默认是 HTTP/1.0，会让握手状态行不正确。
        protocol_version = "HTTP/1.1"
        # 升级后由 `main.make_upgrade_handler` **接管裸 socket**：`rfile` 若带缓冲
        # （默认 rbufsize=-1），已预读的字节会留在缓冲里、`connection.recv` 再也读不到，
        # 表现为「客户端已发帧但服务端一直等」；wfile 同理必须是直写。两者都关缓冲。
        rbufsize = 0
        wbufsize = 0

        def log_message(self, fmt, *args):  # 静默：日志走 telemetry，不污染 stderr
            return

        # ---- 响应助手 --------------------------------------------
        def _send_json(self, status, payload):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", MIME[".json"])
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_file(self, path):
            if not os.path.isfile(path):
                self._send_json(404, {"type": "error", "code": "REPLAY_NOT_FOUND", "detail": path})
                return
            extension = os.path.splitext(path)[1].lower()
            with open(path, "rb") as handle:
                body = handle.read()
            self.send_response(200)
            self.send_header("Content-Type", MIME.get(extension, "application/octet-stream"))
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _forbidden_traversal(self, candidate, base):
            resolved = os.path.normcase(os.path.abspath(candidate))
            base_resolved = os.path.normcase(os.path.abspath(base))
            try:
                return os.path.commonpath([resolved, base_resolved]) != base_resolved
            except ValueError:
                return True

        # ---- 路由 ------------------------------------------------
        def do_POST(self):
            # POST 一律 405（IF-H06 口径）。
            self._send_json(405, {"type": "error", "code": "METHOD_NOT_ALLOWED", "detail": "POST not allowed"})

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)

            # WebSocket Upgrade：交给服务器的 upgrade_handler（批次 6 串联 ws_server）。
            if self.headers.get("Upgrade", "").lower() == "websocket":
                handler = getattr(self.server, "upgrade_handler", None)
                if handler is None:
                    self._send_json(426, {"type": "error", "code": "PROTOCOL_ERROR",
                                          "detail": "websocket upgrade not enabled"})
                    return
                handler(self)
                return

            if path in ("/", "/index.html"):
                self._send_file(os.path.join(root, "index.html"))
                return

            if path.startswith("/assets/"):
                # 剥掉 `/assets/` 前缀再映射到 web 根：`/assets/css/tiles.css` → `<root>/css/tiles.css`。
                relative = unquote(path[len("/assets/"):])
                candidate = os.path.join(root, relative.replace("/", os.sep))
                if self._forbidden_traversal(candidate, root):
                    self._send_json(403, {"type": "error", "code": "FORBIDDEN", "detail": "path traversal"})
                    return
                self._send_file(candidate)
                return

            if path == "/healthz":
                self._send_json(200, telemetry.healthz_payload(status_provider, config))
                return

            if path == "/replay/list":
                self._send_json(200, list_replays(config.records_dir))
                return

            if path.startswith("/replay/"):
                seed = path[len("/replay/"):].strip("/")
                if not seed or not SEED_PATTERN.match(seed):
                    # F-045：`..`、绝对路径、URL 编码、额外的 `/` 一律按「不存在」处理。
                    self._send_json(404, {"type": "error", "code": "REPLAY_NOT_FOUND",
                                          "detail": "invalid seed"})
                    return
                data = load_replay(config.records_dir, seed)
                if data is None:
                    self._send_json(404, {"type": "error", "code": "REPLAY_NOT_FOUND", "detail": "seed %r" % (seed,)})
                    return
                step_values = query.get("step")
                if step_values:
                    try:
                        step = int(step_values[0])
                    except (TypeError, ValueError):
                        self._send_json(422, {"type": "error", "code": "REPLAY_MISMATCH", "detail": "bad step"})
                        return
                    events = data["events"]
                    settlement = data.get("settlement") or {}
                    chain = settlement.get("replay_chain") or {}
                    chain_steps = chain.get("steps") or []
                    # `step` = 第 n 个 message_processed（1..len(chain)），不是 JSONL 行号。
                    if step < 1 or step > len(chain_steps):
                        self._send_json(422, {"type": "error", "code": "REPLAY_MISMATCH",
                                              "detail": "step out of range"})
                        return
                    event_index = 2 * step
                    event = events[event_index] if event_index < len(events) else None
                    verification = None
                    if replay_verifier is not None:
                        try:
                            verification = replay_verifier(seed, step)
                        except Exception:
                            verification = None
                    if verification is None:
                        # 旧记录缺 replay_chain / 未接桥接：如实标 absent，绝不硬编码 True。
                        self._send_json(200, {
                            "n": step,
                            "N": len(chain_steps),
                            "event": event,
                            "chain_ok": False,
                            "chain_state": "absent",
                        })
                        return
                    chain_ok, actual, expected = verification
                    if not chain_ok:
                        self._send_json(422, {
                            "type": "error",
                            "code": "REPLAY_MISMATCH",
                            "detail": "replay digest mismatch",
                            "expected": expected,
                            "actual": actual,
                        })
                        return
                    self._send_json(200, {
                        "n": step,
                        "N": len(chain_steps),
                        "event": event,
                        "view": getattr(verification, "view", None),
                        "chain_ok": True,
                        "expected_digest": expected,
                        "actual_digest": actual,
                    })
                    return
                self._send_json(200, data)
                return

            self._send_json(404, {"type": "error", "code": "REPLAY_NOT_FOUND", "detail": path})

    return Handler


class _ExclusiveHTTPServer(ThreadingHTTPServer):
    """禁止端口复用：Windows 上 `HTTPServer.allow_reuse_address=1`（SO_REUSEADDR）会让
    第二个服务端成功绑定同一端口，必须关闭；同时 `daemon_threads = True` 保证 WS 线程
    不阻塞进程退出。"""

    daemon_threads = True
    allow_reuse_address = False
    allow_reuse_port = False


class RimjHttpServer:
    """`ThreadingHTTPServer` 包装：端口占用显式转 `PortInUse`（REQ-401）。"""

    daemon_threads = True

    def __init__(self, config, status_provider=None, web_root=None, replay_verifier=None):
        handler = make_handler(config, status_provider=status_provider, web_root=web_root,
                               replay_verifier=replay_verifier)
        try:
            self._httpd = _ExclusiveHTTPServer(("127.0.0.1", config.port), handler)
        except OSError as error:
            raise PortInUse(config.port) from error
        self._httpd.daemon_threads = True
        self.port = self._httpd.server_address[1]
        # `serving` 由 `serve_forever` 独占置位（直接用它起线程的调用方也自动一致）。
        self.serving = False

    def serve_forever(self):
        self.serving = True
        self._httpd.serve_forever()

    def shutdown(self):
        if self.serving:
            self.serving = False
            # 先让 serve_forever 退出，再关监听套接字；反过来会让 select 拿到已关闭的
            # socket（Windows：WinError 10038，线程里抛栈）。
            self._httpd.shutdown()
        self._httpd.server_close()
