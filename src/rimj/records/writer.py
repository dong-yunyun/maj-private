"""记录写入（F-070 / FP-040）。

布局：`<records_root>/<seed>/` 下 `meta.json` + `events.jsonl` + `settlement.json`。
纪律：
  * **不含任何真人身份信息**（无账号 / IP / 昵称）；
  * 每次追加都 `flush`；任何写失败一律抛 `RecordWriteFailed`（终止性 `RECORD_WRITE_FAILED`），
    **不允许**出现「可玩但不可复盘」的中间态；
  * `settlement.json` / `meta.json` 用 tmp + `os.replace` 原子替换。
"""

import json
import os

EVENTS_NAME = "events.jsonl"
META_NAME = "meta.json"
SETTLEMENT_NAME = "settlement.json"
SNAPSHOT_NAME = "snapshot.json"
GODMODE_NAME = "godmode.jsonl"


class RecordWriteFailed(Exception):
    code = "RECORD_WRITE_FAILED"

    def __init__(self, detail):
        super().__init__("%s: %s" % (self.code, detail))
        self.detail = detail


class RecordWriter:
    def __init__(self, root, seed, preset):
        self.root = root
        self.seed = seed
        self.preset = preset
        self.directory = os.path.join(root, str(seed))
        self._events = None

    def open(self):
        try:
            os.makedirs(self.directory, exist_ok=True)
            self._events = open(os.path.join(self.directory, EVENTS_NAME), "w", encoding="utf-8")
        except OSError as error:
            raise RecordWriteFailed("open events.jsonl: %r" % (error,)) from error
        return self

    def append(self, line):
        try:
            if self._events is None:
                raise OSError("events.jsonl is not open")
            self._events.write(json.dumps(line, ensure_ascii=False, separators=(",", ":")) + "\n")
            self._events.flush()
        except OSError as error:
            raise RecordWriteFailed("append events.jsonl: %r" % (error,)) from error

    def append_line(self, line):
        """原样追加一行引擎 `RecordLine` JSONL（桥接已编码，含换行；**不改写格式**）。"""
        try:
            if self._events is None:
                raise OSError("events.jsonl is not open")
            text = line if line.endswith("\n") else line + "\n"
            self._events.write(text)
            self._events.flush()
        except OSError as error:
            raise RecordWriteFailed("append events.jsonl: %r" % (error,)) from error

    def append_godmode(self, entry):
        """上帝视角留痕（REQ-903）：独立 `godmode.jsonl`，不进 events.jsonl 事件流。"""
        target = os.path.join(self.directory, GODMODE_NAME)
        try:
            with open(target, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")
                handle.flush()
        except OSError as error:
            raise RecordWriteFailed("append godmode.jsonl: %r" % (error,)) from error

    def _write_atomic(self, name, payload):
        target = os.path.join(self.directory, name)
        temporary = target + ".tmp"
        try:
            os.makedirs(self.directory, exist_ok=True)
            with open(temporary, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, target)
        except OSError as error:
            raise RecordWriteFailed("write %s: %r" % (name, error)) from error

    def write_meta(self, payload):
        self._write_atomic(META_NAME, payload)

    def write_settlement(self, payload):
        self._write_atomic(SETTLEMENT_NAME, payload)

    def write_snapshot(self, payload):
        self._write_atomic(SNAPSHOT_NAME, payload)

    def snapshot_path(self):
        return os.path.join(self.directory, SNAPSHOT_NAME)

    def close(self):
        if self._events is not None:
            try:
                self._events.flush()
                self._events.close()
            except OSError as error:
                raise RecordWriteFailed("close events.jsonl: %r" % (error,)) from error
            finally:
                self._events = None

    def paths(self):
        return {
            "directory": self.directory,
            "events": os.path.join(self.directory, EVENTS_NAME),
            "meta": os.path.join(self.directory, META_NAME),
            "settlement": os.path.join(self.directory, SETTLEMENT_NAME),
            "snapshot": os.path.join(self.directory, SNAPSHOT_NAME),
            "godmode": os.path.join(self.directory, GODMODE_NAME),
        }
