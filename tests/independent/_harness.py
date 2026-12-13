"""测试角色独立补盲用例的公共骨架（REQ-20261214-001 / test_design）。

设计约束（与既有资产的差异）：
  * **一条用例失败不遮蔽后续用例**：本目录把每条用例登记成独立函数，逐条跑、逐条留证，
    便于一次执行就收集到全部缺陷（既有 `tests/server_checks.py` 等采用「首个失败即停」）。
  * **真值一律写 stderr**：`req_verify` 的 stdout 过长时只保留尾部，stderr 段完整保留
    （AGENTS.md §3.1）。每行形如 `[TC-0xx] PASS|FAIL <真值>`。
  * 用例 ID 与 `test-plan.md` §4 的 TC 编号一一对应，报告阶段可按 ID 回填证据。
"""

import sys
import traceback

CASES = []


def case(cid, title):
    """登记一条用例；函数返回「真值摘要」字符串即为 PASS。"""

    def register(fn):
        CASES.append((cid, title, fn))
        return fn

    return register


def run_all(suite):
    failed = []
    for cid, title, fn in CASES:
        try:
            detail = fn()
        except AssertionError as error:
            failed.append(cid)
            print("FAIL %s %s | %s" % (cid, title, error), flush=True)
            print("[%s] FAIL %s" % (cid, error), file=sys.stderr, flush=True)
        except Exception as error:  # 环境/接口异常同样记为该用例失败，不中断其余用例
            failed.append(cid)
            print("ERROR %s %s | %r" % (cid, title, error), flush=True)
            print("[%s] ERROR %r\n%s" % (cid, error, traceback.format_exc(limit=4)),
                  file=sys.stderr, flush=True)
        else:
            print("PASS %s %s | %s" % (cid, title, detail or ""), flush=True)
            print("[%s] PASS %s" % (cid, detail or ""), file=sys.stderr, flush=True)

    total = len(CASES)
    passed = total - len(failed)
    print("[%s] %d/%d cases passed" % (suite, passed, total), file=sys.stderr, flush=True)
    if failed:
        print("[%s] FAILED %d case(s): %s" % (suite, len(failed), ",".join(failed)), flush=True)
        print("[%s] RESULT: FAIL" % (suite,), flush=True)
        return 1
    print("[%s] RESULT: PASS" % (suite,), flush=True)
    return 0


def env_path(name, hint):
    """取环境变量指定的目录；缺失即失败（目录由 `scripts/test.ps1` 预建）。"""
    import os

    value = os.environ.get(name)
    assert value, "%s 未设置（%s）" % (name, hint)
    return value


def repo_root():
    import os

    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def src_root():
    return __import__("os").path.join(repo_root(), "src")


def describe(view):
    """视图摘要（只报键数与关键字段，不打印手牌内容以遵守日志白名单）。"""
    if not isinstance(view, dict):
        return repr(view)[:80]
    keys = sorted(view)
    hand = view.get("hand")
    return "keys=%d hand=%s phase=%r wall_remaining=%r" % (
        len(keys),
        len(hand) if isinstance(hand, list) else type(hand).__name__,
        view.get("phase"),
        view.get("wall_remaining"),
    )
