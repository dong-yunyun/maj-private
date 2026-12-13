"""V4 隔离：观战跟随模式的遮蔽占位（REQ-302 / REQ-701）。

核心遮蔽断言统一走 `_fixture.assert_masked_opponents()`（F-059）；本文件只额外保留
「未知张数不得编造手牌」与 `placeholders()` 两条 V4 专属断言。
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import assert_masked_opponents, sample_view  # noqa: E402
from rimj.view import spectator  # noqa: E402
from rimj.view.masking import MASK_TILE, masked_player, placeholders  # noqa: E402


def main():
    view = sample_view(seat=1)
    expected = {0: 13, 2: 13, 3: 14}
    follow = spectator.follow(view, seat=1, concealed_counts=expected)
    assert follow["mode"] == "follow" and follow["read_only"] is False
    assert follow["follow_seat"] == 1
    assert_masked_opponents(follow, expected_counts=expected)
    # 未知张数不得编造手牌。
    unknown = masked_player(2, None)
    assert unknown["masked"] is True and unknown["concealed_count"] is None and unknown["tiles"] == []
    assert placeholders(3) == [MASK_TILE] * 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
