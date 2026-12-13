"""V1 隔离：视图投影不包含他家手牌（REQ-302 / REQ-603）。

遮蔽断言统一走 `_fixture.assert_masked_opponents()`（F-059：消除 4 处等价重复，
占位符统一取 `rimj.view.masking.MASK_TILE`）。
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import assert_masked_opponents, sample_view  # noqa: E402
from rimj.view import spectator  # noqa: E402


def main():
    view = sample_view(seat=0)
    follow = spectator.follow(view, seat=0, concealed_counts={1: 13, 2: 13, 3: 14})
    assert follow["view"]["hand"] == view["hand"], "本人手牌必须保持真实"
    counts = assert_masked_opponents(follow, expected_counts={1: 13, 2: 13, 3: 14})
    assert counts == {1: 13, 2: 13, 3: 14}, "遮蔽张数=%r" % (counts,)
    # 序列化后不得出现任何真实牌串之外的“他家手牌”结构。
    wire = json.dumps(follow, ensure_ascii=False)
    assert '"hand"' in wire, "本人手牌应仍在（仅他家被遮蔽）"
    assert "concealedHand" not in wire and "wall_order" not in wire
    return 0


if __name__ == "__main__":
    sys.exit(main())
