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

import os
import queue
import secrets
import threading
import time

from rimj.bots import registry as bot_registry
from rimj.bots.external import BotCrashed
from rimj.bridge.client import BridgeUnavailable
from rimj.contracts.errors import RimjError
from rimj import telemetry
from rimj.invariants.fingerprint import of_view
from rimj.invariants.recheck import recheck_all
from rimj.records.writer import RecordWriteFailed, RecordWriter
from rimj.session.timers import Timers

HUMAN_TIMEOUT_S = 300
HUMAN_WARN_S = 270
BOT_TIMEOUT_S = 3

IDLE = "idle"
RUNNING = "running"
PAUSED = "paused"
FINISHED = "finished"
FAILED = "failed"


def auto_choice(options):
    """默认动作的唯一实现：W4 降级 / 超时自动摸切 / 脚本真人 / 压测共用。"""
    for preferred in ("tsumo", "ron", "pass"):
        if preferred in options:
            return preferred
    for option in options:
        if option.startswith("dahai "):
            return option
    return options[0] if options else "pass"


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


class _BotWorker:
    """每座位常驻 daemon 线程：机器决策经队列执行，避免每次决策新建线程的开销（REQ-205 超时仍由 Event.wait 限时）。

    生命周期：首次需要该座位决策时创建，会话结束（`_finish`/`_fail`）时由
    `Match._shutdown_bot_workers` 投递哨兵并 join 回收；即使决策方阻塞，线程为 daemon
    且在当前调用返回后立即退出，不阻止进程退出。
    """

    def __init__(self, seat):
        self._queue = queue.Queue()
        self._thread = threading.Thread(
            target=self._run, name="bot-worker-%d" % seat, daemon=True
        )
        self._thread.start()

    def _run(self):
        while True:
            item = self._queue.get()
            if item is None:
                return
            event, box, bot, options, deadline_ms = item
            try:
                box["choice"] = bot.choose(options, deadline_ms=deadline_ms)
            except BaseException as exc:  # 含 BotCrashed：回主线程按既有分支处理
                box["error"] = exc
            finally:
                event.set()

    def submit(self, bot, options, deadline_ms):
        event = threading.Event()
        box = {}
        self._queue.put((event, box, bot, options, deadline_ms))
        return event, box

    def stop(self):
        self._queue.put(None)
        self._thread.join(timeout=0.2)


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
        # design-p2 §6.5 的锁序：session_lock → timers → writer。
        # session_lock 串行化「窗口推进 / 提交」，限流顺序固定，绝不持锁做 socket 等待。
        self.session_lock = threading.RLock()
        self.timers = Timers()
        self.timer_handles = {}
        # 真人 WS 网关（仅 `main.serve` 生产路径注入；测试可注入 human_policy）。
        self.human_gateway = None
        self.bot_workers = {}
        self.last_timeout_elapsed_ms = None
        self.human_seat = config.players.index("human") if "human" in config.players else 0
        # 每步状态指纹链（settlement.replay_chain 的来源；由桥接 `chain_step` 产出）。
        self.replay_chain = []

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
        self._record_lines(ready.get("record_lines") or [])
        telemetry.emit("bridge", "ready", seed=self.config.seed, preset=self.config.preset,
                       schema=ready.get("schema"), players=list(self.config.players))
        return self

    def _next_from_ready(self, ready):
        # 开局必然是 AwaitWall（引擎新建即申请牌山）；窗口号由引擎 `ready.next` 给出
        # （引擎首窗口 = WindowId(1)，不得在会话层硬编码 0）。
        nxt = ready.get("next")
        if isinstance(nxt, dict) and nxt.get("kind"):
            return {
                "kind": nxt.get("kind"),
                "window_id": int(nxt.get("window_id") or 0),
                "pending": list(nxt.get("pending") or [False, False, False, False]),
            }
        return {"kind": "await_wall", "window_id": 1, "pending": [False, False, False, False]}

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
            # REQ-903：上帝视角留痕落 godmode.jsonl，**不得**混入 events.jsonl（RecordLine 事件流）。
            self.writer.append_godmode(
                {
                    "seat": seat,
                    "session_id": session_id,
                    "commit_seq": self.commit_seq,
                }
            )

    # ---- 断线重连 ------------------------------------------------
    def disconnect(self, seat):
        """断开连接：保留原 deadline（**不重置**计时口径）。

        终局/失败后迟到的连接关闭不得把已终结状态改回 paused（否则测试与 UI 会看到
        「对局未结束」的假象）。
        """
        self.seats[seat].connected = False
        if self.state not in (FINISHED, FAILED):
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
        with self.session_lock:
            return self._advance_locked()

    def _advance_locked(self):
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

    def run_session(self, max_steps=200000):
        """会话主循环（真人座位在 `_decide` 内阻塞等待 WS 上行，故本循环是事件驱动的）。"""
        return self.run_to_end(max_steps=max_steps)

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
        # 牌山也是一次引擎提交：`events.jsonl` 与 `replay_chain` 必须逐条对应（重放按 processed 计数）。
        self.steps += 1
        self._record_step(receipt)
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
        # ESC-002 口径：真人 300s / 机器 3s；到点自动动作，会话不中断。
        handle = self.timers.arm_for_seat(seat, slot.is_human)
        self.timer_handles[seat] = handle
        try:
            if slot.is_human:
                return self._decide_human(seat, window_id, options, deadline)
            bot = self.bots.get(seat)
            if bot is None:
                return self._auto_choice(options)
            return self._decide_bot(bot, options, slot, handle)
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
        except TimeoutError:
            # 到点自动摸切/PASS；已耗时按计时器实测记录（断线不重置、不单独计时）。
            self.timeouts += 1
            self.last_timeout_elapsed_ms = self.timers.elapsed_ms(handle)
            return self._auto_choice(options)
        finally:
            self.timers.cancel(handle)
            self.timer_handles.pop(seat, None)

    def _decide_bot(self, bot, options, slot, handle):
        """机器座位 3s 超时由会话层强制兜底（REQ-205）：每座位常驻 worker + Event.wait 限时等待。

        到点仍未返回 → 触发 Timers.due() 记超时并抛 TimeoutError，由 `_decide` 的
        `except TimeoutError` 分支自动摸切/PASS；不按决策新建线程（perf 回归修复）。
        """
        worker = self.bot_workers.get(slot.seat)
        if worker is None:
            worker = _BotWorker(slot.seat)
            self.bot_workers[slot.seat] = worker
        event, box = worker.submit(bot, options, int(slot.timeout_s * 1000))
        if not event.wait(slot.timeout_s):
            # 到点：Timers.due() 弹出到期定时器（唯一调用点），再由 TimeoutError 分支兜底。
            self.timers.due()
            raise TimeoutError("seat %d bot exceeded %ss" % (slot.seat, slot.timeout_s))
        if "error" in box:
            raise box["error"]
        return box.get("choice")

    def _shutdown_bot_workers(self):
        workers = list(self.bot_workers.values())
        self.bot_workers.clear()
        for worker in workers:
            worker.stop()

    def _decide_human(self, seat, window_id, options, deadline):
        """真人决策：优先走 WS 网关（阻塞等上行，事件驱动）；测试/压测可注入策略。"""
        if self.human_gateway is not None:
            try:
                view = self.view_for(seat)
            except RimjError:
                view = self.views.get(seat)
            return self.human_gateway.wait_choice(seat, window_id, options, deadline, view=view)
        if self.human_policy is None:
            return self._auto_choice(options)
        return self.human_policy.choose(seat, window_id, options, deadline)

    def _legal_actions(self, seat, window_id):
        response = self.client.options(seat)
        choices = response.get("choices") or []
        responses = response.get("responses") or []
        tokens = [item.get("text") for item in choices] or [item.get("text") for item in responses]
        return [token for token in tokens if token]

    def submit_choice(self, seat, window, token, action_text=None, choice_index=None):
        """WS 上行 `choose` 的入口：令牌 → 窗口号 → 提交（守卫顺序不变）。

        事件驱动路径（`human_gateway` 存在）：本方法只做**投递**，不碰会话状态——
        动作由会话线程在持 `session_lock` 时按守卫顺序提交，WS 线程绝不持锁等待。
        返回 `{"delivered": True}` 表示已唤醒等待中的会话线程；`None` 表示会话已终止。
        """
        if self.human_gateway is not None:
            self.verify_token(seat, token)
            if action_text is None and choice_index is not None:
                pending = self.human_gateway.pending_for(seat)
                options = list(pending["options"]) if pending else []
                if 0 <= int(choice_index) < len(options):
                    action_text = options[int(choice_index)]
            if not action_text:
                raise RimjError("PROTOCOL_ERROR", "choose requires action or choice_index")
            if not self.human_gateway.deliver(seat, window, action_text):
                raise RimjError(
                    "STALE_WINDOW",
                    "no pending decision for seat %d (window=%r)" % (seat, window),
                )
            return {"delivered": True}

        with self.session_lock:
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
        return auto_choice(options)

    def _submit_with_guards(self, window_id, seat, choice_text, attempts=0):
        """W4：per-提交 预算 1 次重试；重试仍被拒 → `Failed`（design §7.1 CommittingFallback）。"""
        receipt = self.client.submit(window_id, seat, choice_text=choice_text)
        self.steps += 1
        # events.jsonl 与 replay_chain 覆盖**每一次引擎提交**（含 rejected）——
        # 重放按 `message_processed` 计数，链必须与之一一对应。
        self._record_step(receipt)

        if receipt.get("t") == "error":
            code = receipt.get("code")
            if code == "ILLEGAL_ACTION" and attempts < 1:
                # W4：记录 → 重试一次（取 options 首个合法项）。
                self.retries += 1
                fallback = self._auto_choice(self._legal_actions(seat, window_id))
                return self._submit_with_guards(window_id, seat, fallback, attempts=attempts + 1)
            if code == "ILLEGAL_ACTION":
                # W4 用尽：不得继续降级/重试，终止该局。
                self._fail("ILLEGAL_ACTION", receipt.get("detail") or "W4 exhausted")
                return None
            raise RimjError(code or "INTERNAL_ERROR", receipt.get("detail") or "")

        if receipt.get("status") == "rejected":
            if attempts < 1:
                # W4：引擎拒绝（IllegalChoice 等）→ 记录 → 重试一次（取 options 首个合法项）。
                self.retries += 1
                fallback = self._auto_choice(self._legal_actions(seat, window_id))
                return self._submit_with_guards(window_id, seat, fallback, attempts=attempts + 1)
            # W4 已用尽（重试 1 次 + 降级 1 次均被拒）：终止该局，无第二次降级。
            self._fail("ILLEGAL_ACTION", "W4 exhausted: rejected after retry")
            return None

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
            telemetry.emit("invariant", "step", seq=self.invariant_seq,
                           failed=invariant.get("failed"), status=status)
            if invariant.get("failed"):
                self.invariant_failures += 1
                self._fail(
                    "INVARIANT_VIOLATED",
                    "step failed %s: %s" % (invariant.get("failed"), invariant.get("detail")),
                )
                return False

        # W3（D-P2-01）：`accepted` 推进 commit_seq；`locked` 只结算本窗口，
        # **不改 commit_seq**、不重试、不降级、不写结算；`rejected` 不改变引擎状态。
        if status == "accepted":
            self.commit_seq += 1
        elif status == "rejected":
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

        if self.steps % 250 == 0:
            # F-074：每 250 步做一次可见版 I1~I5 交叉校验（只告警，不参与放行）。
            self._run_recheck("periodic")
        if self.writer is not None and self.steps % 50 == 0:
            # REQ-902：每 50 步落一个恢复点（snapshot.json 原子替换）。
            try:
                self.snapshot_to()
            except RimjError as error:
                self._fail(error.code or "RECORD_WRITE_FAILED", error.detail or str(error))
                return False
        if self.human_gateway is not None and status in ("accepted", "locked"):
            # 每次状态迁移后把该座位的最新视图推给真人（事件驱动的下行）。
            try:
                view = self.view_for(self.human_seat)
            except RimjError:
                view = self.views.get(self.human_seat)
            self.human_gateway.emit(self.human_seat, {
                "type": "view",
                "commit_seq": self.commit_seq,
                "data": view,
            })
        return True

    def _finish(self):
        self.state = FINISHED
        self._shutdown_bot_workers()
        # 终局点数取自 Finished 阶段的视图 `scores` 字段（22 字段契约内，不新增字段）。
        try:
            response = self.client.view(0)
            if response.get("t") == "view":
                self.final_scores = (response.get("view") or {}).get("scores")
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
            # D-P2-03：独立于重放路径的篡改证据（每步一环的状态指纹链）。
            "replay_chain": {
                "algo": "sha256-chain",
                "tip": (self.replay_chain[-1]["digest"] if self.replay_chain else None),
                "steps": list(self.replay_chain),
            },
        }
        if self.writer is not None:
            try:
                self.writer.write_settlement(settlement)
            except RecordWriteFailed as error:
                self._fail("RECORD_WRITE_FAILED", str(error))
                return
        self.settlement = settlement

    def _run_recheck(self, tag):
        """每 N 步跑一次可见版 I1~I5 交叉校验（F-074）：**只告警，不裁决、不改状态**。

        只在手牌为 13/14 张（正常对局态）时执行；终局等阶段直接跳过，避免把「终局无手牌」
        误报成 I4 违例（recheck 是可见交叉校验，不是引擎 I1~I6）。
        """
        try:
            view = self.views.get(self.human_seat) or self.view_for(self.human_seat)
            hand_count = len(view.get("hand") or [])
            if hand_count not in (13, 14):
                telemetry.emit("recheck", "skipped", tag=tag,
                               reason="concealed_count=%d" % (hand_count,))
                return None
            obs = {
                "scores": list(view.get("scores") or []),
                "wall_remaining": int(view.get("wall_remaining") or 0),
                "concealed_count": hand_count,
                # 本座位的公开副露（`melds_public` 是「四家视角」的嵌套结构，不能直接当一组副露用）。
                "melds_public": [
                    list(meld.get("tiles") or []) if isinstance(meld, dict) else list(meld)
                    for meld in (view.get("melds") or [])
                ],
                "discards": [tile for tile in (view.get("discards") or []) if isinstance(tile, str)],
                "phase": "action" if hand_count == 14 else "idle",
            }
            report = recheck_all(obs, self.invariant_seq)
        except Exception as error:  # 交叉校验异常只告警，绝不终止会话
            telemetry.emit("recheck", "skipped", tag=tag, reason=repr(error))
            return None
        telemetry.emit("recheck", "mode=visible", tag=tag, seq=report.seq,
                       failed=report.failed, detail=report.detail)
        return report

    def _fail(self, code, detail):
        self.state = FAILED
        self.failure_code = code
        self.failure_detail = detail
        self._shutdown_bot_workers()
        telemetry.emit("bridge", "failed", code=code, detail=str(detail)[:200])

    # ---- 记录 ----------------------------------------------------
    def _record_meta(self, ready):
        telemetry.emit("record", "meta", seed=self.config.seed, preset=self.config.preset)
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
        telemetry.emit("record", "step", window=self.window_id,
                       status=receipt.get("status"), commit_seq=self.commit_seq)
        # events.jsonl = 引擎 `RecordLine` 原文（header 在 ready、其后 received/processed 双行对）。
        self._record_lines(receipt.get("records") or [])
        chain = receipt.get("chain")
        if isinstance(chain, dict) and "digest" in chain:
            # `digest` = 链环摘要（篡改证据）；`state` = 该步状态指纹（复盘对账用）。
            self.replay_chain.append({
                "n": int(chain.get("n") or 0),
                "digest": chain.get("digest"),
                "state": receipt.get("digest"),
            })

    def _record_lines(self, lines):
        if self.writer is None or not lines:
            return
        try:
            for line in lines:
                self.writer.append_line(line)
        except RecordWriteFailed as error:
            self._fail("RECORD_WRITE_FAILED", str(error))

    # ---- 快照 / 恢复（REQ-902） -----------------------------------
    def snapshot_to(self):
        """导出引擎快照并原子落盘；返回 `(path, digest)`。"""
        response = self.client.snapshot(self.commit_seq, self.round_index)
        if response.get("t") != "snapshot":
            raise RimjError(response.get("code") or "INTERNAL_ERROR",
                            response.get("detail") or "snapshot failed")
        payload = response.get("snapshot") or {}
        if self.writer is None:
            raise RimjError("RECORD_WRITE_FAILED", "no record writer for snapshot")
        try:
            self.writer.write_snapshot(payload)
        except RecordWriteFailed as error:
            raise RimjError("RECORD_WRITE_FAILED", str(error)) from error
        return self.writer.snapshot_path(), payload.get("digest")

    def restore_from(self, path, expect_digest=None):
        """从 `snapshot.json` 恢复（REQ-902）：摘要必须命中，恢复后按快照 `next` 落位。"""
        response = self.client.restore(path, expect_digest, seed=self.config.seed)
        if response.get("t") != "restored":
            raise RimjError(response.get("code") or "INTERNAL_ERROR",
                            response.get("detail") or "restore failed")
        digest = response.get("digest")
        if expect_digest is not None and digest != expect_digest:
            raise RimjError("INTERNAL_ERROR",
                            "restored digest mismatch: %r != %r" % (digest, expect_digest))
        self.commit_seq = int(response.get("commit_seq") or 0)
        self.round_index = int(response.get("round_index") or 0)
        nxt = response.get("next") or {}
        self._current = {
            "kind": nxt.get("kind", "finished"),
            "window_id": int(nxt.get("window_id") or 0),
            "pending": list(nxt.get("pending") or [False, False, False, False]),
        }
        self.window_id = self._current["window_id"]
        self.pending = self._current["pending"]
        self.state = RUNNING
        telemetry.emit("bridge", "restored", path=str(path),
                       digest=str(digest), commit_seq=self.commit_seq)
        return digest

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
        """状态指纹（供 `Rejected` 前后不变性断言）。

        唯一实现：复用 `rimj.invariants.fingerprint.of_view`（canonical JSON + SHA-256），
        与 Rust `record_out::digest_of` 同算法同顺序，不再另写一套 repr 摘要。
        """
        self.state_fingerprint = of_view(self.view_for(0))
        return self.state_fingerprint
