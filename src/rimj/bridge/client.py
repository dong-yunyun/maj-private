"""桥接客户端（F-049/F-050 / design-p2 §3.1）。

约束：
  * 常驻子进程 + 管道 stdio，**单行 JSONL 往返**，UTF-8、无缩进；
  * 请求-响应**严格单飞**（一把锁保证同时只有 1 个在途请求）；
  * 子进程崩溃 → 等待方立刻得到 `BRIDGE_UNAVAILABLE`，**不自动重启**（人工重启后由快照恢复）；
  * `invariant{}` 只读转发，**不复算、不改写**。
"""

import json
import queue
import subprocess
import threading

DEFAULT_TIMEOUT_MS = 2000
MAX_LINE_BYTES = 4096


class BridgeUnavailable(Exception):
    """桥接进程不可用（EOF / 超时 / 崩溃）。码固定为 `BRIDGE_UNAVAILABLE`。"""

    code = "BRIDGE_UNAVAILABLE"

    def __init__(self, detail):
        super().__init__("%s: %s" % (self.code, detail))
        self.detail = detail


class BridgeClient:
    """JSONL 单飞客户端。线程安全（内部一把锁 + 一个读线程）。"""

    def __init__(self, argv, timeout_ms=DEFAULT_TIMEOUT_MS):
        self._argv = list(argv)
        self._timeout_ms = timeout_ms
        self._process = None
        self._reader = None
        self._lines = queue.Queue()
        self._lock = threading.Lock()
        self._id = 0
        self._closed = False

    # ---- 生命周期 -------------------------------------------------
    def start(self):
        if self._process is not None:
            return self
        self._process = subprocess.Popen(
            self._argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        self._reader = threading.Thread(target=self._pump, name="bridge-reader", daemon=True)
        self._reader.start()
        return self

    def _pump(self):
        stream = self._process.stdout
        try:
            for line in stream:
                self._lines.put(line)
        except Exception:
            pass
        finally:
            self._lines.put(None)  # EOF 哨兵

    def alive(self):
        return self._process is not None and self._process.poll() is None

    def close(self):
        if self._closed:
            return
        self._closed = True
        process = self._process
        if process is None:
            return
        try:
            if process.poll() is None and process.stdin is not None:
                process.stdin.close()
            process.wait(timeout=2)
        except Exception:
            try:
                process.kill()
            except Exception:
                pass

    # ---- 请求 -----------------------------------------------------
    def request(self, message, timeout_ms=None):
        """发送一条请求并返回解析后的响应字典（`t=error` 也原样返回，由上层决定处置）。"""
        if not self.alive():
            raise BridgeUnavailable("bridge process is not running")

        timeout = (timeout_ms if timeout_ms is not None else self._timeout_ms) / 1000.0
        with self._lock:
            self._id += 1
            message = dict(message)
            message["id"] = self._id
            payload = json.dumps(message, ensure_ascii=False, separators=(",", ":")) + "\n"
            if len(payload.encode("utf-8")) > MAX_LINE_BYTES:
                raise BridgeUnavailable("request line exceeds %d bytes" % (MAX_LINE_BYTES,))
            try:
                self._process.stdin.write(payload)
                self._process.stdin.flush()
            except Exception as error:
                raise BridgeUnavailable("write failed: %r" % (error,)) from error

            try:
                line = self._lines.get(timeout=timeout)
            except queue.Empty:
                raise BridgeUnavailable("no response within %d ms" % (timeout_ms or self._timeout_ms))
            if line is None:
                raise BridgeUnavailable("bridge closed its stdout (EOF); manual restart required")

            try:
                response = json.loads(line)
            except ValueError as error:
                raise BridgeUnavailable("malformed response line: %r" % (error,)) from error
            return response

    # ---- 便捷封包 -------------------------------------------------
    def new_game(self, seed, preset="majsoul", mode="four_player", players=None):
        return self.request(
            {
                "t": "new",
                "seed": int(seed),
                "preset": preset,
                "mode": mode,
                "players": list(players or ["human", "random", "random", "random"]),
            }
        )

    def wall(self, window_id, round_index, source="seed", sequence=None):
        message = {
            "t": "wall",
            "window_id": int(window_id),
            "round_index": int(round_index),
            "source": source,
        }
        if sequence is not None:
            message["sequence"] = sequence
        return self.request(message)

    def submit(self, window_id, seat, choice_text=None, choice_index=None):
        message = {"t": "submit", "window_id": int(window_id), "seat": int(seat)}
        if choice_text is not None:
            message["choice_text"] = choice_text
        if choice_index is not None:
            message["choice_index"] = int(choice_index)
        return self.request(message)

    def view(self, seat, kind="player"):
        return self.request({"t": "view", "seat": int(seat), "kind": kind})

    def options(self, seat):
        return self.request({"t": "options", "seat": int(seat)})

    def snapshot(self, commit_seq=0, round_index=0):
        """IF-B08：导出引擎快照（响应 `snapshot{commit_seq,round_index,digest,state}`）。"""
        return self.request(
            {"t": "snapshot", "commit_seq": int(commit_seq), "round_index": int(round_index)},
            timeout_ms=20000,
        )

    def restore(self, path, expect_digest=None, seed=0):
        """IF-B09：从 `snapshot.json` 恢复（单行 ≤4096，故传路径而非内联 state）。"""
        message = {"t": "restore", "path": str(path), "seed": int(seed)}
        if expect_digest is not None:
            message["expect_digest"] = str(expect_digest)
        return self.request(message, timeout_ms=20000)

    def fingerprint(self):
        """IF-B10：当前状态指纹（hex64）。"""
        return self.request({"t": "fingerprint"})

    def replay(self, path, step):
        """IF-B11：从 `events.jsonl`（引擎 RecordLine）重放到第 `step` 步并返回该步指纹。"""
        return self.request({"t": "replay", "path": str(path), "step": int(step)}, timeout_ms=30000)

    def ping(self):
        return self.request({"t": "ping"})
