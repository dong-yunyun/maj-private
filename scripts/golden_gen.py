"""golden 基准生成/回归入口（F-148 / REQ-801）。

复制改造自 `verify/python/t2_fixed.py`：
  * 保留 `../vendor` 定位（从 `scripts/` 解析到 `verify/vendor`）与 `ck()` 断言框架；
  * 保留 B01 四例（含 136 索引与赤宝牌副本规则）与役种覆盖用例；
  * 输出改到 `data/golden/`；新增 `--json`（写 golden）与 `--compare`（复算比对，0 偏差才 0 退出）；
  * 默认**不写** `verify/results/`（只有显式 `--also-write-legacy` 才写历史文本留档）。

用法：
    python -X utf8 scripts/golden_gen.py --json data/golden
    python -X utf8 scripts/golden_gen.py --compare data/golden
    python -X utf8 scripts/golden_gen.py --compare data/golden --sample-jsonl data/golden/sample_compare.jsonl

`--sample-jsonl` 是 REQ-802 的抽样双向比对输入：`examples/sample_compare.rs` 输出的
JSONL（含每个用例的输入与引擎结果），本脚本用 `verify/vendor/mahjong` 2.3.0 复算
并断言 番/符/点 三项一致率 100%。
"""

import argparse
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
VENDOR = os.path.abspath(os.path.join(HERE, "..", "verify", "vendor"))
if not os.path.isdir(VENDOR):
    VENDOR = os.path.abspath(os.path.join(HERE, "..", "vendor"))
sys.path.insert(0, VENDOR)

DEFAULT_GOLDEN_DIR = os.path.join(REPO_ROOT, "data", "golden")
GOLDEN_NAME = "golden.json"
LEGACY_OUT = os.path.join(REPO_ROOT, "verify", "results", "t2_out.txt")

# mahjong 2.3.0（离线基准库）
from mahjong.hand_calculating.hand import HandCalculator  # noqa: E402
from mahjong.hand_calculating.hand_config import HandConfig, OptionalRules  # noqa: E402
from mahjong.meld import Meld  # noqa: E402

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
# B01（136 索引规则：kind34*4 + copy；赤宝牌 = 该种牌 copy 0）
# =========================================================
EAST, SOUTH = 27, 28
K = {"5m": 4, "6m": 5, "7m": 6, "2p": 10, "5p": 13, "6p": 14, "7p": 15,
     "5s": 22, "6s": 23, "7s": 24, "CHUN": 33, "HATSU": 32, "HAKU": 31}


def mj_hand(aka_5s=True):
    """13 张：567m 567p 567s 22p 發發；5s 用赤副本"""
    return [
        K["5m"] * 4 + 1, K["6m"] * 4 + 0, K["7m"] * 4 + 0,
        K["2p"] * 4 + 0, K["2p"] * 4 + 1,
        K["5p"] * 4 + 1, K["6p"] * 4 + 0, K["7p"] * 4 + 0,
        K["5s"] * 4 + (0 if aka_5s else 1), K["6s"] * 4 + 0, K["7s"] * 4 + 0,
        K["HATSU"] * 4 + 0, K["HATSU"] * 4 + 1,
    ]


HONOR34 = {"E": 27, "S": 28, "W": 29, "N": 30, "HAKU": 31, "HATSU": 32, "CHUN": 33}


def kind34(name):
    if name in HONOR34:
        return HONOR34[name]
    rank = int(name[0])
    suit = name[1]
    return {"m": 0, "p": 9, "s": 18}[suit] + rank - 1


def tiles_136(spec):
    """按出现次序分配副本；"0m"/"0p"/"0s" 表示赤五（copy=0）。"""
    used = {}
    result = []
    for token in spec:
        if len(token) == 2 and token[0] == "0" and token[1] in "mps":
            kind = "5" + token[1]
            copy = 0
            used[kind] = max(used.get(kind, 0), 1)
        else:
            kind = token
            copy = used.get(kind, 0)
            if copy == 0 and kind.startswith("5") and kind[1] in "mps":
                copy = 1
            used[kind] = copy + 1
        result.append(kind34(kind) * 4 + copy)
    return result


def make_case(case_id, tiles14, win_tile, config, *, expected_han=None,
              expected_total=None, expected_yaku=None, melds=None,
              dora_indicators=None):
    r = HandCalculator().estimate_hand_value(
        tiles14, win_tile, melds=melds, config=config,
        dora_indicators=dora_indicators)
    w(f"\n[{case_id}]")
    if r.error:
        w(f"  ERROR: {r.error}")
        ck(f"{case_id}.ok", False, True)
        return {"id": case_id, "error": r.error}
    names = [y.name for y in r.yaku]
    w(f"  yaku={names} han={r.han} fu={r.fu} total={r.cost['total']}")
    if expected_han is not None:
        ck(f"{case_id}.han", r.han, expected_han)
    if expected_total is not None:
        ck(f"{case_id}.total", r.cost["total"], expected_total)
    for needle in expected_yaku or []:
        ck(f"{case_id}.{needle}", any(needle in n for n in names), True)
    return {
        "id": case_id,
        "source": "mahjong-2.3.0",
        "han": r.han,
        "fu": r.fu,
        "total": r.cost["total"],
        "yaku": names,
    }


def build_cases():
    cases = []

    # ---- B01 四例 ----
    for label, win, tsumo, exp_han, exp_total in [
        ("b01_ron_hatsu", "HATSU", False, 5, 8000),
        ("b01_ron_2p", "2p", False, 4, 8000),
        ("b01_tsumo_hatsu", "HATSU", True, 6, 12000),
        ("b01_tsumo_2p", "2p", True, 5, 8000),
    ]:
        tiles14 = mj_hand(True) + [K[win] * 4 + 2]
        cfg = HandConfig(is_tsumo=tsumo, is_riichi=True,
                         player_wind=SOUTH, round_wind=EAST,
                         options=OptionalRules(has_aka_dora=True, has_open_tanyao=True))
        cases.append(make_case(
            label, tiles14, tiles14[-1], cfg,
            expected_han=exp_han, expected_total=exp_total,
            expected_yaku=["Sanshoku", "Dora"] + (["hatsu"] if win == "HATSU" else [])))

    base_cfg = HandConfig(is_riichi=True, player_wind=SOUTH, round_wind=EAST,
                          options=OptionalRules(has_open_tanyao=True))

    # ---- 平和 / 断幺九 / 七对子 / 国士 / 大三元 / 混一色 ----
    spec_cases = [
        ("pinfu", ["2m", "3m", "5m", "6m", "7m", "2p", "3p", "4p",
                   "5p", "6p", "7p", "8s", "8s", "4m"], 13, ["Pinfu"]),
        ("tanyao", ["2m", "3m", "4m", "5m", "6m", "7m", "2p", "3p", "4p",
                    "5p", "6p", "7p", "5s", "5s"], 2, ["Tanyao"]),
        ("chiitoitsu", ["1m", "1m", "2m", "2m", "3p", "3p", "4p", "4p",
                        "5s", "5s", "6s", "6s", "E", "E"], 13, ["Chiitoitsu"]),
        ("kokushi", ["1m", "9m", "1p", "9p", "1s", "9s",
                     "E", "S", "W", "N", "HAKU", "HATSU", "CHUN", "1m"], 13,
         ["Kokushi"]),
        ("daisangen", ["HAKU", "HAKU", "HAKU", "HATSU", "HATSU", "HATSU",
                       "CHUN", "CHUN", "CHUN", "1m", "2m", "3m", "5m", "5m"], 13,
         ["Daisangen"]),
        ("honitsu", ["1m", "2m", "3m", "5m", "5m", "7m", "8m", "9m",
                     "CHUN", "CHUN", "CHUN", "1m", "1m", "1m"], 0,
         ["Honitsu", "chun"]),
    ]
    for case_id, spec, win_pos, expected_yaku in spec_cases:
        tiles = tiles_136(spec)
        cases.append(make_case(case_id, tiles, tiles[win_pos], base_cfg,
                               expected_yaku=expected_yaku))

    # ---- 副露（吃 + 役牌）：open hand 覆盖 ----
    open_spec = ["2m", "3m", "4m", "5m", "6m", "7m",
                 "2p", "2p", "2m", "2m", "3m", "3m", "4m", "4m"]
    # 直接用库文档示例：tiles = man 234567 + pin 22 + sou 234 + honors 555（白）
    from mahjong.tile import TilesConverter
    tiles = TilesConverter.string_to_136_array(man="234567", pin="22",
                                               sou="234", honors="555")
    melds = [Meld(meld_type=Meld.PON,
                  tiles=TilesConverter.string_to_136_array(honors="555"),
                  opened=True)]
    win_tile = TilesConverter.string_to_136_array(man="7")[0]
    dora_ind = [TilesConverter.string_to_136_array(man="6")[0]]
    cfg_open = HandConfig(player_wind=SOUTH, round_wind=EAST,
                          options=OptionalRules(has_open_tanyao=True))
    cases.append(make_case("open_pon_yakuhai", tiles, win_tile, cfg_open,
                           melds=melds, dora_indicators=dora_ind))
    return cases


def _dump_golden(path, payload):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")


def _load_golden(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _compare_cases(expected_cases, actual_cases):
    diffs = []
    exp_map = {item.get("id"): item for item in expected_cases}
    act_map = {item.get("id"): item for item in actual_cases}
    for case_id in sorted(set(exp_map) | set(act_map)):
        if exp_map.get(case_id) != act_map.get(case_id):
            diffs.append(case_id)
    return (not diffs), diffs


def _ryuukyoku_ok(item):
    """majsoul 口径：4 人 noten_pool=3000，按听牌/不听拆分。"""
    tenpai = item.get("tenpai") or []
    deltas = item.get("deltas") or []
    if len(tenpai) != 4 or len(deltas) != 4 or sum(deltas) != 0:
        return False
    ready = sum(1 for flag in tenpai if flag)
    if ready == 0 or ready == 4:
        return all(d == 0 for d in deltas)
    pool = 3000
    for seat in range(4):
        expect = (pool // ready) if tenpai[seat] else -(pool // (4 - ready))
        if deltas[seat] != expect:
            return False
    return True


def _sample_mahjong(item):
    """按 sample_compare.rs 的输入约定用 mahjong 2.3.0 复算 番/符/点。

    牌池分配顺序与 Rust `sample_compare.rs::Pool` 完全一致：
    `hand`（和牌前的暗手）→ `win` → 各 `melds[].tiles` → `dora_indicators`。
    """
    hand_tokens = list(item.get("hand") or [])
    win_token = item.get("win")
    if not hand_tokens or not win_token:
        return None
    pool = list(hand_tokens) + [win_token]
    meld_ranges = []
    for meld_spec in item.get("melds") or []:
        tokens = list(meld_spec.get("tiles") or [])
        start = len(pool)
        pool.extend(tokens)
        meld_ranges.append((meld_spec, start, len(pool)))
    dora_start = len(pool)
    dora_tokens = list(item.get("dora_indicators") or [])
    pool.extend(dora_tokens)
    all_tiles = tiles_136(pool)
    hand_len = len(hand_tokens)
    hand_tiles = all_tiles[:hand_len]
    win_tile = all_tiles[hand_len]
    melds = []
    meld_tiles_all = []
    for spec, start, end in meld_ranges:
        meld_tiles = all_tiles[start:end]
        meld_type = spec.get("type")
        if meld_type == "chi":
            melds.append(Meld(meld_type=Meld.CHI, tiles=meld_tiles, opened=True))
        elif meld_type == "pon":
            melds.append(Meld(meld_type=Meld.PON, tiles=meld_tiles, opened=True))
        elif meld_type == "minkan":
            melds.append(Meld(meld_type=Meld.KAN, tiles=meld_tiles, opened=True))
        elif meld_type == "ankan":
            melds.append(Meld(meld_type=Meld.KAN, tiles=meld_tiles, opened=False))
        else:
            return None
        meld_tiles_all.extend(meld_tiles)
    tiles_for_lib = list(hand_tiles) + [win_tile] + meld_tiles_all
    dora_indicators = all_tiles[dora_start:dora_start + len(dora_tokens)] or None
    is_tsumo = bool(item.get("tsumo", False))
    is_riichi = bool(item.get("riichi", False))
    seat_wind = item.get("seat_wind", "S")
    options = OptionalRules(has_aka_dora=True, has_open_tanyao=True,
                            has_double_yakuman=True)
    cfg = HandConfig(is_tsumo=is_tsumo, is_riichi=is_riichi,
                     player_wind=EAST if seat_wind == "E" else SOUTH,
                     round_wind=EAST, options=options)
    r = HandCalculator().estimate_hand_value(
        tiles_for_lib, win_tile, melds=melds or None,
        dora_indicators=dora_indicators, config=cfg)
    if r.error:
        return None
    is_yakuman = any(getattr(y, "is_yakuman", False) for y in (r.yaku or []))
    if is_yakuman:
        base = 8000 * max(1, int(r.han) // 13)
        # 役满点数不依赖符数：引擎侧 `FuResult::NotApplicable` 读作 0，两侧统一按 0 比较。
        fu = 0
    else:
        fu = int(r.fu)
        if r.han >= 5:
            if r.han >= 13:
                base = 8000  # 数え役満（kazoe_limit=限定）
            elif r.han >= 11:
                base = 6000
            elif r.han >= 8:
                base = 4000
            elif r.han >= 6:
                base = 3000
            else:
                base = 2000
        else:
            base = min(fu * (2 ** (2 + int(r.han))), 2000)
    return {"han": r.han, "fu": fu, "points": base}


def _compare_sample_jsonl(path):
    total = 0
    compared = 0
    mismatches = []
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            total += 1
            kind = item.get("category") or "hand"
            if kind == "ryuukyoku":
                if _ryuukyoku_ok(item):
                    compared += 1
                else:
                    mismatches.append("%s: noten penalty mismatch tenpai=%r deltas=%r"
                                      % (item.get("id"), item.get("tenpai"),
                                         item.get("deltas")))
                continue
            expected = _sample_mahjong(item)
            engine = item.get("engine") or {}
            if expected is None:
                mismatches.append("%s: mahjong compute error" % (item.get("id"),))
                continue
            for field in ("han", "fu", "points"):
                if int(expected.get(field, -1)) != int(engine.get(field, -2)):
                    mismatches.append("%s: %s expected=%r engine=%r"
                                      % (item.get("id"), field,
                                         expected.get(field), engine.get(field)))
                    break
            else:
                compared += 1
    return total, compared, mismatches


def main(argv=None):
    parser = argparse.ArgumentParser(description="golden 生成 / 回归（REQ-801）")
    parser.add_argument("--json", nargs="?", const=DEFAULT_GOLDEN_DIR, default=None,
                        metavar="DIR", help="生成 golden JSON 到 DIR（默认 data/golden）")
    parser.add_argument("--compare", nargs="?", const=DEFAULT_GOLDEN_DIR, default=None,
                        metavar="DIR", help="复算并与 DIR/golden.json 比对（0 偏差才 0 退出）")
    parser.add_argument("--sample-jsonl", default=None, metavar="PATH",
                        help="REQ-802：比对 sample_compare.rs 输出的抽样 JSONL")
    parser.add_argument("--also-write-legacy", action="store_true",
                        help="额外写 verify/results/t2_out.txt（默认不写）")
    args = parser.parse_args(argv)

    cases = build_cases()
    w("\n" + "=" * 72)
    passed = sum(1 for x in res if x[1])
    failed = [x for x in res if not x[1]]
    w(f"通过 {passed}/{len(res)}")
    for name, ok, got, expect in failed:
        w(f"  FAIL {name}: got={got} expect={expect}")

    sample_ok = True
    if args.sample_jsonl:
        total, compared, mismatches = _compare_sample_jsonl(args.sample_jsonl)
        w("\n" + "=" * 72)
        w("[sample-compare] total=%d compared=%d mismatches=%d rate=%.2f%%"
          % (total, compared, len(mismatches),
             (100.0 * compared / total) if total else 0.0))
        for item in mismatches[:10]:
            w("  MISMATCH " + item)
        if total < 200 or mismatches or compared != total:
            w("FAIL sample-compare")
            sample_ok = False
        else:
            w("PASS sample-compare (>=200 cases, 100% agreement on han/fu/points)")

    if args.also_write_legacy:
        os.makedirs(os.path.dirname(LEGACY_OUT), exist_ok=True)
        with open(LEGACY_OUT, "w", encoding="utf-8") as handle:
            handle.write(out.getvalue())

    if args.compare is not None:
        golden_path = args.compare
        if os.path.isdir(golden_path):
            golden_path = os.path.join(golden_path, GOLDEN_NAME)
        if not os.path.exists(golden_path):
            print("[golden] missing golden file: %s" % (golden_path,), file=sys.stderr)
            return 1
        frozen = _load_golden(golden_path)
        ok, diffs = _compare_cases(frozen.get("cases") or [], cases)
        print("[golden] compare golden=%s cases=%d diffs=%d"
              % (golden_path, len(cases), len(diffs)), file=sys.stderr)
        if not ok:
            for item in diffs:
                print("[golden] DIFF %s" % (item,), file=sys.stderr)
            print(out.getvalue())
            return 1
        w("\n[golden] compare OK: 0 deviations")
    elif args.json is not None or (args.sample_jsonl is None and args.compare is None):
        target_dir = args.json if args.json is not None else DEFAULT_GOLDEN_DIR
        os.makedirs(target_dir, exist_ok=True)
        golden_path = os.path.join(target_dir, GOLDEN_NAME)
        payload = {
            "schema_version": 1,
            "source": "mahjong 2.3.0 (verify/vendor)",
            "cases": cases,
        }
        _dump_golden(golden_path, payload)
        print("[golden] wrote %s cases=%d" % (golden_path, len(cases)), file=sys.stderr)

    print(out.getvalue())
    if failed or not sample_ok:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
