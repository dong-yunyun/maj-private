"""单线程最小堆定时器（F-055 / IF-P21~P22 / ESC-002）。

口径（不得放宽）：
  * 真人 300s、270s 提示；机器 3s；
  * **断线不单独计时**：重连沿用原 deadline，按已耗时扣减，**不重置**；
  * 到点由调用方执行「自动摸切/PASS」，会话不中断；
  * **不做座位接管**（无代打、无 AI 顶替真人）。
"""

import heapq
import time

HUMAN_TIMEOUT_MS = 300_000
HUMAN_WARN_MS = 270_000
BOT_TIMEOUT_MS = 3_000


class TimerHandle:
    __slots__ = ("id", "seat", "kind", "deadline", "cancelled")

    def __init__(self, handle_id, seat, kind, deadline):
        self.id = handle_id
        self.seat = seat
        self.kind = kind
        self.deadline = deadline
        self.cancelled = False

    def __repr__(self):
        return "TimerHandle(id=%d, seat=%r, kind=%r)" % (self.id, self.seat, self.kind)


class Timers:
    """最小堆定时器。`now` 可注入，便于确定性测试。"""

    def __init__(self, clock=None):
        self._heap = []
        self._handles = {}
        self._armed_at = {}
        self._next_id = 1
        self._clock = clock or time.monotonic

    def arm(self, seat, delay_ms, kind="timeout"):
        now = self._clock()
        handle = TimerHandle(self._next_id, seat, kind, now + delay_ms / 1000.0)
        self._next_id += 1
        self._handles[handle.id] = handle
        self._armed_at[handle.id] = now
        heapq.heappush(self._heap, (handle.deadline, handle.id))
        return handle

    def arm_for_seat(self, seat, is_human, kind="timeout"):
        delay = HUMAN_TIMEOUT_MS if is_human else BOT_TIMEOUT_MS
        return self.arm(seat, delay, kind)

    def cancel(self, handle):
        """作废定时器（只作废，**不承担**「已耗时」语义；用 `elapsed_ms` 取已耗时）。"""
        if handle is None:
            return 0
        handle.cancelled = True
        self._handles.pop(handle.id, None)
        return handle.id

    def elapsed_ms(self, handle):
        """自 arm 起的已耗时 ms（跨「作废」仍可读；断线重连按此扣减，不重置）。"""
        if handle is None:
            return 0
        armed = self._armed_at.get(handle.id)
        if armed is None:
            return 0
        return max(0, int((self._clock() - armed) * 1000))

    def reconnect_remaining_ms(self, handle):
        """断线重连口径（ESC-002）：沿用原 deadline，按已耗时扣减、**不重置**。

        与 `cancel()` 是两个不同操作：本方法只读「还剩多少」，`cancel()` 是「计时作废」；
        两者不得混用（`cancel()` 之后 `remaining_ms` 归 0，但 `elapsed_ms` 仍可读）。
        """
        return self.remaining_ms(handle)

    def remaining_ms(self, handle):
        if handle is None or handle.cancelled:
            return 0
        return max(0, int((handle.deadline - self._clock()) * 1000))

    def due(self):
        """弹出所有已到点的定时器（跳过已撤销的）。"""
        fired = []
        now = self._clock()
        while self._heap and self._heap[0][0] <= now:
            deadline, handle_id = heapq.heappop(self._heap)
            handle = self._handles.pop(handle_id, None)
            if handle is None or handle.cancelled:
                continue
            fired.append(handle)
        return fired

    def pending(self):
        return [handle for handle in self._handles.values() if not handle.cancelled]
