# AGENTS.md — riichi-engine（REQ-20261214-001）

> 面向后续 AI 编码者。**先读 §1、§2 与 §3**：架构边界与执行环境都有反直觉事实，不知道会白烧几小时。

## 1. 项目概览

日麻（立直麻将）规则服务器：Rust 引擎宿主（`engine-bridge`）+ Python 3.12 会话服务（`src/rimj/`）
+ 纯 CSS/JS 前端（`web/`）。四座位 = 1 真人 + 3 机器，支持观战（跟随/上帝/复盘）与终局复盘。

* 引擎：`vendor/riichi-mahjong`（**只读，零写入**）：算番、向听、事件溯源、单座位投影。
* 自研部分**不碰**判定与算番：一切规则裁决由引擎承担（禁止自研役种）。
* 确定性：同 `(seed, rules, actions)` 必得同一状态（`state_fp` 一致）。

## 2. 架构与插件契约

依赖方向（单向，无回边）：`web → server → session → bridge → engine-bridge → vendor`。

| 模块 | 职责（单一） | 对外接口 / 契约 |
|---|---|---|
| `engine-bridge`（Rust） | 规则裁决唯一宿主：窗口原语、每步 I1~I6、22 字段投影、牌山、**快照/恢复/指纹/复盘**、记录行 | stdio JSONL：`new_game/wall/submit/view/options/snapshot/restore/fingerprint/replay` + `{t,status,next,invariant,digest,records,chain}` 信封；错误码只在 `errors.rs` |
| `engine-bridge/contracts/player_view_v1.fields.json` | 22 字段名 + 顺序的**单一来源** | Rust `project.rs::PLAYER_VIEW_FIELDS` 编译期 `include_str!` 并 `contract_tests` 对拍；Python 运行时读取；`R8` 跨语言断言 |
| `src/rimj/contracts/` | 帧契约、错误码表、22 字段白名单 | `view_schema.py`（从契约 JSON 载入 `VIEW_FIELDS`）、`errors.py` |
| `src/rimj/bridge/client.py` | JSONL 子进程客户端（单飞锁 + 读线程） | `start/new_game/wall/submit/view/options/snapshot/restore/fingerprint/replay` |
| `src/rimj/session/match.py` | 会话状态机（窗口守卫顺序 / W3 / W4 / 令牌 / 重连 / 让座 / 计时器 / recheck / 快照恢复） | `advance/run_session/submit_choice/reconnect/lock_godmode/snapshot_to/restore_from`；`session_lock` 串行化 |
| `src/rimj/session/human.py` | 真人 WS 网关：下发 options → 阻塞等上行（270s 提示、300s 超时） | `bind/unbind/emit/wait_choice/deliver/pending_for` |
| `src/rimj/session/timers.py` | 最小堆计时器（真人 300s / 机器 3s） | `arm/arm_for_seat/cancel/elapsed_ms/remaining_ms/reconnect_remaining_ms/due` |
| `src/rimj/server/` | HTTP 路由、RFC6455 帧层、连接↔席位、**复盘对账注入点** | `RimjHttpServer(replay_verifier=…)`、`make_upgrade_handler`、`ws_server.WsServer` |
| `src/rimj/telemetry/` | 阶段标记日志 + `/healthz` 字段装配（单一来源） | `STAGE_TAGS`、`emit(stage,...)`、`healthz_payload(provider, config)` |
| `src/rimj/records/writer.py` | `events.jsonl`（引擎 `RecordLine` 原文）+ `meta/settlement/snapshot`（原子写） | `append_line/write_meta/write_settlement/write_snapshot` |
| `web/` | 渲染与交互（只吃 22 字段 + UIModel） | `RimjBoard.renderView`、`RimjActions.connect/sendChoice` |

**WS 下行帧契约**：`welcome{seat,seat_token,schema_version}` → `options{window,seat,actions,deadline_ms,view}`
→ `view{commit_seq,data}` / `ack{window}` / `hint{remaining_ms}` / `error{code}` / `end{state,...}`；
上行只有 `choose{window,seat_token,action|choice_index}` 与 `reconnect`。

**记录 / 复盘契约**：
* `events.jsonl` = 引擎 `RecordLine` JSONL：首行 `{"header":{...}}`，其后 `message_received`/`message_processed` 双行对（桥接 `record::codec::encode_line` 原文，Python 只追加不改写）。
* `settlement.json.replay_chain = {algo:"sha256-chain", tip, steps:[{n, digest, state}]}`：`digest` 是链环摘要（`record_out::append_processed`+`chain_step`），`state` 是该步状态指纹（`snapshot::digest`）。
* `snapshot.json = {commit_seq, round_index, digest, state, captured_at}`；`restore` 必须命中 `expect_digest`，且请求带 `seed`（单行 ≤4096，故传路径而非内联 state）。
* `GET /replay/<seed>?step=n`（n = 第 n 个 `message_processed`，1..len(chain)）真实重放并比对：状态指纹不符或链环不符 → **422 `REPLAY_MISMATCH`**；旧记录/未接桥接 → `chain_ok:false, chain_state:"absent"`（**绝不硬编码 True**）。

契约硬边界：①`invariant{}` 只由 Rust 产出，Python 只读 `failed` 执行中止，**永不**下发浏览器；
②22 字段只有契约 JSON 一个来源；③升级后由 `make_upgrade_handler` 接管裸 socket（`rbufsize=0`），
帧编解码只有 `ws_frame.py` 一份实现。

## 3. 环境冻结事实（最重要）

### 3.1 `req_verify` 是唯一执行通道

**你自己的 shell 不可用**（`sandbox-local: windows-acl workspace grant failed: Win32 5`）。
用 `req_verify(names=["build"|"unit"|"lint"|"functional"|"nfr"])`；日志在
`.requirements/REQ-20261214-001/evidence/EV-*-*.log`。**注意：stdout 过长时插件只保留尾部**，
早期 PASS 行可能被截掉——以 `exitCode: 0` + 末尾 `RESULT: OK` 为准；需要逐条真值的断言
应把证据行写到 stderr（stderr 段完整保留）。

### 3.2 宿主 shell 的四条硬约束（已在 `scripts/lib.ps1` 封装）

1. 对 `D:\majiang` 全树只读：`CARGO_TARGET_DIR` 落 TMP、构建走 TMP 镜像（只复制
   `engine-bridge/{Cargo.toml,src,tests,examples,contracts}` + `vendor`）。
2. 禁止用命名管道捕获子进程输出：必须 `.NET Process` + `Redirect*=false`。
3. `Start-Process -PassThru` 的 `ExitCode` 恒为 null：要退出码用 `.NET Process`。
4. 被赋值接收的 PowerShell 函数会吞掉 `Write-Output`：日志一律 `[Console]::Out.WriteLine`。

### 3.3 Python 不能创建目录 & 写权限未生效

`os.makedirs` 被拒（`WinError 5`）：`test.ps1` 预建 `rimj-records/<seed>`、`rimj-checks/replays/<seed>`。
`build.ps1` 每次打印 `repo_write_probe = DENIED` → `Cargo.lock` 未入库、`data/records` 落 TMP。
提交由需求提出人在可写环境执行（§12 的 `scripts/git_commit.ps1`）。

## 4. 技术栈（冻结，不得偏离）

| 层 | 技术 | 约束 |
|---|---|---|
| 引擎 | Rust `vendor/riichi-mahjong` | `+stable-x86_64-pc-windows-gnu`（不用 MSVC）；vendor 零写入 |
| 桥接 | Rust crate `riichi-bridge` | 仅 `serde`/`serde_json`/`sha2` + path 依赖 vendor；不新增 crates.io 依赖 |
| 会话/服务 | Python 3.12 | **仅标准库**（禁 fastapi/uvicorn/websockets/pydantic/anyio） |
| 前端 | 纯 HTML/CSS/JS | 无框架、无图片、无第三方脚本；原生 WebSocket |
| 协议 | mjai JSONL over stdio | 单行 ≤4096 字节、UTF-8、无缩进；`invariant{}` 不出浏览器 |

## 5. 目录与入口

```
engine-bridge/ src/ tests/ examples/ contracts/player_view_v1.fields.json
src/rimj/ contracts/ bridge/ session/{match,timers,human}.py view/ server/
          bots/ records/ telemetry/ invariants/ main.py
web/ css/tiles.css js/{board,actions,spectator}.js index.html selftest.html
scripts/ env.ps1 lib.ps1 build.ps1 test.ps1 stress_engine.ps1 serve.ps1 git_commit.ps1
tests/ isolation/{check_static.py,run_isolation.py,test_v1..v5,test_u1..u6}
       server_checks.py batch5_checks.py serve_smoke.py
       integration/{e2e_full_game.py,ws_e2e.py,snapshot_replay_case.py}
docs/REQ-20261214-001/  .requirements/REQ-20261214-001/
```

入口：`python -X utf8 -m rimj.main --port 8765 --seed 20261214 --preset majsoul --players human,random,random,random`
（或 `scripts/serve.ps1`）；构建 `scripts/build.ps1`；测试 `scripts/test.ps1 -Suite {static|unit|functional}`。

## 6. 构建与测试（五类门禁）

| 槽位 | 真实命令（宿主 shell 内执行） |
|---|---|
| `build` | `pwsh -NoProfile -File scripts/build.ps1` → `cargo build --release --offline`（`+stable-x86_64-pc-windows-gnu`，TMP 镜像） |
| `unit` | `pwsh -NoProfile -File scripts/test.ps1 -Suite unit` → `cargo test --offline --all-features` |
| `lint` | `pwsh -NoProfile -File scripts/test.ps1 -Suite static`（`check_static.py` R1~R8 + `run_isolation.py` 13 项，见 `test.ps1:51`） |
| `functional` | `pwsh -NoProfile -File scripts/test.ps1 -Suite functional`（含 `serve_smoke`、`ws_e2e`、`snapshot_replay_case`） |
| `nfr` | `pwsh -NoProfile -File scripts/stress_engine.ps1`（默认 **10000 局**，判据 `basis=round`、门槛 2000 µs） |

* `functional` 依次跑：3 个 Rust 示例 + e2e 整局 + `server_checks.py` + `batch5_checks.py` +
  `serve_smoke.py` + `tests/integration/ws_e2e.py`（真实 socket 真人整局）+
  `tests/integration/snapshot_replay_case.py`（快照恢复 + 复盘三跳转点对账）。
* `isolation` / `consistency` 仍显式 SKIP（不允许空套件假装通过）。
* 引擎自带基线（271 项）：`scripts/build.ps1 -Task baseline`。
* **Q-006 判据口径（F-050 可追溯）**：见 `.requirements/REQ-20261214-001/state.json` 的
  `escalations` 中 `ESC-005`，其 `decision` 开头为「**裁示 A：Q-006 的「单局 <2ms」按「每个 round」计，
  门槛维持 2ms 不变**」；判据为 **per_round mean < 2000 µs**，压测同时打印 `per_round` 与 `per_game`
  两组数字（`per_game` 仅作口径透明保留，不作为判据）。

## 7. 三条不可违反的红线

1. **I1~I6 每步全量、唯一实现**：只允许 `engine-bridge/src/invariants.rs`
   （`INVARIANTS_I1_I6`/`check_all`/`InvariantReport`/`InvariantFailure`/`CheckTiming`/`INVARIANT_SOURCE`）；
   Python 只有 `recheck_*`（可见版 I1~I5）。频度：每次 `accepted`/`locked` 都跑，不降频、不抽样。
2. **`invariant{}` 单一来源**：Rust 产出，Python 只读不裁决；永不进浏览器。
3. **超时口径**：真人 300s（270s 提示）、机器 3s；断线不单独计时、按已耗时扣减不重置；无座位接管。

## 8. 编码约束

* 依赖方向：`view`/`server` **不得** import `rimj.bridge`/`rimj.session`（R7 断言）；
  `rimj/**` 只 import 标准库与 `rimj.*`。
* 锁序固定：`session_lock → timers → writer`；`client_lock` 只在持有 `session_lock` 内获取；
  **WS 线程不得持 `session_lock` 等待**（网关只投递，动作由会话线程提交）。
* 契约单一来源：22 字段只有 `engine-bridge/contracts/player_view_v1.fields.json`；错误码只在 `contracts/errors.py`。
* `recheck.py` 命名空间闭合（只 `RECHECK_ITEMS`/`RECHECK_MODE`/`RecheckReport`/`recheck_i1..i5`/`recheck_all`/`__all__`）。
* 单文件 >300 行或单函数 >60 行需先说明拆分理由；记录写失败 → 终止性 `RECORD_WRITE_FAILED`。

## 9. 扩展点与常见修改路径

| 想做什么 | 改哪里 |
|---|---|
| 新增合法动作 | `engine-bridge/src/actparse.rs` + 引擎 `Action`；**不要**在 Python 侧解析牌面 |
| 新增/删除视图字段 | 先改契约 JSON，再改 `project.rs` 与 `view_schema.py`（R8 会强制三处一致） |
| 新增桥接命令 | 按 `step` 信封风格扩展 `protocol.rs`/`main.rs`，不破坏既有字段 |
| 新增前端交互 | `web/js/actions.js`（`connect/sendChoice`）；渲染只吃 22 字段 + UIModel |
| 新增静态红线 | `tests/isolation/check_static.py`（违例必须让 `lint` 非 0）；隔离断言加 `tests/isolation/test_*.py`（`run_isolation.py` 自动收集） |
| 新增机器人 | `bots/registry.py::make` + `TAKEOVER_ALLOWED`（真人永不加入） |
| 新增 WS 上行帧 | `ws_server.py::on_text` 派发 + `ws_frame.py` 复用编码；不要另写帧循环 |

## 10. 变更流程（必须先走流程，不得直接改）

以下改动必须先发起变更请求：①改动校验项集合（增删 I1~I6 或改判定口径）；②改动 `invariant{}` 的产出方；
③改动 REQ-105 的校验频度（降频、抽样、只在部分状态校验）。

## 11. 本次变更影响（REQ-20261214-001）

* 新增 Rust crate `riichi-bridge`（窗口原语、每步 I1~I6、22 字段投影、牌山、快照/恢复/指纹/复盘、记录行）。
* 新增 Python 包 `rimj`（契约/bridge/session/view/server/bots/records/telemetry/invariants）。
* 新增前端 `web/`（9 分区、纯 CSS 34 牌、观战条与时间轴、真实 WS 上行、`selftest.html`）。
* 新增脚本层（`env/lib/build/test/stress_engine/serve/git_commit`）与五类门禁接线。
* 未改 `vendor/`（零写入）、未引入第三方依赖、未自研判定/算番。

## 12. 已知问题（后续接手先看这里）

* **已提交**：源码 HEAD = `f1bdd10`（提交标题 `feat: code review F-036..F-052 (real WS link, snapshot/replay, 13 isolation tests)`，
  45 files changed、+2570/−347，`git status --porcelain` 为空）。后续改动仍需在可写环境用
  `scripts/git_commit.ps1` 提交（**受维护脚本**：可写性探针 → `git add -A` → `git commit -F <UTF-8 消息文件>`
  → 打印 `git log -1 --oneline`；末尾会跑一次 10000 局压测留证）。
* `scripts/diag.ps1` 是 ESC-004 期间的调试探针，**已随 f1bdd10 入库**，需在下次可写环境提交时
  `git rm scripts/diag.ps1`（`build.ps1` 已不再尝试删除它，见 F-049）。
* `Cargo.lock` 未入库（仓库只读）；构建依赖 TMP 镜像每次重解析（约 40s/次）。
* `data/records` 落 TMP + 预建目录（环境绕行）；`snapshot.json` 同目录原子替换（每 50 步一个恢复点）。
* `heuristic_bot` 是可见信息启发式，不是真向听计算。
* 无浏览器渲染自动化：前端只做静态/协议检查 + `selftest.html` 人工确认；V5 前端校验用
  源码级可执行断言（`tests/isolation/test_v5_client_reject.py`，环境限制下的替代方案）。
* `isolation` / `consistency` 套件仍显式 SKIP；`tests/isolation/` 的 V1~V5 / U1~U6 共 13 项已由
  `run_isolation.py` 接入 `lint` 槽（不是 SKIP）。

<!-- generated-by: opencode-requirement-plugin -->
