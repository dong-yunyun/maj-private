"""复盘 HTTP 面独立补盲（TC-041 / TC-042 / TC-043 / TC-051）。

既有 `tests/integration/snapshot_replay_case.py` 证明的是「摘要级」一致（状态指纹 + 链环摘要）；
REQ-703 的字面要求是「**跳转到第 n 步后视图**与该局第 n 步的确定性重放结果**逐字段一致**
（手牌/牌河/副露/点数/宝牌），不一致时界面必须报警而不是静默展示」。因此本文件从
`GET /replay/<seed>?step=n` 的**响应体**出发断言：

  * 记录落盘齐全（events/meta/settlement/snapshot，meta 含 seed+preset）——REQ-901；
  * `?step=n` 是否真的返回**第 n 步视图**（IF-H05 的 `view`）——REQ-703 的可观察前提；
  * 越界/负数/非数字的下标是否一律 4xx（不泄露 5xx、不静默 200）——REQ-703 边界；
  * 人为污染一条 message 后，`?step=n` 是否报警（422）而不是静默展示旧结果——REQ-703。

记录目录由 `scripts/test.ps1` 预建；对局种子 = RIMJ_E2E_SEED + 10，被污染副本用 + 11。
"""

import json
import os
import sys
import threading
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, HERE)

from _harness import case, env_path, run_all  # noqa: E402
from rimj import telemetry  # noqa: E402
from rimj.bots.random_bot import RandomBot  # noqa: E402
from rimj.bridge.client import BridgeClient  # noqa: E402
from rimj.config import Config, default_bridge_bin  # noqa: E402
from rimj.contracts.view_schema import VIEW_FIELDS  # noqa: E402
from rimj.main import make_replay_verifier  # noqa: E402
from rimj.records.writer import RecordWriter  # noqa: E402
from rimj.server.router import RimjHttpServer  # noqa: E402
from rimj.session.match import FINISHED, Match, auto_choice  # noqa: E402

# 与 ws 套件同理：本脚本要跑一整局，产品每步两行日志会把门禁日志顶到截断上限。
EMITS = {"count": 0}


def _quiet_emit(stage, message, **fields):
    EMITS["count"] += 1
    return None


telemetry.emit = _quiet_emit

SEED_OFFSET = 10
TAMPER_OFFSET = 11
OBS = {}


class ScriptedHuman:
    def choose(self, seat, window_id, options, deadline):
        return auto_choice(options)


def _http_get(base, path):
    request = urllib.request.Request(base + path, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8")
        try:
            payload = json.loads(body)
        except ValueError:
            payload = {"raw": body[:200]}
        return error.code, payload


def _mutate_json_line(line):
    """把一行 JSON 的**第一个叶子值**改掉（保持 JSON 合法），用于「人为污染事件流」。

    与具体字段名/牌面表示无关：RecordLine 的字段名随引擎版本变化，硬编码 `"1m"` 会
    定位失败（EV-138 实测：events.jsonl 1553 行里没有 `"1m"` 字样）。改 id/type 之类的叶子
    足以让重放解码失败或状态分叉，从而触发 422 REPLAY_MISMATCH。
    """
    payload = json.loads(line)
    changed = []

    def walk(node):
        if isinstance(node, dict):
            for key in list(node):
                value = node[key]
                if isinstance(value, bool):
                    node[key] = not value
                    changed.append(key)
                    return True
                if isinstance(value, int):
                    node[key] = value + 1
                    changed.append(key)
                    return True
                if isinstance(value, str) and value:
                    node[key] = value + "x"
                    changed.append(key)
                    return True
                if walk(value):
                    return True
        elif isinstance(node, list):
            for item in node:
                if walk(item):
                    return True
        return False

    if not walk(payload):
        return None
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")), changed[0]


def _tamper(records_root, seed, tamper_seed):
    """复制一份记录，把**最早一条** message_processed 改掉。

    污染点必须尽量靠前：`?step=n` 只重放到第 n 个 processed，若污染在 n 之后，
    该跳转点仍会「对得上」，TC-043 就会因用例自身选址错误而红（EV-138 前的教训）。
    """
    source = os.path.join(records_root, str(seed))
    target = os.path.join(records_root, str(tamper_seed))
    for name in ("meta.json", "settlement.json"):
        with open(os.path.join(source, name), "r", encoding="utf-8") as handle:
            text = handle.read()
        with open(os.path.join(target, name), "w", encoding="utf-8") as handle:
            handle.write(text)
    with open(os.path.join(source, "events.jsonl"), "r", encoding="utf-8") as handle:
        lines = handle.readlines()

    tampered_at = None
    for index, line in enumerate(lines):
        if "message_processed" not in line:
            continue
        mutated = _mutate_json_line(line)
        if mutated is None:
            continue
        lines[index] = mutated[0] + "\n"
        tampered_at = (index + 1, mutated[1])
        break
    assert tampered_at is not None, (
        "未能定位可污染的 message_processed 行（events.jsonl 行数=%d）" % (len(lines),))
    with open(os.path.join(target, "events.jsonl"), "w", encoding="utf-8") as handle:
        handle.writelines(lines)
    return tampered_at


def _observe():
    if OBS:
        return OBS

    records_root = env_path("RIMJ_RECORDS_DIR", "pwsh 必须预建记录目录")
    base = int(os.environ.get("RIMJ_E2E_SEED", "20261214"))
    seed = base + SEED_OFFSET
    tamper_seed = base + TAMPER_OFFSET
    config = Config(
        port=0,
        seed=seed,
        preset="majsoul",
        players=["human", "random", "random", "random"],
        records_dir=records_root,
        bridge_bin=default_bridge_bin(),
    )

    writer = RecordWriter(records_root, seed, "majsoul").open()
    client = BridgeClient([config.bridge_bin])
    bots = {seat: RandomBot(seed + 31 * seat) for seat in (1, 2, 3)}
    match = Match(config, client, bots, human_policy=ScriptedHuman(), writer=writer)
    match.start()
    state = match.run_to_end()
    writer.close()
    client.close()
    assert state == FINISHED, "对局未打到终局: %r (%s/%s)" % (
        state, match.failure_code, match.failure_detail)

    settlement = match.settlement or {}
    chain_steps = ((settlement.get("replay_chain") or {}).get("steps") or [])
    total = len(chain_steps)
    assert total > 10, "replay_chain 步数过少: %d" % (total,)

    OBS["tampered"] = _tamper(records_root, seed, tamper_seed)

    httpd = RimjHttpServer(config, status_provider=match,
                           replay_verifier=make_replay_verifier(config))
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base_url = "http://127.0.0.1:%d" % (httpd.port,)
    OBS.update({"seed": seed, "tamper_seed": tamper_seed, "total": total,
                "records_root": records_root, "settlement": settlement,
                "httpd": httpd, "base_url": base_url})
    OBS["list"] = _http_get(base_url, "/replay/list")
    OBS["detail"] = _http_get(base_url, "/replay/%d" % (seed,))
    picks = {"first": 1, "mid": max(1, total // 2), "last": total}
    OBS["picks"] = picks
    OBS["steps"] = {}
    for name, step in picks.items():
        OBS["steps"][name] = _http_get(
            base_url, "/replay/%d?step=%d" % (seed, step))
    OBS["bounds"] = {}
    for raw in ("0", "-1", "%d" % (total + 1), "999999", "abc", "1.5", ""):
        OBS["bounds"][raw] = _http_get(
            base_url, "/replay/%d?step=%s" % (seed, raw))
    OBS["tamper"] = _http_get(
        base_url, "/replay/%d?step=%d" % (tamper_seed, max(1, total // 2)))
    OBS["tamper_detail"] = _http_get(base_url, "/replay/%d" % (tamper_seed,))
    OBS["_ready"] = True
    return OBS


@case("TC-051", "每局落盘齐全：events/meta/settlement/snapshot + seed/preset（REQ-901）")
def tc051():
    obs = _observe()
    directory = os.path.join(obs["records_root"], str(obs["seed"]))
    names = sorted(os.listdir(directory))
    for required in ("events.jsonl", "meta.json", "settlement.json", "snapshot.json"):
        assert required in names, "记录目录缺 %s（实际=%r）" % (required, names)
    with open(os.path.join(directory, "meta.json"), "r", encoding="utf-8") as handle:
        meta = json.load(handle)
    assert int(meta.get("seed") or -1) == obs["seed"], "meta.seed=%r" % (meta.get("seed"),)
    assert meta.get("preset") == "majsoul", "meta.preset=%r" % (meta.get("preset"),)
    with open(os.path.join(directory, "events.jsonl"), "r", encoding="utf-8") as handle:
        first = json.loads(handle.readline())
    assert "header" in first, "events.jsonl 首行不是 RecordLine::Header: %r" % (first,)
    return "files=%r meta.seed=%s preset=%s replay_steps=%d" % (
        names, meta.get("seed"), meta.get("preset"), obs["total"])


@case("TC-041", "?step=n 返回第 n 步视图（22 字段），三跳转点均可取（REQ-703/U4）")
def tc041():
    obs = _observe()
    evaluated = []
    for name, step in obs["picks"].items():
        status, payload = obs["steps"][name]
        assert status == 200, "%s(step=%d) status=%r body=%r" % (
            name, step, status, payload)
        view = payload.get("view")
        assert isinstance(view, dict), (
            "%s(step=%d, N=%r) 响应缺第 n 步视图，只有键 %r：REQ-703 的「逐字段一致」"
            "没有可观察对象" % (name, step, payload.get("N"), sorted(payload)))
        actual = set(view)
        expected = set(VIEW_FIELDS)
        assert actual == expected, "%s(step=%d) 视图字段不一致: missing=%s extra=%s" % (
            name, step, sorted(expected - actual), sorted(actual - expected))
        for field in ("hand", "discards", "melds", "scores", "dora_indicators"):
            assert field in view, "%s(step=%d) 视图缺关键字段 %s" % (name, step, field)
        evaluated.append("%s step=%d fields=%d" % (name, step, len(actual)))
    return " | ".join(evaluated)


@case("TC-042", "?step=n 的越界与非法下标一律 4xx；空值等价于「未带 step」（REQ-703 边界）")
def tc042():
    obs = _observe()
    bad = []
    for raw, (status, payload) in obs["bounds"].items():
        if raw == "":
            continue  # 空值单独判（见下）
        if status < 400 or status >= 500:
            bad.append("step=%r -> status=%r payload=%r" % (raw, status, payload))
    assert not bad, "下列越界请求未按 4xx 拒绝: %s" % ("; ".join(bad),)
    # `?step=`（空值）：`parse_qs` 默认丢弃空值，等价于「未带 step」→ 全量详情 200。
    # 这是 HTTP 语义而非缺陷（EV-142 的误报原因），单独断言其形状。
    blank_status, blank_payload = obs["bounds"][""]
    assert blank_status == 200 and "events" in blank_payload and "settlement" in blank_payload, (
        "空 step 应等价于未带 step，返回全量详情: status=%r keys=%r"
        % (blank_status, sorted(blank_payload)))
    detail = ", ".join("%r->%d/%s" % (raw, status, payload.get("code"))
                       for raw, (status, payload) in sorted(obs["bounds"].items()) if raw)
    return "%s; ''(空)->200 全量详情" % (detail,)


@case("TC-043", "污染一条 message 后 ?step=n 必须报警（422）而非静默展示（REQ-703）")
def tc043():
    obs = _observe()
    status, payload = obs["tamper"]
    assert status == 422, (
        "被污染记录的第 %d 步仍返回 status=%r（应 422 REPLAY_MISMATCH）: %r"
        % (max(1, obs["total"] // 2), status, payload))
    assert payload.get("code") == "REPLAY_MISMATCH", "code=%r" % (payload.get("code"),)
    detail_status, detail_payload = obs["tamper_detail"]
    assert detail_status == 200, "未带 step 的记录详情应仍可读（只读展示）: %r/%r" % (
        detail_status, detail_payload)
    return "tampered step -> 422 %s；detail -> 200" % (payload.get("code"),)


@case("TC-059", "/replay/list 只列三件齐全的对局；坏 seed 返回 404（TP-065/TP-067）")
def tc059():
    obs = _observe()
    status, entries = obs["list"]
    assert status == 200 and isinstance(entries, list), "list=%r/%r" % (status, entries)
    seeds = [entry.get("seed") for entry in entries]
    assert obs["seed"] in seeds, "清单未包含完整对局 seed=%r（实到=%r）" % (
        obs["seed"], seeds)

    # 造一个「不完整目录」（只有 meta.json）——必须不出现在清单里。
    incomplete = obs["seed"] + 3
    directory = os.path.join(obs["records_root"], str(incomplete))
    with open(os.path.join(directory, "meta.json"), "w", encoding="utf-8") as handle:
        json.dump({"seed": incomplete, "preset": "majsoul"}, handle)
    status, entries = _http_get(obs["base_url"], "/replay/list")
    assert status == 200, "list status=%r" % (status,)
    assert incomplete not in [entry.get("seed") for entry in entries], (
        "不完整目录（只有 meta.json）被列入清单：seed=%r" % (incomplete,))

    status, payload = _http_get(obs["base_url"], "/replay/%d" % (incomplete,))
    assert status == 404 and payload.get("code") == "REPLAY_NOT_FOUND", (
        "不完整对局应 404 REPLAY_NOT_FOUND，实际 %r/%r" % (status, payload))
    return "list_entries=%d incomplete_seed=%d -> 404 %s" % (
        len(entries), incomplete, payload.get("code"))


@case("TC-060", "U4 逐字段：桥接重放的第 n 步视图 == /replay?step=n 的视图（REQ-703）")
def tc060():
    obs = _observe()
    from rimj.bridge.client import BridgeClient

    events = os.path.join(obs["records_root"], str(obs["seed"]), "events.jsonl")
    assert os.path.exists(events), "记录文件不存在: %r" % (events,)
    client = BridgeClient([default_bridge_bin()]).start()
    evaluated = []
    try:
        for name, step in obs["picks"].items():
            replayed = client.replay(events, step)
            assert replayed.get("t") == "replay", (
                "%s(step=%d) 桥接 replay 失败: %r" % (name, step, replayed))
            expected_view = replayed.get("view")
            assert isinstance(expected_view, dict), (
                "%s(step=%d) 桥接 replay 未返回第 n 步视图（IF-B11 要求 `view`），"
                "因此「与该步确定性重放结果逐字段一致」没有参照物: keys=%r"
                % (name, step, sorted(replayed)))
            status, payload = obs["steps"][name]
            assert status == 200, "%s(step=%d) status=%r" % (name, step, status)
            actual_view = payload.get("view")
            assert isinstance(actual_view, dict), (
                "%s(step=%d) /replay?step=n 未返回视图（IF-H05 要求 `view`），"
                "逐字段比较无法进行: keys=%r" % (name, step, sorted(payload)))
            diff = [field for field in VIEW_FIELDS
                    if expected_view.get(field) != actual_view.get(field)]
            assert not diff, (
                "%s(step=%d) 第 n 步视图与确定性重放逐字段不一致: %r（期望=%r 实际=%r）"
                % (name, step, diff,
                   {field: expected_view.get(field) for field in diff},
                   {field: actual_view.get(field) for field in diff}))
            evaluated.append("%s step=%d fields=%d" % (name, step, len(VIEW_FIELDS)))
    finally:
        client.close()
    return " | ".join(evaluated)


def main():
    print("[independent-replay] seed_offset=%d tamper_offset=%d" % (SEED_OFFSET, TAMPER_OFFSET))
    code = run_all("independent-replay")
    httpd = OBS.get("httpd")
    if httpd is not None:
        httpd.shutdown()
    return code


if __name__ == "__main__":
    sys.exit(main())
