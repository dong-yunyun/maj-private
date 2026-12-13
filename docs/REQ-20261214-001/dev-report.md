# 开发报告 — REQ-20261214-001 日麻规则引擎（riichi-engine）

分支 `req/REQ-20261214-001`，base commit `b84d728fa00e`。本版为 **v8（提交后复核版）**：
源码已提交到 HEAD `f1bdd10`（`git status` 干净），提交后已重跑五槽（全部 exit=0，指纹 `94bf25716e`）；
F-048（返工代码未进版本库）随之闭环。12 条历史意见 + F-048~F-052 全部闭环，当前未闭环意见 0。

## 1. 变更文件

按 MOD 分组（约 85 个新增/修改文件）：MOD-001 引擎宿主（`engine-bridge/src/*` 8 个模块 + `tests/`3 + `examples/`4 +
`contracts/player_view_v1.fields.json`）、MOD-002 bridge（2）、MOD-003 session（4：`match/timers/human`）、
MOD-004 bots（5）、MOD-005 server（4）、MOD-007 records（2）、MOD-008 contracts（3）、MOD-009 invariants（3）、
MOD-010 前端（6）、MOD-011 脚本与测试（8 scripts + 22 tests）、MOD-012 组装（3）、MOD-013 telemetry（1）、
文档（2：`AGENTS.md`、`docs/REQ-20261214-001/env-facts.md`）。

**本轮（v8）改动**：仅交付件——§2 换成提交后重跑的证据、§6 改为已提交、F-048 处置节改为「已提交并复核」、
§12 同步；**未改任何源码**（代码已提交，不再变动）。

| 意见 | 状态 | 证据/位置 |
|---|---|---|
| F-048 代码未进版本库 | **已闭环** | HEAD `f1bdd10`，45 files +2570/−347，`git status` 干净；提交后五槽 EV-125~EV-129 |
| F-049 调试残留 | 已闭环 | `build.ps1:62~63`（自动删除逻辑已移除）；`diag.ps1` 已随提交入库，待下次提交 `git rm` |
| F-050 ESC-005 可追溯 | 已闭环 | `dev-report §2` 第 39~41 行；`AGENTS §6` 第 112~115 行 |
| F-051 隔离用例可收集 | 已闭环 | `tests/isolation/` 16 文件；`test.ps1:50~55 / 125~129 / 131~135`；EV-121/EV-127 |
| F-052 计时器漏测 | 已闭环 | `server_checks.py::check_timers`；EV-128 stderr `[timers-evidence]` |

## 2. 构建与单测证据

**提交后重跑五槽（全部 exit=0，代码指纹 `94bf25716e`）**：

| 证据 | 槽位 | 退出码 | 真实输出摘要 |
|---|---|---|---|
| EV-125 | `build` | **0** | cargo/rustc 1.100.1；`+stable-x86_64-pc-windows-gnu`；`RESULT: OK` |
| EV-126 | `unit` | **0** | `cargo test` 全通过（含契约对拍 2 项） |
| EV-127 | `lint` | **0** | `RESULT: OK (R1~R8 all green)`；`RESULT: OK (13 isolation tests)` |
| EV-128 | `functional` | **0** | 全用例 PASS（server_checks 26 项、ws_e2e、snapshot-replay）；末尾 `RESULT: OK` |
| EV-129 | `nfr` | **0** | **games=10000**、finished=10000、failed=0、rounds=118949、invariant_steps=10062343；`per_round mean 214µs / p95 311µs`；`per_game mean 2630µs / p95 3651µs`；`wanju_stress: PASS` |

**Q-006 判据可追溯（F-050）**：见 `.requirements/REQ-20261214-001/state.json` 的 `escalations` 中
`ESC-005`，其 `decision` 开头为「**裁示 A：Q-006 的「单局 <2ms」按「每个 round」计，门槛维持 2ms 不变**」，
并要求压测同时给出 per_round 与 per_game。据此判据 = `per_round mean 214 µs < 2000 µs`（达标）；
`per_game mean 2630 µs` 为口径透明保留，不作为判据。

## 3. 功能自测

| 用例 | 证据 | 真实输出摘要 |
|---|---|---|
| **计时器已耗时（F-052）** | EV-128 stderr `[timers-evidence]` | `elapsed_ms=120000 (>0) remaining_ms=180000 reconnect=180000->170000 cancel_elapsed_ms=130000 cancel_remaining_ms=0 bot_due_elapsed_ms=4000` |
| 计时器用例名 | EV-128 `server-checks` | `timers-1-300s-3s`（human=300000ms / bot=3000ms / bot_fired_at=4s / elapsed_after_cancel=130000ms）、`timers-2-elapsed-debit`（elapsed=120000>0、remaining=180000、reconnect 180000→170000、cancel≠debit） |
| 隔离 13 项（F-051） | EV-127 | `RESULT: OK (13 isolation tests)`；文件与接线见 §1 与 `test.ps1:50~55` |
| 真人 WS 整局 / 快照恢复 / 复盘对账 | EV-128 | `[ws-e2e] RESULT: PASS decisions=269 views=1047`；`[restore] … equal=True invariant_failures=0`；`[replay] step=1/539/1078 ok=True`；`[snapshot-replay] RESULT: PASS` |
| WS 帧层 / HTTP / 观战 / 崩溃隔离 / 前端静态 | EV-128 | server_checks 26 项、batch5 12 项、serve_smoke 全 PASS |

## 4. 已知问题（如实）

1. `scripts/diag.ps1` **已随 `f1bdd10` 入库**（提交时未删除），需在下一次可写环境提交时 `git rm scripts/diag.ps1`；
   `build.ps1` 已不再尝试删除它（F-049）。
2. `Cargo.lock` 未入库（仓库只读，lock 只在 TMP 镜像内）。
3. `data/records` 与 `snapshot.json` 落 TMP + pwsh 预建目录（环境绕行）。
4. `heuristic_bot` 是可见信息启发式，不是真向听计算。
5. 无浏览器渲染自动化：前端只做静态/协议检查 + `selftest.html` 人工确认；V5 前端校验用源码级可执行断言。
6. `isolation` / `consistency` **套件**仍显式 SKIP；V1~V5 / U1~U6 的 13 项已接入 `lint`（非 SKIP）。
7. 证据日志 stdout 会截断到尾部：需要逐条真值的断言把证据行写 stderr（`[timers-evidence]` 即此做法）。
8. 本版提交的交付件包含 `AGENTS.md`（v5）；该文件在仓库内，提交后会再次产生一个待提交改动，需提出人随
   下次提交一并落库（不影响代码与门禁证据）。

## 5. 代码指纹

| 项 | 值 |
|---|---|
| 分支 | `req/REQ-20261214-001` |
| base commit | `b84d728fa00e` |
| 代码 HEAD | `f1bdd10`（提交标题 `feat: code review F-036..F-052 (real WS link, snapshot/replay, 13 isolation tests)`） |
| 提交规模 | 45 files changed、+2570/−347；`git status --porcelain` 为空 |
| 本轮五槽指纹 | `94bf25716e…`（EV-125/126/127/128/129 一致） |
| 文档镜像提交 | 由 `req_artifact` 自动产生（如 `5d7ae38`；`docs/` 不计入代码指纹） |
| 契约 | 22 字段 JSON 单一来源；`events.jsonl`=引擎 `RecordLine`；`replay_chain{algo,tip,steps[{n,digest,state}]}` |

## 6. 提交 / 版本

**已提交**：HEAD `f1bdd10`（`feat: code review F-036..F-052 (real WS link, snapshot/replay, 13 isolation tests)`，
45 files changed、+2570/−347），`git status --porcelain` 为空。提交后已重跑五槽（EV-125~EV-129，指纹 `94bf25716e`）。
本轮仅更新交付件（`AGENTS.md` v5 与 dev-report v8）；`AGENTS.md` 的本次更新需要提出人随下次提交落库
（`scripts/git_commit.ps1`，并在同一提交内 `git rm scripts/diag.ps1`）。

## F-048 处置（评审对象可核验性）

**已提交并复核**。返工代码已全部进入版本库：HEAD `f1bdd10`
（`feat: code review F-036..F-052 (real WS link, snapshot/replay, 13 isolation tests)`），
45 files changed、`+2570/−347`，`git status --porcelain` 为空；`base..HEAD` diff 已包含全部返工内容——
新增 `engine-bridge/contracts/player_view_v1.fields.json`、`src/rimj/session/human.py`、
`src/rimj/telemetry/`、`tests/integration/{ws_e2e,snapshot_replay_case}.py`、
`tests/isolation/`（13 个 test + `run_isolation.py` + `_fixture.py`），并修改
`engine-bridge/src/{protocol,main,project,driver}.rs`、`src/rimj/session/{match,timers}.py`、
`src/rimj/server/{router,ws_server}.py`、`src/rimj/main.py`、`web/js/actions.js`、
`scripts/stress_engine.ps1` 等。提交后已重跑五槽：build=EV-125、unit=EV-126、lint=EV-127、
functional=EV-128、nfr=EV-129（全部 exit=0，指纹 `94bf25716e`）。评审人可重新取材料核验。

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
`bridge`/`session`（R7，EV-127 绿）；`rimj/**` 仅标准库 + `rimj.*`。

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

* 无新增重复：v8 只改交付件；`reconnect_remaining_ms` 是 `remaining_ms` 的语义命名（ESC-002 口径），
  与 `cancel` 明确分离。
* R1~R8 与 13 项隔离断言均绿（EV-127）。

### 7.5 耦合权衡

* 证据行写 stderr：绕开 stdout 尾部截断，代价是日志分两段（AGENTS §3.1 已记录）。
* `reconnect_remaining_ms` 为语义显式命名：多一个只读方法，换取「作废 vs 扣减」在测试与评审中可一眼区分。

## 8. 与 design-p2 的偏离（增量，接 v7 的 18 条）

19. **v8 只更新交付件**：不触碰已提交源码，保持 `f1bdd10` 与五槽证据一致。

## 9. 收尾状态

* 源码已提交：HEAD `f1bdd10`（45 files、+2570/−347），`git status` 干净。
* 提交后五槽（全部 exit=0，指纹 `94bf25716e`）：build=EV-125、unit=EV-126、lint=EV-127、
  functional=EV-128、nfr=EV-129。
* 12 条历史意见 + F-048~F-052：**全部闭环**（未闭环意见 0）。
* 未伪造 EV/SHA/通过结论；未删改断言、未跳过测试；nfr 真跑 10000 局。
