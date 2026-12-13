"""PlayerViewV1 契约（F-047 / design-p2 §3.8）。

`VIEW_FIELDS` 是 22 个字段名的**唯一真相**；Rust 侧 `engine-bridge/src/project.rs`
的 `PLAYER_VIEW_FIELDS` 必须与之逐项同名同序（跨语言同源，由 T-STATIC 的 R7 之外
另设对拍断言）。
"""

SCHEMA_VERSION = 1

#: 22 个字段，顺序即下发顺序。
VIEW_FIELDS = (
    "schema_version",
    "seat",
    "round_wind",
    "seat_wind",
    "round_no",
    "honba",
    "kyotaku",
    "scores",
    "wall_remaining",
    "hand",
    "drawn",
    "melds",
    "furiten",
    "riichi",
    "discards",
    "melds_public",
    "riichi_flags",
    "ippatsu_flags",
    "dora_indicators",
    "turn",
    "phase",
    "legal",
)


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
