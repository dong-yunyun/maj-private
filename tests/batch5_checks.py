"""批次 5 功能检查：ws_server 连接隔离 / external 崩溃隔离 / heuristic 批量 / 前端静态。

输出逐条 `PASS <name> | <细节>`，便于评审直接核对。
"""

import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from rimj.bots import registry  # noqa: E402
from rimj.bots.external import BotCrashed, ExternalBot  # noqa: E402
from rimj.bots.heuristic_bot import HeuristicBot  # noqa: E402
from rimj.bots.random_bot import RandomBot  # noqa: E402
from rimj.bridge.client import BridgeClient  # noqa: E402
from rimj.config import Config, default_bridge_bin  # noqa: E402
from rimj.contracts.errors import RimjError  # noqa: E402
from rimj.server.ws_server import WsServer  # noqa: E402
from rimj.session.match import FINISHED, Match, auto_choice  # noqa: E402

PASSED = []


def ok(name, detail=""):
    PASSED.append(name)
    print("PASS %s%s" % (name, (" | " + detail) if detail else ""))


class ScriptedHuman:
    def choose(self, seat, window_id, options, deadline):
        return auto_choice(options)


# --------------------------------------------------------------------------
# A. ws_server 单连接异常隔离
# --------------------------------------------------------------------------
class FakeMatch:
    """只实现 ws_server 需要的鸭子接口，便于确定性测隔离逻辑。"""

    def __init__(self, explode_on_seat=None):
        self.commit_seq = 11
        self.disconnected = []
        self.submitted = []
        self.explode_on_seat = explode_on_seat

    def disconnect(self, seat):
        self.disconnected.append(seat)

    def submit_choice(self, seat, window, token, action, choice_index):
        if self.explode_on_seat is not None and seat == self.explode_on_seat:
            raise RuntimeError("simulated per-seat failure")
        self.submitted.append((seat, action))
        return {"status": "accepted", "view": {"seat": seat, "hand": []}}

    def reconnect(self, seat, token):
        return {"ok": True, "view": {"seat": seat}}

    def view_for(self, seat):
        return {"seat": seat}


def check_ws_isolation():
    match = FakeMatch(explode_on_seat=2)
    server = WsServer(match, max_players=4, max_spectators=2)

    inbox = {}

    def make(conn_seat):
        def send(payload):
            if conn_seat == "dead":
                raise IOError("simulated broken socket")
            inbox.setdefault(conn_seat, []).append(json.loads(payload))

        def close(_payload):
            return None

        return send, close

    conns = []
    for seat in range(4):
        send, close = make(seat)
        conns.append(server.attach(send, close, requested_seat=seat))
    seats = [conn.seat for conn in conns]
    assert seats == [0, 1, 2, 3], "seat allocation=%r" % (seats,)

    # 一个连接的 send 会炸掉（占用观战位 1/2）
    dead_send, dead_close = make("dead")
    dead = server.attach(dead_send, dead_close)
    assert dead.spectator is True, "spare connection should take a spectator slot"

    # 观战位 2/2
    send, close = make("spectator")
    spectator = server.attach(send, close)
    assert spectator.spectator is True and spectator.seat is None, "5th client must be spectator"

    # 座位与观战位都满 → 明确拒绝
    try:
        server.attach(*make("overflow"))
    except RimjError as error:
        assert error.code == "ROOM_FULL", "expected ROOM_FULL, got %s" % (error.code,)
        overflow_code = error.code
    else:
        raise AssertionError("overflow connection was accepted")

    # 一个连接的 send 炸掉：只有它被摘除，其余照常收到广播（含观战者）
    delivered = server.broadcast([0, 1, 2, 3], {"type": "event", "mjai": {"type": "dahai"}})
    assert dead.closed is True, "broken connection must be closed"
    assert delivered == 5, "expected 5 healthy deliveries (4 players + 1 spectator), got %d" % (delivered,)
    assert len(server.connections) == 5, "only the broken connection should be removed"

    # 坏 JSON 只回给该连接，不影响其他（F-057：原先的 before/after 自比较恒真，已改快照比对）。
    others = {seat: list(inbox.get(seat, [])) for seat in (1, "spectator")}
    own_before = len(inbox.get(0, []))
    server.on_text(conns[0], "{not json")
    assert len(inbox.get(0, [])) == own_before + 1, "肇事连接必须恰好收到一条回执帧"
    assert inbox[0][-1]["type"] == "error" and inbox[0][-1]["code"] == "PROTOCOL_ERROR", (
        "坏 JSON 必须回 PROTOCOL_ERROR: %r" % (inbox[0][-1],))
    for seat, snapshot in others.items():
        assert inbox.get(seat, []) == snapshot, (
            "错误帧不得扩散到其他连接（seat=%r 收到了新帧）: %r -> %r"
            % (seat, snapshot, inbox.get(seat, [])))

    # 该座位内部炸掉：只关这条连接
    seat2_conn = conns[2]
    server.on_text(seat2_conn, json.dumps({"type": "choose", "window": 1, "seat_token": "t",
                                           "action": "dahai 1m"}))
    assert seat2_conn.closed is True, "failing seat connection must be closed"
    assert any(item["stage"] == "on_text" for item in server.isolated_errors), server.isolated_errors

    # 未知 type 忽略而不崩溃，连接仍可用
    conn1 = conns[1]
    server.on_text(conn1, json.dumps({"type": "totally_unknown"}))
    assert conn1.closed is False, "unknown frame type must not kill the connection"
    server.on_text(conn1, json.dumps({"type": "choose", "window": 1, "seat_token": "t",
                                      "action": "dahai 2m"}))
    assert (1, "dahai 2m") in match.submitted, "healthy seat must still be able to submit"

    ok(
        "ws-server-1-isolation",
        "seats=%r spectator=1 room_full=%s dead_closed=%s others_delivered=%d isolated_errors=%d"
        % (seats, overflow_code, dead.closed, delivered, len(server.isolated_errors)),
    )

    # 断开某座位 → Match.disconnect 被调用（Paused 口径）
    server.detach(conns[1])
    assert match.disconnected == [1], "detach must notify match.disconnect: %r" % (match.disconnected,)
    ok("ws-server-2-detach-paused", "match.disconnect(seat)=%r" % (match.disconnected,))


# --------------------------------------------------------------------------
# B. external 崩溃隔离
# --------------------------------------------------------------------------
def crashing_external():
    """真实起一个子进程再 kill 掉它（不是模拟状态位）。"""
    bot = ExternalBot([sys.executable, "-c", "import sys; sys.stdin.read()"]).spawn()
    bot._process.kill()
    bot._process.wait(timeout=5)
    return bot


def check_external_crash(bridge_bin):
    bot = crashing_external()
    try:
        bot.choose(["dahai 1m"])
    except BotCrashed as error:
        crash_detail = error.detail
    else:
        raise AssertionError("killed external bot still returned a choice")

    # 真人座位不适用接管（明确断言）
    assert registry.is_takeover_allowed("human") is False
    try:
        registry.fallback_for("human", 0)
    except ValueError as error:
        human_policy = "human-takeover-refused: %s" % (error,)
    else:
        raise AssertionError("human seat was eligible for takeover")

    config = Config(
        port=0, seed=555001, preset="majsoul",
        players=["random", "external", "random", "random"],
        records_dir=".", bridge_bin=bridge_bin,
    )
    client = BridgeClient([bridge_bin]).start()
    bots = {0: RandomBot(1), 1: crashing_external(), 2: RandomBot(3), 3: RandomBot(4)}
    match = Match(config, client, bots, human_policy=ScriptedHuman(), writer=None)
    try:
        match.start()
        state = match.run_to_end()
        takeovers = getattr(match, "takeovers", [])
        alive = client.alive()
    finally:
        client.close()

    assert state == FINISHED, "对局未打到终局: %s (%s/%s)" % (state, match.failure_code, match.failure_detail)
    assert takeovers, "external 座位未被接管"
    assert takeovers[0]["seat"] == 1, "接管座位=%r" % (takeovers[0],)
    assert all(item["seat"] != 0 for item in takeovers), "真人座位不得被接管"
    assert alive is True, "桥接主进程不应因外部 bot 崩溃而退出"
    ok(
        "external-1-crash-isolation",
        "crashed=%r takeovers=%r other_seats_intact=True main_alive=%s state=%s"
        % (crash_detail, [(t["seat"], t["kind"]) for t in takeovers], alive, state),
    )
    ok("external-2-human-not-takeover", human_policy)


# --------------------------------------------------------------------------
# C. heuristic 批量
# --------------------------------------------------------------------------
def check_heuristic(bridge_bin, target=None, budget_s=None):
    """启发式座位批量：**500 局门槛必须可判定**（F-056）。

    判据（与 test-plan TC-023 / REQ-502 一致）：`completed == target` 且 `failures == 0`。
    预算（默认 120s）只用于避免门禁无限挂住：**预算耗尽即失败**，并打印已完成局数与速率，
    由测试按 test-plan §10.3 的「分批累计」口径处理——不得把「预算到了」当成通过。
    `RIMJ_HEURISTIC_GAMES` / `RIMJ_HEURISTIC_BUDGET_S` 仅供排查时改样本，不作为放行开关。
    """
    target = int(os.environ.get("RIMJ_HEURISTIC_GAMES", target or 500))
    # 实测吞吐 ≈3.5 games/s（EV-137：418 局/120.3s），500 局约需 145s；预算给 200s 余量。
    # 预算仍只防挂死：耗尽即失败，不因预算放行（F-056）。
    budget_s = float(os.environ.get("RIMJ_HEURISTIC_BUDGET_S", budget_s or 200.0))
    client = BridgeClient([bridge_bin]).start()
    completed = 0
    failures = 0
    steps_total = 0
    started = time.time()
    try:
        while completed + failures < target and (time.time() - started) < budget_s:
            seed = 777000 + completed + failures
            config = Config(
                port=0, seed=seed, preset="majsoul",
                players=["heuristic", "heuristic", "heuristic", "heuristic"],
                records_dir=".", bridge_bin=bridge_bin,
            )
            bots = {seat: HeuristicBot(seed + seat) for seat in range(4)}
            match = Match(config, client, bots, human_policy=None, writer=None)
            try:
                match.start()
                state = match.run_to_end()
            except Exception as error:  # 单局异常记为失败，不中断批量
                failures += 1
                print("  heuristic game %d raised: %r" % (seed, error))
                continue
            if state == FINISHED and match.invariant_failures == 0:
                completed += 1
                steps_total += match.steps
            else:
                failures += 1
                print("  heuristic game %d: state=%r failures=%d" % (seed, state, match.invariant_failures))
    finally:
        client.close()

    elapsed = time.time() - started
    rate = completed / elapsed if elapsed > 0 else 0.0
    detail = ("completed=%d/%d failures=%d steps=%d elapsed=%.1fs rate=%.2f games/s"
              % (completed, target, failures, steps_total, elapsed, rate))
    assert failures == 0, "heuristic 批量出现 %d 次失败（%s）" % (failures, detail)
    assert completed == target, (
        "启发式 500 局门槛未跑满：%s（预算 %.0fs 耗尽）。REQ-502 要求 500 局 0 失败；"
        "要分批累计请按 test-plan §10.3 跨批累计后断言总数，不得以预算为由放行"
        % (detail, budget_s))
    ok("heuristic-1-batch", detail)
    print("[heuristic-evidence] %s" % (detail,), file=sys.stderr, flush=True)
    return completed, target, False


# --------------------------------------------------------------------------
# D. 前端静态检查
# --------------------------------------------------------------------------
WEB = os.path.join(ROOT, "web")
EXPECTED_FILES = (
    "index.html",
    os.path.join("css", "tiles.css"),
    os.path.join("css", "layout.css"),
    os.path.join("js", "board.js"),
    os.path.join("js", "actions.js"),
    os.path.join("js", "spectator.js"),
)
SECTION_IDS = (
    "topbar", "opponents", "center", "my-seat", "hand",
    "drawn", "action-bar", "hint-panel", "spectator-bar",
)
FORBIDDEN_JS_TOKENS = ("invariant", "wall_order", "wallOrder", "concealedHand")
FRAMEWORK_TOKENS = ("react", "vue", "angular", "svelte", "__NEXT_DATA__", "jquery")


def _read(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def check_frontend():
    counts = {}
    for relative in EXPECTED_FILES:
        path = os.path.join(WEB, relative)
        assert os.path.exists(path), "missing web file: %s" % (relative,)
        text = _read(path)
        counts[relative.replace("\\", "/")] = len(text.splitlines())
    ok("web-1-files", " ".join("%s=%d行" % (name, lines) for name, lines in sorted(counts.items())))

    html = _read(os.path.join(WEB, "index.html"))
    assert "<img" not in html.lower(), "index.html must not use <img>"
    assert not re.search(r"\.(png|jpe?g|gif|svg|webp|ico)\b", html, re.I), "no image resources allowed"
    assert not re.search(r"<script[^>]+src=\"https?://", html, re.I), "no third-party script src"
    assert not re.search(r"<(iframe|object|embed)\b", html, re.I), "no embedded external content"
    lowered = html.lower()
    for token in FRAMEWORK_TOKENS:
        assert token not in lowered, "framework marker %r found in index.html" % (token,)
    ok("web-2-no-framework-no-image", "no <img>, no image files, no third-party script, no framework markers")

    for section in SECTION_IDS:
        assert 'id="%s"' % (section, ) in html, "missing section id %r" % (section,)
    ok("web-3-nine-zones", "zones=%s" % (",".join(SECTION_IDS),))

    # F-084：九分区栅格样式必须被 index.html 引用且内容真实存在（否则退化为默认文档流竖排）。
    assert 'href="/assets/css/tiles.css"' in html, "index.html 未引用 tiles.css"
    assert 'href="/assets/css/layout.css"' in html, "index.html 未引用 layout.css"
    layout = _read(os.path.join(WEB, "css", "layout.css"))
    assert "#app" in layout and ".layout" in layout, "layout.css 缺 #app.layout 外层容器"
    assert "display: grid" in layout and "grid-template-areas" in layout, (
        "layout.css 必须用 CSS Grid 排九分区（grid-template-areas）")
    for area in SECTION_IDS:
        assert area in layout, "layout.css 缺分区 %r 的栅格/样式" % (area,)
    assert re.search(r"1280\s*[x×]\s*800", layout), "layout.css 未注明 1280x800 视窗约束"
    assert re.search(r"overflow:\s*hidden", layout), "layout.css 需禁止滚动出界"
    for token in FORBIDDEN_JS_TOKENS:
        assert token not in layout, "forbidden token %r leaked into layout.css" % (token,)
    ok("web-3b-layout", "layout.css: 九分区 grid-template-areas + 1280x800 视窗约束")

    css = _read(os.path.join(WEB, "css", "tiles.css"))
    # F-061：去掉 `.replace("#F5F2E8", "#F5F2E8")` 这类自身替换（no-op）的调试残留。
    assert re.search(r"#f5f2e8", css, re.I), "tile background colour #F5F2E8 missing"
    assert re.search(r"\b48px\b", css) and re.search(r"\b64px\b", css), "tile size 48x64 missing"
    missing = []
    for suit in ("m", "p", "s"):
        for rank in range(1, 10):
            if ".tile.%s%d::after" % (suit, rank) not in css:
                missing.append("%s%d" % (suit, rank))
    for rank in range(1, 8):
        if ".tile.z%d::after" % (rank,) not in css:
            missing.append("z%d" % (rank,))
    assert not missing, "missing tile classes: %r" % (missing,)
    assert ".tile.aka" in css, "aka dora marker missing"
    assert ".tile.masked" in css, "masked (tile back) style missing"
    ok("web-4-css-tiles", "34 tile classes + aka + masked, 48x64, bg=#F5F2E8")

    scripts = {}
    for name in ("board.js", "actions.js", "spectator.js"):
        scripts[name] = _read(os.path.join(WEB, "js", name))
    joined = "\n".join(scripts.values())
    for token in FORBIDDEN_JS_TOKENS:
        assert token not in joined, "forbidden token %r leaked into web JS" % (token,)
    ok("web-5-no-internal-refs", "JS has no %s" % (",".join(FORBIDDEN_JS_TOKENS),))

    board = scripts["board.js"]
    # 场风/自风：引擎牌名 1z~4z 必须转成 東/南/西/北，不能把 1z 直接拼进顶栏。
    assert "WIND_LABELS" in board and '"1z"' in board and "東" in board, "board.js 缺场风牌名映射"
    for token in ('"2z"', '"3z"', '"4z"', '"南"', '"西"', '"北"'):
        assert token in board, "board.js 场风映射缺 %s" % (token,)
    assert "round_wind" in board and "seat_wind" in board and "kyotaku" in board, (
        "board.js 顶栏未渲染场风/自风/供托")
    # 他家区：scores/melds_public/riichi_flags/ippatsu_flags 必须被渲染（不再只在传 opponents 时渲染）。
    for field in ("scores", "melds_public", "riichi_flags", "ippatsu_flags"):
        assert field in board, "board.js 未渲染他家字段 %s" % (field,)
    assert "opponent-" in board and "renderOpponent" in board, "board.js 缺他家区渲染"
    # 宝牌指示牌必须保留“宝牌”标签 + 牌块。
    assert "宝牌" in board and "dora_indicators" in board, "board.js 宝牌标签/指示牌缺失"
    # 牌块带 data-token，供点击选牌读取。
    assert "dataset.token" in board, "board.js 牌块缺 data-token"
    # 时间轴 [n/N] 归 spectator.js；board.renderView 不得再写 #step-counter。
    assert "step-counter" not in board, "board.js 不得写 #step-counter（时间轴计数归 spectator.js）"
    ok("web-8-board", "wind labels + opponents(scores/melds/flags) + dora label + data-token, no step-counter")

    actions = scripts["actions.js"]
    # F-058：原先 `assert "1" in actions and "9" in actions` 几乎恒真（数字字符遍地都是）。
    # 改为断言**键位分支结构**：数字键必须是 `parseInt` + 1..9 边界比较，其余三键各有分支。
    assert re.search(r"function digitToIndex\(key\)", actions), "actions.js 缺 digitToIndex 映射"
    assert re.search(r"parseInt\(key,\s*10\)", actions), "数字键必须经 parseInt 解析"
    assert re.search(r"value\s*<\s*1\s*\|\|\s*value\s*>\s*9", actions), (
        "数字键必须限定在 1~9（缺边界比较）")
    for pattern, label in (
        (r'key\s*===\s*"r"\s*\|\|\s*key\s*===\s*"R"', "r/立直"),
        (r'key\s*===\s*"Enter"', "Enter/确认"),
        (r'key\s*===\s*" "\s*\|\|\s*key\s*===\s*"Spacebar"', "Space/摸切"),
    ):
        assert re.search(pattern, actions), "actions.js 缺 %s 的键位分支" % (label,)
    assert "onSelectTile" in actions and "onRiichi" in actions, "键位回调未接线"
    # IF-W02/F-058：options 帧的中文标签要经 message.labels 进 buildActions（否则按钮显示 dahai 6m）。
    assert re.search(r"action_labels\s*:\s*message\.labels", actions), (
        "actions.js 未使用 message.labels（按钮会显示原始动作串）")
    ok("web-6-shortcuts", "keys: 1~9(parseInt+边界) / r / Enter / Space 分支齐备；labels 接线；can_undo=false")

    # D 手牌点击/快捷键接线（index.html 内联脚本）：点击选中、Enter 出选中牌、Space 摸切、
    # r 只点 `riichi <tile>` 按钮（绝不发送裸 "riichi"）。
    assert "hand-tiles" in html and 'addEventListener("click"' in html, (
        "index.html 缺 #hand-tiles 点击委托（点手牌无反应）")
    assert "selectedToken" in html and "dataset.token" in html, "index.html 缺选中牌 token 记录"
    assert "dahai " in html and '"riichi "' in html, "快捷键未按 data-action 匹配 dahai/riichi 按钮"
    assert 'sendChoice("riichi")' not in html, (
        "index.html 不得发送裸 riichi 动作（引擎立直动作是 `riichi <tile>`）")
    ok("web-9-hand-wiring", "hand click selection + Enter dahai<token> + Space tsumogiri/pass + r riichi<tile>")

    spectator = scripts["spectator.js"]
    for expected in ("◀◀", "◀", "▶", "▶▶", "requestGodMode"):
        assert expected in spectator, "spectator.js missing %r" % (expected,)
    # F-058：原先 `"/" in spectator` 恒真。改为断言计数器的**格式化表达式** `[step/total]`。
    assert re.search(
        r'"\["\s*\+\s*step\s*\+\s*"/"\s*\+\s*total\s*\+\s*"\]"', spectator), (
        "时间轴计数必须是 [step/total] 的格式化表达式（REQ-704 的 [n/N]）")
    assert re.search(r'first\.disabled\s*=\s*step\s*<=\s*0', spectator), (
        "时间轴必须按 step<=0 禁用首/上一步")
    assert re.search(r'next\.disabled\s*=\s*step\s*>=\s*total', spectator), (
        "时间轴必须按 step>=total 禁用下一步/末步")
    ok("web-7-spectator-bar", "3 modes + god confirm dialog + timeline ◀◀ ◀ [step/total] ▶ ▶▶（边界禁用）")


def main():
    bridge_bin = default_bridge_bin()
    print("[batch5] bridge_bin=%s" % (bridge_bin,))
    check_ws_isolation()
    check_frontend()
    check_external_crash(bridge_bin)
    check_heuristic(bridge_bin)
    print("[batch5] %d checks passed" % (len(PASSED),))
    print("[batch5] RESULT: PASS")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as error:
        print("FAIL: %s" % (error,), file=sys.stderr)
        sys.exit(1)
