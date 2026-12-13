"""修正测试数据后重跑 B01，并按实际役名断言"""
import io
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "vendor")))

out = io.StringIO()
res = []

def w(s=""):
    out.write(str(s) + "\n")

def ck(name, got, expect):
    ok = (got == expect)
    res.append((name, ok, got, expect))
    w(f"  [{'PASS' if ok else 'FAIL'}] {name}: got={got} expect={expect}")
    return ok


# =========================================================
# mahjong 2.3.0 —— 用正确的副本索引
# =========================================================
from mahjong.hand_calculating.hand import HandCalculator
from mahjong.hand_calculating.hand_config import HandConfig, OptionalRules

w("=" * 72)
w("mahjong 2.3.0 —— B01（修正赤宝牌副本）")
w("=" * 72)
w("""
136 索引规则：kind34*4 + copy。
赤宝牌 = 该种牌 copy 0（5m=16, 5p=52, 5s=88）。
普通五 = copy 1（5m=17, 5p=53, 5s=89）。
""")

EAST, SOUTH = 27, 28
K = {"5m": 4, "6m": 5, "7m": 6, "2p": 10, "5p": 13, "6p": 14, "7p": 15,
     "5s": 22, "6s": 23, "7s": 24, "CHUN": 33, "HATSU": 32, "HAKU": 31}


def mj_hand(aka_5s=True):
    """13 张：567m 567p 567s 22p 發發；5s 用赤副本"""
    return [
        K["5m"] * 4 + 1, K["6m"] * 4 + 0, K["7m"] * 4 + 0,      # 5m(普通) 6m 7m
        K["2p"] * 4 + 0, K["2p"] * 4 + 1,                        # 2p 2p
        K["5p"] * 4 + 1, K["6p"] * 4 + 0, K["7p"] * 4 + 0,      # 5p(普通) 6p 7p
        K["5s"] * 4 + (0 if aka_5s else 1), K["6s"] * 4 + 0, K["7s"] * 4 + 0,  # 5s 6s 7s
        K["HATSU"] * 4 + 0, K["HATSU"] * 4 + 1,                  # 發 發
    ]


def mj_case(win_name, is_tsumo):
    calc = HandCalculator()
    tiles = mj_hand(aka_5s=True)
    win_tile = K[win_name] * 4 + 2          # 第三张
    tiles14 = tiles + [win_tile]
    cfg = HandConfig(is_tsumo=is_tsumo, is_riichi=True,
                     player_wind=SOUTH, round_wind=EAST,
                     options=OptionalRules(has_aka_dora=True, has_open_tanyao=True))
    r = calc.estimate_hand_value(tiles14, win_tile, config=cfg)
    return r


for label, win, tsumo, exp_han, exp_total in [
    ("荣和 發", "HATSU", False, 5, 8000),
    ("荣和 2p", "2p", False, 4, 8000),
    ("自摸 發", "HATSU", True, 6, 12000),
    ("自摸 2p", "2p", True, 5, 8000),
]:
    r = mj_case(win, tsumo)
    w(f"\n[{label}]")
    if r.error:
        w(f"  ERROR: {r.error}")
        res.append((label, False, r.error, "ok"))
        continue
    names = [y.name for y in r.yaku]
    w(f"  yaku={names}")
    w(f"  han={r.han} fu={r.fu} total={r.cost['total']} level={r.cost.get('yaku_level','')}")
    ck(f"{label}.han", r.han, exp_han)
    ck(f"{label}.total", r.cost["total"], exp_total)
    ck(f"{label}.含三色", any("Sanshoku" in n for n in names), True)
    ck(f"{label}.含赤宝/宝牌", any("Dora" in n for n in names), True)
    if label == "荣和 發":
        ck("荣和發.含役牌發", any("hatsu" in n.lower() for n in names), True)

# 国士无双修正：13 种幺九 + 任一张重复
w("\n[国士无双（修正数据）]")
kok = [1*4+0, 9*4+0, 10*4+0, 18*4+0, 19*4+0, 27*4+0,
       27*4+1, 27*4+2, 27*4+3, 31*4+0, 32*4+0, 33*4+0, 1*4+1, 1*4+2]
# 1m 1m 1m? 上面 1*4+0,1*4+1,1*4+2 = 三张 1m，不正确
kok = [1*4+0, 9*4+0, 10*4+0, 18*4+0, 19*4+0,            # 1m 9m 1p 9p 1s
       27*4+0, 27*4+1, 27*4+2, 27*4+3,                  # 東 南 西 北
       31*4+0, 32*4+0, 33*4+0,                           # 白 發 中
       1*4+1]                                            # 1m 重复
kok14 = kok + [1*4+2]
calc = HandCalculator()
r = calc.estimate_hand_value(kok14, 1*4+2,
                             config=HandConfig(player_wind=SOUTH, round_wind=EAST))
if r.error:
    w(f"  ERROR: {r.error}")
    res.append(("国士无双", False, r.error, "ok"))
else:
    names = [y.name for y in r.yaku]
    w(f"  yaku={names} han={r.han} total={r.cost['total']}")
    ck("国士无双识别", any("Kokushi" in n for n in names), True)

# 大三元
w("\n[大三元]")
dsg = [31*4+0, 31*4+1, 31*4+2, 32*4+0, 32*4+1, 32*4+2, 33*4+0, 33*4+1, 33*4+2,
       1*4+0, 2*4+0, 3*4+0, 5*4+1]
dsg14 = dsg + [5*4+1]
r = calc.estimate_hand_value(dsg14, 5*4+1,
                            config=HandConfig(player_wind=SOUTH, round_wind=EAST))
if r.error:
    w(f"  ERROR: {r.error}")
else:
    names = [y.name for y in r.yaku]
    w(f"  yaku={names} han={r.han}")
    ck("大三元识别", any("Daisangen" in n for n in names), True)


# =========================================================
# pyriichi —— 修正 13/14 张，按实际役名断言
# =========================================================
w("\n")
w("=" * 72)
w("pyriichi 0.1.1 —— 役种覆盖（修正 13/14 张）")
w("=" * 72)

import pyriichi
from pyriichi import Hand, Tile
from pyriichi.tiles import Suit
from pyriichi.game_state import Wind
from pyriichi.yaku import YakuChecker
from pyriichi.scoring import ScoreCalculator

MAN, PIN, SOU, HON = Suit.MANZU, Suit.PINZU, Suit.SOUZU, Suit.HONORS
SM = {"m": MAN, "p": PIN, "s": SOU}
HM = {"E": 1, "S": 2, "W": 3, "N": 4, "HAKU": 5, "HATSU": 6, "CHUN": 7}


def pt(n):
    if n in HM:
        return Tile(HON, HM[n])
    return Tile(SM[n[1]], int(n[0]))


def py_eval(base13, win, tsumo=False, dora=0, riichi=True, pos=1):
    st = pyriichi.GameState()
    st.set_round(Wind.EAST, 1)
    st.set_dealer(0)
    tiles = list(base13) + ([win] if tsumo else [])
    h = Hand([pt(n) for n in tiles])
    if riichi:
        h.set_riichi(True, turn=1)
    wv = pt(win)
    combos = h.get_winning_combinations(wv, is_tsumo=tsumo)
    if not combos:
        return {"error": "no combos"}
    yk = YakuChecker().check_all(h, wv, combos[0], st, is_tsumo=tsumo, player_position=pos)
    sc = ScoreCalculator().calculate(h, wv, combos[0], yk, dora, st, is_tsumo=tsumo, player_position=pos)
    return {"yaku": [y.yaku.name for y in yk], "han": sc.han, "fu": sc.fu,
            "total": sc.total_points, "combos": len(combos)}


def show(label, r, must_include=(), no_riichi=False):
    w(f"\n[{label}]")
    if "error" in r:
        w(f"  ERROR: {r['error']}")
        res.append((label, False, r["error"], "ok"))
        return
    w(f"  yaku={r['yaku']}")
    w(f"  han={r['han']} fu={r['fu']} total={r['total']} combos={r['combos']}")
    for m in must_include:
        ck(f"{label} 含 {m}", m in r["yaku"], True)


# 平和：23m 567m 234p 567p 88s，荣和 4m（13 张 + 和牌张）
base = ["2m", "3m", "5m", "6m", "7m", "2p", "3p", "4p", "5p", "6p", "7p", "8s", "8s"]
r = py_eval(base, "4m")
show("平和", r, ["PINFU", "TANYAO"])

# 断幺（去掉 riichi 单独看 tanyao）
r = py_eval(base, "4m", riichi=False)
show("断幺九(无立直)", r, ["TANYAO", "PINFU"])

# 七对子：11m22m33p44p55s66s + 東東（13 张 + 和牌）
base7 = ["1m", "1m", "2m", "2m", "3p", "3p", "4p", "4p", "5s", "5s", "6s", "6s", "E"]
r = py_eval(base7, "E")
show("七对子", r, ["CHIITOITSU"])

# 国士：13 种 + 和牌张为其中一种
base13k = ["1m", "9m", "1p", "9p", "1s", "9s", "E", "S", "W", "N", "HAKU", "HATSU", "CHUN"]
r = py_eval(base13k, "1m")
show("国士无双", r, ["KOKUSHI_MUSOU"])

# 大三元
base_dsg = ["HAKU", "HAKU", "HAKU", "HATSU", "HATSU", "HATSU", "CHUN", "CHUN",
            "1m", "2m", "3m", "5m", "5m"]
r = py_eval(base_dsg, "CHUN")
show("大三元", r, ["DAISANGEN"])

# 混一色 + 役牌中
base_hn = ["1m", "2m", "3m", "5m", "5m", "7m", "8m", "9m", "CHUN", "CHUN", "CHUN", "1m", "1m"]
r = py_eval(base_hn, "1m")
show("混一色+中", r, ["HONITSU", "CHUN"])

# 抢杠 / 岭上 是否可标记
w("\n[特殊役标记能力]")
r = py_eval(base, "4m", tsumo=False, riichi=False)
w(f"  check_all 支持参数: is_rinshan / is_chankan（见签名）")

w("\n")
w("=" * 72)
p = sum(1 for x in res if x[1])
w(f"通过 {p}/{len(res)}")
for n, ok, g, e in res:
    if not ok:
        w(f"  FAIL {n}: got={g} expect={e}")

with open(r"D:\majiang\verify\results\t2_out.txt", "w", encoding="utf-8") as f:
    f.write(out.getvalue())
print(f"PASS {p}/{len(res)}")
