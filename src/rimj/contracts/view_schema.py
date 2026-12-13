"""PlayerViewV1 契约（F-047 / design-p2 §3.8 / F-041）。

`VIEW_FIELDS` 的**单一来源**是
`engine-bridge/contracts/player_view_v1.fields.json`（字段名 + 顺序）。
Rust 侧 `engine-bridge/src/project.rs::PLAYER_VIEW_FIELDS` 在编译期 `include_str!` 同一份 JSON
并由 `contract_tests` 逐字对拍；`tests/isolation/check_static.py` 的 `R8` 在 lint 槽再做一次
跨语言断言（JSON == Rust 常量 == 本模块运行时 `VIEW_FIELDS`），三处不得各自维护副本。

放在 `engine-bridge/contracts/` 而非 `src/rimj/contracts/` 的原因：构建走 TMP 镜像，
镜像只复制 `engine-bridge/{Cargo.toml,src,tests,examples,contracts}`；Rust 侧若引用仓库根
的文件会出现「仓库一份、镜像一份」的双来源。故 JSON 跟随 crate 走，Python 按仓库根定位同一份。
"""

import json
import os

SCHEMA_VERSION = 1

#: 契约 JSON（仓库根相对路径）。
CONTRACT_JSON = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..",
    "..",
    "..",
    "engine-bridge",
    "contracts",
    "player_view_v1.fields.json",
))


def _load_fields():
    with open(CONTRACT_JSON, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    fields = tuple(payload["fields"])
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise RuntimeError("player_view contract schema_version=%r" % (payload.get("schema_version"),))
    if len(fields) != 22 or len(set(fields)) != 22:
        raise RuntimeError("player_view contract must list 22 unique fields")
    return fields


#: 22 个字段，顺序即下发顺序（从契约 JSON 读取，不再手抄）。
VIEW_FIELDS = _load_fields()


class ViewSchemaError(Exception):
    """视图不符合 PlayerViewV1 契约。"""


def assert_schema_version(view):
    """校验 `schema_version`；只支持 v1，其余显式拒绝（不做 V0 兼容）。"""
    version = view.get("schema_version")
    if version != SCHEMA_VERSION:
        raise ViewSchemaError(
            "unsupported schema_version: %r (expected %r)" % (version, SCHEMA_VERSION)
        )


def validate_view(view):
    """双向相等校验：字段集合必须**恰好**等于 22 个白名单字段。"""
    if not isinstance(view, dict):
        raise ViewSchemaError("view must be a dict, got %r" % (type(view).__name__,))
    assert_schema_version(view)
    actual = set(view)
    expected = set(VIEW_FIELDS)
    missing = expected - actual
    extra = actual - expected
    if missing or extra:
        raise ViewSchemaError(
            "view field mismatch: missing=%s extra=%s"
            % (sorted(missing), sorted(extra))
        )
    return None
