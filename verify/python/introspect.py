import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "vendor")))

import io

out = io.StringIO()

def w(s=""):
    out.write(s + "\n")

# ---------- mahjong ----------
w("=" * 70)
w("mahjong 2.3.0")
w("=" * 70)
import mahjong
w(f"version: {getattr(mahjong, '__version__', '?')}")
w(f"path: {mahjong.__file__}")

import pkgutil
w("\nsubmodules:")
for m in pkgutil.walk_packages(mahjong.__path__, prefix="mahjong."):
    w("  " + m.name)

w("\n--- key classes ---")
from mahjong.hand_calculating.hand import HandCalculator
from mahjong.hand_calculating.hand_config import HandConfig, OptionalRules
from mahjong.tile import TilesConverter
from mahjong.shanten import Shanten

import inspect

for cls in (HandCalculator, HandConfig, OptionalRules):
    w(f"\n{cls.__module__}.{cls.__name__}")
    try:
        w("  signature: " + str(inspect.signature(cls.__init__)))
    except Exception as e:
        w(f"  sig err: {e}")
    fields = getattr(cls, "__dataclass_fields__", None)
    if fields:
        for k in fields:
            w(f"    field: {k}")

w("\nestimate_hand_value signature:")
w("  " + str(inspect.signature(HandCalculator.estimate_hand_value)))

w("\nTilesConverter methods:")
for n in dir(TilesConverter):
    if not n.startswith("_"):
        w("  " + n)

# ---------- pyriichi ----------
w("\n")
w("=" * 70)
w("pyriichi 0.1.1")
w("=" * 70)
import pyriichi
w(f"version: {getattr(pyriichi, '__version__', '?')}")
w(f"path: {pyriichi.__file__}")

import pkgutil
w("\nsubmodules:")
for m in pkgutil.walk_packages(pyriichi.__path__, prefix="pyriichi."):
    w("  " + m.name)

w("\ntop-level names:")
for n in sorted(dir(pyriichi)):
    if not n.startswith("_"):
        obj = getattr(pyriichi, n)
        kind = type(obj).__name__
        w(f"  {n} ({kind})")

with open(r"D:\majiang\verify\results\api_dump.txt", "w", encoding="utf-8") as f:
    f.write(out.getvalue())
print("written", len(out.getvalue()))
