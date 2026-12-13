"""基准冻结与一致性用例的「资产在位」独立核查（TC-045 / TC-046 / TC-048）。

为什么必须单列：REQ-801/802/804 是**验收必过项**（P0/P1），而它们的可观察判据是
「golden 文件 + 抽样比对 + 可独立运行的一致性用例集」——这三件事都依赖文件在盘。
既有测试资产里没有任何一项断言它们存在，因此这里用最朴素的存在性断言把结论钉住：
缺文件就是缺证据，不能用「设计里有这一节」代替。

（本文件只做静态存在性/形状检查，不执行 golden 复算——复算需要 mahjong 2.3.0 与
脚本本体，脚本缺失时执行没有意义。）
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

from _harness import case, run_all  # noqa: E402


def _exists(*parts):
    return os.path.exists(os.path.join(ROOT, *parts))


def _list(*parts):
    path = os.path.join(ROOT, *parts)
    return sorted(os.listdir(path)) if os.path.isdir(path) else []


@case("TC-045", "REQ-801 golden 生成与冻结资产在位（B02~B14 复算 + 自动回归）")
def tc045():
    missing = []
    if not _exists("scripts", "golden_gen.py"):
        missing.append("scripts/golden_gen.py（设计 F-148：golden 复算入口，缺失则 golden 无法生成）")
    if not _exists("data", "golden"):
        missing.append("data/golden/（golden 输出目录，缺失说明从未生成/冻结过 golden）")
    assert not missing, "REQ-801 缺资产：%s" % ("；".join(missing),)
    golden = _list("data", "golden")
    assert golden, "data/golden/ 为空：没有冻结的 golden 文件"
    return "golden_gen.py 在盘；data/golden=%r" % (golden,)


@case("TC-046", "REQ-802 抽样 ≥200 例双向比对的生成器与用例资产在位")
def tc046():
    missing = []
    if not _exists("engine-bridge", "examples", "sample_compare.rs"):
        missing.append("engine-bridge/examples/sample_compare.rs（设计 F-030：≥200 例生成与逐例输出）")
    if not _exists("data", "cases"):
        missing.append("data/cases/（固定牌山/非法动作用例集目录）")
    assert not missing, "REQ-802 缺资产：%s" % ("；".join(missing),)
    assert _list("engine-bridge", "examples"), "examples 目录为空"
    return "sample_compare 在盘；data/cases=%r" % (_list("data", "cases"),)


@case("TC-048", "REQ-804 一致性用例集可脱离服务端独立运行（`python -m tests.consistency`）")
def tc048():
    missing = []
    if not _exists("tests", "consistency"):
        missing.append("tests/consistency/（设计 F-133/F-134：独立运行入口 + 用例集）")
    if not _exists("engine-bridge", "examples", "case_runner.rs"):
        missing.append("engine-bridge/examples/case_runner.rs（设计 F-028：固定牌山 + 期望错误码的运行器）")
    assert not missing, "REQ-804 缺资产：%s" % ("；".join(missing),)
    return "tests/consistency=%r" % (_list("tests", "consistency"),)


def main():
    print("[independent-artifact] repo_root=%s" % (ROOT,))
    return run_all("independent-artifact")


if __name__ == "__main__":
    sys.exit(main())
