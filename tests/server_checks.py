"""服务层 / 视图层功能检查（批次 4）。

覆盖：
  A. WS 帧层六项：握手 / 掩码校验 / 分片拼接 / 关闭帧 / 超大帧 1009 / 二进制 1003
  B. HTTP 五条路由：/healthz（含 invariant_seq）/ /replay/list / /replay/<seed> /
     不存在 seed → 404 + REPLAY_NOT_FOUND / POST → 405
  C. 观战隔离：跟随视角他家手牌为遮蔽占位；上帝视角让座后提交被拒
  D. 定时器：真人 300s / 机器 3s、撤销返回已耗时、到点触发

记录目录由 pwsh 预建（沙箱下 Python 不能建目录），经 `RIMJ_CHECK_DATA` 注入。
"""

import json
import os
import sys
import threading
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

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
        json.dump({"seed": 20261214, "steps": 1065, "final_scores": [25000] * 4}, handle)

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
    for opponent in follow["opponents"]:
        assert opponent["masked"] is True, "opponent %r not masked" % (opponent,)
        assert opponent["tiles"] == [MASK_TILE] * (opponent["concealed_count"] or 0), (
            "opponent %r tiles are not placeholders" % (opponent,)
        )
        for tile in opponent["tiles"]:
            assert tile == MASK_TILE, "real tile leaked: %r" % (tile,)
    counts = [o["concealed_count"] for o in follow["opponents"]]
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
    from rimj.session.timers import Timers

    now = [0.0]
    timers = Timers(clock=lambda: now[0])
    human = timers.arm_for_seat(0, is_human=True)
    bot = timers.arm_for_seat(1, is_human=False)
    assert timers.remaining_ms(human) == 300_000, "human timeout=%r" % (timers.remaining_ms(human),)
    assert timers.remaining_ms(bot) == 3_000, "bot timeout=%r" % (timers.remaining_ms(bot),)

    now[0] = 4.0
    fired = timers.due()
    assert [handle.seat for handle in fired] == [1], "only the bot seat should be due: %r" % (fired,)

    now[0] = 100.0
    elapsed = timers.cancel(human)
    assert timers.remaining_ms(human) == 0, "cancelled timer must have no remaining time"
    ok("timers-1-300s-3s", "human=300000ms bot=3000ms bot_fired_at=4s cancelled_after=%dms" % (elapsed,))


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

    print("[server-checks] %d checks passed" % (len(PASSED),))
    print("[server-checks] RESULT: PASS")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as error:
        print("FAIL: %s" % (error,), file=sys.stderr)
        sys.exit(1)
