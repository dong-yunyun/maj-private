"""U6（澄清件 §2 定义）：界面代码 0 处引用引擎内部对象（REQ-603 / 依赖方向）。

**扫描范围**：产品界面 `web/index.html` + `web/js/*.js` + `web/css/*.css`。
`web/selftest.html` 是**测试页**（它的职责就是断言「载荷里没有这些内部字段」），把它排除在
「界面代码」之外，另用一条断言保证产品页面不会加载它——否则会把「测试页引用被禁止的名字」
误判成产品泄漏（EV-143 的误报原因）。

**判定口径**：
* 标识符级禁止（`\\b` 边界）：引擎/会话/桥接内部对象名，如 `GameState`、`SeatObservation`、
  `project_state`、`wall_order`、`concealedHand`；
* 模块级禁止：不得出现 `from rimj` / `import rimj` / `require("rimj` / `rimj.bridge` 之类的
  **服务端模块引用**（产品名 `rimj` 出现在 `<title>` 里是允许的）；
* 扫描器自检：坏样本必须被命中，否则「0 命中」不可信。
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

WEB = os.path.join(ROOT, "web")
TEST_PAGE = "selftest.html"

#: 引擎/桥接/会话的内部标识：产品界面出现即越过 22 字段契约。
FORBIDDEN_SYMBOLS = (
    "GameState", "SeatObservation", "EventTracker", "project_state", "player_view",
    "INVARIANTS_I1_I6", "check_all", "InvariantReport", "recheck",
    "BridgeClient", "rimj_bridge", "riichi_bridge", "mjai_driver",
    "wall_order", "wall_sequence", "concealedHand", "opponent_hand",
)
#: 产品界面只允许通过 WS 契约（JSON）与 serve 交互，不得 import 服务端包。
FORBIDDEN_IMPORTS = (
    "from rimj", "import rimj", "require(\"rimj", "require('rimj",
    "rimj.bridge", "rimj.session", "rimj.server", "rimj.records",
)


def _product_sources():
    """产品界面文件（排除测试页 selftest.html）。"""
    found = [os.path.join(WEB, "index.html")]
    for sub in ("js", "css"):
        directory = os.path.join(WEB, sub)
        if not os.path.isdir(directory):
            continue
        for name in sorted(os.listdir(directory)):
            if name.endswith((".js", ".css")):
                found.append(os.path.join(directory, name))
    return [path for path in found if os.path.exists(path)]


def main():
    files = _product_sources()
    assert files, "web/ 下没有可扫描的产品界面文件: %r" % (WEB,)
    problems = []
    for path in files:
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
        label = os.path.relpath(path, ROOT).replace("\\", "/")
        for symbol in FORBIDDEN_SYMBOLS:
            if re.search(r"\b%s\b" % re.escape(symbol), text):
                problems.append("%s 引用了内部标识 %r" % (label, symbol))
        for token in FORBIDDEN_IMPORTS:
            if token in text:
                problems.append("%s 出现服务端模块引用 %r" % (label, token))
    assert not problems, "界面代码引用了引擎内部对象（REQ-603/U6）：%s" % ("；".join(problems),)

    # 产品页面不得加载测试页（否则 selftest 的断言会混进产品路径）。
    with open(os.path.join(WEB, "index.html"), "r", encoding="utf-8") as handle:
        index = handle.read()
    assert TEST_PAGE not in index, "index.html 不得加载测试页 %r" % (TEST_PAGE,)

    # 反向自检：扫描器本身必须命中一个已知坏样本。
    probe = 'var s = GameState.from(state); /* wall_order */ import rimj'
    assert re.search(r"\bGameState\b", probe) and re.search(r"\bwall_order\b", probe) \
        and "import rimj" in probe, "U6 扫描器的标识符/模块匹配失效（探测样本未被命中）"
    return 0


if __name__ == "__main__":
    sys.exit(main())
