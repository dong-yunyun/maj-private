"""U3 界面信息边界：复盘视角只读 + 链状态如实（REQ-703）。"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "src"))
sys.path.insert(0, HERE)

from _fixture import sample_view  # noqa: E402
from rimj.view import spectator  # noqa: E402


def main():
    replay = spectator.replay(sample_view(), chain_ok=True)
    assert replay["mode"] == "replay" and replay["read_only"] is True
    assert replay["chain_ok"] is True
    # 链对账失败时必须如实回显 False（不许写死 True）。
    broken = spectator.replay(sample_view(), chain_ok=False)
    assert broken["chain_ok"] is False, "chain_ok 不得硬编码"
    assert "只读" in replay["banner"]
    return 0


if __name__ == "__main__":
    sys.exit(main())
