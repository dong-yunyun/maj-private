"""V2 隔离：视图投影不包含牌山（REQ-701 / design-p2 §9）。"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import sample_view  # noqa: E402
from rimj.contracts.view_schema import VIEW_FIELDS  # noqa: E402
from rimj.view import spectator  # noqa: E402

FORBIDDEN_KEYS = {"wall", "wall_order", "wall_tiles", "wall_sequence", "unseen"}


def walk_keys(value):
    if isinstance(value, dict):
        for key, child in value.items():
            yield key
            for nested in walk_keys(child):
                yield nested
    elif isinstance(value, list):
        for item in value:
            for nested in walk_keys(item):
                yield nested


def main():
    view = sample_view()
    # 22 字段白名单里没有任何牌山字段（牌山只以 wall_remaining 的「剩余张数」出现）。
    assert not (set(VIEW_FIELDS) & FORBIDDEN_KEYS), "视图白名单混入牌山字段"
    follow = spectator.follow(view, seat=0)
    leaked = sorted(set(walk_keys(follow)) & FORBIDDEN_KEYS)
    assert not leaked, "牌山字段泄漏: %r" % (leaked,)
    assert "wall_remaining" in walk_keys(follow), "剩余张数应保留（只公布张数）"
    assert view["wall_remaining"] == 70 and isinstance(view["wall_remaining"], int)
    json.dumps(follow, ensure_ascii=False)  # 必须可序列化
    return 0


if __name__ == "__main__":
    sys.exit(main())
