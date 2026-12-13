# 开发报告 — REQ-20261214-001 日麻规则引擎（riichi-engine）

分支 `req/REQ-20261214-001`，base commit `b84d728fa00e`。本版为**代码评审第 2 轮返工（v5）**：
F-037（blocker）、F-043（major）、F-046（major）按验收要求落地，12 条评审意见全部闭环。

## 1. 变更文件

按 MOD 分组（约 85 个新增/修改文件）：

| MOD | 数量 | 关键文件 |
|---|---|---|
| MOD-001 引擎宿主（Rust `riichi-bridge`） | 20 | `invariants.rs`（I1~I6 唯一实现）、`project.rs`（22 字段投影 + 契约对拍单测）、`driver.rs`（窗口原语/Locked + `changes` 透出）、`protocol.rs`（+snapshot/restore/fingerprint/replay）、`snapshot.rs`、`record_out.rs`、`main.rs`（RecordBook / 复盘命令）、`wallgen.rs`、`actparse.rs`、`errors.rs`、`clock.rs`；`contracts/player_view_v1.fields.json` |
| MOD-002 bridge | 2 | `src/rimj/bridge/{__init__,client}.py`（+snapshot/restore/fingerprint/replay） |
| MOD-003 session | 4 | `session/{match,timers,human}.py`（快照/恢复、replay_chain、计时器、WS 网关） |
| MOD-004 bots | 5 | `bots/*`（未改） |
| MOD-005 server | 4 | `server/{ws_frame,router,ws_server}.py`（seed 白名单、healthz 单源、welcome/ack、**复盘对账注入点**） |
| MOD-007 records | 2 | `records/writer.py`（`append_line` 原样写引擎行、`write_snapshot`） |
| MOD-008 contracts | 4 | `contracts/{view_schema,errors}.py` + 契约 JSON |
| MOD-009 invariants | 3 | `invariants/{recheck,fingerprint}.py` |
| MOD-010 前端 | 6 | `web/index.html`、`web/js/actions.js`（真实 WS 上行 + V5 拒绝分支）、`board.js`、`spectator.js`、`tiles.css`、`selftest.html` |
| MOD-011 脚本与测试 | 16 | `scripts/{env,lib,build,test,stress_engine,serve,git_commit}.ps1`；`tests/isolation/{check_static.py,run_isolation.py,test_v1..v5,test_u1..u6}`（**13 个隔离测试文件**）；`tests/{server_checks,batch5_checks,serve_smoke}.py`；`tests/integration/{e2e_full_game,ws_e2e,snapshot_replay_case}.py` |
| MOD-012 组装 | 3 | `src/rimj/{__init__,config,main}.py`（事件驱动 serve + `make_replay_verifier`） |
| MOD-013 telemetry | 2 | `src/rimj/telemetry/__init__.py` |
| 文档 | 2 | `AGENTS.md`（v3）、`docs/REQ-20261214-001/env-facts.md` |

**本轮（F-037 / F-043 / F-046）改动**

| 意见 | 改动 | 文件 |
|---|---|---|
| F-037-1 桥接命令 | 新增 `Request::{Snapshot,Restore,Fingerprint,Replay}`（`protocol.rs:51/57/65/69`）；`main.rs:332/339/383/393` 接线；`RecordBook`（`main.rs:24`）产出引擎 `RecordLine` 与 `replay_chain` | `protocol.rs`、`main.rs`、`driver.rs`（`changes` 透出） |
| F-037-2 RecordLine | 每步回执带 `records:[received_line, processed_line]`（`record::codec::encode_line` 原文）；`ready` 带 header 行；Python `writer.append_line` 原样追加 | `main.rs`、`match.py::_record_step/_record_lines`、`writer.py` |
| F-037-3 replay_chain | 每步 `chain:{n,digest}`（`record_out::append_processed` + `chain_step`），settlement 写 `{algo:"sha256-chain",tip,steps:[{n,digest,state}]}` | `main.rs::RecordBook::append`、`match.py::_record_step/_finish` |
| F-037-4 `?step=n` 对账 | 移除硬编码 `chain_ok:True`；`main.make_replay_verifier`（`main.py:154`）起独立桥接重放并与 `replay_chain` 比对；不符 → 422 `REPLAY_MISMATCH`，旧记录 → `chain_state:"absent"` | `main.py`、`router.py:225~258` |
| F-037-5 restore 用例 | `Match.snapshot_to/restore_from`（`match.py:587/602`）；测试跑到 300 步 → snapshot → **关桥接进程** → 新进程 restore（摘要必须命中）→ 续打终局，点数与不中断路径逐项相等 | `match.py`、`tests/integration/snapshot_replay_case.py` |
| F-037-6 replay 用例 | 首/中/末三个跳转点：状态指纹 + 链环摘要双对账；同一函数 `make_replay_verifier` 也被 HTTP 使用 | `tests/integration/snapshot_replay_case.py` |
| F-043 隔离测试 | 新增 13 个 `tests/isolation/test_*.py`（V1~V5 / U1~U6）+ `run_isolation.py` 聚合器，接入 `lint` 槽；V5 前端用源码级可执行断言 | `tests/isolation/*`、`scripts/test.ps1` |
| F-046 调试残留 | `scripts/git_commit.ps1` 登记为受维护脚本（AGENTS §12）；`scripts/diag.ps1` 由提出人提交时 `git rm` | `AGENTS.md` |

## 2. 构建与单测证据

**本轮五槽（全部 exit=0，代码指纹 `650d96e978`）**：

| 证据 | 槽位 | 退出码 | 真实输出摘要 |
|---|---|---|---|
| EV-114 | `build` | **0** | cargo/rustc 1.100.1；`+stable-x86_64-pc-windows-gnu`；`RESULT: OK` |
| EV-115 | `unit` | **0** | `cargo test` 全通过（含 `project::contract_tests` 2 项） |
| EV-116 | `lint` | **0** | `RESULT: OK (R1~R8 all green)`；`RESULT: OK (13 isolation tests)` |
| EV-117 | `functional` | **0** | 3 示例 + e2e + server_checks + batch5 + serve_smoke + ws_e2e + **snapshot-replay**；末尾 `RESULT: OK` |
| EV-118 | `nfr` | **0** | **games=10000**、finished=10000、failed=0、rounds=118949、invariant_steps=10062343；`per_round mean 228µs / p95 298µs`；`per_game mean 2798µs / p95 3394µs`；`wanju_stress: PASS` |

**Q-006 判据依据（ESC-005 真人裁决）**：`.requirements/REQ-20261214-001/state.json` 的 `escalations`
中 `ESC-005` 的 decision 原文开头为「**裁示 A：Q-006 的「单局 <2ms」按「每个 round」计，门槛维持 2ms 不变**」，
并要求压测同时给出 per_round 与 per_game。故判据 = `per_round mean 228 µs < 2000 µs`（达标）；
`per_game mean 2798 µs` 如实披露、仅作口径透明保留。

## 3. 功能自测

| 用例 | 证据 | 真实输出摘要 |
|---|---|---|
| **快照恢复（REQ-902）** | EV-117 | `[restore] final_scores restored=[25000,25000,25000,25000] baseline=[25000,25000,25000,25000] equal=True invariant_failures=0`；快照在 300 步落盘 → 桥接进程被关闭 → 新进程 restore，`digest_after == digest_before` 断言通过（测试 exit=0） |
| **复盘三跳转点（REQ-703 / U4）** | EV-117 | `[replay] step=1 ok=True state=75c5851096939544 chain=3146d317a2d75cef`；`[replay] step=539 ok=True state=edbf3c329ad0d66f chain=436f249097ba15dd`；`[replay] step=1078 ok=True state=34e59a0add0e0612 chain=7ca15d1affb69b99`；`[replay] RESULT: PASS` |
| HTTP 对账同源 | EV-117 | `[replay-http] seed=20261214 step=1/539/1078 chain_ok=True`（`make_replay_verifier` = `/replay/<seed>?step=n` 后端） |
| events.jsonl = 引擎 RecordLine | EV-117 | `[record] first_line={"header": {"config": {"mode": "four_player", "length": "hanchan", …}}}`；`[record] replay_chain algo=sha256-chain steps=1078 tip=7ca15d1affb69b99…` |
| `?step` 不硬编码 | EV-117 `http-7-replay-chain` | 无 verifier/旧记录 → `chain_ok:false, chain_state:"absent"`；越界 step → 422 `REPLAY_MISMATCH` |
| **真人真实 socket 整局（F-036 回归）** | EV-117 | `[ws-e2e] RESULT: PASS decisions=269 views=1047`（未回退） |
| 隔离断言 13 项（F-043） | EV-116 | `PASS test_v1_no_opponent_hand.py` … `PASS test_v5_client_reject.py`；`RESULT: OK (13 isolation tests)` |
| WS 帧层/HTTP/观战/崩溃隔离/前端静态 | EV-117 | server_checks（含新增 http-7）、batch5（12 项）、serve_smoke 全 PASS |

## 4. 已知问题（如实）

1. **代码未提交**：仓库对门禁 shell 只读（ESC-006 已确认是受限 token，`repo_write_probe = DENIED`），
   本会话无可用 shell；由提出人用 `scripts/git_commit.ps1` 提交，并 `git rm scripts/diag.ps1`（F-046 尾项）。
   提交会改变代码指纹，需重跑五槽。
2. `Cargo.lock` 未入库（仓库只读，lock 只在 TMP 镜像内）。
3. `data/records` 与 `snapshot.json` 落 TMP + pwsh 预建目录（环境绕行）。
4. `heuristic_bot` 是可见信息启发式，不是真向听计算。
5. 无浏览器渲染自动化：前端只做静态/协议检查 + `selftest.html` 人工确认；V5 前端校验采用
   **源码级可执行断言**（`tests/isolation/test_v5_client_reject.py`）——本环境无 shell/浏览器，
   这是能执行且有意义的替代方案（断言常量同源、拒绝分支存在、拒绝分支内不渲染）。
6. `isolation` / `consistency` **套件**仍显式 SKIP；但 design-p2 §9 的 V1~V5 / U1~U6 共 13 项
   已由 `run_isolation.py` 接入 `lint` 槽（非 SKIP，EV-116 可核）。
7. 证据日志 stdout 被插件截断到尾部（以 `exitCode` 与末尾 `RESULT: OK` 为准）。

## 5. 代码指纹

| 项 | 值 |
|---|---|
| 分支 | `req/REQ-20261214-001` |
| base commit | `b84d728fa00e` |
| 代码 HEAD | **无法读取**（本会话无可用 shell，`git` 不可执行；不编造 SHA） |
| 本轮五槽指纹 | `650d96e978…`（EV-114~EV-118 一致） |
| 文档镜像提交 | 由 `req_artifact` 自动产生（如 `02cd515` 等；`docs/` 不计入代码指纹） |
| 22 字段契约 | `engine-bridge/contracts/player_view_v1.fields.json`（R8 + Rust `contract_tests` 双向断言） |
| 记录/复盘契约 | `events.jsonl`=引擎 `RecordLine`；`replay_chain{algo,tip,steps[{n,digest,state}]}`；`snapshot.json` 摘要命中才恢复 |
| 目标三元组 | `+stable-x86_64-pc-windows-gnu`（cargo/rustc 1.100.1） |

## 6. 提交 / 版本

**代码未提交**（同上）。提交内容 = 本轮 §1 的全部改动 + `AGENTS.md` + 两个交付件；同时
`git rm scripts/diag.ps1`。提交后重跑五槽（指纹变化）即可请求评审。

## 7. 架构与复用

### 7.1 模块职责与规模（本轮实测）

| 模块 | 职责（单一） | 规模 |
|---|---|---|
| `engine-bridge/src/invariants.rs` | I1~I6 六项判定 + seq + 逐项计时 | ~402 行 |
| `engine-bridge/src/project.rs` | 22 字段投影 + 契约对拍单测 | 343 行 |
| `engine-bridge/src/main.rs` | stdio 循环 + 记录簿 + 快照/恢复/指纹/复盘命令 | ~570 行（进程入口，命令派发集中；拆开会让「一步 = 一对记录行」的原子性散落） |
| `engine-bridge/src/driver.rs` | 窗口原语 + 校验 + `changes` 透出 | ~270 行 |
| `src/rimj/session/match.py` | 会话状态机（守卫/W3/W4/令牌/重连/让座/计时器/recheck/快照恢复） | ~640 行（单一状态机，拆分破坏守卫顺序原子性） |
| `src/rimj/session/human.py` | 真人 WS 网关 | 135 行 |
| `src/rimj/server/router.py` | HTTP 路由 + seed 白名单 + 复盘对账注入点 | ~290 行 |
| `src/rimj/main.py` | 组装方 + `make_replay_verifier` | ~260 行 |
| `tests/integration/snapshot_replay_case.py` | 快照恢复 + 复盘对账 | ~165 行 |
| `tests/isolation/*`（13 文件 + 聚合器） | V1~V5 / U1~U6 隔离断言 | 每文件 25~50 行 |
| `tests/server_checks.py` | 功能断言集合（含 http-7） | ~530 行 |

**超 300 行说明**：`match.py`（状态机）、`invariants.rs`（R3 强制唯一实现）、`main.rs`（协议派发入口，
记录簿与命令处理同属「一条请求 = 一次状态迁移」的原子边界）、`project.rs`（投影 + 契约对拍）、
`server_checks.py`（断言集合）均为单一职责；拆分会引入跨文件的状态交接，不加。

### 7.2 依赖方向

`web → server → session → bridge → engine-bridge → vendor`，单向无回边；`view`/`server` 不依赖
`bridge`/`session`（R7，EV-116 绿）；`rimj/**` 仅标准库 + `rimj.*`。本轮 `main.make_replay_verifier`
在组装层起**独立** BridgeClient（不与对局客户端共享单飞锁），`router` 只经注入的 `replay_verifier`
回调使用它，未把 bridge 依赖下沉到 server 层。

### 7.3 复用清单

| 能力 | 唯一实现 | 复用方 |
|---|---|---|
| 22 字段契约 | `engine-bridge/contracts/player_view_v1.fields.json` | `project.rs`（`include_str!`+`contract_tests`）、`view_schema.py`、`check_static.py::R8` |
| 状态指纹 | `snapshot::digest` → `record_out::digest_of` | `snapshot` 回执、每步 `digest`、`replay` 的 `state` 对账 |
| 链环摘要 | `record_out::append_processed` + `chain_step` | `RecordBook::append`（落盘时）、`Request::Replay`（重放时）——同一套原语两处调用，口径必然一致 |
| 引擎记录行 | `riichi_mahjong::record::codec::encode_line` | `RecordBook::reset/append`；Python 只 `writer.append_line` 原样落盘 |
| 快照捕获/恢复 | `snapshot::capture` / `snapshot::restore` | `Request::Snapshot` / `Request::Restore` |
| 默认动作 | `match.auto_choice` | `Match._auto_choice`、`main.ScriptedHuman`、e2e/batch5/ws_e2e/snapshot_replay 的 `ScriptedHuman` |
| 视图指纹 | `invariants.fingerprint.of_view` | `Match.fingerprint`、复盘对账 |
| 帧编解码 | `ws_frame.FrameDecoder`（双向单源） | `ws_server`、`main`、`serve_smoke`、`server_checks`、`ws_e2e` |
| 计时/提示 | `timers.py` + `human.py` | `Match._decide` |
| 阶段标记/healthz | `telemetry` | `Match`、`router./healthz` |
| 隔离测试聚合 | `tests/isolation/run_isolation.py` | `scripts/test.ps1 -Suite static` |

### 7.4 重复实现检查

* F-047 的两处重复已消除（视图指纹只剩 `of_view`；默认动作只剩 `auto_choice`），本轮未新增重复：
  `snapshot`/`restore`/`replay` 三个命令都复用 `snapshot.rs`/`record_out.rs`/引擎 `record` codec，
  没有第二套摘要或第二套记录格式。
* `RecordBook::append` 与 `Request::Replay` 都走 `append_processed`+`chain_step`：重放用的是**同一原语**
  对同一份记录行重算，因此链摘要一致性是构造保证，而不是两处约定。
* R1~R8 机械断言（EV-116 绿），13 个隔离断言（EV-116 绿）。

### 7.5 耦合权衡

* **`restore` 传路径而非内联 state**：协议单行 ≤4096，GameState JSON 远超此限；传路径换来命令可解析，
  代价是桥接需要读文件（同用户、只读打开）。
* **`replay` 的 `step` = 第 n 个 `message_processed`**：与 `replay_chain` 一一对应，便于「三跳转点」对账；
  代价是 HTTP 的 `n` 不再是 JSONL 行号（AGENTS §2 已写明）。
* **每 50 步全量快照**：恢复点足够新，代价是每局约 20 次 `snapshot.json` 原子写（文件小、写放大可忽略）。
* **复盘验证起独立桥接进程**：不与对局抢单飞锁、互不阻塞；代价是每次验证多一次进程启动（约 100ms）。

## 8. 与 design-p2 的偏离（增量，接 v4 的 11 条）

12. **新增 `welcome/options/view/ack/hint/end` 下行帧**（F-036 需要，帧集扩展，不改既有字段）。
13. **22 字段契约 JSON 放 `engine-bridge/contracts/`**（TMP 镜像只复制 crate 子树，避免双来源）。
14. **`restore` 用 `path` + `seed` 而非内联 `state`**：受协议单行 ≤4096 约束；语义等价（摘要校验不变）。
15. **`/replay?step=n` 的 n 定义为「第 n 个 message_processed」**：与 `replay_chain` 可对账；
    旧记录缺链时如实标 `absent`（design §5.3 已允许「缺 replay_chain 走 chain=absent」）。

## 9. 收尾状态

* 五槽：build=EV-114、unit=EV-115、lint=EV-116、functional=EV-117、nfr=EV-118，全部 exit=0，指纹 `650d96e978`。
* 12 条评审意见：**全部闭环**（F-036/F-037/F-038/F-039/F-040/F-041/F-042/F-043/F-044/F-045/F-046/F-047）。
* 未伪造 EV/SHA/通过结论；未删改断言、未摘除/跳过任何测试；nfr 真跑 10000 局；
  restore/replay 的结论来自真实桥接进程与真实记录文件。
* 提交由需求提出人执行（§6），并请 `git rm scripts/diag.ps1`；提交后重跑五槽再请求评审。
