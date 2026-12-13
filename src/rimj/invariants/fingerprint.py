"""视图/状态指纹（F-075）：只计算，不裁决、不写盘。

与桥接 `state_fp` 对账用；口径为「对规范化 JSON 取 SHA-256」，
与 Rust 侧 `record_out::digest_of` 同算法同顺序。
"""

import hashlib
import json

#: 指纹算法标识（写入记录与 settlement.json）。
FINGERPRINT_ALGO = "sha256-canonical-json"


def canonical(view):
    """规范化序列化：键排序、无多余空白、UTF-8。"""
    return json.dumps(view, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def of_view(view):
    """视图指纹（hex64）。"""
    digest = hashlib.sha256(canonical(view).encode("utf-8"))
    return digest.hexdigest()
