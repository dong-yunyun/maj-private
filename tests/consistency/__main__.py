"""REQ-804 一致性用例独立运行入口（F-133）。

用法（不依赖 HTTP/WS 服务端，只拉起引擎桥接进程）：
    python -m tests.consistency --cases data/cases
退出码 0 = 全部用例通过；非 0 = 有用例失败或桥接不可用。
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
for path in (os.path.join(REPO_ROOT, "src"), os.path.dirname(HERE)):
    if path not in sys.path:
        sys.path.insert(0, path)

from rimj.config import default_bridge_bin  # noqa: E402
from tests.consistency import cases as case_lib  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description="REQ-804 一致性用例独立运行")
    parser.add_argument("--cases", default=os.path.join(REPO_ROOT, "data", "cases"),
                        help="用例目录（默认 data/cases）")
    parser.add_argument("--bridge", default=default_bridge_bin(),
                        help="桥接可执行文件（默认 env RIMJ_BRIDGE_BIN / TMP 构建产物）")
    args = parser.parse_args(argv)

    if not os.path.exists(args.bridge):
        print("[consistency] FAIL: bridge binary not found: %s" % (args.bridge,),
              file=sys.stderr)
        return 2
    try:
        passed, total, details = case_lib.run_all(args.cases, args.bridge)
    except AssertionError as error:
        print("[consistency] FAIL: %s" % (error,), file=sys.stderr)
        return 1
    for line in details:
        print("[consistency] %s" % (line,))
    print("[consistency] passed=%d total=%d" % (passed, total), file=sys.stderr)
    if passed != total or total == 0:
        print("[consistency] RESULT: FAIL")
        return 1
    print("[consistency] RESULT: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
