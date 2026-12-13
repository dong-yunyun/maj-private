import io
import inspect
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "vendor")))

import pyriichi

out = io.StringIO()

def w(s=""):
    out.write(s + "\n")

names = [
    "Tile", "Hand", "Meld", "MeldType", "Suit", "Wind",
    "GameState", "GamePhase", "GameAction", "RuleEngine", "RulesetConfig",
    "ScoreCalculator", "ScoreResult", "WinResult", "YakuChecker", "YakuResult",
    "RyuukyokuType", "RyuukyokuResult", "ActionResult", "TileSet",
]

for n in names:
    obj = getattr(pyriichi, n, None)
    if obj is None:
        w(f"{n}: MISSING")
        continue
    w("=" * 66)
    w(f"{n}  ({type(obj).__name__})  mod={getattr(obj, '__module__', '?')}")
    if inspect.isclass(obj):
        try:
            w("  __init__: " + str(inspect.signature(obj.__init__)))
        except Exception as e:
            w(f"  init sig err: {e}")
        methods = []
        for m in dir(obj):
            if m.startswith("_"):
                continue
            try:
                sig = str(inspect.signature(getattr(obj, m)))
            except Exception:
                sig = "(?)"
            methods.append(f"    {m}{sig}")
        if methods:
            w("  members:")
            for m in methods:
                w(m)
    elif inspect.isfunction(obj):
        w("  " + str(inspect.signature(obj)))

w("\n=== enum values ===")
for n in ("Wind", "Suit", "MeldType", "GamePhase", "GameAction", "Yaku", "RyuukyokuType"):
    e = getattr(pyriichi, n, None)
    if e is None:
        continue
    w(f"-- {n} --")
    try:
        for member in e:
            w(f"   {member.name} = {member.value}")
    except Exception as ex:
        w(f"   iterate err: {ex}")

with open(r"D:\majiang\verify\results\pyriichi_api.txt", "w", encoding="utf-8") as f:
    f.write(out.getvalue())
print("written", len(out.getvalue()))
