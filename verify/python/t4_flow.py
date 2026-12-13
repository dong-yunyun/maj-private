"""pyriichi 对局流程压测：能否跑完整局、确定性、振听可用性"""
import io
import random
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.abspath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "vendor")))

import pyriichi
from pyriichi import RuleEngine, GamePhase, GameAction, TileSet, Tile
from pyriichi.tiles import Suit
from pyriichi.game_state import Wind

out = io.StringIO()

def w(s=""):
    out.write(str(s) + "\n")

MAN, PIN, SOU, HON = Suit.MANZU, Suit.PINZU, Suit.SOUZU, Suit.HONORS


def fixed_wall():
    order = [(Suit.MANZU, i) for i in range(1, 10)] + \
            [(Suit.PINZU, i) for i in range(1, 10)] + \
            [(Suit.SOUZU, i) for i in range(1, 10)] + \
            [(Suit.HONORS, i) for i in range(1, 8)]
    tiles = []
    for suit, rank in order:
        for _ in range(4):
            tiles.append(Tile(suit, rank))
    return tiles


CALLS = (GameAction.PON, GameAction.CHI, GameAction.KAN,
         GameAction.DECLARE_ANKAN, GameAction.DECLARE_RIICHI)


def play_one(seed=None, allow_calls=False, inject=False, max_steps=4000):
    """返回 dict: phase, steps, winner, ryuukyoku_type, error"""
    if seed is not None:
        random.seed(seed)
    eng = RuleEngine(4)
    eng.start_game()
    eng.start_round()
    if inject:
        eng._tile_set = TileSet(fixed_wall())
    eng.deal()

    steps = 0
    try:
        for step in range(max_steps):
            ph = eng.get_phase()
            if ph in (GamePhase.WINNING, GamePhase.RYUUKYOKU, GamePhase.ENDED):
                break
            steps += 1

            wait = eng.waiting_for_actions
            if not wait:
                cur = eng.get_current_player()
                acts = list(eng.get_available_actions(cur))
                if not acts:
                    return dict(phase=ph.name, steps=steps, error="NO_ACTIONS")
                wait = {cur: acts}

            player = sorted(wait.keys())[0]
            acts = list(wait[player])

            chosen = None
            if GameAction.TSUMO in acts:
                chosen = GameAction.TSUMO
            elif GameAction.RON in acts:
                chosen = GameAction.RON
            elif GameAction.DISCARD in acts:
                chosen = GameAction.DISCARD
            elif GameAction.DRAW in acts:
                chosen = GameAction.DRAW
            elif allow_calls:
                for a in CALLS:
                    if a in acts and random.random() < 0.5:
                        chosen = a
                        break
                if chosen is None and GameAction.PASS in acts:
                    chosen = GameAction.PASS
            elif GameAction.PASS in acts:
                chosen = GameAction.PASS

            if chosen is None:
                chosen = acts[0]

            kw = {}
            tile = None
            hand = eng.get_hand(player)
            if chosen == GameAction.DISCARD:
                if hand.tiles:
                    tile = random.choice(hand.tiles)
            elif chosen in (GameAction.PON, GameAction.KAN, GameAction.CHI):
                tile = eng.get_last_discard()
            elif chosen in (GameAction.DECLARE_ANKAN, GameAction.DECLARE_RIICHI):
                if hand.tiles:
                    tile = random.choice(hand.tiles)
            elif chosen in (GameAction.TSUMO, GameAction.RON):
                tile = None

            res = eng.execute_action(player, chosen, tile=tile, **kw)

        ph = eng.get_phase()
        ws = [s for s in eng.game_state.scores]
        return dict(phase=ph.name, steps=steps, scores=ws, error=None,
                    ryuukyoku=res.ryuukyoku.ryuukyoku_type.name if (res and getattr(res, "ryuukyoku", None)) else None,
                    winners=res.winners if res else None)
    except Exception as e:
        return dict(phase="EXC", steps=steps,
                    error=f"{type(e).__name__}: {e}", tb=traceback.format_exc())


w("=" * 74)
w("1) 单局演练（详细日志）")
w("=" * 74)
r = play_one(seed=42, allow_calls=False)
w(f"  结果: { {k: v for k, v in r.items() if k != 'tb'} }")
if r.get("tb"):
    w(r["tb"])

w("\n")
w("=" * 74)
w("2) 批量压测")
w("=" * 74)

for label, allow_calls, inject in [
    ("无副露策略", False, False),
    ("可副露策略", True, False),
    ("固定牌山+副露", True, True),
]:
    N = 100
    ok = 0
    errs = {}
    phases = {}
    t0 = time.perf_counter()
    for i in range(N):
        rr = play_one(seed=i, allow_calls=allow_calls, inject=inject)
        if rr["error"]:
            errs[rr["error"][:80]] = errs.get(rr["error"][:80], 0) + 1
        else:
            ok += 1
            phases[rr["phase"]] = phases.get(rr["phase"], 0) + 1
    el = time.perf_counter() - t0
    w(f"\n[{label}] {N} 局: 成功 {ok}  耗时 {el:.1f}s ({el / N * 1000:.0f} ms/局)")
    if phases:
        w(f"  结束阶段分布: {phases}")
    if errs:
        w(f"  错误分布:")
        for k, v in sorted(errs.items(), key=lambda x: -x[1])[:6]:
            w(f"    x{v}  {k}")

w("\n")
w("=" * 74)
w("3) 确定性验证")
w("=" * 74)
a = play_one(seed=123, allow_calls=True, inject=False)
b = play_one(seed=123, allow_calls=True, inject=False)
w(f"  random.seed(123) 两次: scores相同={a.get('scores') == b.get('scores')} "
  f"phase={a.get('phase')}/{b.get('phase')} steps={a.get('steps')}/{b.get('steps')}")

a = play_one(seed=None, allow_calls=True, inject=True)
b = play_one(seed=None, allow_calls=True, inject=True)
w(f"  注入固定牌山两次: scores相同={a.get('scores') == b.get('scores')} "
  f"phase={a.get('phase')}/{b.get('phase')} steps={a.get('steps')}/{b.get('steps')}")

c = play_one(seed=None, allow_calls=True, inject=True)
w(f"  固定牌山+不同随机动作 → scores={c.get('scores')} (应与上不同)")

w("\n")
w("=" * 74)
w("4) 振听函数实测（发牌后）")
w("=" * 74)
random.seed(7)
eng = RuleEngine(4)
eng.start_game()
eng.start_round()
eng.deal()
for fn in ("is_furiten", "check_furiten_discards", "check_furiten_riichi", "check_furiten_temp"):
    try:
        w(f"  {fn}(0) = {getattr(eng, fn)(0)}")
    except Exception as e:
        w(f"  {fn}(0) 异常: {type(e).__name__}: {e}")
try:
    w(f"  check_ryuukyoku() = {eng.check_ryuukyoku()}")
except Exception as e:
    w(f"  check_ryuukyoku 异常: {e}")

# tenpai hint
try:
    h = eng.get_hand(0)
    hint = eng.get_tenpai_hint_after_discard(0, h.tiles[0])
    w(f"  get_tenpai_hint_after_discard = {hint}")
except Exception as e:
    w(f"  tenpai hint 异常: {type(e).__name__}: {e}")

with open(r"D:\majiang\verify\results\t4_out.txt", "w", encoding="utf-8") as f:
    f.write(out.getvalue())
print("written")
