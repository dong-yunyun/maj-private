"""真人 WS 网关（F-036/F-051 / design-p2 §6.5）：把「真人决策」变成「下发 → 阻塞等上行」。

会话线程在 `Match._decide_human` 里调用 `wait_choice()` **阻塞**；
WS 连接线程收到 `choose` 后调用 `deliver()` 唤醒。
交接只经本模块的 Condition：**WS 线程不碰会话状态**，会话状态由会话线程在
`session_lock` 内串行推进（锁序 session_lock → timers → writer）。

超时（ESC-002）：300s 到点抛 `TimeoutError` → 会话走自动摸切/PASS；
270s 发一次 `hint` 帧（不改变计时口径，断线按已耗时继续）。
"""

import threading
import time

from rimj.view import ui_model

#: ESC-002：真人 300s，270s 提示。
HUMAN_TIMEOUT_S = 300
HUMAN_HINT_S = 270


class HumanGateway:
    """按座位交接「等待 / 投递」。连接可重连：deadline 不重置，绑定可替换。"""

    def __init__(self, clock=None):
        self._clock = clock or time.monotonic
        self._cond = threading.Condition()
        self._pending = {}
        self._sinks = {}
        self._closed = False
        self.hints_sent = 0

    # ---- 连接绑定 -------------------------------------------------
    def bind(self, seat, send):
        """绑定该座位的发送函数；若该座位正在等待输入，立即补发一次 `options`（重连友好）。"""
        with self._cond:
            self._sinks[seat] = send
            entry = self._pending.get(seat)
        if entry is not None:
            self._emit_options(seat, entry)

    def unbind(self, seat, send=None):
        with self._cond:
            if send is None or self._sinks.get(seat) is send:
                self._sinks.pop(seat, None)

    def abort(self):
        with self._cond:
            self._closed = True
            self._cond.notify_all()

    def bound_seats(self):
        with self._cond:
            return sorted(self._sinks)

    # ---- 下发 -----------------------------------------------------
    def _emit_options(self, seat, entry):
        """下发 options（IF-W02）：动作串 + 中文标签 + 选择项 + can_undo 恒 False + hint。

        标签与 UIModel 同源（`ui_model.build` 的 action_labels / can_undo / hint），
        不在这里另写一套映射；本轮引擎不给向听数据，hint 如实为未知（不编造）。
        """
        actions = list(entry["options"])
        model = ui_model.build(entry.get("view"), actions, hint_on=False)
        labels = list(model["action_labels"])
        self.emit(seat, {
            "type": "options",
            "window": int(entry["window"]),
            "seat": seat,
            "actions": actions,
            "labels": labels,
            "choices": [
                {"index": index, "text": action, "label": labels[index]}
                for index, action in enumerate(actions)
            ],
            "responses": [],
            "can_undo": model["can_undo"],
            "hint": model["hint"],
            "deadline_ms": max(0, int((entry["deadline"] - self._clock()) * 1000)),
            "view": entry.get("view"),
        })

    def emit(self, seat, payload):
        """向该座位已绑定的连接发一帧；返回是否送达（失败不抛，隔离在连接层）。"""
        with self._cond:
            sink = self._sinks.get(seat)
        if sink is None:
            return False
        try:
            sink(payload)
            return True
        except Exception:
            return False

    # ---- 会话线程：等上行 -----------------------------------------
    def wait_choice(self, seat, window_id, options, deadline, view=None):
        """阻塞等该座位对 `window_id` 的 `choose`；到点抛 `TimeoutError`。

        `options` 帧同时带该座位的 `view`（首帧即可渲染；后续每次提交由会话线程推 `view`）。
        """
        window = int(window_id)
        entry = {"window": window, "options": list(options), "action": None,
                 "deadline": deadline, "view": view}
        with self._cond:
            if self._closed:
                raise TimeoutError("session aborted")
            self._pending[seat] = entry
        self._emit_options(seat, entry)
        hint_at = deadline - (HUMAN_TIMEOUT_S - HUMAN_HINT_S)
        try:
            with self._cond:
                while entry["action"] is None:
                    now = self._clock()
                    if self._closed:
                        raise TimeoutError("session aborted")
                    if now >= deadline:
                        raise TimeoutError("human timeout after %ds" % HUMAN_TIMEOUT_S)
                    if hint_at is not None and now >= hint_at:
                        hint_at = None
                        self.hints_sent += 1
                        self.emit(seat, {"type": "hint", "window": window, "seat": seat,
                                         "remaining_ms": int((deadline - now) * 1000)})
                    wait_s = max(0.01, deadline - now)
                    if hint_at is not None:
                        wait_s = min(wait_s, max(0.01, hint_at - now))
                    self._cond.wait(min(wait_s, 0.5))
                return entry["action"]
        finally:
            with self._cond:
                if self._pending.get(seat) is entry:
                    self._pending.pop(seat, None)

    # ---- WS 线程：投递 -------------------------------------------
    def deliver(self, seat, window, action):
        """把上行动作交给等待中的会话线程；窗口不匹配/未在等待 → False（STALE_WINDOW）。"""
        if not action:
            return False
        with self._cond:
            entry = self._pending.get(seat)
            if entry is None or entry["action"] is not None:
                return False
            if window is not None and int(window) != int(entry["window"]):
                return False
            entry["action"] = action
            self._cond.notify_all()
            return True

    def pending_for(self, seat):
        with self._cond:
            entry = self._pending.get(seat)
            if entry is None:
                return None
            return {"window": entry["window"], "options": list(entry["options"])}
