"""职责级单源门禁：R1~R7 静态断言（F-109 / design-p2 §12.5）。

独立可执行：任一违例即打印 `FAIL <RULE>` 并以退出码 1 结束（不许 WARN 通过）。
由 `scripts/test.ps1 -Suite static` 调用，因而绑定到门禁槽 `lint`。

规则摘要：
  R1  REQ-105 六项符号的定义只允许出现在 `engine-bridge/src/invariants.rs`，`src/rimj/**` 零出现
  R2  `recheck_*` 独立命名空间；`recheck.py` 出现 I6 / check_all / InvariantReport 即 FAIL
  R3  R1 的 Rust 侧投影，单独报告便于对齐 DTC-005
  R4  `recheck.py` 的 import 白名单
  R5  `recheck.py` 读取字段集合 == 6 个公开聚合量
  R6  `recheck.py` 不写状态、不做裁决（禁用串）
  R7  `src/rimj/**` 零第三方依赖 + 依赖方向（view/server 不得依赖 bridge/session）

符号匹配一律按**标识符边界**（`\bsym\b`），不是朴素子串：`recheck_all` 是独立标识符，
不构成对 `check_all` 的泄漏（否则 R2 与「必须存在 recheck_all」的 R4 自相矛盾）。
"""

import ast
import os
import re
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RIMJ_ROOT = os.path.join(REPO_ROOT, "src", "rimj")
BRIDGE_SRC = os.path.join(REPO_ROOT, "engine-bridge", "src")
RECHECK_PY = os.path.join(RIMJ_ROOT, "invariants", "recheck.py")
TESTS_ROOT = os.path.join(REPO_ROOT, "tests")

REQ105_SYMBOLS = {
    "INVARIANTS_I1_I6",
    "check_all",
    "InvariantReport",
    "InvariantFailure",
    "CheckTiming",
    "INVARIANT_SOURCE",
}

RECHECK_ALLOWED_NAMES = {
    "RECHECK_ITEMS",
    "RECHECK_MODE",
    "recheck_all",
    "recheck_i1",
    "recheck_i2",
    "recheck_i3",
    "recheck_i4",
    "recheck_i5",
    "RecheckReport",
}

RECHECK_REQUIRED_NAMES = (
    "RECHECK_ITEMS",
    "RECHECK_MODE",
    "RecheckReport",
    "recheck_all",
    "recheck_i1",
    "recheck_i2",
    "recheck_i3",
    "recheck_i4",
    "recheck_i5",
)

RECHECK_ALLOWED_IMPORTS = {
    "rimj.contracts.view_schema",
    "rimj.contracts.errors",
    "json",
    "hashlib",
    "logging",
    "dataclasses",
    "typing",
    "collections",
    "math",
    "time",
}

ALLOWED_VIEW_FIELDS = {
    "scores",
    "wall_remaining",
    "concealed_count",
    "melds_public",
    "discards",
    "phase",
}

FORBIDDEN_IN_RECHECK = ("I6", "check_all", "InvariantReport")
FORBIDDEN_WRITE_TOKENS = ("open(", "write(", "os.", "subprocess", "socket")

THIRD_PARTY = {"fastapi", "uvicorn", "websockets", "pydantic", "anyio"}

failures = []


def fail(rule, message):
    failures.append(rule)
    print("FAIL %s: %s" % (rule, message))


def ok(rule, message):
    print("PASS %s: %s" % (rule, message))


def mentions(text, token):
    """标识符边界匹配：`recheck_all` 不算提到 `check_all`。"""
    return re.search(r"\b%s\b" % re.escape(token), text) is not None


def read_text(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def python_files(root):
    for base, _dirs, names in os.walk(root):
        for name in sorted(names):
            if name.endswith(".py"):
                yield os.path.join(base, name)


def rust_files(root):
    for base, _dirs, names in os.walk(root):
        for name in sorted(names):
            if name.endswith(".rs"):
                yield os.path.join(base, name)


def module_imports(tree):
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                found.add(node.module)
            if node.level:
                found.add("." * node.level)
    return found


def subscript_keys(tree):
    keys = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript):
            slice_node = node.slice
            if isinstance(slice_node, ast.Constant) and isinstance(slice_node.value, str):
                keys.add(slice_node.value)
    return keys


def defs_in_rust(path):
    text = read_text(path)
    found = set()
    for symbol in REQ105_SYMBOLS:
        for kind in ("fn", "struct", "const", "enum"):
            if ("pub %s %s" % (kind, symbol)) in text:
                found.add(symbol)
                break
    return found


def rust_definition_sources():
    return {
        os.path.relpath(path, BRIDGE_SRC): defs_in_rust(path)
        for path in rust_files(BRIDGE_SRC)
        if defs_in_rust(path)
    }


def rule_syntax():
    """所有 Python 源码必须可解析（不写任何字节码；仓库只读）。"""
    problems = []
    for root in (RIMJ_ROOT, TESTS_ROOT):
        for path in python_files(root):
            try:
                ast.parse(read_text(path))
            except SyntaxError as error:
                problems.append("%s: %s" % (os.path.relpath(path, REPO_ROOT), error))
    if problems:
        fail("SYNTAX", "; ".join(problems))
    else:
        ok("SYNTAX", "all rimj/ and tests/ sources parse")


def rule_r1():
    definition_sources = rust_definition_sources()
    problems = []

    if set(definition_sources) != {"invariants.rs"}:
        problems.append(
            "definition sources=%r (expected exactly {'invariants.rs'})"
            % (sorted(definition_sources),)
        )
    declared = definition_sources.get("invariants.rs", set())
    if declared != REQ105_SYMBOLS:
        problems.append(
            "invariants.rs defines %r, expected %r" % (sorted(declared), sorted(REQ105_SYMBOLS))
        )

    for path in python_files(RIMJ_ROOT):
        text = read_text(path)
        for symbol in REQ105_SYMBOLS:
            if mentions(text, symbol):
                problems.append(
                    "%s leaks REQ-105 symbol %r" % (os.path.relpath(path, REPO_ROOT), symbol)
                )

    if problems:
        fail("R1", "; ".join(problems))
    else:
        ok("R1", "REQ-105 symbols defined only in engine-bridge/src/invariants.rs")


def rule_r2():
    text = read_text(RECHECK_PY)
    tree = ast.parse(text)
    problems = []

    defined = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            defined.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    defined.add(target.id)

    extra = defined - RECHECK_ALLOWED_NAMES
    if extra:
        problems.append("namespace leaks %r" % (sorted(extra),))
    for required in RECHECK_REQUIRED_NAMES:
        if required not in defined:
            problems.append("missing required %r" % (required,))

    for token in FORBIDDEN_IN_RECHECK:
        if mentions(text, token):
            problems.append("forbidden symbol %r present" % (token,))

    if problems:
        fail("R2", "; ".join(problems))
    else:
        ok("R2", "recheck.py namespace is closed and free of Rust-side symbols")


def rule_r3():
    sources = set(rust_definition_sources())
    if sources == {"invariants.rs"}:
        ok("R3", "single source = engine-bridge/src/invariants.rs")
    else:
        fail("R3", "definition sources=%r" % (sorted(sources),))


def rule_r4():
    tree = ast.parse(read_text(RECHECK_PY))
    imports = module_imports(tree)
    problems = []

    extra = imports - RECHECK_ALLOWED_IMPORTS
    if extra:
        problems.append("imports outside whitelist: %r" % (sorted(extra),))
    for module in imports:
        if module.startswith(("rimj.bridge", "rimj.session", "rimj.server", "rimj.records")):
            problems.append("recheck.py must not import %r" % (module,))

    if problems:
        fail("R4", "; ".join(problems))
    else:
        ok("R4", "recheck.py imports within whitelist")


def rule_r5():
    tree = ast.parse(read_text(RECHECK_PY))
    keys = subscript_keys(tree)
    extra = keys - ALLOWED_VIEW_FIELDS
    missing = ALLOWED_VIEW_FIELDS - keys
    problems = []
    if extra:
        problems.append("reads non-whitelisted fields %r" % (sorted(extra),))
    if missing:
        problems.append("never reads %r" % (sorted(missing),))
    if problems:
        fail("R5", "; ".join(problems))
    else:
        ok("R5", "recheck.py reads exactly the 6 public aggregates")


def rule_r6():
    text = read_text(RECHECK_PY)
    hits = [token for token in FORBIDDEN_WRITE_TOKENS if token in text]
    if hits:
        fail("R6", "forbidden tokens in recheck.py: %r" % (hits,))
    else:
        ok("R6", "recheck.py performs no writes and no side effects")


def rule_r7():
    problems = []
    stdlib = set(sys.stdlib_module_names)
    for path in python_files(RIMJ_ROOT):
        rel = os.path.relpath(path, REPO_ROOT)
        tree = ast.parse(read_text(path))
        imports = module_imports(tree)
        for module in imports:
            if module.startswith("."):
                continue
            root = module.split(".")[0]
            if root in THIRD_PARTY:
                problems.append("%s imports third-party %r" % (rel, module))
                continue
            if root == "rimj":
                continue
            if root not in stdlib:
                problems.append("%s imports non-stdlib %r" % (rel, module))

        rel_parts = rel.replace("\\", "/")
        if "/rimj/view/" in rel_parts or "/rimj/server/" in rel_parts:
            for module in imports:
                if module.startswith(("rimj.bridge", "rimj.session")):
                    problems.append("%s reverse-depends on %r" % (rel, module))

    if problems:
        fail("R7", "; ".join(problems))
    else:
        ok("R7", "rimj imports are stdlib-only and dependency direction holds")


def main():
    missing_paths = [p for p in (RIMJ_ROOT, BRIDGE_SRC, RECHECK_PY) if not os.path.exists(p)]
    if missing_paths:
        print("FAIL PRE: missing %r" % (missing_paths,))
        return 1

    rule_syntax()
    rule_r1()
    rule_r2()
    rule_r3()
    rule_r4()
    rule_r5()
    rule_r6()
    rule_r7()

    if failures:
        print("RESULT: FAIL (%d rule(s): %s)" % (len(failures), ",".join(sorted(set(failures)))))
        return 1
    print("RESULT: OK (R1~R7 all green)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
