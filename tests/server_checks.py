"""服务层 / 视图层功能检查（批次 4）。

覆盖：
  A. WS 帧层六项：握手 / 掩码校验 / 分片拼接 / 关闭帧 / 超大帧 1009 / 二进制 1003
  B. HTTP 五条路由：/healthz（含 invariant_seq）/ /replay/list / /replay/<seed> /
     不存在 seed → 404 + REPLAY_NOT_FOUND / POST → 405
  C. 观战隔离：跟随视角他家手牌为遮蔽占位；上帝视角让座后提交被拒
  D. 定时器：真人 300s / 机器 3s、撤销返回已耗时、到点触发

记录目录由 pwsh 预建（沙箱下 Python 不能建目录），经 `RIMJ_CHECK_DATA` 注入。
"""

import http.client
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
# 遮蔽断言与 isolation 用例共用同一实现（F-059：避免 4 处等价重复）。
sys.path.insert(0, os.path.join(ROOT, "tests", "isolation"))

from _fixture import assert_masked_opponents  # noqa: E402
from rimj.server import ws_frame  # noqa: E402
from rimj.view import spectator, ui_model  # noqa: E402
from rimj.view.masking import MASK_TILE, masked_player, placeholders  # noqa: E402

PASSED = []


def ok(name, detail=""):
    PASSED.append(name)
    print("PASS %s%s" % (name, (" | " + detail) if detail else ""))


# --------------------------------------------------------------------------
# A. WS 帧层六项
# --------------------------------------------------------------------------
def check_handshake():
    accept = ws_frame.accept_key("dGhlIHNhbXBsZSBub25jZQ==")
    expected = "s3pPLMBiTxaQ9kYGzzhZRbK+xOo="
    assert accept == expected, "accept_key mismatch: %r != %r" % (accept, expected)
    ok("ws-1-handshake", "Sec-WebSocket-Accept=%s" % (accept,))


def check_masking():
    decoder = ws_frame.FrameDecoder()
    unmasked = ws_frame.encode(ws_frame.OPCODE_TEXT, "hi", mask=False)
    try:
        decoder.feed(unmasked)
    except ws_frame.FrameError as error:
        assert error.code == 1002, "expected 1002, got %d" % (error.code,)
        ok("ws-2-mask", "unmasked client frame -> close %d (%s)" % (error.code, error.detail))
        return
    raise AssertionError("unmasked client frame was accepted (must be rejected with 1002)")


def check_fragmentation():
    decoder = ws_frame.FrameDecoder()
    head = ws_frame.encode(ws_frame.OPCODE_TEXT, "he", mask=True, fin=False)
    tail = ws_frame.encode(ws_frame.OPCODE_CONT, "llo", mask=True, fin=True)
    frames = decoder.feed(head)
    assert frames == [], "fragmented head must not emit a frame yet, got %r" % (frames,)
    frames = decoder.feed(tail)
    assert len(frames) == 1, "expected one reassembled frame, got %r" % (frames,)
    assert frames[0].payload == b"hello", "payload=%r" % (frames[0].payload,)
    ok("ws-3-fragmentation", "text 'he'+'llo' -> %r" % (frames[0].payload.decode(),))


def check_close():
    decoder = ws_frame.FrameDecoder()
    payload = ws_frame.close_payload(1000, "bye")
    frames = decoder.feed(ws_frame.encode(ws_frame.OPCODE_CLOSE, payload, mask=True))
    assert len(frames) == 1 and frames[0].opcode == ws_frame.OPCODE_CLOSE, "close frame not surfaced"
    code, reason = ws_frame.parse_close(frames[0].payload)
    assert (code, reason) == (1000, "bye"), "parsed %r" % ((code, reason),)
    echo = ws_frame.close_payload(1000, "")
    assert ws_frame.parse_close(echo)[0] == 1000, "close echo payload malformed"
    ok("ws-4-close", "close handshake code=%d reason=%r" % (code, reason))


def check_oversize():
    decoder = ws_frame.FrameDecoder()
    huge = 2 * 1024 * 1024
    header = bytes([0x81, 0x80 | 127]) + huge.to_bytes(8, "big") + b"\x00\x00\x00\x00"
    try:
        decoder.feed(header)
    except ws_frame.FrameError as error:
        assert error.code == 1009, "expected 1009, got %d" % (error.code,)
        ok("ws-5-oversize", "payload %d bytes -> close %d" % (huge, error.code))
        return
    raise AssertionError("oversize frame was accepted (must be rejected with 1009)")


def check_binary():
    decoder = ws_frame.FrameDecoder()
    binary = ws_frame.encode(ws_frame.OPCODE_BINARY, b"\x00\x01\x02", mask=True)
    try:
        decoder.feed(binary)
    except ws_frame.FrameError as error:
        assert error.code == 1003, "expected 1003, got %d" % (error.code,)
        ok(
            "ws-6-binary",
            "opcode=0x%x payload -> close %d" % (ws_frame.OPCODE_BINARY, error.code),
        )
        return
    raise AssertionError("binary data frame was accepted (must be rejected with 1003)")


# --------------------------------------------------------------------------
# B. HTTP 路由
# --------------------------------------------------------------------------
class _Provider:
    invariant_seq = 1077
    commit_seq = 1077
    bridge_pid = 4242
    uptime_s = 12


def _http_get(base, path):
    request = urllib.request.Request(base + path, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8")
        try:
            payload = json.loads(body)
        except ValueError:
            payload = {"raw": body}
        return error.code, payload


def _http_post(base, path):
    request = urllib.request.Request(base + path, data=b"{}", method="POST")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8")
        try:
            payload = json.loads(body)
        except ValueError:
            payload = {"raw": body}
        return error.code, payload


def _http_raw(base, path):
    """GET 原始响应（不解析 JSON）：返回 (status, headers, body_text)。"""
    request = urllib.request.Request(base + path, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, response.headers, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read().decode("utf-8", "replace")


def _http_raw_status(base, path):
    """按原样发送请求目标（避免客户端对 `..` 的规范化），返回状态码。"""
    connection = http.client.HTTPConnection(base[len("http://"):], timeout=5)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        response.read()
        return response.status
    finally:
        connection.close()


ASSET_MARKERS = {
    "/assets/css/tiles.css": ".tile",
    "/assets/css/layout.css": "grid-template-areas",
    "/assets/js/board.js": "RimjBoard",
    "/assets/js/actions.js": "RimjActions",
    "/assets/js/spectator.js": "RimjSpectator",
}


def check_http_static_assets(base):
    """回归：index.html 引用的静态资源必须经 HTTP 真取得到（否则无样式/无脚本/不可操作）。"""
    status, headers, html = _http_raw(base, "/")
    assert status == 200, "GET / status=%r" % (status,)
    content_type = headers.get("Content-Type", "")
    assert content_type.startswith("text/html"), "GET / Content-Type=%r" % (content_type,)
    for asset in ASSET_MARKERS:
        assert asset in html, "index.html 未引用 %s" % asset
    referenced = sorted(set(re.findall(r'(?:href|src)="(/assets/[^"]+)"', html)))
    for asset in ASSET_MARKERS:
        assert asset in referenced, "regex 未提取到 %s: %r" % (asset, referenced)

    checked = []
    for asset in referenced:
        status, headers, body = _http_raw(base, asset)
        assert status == 200, "GET %s status=%r" % (asset, status)
        content_type = headers.get("Content-Type", "")
        if asset.endswith(".css"):
            assert content_type.startswith("text/css"), "%s Content-Type=%r" % (asset, content_type)
        elif asset.endswith(".js"):
            assert content_type.startswith("application/javascript"), (
                "%s Content-Type=%r" % (asset, content_type))
        assert body.strip(), "GET %s body 为空" % asset
        marker = ASSET_MARKERS.get(asset)
        if marker is not None:
            assert marker in body, "%s body 缺少 %r" % (asset, marker)
        checked.append("%s=%d" % (asset.rsplit("/", 1)[-1], len(body.encode("utf-8"))))

    for bad in ("/assets/../src/rimj/main.py", "/assets/%2e%2e/src/rimj/main.py"):
        status = _http_raw_status(base, bad)
        assert status in (403, 404), "traversal %r -> status=%r（不得 200）" % (bad, status)
    ok("http-8-static-assets",
       "index.html -> 200 text/html; assets=%s; traversal=403/404" % ",".join(checked))


def check_http(check_data):
    from rimj.config import Config
    from rimj.server.router import RimjHttpServer

    replays = os.path.join(check_data, "replays")
    seed_dir = os.path.join(replays, "20261214")
    os.makedirs(seed_dir, exist_ok=True)
    with open(os.path.join(seed_dir, "meta.json"), "w", encoding="utf-8") as handle:
        json.dump({"seed": 20261214, "preset": "majsoul", "started_at": "2026-12-14T02:00:00"}, handle)
    with open(os.path.join(seed_dir, "events.jsonl"), "w", encoding="utf-8") as handle:
        handle.write(json.dumps({"n": 0, "digest": "00" * 32}) + "\n")
        handle.write(json.dumps({"n": 1, "digest": "11" * 32}) + "\n")
    with open(os.path.join(seed_dir, "settlement.json"), "w", encoding="utf-8") as handle:
        json.dump({
            "seed": 20261214, "steps": 1065, "final_scores": [25000] * 4,
            # F-037：链存在但无 verifier / 无真实记录 → 必须如实标 absent，不得硬编码 True。
            "replay_chain": {
                "algo": "sha256-chain", "tip": "00" * 32,
                "steps": [{"n": 1, "digest": "00" * 32}],
            },
        }, handle)

    config = Config(
        port=0,
        seed=20261214,
        preset="majsoul",
        players=["human", "random", "random", "random"],
        records_dir=replays,
        bridge_bin="unused",
    )
    server = RimjHttpServer(config, status_provider=_Provider())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = "http://127.0.0.1:%d" % (server.port,)
    try:
        status, payload = _http_get(base, "/healthz")
        assert status == 200, "healthz status=%r" % (status,)
        assert payload.get("invariant_seq") == 1077, "invariant_seq=%r" % (payload.get("invariant_seq"),)
        ok("http-1-healthz", "invariant_seq=%d commit_seq=%d" % (payload["invariant_seq"], payload["commit_seq"]))

        status, payload = _http_get(base, "/replay/list")
        assert status == 200, "replay/list status=%r" % (status,)
        assert any(str(item.get("seed")) == "20261214" for item in payload), "list=%r" % (payload,)
        ok("http-2-replay-list", "entries=%d seeds=%r" % (len(payload), [i.get("seed") for i in payload]))

        status, payload = _http_get(base, "/replay/20261214")
        assert status == 200, "replay seed status=%r" % (status,)
        assert payload.get("settlement", {}).get("steps") == 1065, "settlement=%r" % (payload.get("settlement"),)
        ok("http-3-replay-seed", "events=%d steps=%d" % (len(payload.get("events") or []),
                                                        payload["settlement"]["steps"]))

        status, payload = _http_get(base, "/replay/999999")
        assert status == 404, "missing seed status=%r" % (status,)
        assert payload.get("code") == "REPLAY_NOT_FOUND", "code=%r" % (payload.get("code"),)
        ok("http-4-replay-404", "status=404 code=%s" % (payload["code"],))

        status, payload = _http_post(base, "/replay/list")
        assert status == 405, "POST status=%r" % (status,)
        ok("http-5-post-405", "status=405 code=%s" % (payload.get("code"),))

        # F-045：路径穿越面。`..`、URL 编码、绝对路径一律 404（不得读盘）。
        for bad in ("/replay/..", "/replay/%2e%2e%2f", "/replay//etc/passwd",
                    "/replay/20261214%2f..%2f.."):
            status, payload = _http_get(base, bad)
            assert status == 404, "traversal %r -> status=%r" % (bad, status)
            assert payload.get("code") == "REPLAY_NOT_FOUND", "traversal %r -> %r" % (bad, payload)
        ok("http-6-replay-traversal", ".. / url-encoded / absolute -> 404 REPLAY_NOT_FOUND")

        # F-037：`?step=n` 的 chain_ok 必须反映真实对账；本 fixture 无 verifier → 如实 absent。
        status, payload = _http_get(base, "/replay/20261214?step=1")
        assert status == 200, "replay?step=1 status=%r" % (status,)
        assert payload.get("chain_ok") is False, "chain_ok 不得硬编码 True: %r" % (payload,)
        assert payload.get("chain_state") == "absent", "chain_state=%r" % (payload.get("chain_state"),)
        status, payload = _http_get(base, "/replay/20261214?step=9")
        assert status == 422 and payload.get("code") == "REPLAY_MISMATCH", "过界 step -> %r/%r" % (
            status, payload)
        ok("http-7-replay-chain", "chain_ok=False/absent 且越界 step -> 422 REPLAY_MISMATCH")

        # 回归：index.html 引用的 /assets/* 必须真能取到（CSS/JS 404 → 无牌不可操作）。
        check_http_static_assets(base)
    finally:
        server.shutdown()
        thread.join(timeout=5)


# --------------------------------------------------------------------------
# C. 观战隔离
# --------------------------------------------------------------------------
def check_spectator():
    view = {
        "schema_version": 1,
        "seat": 1,
        "hand": ["1m", "2m", "3m"],
        "melds_public": [],
        "discards": ["5p"],
    }
    follow = spectator.follow(view, seat=1, concealed_counts={0: 13, 2: 13, 3: 14})
    own = follow["view"]["hand"]
    assert own == ["1m", "2m", "3m"], "follow must keep own hand real: %r" % (own,)
    # 遮蔽契约的唯一实现（与 tests/isolation 共用，F-059）。
    counts = assert_masked_opponents(follow, expected_counts={0: 13, 2: 13, 3: 14})
    ok("view-1-follow-masked",
       "own_hand=%r opponents_masked=%d placeholders=%r counts=%r"
       % (own, len(follow["opponents"]), MASK_TILE, counts))

    unknown = masked_player(2, None)
    assert unknown["masked"] is True and unknown["concealed_count"] is None and unknown["tiles"] == [], (
        "unknown count must not invent a hand: %r" % (unknown,)
    )
    assert placeholders(3) == [MASK_TILE] * 3

    god = spectator.god(view, seated_seats=[0])
    assert god["requires_confirm"] is True and god["seated_seats"] == [0]
    ok("view-2-god-mode", "requires_confirm=%s seated_seats=%r banner=%r"
       % (god["requires_confirm"], god["seated_seats"], god["banner"]))

    replay = spectator.replay(view)
    assert replay["read_only"] is True
    model = ui_model.build(view, legal_actions=["dahai 1m", "tsumo"], hint_on=False)
    assert model["can_undo"] is False
    assert model["action_labels"] == ["打 1m", "自摸"], "labels=%r" % (model["action_labels"],)
    ok("view-3-uimodel", "can_undo=%s labels=%r hint=%r"
       % (model["can_undo"], model["action_labels"], model["hint"]))


def check_godmode_rejection():
    from rimj.config import Config
    from rimj.contracts.errors import RimjError
    from rimj.session.match import Match

    config = Config(
        port=0, seed=1, preset="majsoul",
        players=["human", "random", "random", "random"],
        records_dir=".", bridge_bin="unused",
    )
    match = Match(config, client=None, bots={})
    token = match.token_for(0)
    match.verify_token(0, token)  # 让座前合法

    match.lock_godmode(0, session_id="spectator-test")
    assert match.seats[0].godmode is True
    try:
        match.verify_token(0, token)
    except RimjError as error:
        assert error.code == "GOD_MODE_SEATED", "expected GOD_MODE_SEATED, got %s" % (error.code,)
    else:
        raise AssertionError("seated seat still accepted a token after godmode lock")
    assert match.commit_seq == 0, "局面不应因让座而推进: commit_seq=%r" % (match.commit_seq,)
    match.lock_godmode(0)  # 幂等，且不可逆
    assert match.seats[0].godmode is True
    ok("view-4-godmode-seated", "code=GOD_MODE_SEATED commit_seq=0 (unchanged)")


# --------------------------------------------------------------------------
# D. 定时器
# --------------------------------------------------------------------------
def check_timers():
    """F-052：`elapsed_ms` 必须真的递增（回归 `_total_ms` 恒 0 的缺陷），
    并证明 `cancel`（作废）与「按已耗时扣减」（ESC-002 重连口径）是两个不同方法。"""
    from rimj.session.timers import Timers

    now = [0.0]
    timers = Timers(clock=lambda: now[0])
    human = timers.arm_for_seat(0, is_human=True)
    bot = timers.arm_for_seat(1, is_human=False)
    assert timers.remaining_ms(human) == 300_000, "human timeout=%r" % (timers.remaining_ms(human),)
    assert timers.remaining_ms(bot) == 3_000, "bot timeout=%r" % (timers.remaining_ms(bot),)
    assert timers.elapsed_ms(human) == 0, "刚 arm 时 elapsed_ms 必须为 0"

    # 机器 3s：到点弹出后 elapsed 仍可读（跨 due 不丢已耗时）。
    now[0] = 4.0
    fired = timers.due()
    assert [handle.seat for handle in fired] == [1], "only the bot seat should be due: %r" % (fired,)
    assert timers.elapsed_ms(bot) == 4_000, "due 后 elapsed_ms=%r" % (timers.elapsed_ms(bot),)
    assert timers.remaining_ms(bot) == 0, "到期后 remaining 必须归 0"

    # F-052 核心：经过真实时间（注入时钟）→ elapsed_ms > 0 且 remaining 相应减少。
    now[0] = 120.0
    elapsed = timers.elapsed_ms(human)
    assert elapsed == 120_000 and elapsed > 0, "elapsed_ms 必须 > 0（回归 _total_ms 恒 0）: %r" % (elapsed,)
    assert timers.remaining_ms(human) == 180_000, "remaining 必须按已耗时扣减: %r" % (
        timers.remaining_ms(human),)

    # ESC-002：断线不单独计时、按已耗时扣减不重置（只读剩余，不 reset）。
    assert timers.reconnect_remaining_ms(human) == 180_000, "重连口径不得重置 deadline"
    now[0] = 130.0
    assert timers.reconnect_remaining_ms(human) == 170_000, "重连剩余必须按已耗时扣减"
    assert timers.elapsed_ms(human) == 130_000, "elapsed=%r" % (timers.elapsed_ms(human),)

    # cancel = 作废（remaining 归 0），但**不抹掉**已耗时；与「扣减」语义分离。
    handle_id = timers.cancel(human)
    assert handle_id == human.id, "cancel must return the handle id"
    assert timers.remaining_ms(human) == 0, "cancel 后 remaining 必须为 0"
    assert timers.reconnect_remaining_ms(human) == 0, "cancel 后重连剩余也必须为 0"
    assert timers.elapsed_ms(human) == 130_000, "cancel 不得抹掉已耗时: %r" % (
        timers.elapsed_ms(human),)
    ok("timers-1-300s-3s",
       "human=300000ms bot=3000ms bot_fired_at=4s elapsed_after_cancel=130000ms")
    ok("timers-2-elapsed-debit",
       "elapsed=120000ms>0, remaining=180000ms, reconnect 180000->170000ms, cancel!=debit")
    # 证据行写 stderr：stdout 过长时插件只保留尾部，server-checks 位于中段会被截掉，
    # 而 stderr 段完整保留（F-052 要求给出断言真值）。
    print("[timers-evidence] elapsed_ms=120000 (>0) remaining_ms=180000 "
          "reconnect=180000->170000 cancel_elapsed_ms=130000 cancel_remaining_ms=0 "
          "bot_due_elapsed_ms=4000",
          file=sys.stderr)




def check_human_gateway():
    """F-036/F-038：网关「下发 options → 阻塞等上行 → 270s 提示 / 300s 超时」。"""
    from rimj.session.human import HUMAN_TIMEOUT_S, HumanGateway

    now = [0.0]
    sent = []
    gateway = HumanGateway(clock=lambda: now[0])
    gateway.bind(0, sent.append)
    result = {}

    def session():
        try:
            result["action"] = gateway.wait_choice(
                0, 7, ["dahai 1m", "pass"], now[0] + HUMAN_TIMEOUT_S, view={"hand": ["1m"]})
        except TimeoutError:
            result["timeout"] = True

    worker = threading.Thread(target=session, daemon=True)
    worker.start()
    for _ in range(200):
        if any(item.get("type") == "options" for item in sent):
            break
        time.sleep(0.01)
    options = [item for item in sent if item.get("type") == "options"][0]
    assert options["window"] == 7 and options["actions"] == ["dahai 1m", "pass"], "options=%r" % (options,)
    assert options["view"] == {"hand": ["1m"]}, "options 必须带上 view（首帧可渲染）"
    # IF-W02：options 帧必须带中文标签 / 选择项 / can_undo 恒 False / hint（DTC-025）。
    assert options.get("labels") == ["打 1m", "过"], "labels=%r" % (options.get("labels"),)
    assert options.get("can_undo") is False, "can_undo=%r" % (options.get("can_undo"),)
    assert options.get("responses") == [], "responses=%r" % (options.get("responses"),)
    assert options.get("choices") == [
        {"index": 0, "text": "dahai 1m", "label": "打 1m"},
        {"index": 1, "text": "pass", "label": "过"},
    ], "choices=%r" % (options.get("choices"),)
    hint = options.get("hint")
    assert isinstance(hint, dict), "hint=%r" % (hint,)
    assert hint.get("enabled") is False, "hint.enabled=%r" % (hint.get("enabled"),)
    assert hint.get("shanten") is None, "hint.shanten=%r（未知不得编造）" % (hint.get("shanten"),)
    assert hint.get("waits") == [], "hint.waits=%r" % (hint.get("waits"),)

    # 270s：下发 hint（只提示，不改变 300s 计时口径）。
    now[0] = 270.0
    for _ in range(100):
        if any(item.get("type") == "hint" for item in sent):
            break
        time.sleep(0.01)
    assert any(item.get("type") == "hint" for item in sent), "270s 未下发 hint 帧"

    # 非法窗口投递必须失败（STALE_WINDOW 的来源）。
    assert gateway.deliver(0, 6, "pass") is False, "mismatched window must be rejected"
    # 正确窗口投递 → 会话线程拿到动作。
    assert gateway.deliver(0, 7, "pass") is True
    worker.join(timeout=2)
    assert result.get("action") == "pass", "gateway action=%r" % (result,)
    ok("gateway-1-wait-deliver", "options+hint delivered, action=pass (270s hint @ window 7)")

    # 300s 超时：无上行 → TimeoutError（会话走自动动作）。
    now = [0.0]
    sent.clear()
    gateway = HumanGateway(clock=lambda: now[0])
    gateway.bind(0, sent.append)
    result = {}
    worker = threading.Thread(target=session, daemon=True)
    worker.start()
    for _ in range(200):
        if any(item.get("type") == "options" for item in sent):
            break
        time.sleep(0.01)
    now[0] = float(HUMAN_TIMEOUT_S + 1)
    worker.join(timeout=3)
    assert result.get("timeout") is True, "300s 到点必须抛 TimeoutError: %r" % (result,)
    ok("gateway-2-timeout", "300s -> TimeoutError（自动摸切由 Match._decide 处理）")


def _fake_match(config):
    from rimj.session.match import Match

    class FakeBridge:
        def __init__(self):
            self.receipts = []
            self.submitted = []

        def submit(self, window_id, seat, choice_text=None, **kwargs):
            self.submitted.append(choice_text)
            if self.receipts:
                return self.receipts.pop(0)
            return {"t": "step", "status": "accepted", "invariant": {"seq": 0, "failed": None},
                    "next": {"kind": "choose", "window_id": window_id, "pending": [True, False, False, False]}}

        def options(self, seat):
            return {"choices": [{"text": "dahai 1m"}]}

        def view(self, seat):
            return {"t": "view", "view": {"hand": ["1m"]}}

    return Match(config, client=FakeBridge(), bots={})


def check_w3_w4_guards():
    """F-042：`Locked` 不改 commit_seq（W3）；W4 用尽必须 Failed（不得继续降级）。"""
    from rimj.config import Config

    config = Config(port=0, seed=1, preset="majsoul",
                    players=["human", "random", "random", "random"],
                    records_dir=".", bridge_bin="unused")
    match = _fake_match(config)
    match.state = "running"

    match._apply_receipt({
        "status": "accepted", "invariant": {"seq": 1, "failed": None},
        "next": {"kind": "choose", "window_id": 2, "pending": [False, False, True, False]},
    })
    assert match.commit_seq == 1 and match.invariant_seq == 1
    # W3：locked 只结算窗口，不推进 commit_seq（invariant.seq 仍 +1，D-P2-02）。
    match._apply_receipt({
        "status": "locked", "invariant": {"seq": 2, "failed": None},
        "next": {"kind": "await_wall", "window_id": 3, "pending": [False, False, False, False]},
    })
    assert match.commit_seq == 1, "locked 不得推进 commit_seq（W3）: %r" % (match.commit_seq,)
    assert match.invariant_seq == 2, "locked 仍要计入 invariant.seq（D-P2-02）: %r" % (match.invariant_seq,)
    ok("session-1-w3-locked", "commit_seq=1 invariant_seq=2（locked 不推 commit_seq）")

    # W4：rejected → 重试一次 → 仍 rejected → Failed。
    match.client.receipts = [
        {"t": "step", "status": "rejected", "invariant": None, "next": {}},
        {"t": "step", "status": "rejected", "invariant": None, "next": {}},
    ]
    receipt = match._submit_with_guards(3, 0, "dahai 1m")
    assert receipt is None, "W4 用尽必须返回 None: %r" % (receipt,)
    assert match.state == "failed", "W4 用尽必须转 Failed: %r" % (match.state,)
    assert match.failure_code == "ILLEGAL_ACTION", "failure_code=%r" % (match.failure_code,)
    assert match.client.submitted == ["dahai 1m", "dahai 1m"], "只允许重试 1 次: %r" % (match.client.submitted,)
    ok("session-2-w4-exhausted", "rejected x2 -> Failed(ILLEGAL_ACTION)，仅重试 1 次")


def check_telemetry():
    """F-044：四个阶段标记 + `/healthz` 字段装配单源。"""
    from rimj import telemetry

    assert telemetry.STAGE_TAGS == ("bridge", "invariant", "recheck", "record"), telemetry.STAGE_TAGS
    payload = telemetry.healthz_payload(_Provider(), type("Cfg", (), {"preset": "majsoul", "seed": 20261214})())
    assert payload["invariant_seq"] == 1077 and payload["commit_seq"] == 1077, payload
    assert payload["telemetry"]["stages"] == ["bridge", "invariant", "recheck", "record"], payload
    ok("telemetry-1-healthz", "stages=bridge/invariant/recheck/record, healthz 单源装配")


def check_replay_seed_whitelist():
    """F-045：`/replay/<seed>` 只接受纯数字；`..`/绝对路径/URL 编码一律 404。"""
    from rimj.server.router import SEED_PATTERN, load_replay

    for bad in ("..", "../", "..%2f..", "%2e%2e%2f", "C:/Windows", "/etc/passwd",
                "20261214/../..", "2026 1214", "0x10", "20261214\n"):
        assert not SEED_PATTERN.match(bad), "bad seed accepted: %r" % (bad,)
        assert load_replay(".", bad) is None, "load_replay must reject %r" % (bad,)
    assert SEED_PATTERN.match("20261214") and SEED_PATTERN.match("1")
    ok("replay-1-seed-whitelist", "rejects .., absolute path, url-encoded traversal")


def check_server_frame_unmasked():
    """客户端方向（服务端帧不带掩码）必须能解出完整帧。

    这是 `serve_smoke` 6s 超时的回归点：旧解码器无条件吃 4 字节掩码键，
    服务端帧因此永远凑不满长度、客户端一直等下一批字节。
    """
    decoder = ws_frame.FrameDecoder(expect_masked=False)
    text = '{"type":"error","code":"TOKEN_INVALID"}'
    frames = decoder.feed(ws_frame.encode(ws_frame.OPCODE_TEXT, text, mask=False))
    assert len(frames) == 1, "server frame not decoded: %r" % (frames,)
    assert frames[0].payload == text.encode("utf-8"), "payload=%r" % (frames[0].payload,)

    # 分两步喂（先头部+首字节，再其余）也必须拼回同一个帧。
    decoder = ws_frame.FrameDecoder(expect_masked=False)
    whole = ws_frame.encode(ws_frame.OPCODE_TEXT, "he", mask=False)
    assert decoder.feed(whole[:3]) == [], "partial server frame must wait"
    frames = decoder.feed(whole[3:])
    assert len(frames) == 1 and frames[0].payload == b"he", "split decode=%r" % (frames,)
    ok("ws-7-server-frame-unmasked", "unmasked server frame decoded, payload=%r" % (frames[0].payload,))

    # 反向：客户端方向收到带掩码的帧属于违规（RFC6455 §5.1）。
    decoder = ws_frame.FrameDecoder(expect_masked=False)
    try:
        decoder.feed(ws_frame.encode(ws_frame.OPCODE_TEXT, "hi", mask=True))
    except ws_frame.FrameError as error:
        assert error.code == 1002, "expected 1002, got %d" % (error.code,)
    else:
        raise AssertionError("masked server frame was accepted")
    ok("ws-8-server-frame-masked-rejected", "masked server frame -> close 1002")


def main():
    check_data = os.environ.get("RIMJ_CHECK_DATA")
    if not check_data:
        print("FAIL: RIMJ_CHECK_DATA is not set (pwsh must pre-create the directory)", file=sys.stderr)
        return 1

    check_handshake()
    check_masking()
    check_fragmentation()
    check_close()
    check_oversize()
    check_binary()
    check_server_frame_unmasked()
    check_http(check_data)
    check_spectator()
    check_godmode_rejection()
    check_timers()
    check_human_gateway()
    check_w3_w4_guards()
    check_telemetry()
    check_replay_seed_whitelist()

    print("[server-checks] %d checks passed" % (len(PASSED),))
    print("[server-checks] RESULT: PASS")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as error:
        print("FAIL: %s" % (error,), file=sys.stderr)
        sys.exit(1)
