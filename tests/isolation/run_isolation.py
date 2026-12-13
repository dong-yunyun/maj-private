"""隔离测试聚合运行器（design-p2 §9 的 V1~V5 / U1~U6 可执行断言）。

每个 `test_*.py` 自带 `main()`，全部用**真断言**（无 `assert True`、无只打印）。
任一失败 → 退出码 1（由 `scripts/test.ps1 -Suite static` 带入 `lint` 槽）。
"""

import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, HERE)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    files = sorted(
        name for name in os.listdir(HERE)
        if name.startswith("test_") and name.endswith(".py")
    )
    if len(files) < 13:
        print("FAIL: isolation test files = %d (< 13)" % (len(files),))
        return 1
    failures = []
    for name in files:
        try:
            module = load(name[:-3], os.path.join(HERE, name))
            result = module.main() if hasattr(module, "main") else 0
        except Exception as error:  # 单文件失败不影响其余文件继续跑
            failures.append(name)
            print("FAIL %s: %r" % (name, error))
            continue
        if result not in (0, None):
            failures.append(name)
            print("FAIL %s: main() -> %r" % (name, result))
            continue
        print("PASS %s" % name)
    if failures:
        print("RESULT: FAIL (%d isolation test(s): %s)"
              % (len(failures), ",".join(failures)))
        return 1
    print("RESULT: OK (%d isolation tests)" % (len(files),))
    return 0


if __name__ == "__main__":
    sys.exit(main())
