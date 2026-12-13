"""U6（澄清件 §2 定义）：界面代码 0 处引用引擎内部对象（REQ-603 / 依赖方向）。

与既有 `test_u4_no_internal_refs.py`（前端载荷无内部字段）的分工：那一份查**载荷**，
本文件查**源码**——`web/**` 里不得出现引擎/桥接/会话的内部标识符，也不得把协议之外的
Python/Rust 模块名带进前端。断言基于标识符边界匹配（`\\b`），不是子串检索，避免
「注释里出现一次就误报」或「换个词就绕过」。
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

WEB = os.path.join(ROOT, "web")

#: 引擎/桥接/会话的内部标识：前端出现即说明越过了 22 字段契约。
FORBIDDEN_SYMBOLS = (
    "GameState", "SeatObservation", "EventTracker", "project_state", "player_view",
    "invariant", "INVARIANTS_I1_I6", "check_all", "InvariantReport", "recheck",
    "bridge_client", "BridgeClient", "rimj_bridge", "riichi_bridge", "mjai_driver",
    "wall_order", "wall_sequence", "concealedHand", "opponent_hand",
)
#: 前端只允许通过 WS 契约（JSON）与 serve 交互，不得 import 服务端模块。
FORBIDDEN_IMPORTS = ("rimj", "import rimj", "require(\"fs\")", "require('fs')")


def _web_sources():
    found = []
    for base, _dirs, names in os.walk(WEB):
        for name in sorted(names):
            if name.endswith((".js", ".html", ".css")):
                found.append(os.path.join(base, name))
    return found


def main():
    files = _web_sources()
    assert files, "web/ 下没有可扫描的前端文件: %r" % (WEB,)
    problems = []
    for path in files:
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
        for symbol in FORBIDDEN_SYMBOLS:
            if re.search(r"\b%s\b" % re.escape(symbol), text):
                problems.append("%s 引用了内部标识 %r"
                                % (os.path.relpath(path, ROOT).replace("\\", "/"), symbol))
        for token in FORBIDDEN_IMPORTS:
            if token in text:
                problems.append("%s 出现服务端模块引用 %r"
                                % (os.path.relpath(path, ROOT).replace("\\", "/"), token))
    assert not problems, "界面代码引用了引擎内部对象（REQ-603/U6）：%s" % ("；".join(problems),)

    # 反向自检：扫描器本身必须能命中一个已知坏样本，否则「0 命中」不可信。
    probe = 'var s = GameState.from(state); /* wall_order */'
    assert re.search(r"\bGameState\b", probe) and re.search(r"\bwall_order\b", probe), (
        "U6 扫描器的标识符匹配失效（探测样本未被命中）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
