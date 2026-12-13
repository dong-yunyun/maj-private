"""U2（澄清件 §2 定义）：跟随视角下机器座位手牌必须是遮蔽占位（REQ-701）。

与 V4 的分工：V4 断言「跟随模式的占位张数沿用真实张数与未知张数不编造」；**U2 断言的是
「跟随视角的对手集合与遮蔽契约」**——四个座位逐个跟随一次，对手集合必须恰为其余三家、
每家都 `masked=True`、占位张数与 `concealed_count` 一一相等，并且**真实牌面不得出现在
对手区域**（用可区分的牌面探针）。断言共享 `_fixture.assert_masked_opponents()`（F-059）。
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import assert_masked_opponents, sample_view  # noqa: E402
from rimj.view import spectator  # noqa: E402

#: 只出现在**本人**手里的探针牌面；它不得出现在任何对手的占位里。
PROBE_TILES = ["9m", "9p", "9s", "7z"]


def main():
    for viewer in range(4):
        view = sample_view(seat=viewer)
        view["hand"] = list(PROBE_TILES) + ["1m"] * 9
        counts = {seat: 13 + (seat % 2) for seat in range(4) if seat != viewer}
        follow = spectator.follow(view, seat=viewer, concealed_counts=counts)

        assert follow["mode"] == "follow", "mode=%r" % (follow.get("mode"),)
        assert follow["follow_seat"] == viewer, "follow_seat=%r" % (follow.get("follow_seat"),)
        seen = {item["seat"] for item in follow["opponents"]}
        assert seen == set(counts), (
            "座位 %d 的对手集合必须恰为其余三家: %r != %r" % (viewer, seen, set(counts)))
        assert follow["view"]["hand"] == view["hand"], "本人手牌必须保持真实"

        assert_masked_opponents(follow, expected_counts=counts)

        # 真实牌面探针：对手区域不得出现本人手里的可区分牌面。
        opponents_blob = json.dumps(follow["opponents"], ensure_ascii=False)
        for tile in PROBE_TILES:
            assert '"%s"' % tile not in opponents_blob, (
                "座位 %d 的对手区域泄漏了真实牌面 %r: %r"
                % (viewer, tile, opponents_blob[:160]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
