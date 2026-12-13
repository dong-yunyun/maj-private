"""前端接线独立补盲（TC-035 / TC-037 / TC-044）。

本环境没有浏览器，也没有 DOM：按项目既有做法（`tests/isolation/test_v5_client_reject.py`
已登记为「源码级可执行断言」的替代方案），这里断言的是**接线事实**而不是像素：

  * 观战条/时间轴/提示开关的点击处理只在 `RimjSpectator.bind()` 里注册——若全站没有
    任何 `RimjSpectator.bind(...)` 调用点，这些按钮就**没有任何点击行为**（REQ-605/701/704）；
  * 三模式切换在契约上要走上行 `mode` 帧（IF-W10），并在下行 `mode` 帧里同步横幅（IF-W09）——
    前端若既不发送也不处理，三模式在浏览器里就只剩两个静态标签。

每条断言都给出「命中 0 处」的实际检索结果，便于评审复算。
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

from _harness import case, run_all  # noqa: E402

WEB = os.path.join(ROOT, "web")


def _read(*parts):
    with open(os.path.join(WEB, *parts), "r", encoding="utf-8") as handle:
        return handle.read()


def _web_files():
    found = []
    for base, _dirs, files in os.walk(WEB):
        for name in files:
            if name.endswith((".js", ".html")):
                found.append(os.path.join(base, name))
    return found


def _count(pattern):
    """统计 pattern 在 web/** 的出现次数（返回 (次数, 命中文件列表)）。"""
    hits = []
    for path in _web_files():
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
        count = text.count(pattern)
        if count:
            hits.append("%s x%d" % (os.path.relpath(path, ROOT).replace("\\", "/"), count))
    return sum(int(item.split(" x")[-1]) for item in hits), hits


@case("TC-035", "提示区「隐藏提示」开关有可达的点击处理（REQ-605）")
def tc035():
    bind_count, bind_hits = _count("RimjSpectator.bind(")
    toggle_count, toggle_hits = _count("hint-toggle")
    assert toggle_count > 0, "index.html 缺 #hint-toggle 控件"
    assert bind_count > 0, (
        "全站 0 处调用 RimjSpectator.bind(...)：提示开关的 click 处理只在 spectator.js 的 "
        "bind() 内注册，因此浏览器里「隐藏提示」点不动（REQ-605 要求可一键隐藏且不影响出牌）"
        "。命中=%r" % (bind_hits,))
    return "hint-toggle=%r bind_calls=%r" % (toggle_hits, bind_hits)


@case("TC-037", "三模式切换在浏览器端可达：绑定 + 上行 mode + 下行 mode（REQ-701）")
def tc037():
    bind_count, bind_hits = _count("RimjSpectator.bind(")
    up_count, up_hits = _count('"mode"')
    down_count, down_hits = _count('=== "mode"')
    missing = []
    if bind_count == 0:
        missing.append("三个模式按钮的 click 处理未绑定（RimjSpectator.bind 调用点 0 处，命中=%r）"
                       % (bind_hits,))
    if up_count == 0:
        missing.append("前端无任何 mode 字面量（命中=%r）：不存在上行 mode 帧的发送路径" % (up_hits,))
    if down_count == 0:
        missing.append("前端无下行 mode 帧的分支（命中=%r）：横幅无法随模式切换同步"
                       % (down_hits,))
    assert not missing, "；".join(missing)
    return "bind=%r up=%r down=%r" % (bind_hits, up_hits, down_hits)


@case("TC-044", "复盘时间轴 ◀◀ ◀ [n/N] ▶ ▶▶ 有可达的点击处理（REQ-704）")
def tc044():
    bind_count, bind_hits = _count("RimjSpectator.bind(")
    seek_count, seek_hits = _count("seek-first")
    replay_seek = _count("replay_seek")[0]
    assert seek_count > 0, "index.html 缺时间轴控件"
    assert bind_count > 0, (
        "全站 0 处调用 RimjSpectator.bind(...)：四个时间轴按钮的 click 处理只在 bind() 内注册，"
        "因此步进/首末跳转在浏览器里不可操作（REQ-704）。命中=%r" % (bind_hits,))
    assert replay_seek > 0, (
        "前端 0 处 replay_seek（IF-W11）：时间轴没有把「跳到第 n 步」发到服务端的路径，"
        "无法驱动复盘跳转（REQ-703/704）")
    return "timeline=%r bind=%r replay_seek=%d" % (seek_hits, bind_hits, replay_seek)


def main():
    print("[independent-web] web_root=%s" % (WEB,))
    return run_all("independent-web")


if __name__ == "__main__":
    sys.exit(main())
