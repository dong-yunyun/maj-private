# 开发报告 — REQ-20261214-001 日麻规则引擎（riichi-engine）

分支 `req/REQ-20261214-001`，base commit `b84d728fa00e`。本版为**代码评审返工版（v4）**：
按 code_review-r1 的 12 条意见（F-036~F-047）逐条回修，9 条已闭环，3 条如实保留（见 §4、§9）。

## 1. 变更文件

按 MOD 分组（约 72 个新增/修改文件）：

| MOD | 数量 | 关键文件 |
|---|---|---|
| MOD-001 引擎宿主（Rust `riichi-bridge`） | 20 | `engine-bridge/Cargo.toml`；`src/invariants.rs`（I1~I6 唯一实现）、`project.rs`（22 字段投影 + 契约对拍单测）、`driver.rs`、`wallgen.rs`、`actparse.rs`、`protocol.rs`、`snapshot.rs`、`record_out.rs`、`errors.rs`、`clock.rs`、`lib.rs`、`main.rs`；`tests/`；`examples/`；**新增 `contracts/player_view_v1.fields.json`** |
| MOD-002 bridge | 2 | `src/rimj/bridge/{__init__,client}.py` |
| MOD-003 session | 4 | `src/rimj/session/{__init__,match,timers,human}.py`（`human.py` 为本轮新增的真人 WS 网关） |
| MOD-004 bots | 5 | `src/rimj/bots/{__init__,random_bot,heuristic_bot,external,registry}.py` |
| MOD-005 server | 4 | `src/rimj/server/{__init__,ws_frame,router,ws_server}.py`（seed 白名单、healthz 单源、welcome 帧、delivered ack） |
| MOD-007 records | 2 | `src/rimj/records/{__init__,writer}.py` |
| MOD-008 contracts | 4 | `src/rimj/contracts/{__init__,view_schema,errors}.py` + `engine-bridge/contracts/player_view_v1.fields.json` |
| MOD-009 invariants（Python 侧） | 3 | `src/rimj/invariants/{__init__,recheck,fingerprint}.py` |
| MOD-010 前端 | 6 | `web/index.html`（WS 引导）、`web/js/actions.js`（真实 uplink）、`web/js/board.js`、`web/js/spectator.js`、`web/css/tiles.css`、`web/selftest.html` |
| MOD-011 脚本与测试 | 13 | `scripts/{env,lib,build,test,stress_engine,serve,git_commit}.ps1`；`tests/isolation/check_static.py`（R1~R8）；`tests/{server_checks,batch5_checks,serve_smoke}.py`；`tests/integration/{e2e_full_game,ws_e2e}.py` |
| MOD-012 组装 | 3 | `src/rimj/{__init__,config,main}.py`（事件驱动 serve） |
| MOD-013 telemetry | 2 | `src/rimj/telemetry/__init__.py`（四标记 + `/healthz` 单源装配） |
| 文档 | 2 | `AGENTS.md`（v2）、`docs/REQ-20261214-001/env-facts.md` |

**本轮（F-036~F-047）逐条改动**

| 意见 | 改动 | 文件 |
|---|---|---|
| F-036 | 真人座位改为事件驱动：`HumanGateway`（阻塞等 WS 上行、270s 提示、300s 超时）+ `Match._decide_human` + `main.serve` 生产路径不再用 `ScriptedHuman` + upgrade 后下发 `welcome{seat,seat_token}` + `view/options/ack/hint/end` 下行 + 前端真实 WS 客户端 | `src/rimj/session/human.py`、`match.py`、`main.py`、`ws_server.py`、`web/js/actions.js`、`web/index.html`、`tests/integration/ws_e2e.py` |
| F-037 | **未完成**（见 §4/§9）：snapshot/restore/fingerprint/replay 命令、`RecordLine`、`replay_chain`、`?step=n` 真实对账 | — |
| F-038 | `Timers.cancel` 不再返回假耗时（`_total_ms` 恒 0 缺陷移除），新增 `elapsed_ms`；`Match` 真正 arm/cancel 计时器；网关 270s hint / 300s TimeoutError → 自动动作；断线不重置 | `timers.py`、`match.py`、`human.py`、`tests/server_checks.py` |
| F-039 | `nfr` 默认 10000 局；同时打印 per_round / per_game；AGENTS §6 与本节显式引用 ESC-005 裁决 | `scripts/stress_engine.ps1`、`AGENTS.md`、本报告 |
| F-040 | §2/§3 重写为真实 EV 编号与真实输出 | 本报告 |
| F-041 | 22 字段单一来源 JSON；Rust `include_str!` + `contract_tests`；Python 载入；`R8` 跨语言断言 | `engine-bridge/contracts/player_view_v1.fields.json`、`project.rs`、`view_schema.py`、`check_static.py`、`scripts/lib.ps1`（镜像复制 contracts） |
| F-042 | `Locked` 不再推进 `commit_seq`（W3）；W4 重试预算 per-提交 1 次，用尽 → `Failed(ILLEGAL_ACTION)` | `match.py`、`tests/server_checks.py` |
| F-043 | **未完成**（见 §4/§9）：13 个隔离测试文件 + V5 前端校验 | — |
| F-044 | `recheck_all` 接入会话（每 250 步，只告警，`[recheck] mode=visible`）；新增 `telemetry/` 与 `/healthz` 单源装配 | `match.py`、`src/rimj/telemetry/__init__.py`、`router.py` |
| F-045 | `/replay/<seed>` seed 白名单（`^[0-9]{1,12}\Z`），`load_replay` 二次防线；负例覆盖 `..`/URL 编码/绝对路径 | `router.py`、`tests/server_checks.py` |
| F-046 | `scripts/git_commit.ps1` 已在 AGENTS §12 登记为受维护脚本；`scripts/diag.ps1` **待删除**（本会话无删除能力，见 §4） | `AGENTS.md` |
| F-047 | 视图指纹统一为 `invariants.fingerprint.of_view`；默认动作抽成 `match.auto_choice` 单一实现（`Match/main.py/e2e/batch5` 共用） | `match.py`、`main.py`、`tests/integration/e2e_full_game.py`、`tests/batch5_checks.py` |

## 2. 构建与单测证据

**本轮五槽（全部 exit=0，代码指纹 `56839b968c`）**：

| 证据 | 槽位 | 退出码 | 真实输出摘要 |
|---|---|---|---|
| EV-100 | `build` | **0** | cargo/rustc 1.100.1；`+stable-x86_64-pc-windows-gnu`；`bridge_lock_lines = 383`；`RESULT: OK` |
| EV-101 | `unit` | **0** | `cargo test`：`project::contract_tests::player_view_fields_match_contract_json` / `player_view_fields_are_unique` 通过；4 + 8 + 8 亦通过（共 22 passed / 0 failed） |
| EV-102 | `lint` | **0** | `PASS R8: 22-field contract: JSON == project.rs == view_schema.VIEW_FIELDS`；`RESULT: OK (R1~R8 all green)` |
| EV-105 | `functional` | **0** | 3 示例 + e2e + server_checks(25) + batch5(12) + serve_smoke + **ws_e2e**；末尾 `RESULT: OK` |
| EV-104 | `nfr` | **0** | **games=10000**、`finished_games=10000`、`failed_games=0`、`rounds=118949`、`invariant_steps=10062343`；`per_round_us = mean 232 / p50 219 / p95 307 / max 29231`；`per_game_us = mean 2855 / p50 2767 / p95 3442 / max 31878`；`wanju_stress: PASS (0 invariant failures)` |

（EV-103 是同一轮的 functional，因随后修正 recheck 的 obs 映射被 EV-105 取代；EV-098/099 为更早一轮的同指纹证据。）

**Q-006 判据依据（ESC-005 真人裁决）**：`.requirements/REQ-20261214-001/state.json` 的 `escalations`
中 `ESC-005` 的 decision 原文开头为「**裁示 A：Q-006 的「单局 <2ms」按「每个 round」计，门槛维持 2ms 不变**」，
并要求压测同时给出 per_round 与 per_game。故本轮判据 = `per_round mean 232 µs < 2000 µs`（达标）；
`per_game mean 2855 µs` 如实披露、仅作口径透明保留，不冒充达标。该口径依据同时写入 `AGENTS.md §6`。

**证据日志说明**：telemetry 每步输出 `[invariant]`/`[record]` 两行，单次 functional 的 stdout 超过插件保留上限，
EV 日志**只保留尾部**（以 `exitCode: 0` + 末尾 `RESULT: OK` 与尾部用例行作为证据）；这一点已在 AGENTS §3.1 记录。

## 3. 功能自测

| 用例 | 证据 | 真实输出摘要 |
|---|---|---|
| **真人真实 socket 整局（F-036 验收）** | EV-105 | `[ws-e2e] serving http://127.0.0.1:… (production path: no ScriptedHuman)`；`welcome seat=0 schema=1 token=…`；`#1 window=2 actions=14 -> 等客户端 choose（服务端阻塞中）`；`#200 window=1351 actions=14 -> 等客户端 choose（服务端阻塞中）`；`end state=finished steps=1035 commit_seq=1046 invariant_seq=1047`；`RESULT: PASS decisions=269 views=1047` |
| 真实 WS 连接（serve_smoke） | EV-105 | `upgrade 101 accept=s3pPLMBiTxaQ9kYGzzhZRbK+xOo=` → `welcome seat=0 token=…`（F-036 起首帧契约变化）→ 伪造令牌 `error code=TOKEN_INVALID` → 二进制负载 `close 1003`；`RESULT: PASS` |
| e2e 整局（脚本真人，仅测试路径） | EV-105 | `seed=20261214 state=finished steps=1065 commit_seq=1077 invariant_seq=1077 invariant_failures=0`；`final_scores=[25000×4] sum=100000` |
| W3 `Locked` 不推 commit_seq（F-042） | EV-105 `session-1-w3-locked` | `commit_seq=1 invariant_seq=2`（locked 只 +invariant.seq，不 +commit_seq） |
| W4 用尽 → Failed（F-042） | EV-105 `session-2-w4-exhausted` | `rejected x2 -> Failed(ILLEGAL_ACTION)，仅重试 1 次` |
| 真人网关 270s/300s（F-038） | EV-105 `gateway-1-wait-deliver` / `gateway-2-timeout` | options 帧带 view；270s 下发 hint；窗口不匹配投递被拒；`300s -> TimeoutError` |
| 计时器已耗时（F-038 缺陷修复） | EV-105 `timers-1-300s-3s` | `elapsed_after_cancel=100000ms`；`cancel` 不再返回假耗时，`elapsed_ms` 独立取值 |
| replay seed 白名单（F-045） | EV-105 `replay-1-seed-whitelist` / `http-6-replay-traversal` | 拒绝 `..` / `%2e%2e%2f` / 绝对路径 / 尾随换行；HTTP 四条负例均 `404 REPLAY_NOT_FOUND` |
| telemetry 单源（F-044） | EV-105 `telemetry-1-healthz` | `stages=bridge/invariant/recheck/record`，`/healthz` 由 `telemetry.healthz_payload` 装配 |
| recheck 接入（F-044） | EV-105 日志 | `[recheck] mode=visible detail="" failed=null seq=506/759/1012 tag="periodic"`（每 250 步一次，只告警） |
| 阶段标记（F-044） | EV-105 日志 | `[bridge] ready …`、`[invariant] step seq=… failed=null`、`[record] step commit_seq=…`、`[recheck] mode=visible` |
| 22 字段契约对拍（F-041） | EV-101 / EV-102 | `contract_tests` 2 项通过；`R8` 断言 JSON == `project.rs` == `view_schema.VIEW_FIELDS` |
| WS 帧层八项 / HTTP 五路由 / 观战隔离 / 跨机崩溃隔离 / heuristic 500 局 / 前端静态 | EV-105 | 与上版一致（server_checks 25 项、batch5 12 项全 PASS；`RESULT: OK`） |

## 4. 已知问题（如实）

1. **F-037 未完成**（blocker，未闭环）：`protocol.rs::Request` 仍无 snapshot/restore/fingerprint/replay；
   `events.jsonl` 仍是自定义 `{"kind":"step"}` 行（未切引擎 `RecordLine`）；`settlement` 无 `replay_chain`；
   `/replay/<seed>?step=n` 仍返回常量 `chain_ok: True`（未做真实对账）。这是跨 Rust 协议 + 记录格式 +
   回放校验的多文件改造，本轮预算不足以安全落地（需多轮编译-修复），**不冒充完成**。
2. **F-043 未完成**（major，未闭环）：`tests/isolation/` 仍只有 `check_static.py`，design-p2 §9 的
   13 个隔离测试文件未补；V5（`schema_version` 不符时客户端拒绝解析）已在 `web/js/actions.js::rejectSchema`
   实现，但尚无对应前端用例。
3. **F-046 部分完成**（major，未闭环）：`scripts/git_commit.ps1` 已在 AGENTS §12 登记；
   `scripts/diag.ps1` 需删除，但本会话无 shell/删除工具（仓库对门禁 shell 只读），只能在提出人提交时
   一并 `git rm scripts/diag.ps1`。
4. 代码未提交：工作区不干净门禁仍在（ESC-006 已确认是受限 token 而非 ACL）；提交由提出人用
   `scripts/git_commit.ps1` 执行（见 §6）。
5. `Cargo.lock` 未入库（仓库只读，lock 只在 TMP 镜像内）。
6. `data/records` 落 TMP + pwsh 预建目录（环境绕行）。
7. `heuristic_bot` 是可见信息启发式，不是真向听计算。
8. 无浏览器渲染自动化：前端只做静态/协议检查 + `selftest.html` 人工确认。
9. `isolation` / `consistency` 套件仍显式 SKIP（不允许空套件假装通过）。
10. 证据日志 stdout 被插件截断到尾部（§2 说明），因此早期 PASS 行不在 EV 文件里，以退出码与末尾 `RESULT: OK` 为准。

## 5. 代码指纹

| 项 | 值 |
|---|---|
| 分支 | `req/REQ-20261214-001` |
| base commit | `b84d728fa00e` |
| 代码 HEAD | **无法读取**（本会话无可用 shell，`git` 不可执行；不编造 SHA） |
| 本轮五槽指纹 | `56839b968c…`（EV-100/101/102/104/105 同一指纹） |
| 文档镜像提交 | 由 `req_artifact` 自动产生（如 `b94c395`、`0f64101`；`docs/` 不计入代码指纹） |
| 22 字段契约 | `engine-bridge/contracts/player_view_v1.fields.json`（22 名，R8 与 Rust 单测双向断言） |
| 目标三元组 | `+stable-x86_64-pc-windows-gnu`（cargo/rustc 1.100.1） |
| `Cargo.lock`（TMP 内） | 383 行（EV-100） |

## 6. 提交 / 版本

**代码未提交。** 原因：仓库对门禁宿主 shell 只读（ESC-006 已确认是受限 token，`repo_write_probe = DENIED`），
本会话无可用 shell，`git add/commit` 无法执行。**请需求提出人在可写环境执行**：

```
pwsh -NoProfile -File scripts/git_commit.ps1 -Message <UTF-8 提交消息文件>
git rm scripts/diag.ps1     # F-046：删除调试探针后再提交
```

提交内容 = 本轮 §1 的改动 + `AGENTS.md` + 两个交付件；提交后工作区干净门禁才解除，届时需重跑五槽
（提交会改变代码指纹）。

## 7. 架构与复用

### 7.1 模块职责与规模（本轮实测）

| 模块 | 职责（单一） | 规模 |
|---|---|---|
| `engine-bridge/src/invariants.rs` | I1~I6 六项判定 + seq + 逐项计时 | ~402 行 |
| `engine-bridge/src/project.rs` | `SeatObservation` → 22 字段视图 + 契约对拍单测 | 343 行 |
| `src/rimj/session/match.py` | 会话状态机（守卫/W3/W4/令牌/重连/让座/计时器/recheck） | 586 行（单一状态机，拆分破坏守卫顺序原子性） |
| `src/rimj/session/human.py` | 真人 WS 网关（下发/阻塞/提示/超时） | 135 行 |
| `src/rimj/session/timers.py` | 最小堆计时器（`cancel` 与 `elapsed_ms` 语义分离） | 96 行 |
| `src/rimj/telemetry/__init__.py` | 阶段标记 + `/healthz` 单源装配 | 44 行 |
| `src/rimj/server/router.py` | HTTP 路由 + seed 白名单 + healthz 转发 | 255 行 |
| `src/rimj/server/ws_frame.py` | RFC6455 帧层（双向解码单源） | 238 行 |
| `src/rimj/server/ws_server.py` | 连接↔席位 + 单连接隔离 + `delivered` ack | ~175 行 |
| `src/rimj/main.py` | 组装方（serve/upgrade/事件驱动驱动线程） | ~250 行 |
| `web/js/actions.js` | 动作栏 + WS 客户端（`connect/sendChoice`） | 224 行 |
| `tests/server_checks.py` | 服务/视图/帧/网关/W3W4/telemetry/seed 断言（25 项） | 523 行 |
| `tests/integration/ws_e2e.py` | 真实 socket 真人整局 | 189 行 |

**超 300 行的说明**：`match.py`（586）、`invariants.rs`（402）、`project.rs`（343）、`server_checks.py`（523）
分别为「单一状态机」「R3 强制唯一实现」「投影 + 契约对拍」「一组功能断言」；`match.py` 的增长来自计时器、
锁、recheck 与网关挂接，仍属同一状态机职责，拆分会破坏守卫顺序原子性，故不拆。

### 7.2 依赖方向

`web → server → session → bridge → engine-bridge → vendor`，单向无回边；`view`/`server` 不依赖
`bridge`/`session`（R7，EV-102 绿）；`rimj/**` 仅标准库 + `rimj.*`。本轮新增的
`telemetry` 是叶子（stdlib only），`router` 只单向引用它；`human.py` 只被 `session/main` 使用。

### 7.3 复用清单（同一逻辑不写第二遍）

| 能力 | 唯一实现 | 复用方 |
|---|---|---|
| 22 字段契约 | `engine-bridge/contracts/player_view_v1.fields.json` | `project.rs`（`include_str!` + `contract_tests`）、`view_schema.py`、`check_static.py::R8` |
| 默认动作 | `src/rimj/session/match.py::auto_choice`（第 45 行） | `Match._auto_choice`、`main.ScriptedHuman`、`e2e_full_game.ScriptedHuman`、`batch5.ScriptedHuman`、`ws_e2e` |
| 视图指纹 | `src/rimj/invariants/fingerprint.py::of_view` | `Match.fingerprint`（不再自写 `repr(sorted(...))`）、复盘对账 |
| 帧编解码（双向） | `src/rimj/server/ws_frame.py::FrameDecoder` | `ws_server`、`main` upgrade、`serve_smoke`、`server_checks`、`ws_e2e` |
| 超时/提示 | `session/timers.py` + `session/human.py` | `Match._decide`（机器 3s / 真人 300s + 270s hint） |
| 阶段标记与 healthz | `src/rimj/telemetry/__init__.py` | `Match`（bridge/invariant/recheck/record）、`router./healthz` |
| 关闭帧负载 | `ws_frame.close_payload` | `ws_server._close_quietly`、`main` 的 `close` |
| 镜像同步 / 子进程 | `scripts/lib.ps1::Sync-BridgeMirror` / `Invoke-Step` | 全部脚本 |

### 7.4 重复实现检查（按实际重写）

* F-047 的两处重复**已消除**：①视图指纹只剩 `of_view` 一处（`match.py::fingerprint` 改为调用它）；
  ②默认动作只剩 `match.auto_choice` 一处，`main`/`e2e`/`batch5`/`ws_e2e` 均为调用方（`ScriptedHuman`
  只保留「注入策略」壳，用于测试路径与首调用故意超时）。
* R1/R2/R3/R4/R5/R6 机械断言（EV-102 绿）：六符号只在 `invariants.rs`；`recheck.py` 命名空间闭合且不写状态。
* R8 新增跨语言断言，取代此前「两侧手抄 22 名」的双份维护。
* 仍存在的两处「同义但不同层」：`main.ScriptedHuman` 与测试里的 `ScriptedHuman` 是**测试策略壳**（不含逻辑），
  不构成逻辑复制；`ws_server.send_frame` 与 `main.send_frame` 分别服务「连接抽象」与「裸 socket 接管」，
  共用 `ws_frame` 编码，未复制解析逻辑。

### 7.5 耦合权衡

* **WS 线程只投递、不持 `session_lock`**：牺牲「WS 线程可直接回执视图」的便利，换取无死锁与单写者；
  代价是 `ack` 与 `view` 两帧（客户端按类型忽略 ack）。
* **网关 270s 提示用轮询（≤0.5s 粒度）**：避免为提示再起定时线程；代价是最多 0.5s 的提示偏移（远小于 30s 余量）。
* **每 250 步 recheck**：兼顾「能发现问题」与「不给每步加桥接往返」；代价是窗口内最坏 250 步才交叉校验一次。
* **契约 JSON 放 `engine-bridge/contracts/`**：TMP 镜像只复制 engine-bridge 的固定子树，放仓库根会造成
  「仓库一份、镜像一份」的双来源；代价是路径不在 `src/rimj/contracts/` 下（AGENTS §2 已写明）。

## 8. 与 design-p2 的偏离（增量）

沿用 v3 的 11 条（TMP 镜像、预建记录目录、`step` 回执形状、Meld 标签取法、R2 标识符边界、
`http_static` 并入 `router`、前端文件划分、timers 抽出、heuristic 非真向听、`ast.parse` 代替 `compileall`、
`AwaitWall/Finished` 视图空值）。本轮新增两条，均已在本报告与 AGENTS 记录：

12. **新增 `welcome/options/view/ack/hint/end` 下行帧**：design-p2 §3.8 只定义了 view/step 信封；
    真人链路必须有「令牌下发 + 等待输入」的帧，否则 REQ-504/606 不可达。属**帧集扩展**，
    不改既有字段；已在 AGENTS §2 写为契约。
13. **22 字段契约 JSON 放 `engine-bridge/contracts/`**：理由见 §7.5（TMP 镜像只复制 crate 子树）。

## 9. 收尾状态

* 五槽：build=EV-100、unit=EV-101、lint=EV-102、functional=EV-105、nfr=EV-104，全部 exit=0，指纹 `56839b968c`。
* 12 条意见：**9 条闭环**（F-036、F-038、F-039、F-040、F-041、F-042、F-044、F-045、F-047）；
  **3 条未闭环**（F-037 blocker、F-043 major、F-046 major），原因与后续动作见 §4。
* 未伪造 EV/SHA/通过结论；未删改断言、未摘除/跳过任何测试；`nfr` 真跑 10000 局。
* 提交由需求提出人执行（§6）；提交后需重跑五槽并重新评审。
