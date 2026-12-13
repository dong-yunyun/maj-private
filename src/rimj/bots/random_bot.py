"""随机机器座位（F-066 / FP-021）。

只从**合法选择集**里均匀随机取，绝不自行构造动作（合法性由引擎裁决）。
"""

import random


class RandomBot:
    def __init__(self, seed):
        self._rng = random.Random(seed)

    def choose(self, options, deadline_ms=3000):
        if not options:
            return "pass"
        return self._rng.choice(list(options))
