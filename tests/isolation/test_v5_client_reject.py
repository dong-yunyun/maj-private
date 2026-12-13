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

    assert "function rejectSchema(version)" in text
    body = text.split("function rejectSchema(version)", 1)[1].split("function dispatch", 1)[0]
    assert "SESSION.socket.close()" in body, "rejectSchema 必须关闭连接（拒绝继续解析）"
    assert "buildActions" not in body, "rejectSchema 不得渲染动作（拒绝解析且不渲染）"
    assert "RimjBoard.renderView" not in body, "rejectSchema 不得渲染牌桌"
    return 0


if __name__ == "__main__":
    sys.exit(main())
