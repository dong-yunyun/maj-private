"""U1（澄清件 §2 定义）：下发给界面的数据不含牌山与任何他家手牌（REQ-603）。

与 V1/V2 的分工：V1 断言「视图里没有他家手牌」、V2 断言「视图里没有牌山」；**U1 断言的是
「界面侧所有载荷」这个范围**——`PlayerViewV1`、`UIModel`、跟随视角载荷三者的键集合都必须
干净，并递归扫描键名（防嵌套塞入 `wall/wall_order/unseen` 等）。上帝视角载荷（含他家手牌）
只走观战通道，属 REQ-701 的设计例外，不在此断言范围内。

断言全部可证伪：把 `wall_order` 塞进任一载荷、或把某个对手改成 `masked=False`、
或让 `concealed_count` 与占位张数不一致，本用例立即失败。
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import assert_masked_opponents, sample_view  # noqa: E402
from rimj.view import spectator, ui_model  # noqa: E402

#: 牌山本体（含顺序/未见牌）与「他家手牌」的禁止字段名。
FORBIDDEN_KEYS = (
    "wall", "wall_order", "wall_tiles", "wall_sequence", "wall_ids",
    "unseen", "unseen_tiles", "dead_wall", "kan_wall",
    "concealedHand", "concealed_hand", "opponent_hand", "hands",
)
FORBIDDEN_TOKENS = ("wall_order", "wall_sequence", "concealedHand")


def _walk_keys(value, found):
    if isinstance(value, dict):
        for key, item in value.items():
            found.add(str(key))
            _walk_keys(item, found)
    elif isinstance(value, list):
        for item in value:
            _walk_keys(item, found)
    return found


def _assert_payload_clean(label, payload):
    keys = _walk_keys(payload, set())
    hits = sorted(key for key in keys if key in FORBIDDEN_KEYS)
    assert not hits, "%s 载荷出现禁止字段 %r" % (label, hits)
    blob = json.dumps(payload, ensure_ascii=False)
    for token in FORBIDDEN_TOKENS:
        assert token not in blob, "%s 载荷含禁止标识 %r" % (label, token)
    # `wall_remaining` 是唯一允许的牌山相关量：必须是整数计数，不能是序列。
    if "wall_remaining" in keys:
        assert isinstance(payload.get("wall_remaining", 0), int), (
            "%s：wall_remaining 必须是整数计数（不得是牌山序列）" % (label,))


def main():
    view = sample_view(seat=0)
    model = ui_model.build(view, legal_actions=["dahai 5p", "tsumo"])
    follow = spectator.follow(view, seat=0, concealed_counts={1: 13, 2: 13, 3: 14})

    for label, payload in (("PlayerViewV1", view), ("UIModel", model), ("follow", follow)):
        _assert_payload_clean(label, payload)

    # UIModel 的界面附加项齐全，且本人手牌照旧真实。
    for field in ("view", "legal_actions", "action_labels", "can_undo", "hint"):
        assert field in model, "UIModel 缺字段 %r: %r" % (field, sorted(model))
    assert model["view"]["hand"] == view["hand"], "UIModel 里本人手牌必须保持真实"

    # 跟随视角：他家逐个遮蔽，占位张数 == concealed_count（共用实现见 _fixture）。
    assert_masked_opponents(follow, expected_counts={1: 13, 2: 13, 3: 14})
    assert follow["view"]["hand"] == view["hand"], "跟随视角下本人手牌必须真实"
    assert follow["follow_seat"] == 0, "follow_seat=%r" % (follow.get("follow_seat"),)
    return 0


if __name__ == "__main__":
    sys.exit(main())
