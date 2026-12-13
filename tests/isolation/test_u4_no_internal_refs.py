"""U4 界面信息边界：前端载荷不得含引擎内部字段（REQ-701 / R1 的界面侧）。"""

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
