"""阶段标记日志（F-079 / design-p2 §12.2）。

四个阶段标记固定为 `[bridge]` `[invariant]` `[recheck]` `[record]`，**只写日志、不参与裁决**。
`/healthz` 的字段装配也收在这里（单一来源）：router 只调用 `healthz_payload()`，
不再自己拼字段，避免「日志口径」与「健康检查口径」两处漂移。
"""

import json
import threading

#: 允许的阶段标记（顺序即文档顺序）。
STAGE_TAGS = ("bridge", "invariant", "recheck", "record")

_lock = threading.Lock()


def emit(stage, message, **fields):
    """写一行 `[stage] message key=value ...`（值用 JSON 编码，保证可解析）。"""
    if stage not in STAGE_TAGS:
        raise ValueError("unknown telemetry stage: %r" % (stage,))
    line = "[%s] %s" % (stage, message)
    if fields:
        pairs = " ".join(
            "%s=%s" % (key, json.dumps(value, ensure_ascii=False)) for key, value in sorted(fields.items())
        )
        line = "%s %s" % (line, pairs)
    with _lock:
        print(line, flush=True)


def healthz_payload(provider, config):
    """`/healthz` 的**唯一**字段装配点（字段名即对外契约）。"""
    return {
        "engine_ready": True,
        "seat": 0,
        "commit_seq": getattr(provider, "commit_seq", 0) if provider else 0,
        "invariant_seq": getattr(provider, "invariant_seq", 0) if provider else 0,
        "bridge_pid": getattr(provider, "bridge_pid", None) if provider else None,
        "uptime_s": getattr(provider, "uptime_s", 0) if provider else 0,
        "preset": getattr(config, "preset", None),
        "seed": getattr(config, "seed", None),
        "schema_version": 1,
        "telemetry": {"stages": list(STAGE_TAGS)},
    }
