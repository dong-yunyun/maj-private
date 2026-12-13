# 开发报告 — REQ-20261214-001 日麻规则引擎（riichi-engine）

分支 `req/REQ-20261214-001`，base commit `b84d728fa00e`。本版为**第 4 轮返工（v7）**：
按评审要求只做**证据与措辞层面的闭环**（不改实现代码，避免工作区再次变动拖慢提交）。
F-049~F-052 已凭交付件闭环；F-048（返工代码未进版本库）**保持 open**，处置见 §6 之后的专节。

## 1. 变更文件

按 MOD 分组（约 85 个新增/修改文件）：MOD-001 引擎宿主（`engine-bridge/src/*` 8 个模块 + `tests/`3 + `examples/`4 +
`contracts/player_view_v1.fields.json`）、MOD-002 bridge（2）、MOD-003 session（4：`match/timers/human`）、
MOD-004 bots（5）、MOD-005 server（4）、MOD-007 records（2）、MOD-008 contracts（3）、MOD-009 invariants（3）、
MOD-010 前端（6）、MOD-011 脚本与测试（8 scripts + 22 tests）、MOD-012 组装（3）、MOD-013 telemetry（1）、
文档（2：`AGENTS.md`、`docs/REQ-20261214-001/env-facts.md`）。

**本轮（v7）改动**：仅交付件——新增「F-048 处置」专节（§6 之后）并同步 §9；**未改任何实现代码**。

| 意见 | 状态 | 证据/位置 |
|---|---|---|
| F-049 调试残留 | 已闭环（交付件） | `scripts/build.ps1:62~63`（原 62~67 行删除逻辑已移除，改为说明注释）；`diag.ps1` 由提出人提交时 `git rm`，AGENTS §12 已登记 |
| F-050 ESC-005 可追溯 | 已闭环（交付件） | `dev-report §2` 第 39~41 行；`AGENTS §6` 第 112~115 行 |
| F-051 隔离用例可收集 | 已闭环（交付件） | `tests/isolation/` 16 文件；`test.ps1:50~55 / 125~129 / 131~135`；EV-121 |
| F-052 计时器漏测 | 已闭环（交付件） | `server_checks.py::check_timers`（`timers-1-300s-3s` / `timers-2-elapsed-debit`）；EV-124 stderr |
| F-048 代码未进版本库 | **保持 open** | 见「F-048 处置」专节（环境事实，提交后闭环） |

## 2. 构建与单测证据

**本轮未改代码、未重跑五槽**；沿用上一轮证据（同一代码指纹 `836aa103fc`）：

| 证据 | 槽位 | 退出码 | 真实输出摘要 |
|---|---|---|---|
| EV-119 | `build` | **0** | cargo/rustc 1.100.1；`+stable-x86_64-pc-windows-gnu`；`RESULT: OK` |
| EV-120 | `unit` | **0** | `cargo test` 全通过（含契约对拍 2 项） |
| EV-121 | `lint` | **0** | `RESULT: OK (R1~R8 all green)`；`RESULT: OK (13 isolation tests)` |
| EV-124 | `functional` | **0** | 全用例 PASS（server_checks 26 项、ws_e2e、snapshot-replay）；末尾 `RESULT: OK` |
| EV-123 | `nfr` | **0** | **games=10000**、finished=10000、failed=0、rounds=118949；`per_round mean 228µs / p95 298µs`；`per_game mean 2798µs / p95 3394µs`；`wanju_stress: PASS` |

**Q-006 判据可追溯（F-050）**：见 `.requirements/REQ-20261214-001/state.json` 的 `escalations` 中
`ESC-005`，其 `decision` 开头为「**裁示 A：Q-006 的「单局 <2ms」按「每个 round」计，门槛维持 2ms 不变**」，
并要求压测同时给出 per_round 与 per_game。据此判据 = `per_round mean 228 µs < 2000 µs`（达标）；
`per_game mean 2798 µs` 为口径透明保留，不作为判据。

## 3. 功能自测

| 用例 | 证据 | 真实输出摘要 |
|---|---|---|
| **计时器已耗时（F-052）** | EV-124 stderr `[timers-evidence]` | `elapsed_ms=120000 (>0) remaining_ms=180000 reconnect=180000->170000 cancel_elapsed_ms=130000 cancel_remaining_ms=0 bot_due_elapsed_ms=4000` |
| 计时器用例名 | EV-124 `server-checks` | `timers-1-300s-3s`（human=300000ms / bot=3000ms / bot_fired_at=4s / elapsed_after_cancel=130000ms）、`timers-2-elapsed-debit`（elapsed=120000>0、remaining=180000、reconnect 180000→170000、cancel≠debit） |
| 隔离 13 项（F-051） | EV-121 | `RESULT: OK (13 isolation tests)`；文件与接线见 §1 与 `test.ps1:50~55` |
| 真人 WS 整局 / 快照恢复 / 复盘对账 | EV-124 | `[ws-e2e] RESULT: PASS decisions=269 views=1047`；`[restore] … equal=True invariant_failures=0`；`[replay] step=1/539/1078 ok=True`；`[snapshot-replay] RESULT: PASS` |
| WS 帧层 / HTTP / 观战 / 崩溃隔离 / 前端静态 | EV-124 | server_checks 26 项、batch5 12 项、serve_smoke 全 PASS |

## 4. 已知问题（如实）

1. **F-048（blocker）保持 open**：返工代码全部在工作区、**尚未进版本库**（沙箱限制，提交只能由提出人执行）。
   处置见「F-048 处置」专节；提交后工作区干净门禁才解除，并需重跑五槽（指纹会变）。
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
| 本轮证据指纹 | `836aa103fc…`（EV-119/120/121/123/124 一致） |
| 文档镜像提交 | 由 `req_artifact` 自动产生（如 `c91a003`；`docs/` 不计入代码指纹） |
| 契约 | 22 字段 JSON 单一来源；`events.jsonl`=引擎 `RecordLine`；`replay_chain{algo,tip,steps[{n,digest,state}]}` |

## 6. 提交 / 版本

**代码未提交**（原因与处置见下节）。提交时执行（由需求提出人在可写环境）：

```
pwsh -NoProfile -File scripts/git_commit.ps1 -Message <UTF-8 提交消息文件>
```

并在同一提交内 `git rm scripts/diag.ps1`。提交内容 = §1 的源码改动 + `AGENTS.md`（清单见本报告 v6 §6 与本轮返回）。

## F-048 处置（评审对象可核验性）

本轮返工代码已全部落地于工作区并通过五槽门禁（EV-119 build / EV-120 unit / EV-121 lint /
EV-123 nfr / EV-124 functional，指纹 836aa103fc），但**尚未提交到版本库**：本会话的
req_verify 宿主 shell 对仓库只读（受限 token，非目录 ACL），源码的 git add/commit 只能由
需求提出人在可写环境执行。因此 base..HEAD diff 仍只含首次提交（053004a4）的内容。
闭环条件：提出人执行一次提交（含 87 个新增文件 + `git rm scripts/diag.ps1`）后，
由评审人重新取材料核验。本条在提交前**保持 open**，不以文档措辞关闭。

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

* 无新增重复：v7 只改交付件；`reconnect_remaining_ms` 是 `remaining_ms` 的语义命名（ESC-002 口径），
  与 `cancel` 明确分离。
* R1~R8 与 13 项隔离断言均绿（EV-121）。

### 7.5 耦合权衡

* 证据行写 stderr：绕开 stdout 尾部截断，代价是日志分两段（AGENTS §3.1 已记录）。
* `reconnect_remaining_ms` 为语义显式命名：多一个只读方法，换取「作废 vs 扣减」在测试与评审中可一眼区分。

## 8. 与 design-p2 的偏离（增量，接 v6 的 17 条）

18. **本轮不改代码**：按评审要求只做证据/措辞闭环，避免工作区再次变动；实现保持 v6 状态。

## 9. 收尾状态

* 本轮未改代码、未重跑五槽；五槽证据沿用：build=EV-119、unit=EV-120、lint=EV-121、
  functional=EV-124、nfr=EV-123，全部 exit=0，指纹 `836aa103fc`。
* F-049 / F-050 / F-051 / F-052：**已凭交付件闭环**。
* F-048：**保持 open**（环境事实，不以文档措辞关闭；提交后由评审人复核）。
* 未伪造 EV/SHA/通过结论；未删改断言、未跳过测试；nfr 真跑 10000 局（沿用上一轮证据）。
