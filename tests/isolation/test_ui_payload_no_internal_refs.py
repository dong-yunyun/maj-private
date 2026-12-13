"""界面载荷：前端载荷不得含引擎内部字段（REQ-603 / U6 的载荷侧）。

**编号纪律（F-055）**：本文件不承担澄清件 U4 定义（U4 = 复盘跳转逐字段一致，见
`test_u4_replay_step_view.py` 与 functional 的 TC-060），按内容命名（随本次提交重命名为
`test_ui_payload_no_internal_refs.py`）。源码侧（web/**）的同类断言见 `test_u6_no_engine_refs.py`。
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import sample_view  # noqa: E402
from rimj.view import spectator, ui_model  # noqa: E402

FORBIDDEN = ("invariant", "wall_order", "wallOrder", "concealedHand", "INVARIANT_SOURCE")


def main():
    payloads = [
        spectator.follow(sample_view(), seat=0, concealed_counts={1: 13}),
        spectator.god(sample_view(), seated_seats=[]),
        spectator.replay(sample_view()),
        ui_model.build(sample_view(), legal_actions=["dahai 5p"], hint_on=True,
                       shanten=0, waits=["5m"]),
    ]
    for payload in payloads:
        wire = json.dumps(payload, ensure_ascii=False)
        for token in FORBIDDEN:
            assert token not in wire, "内部字段泄漏到界面载荷: %r" % (token,)
        assert '"wall"' not in wire, "牌山不得出现在界面载荷"
    return 0


if __name__ == "__main__":
    sys.exit(main())
