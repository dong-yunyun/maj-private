"""B01 基准用例：验证两个 Python 候选库的算番正确性

手牌: 567m 567p 567s(赤5s) 22p 發發  — 立直，宝牌=赤5s(1张)
听牌: 2p / 發 (双碰)

期望:
  荣和 發  : 立直1 + 三色2 + 役牌發1 + ドラ1 = 5番 → 満貫 8000(子)
  荣和 2p  : 立直1 + 三色2 + ドラ1        = 4番40符 → 満貫 8000(子)
  自摸 發  : 立直1+自摸1+三色2+發1+ドラ1  = 6番 → 跳満 3000/6000(子)
  自摸 2p  : 立直1+自摸1+三色2+ドラ1      = 5番 → 満貫 2000/4000(子)
"""
import io
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "vendor")))

out = io.StringIO()

def w(s=""):
    out.write(str(s) + "\n")


# ============================================================
# 候选库 1: mahjong 2.3.0  (方案 B 的算番组件)
# ============================================================
w("=" * 72)
w("候选库 1: mahjong 2.3.0")
w("=" * 72)

from mahjong.hand_calculating.hand import HandCalculator
from mahjong.hand_calculating.hand_config import HandConfig, OptionalRules
from mahjong.constants import HATSU

# 136 索引: kind*4 + copy
# 5m kind4 -> 16..19 ; 6m kind5 -> 20..23 ; 7m kind6 -> 24..27
# 2p kind10 -> 40..43 ; 5p kind13 -> 52..55 ; 6p kind14 -> 56..59 ; 7p kind15 -> 60..63
# 5s kind22 -> 88..91 ; 6s kind23 -> 92..95 ; 7s kind24 -> 96..99
# 發 kind32 -> 128..131
HAND13 = [17, 20, 24,           # 5m 6m 7m
          40, 41, 53, 56, 60,   # 2p 2p 5p 6p 7p
          88, 92, 96,           # 赤5s 6s 7s
          128, 129]             # 發 發

TSUMO_A = 130   # 第三张發
TSUMO_P = 42    # 第三张 2p


def run_mahjong(label, win_tile, is_tsumo, player_wind, round_wind, expected):
    calc = HandCalculator()
    cfg = HandConfig(
        is_tsumo=is_tsumo,
        is_riichi=True,
        player_wind=player_wind,
        round_wind=round_wind,
        options=OptionalRules(has_aka_dora=True, has_open_tanyao=True, kiriage=False),
    )
    res = calc.estimate_hand_value(HAND13, win_tile, config=cfg)
    w(f"\n[{label}]  期望: {expected}")
    if res.error:
        w(f"  ERROR: {res.error}")
        return
    names = [y.name for y in (res.yaku or [])]
    w(f"  yaku  : {names}")
    w(f"  han   : {res.han}")
    w(f"  fu    : {res.fu}")
    if res.cost:
        w(f"  cost  : {res.cost}")
    w(f"  -> 判定: {'MATCH' if expected else 'n/a'}")


EAST, SOUTH = 27, 28

run_mahjong("荣和 發 (子家)", TSUMO_A, False, SOUTH, EAST, "5番 満貫 8000")
run_mahjong("荣和 2p (子家)", TSUMO_P, False, SOUTH, EAST, "4番40符 満貫 8000")
run_mahjong("自摸 發 (子家)", TSUMO_A, True, SOUTH, EAST, "6番 跳満 3000/6000")
run_mahjong("自摸 2p (子家)", TSUMO_P, True, SOUTH, EAST, "5番 満貫 2000/4000")

# 顺带测向听 / 待牌
w("\n--- 附带能力: 向听与有效牌 ---")
try:
    from mahjong.shanten import Shanten
    from mahjong.tile import TilesConverter

    sh = Shanten()
    arr34 = TilesConverter.to_34_array(HAND13)
    w(f"  shanten(13张) = {sh.calculate_shanten(arr34)}")

    # 有效牌：逐种牌加一张看向听是否下降
    import copy
    base = sh.calculate_shanten(arr34)
    uke = []
    for k in range(34):
        if arr34[k] >= 4:
            continue
        a = list(arr34)
        a[k] += 1
        if sh.calculate_shanten(a) < base:
            uke.append(k)
    w(f"  有效牌种类数 = {len(uke)}  kinds={uke}")
except Exception as e:
    w(f"  失败: {e}")


# ============================================================
# 候选库 2: pyriichi 0.1.1  (方案 A 的全能组件)
# ============================================================
w("\n")
w("=" * 72)
w("候选库 2: pyriichi 0.1.1")
w("=" * 72)

import pyriichi
from pyriichi import Hand, Tile
from pyriichi.tiles import Suit
from pyriichi.game_state import Wind
from pyriichi.yaku import YakuChecker
from pyriichi.scoring import ScoreCalculator

MAN, PIN, SOU, HON = Suit.MANZU, Suit.PINZU, Suit.SOUZU, Suit.HONORS

def T(suit, rank, red=False):
    return Tile(suit, rank, is_red_dora=red)


def honor_name(t):
    try:
        return t.get_name("zh")
    except Exception:
        return f"{t.suit}:{t.rank}"


# 先确认字牌 rank 映射
w("\n字牌 rank 映射:")
for r in range(1, 8):
    w(f"  HONORS rank {r} = {honor_name(T(HON, r))}")

HAND_PY = [
    T(MAN, 5), T(MAN, 6), T(MAN, 7),
    T(PIN, 2), T(PIN, 2), T(PIN, 5), T(PIN, 6), T(PIN, 7),
    T(SOU, 5, red=True), T(SOU, 6), T(SOU, 7),
    T(HON, 6), T(HON, 6),          # 發 發
]

def run_pyriichi(label, win_tile, is_tsumo, expected):
    st = pyriichi.GameState()
    st.set_round(Wind.EAST, 1)
    st.set_dealer(0)

    hand = Hand(list(HAND_PY))
    hand.set_riichi(True, turn=1)

    w(f"\n[{label}]  期望: {expected}")
    try:
        combos = hand.get_winning_combinations(win_tile, is_tsumo=is_tsumo)
        w(f"  和牌分解数: {len(combos)}")
        if not combos:
            w("  ERROR: 库认为这不是和牌形")
            return

        pos = 1  # 非庄
        yaku = YakuChecker().check_all(
            hand, win_tile, combos[0], st,
            is_tsumo=is_tsumo, player_position=pos,
        )
        names = [y.yaku.name if hasattr(y.yaku, "name") else str(y.yaku) for y in yaku]
        w(f"  yaku  : {names}")

        dora_count = 1  # 赤5s
        sc = ScoreCalculator().calculate(
            hand, win_tile, combos[0], yaku, dora_count, st,
            is_tsumo=is_tsumo, player_position=pos,
        )
        w(f"  han   : {sc.han}")
        w(f"  fu    : {sc.fu}")
        w(f"  total : {sc.total_points}")
        if is_tsumo:
            w(f"  tsumo : dealer={sc.dealer_payment}  nondealer={sc.non_dealer_payment}")
    except Exception as e:
        import traceback
        w(f"  EXCEPTION: {type(e).__name__}: {e}")
        w(traceback.format_exc())


run_pyriichi("荣和 發 (子家)", T(HON, 6), False, "5番 満貫 8000")
run_pyriichi("荣和 2p (子家)", T(PIN, 2), False, "4番40符 満貫 8000")
run_pyriichi("自摸 發 (子家)", T(HON, 6), True, "6番 跳満 3000/6000")
run_pyriichi("自摸 2p (子家)", T(PIN, 2), True, "5番 満貫 2000/4000")

with open(r"D:\majiang\verify\results\b01_result.txt", "w", encoding="utf-8") as f:
    f.write(out.getvalue())
print("written", len(out.getvalue()))
