"""U6 界面信息边界：每个座位只见自己的手牌（REQ-603 / REQ-701）。"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import sample_view  # noqa: E402
from rimj.view import spectator  # noqa: E402


def main():
    for seat in range(4):
        view = sample_view(seat=seat)
        follow = spectator.follow(view, seat=seat,
                                  concealed_counts={s: 13 for s in range(4) if s != seat})
        assert follow["view"]["hand"] == view["hand"], "座位 %d 看不到自己的手牌" % (seat,)
        assert follow["view"]["seat"] == seat
        seen = {item["seat"] for item in follow["opponents"]}
        assert seen == {s for s in range(4) if s != seat}, "对手集合错误: %r" % (seen,)
        for item in follow["opponents"]:
            assert item["tiles"] == ["?"] * 13, "座位 %d 的对手手牌未遮蔽" % (seat,)
            assert "hand" not in item
    return 0


if __name__ == "__main__":
    sys.exit(main())
