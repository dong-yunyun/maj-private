"""V1 隔离：视图投影不包含他家手牌（REQ-701 / design-p2 §9 U1）。"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import sample_view  # noqa: E402
from rimj.view import spectator  # noqa: E402


def main():
    view = sample_view(seat=0)
    follow = spectator.follow(view, seat=0, concealed_counts={1: 13, 2: 13, 3: 14})
    assert follow["view"]["hand"] == view["hand"], "本人手牌必须保持真实"
    for opponent in follow["opponents"]:
        assert opponent["masked"] is True, "他家必须遮蔽: %r" % (opponent,)
        assert "hand" not in opponent, "他家手牌字段不得下发: %r" % (opponent,)
        assert opponent["tiles"] == ["?"] * (opponent["concealed_count"] or 0), (
            "他家手牌必须是占位符: %r" % (opponent,))
    # 序列化后不得出现任何真实牌串之外的“他家手牌”结构。
    wire = json.dumps(follow, ensure_ascii=False)
    assert '"hand"' in wire, "本人手牌应仍在（仅他家被遮蔽）"
    assert "concealedHand" not in wire and "wall_order" not in wire
    return 0


if __name__ == "__main__":
    sys.exit(main())
