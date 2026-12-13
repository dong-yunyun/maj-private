"""界面附加项：can_undo 恒 False、无撤销入口（REQ-304）。

**编号纪律（F-055）**：本文件不承担澄清件 U1~U6 的任何编号——U 系列的定义载体是
`test_u1_player_payload_boundary.py` / `test_u2_follow_masking.py` /
`test_u3_godmode_submit_rejected.py` / `test_u4_replay_step_view.py` /
`test_u5_illegal_action_state.py` / `test_u6_no_engine_refs.py`。
本文件按内容命名（随本次提交重命名为 `test_ui_can_undo.py`）。
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import sample_view  # noqa: E402
from rimj.view import ui_model  # noqa: E402


def main():
    model = ui_model.build(sample_view(), legal_actions=["dahai 1m", "tsumo"])
    assert model["can_undo"] is False, "can_undo 必须恒 False"
    assert all("撤" not in label and "undo" not in label for label in model["action_labels"]), (
        "动作标签里不得出现撤销入口: %r" % (model["action_labels"],))
    # 非法动作不进入 UIModel 的合法集。
    forced = ui_model.build(sample_view(), legal_actions=["dahai 9z"])
    assert forced["legal_actions"] == ["dahai 9z"], "UIModel 只透传、不裁决"
    return 0


if __name__ == "__main__":
    sys.exit(main())
