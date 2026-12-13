"""观战三模式（F-059 / IF-P28~P30 / REQ-701、REQ-702）。

* 跟随（follow）：公开信息 + **指定座位**手牌；他家机器座位手牌为遮蔽占位；
* 上帝（god）：进行中全可见，**开启即让座不可逆**（让座的裁决在会话层，
  本模块只负责渲染 + 标记，提交拒绝由 `Match` 抛 `GOD_MODE_SEATED`）；
* 复盘（replay）：已结束全可见、**只读**。
"""

from rimj.view.masking import masked_player

MODE_FOLLOW = "follow"
MODE_GOD = "god"
MODE_REPLAY = "replay"

#: 上帝视角需要界面显式确认（IF-W10 `confirm`）。
GOD_CONFIRM_REQUIRED = True


def follow(view, seat, concealed_counts=None):
    """跟随视角：自己手牌保持真实，其余座位一律遮蔽。"""
    observer = view.get("seat")
    counts = concealed_counts or {}
    opponents = []
    for other in range(4):
        if other == observer:
            continue
        opponents.append(masked_player(other, counts.get(other)))
    return {
        "mode": MODE_FOLLOW,
        "follow_seat": seat,
        "view": view,
        "opponents": opponents,
        "banner": "跟随视角 · 座位 %d（他家手牌已遮蔽）" % (seat,),
        "read_only": False,
    }


def god(view, seated_seats=None):
    """上帝视角：进行中全可见；已让座名单一并回显，供界面禁用该座位。"""
    return {
        "mode": MODE_GOD,
        "follow_seat": None,
        "view": view,
        "opponents": [],
        "banner": "上帝视角 · 全可见（开启后本局不可切回玩家座位）",
        "read_only": False,
        "requires_confirm": GOD_CONFIRM_REQUIRED,
        "seated_seats": sorted(seated_seats or []),
    }


def replay(view, chain_ok=True):
    """复盘视角：只读。"""
    return {
        "mode": MODE_REPLAY,
        "follow_seat": None,
        "view": view,
        "opponents": [],
        "banner": "复盘视角 · 只读",
        "read_only": True,
        "chain_ok": bool(chain_ok),
    }
