"""界面附加项：每个座位只见自己的手牌（REQ-603 的座位视角侧）。

**编号纪律（F-055）**：本文件不承担澄清件 U6 定义（U6 = 界面代码 0 处引用引擎内部对象，见
`test_u6_no_engine_refs.py`），按内容命名（随本次提交重命名为 `test_ui_private_seat.py`）。
遮蔽断言统一走 `_fixture.assert_masked_opponents()`（F-059）。
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import assert_masked_opponents, sample_view  # noqa: E402
from rimj.view import spectator  # noqa: E402


def main():
    for seat in range(4):
        view = sample_view(seat=seat)
        expected = {other: 13 for other in range(4) if other != seat}
        follow = spectator.follow(view, seat=seat, concealed_counts=expected)
        assert follow["view"]["hand"] == view["hand"], "座位 %d 看不到自己的手牌" % (seat,)
        assert follow["view"]["seat"] == seat
        seen = {item["seat"] for item in follow["opponents"]}
        assert seen == set(expected), "对手集合错误: %r" % (seen,)
        assert_masked_opponents(follow, expected_counts=expected)
    return 0


if __name__ == "__main__":
    sys.exit(main())
