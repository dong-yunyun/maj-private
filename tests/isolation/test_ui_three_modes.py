"""界面附加项：观战三模式与确认闸门（REQ-701 / REQ-702）。

**编号纪律（F-055）**：本文件不承担澄清件 U5 定义（U5 = 非法动作被拒后局面不变，见
`test_u5_illegal_action_state.py`），按内容命名（随本次提交重命名为
`test_ui_three_modes.py`）。
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import sample_view  # noqa: E402
from rimj.view import spectator  # noqa: E402


def main():
    modes = {spectator.MODE_FOLLOW, spectator.MODE_GOD, spectator.MODE_REPLAY}
    assert modes == {"follow", "god", "replay"}, "必须只有三种观战模式: %r" % (modes,)
    follow = spectator.follow(sample_view(), seat=0)
    god = spectator.god(sample_view(), seated_seats=[1])
    replay = spectator.replay(sample_view())
    assert (follow["mode"], god["mode"], replay["mode"]) == ("follow", "god", "replay")
    # 上帝视角必须显式确认，并回显已让座名单。
    assert god["requires_confirm"] is True and god["seated_seats"] == [1]
    assert spectator.GOD_CONFIRM_REQUIRED is True
    assert follow["banner"] and god["banner"] and replay["banner"]
    return 0


if __name__ == "__main__":
    sys.exit(main())
