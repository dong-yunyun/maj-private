"""U4（澄清件 §2 定义）：复盘跳转到第 n 步后视图与该局确定性重放结果**逐字段一致**（REQ-703）。

离线可判的部分 + 需要引擎的部分分开写，避免「用恒真断言冒充覆盖」：

* **本文件（lint 槽，无引擎进程）**：对 `GET /replay/<seed>?step=n` 的响应结构做 AST 级断言——
  step 分支必须返回 `view`（第 n 步的 `PlayerViewV1`）。当前实现只返回 `event`（引擎记录行原文），
  因此本断言会失败，指向「逐字段比较没有可观察对象」这一实质缺口（与 functional 的 TC-041 同源）。
* **逐字段比较本身**：在 `tests/independent/replay_http_checks.py::TC-060` 里做（需要桥接进程，
  属 functional 槽）：对首/中/末三个跳转点，把 `bridge.replay(events, n).view` 与
  `GET ?step=n` 的 `view` 逐字段比对（hand/discards/melds/scores/dora_indicators 及 22 字段集合）。

为什么用 AST 而不是字符串检索：字符串 `"view"` 在注释、变量名里都会出现，检索式断言不可证伪；
AST 断言的是「step 分支的响应字典里真有 `view` 这个键」。
"""

import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))

ROUTER = os.path.join(ROOT, "src", "rimj", "server", "router.py")


def _dict_keys(tree):
    """收集 `If` 节点（条件里提到 step_values）内部所有 dict 字面量的键集合。"""
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.If):
            continue
        test_src = ast.dump(node.test)
        if "step_values" not in test_src:
            continue
        for child in ast.walk(node):
            if isinstance(child, ast.Dict):
                keys = set()
                for key in child.keys:
                    if isinstance(key, ast.Constant) and isinstance(key.value, str):
                        keys.add(key.value)
                if keys:
                    found.append(keys)
    return found


def main():
    with open(ROUTER, "r", encoding="utf-8") as handle:
        tree = ast.parse(handle.read())
    branches = _dict_keys(tree)
    assert branches, "router.py 里找不到 ?step=n 分支的响应字典（结构已变，需更新本用例）"

    has_view = [sorted(keys) for keys in branches if "view" in keys]
    assert has_view, (
        "复盘 ?step=n 的响应字典里没有 `view` 键（实际分支=%r）：U4「逐字段一致」在接口上"
        "没有可观察对象，界面只能拿到事件行原文" % (branches,))

    # 有 view 还不够：步号与总步数必须与它同帧返回（否则界面无法校验「第 n 步 / 共 N 步」）。
    for keys in branches:
        if "view" in keys:
            assert {"n", "N"} <= keys, (
                "返回 view 的分支缺 n/N（无法标注第 n 步/共 N 步）: %r" % (sorted(keys),))
    return 0


if __name__ == "__main__":
    sys.exit(main())
