"""V3 隔离：不含他家听牌/振听等推断信息（REQ-702 / design-p2 §9）。"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import sample_view  # noqa: E402
from rimj.view import ui_model  # noqa: E402


def main():
    view = sample_view()
    model = ui_model.build(view, legal_actions=["dahai 5p"], hint_on=True,
                           shanten=1, waits=["2m", "5m"])
    # 提示只属于**本人**；关闭提示后不保留任何推断值。
    off = ui_model.build(view, legal_actions=["dahai 5p"], hint_on=False,
                         shanten=1, waits=["2m", "5m"])
    assert off["hint"]["enabled"] is False
    assert off["hint"]["shanten"] is None and off["hint"]["waits"] == [], (
        "关闭提示后不得保留向听/待牌: %r" % (off["hint"],))
    wire = json.dumps(off, ensure_ascii=False)
    for token in ("opponent_shanten", "tenpai_seats", "waits_by_seat"):
        assert token not in wire, "他家推断字段泄漏: %r" % (token,)
    assert model["hint"]["shanten"] == 1, "本人提示可用"
    return 0


if __name__ == "__main__":
    sys.exit(main())
