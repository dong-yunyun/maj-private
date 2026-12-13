"""探查 pyriichi 的对局流程、特殊情况形（七对子/国士）、牌山注入、振听、流局"""
import io
import os
import sys
import traceback

sys.path.insert(0, os.path.abspath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "vendor")))

out = io.StringIO()

def w(s=""):
    out.write(str(s) + "\n")

import pyriichi
from pyriichi import Hand, Tile, RuleEngine, GamePhase, GameAction, TileSet
from pyriichi.tiles import Suit
from pyriichi.game_state import Wind

MAN, PIN, SOU, HON = Suit.MANZU, Suit.PINZU, Suit.SOUZU, Suit.HONORS
SM = {"m": MAN, "p": PIN, "s": SOU}
HM = {"E": 1, "S": 2, "W": 3, "N": 4, "HAKU": 5, "HATSU": 6, "CHUN": 7}


def pt(n):
    if n in HM:
        return Tile(HON, HM[n])
    return Tile(SM[n[1]], int(n[0]))


w("=" * 74)
w("1) 特殊情况形：七对子 / 国士 能否被识别")
w("=" * 74)

for label, base, win in [
    ("七对子", ["1m", "1m", "2m", "2m", "3p", "3p", "4p", "4p", "5s", "5s", "6s", "6s", "E"], "E"),
    ("国士", ["1m", "9m", "1p", "9p", "1s", "9s", "E", "S", "W", "N", "HAKU", "HATSU", "CHUN"], "1m"),
]:
    w(f"\n[{label}]")
    h = Hand([pt(n) for n in base])
    wt = pt(win)
    try:
        w(f"  is_winning_hand(ron) = {h.is_winning_hand(wt, is_tsumo=False)}")
    except Exception as e:
        w(f"  is_winning_hand 异常: {e}")
    try:
        combos = h.get_winning_combinations(wt, is_tsumo=False)
        w(f"  get_winning_combinations 数量 = {len(combos)}")
    except Exception as e:
        w(f"  get_winning_combinations 异常: {e}")

# 直接调 YakuChecker 的特殊役检测
from pyriichi.yaku import YakuChecker
w("\n直接调用 YakuChecker 的特殊役检测:")
st = pyriichi.GameState()
st.set_round(Wind.EAST, 1)
st.set_dealer(0)

for label, base, win in [
    ("chiitoitsu", ["1m", "1m", "2m", "2m", "3p", "3p", "4p", "4p", "5s", "5s", "6s", "6s", "E", "E"], "E"),
    ("kokushi", ["1m", "9m", "1p", "9p", "1s", "9s", "E", "S", "W", "N", "HAKU", "HATSU", "CHUN", "1m"], "1m"),
]:
    h = Hand([pt(n) for n in base])
    wt = pt(win)
    try:
        if label == "chiitoitsu":
            r = YakuChecker().check_chiitoitsu(h, wt)
        else:
            r = YakuChecker().check_kokushi_musou(h, wt, st)
        w(f"  {label}: {r.yaku.name if r else None} han={getattr(r, 'han', None)}")
    except Exception as e:
        w(f"  {label} 异常: {type(e).__name__}: {e}")


w("\n")
w("=" * 74)
w("2) 牌山注入与确定性")
w("=" * 74)

eng = RuleEngine(4)
w(f"  RuleEngine(4) ok, phase={eng.get_phase()}")
w(f"  tileset attr: {type(getattr(eng, 'tileset', None)).__name__}")

# 尝试用固定牌山
try:
    full = []
    order = ["1m", "2m", "3m", "4m", "5m", "6m", "7m", "8m", "9m",
             "1p", "2p", "3p", "4p", "5p", "6p", "7p", "8p", "9p",
             "1s", "2s", "3s", "4s", "5s", "6s", "7s", "8s", "9s",
             "E", "S", "W", "N", "HAKU", "HATSU", "CHUN"]
    for n in order:
        for _ in range(4):
            full.append(pt(n))
    w(f"  构造牌山 {len(full)} 张")
    ts = TileSet(full)
    w(f"  TileSet ok, wall_remaining={ts.wall_remaining}")
    eng.tileset = ts
    w("  注入 TileSet 成功 (eng.tileset = ts)")
except Exception as e:
    w(f"  注入失败: {type(e).__name__}: {e}")
    w(traceback.format_exc())


w("\n")
w("=" * 74)
w("3) 对局流程：start_game → 摸切循环")
w("=" * 74)

eng = RuleEngine(4)
try:
    eng.start_game()
    w(f"  start_game ok, phase={eng.get_phase()}")
    w(f"  current player={eng.get_current_player()}")
    w(f"  wall_remaining={eng.get_wall_remaining()}")
    w(f"  dora indicators={[t.get_name('zh') for t in eng.get_revealed_dora_indicators()]}")
    for p in range(4):
        h = eng.get_hand(p)
        w(f"  玩家{p} 手牌 {len(h.tiles)} 张: {[t.get_name('zh') for t in h.tiles]}")
        w(f"         可用动作: {[a.name for a in eng.get_available_actions(p)]}")
except Exception as e:
    w(f"  start_game 异常: {type(e).__name__}: {e}")
    w(traceback.format_exc())

# 走几步看动作语义
w("\n逐步执行:")
try:
    res = eng.execute_action(0, GameAction.DRAW)
    w(f"  P0 DRAW -> success={res.success} drawn={res.drawn_tile.get_name('zh') if res.drawn_tile else None} phase={res.phase}")
    w(f"    waiting_for={ {k: [x.name for x in v] for k, v in res.waiting_for.items()} }")
    acts = eng.get_available_actions(0)
    w(f"    P0 可用: {[a.name for a in acts]}")

    # 摸切
    drawn = res.drawn_tile
    res2 = eng.execute_action(0, GameAction.DISCARD, tile=drawn)
    w(f"  P0 DISCARD({drawn.get_name('zh')}) -> success={res2.success} phase={res2.phase}")
    w(f"    waiting_for={ {k: [x.name for x in v] for k, v in res2.waiting_for.items()} }")
    w(f"    current player={eng.get_current_player()}")
except Exception as e:
    w(f"  执行异常: {type(e).__name__}: {e}")
    w(traceback.format_exc())


w("\n")
w("=" * 74)
w("4) 振听三函数 / 流局判定 可用性")
w("=" * 74)
for fn in ("is_furiten", "check_furiten_discards", "check_furiten_riichi", "check_furiten_temp"):
    try:
        r = getattr(eng, fn)(0)
        w(f"  {fn}(0) = {r}")
    except Exception as e:
        w(f"  {fn}(0) 异常: {type(e).__name__}: {e}")

try:
    r = eng.check_ryuukyoku()
    w(f"  check_ryuukyoku() = {r}")
except Exception as e:
    w(f"  check_ryuukyoku 异常: {type(e).__name__}: {e}")

with open(r"D:\majiang\verify\results\t3_out.txt", "w", encoding="utf-8") as f:
    f.write(out.getvalue())
print("written", len(out.getvalue()))
