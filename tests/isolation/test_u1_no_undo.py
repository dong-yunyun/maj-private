"""U1 界面信息边界：can_undo 恒 False、无撤销入口（REQ-603）。"""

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
