"""REQ-804 一致性用例集（F-134）：固定牌山 + 期望合法动作集 / 非法动作 + 期望错误码。

用例数据在 `data/cases/`（`cases.json` + `fixed_wall.txt`），不依赖 HTTP/WS 服务端；
执行器直接拉起引擎桥接进程（stdio JSONL）逐条比对。接入方可把 `data/cases/` 复制到自己的
工程，用 `python -m tests.consistency --cases <dir>` 自测。
"""

import json
import os

from rimj.bridge.client import BridgeClient
from rimj.config import default_bridge_bin


def load_bundle(cases_dir):
    """读取 cases 目录（cases.json + fixed_wall.txt）。"""
    cases_dir = os.path.abspath(cases_dir)
    manifest_path = os.path.join(cases_dir, "cases.json")
    with open(manifest_path, "r", encoding="utf-8") as handle:
        manifest = json.load(handle)
    wall_name = manifest.get("fixed_wall") or "fixed_wall.txt"
    wall_path = os.path.join(cases_dir, wall_name)
    with open(wall_path, "r", encoding="utf-8") as handle:
        wall = handle.read().strip()
    if len(wall) != 136 * 2:
        raise AssertionError("fixed wall 长度=%d，期望 136 张 2 字符/张（272）" % (len(wall),))
    return manifest, wall


def _start_and_open(client, manifest, wall):
    ready = client.new_game(
        int(manifest.get("seed", 20261214)),
        preset=manifest.get("preset", "majsoul"),
        mode=manifest.get("mode", "four_player"),
        players=list(manifest.get("players") or ["human", "random", "random", "random"]),
    )
    if ready.get("t") != "ready":
        raise AssertionError("new 未返回 ready: %r" % (ready,))
    nxt = ready.get("next") or {}
    if nxt.get("kind") != "await_wall":
        raise AssertionError("开局 next 不是 await_wall: %r" % (nxt,))
    receipt = client.wall(int(nxt.get("window_id") or 0), 0, source="explicit", sequence=wall)
    if receipt.get("t") == "error" or receipt.get("status") != "accepted":
        raise AssertionError("固定牌山送牌山未被 Accepted: %r" % (receipt,))
    return receipt


def run_case(client, manifest, wall, case):
    """执行一条一致性用例；通过返回真值摘要，失败抛 AssertionError。"""
    case_id = case.get("id")
    kind = case.get("kind")
    expect = case.get("expect") or {}
    receipt = _start_and_open(client, manifest, wall)
    nxt = receipt.get("next") or {}

    if kind == "legal_actions":
        if nxt != expect.get("next"):
            raise AssertionError("%s: next=%r != 期望 %r" % (
                case_id, nxt, expect.get("next")))
        seat = int(expect.get("seat", 0))
        options = client.options(seat)
        if options.get("t") != "options":
            raise AssertionError("%s: options 失败: %r" % (case_id, options))
        actions = [item.get("text") for item in (options.get("choices") or [])]
        responses = [item.get("text") for item in (options.get("responses") or [])]
        if actions != list(expect.get("actions") or []):
            raise AssertionError("%s: 合法动作集不一致: got=%r expect=%r" % (
                case_id, actions, expect.get("actions")))
        if responses != list(expect.get("responses") or []):
            raise AssertionError("%s: 响应集不一致: got=%r expect=%r" % (
                case_id, responses, expect.get("responses")))
        return "window=%s seat=%d actions=%d responses=%d" % (
            nxt.get("window_id"), seat, len(actions), len(responses))

    if kind == "illegal_action":
        seat = int(expect.get("seat", 0))
        window_id = int(nxt.get("window_id") or 0)
        before = client.fingerprint()
        ping_before = client.ping()
        response = client.submit(window_id, seat, choice_text=str(case.get("action")))
        after = client.fingerprint()
        ping_after = client.ping()
        if response.get("t") != "error":
            raise AssertionError("%s: 非法动作未返回 error: %r" % (case_id, response))
        for field in ("code", "reason", "fatal"):
            if response.get(field) != expect.get(field):
                raise AssertionError("%s: %s=%r != 期望 %r" % (
                    case_id, field, response.get(field), expect.get(field)))
        if before.get("digest") != after.get("digest"):
            raise AssertionError("%s: 非法动作改变了局面指纹 %s -> %s" % (
                case_id, before.get("digest"), after.get("digest")))
        if ping_before.get("invariant_seq") != ping_after.get("invariant_seq"):
            raise AssertionError("%s: 非法动作推进了 invariant_seq" % (case_id,))
        return "code=%s reason=%s fatal=%s digest_equal=True" % (
            response.get("code"), response.get("reason"), response.get("fatal"))

    raise AssertionError("%s: 未知用例类型 %r" % (case_id, kind))


def run_all(cases_dir, bridge_bin=None):
    """运行全部一致性用例，返回 (passed, total, details)。"""
    manifest, wall = load_bundle(cases_dir)
    bridge_bin = bridge_bin or default_bridge_bin()
    client = BridgeClient([bridge_bin]).start()
    details = []
    try:
        for case in manifest.get("cases") or []:
            detail = run_case(client, manifest, wall, case)
            details.append("%s: PASS %s" % (case.get("id"), detail))
    finally:
        client.close()
    return len(details), len(manifest.get("cases") or []), details
