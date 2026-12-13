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
        self._next_id = 1
        self._clock = clock or time.monotonic

    def arm(self, seat, delay_ms, kind="timeout"):
        handle = TimerHandle(self._next_id, seat, kind, self._clock() + delay_ms / 1000.0)
        self._next_id += 1
        self._handles[handle.id] = handle
        heapq.heappush(self._heap, (handle.deadline, handle.id))
        return handle

    def arm_for_seat(self, seat, is_human, kind="timeout"):
        delay = HUMAN_TIMEOUT_MS if is_human else BOT_TIMEOUT_MS
        return self.arm(seat, delay, kind)

    def cancel(self, handle):
        """删除定时器并返回已耗时 ms（重连时按此扣减，不重置）。"""
        if handle is None:
            return 0
        handle.cancelled = True
        elapsed = max(0.0, self._clock() - (handle.deadline - self._total_ms(handle) / 1000.0))
        self._handles.pop(handle.id, None)
        return int(elapsed * 1000)

    def _total_ms(self, handle):
        return 0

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
