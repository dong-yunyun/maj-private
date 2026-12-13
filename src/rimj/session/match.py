"""会话主循环（F-052 / design-p2 §7）。

硬语义（逐条对应历史风险点）：
  1. 窗口循环：`AwaitWall` 送牌山 → `Choose{pending}` 按 `pending` **精确遍历** →
     `Finished` 结束；窗口结算（含 `Locked`）立即终止本窗口的座位循环。
  2. **绝不缓存 pending**：每次提交后一律以回执 `next` 重算；只有 `window_id` 变化 /
     `AwaitWall` / `Finished` 才判窗口已结算。
  3. `Committing*` 守卫顺序固定：①`status` → ②`invariant.failed`（非 null 立即 `Failed`，
     不重试、不降级、不写结算）→ ③`next.kind`。Python **只读** `failed` 执行中止，
     **不做放行裁决**。
  4. `Rejected`：记录错误码 → W4 重试一次 → 再失败取 `options` 首个合法项；
     `rejected` 不产生 `invariant{}`、不推进 `seq`。
  5. 超时：真人 300s（270s 提示）、机器 3s；到点自动摸切/PASS，会话不中断。
  8. 断线重连：同一 300s 口径、按已耗时扣减、不重置、不引入座位接管。
  9. 观战：上帝视角让座不可逆（`GOD_MODE_SEATED`）。
 10. `Idle --open_replay(seed)--> Replay`：seed 不存在 → `REPLAY_NOT_FOUND`。
"""

import hashlib
import os
import secrets
import time

from rimj.bots import registry as bot_registry
from rimj.bots.external import BotCrashed
from rimj.bridge.client import BridgeUnavailable
from rimj.contracts.errors import RimjError
from rimj.records.writer import RecordWriteFailed, RecordWriter

HUMAN_TIMEOUT_S = 300
HUMAN_WARN_S = 270
BOT_TIMEOUT_S = 3

IDLE = "idle"
RUNNING = "running"
PAUSED = "paused"
FINISHED = "finished"
FAILED = "failed"


class SeatSlot:
    """一个座位的策略、令牌与连接状态。"""

    def __init__(self, seat, kind):
        self.seat = seat
        self.kind = kind
        self.token = secrets.token_urlsafe(24)
        self.connected = True
        self.deadline = None
        self.godmode = False

    @property
    def is_human(self):
        return self.kind == "human"

    @property
    def timeout_s(self):
        return HUMAN_TIMEOUT_S if self.is_human else BOT_TIMEOUT_S


class Match:
    """一局对局的会话状态机。"""

    def __init__(self, config, client, bots, human_policy=None, writer=None):
        self.config = config
        self.client = client
        self.bots = bots
        self.human_policy = human_policy
        self.writer = writer
        self.state = IDLE
        self.seats = [SeatSlot(index, kind) for index, kind in enumerate(config.players)]
        self.window_id = 0
        self.pending = [False, False, False, False]
        self.round_index = 0
        self.commit_seq = 0
        self.invariant_seq = 0
        self.invariant_failures = 0
        self.steps = 0
        self.failure_code = None
        self.failure_detail = None
        self.views = {}
        self.timeouts = 0
        self.retries = 0
        self.state_fingerprint = None
        self.final_scores = None
        self.settlement = None
        self._current = {"kind": "await_wall", "window_id": 0, "pending": [False, False, False, False]}

    # ---- 启动 -----------------------------------------------------
    def start(self):
        self.client.start()
        ready = self.client.new_game(
            seed=self.config.seed,
            preset=self.config.preset,
            players=self.config.players,
        )
        if ready.get("t") != "ready":
            raise RimjError("INTERNAL_ERROR", "bridge did not return ready: %r" % (ready,))
        if ready.get("schema") != 1:
            raise RimjError("PROTOCOL_ERROR", "bridge schema %r != 1" % (ready.get("schema"),))
        self.state = RUNNING
        self._current = self._next_from_ready(ready)
        self._record_meta(ready)
        return self

    def _next_from_ready(self, ready):
        # 开局必然是 AwaitWall（引擎新建即申请牌山）。
        return {"kind": "await_wall", "window_id": 0, "pending": [False, False, False, False]}

    # ---- 令牌 / 座位 ----------------------------------------------
    def token_for(self, seat):
        return self.seats[seat].token

    def verify_token(self, seat, token):
        if not token or self.seats[seat].godmode:
            raise RimjError(
                "GOD_MODE_SEATED" if self.seats[seat].godmode else "TOKEN_INVALID",
                "seat %d" % (seat,),
            )
        if not secrets.compare_digest(token, self.seats[seat].token):
            raise RimjError("TOKEN_INVALID", "seat %d token mismatch" % (seat,))

    def lock_godmode(self, seat, session_id="spectator"):
        """开启上帝视角：该座位**永久**让座（本局不可切回）。"""
        slot = self.seats[seat]
        if slot.godmode:
            return
        slot.godmode = True
        slot.connected = False
        if self.writer is not None:
            self.writer.append(
                {
                    "kind": "godmode",
                    "seat": seat,
                    "session_id": session_id,
                    "commit_seq": self.commit_seq,
                }
            )

    # ---- 断线重连 ------------------------------------------------
    def disconnect(self, seat):
        """断开连接：保留原 deadline（**不重置**计时口径）。"""
        self.seats[seat].connected = False
        self.state = PAUSED

    def reconnect(self, seat, token):
        self.verify_token(seat, token)
        slot = self.seats[seat]
        deadline = slot.deadline
        if deadline is not None and time.monotonic() > deadline:
            # 超窗：只重发当前视图，旧窗口动作一律错。
            self.state = RUNNING
            slot.connected = True
            return {"ok": False, "reason": "late", "view": self.views.get(seat)}
        slot.connected = True
        if all(s.connected or s.godmode for s in self.seats):
            self.state = RUNNING
        return {"ok": True, "view": self.views.get(seat)}

    # ---- 主循环 --------------------------------------------------
    def advance(self):
        """推进一步：送牌山 或 处理一个窗口。返回状态标签。"""
        if self.state in (FINISHED, FAILED):
            return self.state
        kind = self._current["kind"]
        if kind == "await_wall":
            return self._do_await_wall()
        if kind == "choose":
            return self._respond_window()
        if kind == "finished":
            self._finish()
            return FINISHED
        raise RimjError("INTERNAL_ERROR", "unknown next kind %r" % (kind,))

    def run_to_end(self, max_steps=200000):
        guard = 0
        while self.state not in (FINISHED, FAILED):
            guard += 1
            if guard > max_steps:
                self._fail("INTERNAL_ERROR", "step overflow > %d" % (max_steps,))
                break
            self.advance()
        return self.state

    def _do_await_wall(self):
        window_id = self._current.get("window_id") or 0
        receipt = self.client.wall(window_id, self.round_index, source="seed")
        self.round_index += 1
        if not self._apply_receipt(receipt):
            return self.state
        return RUNNING

    def _respond_window(self):
        window_id = self._current["window_id"]
        pending = list(self._current["pending"])
        self.window_id = window_id
        self.pending = pending

        while True:
            seat = self._first_pending(pending)
            if seat is None:
                return RUNNING
            choice_text = self._decide(seat, window_id)
            receipt = self._submit_with_guards(window_id, seat, choice_text)
            if receipt is None:
                return self.state

            status = receipt.get("status")
            nxt = receipt.get("next") or {}
            closed = (
                nxt.get("kind") != "choose"
                or int(nxt.get("window_id") or 0) != int(window_id)
            )
            if status == "locked" or closed:
                # 窗口已结算（含 `Locked`）：立即 break 出座位循环，回外层 next()。
                self._current = {
                    "kind": nxt.get("kind", "finished"),
                    "window_id": int(nxt.get("window_id") or 0),
                    "pending": list(nxt.get("pending") or [False, False, False, False]),
                }
                return RUNNING
            # 以回执重算 pending —— 绝不缓存。
            pending = list(nxt.get("pending") or [False, False, False, False])
            self.pending = pending
            self._current = {
                "kind": "choose",
                "window_id": int(nxt.get("window_id") or 0),
                "pending": pending,
            }

    @staticmethod
    def _first_pending(pending):
        for index, is_pending in enumerate(pending):
            if is_pending:
                return index
        return None

    def _decide(self, seat, window_id):
        slot = self.seats[seat]
        options = self._legal_actions(seat, window_id)
        deadline = time.monotonic() + slot.timeout_s
        slot.deadline = deadline

        if slot.is_human:
            if self.human_policy is None:
                return self._auto_choice(options)
            try:
                return self.human_policy.choose(seat, window_id, options, deadline)
            except TimeoutError:
                # 到点自动摸切/PASS，会话不中断。
                self.timeouts += 1
                return self._auto_choice(options)
        bot = self.bots.get(seat)
        if bot is None:
            return self._auto_choice(options)
        try:
            return bot.choose(options, deadline_ms=slot.timeout_s * 1000)
        except BotCrashed as error:
            # 崩溃隔离：**只**替换该机器座位，其余座位与主进程继续。
            # 真人座位种类不在 TAKEOVER_ALLOWED 内，走到这里会原样抛出（不代打）。
            kind = self.config.players[seat] if seat < len(self.config.players) else "random"
            if not bot_registry.is_takeover_allowed(kind):
                raise
            if not hasattr(self, "takeovers"):
                self.takeovers = []
            self.bots[seat] = bot_registry.fallback_for(kind, seat, self.config.seed)
            self.takeovers.append({"seat": seat, "kind": kind, "error": str(error)})
            return self.bots[seat].choose(options, deadline_ms=slot.timeout_s * 1000)

    def _legal_actions(self, seat, window_id):
        response = self.client.options(seat)
        choices = response.get("choices") or []
        responses = response.get("responses") or []
        tokens = [item.get("text") for item in choices] or [item.get("text") for item in responses]
        return [token for token in tokens if token]

    def submit_choice(self, seat, window, token, action_text=None, choice_index=None):
        """WS 上行 `choose` 的入口：令牌 → 窗口号 → 提交（守卫顺序不变）。

        返回回执 + 该座位的最新视图；`None` 表示会话已因不变量失败而终止。
        """
        self.verify_token(seat, token)
        if window is not None and int(window) != int(self.window_id):
            raise RimjError("STALE_WINDOW", "window %r != current %r" % (window, self.window_id))
        choice = action_text
        if choice is None and choice_index is not None:
            options = self._legal_actions(seat, self.window_id)
            if 0 <= int(choice_index) < len(options):
                choice = options[int(choice_index)]
        if choice is None:
            raise RimjError("PROTOCOL_ERROR", "choose requires action or choice_index")
        receipt = self._submit_with_guards(self.window_id, seat, choice)
        if receipt is None:
            return None
        return {"status": receipt.get("status"), "view": self.view_for(seat)}

    @staticmethod
    def _auto_choice(options):
        for preferred in ("tsumo", "ron", "pass"):
            if preferred in options:
                return preferred
        for option in options:
            if option.startswith("dahai "):
                return option
        return options[0] if options else "pass"

    def _submit_with_guards(self, window_id, seat, choice_text, allow_retry=True):
        receipt = self.client.submit(window_id, seat, choice_text=choice_text)
        self.steps += 1

        if receipt.get("t") == "error":
            code = receipt.get("code")
            if code == "ILLEGAL_ACTION" and allow_retry:
                # W4：记录 → 重试一次（取 options 首个合法项）。
                self.retries += 1
                fallback = self._auto_choice(self._legal_actions(seat, window_id))
                return self._submit_with_guards(window_id, seat, fallback, allow_retry=False)
            raise RimjError(code or "INTERNAL_ERROR", receipt.get("detail") or "")

        if receipt.get("status") == "rejected" and allow_retry:
            # W4：引擎拒绝（IllegalChoice 等）→ 记录 → 重试一次（取 options 首个合法项）。
            self.retries += 1
            fallback = self._auto_choice(self._legal_actions(seat, window_id))
            return self._submit_with_guards(window_id, seat, fallback, allow_retry=False)

        if self._apply_receipt(receipt):
            return receipt
        return None

    def _apply_receipt(self, receipt):
        """守卫顺序：①status → ②invariant.failed → ③next.kind。"""
        status = receipt.get("status")
        if status not in ("accepted", "locked", "rejected"):
            raise RimjError("PROTOCOL_ERROR", "unexpected status %r" % (status,))

        # ② invariant.failed（rejected 时该字段为 null，天然跳过）
        invariant = receipt.get("invariant")
        if invariant:
            self.invariant_seq = int(invariant.get("seq") or 0)
            if invariant.get("failed"):
                self.invariant_failures += 1
                self._fail(
                    "INVARIANT_VIOLATED",
                    "step failed %s: %s" % (invariant.get("failed"), invariant.get("detail")),
                )
                return False

        if status in ("accepted", "locked"):
            self.commit_seq += 1
        else:
            self.retries += 1

        # ③ next.kind
        nxt = receipt.get("next") or {}
        self._current = {
            "kind": nxt.get("kind", "finished"),
            "window_id": int(nxt.get("window_id") or 0),
            "pending": list(nxt.get("pending") or [False, False, False, False]),
        }
        self.pending = self._current["pending"]
        self.window_id = self._current["window_id"]

        self._record_step(receipt)
        return True

    def _finish(self):
        self.state = FINISHED
        # 终局点数取自 Finished 阶段的视图（引擎 `GameResult.points`）。
        try:
            response = self.client.view(0)
            if response.get("t") == "view":
                self.final_scores = (response.get("view") or {}).get("final_scores")
        except Exception:
            self.final_scores = None
        settlement = {
            "seed": self.config.seed,
            "preset": self.config.preset,
            "engine_version": "riichi-mahjong 0.1.0",
            "schema_version": 1,
            "commit_seq": self.commit_seq,
            "invariant_seq": self.invariant_seq,
            "invariant_failures": self.invariant_failures,
            "steps": self.steps,
            "final_scores": list(self.final_scores or []),
        }
        if self.writer is not None:
            try:
                self.writer.write_settlement(settlement)
            except RecordWriteFailed as error:
                self._fail("RECORD_WRITE_FAILED", str(error))
                return
        self.settlement = settlement

    def _fail(self, code, detail):
        self.state = FAILED
        self.failure_code = code
        self.failure_detail = detail

    # ---- 记录 ----------------------------------------------------
    def _record_meta(self, ready):
        if self.writer is None:
            return
        try:
            self.writer.write_meta(
                {
                    "seed": self.config.seed,
                    "preset": self.config.preset,
                    "schema_version": 1,
                    "engine": ready.get("engine"),
                    "players": self.config.players,
                }
            )
        except RecordWriteFailed as error:
            self._fail("RECORD_WRITE_FAILED", str(error))

    def _record_step(self, receipt):
        if self.writer is None:
            return
        try:
            self.writer.append(
                {
                    "kind": "step",
                    "window_id": self.window_id,
                    "status": receipt.get("status"),
                    "invariant_seq": self.invariant_seq,
                    "commit_seq": self.commit_seq,
                }
            )
        except RecordWriteFailed as error:
            self._fail("RECORD_WRITE_FAILED", str(error))

    # ---- 观战 / 复盘 ---------------------------------------------
    def open_replay(self, seed):
        """`Idle --open_replay--> Replay`：只读打开历史记录。"""
        if self.state not in (IDLE, FINISHED):
            raise RimjError("PROTOCOL_ERROR", "replay requires an idle session")
        directory = os.path.join(self.config.records_dir, str(seed))
        if not os.path.isdir(directory):
            raise RimjError("REPLAY_NOT_FOUND", "no records for seed %r" % (seed,))
        self.state = "replay"
        return directory

    def view_for(self, seat):
        """按需取视图（真人座位与观战者），不广播给所有座位。"""
        response = self.client.view(seat)
        if response.get("t") == "error":
            raise RimjError(response.get("code") or "INTERNAL_ERROR", response.get("detail") or "")
        self.views[seat] = response.get("view")
        return response.get("view")

    def fingerprint(self):
        """状态指纹（供 `Rejected` 前后不变性断言）。"""
        view = self.view_for(0)
        payload = repr(sorted(view.items())) if isinstance(view, dict) else repr(view)
        self.state_fingerprint = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        return self.state_fingerprint
