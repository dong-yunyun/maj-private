"""V5 前端：`schema_version` 不符时客户端拒绝解析（REQ-603 / REQ-604）。

**环境限制与替代方案**：本会话没有可用 shell/浏览器，无法在真实 JS 运行时里驱动 `dispatch`。
因此用**源码级可执行断言**（任一分支被删、常量漂移、或拒绝分支里偷偷渲染，测试立即失败）：

1. 协议常量两侧同源：JS `SESSION.schemaVersion` == Python `view_schema.SCHEMA_VERSION`；
2. `dispatch` 存在「`schema_version` 为数字且 ≠ 常量 → `rejectSchema`」分支；
3. `rejectSchema` 关闭连接，且**不调用任何渲染**（`buildActions`/`RimjBoard.renderView`）——
   即「拒绝解析且不渲染」在实现上可核验。
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))

from rimj.contracts.view_schema import SCHEMA_VERSION  # noqa: E402


def function_body(text, signature):
    """按大括号配对取出函数体（F-059：不依赖 `dispatch`/`rejectSchema` 的声明顺序）。

    原先用 `text.split("function rejectSchema(version)",1)[1].split("function dispatch",1)[0]`
    截取：一旦 `dispatch` 声明在 `rejectSchema` **之前**，截取结果为空，`"buildActions" not in body`
    就退化成恒真。这里改为从 `signature` 后的第一个 `{` 起做配对，与声明顺序无关。
    """
    start = text.find(signature)
    assert start >= 0, "actions.js 缺少函数 %r" % (signature,)
    brace = text.find("{", start)
    assert brace >= 0, "函数 %r 缺少函数体" % (signature,)
    depth = 0
    for index in range(brace, len(text)):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                body = text[brace + 1:index]
                assert body.strip(), "函数 %r 的函数体为空" % (signature,)
                return body
    raise AssertionError("函数 %r 的大括号不配对" % (signature,))


def main():
    actions_path = os.path.join(ROOT, "web", "js", "actions.js")
    with open(actions_path, "r", encoding="utf-8") as handle:
        text = handle.read()

    constant = re.search(r"schemaVersion:\s*(\d+)", text)
    assert constant, "actions.js 缺少 schemaVersion 常量"
    assert int(constant.group(1)) == SCHEMA_VERSION, (
        "前端 schemaVersion=%s 与 Python SCHEMA_VERSION=%s 不一致"
        % (constant.group(1), SCHEMA_VERSION))

    assert re.search(
        r"if \(typeof message\.schema_version === \"number\" && "
        r"message\.schema_version !== SESSION\.schemaVersion\)",
        text,
    ), "dispatch 缺少 schema_version 不符的分支"
    assert re.search(r"rejectSchema\(message\.schema_version\)", text), (
        "schema_version 不符时未调用 rejectSchema")

    body = function_body(text, "function rejectSchema(version)")
    # 正向断言：拒绝分支必须给出可见告警并关闭连接（证明取到的是真函数体，不是空串）。
    assert "SESSION.socket.close()" in body, "rejectSchema 必须关闭连接（拒绝继续解析）"
    assert "setBanner" in body, "rejectSchema 必须给出可见告警（不得静默）"
    # 反向断言：拒绝分支不得渲染。
    assert "buildActions" not in body, "rejectSchema 不得渲染动作（拒绝解析且不渲染）"
    assert "RimjBoard.renderView" not in body, "rejectSchema 不得渲染牌桌"

    # 交叉自检：两个函数体必须不同，避免「取到同一个/空的片段」使上面两条恒真。
    dispatch_body = function_body(text, "function dispatch(message)")
    assert dispatch_body != body, "函数体截取失效（dispatch 与 rejectSchema 取了同一片段）"
    assert "buildActions" in dispatch_body, "dispatch 必须负责渲染动作（证明截取到的是真函数体）"
    return 0


if __name__ == "__main__":
    sys.exit(main())
