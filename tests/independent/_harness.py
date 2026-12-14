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


def _short_rows(rows):
    """把 `VERDICT ID title | detail` 压成 `VERDICT ID | detail(≤200)`，控制回显体积。"""
    short = []
    for line in rows:
        verdict, rest = line.split(" ", 1)
        if " | " in rest:
            head, detail = rest.split(" | ", 1)
        else:
            head, detail = rest, ""
        cid = head.split(" ", 1)[0]
        short.append("%s %s | %s" % (verdict, cid, detail[:200]))
    return short


def _dump_results(suite, rows):
    """把逐条用例结论写进 `RIMJ_RESULT_DIR`（门禁日志会截断，TMP 文件由 pwsh 末尾回显）。"""
    import os

    target_dir = os.environ.get("RIMJ_RESULT_DIR")
    if not target_dir:
        return
    try:
        os.makedirs(target_dir, exist_ok=True)
    except OSError:
        pass
    try:
        with open(os.path.join(target_dir, "%s.txt" % (suite,)), "w", encoding="utf-8") as handle:
            handle.write("[%s]\n" % (suite,))
            for line in rows:
                handle.write(line + "\n")
    except OSError as error:  # 证据落盘失败不影响用例结论
        print("[%s] WARN cannot dump results: %r" % (suite, error), file=sys.stderr)


def run_all(suite):
    started = __import__("time").time()
    failed = []
    rows = []
    for cid, title, fn in CASES:
        try:
            detail = fn()
        except AssertionError as error:
            failed.append(cid)
            rows.append("FAIL %s %s | %s" % (cid, title, error))
            print("FAIL %s %s | %s" % (cid, title, error), flush=True)
            print("[%s] FAIL %s" % (cid, error), file=sys.stderr, flush=True)
        except Exception as error:  # 环境/接口异常同样记为该用例失败，不中断其余用例
            failed.append(cid)
            rows.append("ERROR %s %s | %r" % (cid, title, error))
            print("ERROR %s %s | %r" % (cid, title, error), flush=True)
            print("[%s] ERROR %r\n%s" % (cid, error, traceback.format_exc(limit=4)),
                  file=sys.stderr, flush=True)
        else:
            rows.append("PASS %s %s | %s" % (cid, title, detail or ""))
            print("PASS %s %s | %s" % (cid, title, detail or ""), flush=True)
            print("[%s] PASS %s" % (cid, detail or ""), file=sys.stderr, flush=True)

    total = len(CASES)
    passed = total - len(failed)
    elapsed = __import__("time").time() - started
    # 紧凑 rollup：即使日志被截断，最后一行也能看出本套件每条用例的结论。
    print("[%s] rollup %s" % (suite, " ".join(
        "%s=%s" % (cid, "FAIL" if cid in failed else "PASS") for cid, _title, _fn in CASES)),
        file=sys.stderr, flush=True)
    print("[%s] %d/%d cases passed elapsed=%.1fs" % (suite, passed, total, elapsed),
          file=sys.stderr, flush=True)
    # 落盘的是「短行」版本（去掉长标题、明细截断），保证末尾一次性回显不超过截断上限。
    _dump_results(suite, _short_rows(rows))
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
