"""外部 MJAI 决策方（F-068 / REQ-503 / IF-P53）。

mjai JSONL 走 stdio 子进程。**崩溃隔离**：子进程崩溃只让该座位失效，
由 `registry` 决定替换（真人座位不适用接管），主进程不退出。
"""

import json
import subprocess


class BotCrashed(Exception):
    """外部决策方不可用（EOF / 非 0 退出 / 非法回复）。"""

    code = "BOT_CRASHED"

    def __init__(self, detail):
        super().__init__("%s: %s" % (self.code, detail))
        self.detail = detail


class ExternalBot:
    """mjai JSONL 子进程。`argv` 由调用方给出（便于测试注入）。"""

    def __init__(self, argv, timeout_ms=3000):
        self.argv = list(argv)
        self.timeout_ms = timeout_ms
        self._process = None

    def spawn(self):
        self._process = subprocess.Popen(
            self.argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        return self

    def alive(self):
        return self._process is not None and self._process.poll() is None

    def choose(self, options, deadline_ms=None):
        """给外部决策方发一条事件，等一条选择。崩溃/EOF 一律抛 `BotCrashed`。"""
        if not self.alive():
            raise BotCrashed("external bot is not running")
        event = {"type": "action_required", "options": list(options)}
        try:
            self._process.stdin.write(json.dumps(event, ensure_ascii=False) + "\n")
            self._process.stdin.flush()
            line = self._process.stdout.readline()
        except Exception as error:
            raise BotCrashed("stdio failed: %r" % (error,)) from error

        if line == "":
            raise BotCrashed("external bot closed its stdout (EOF)")
        try:
            reply = json.loads(line)
        except ValueError as error:
            raise BotCrashed("malformed reply: %r" % (error,)) from error

        choice = reply.get("choice") if isinstance(reply, dict) else None
        if choice not in options:
            raise BotCrashed("choice %r not in legal options" % (choice,))
        return choice

    def close(self):
        if self._process is None:
            return
        try:
            if self._process.poll() is None:
                self._process.stdin.close()
                self._process.wait(timeout=2)
        except Exception:
            try:
                self._process.kill()
            except Exception:
                pass
        finally:
            self._process = None
