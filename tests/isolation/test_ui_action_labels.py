"""界面附加项：动作标签与提示开关（REQ-304/REQ-605）。

**编号纪律（F-055）**：本文件不承担澄清件 U 编号（U 系列见 `test_u*.py` 中的定义载体），
按内容命名（随本次提交重命名为 `test_ui_action_labels.py`）。
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import sample_view  # noqa: E402
from rimj.view import ui_model  # noqa: E402


def main():
    assert ui_model.label("dahai 1m") == "打 1m"
    assert ui_model.label("tsumo") == "自摸"
    assert ui_model.label("ron") == "荣和"
    assert ui_model.label("riichi") == "立直"
    assert ui_model.label("pon") == "碰"
    assert ui_model.label("kita") == "拔北"
    assert ui_model.label("") == "" and ui_model.label(None) == ""

    actions = ["dahai 1m", "tsumo"]
    on = ui_model.build(sample_view(), legal_actions=actions, hint_on=True,
                        shanten=2, waits=["3m"])
    off = ui_model.build(sample_view(), legal_actions=actions, hint_on=False,
                         shanten=2, waits=["3m"])
    # 提示开关不得改变合法动作集。
    assert on["legal_actions"] == off["legal_actions"] == actions
    assert on["action_labels"] == ["打 1m", "自摸"]
    assert on["hint"]["shanten"] == 2 and on["hint"]["waits"] == ["3m"]
    assert off["hint"]["shanten"] is None and off["hint"]["waits"] == []
    return 0


if __name__ == "__main__":
    sys.exit(main())
