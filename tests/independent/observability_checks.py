"""可观测性 / 隐私 / 记录失败终止性（TC-054 / TC-055 / TC-056 / TC-057）。

四条都属于「不看代码就看不出真假」的 NFR 判据，因此都用**可执行断言**固定：

  * TC-054（REQ-904）：记录与日志里是否存在身份类字段（账号/IP/昵称/令牌）；
  * TC-055（NFR 可观测性）：`/healthz` 字段与阶段标记是否来自单一装配点；
  * TC-056（NFR 可维护性/可测试性）：300s / 270s / 3s 三档常量在四处实现里是否一致
    （评审观察 4：`human.py` 未复用 `timers.py`，dev-report §7.3 的复用声明与代码不符）；
  * TC-057（低概率高后果）：记录写失败必须**终止性失败**，不得出现「能玩但不可复盘」的中间态。
"""

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, HERE)

from _harness import case, env_path, run_all  # noqa: E402

IDENTITY = re.compile(
    r'"(?:nickname|display_name|user_?name|account|email|ip|ip_addr|remote_addr|'
    r'user_agent|ua|seat_token|token)"\s*:', re.I)


@case("TC-054", "记录与日志不含真人身份类字段（REQ-904）")
def tc054():
    records_root = env_path("RIMJ_RECORDS_DIR", "pwsh 必须预建记录目录")
    scanned = 0
    findings = []
    for base, _dirs, files in os.walk(records_root):
        for name in files:
            if not name.endswith((".json", ".jsonl", ".log", ".txt")):
                continue
            path = os.path.join(base, name)
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    text = handle.read()
            except (OSError, UnicodeDecodeError):
                continue
            scanned += 1
            for match in IDENTITY.finditer(text):
                findings.append("%s:%r" % (os.path.basename(path), match.group(0)))
    assert scanned > 0, "记录目录里没有任何可扫描文件: %r" % (records_root,)
    assert not findings, "命中身份类字段 %d 处: %r" % (len(findings), findings[:3])
    return "scanned_files=%d identity_hits=0" % (scanned,)


@case("TC-055", "/healthz 字段与阶段标记来自单一装配点（NFR 可观测性）")
def tc055():
    from rimj import telemetry

    payload = telemetry.healthz_payload(
        type("Provider", (), {"commit_seq": 11, "invariant_seq": 12,
                              "bridge_pid": 4242, "uptime_s": 5})(),
        type("Config", (), {"preset": "majsoul", "seed": 20261214})())
    required = ("engine_ready", "seat", "commit_seq", "invariant_seq",
                "bridge_pid", "uptime_s", "preset", "seed", "schema_version")
    missing = [name for name in required if name not in payload]
    assert not missing, "/healthz 缺字段 %r（design §12.3）" % (missing,)
    assert payload["invariant_seq"] == 12 and payload["commit_seq"] == 11, payload
    try:
        telemetry.emit("not-a-stage", "x")
    except ValueError:
        rejected = True
    else:
        rejected = False
    assert rejected, "emit 未拒绝未知阶段标记（阶段标记必须受白名单约束）"

    design_tags = ("env", "engine", "session", "server", "records", "replay",
                   "invariant", "recheck", "bridge", "record", "fault")
    implemented = tuple(telemetry.STAGE_TAGS)
    # 观察项（不作为失败判据）：设计 §12.2 写 11 个标记，emit 白名单只有 4 个；
    # 其余标记由 main.py 的裸 print 输出。记录真值供评审决定「登记偏离 / 改设计」。
    print("[observation] stage_tags_design=%d implemented_in_emit=%d designed=%r implemented=%r"
          % (len(design_tags), len(implemented), design_tags, implemented),
          file=sys.stderr, flush=True)
    return "healthz_fields=%d emit_stages=%r design_tags=%d" % (
        len(payload), implemented, len(design_tags))


@case("TC-056", "300s/270s/3s 三档常量在各实现处一致（NFR 可维护性）")
def tc056():
    from rimj.session import human, match, timers

    table = {
        "match.HUMAN_TIMEOUT_S": match.HUMAN_TIMEOUT_S,
        "match.HUMAN_WARN_S": match.HUMAN_WARN_S,
        "match.BOT_TIMEOUT_S": match.BOT_TIMEOUT_S,
        "timers.HUMAN_TIMEOUT_MS": timers.HUMAN_TIMEOUT_MS,
        "timers.HUMAN_WARN_MS": timers.HUMAN_WARN_MS,
        "timers.BOT_TIMEOUT_MS": timers.BOT_TIMEOUT_MS,
        "human.HUMAN_TIMEOUT_S": human.HUMAN_TIMEOUT_S,
        "human.HUMAN_HINT_S": human.HUMAN_HINT_S,
    }
    problems = []
    if table["match.HUMAN_TIMEOUT_S"] * 1000 != table["timers.HUMAN_TIMEOUT_MS"]:
        problems.append("真人超时 秒/毫秒 不一致")
    if table["human.HUMAN_TIMEOUT_S"] * 1000 != table["timers.HUMAN_TIMEOUT_MS"]:
        problems.append("网关与计时器的真人超时不一致")
    if table["match.HUMAN_WARN_S"] * 1000 != table["timers.HUMAN_WARN_MS"]:
        problems.append("提示阈值 秒/毫秒 不一致")
    if table["human.HUMAN_HINT_S"] * 1000 != table["timers.HUMAN_WARN_MS"]:
        problems.append("网关提示阈值与计时器提示阈值不一致")
    if table["match.BOT_TIMEOUT_S"] * 1000 != table["timers.BOT_TIMEOUT_MS"]:
        problems.append("机器超时 秒/毫秒 不一致")
    if table["match.HUMAN_TIMEOUT_S"] != 300 or table["match.HUMAN_WARN_S"] != 270 \
            or table["match.BOT_TIMEOUT_S"] != 3:
        problems.append("三档取值不是 300/270/3（ESC-002）")
    assert not problems, "计时常量不一致：%s（表=%r）" % ("；".join(problems), table)

    # 观察项：dev-report §7.3 声称「计时语义唯一实现 = timers.py，被 human.py 复用」，
    # 但 human.py 未 import timers（常量与阈值判断各自一份）。真值写 stderr 供评审处置。
    human_source = os.path.join(ROOT, "src", "rimj", "session", "human.py")
    with open(human_source, "r", encoding="utf-8") as handle:
        text = handle.read()
    reuses_timers = "from rimj.session.timers" in text or "import timers" in text
    print("[observation] human.py imports timers=%r human_constants=%r"
          % (reuses_timers, (human.HUMAN_TIMEOUT_S, human.HUMAN_HINT_S)),
          file=sys.stderr, flush=True)
    return "constants=%r human_imports_timers=%r" % (table, reuses_timers)


@case("TC-057", "记录写失败为终止性失败，不留「可玩不可复盘」中间态（REQ-901/RECORD_WRITE_FAILED）")
def tc057():
    from rimj.records.writer import RecordWriteFailed, RecordWriter
    from rimj.session.match import FAILED, Match

    probe_root = env_path("RIMJ_PROBE_DIR", "pwsh 必须预建探针目录")
    seed = 515151
    writer = RecordWriter(probe_root, seed, "majsoul").open()
    writer.close()  # 模拟记录流关闭/不可写

    config = type("Config", (), {
        "port": 0, "seed": seed, "preset": "majsoul",
        "players": ["human", "random", "random", "random"],
        "records_dir": probe_root, "bridge_bin": "unused",
    })()
    match = Match(config, client=None, bots={}, human_policy=None, writer=writer)
    match.state = "running"

    try:
        writer.append_line('{"message_received":{"id":1}}')
    except RecordWriteFailed as error:
        code = error.code
    else:
        raise AssertionError("已关闭的记录流仍接受写入（记录失败未被上报）")

    match._record_lines(['{"message_received":{"id":2}}'])
    assert match.state == FAILED, "记录写失败后会话仍为 %r（应终止性 Failed）" % (match.state,)
    assert match.failure_code == "RECORD_WRITE_FAILED", "failure_code=%r" % (
        match.failure_code,)
    return "append -> %s；session -> %s/%s" % (code, match.state, match.failure_code)


def main():
    print("[independent-observability] repo_root=%s" % (ROOT,))
    return run_all("independent-observability")


if __name__ == "__main__":
    sys.exit(main())
