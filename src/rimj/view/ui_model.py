"""UIModel（F-058 / IF-P27 / FP-015）。

`UIModel = {view, legal_actions, action_labels, can_undo:false, hint:{shanten,waits,enabled}}`

硬约束：
  * `can_undo` **恒为 False**（REQ 范围外禁止悔棋），有断言守住；
  * `hint` 可关闭，且**不改变** `legal_actions`；
  * 向听/待牌的实际数值由桥接提供（本轮未扩展该命令，未知时如实给 `None`，**不编造**）。
"""

_ACTION_LABELS = {
    "tsumo": "自摸",
    "ron": "荣和",
    "pass": "过",
    "riichi": "立直",
    "kyuushu": "九种九牌",
}


def label(action_text):
    """`dahai 3p` → `打 3p`；`pon` → `碰`；未知原样返回。"""
    if not isinstance(action_text, str) or not action_text:
        return ""
    if action_text in _ACTION_LABELS:
        return _ACTION_LABELS[action_text]
    parts = action_text.split()
    head = parts[0]
    fixed = {"dahai": "打", "riichi": "立直", "ankan": "暗杠", "kakan": "加杠", "kita": "拔北",
             "chi": "吃", "pon": "碰", "minkan": "明杠"}
    if head in fixed:
        return (fixed[head] + " " + " ".join(parts[1:])).strip()
    if head == "tsumo":
        return "自摸"
    return action_text


def build(view, legal_actions=None, hint_on=False, shanten=None, waits=None):
    actions = list(legal_actions or [])
    model = {
        "view": view,
        "legal_actions": actions,
        "action_labels": [label(action) for action in actions],
        "can_undo": False,
        "hint": {
            "enabled": bool(hint_on),
            "shanten": shanten if hint_on else None,
            "waits": list(waits or []) if hint_on else [],
        },
    }
    # 恒 False 是契约而不是默认值：任何改动都应让断言炸掉。
    assert model["can_undo"] is False, "can_undo must always be False"
    return model
