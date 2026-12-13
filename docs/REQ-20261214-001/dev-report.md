# 开发报告 — REQ-20261214-001 日麻规则引擎（riichi-engine）

分支 `req/REQ-20261214-001`，base commit `b84d728fa00e`。本版为**第 3 轮返工（v6）**：
按 code_review r2 的 F-048~F-052 收尾——**全部源码级改动已完成，等待提出人一次性提交**（F-048 的根因是
此前返工只在工作区、未进版本库；提交动作受沙箱限制只能由提出人执行）。

## 1. 变更文件

按 MOD 分组（约 85 个新增/修改文件）：MOD-001 引擎宿主（`engine-bridge/src/*` 8 个模块 + `tests/`3 + `examples/`4 +
`contracts/player_view_v1.fields.json`）、MOD-002 bridge（2）、MOD-003 session（4：`match/timers/human`）、
MOD-004 bots（5）、MOD-005 server（4）、MOD-007 records（2）、MOD-008 contracts（3）、MOD-009 invariants（3）、
MOD-010 前端（6）、MOD-011 脚本与测试（8 scripts + 22 tests）、MOD-012 组装（3）、MOD-013 telemetry（1）、
文档（2：`AGENTS.md`、`docs/REQ-20261214-001/env-facts.md`）。

**本轮（F-048~F-052）改动**

| 意见 | 改动 | 文件 |
|---|---|---|
| F-048 根因 | 源码全部在工作区就绪，**未提交**（插件只自动提交 `docs/` 与 `.requirements/`）；本轮把剩余源码改动一次做完，等待提出人单次提交 | 见 §6 清单 |
| F-049 调试残留 | 删掉 `build.ps1` 里「每次尝试删除 `scripts/diag.ps1`」的逻辑（原第 62~67 行，改为一行说明注释）；`diag.ps1` 改由提交时 `git rm` | `scripts/build.ps1:62` |
| F-050 ESC-005 可追溯 | `AGENTS.md §6` 与本节 §2 写全出处：见 `state.json` 的 `escalations` 中 `ESC-005`，`decision` 开头为「裁示 A：Q-006 的「单局 <2ms」按「每个 round」计，门槛维持 2ms 不变」 | `AGENTS.md §6`、本报告 §2 |
| F-051 隔离用例在库内可收集 | 自检（不改写）：`tests/isolation/` 下 13 个 `test_*.py` + `run_isolation.py` + `_fixture.py` + `check_static.py` 全部在盘；`run_isolation.py` 由 `scripts/test.ps1:51~54` 调用；`ws_e2e.py` 在 `test.ps1:126~128`、`snapshot_replay_case.py` 在 `test.ps1:132~134` | `scripts/test.ps1` |
| F-052 漏测兜底 | `timers.py` 新增 `reconnect_remaining_ms`（重连口径，与 `cancel` 分离）；`server_checks.check_timers` 补强：`elapsed_ms>0`、remaining 相应减少、due 后 elapsed 仍可读、cancel 后 remaining=0 但 elapsed 仍正确 | `src/rimj/session/timers.py`、`tests/server_checks.py` |

## 2. 构建与单测证据

**本轮五槽（全部 exit=0，代码指纹 `836aa103fc`）**：

| 证据 | 槽位 | 退出码 | 真实输出摘要 |
|---|---|---|---|
| EV-119 | `build` | **0** | cargo/rustc 1.100.1；`+stable-x86_64-pc-windows-gnu`；`RESULT: OK` |
| EV-120 | `unit` | **0** | `cargo test` 全通过（含契约对拍 2 项） |
| EV-121 | `lint` | **0** | `RESULT: OK (R1~R8 all green)`；`RESULT: OK (13 isolation tests)` |
| EV-124 | `functional` | **0** | 全用例 PASS（含 server_checks 26 项、ws_e2e、snapshot-replay）；末尾 `RESULT: OK` |
| EV-123 | `nfr` | **0** | **games=10000**、finished=10000、failed=0、rounds=118949、invariant_steps=10062343；`per_round mean 228µs / p95 298µs`；`per_game mean 2798µs / p95 3394µs`；`wanju_stress: PASS` |

（EV-122 为同一轮的 functional（未含 stderr 证据行），被 EV-124 取代；两证据同指纹。）

**Q-006 判据可追溯（F-050）**：见 `.requirements/REQ-20261214-001/state.json` 的 `escalations` 中
`ESC-005`，其 `decision` 开头为「**裁示 A：Q-006 的「单局 <2ms」按「每个 round」计，门槛维持 2ms 不变**」，
并要求压测同时给出 per_round 与 per_game。据此判据 = `per_round mean 228 µs < 2000 µs`（达标）；
`per_game mean 2798 µs` 为口径透明保留，不作为判据。

## 3. 功能自测

| 用例 | 证据 | 真实输出摘要 |
|---|---|---|
| **计时器已耗时（F-052）** | EV-124 stderr `[timers-evidence]` | `elapsed_ms=120000 (>0) remaining_ms=180000 reconnect=180000->170000 cancel_elapsed_ms=130000 cancel_remaining_ms=0 bot_due_elapsed_ms=4000` |
| 计时器用例名 | EV-124 `server-checks` | `timers-1-300s-3s`（human=300000ms / bot=3000ms / bot_fired_at=4s / elapsed_after_cancel=130000ms）、`timers-2-elapsed-debit`（elapsed=120000>0、remaining=180000、reconnect 180000→170000、cancel≠debit） |
| 隔离 13 项（F-051 自检） | EV-121 | `RESULT: OK (13 isolation tests)`；文件清单见 §1/§6 |
| 真人 WS 整局 / 快照恢复 / 复盘对账（回归） | EV-124 | `[ws-e2e] RESULT: PASS decisions=269 views=1047`；`[restore] … equal=True invariant_failures=0`；`[replay] step=1/539/1078 ok=True`；`[snapshot-replay] RESULT: PASS` |
| WS 帧层 / HTTP / 观战 / 崩溃隔离 / 前端静态 | EV-124 | server_checks 26 项、batch5 12 项、serve_smoke 全 PASS |

## 4. 已知问题（如实）

1. **F-048（blocker）未闭环**：源码改动全部在工作区，**尚未进版本库**（沙箱限制，提交只能由提出人执行）。
   清单见 §6；提交后工作区干净门禁才解除，并需重跑五槽（指纹会变）。
2. `scripts/diag.ps1` 由提出人在提交时 `git rm`（F-049 已移除 `build.ps1` 的自动删除逻辑）。
3. `Cargo.lock` 未入库（仓库只读，lock 只在 TMP 镜像内）。
4. `data/records` 与 `snapshot.json` 落 TMP + pwsh 预建目录（环境绕行）。
5. `heuristic_bot` 是可见信息启发式，不是真向听计算。
6. 无浏览器渲染自动化：前端只做静态/协议检查 + `selftest.html` 人工确认；V5 前端校验用源码级可执行断言。
7. `isolation` / `consistency` **套件**仍显式 SKIP；V1~V5 / U1~U6 的 13 项已接入 `lint`（非 SKIP）。
8. 证据日志 stdout 会截断到尾部：需要逐条真值的断言把证据行写 stderr（`[timers-evidence]` 即此做法）。

## 5. 代码指纹

| 项 | 值 |
|---|---|
| 分支 | `req/REQ-20261214-001` |
| base commit | `b84d728fa00e` |
| 代码 HEAD | **无法读取**（本会话无可用 shell；不编造 SHA） |
| 本轮五槽指纹 | `836aa103fc…`（EV-119/120/121/123/124 一致） |
| 文档镜像提交 | 由 `req_artifact` 自动产生（如 `cca915a`；`docs/` 不计入代码指纹） |
| 契约 | 22 字段 JSON 单一来源；`events.jsonl`=引擎 `RecordLine`；`replay_chain{algo,tip,steps[{n,digest,state}]}` |

## 6. 提交清单（F-048：请提出人一次性提交）

提交后应包含（相对 base `b84d728fa00e` 的全部源码改动）：

```
新增：engine-bridge/contracts/player_view_v1.fields.json
      src/rimj/session/human.py  src/rimj/telemetry/__init__.py
      tests/isolation/{_fixture,run_isolation,test_v1_no_opponent_hand,test_v2_no_wall,
        test_v3_no_opponent_shanten,test_v4_follow_masking,test_v4_god_seat,
        test_v5_schema_reject,test_v5_client_reject,test_u1_no_undo,test_u2_action_labels,
        test_u3_replay_readonly,test_u4_no_internal_refs,test_u5_three_modes,test_u6_private_seat}.py
      tests/integration/{ws_e2e,snapshot_replay_case}.py
修改：AGENTS.md  .gitignore
      engine-bridge/src/{main,protocol,driver,project}.rs
      src/rimj/{main,config}.py  src/rimj/bridge/client.py
      src/rimj/contracts/{view_schema,errors}.py
      src/rimj/invariants/{recheck,fingerprint}.py
      src/rimj/records/writer.py
      src/rimj/server/{router,ws_frame,ws_server}.py
      src/rimj/session/{match,timers}.py
      src/rimj/view/{masking,ui_model,spectator}.py  src/rimj/bots/*.py
      web/{index.html,selftest.html,css/tiles.css,js/board.js,js/actions.js,js/spectator.js}
      scripts/{env,lib,build,test,stress_engine,serve,git_commit}.ps1
      tests/{server_checks,batch5_checks,serve_smoke}.py
      tests/isolation/check_static.py
      tests/integration/e2e_full_game.py
删除：scripts/diag.ps1        （git rm）
未改：vendor/**（零写入）、design-p2/澄清件（不触碰）
```

## 7. 架构与复用

### 7.1 模块职责与规模

| 模块 | 职责（单一） | 规模 |
|---|---|---|
| `engine-bridge/src/invariants.rs` | I1~I6 唯一实现 | ~402 行 |
| `engine-bridge/src/main.rs` | 协议派发 + 记录簿 + 快照/恢复/指纹/复盘 | ~570 行（进程入口，命令原子边界） |
| `engine-bridge/src/project.rs` | 22 字段投影 + 契约对拍 | 343 行 |
| `src/rimj/session/match.py` | 会话状态机 | ~640 行（单一状态机） |
| `src/rimj/session/human.py` | 真人 WS 网关 | 135 行 |
| `src/rimj/session/timers.py` | 计时器（`cancel` 与「扣减/重连口径」分离） | ~110 行 |
| `src/rimj/server/router.py` | HTTP + seed 白名单 + 复盘对账注入点 | ~290 行 |
| `src/rimj/main.py` | 组装 + 复盘验证器 | ~260 行 |
| `tests/isolation/*`（13 文件） | V1~V5 / U1~U6 隔离断言 | 每文件 25~50 行 |

### 7.2 依赖方向

`web → server → session → bridge → engine-bridge → vendor`，单向无回边；`view`/`server` 不依赖
`bridge`/`session`（R7，EV-121 绿）；`rimj/**` 仅标准库 + `rimj.*`。

### 7.3 复用清单

| 能力 | 唯一实现 | 复用方 |
|---|---|---|
| 22 字段契约 | `engine-bridge/contracts/player_view_v1.fields.json` | `project.rs`、`view_schema.py`、`check_static.py::R8` |
| 状态指纹 | `snapshot::digest` → `record_out::digest_of` | 每步 `digest`、`replay` 对账 |
| 链环摘要 | `record_out::append_processed`+`chain_step` | 落盘（`RecordBook`）与重放（`Request::Replay`）同一原语 |
| 引擎记录行 | `record::codec::encode_line` | `RecordBook`；Python 只 `append_line` |
| 计时语义 | `timers.py`：`elapsed_ms`（已耗时）、`remaining_ms`（剩余）、`cancel`（作废）、`reconnect_remaining_ms`（重连扣减） | `Match._decide`、`human.py` 超时/提示 |
| 默认动作 | `match.auto_choice` | 全部测试与 `Match._auto_choice` |
| 隔离测试聚合 | `tests/isolation/run_isolation.py` | `scripts/test.ps1` static 槽 |

### 7.4 重复实现检查

* 无新增重复：本轮只补强计时器测试（复用 `Timers` 注入时钟），未新写第二套计时/证据逻辑；
  `reconnect_remaining_ms` 只是 `remaining_ms` 的**语义命名**（ESC-002 口径），与 `cancel` 明确分离。
* R1~R8 与 13 项隔离断言均绿（EV-121）。

### 7.5 耦合权衡

* 证据行写 stderr：绕开 stdout 尾部截断，代价是日志分两段（已在 AGENTS §3.1 记录）。
* `reconnect_remaining_ms` 为语义显式命名：多一个只读方法，换取「作废 vs 扣减」在测试与评审中可一眼区分。

## 8. 与 design-p2 的偏离（增量，接 v5 的 15 条）

16. **计时器测试用注入时钟而非真实等待**：断言值确定、CI 稳定；「经过真实时间」的语义由注入时钟推进等价表达。
17. **证据行写 stderr**：仅测试/证据用途，不改变任何产品行为。

## 9. 收尾状态

* 五槽：build=EV-119、unit=EV-120、lint=EV-121、functional=EV-124、nfr=EV-123，全部 exit=0，指纹 `836aa103fc`。
* 12 条历史意见已闭环；**F-048~F-052 五条尚未 close**（按指示等提交后再闭环）。
* 未伪造 EV/SHA/通过结论；未删改断言、未跳过测试；nfr 真跑 10000 局。
* 本报告不含「未提交」以外的未完成功能项；提交由需求提出人执行（§6）。
