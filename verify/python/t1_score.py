"""A/B 两方案核心能力对拍：算番、役种覆盖、性能
每个用例输出 PASS/FAIL，末尾汇总。
"""
import io
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "vendor")))

out = io.StringIO()
results = []

def w(s=""):
    out.write(str(s) + "\n")

def check(name, got, expect, note=""):
    ok = (got == expect)
    results.append((name, ok, got, expect, note))
    w(f"  [{'PASS' if ok else 'FAIL'}] {name}: got={got} expect={expect} {note}")
    return ok


# =====================================================================
# 候选库 1: mahjong 2.3.0
# =====================================================================
from mahjong.hand_calculating.hand import HandCalculator
from mahjong.hand_calculating.hand_config import HandConfig, OptionalRules
from mahjong.shanten import Shanten

w("=" * 74)
w("候选库 1: mahjong 2.3.0  （方案 B 的算番组件）")
w("=" * 74)

# 136 索引助手
def idx(kind34, copy=0):
    return kind34 * 4 + copy

KIND = {}
for i in range(9):
    KIND[f"{i+1}m"] = i
    KIND[f"{i+1}p"] = 9 + i
    KIND[f"{i+1}s"] = 18 + i
for i, n in enumerate(["E", "S", "W", "N", "HAKU", "HATSU", "CHUN"]):
    KIND[n] = 27 + i


def build(spec, red_kind=None):
    """spec: list of kind names, 可重复。red_kind 指定的那种牌的首张视为赤。"""
    used = {}
    tiles = []
    for name in spec:
        k = KIND[name]
        c = used.get(k, 0)
        used[k] = c + 1
        tiles.append(idx(k, c))
    return tiles


def mj_score(spec14, win_name, is_tsumo, player_wind, round_wind,
             aka=False, dora_ind=None, kiriage=False):
    calc = HandCalculator()
    tiles = build(spec14)
    win_tile = None
    # 让和牌张匹配合法副本
    k = KIND[win_name]
    have = [t for t in tiles if t // 4 == k]
    if have:
        win_tile = have[0]
    cfg = HandConfig(
        is_tsumo=is_tsumo, is_riichi=True,
        player_wind=player_wind, round_wind=round_wind,
        options=OptionalRules(has_aka_dora=aka, has_open_tanyao=True, kiriage=kiriage),
    )
    r = calc.estimate_hand_value(
        tiles, win_tile, config=cfg,
        dora_indicators=dora_ind if dora_ind else None,
    )
    if r.error:
        return {"error": r.error}
    return {
        "yaku": [y.name for y in (r.yaku or [])],
        "han": r.han, "fu": r.fu, "cost": r.cost,
    }


EAST, SOUTH, WEST, NORTH = 27, 28, 29, 30
HAKU, HATSU, CHUN = 31, 32, 33


def show(label, r, expect_han=None, expect_yaku=None):
    w(f"\n[{label}]")
    if "error" in r:
        w(f"  ERROR: {r['error']}")
        results.append((label, False, r["error"], "no-error", ""))
        return
    w(f"  yaku={r['yaku']}")
    w(f"  han={r['han']} fu={r['fu']} cost={r['cost']}")
    if expect_han is not None:
        check(f"{label} 番数", r["han"], expect_han)
    if expect_yaku is not None:
        for y in expect_yaku:
            check(f"{label} 含 {y}", y in r["yaku"], True)


w("\n--- B01 基准（555 三色同顺 + 赤宝牌）---")
# 567m 567p 赤5s67s 22p 發發  + 和牌张
B01_BASE = ["5m", "6m", "7m", "2p", "2p", "5p", "6p", "7p", "5s", "6s", "7s", "HATSU", "HATSU"]

# 赤5s：把 sou 的 5s 换成 red 副本（88 是首张）
def b01_hand(win_name):
    tiles = build(B01_BASE + [win_name])
    return tiles

# 手动指定赤宝牌：sou 5 的首张索引 88
def b01_score(win_name, is_tsumo):
    calc = HandCalculator()
    tiles = build(B01_BASE + [win_name])
    # 强制把 5s 那一张换成 aka 索引 88
    k5s = KIND["5s"]
    for i, t in enumerate(tiles):
        if t // 4 == k5s:
            tiles[i] = idx(k5s, 0)   # 88 = 赤
            break
    kw = KIND[win_name]
    win_tile = [t for t in tiles if t // 4 == kw][0]
    cfg = HandConfig(is_tsumo=is_tsumo, is_riichi=True,
                     player_wind=SOUTH, round_wind=EAST,
                     options=OptionalRules(has_aka_dora=True, has_open_tanyao=True))
    r = calc.estimate_hand_value(tiles, win_tile, config=cfg)
    if r.error:
        return {"error": r.error}
    return {"yaku": [y.name for y in (r.yaku or [])], "han": r.han, "fu": r.fu, "cost": r.cost}


show("荣和 發", b01_score("HATSU", False), None, ["sanshoku", "hatsu", "riichi", "dora"])
show("荣和 2p", b01_score("2p", False), None, ["sanshoku", "riichi", "dora"])
show("自摸 發", b01_score("HATSU", True), None, ["sanshoku", "hatsu", "riichi", "tsumo", "dora"])
show("自摸 2p", b01_score("2p", True), None, ["sanshoku", "riichi", "tsumo", "dora"])

w("\n--- 役种覆盖 ---")
# 平和: 23m 567m 234p 567p 88s, 和 4m (两面)
r = mj_score(["2m", "3m", "5m", "6m", "7m", "2p", "3p", "4p", "5p", "6p", "7p", "8s", "8s", "4m"],
             "4m", False, SOUTH, EAST)
show("平和", r, None, ["pinfu"])

# 断幺九: 234m 567m 234p 567p 55s, 和 4m
r = mj_score(["2m", "3m", "4m", "5m", "6m", "7m", "2p", "3p", "4p", "5p", "6p", "7p", "5s", "5s"],
             "4m", False, SOUTH, EAST)
show("断幺九(门清)", r, None, ["tanyao"])

# 七对子: 11m 22m 33p 44p 55s 66s 東東
r = mj_score(["1m", "1m", "2m", "2m", "3p", "3p", "4p", "4p", "5s", "5s", "6s", "6s", "E", "E"],
             "E", False, SOUTH, EAST)
show("七对子", r, None, ["chiitoitsu"])

# 国士无双: 13种幺九 + 重复一张
r = mj_score(["1m", "9m", "1p", "9p", "1s", "9s", "E", "S", "W", "N", "HAKU", "CHUN", "1m", "1m"],
             "1m", False, SOUTH, EAST)
w("\n[国士无双]")
if "error" in r:
    w(f"  ERROR: {r['error']}")
else:
    w(f"  yaku={r['yaku']} han={r['han']}")
    results.append(("国士无双 识别", "kokushi" in ",".join(r["yaku"]), True, True, ""))

# 役牌(中) + 混一色
r = mj_score(["1m", "2m", "3m", "5m", "5m", "7m", "8m", "9m", "CHUN", "CHUN", "CHUN", "1m", "1m", "1m"],
             "1m", False, SOUTH, EAST)
show("混一色+役牌中", r, None, ["chun", "honitsu"])

w("\n--- 性能 ---")
calc = HandCalculator()
tiles = build(B01_BASE + ["HATSU"])
cfg = HandConfig(is_riichi=True, player_wind=SOUTH, round_wind=EAST)
win_tile = [t for t in tiles if t // 4 == KIND["HATSU"]][0]
N = 3000
t0 = time.perf_counter()
for _ in range(N):
    calc.estimate_hand_value(tiles, win_tile, config=cfg)
el = time.perf_counter() - t0
w(f"  {N} 次算番: {el:.3f}s  ({el / N * 1000:.3f} ms/次)")
w(f"  -> {el / N * 1e6:.0f} us/次")

# 向听
sh = Shanten()
from mahjong.tile import TilesConverter
arr34 = TilesConverter.to_34_array(tiles)
t0 = time.perf_counter()
for _ in range(5000):
    sh.calculate_shanten(arr34)
el2 = time.perf_counter() - t0
w(f"  5000 次向听: {el2:.3f}s ({el2 / 5000 * 1000:.4f} ms/次)")


# =====================================================================
# 候选库 2: pyriichi 0.1.1
# =====================================================================
w("\n")
w("=" * 74)
w("候选库 2: pyriichi 0.1.1  （方案 A 的全能组件）")
w("=" * 74)

import pyriichi
from pyriichi import Hand, Tile
from pyriichi.tiles import Suit
from pyriichi.game_state import Wind
from pyriichi.yaku import YakuChecker
from pyriichi.scoring import ScoreCalculator

MAN, PIN, SOU, HON = Suit.MANZU, Suit.PINZU, Suit.SOUZU, Suit.HONORS
SUITMAP = {"m": MAN, "p": PIN, "s": SOU}
HONMAP = {"E": 1, "S": 2, "W": 3, "N": 4, "HAKU": 5, "HATSU": 6, "CHUN": 7}


def ptile(name, red=False):
    if name in HONMAP:
        return Tile(HON, HONMAP[name])
    rank = int(name[0])
    suit = SUITMAP[name[1]]
    return Tile(suit, rank, is_red_dora=red)


def py_score(spec14, win_name, is_tsumo, dora_count=0, riichi=True, pos=1):
    st = pyriichi.GameState()
    st.set_round(Wind.EAST, 1)
    st.set_dealer(0)
    hand = Hand([ptile(n) for n in spec14])
    if riichi:
        hand.set_riichi(True, turn=1)
    win_tile = ptile(win_name)
    combos = hand.get_winning_combinations(win_tile, is_tsumo=is_tsumo)
    if not combos:
        return {"error": "no winning combination"}
    yaku = YakuChecker().check_all(hand, win_tile, combos[0], st,
                                   is_tsumo=is_tsumo, player_position=pos)
    names = [y.yaku.name for y in yaku]
    sc = ScoreCalculator().calculate(hand, win_tile, combos[0], yaku, dora_count, st,
                                     is_tsumo=is_tsumo, player_position=pos)
    return {"yaku": names, "han": sc.han, "fu": sc.fu,
            "total": sc.total_points,
            "dealer_pay": sc.dealer_payment, "nondealer_pay": sc.non_dealer_payment,
            "combos": len(combos)}


def show_py(label, r, expect=None):
    w(f"\n[{label}]")
    if "error" in r:
        w(f"  ERROR: {r['error']}")
        results.append((label, False, r["error"], "ok", ""))
        return
    w(f"  yaku={r['yaku']}")
    w(f"  han={r['han']} fu={r['fu']} total={r['total']} "
      f"dealer={r['dealer_pay']} nondealer={r['nondealer_pay']} combos={r['combos']}")
    if expect:
        for y in expect:
            check(f"{label} 含 {y}", y in r["yaku"], True)


w("\n--- B01 基准 ---")
B01_PY = ["5m", "6m", "7m", "2p", "2p", "5p", "6p", "7p", "5s", "6s", "7s", "HATSU", "HATSU"]

# 荣和：13 张 + 和牌张
r = py_score(B01_PY, "HATSU", False, dora_count=1)
show_py("荣和 發", r, ["RIICHI", "SANSHOKU_DOUJUN", "HATSU"])
check("荣和發 点数", r.get("total"), 8000)

r = py_score(B01_PY, "2p", False, dora_count=1)
show_py("荣和 2p", r, ["RIICHI", "SANSHOKU_DOUJUN"])
check("荣和2p 点数", r.get("total"), 8000)
check("荣和2p 符", r.get("fu"), 40)

# 自摸：需要把自摸张放进手牌（14 张）
r = py_score(B01_PY + ["HATSU"], "HATSU", True, dora_count=1)
show_py("自摸 發", r, ["RIICHI", "SANSHOKU_DOUJUN", "HATSU", "MENZEN_TSUMO"])
check("自摸發 番", r.get("han"), 6)
check("自摸發 total", r.get("total"), 12000)  # 跳满总点数 12000

r = py_score(B01_PY + ["2p"], "2p", True, dora_count=1)
show_py("自摸 2p", r, ["RIICHI", "SANSHOKU_DOUJUN", "MENZEN_TSUMO"])
check("自摸2p 番", r.get("han"), 5)

w("\n--- 役种覆盖 ---")
r = py_score(["2m", "3m", "5m", "6m", "7m", "2p", "3p", "4p", "5p", "6p", "7p", "8s", "8s", "4m"],
             "4m", False, dora_count=0)
show_py("平和", r, ["PINFU"])

r = py_score(["2m", "3m", "4m", "5m", "6m", "7m", "2p", "3p", "4p", "5p", "6p", "7p", "5s", "5s"],
             "4m", False, dora_count=0)
show_py("断幺九", r, ["TANYAO"])

r = py_score(["1m", "1m", "2m", "2m", "3p", "3p", "4p", "4p", "5s", "5s", "6s", "6s", "E", "E"],
             "E", False, dora_count=0)
show_py("七对子", r, ["CHIITOITSU"])

r = py_score(["1m", "9m", "1p", "9p", "1s", "9s", "E", "S", "W", "N", "HAKU", "CHUN", "1m", "1m"],
             "1m", False, dora_count=0)
show_py("国士无双", r, ["KOKUSHI_MUSOU"])

w("\n--- 性能 ---")
st = pyriichi.GameState()
st.set_round(Wind.EAST, 1)
st.set_dealer(0)
hand = Hand([ptile(n) for n in B01_PY])
hand.set_riichi(True, turn=1)
wt = ptile("HATSU")
combos = hand.get_winning_combinations(wt, is_tsumo=False)
combos_fast = combos[0]
N = 1000
t0 = time.perf_counter()
for _ in range(N):
    yk = YakuChecker().check_all(hand, wt, combos_fast, st, is_tsumo=False, player_position=1)
el = time.perf_counter() - t0
w(f"  {N} 次役判定: {el:.3f}s ({el / N * 1000:.3f} ms/次)")

t0 = time.perf_counter()
for _ in range(N):
    ScoreCalculator().calculate(hand, wt, combos_fast, yk, 1, st, is_tsumo=False, player_position=1)
el = time.perf_counter() - t0
w(f"  {N} 次算点: {el:.3f}s ({el / N * 1000:.3f} ms/次)")

t0 = time.perf_counter()
for _ in range(N):
    hand.get_winning_combinations(wt, is_tsumo=False)
el = time.perf_counter() - t0
w(f"  {N} 次和牌分解: {el:.3f}s ({el / N * 1000:.3f} ms/次)")


# =====================================================================
w("\n")
w("=" * 74)
w("汇总")
w("=" * 74)
passed = sum(1 for r in results if r[1])
total = len(results)
w(f"通过 {passed}/{total}")
for name, ok, got, exp, note in results:
    if not ok:
        w(f"  FAIL: {name} got={got} expect={exp}")

with open(r"D:\majiang\verify\results\t1_out.txt", "w", encoding="utf-8") as f:
    f.write(out.getvalue())
print(f"PASS {passed}/{total}")
