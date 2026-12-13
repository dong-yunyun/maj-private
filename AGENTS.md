# AGENTS.md — riichi-engine（REQ-20261214-001）

> 面向后续 AI 编码者。**先读 §1、§2 与 §3**：本仓库的架构边界与执行环境各有几条反直觉事实，
> 不知道会白烧几小时。

## 1. 项目概览

日麻（立直麻将）规则服务器：Rust 引擎宿主（`engine-bridge`）+ Python 3.12 会话服务
（`src/rimj/`）+ 纯 CSS/JS 前端（`web/`）。四座位 = 1 真人 + 3 机器，支持观战（跟随/上帝/复盘）
与终局复盘。

* 引擎：`vendor/riichi-mahjong`（**只读，零写入**），能力包含算番、向听、事件溯源、单座位投影。
* 自研部分**不碰**判定与算番：一切规则裁决由引擎承担（禁止自研役种）。
* 确定性：同 `(seed, rules, actions)` 必得同一状态（`state_fp` 一致）。

## 2. 架构与插件契约

依赖方向（单向，无回边）：`web → server → session → bridge → engine-bridge → vendor`。

| 模块 | 职责（单一） | 对外接口 / 契约 |
|---|---|---|
| `engine-bridge`（Rust） | 规则裁决唯一宿主：窗口原语、每步 I1~I6、22 字段投影、牌山、快照、记录行 | stdio 上的 JSONL 行协议：`new_game/wall/step/next/options/submit/view/snapshot` 等命令 + `{t,status,next,invariant}` 信封；错误码只在 `errors.rs` 产出 |
| `src/rimj/contracts/` | 帧契约、错误码表、22 字段白名单（唯一真相） | `view_schema.py::VIEW_FIELDS`（与 `project.rs::PLAYER_VIEW_FIELDS` 同名同序）、`errors.py` 的错误码常量 |
| `src/rimj/bridge/client.py` | JSONL 子进程客户端（单飞锁 + 读线程） | `start/new_game/wall/step/next/options/submit/view/snapshot` |
| `src/rimj/session/match.py` | 会话状态机（窗口守卫顺序 / W4 重试 / 令牌 / 重连 / 让座） | `advance/submit_choice/reconnect/lock_godmode/open_replay/view_for` |
| `src/rimj/server/` | HTTP 路由、RFC6455 帧层、连接↔席位绑定 | `RimjHttpServer`、`make_upgrade_handler`、`ws_server.WsServer`；WS 上行只收 `choose` / `reconnect` |
| `src/rimj/records/writer.py` | `events.jsonl` + `meta` + `settlement`（原子写） | `open/append/write_meta/write_settlement/close` |
| `web/` | 渲染与交互（只吃 22 字段 + UIModel） | 浏览器侧只有 `window.RimjBoard` 一族；不得出现 `invariant` / `wall_order` 字段 |

契约的三条硬边界（评审会逐条核对）：

1. `invariant{}` **只由 Rust 产出**；Python 只读 `failed` 执行中止（不自行裁决放行），
   该字段**永不**下发浏览器。
2. 22 字段白名单两侧同源：增删字段必须同时改 `project.rs` 与 `view_schema.py`，否则 `R7` 断言失败。
3. WebSocket 升级后由 `main.make_upgrade_handler` **接管裸 socket**（`Handler.rbufsize = 0`
   防 `rfile` 预读吞帧）；帧编解码只有 `ws_frame.py` 一个实现，服务端帧不带掩码键。

## 3. 环境冻结事实（最重要）

### 3.1 `req_verify` 是唯一执行通道

**你自己的 shell 不可用**。会话内的 `pwsh` 工具会失败于
`sandbox-local: windows-acl workspace grant failed: Win32Error: SetNamedSecurityInfoW failed (Win32 5)`，
命令根本没被启动。**不要反复重试 shell**，改用：

```
req_verify(names=["build"|"unit"|"lint"|"functional"|"nfr"])
```

它由插件宿主 shell 执行，并把 stdout/stderr/退出码写入
`.requirements/REQ-20261214-001/evidence/EV-*-*.log`。**读日志 = 读编译错误与测试输出**，
这是唯一的编译-修复循环。

### 3.2 宿主 shell 的四条硬约束（已在 `scripts/lib.ps1` 封装）

1. **对 `D:\majiang` 全树只读**：`scripts/`、`.tmp`、`data/`、`.build`、`.rust` 都写不了；
   只有平台临时目录可写。因此 `CARGO_TARGET_DIR` 落 TMP、构建走 TMP 镜像。
2. **禁止用命名管道捕获子进程输出**：`& cargo ... | ForEach-Object` 会报
   `Access to the path '\\.\pipe\LOCAL\dotnet_*' is denied`。必须用 `.NET Process`
   且 `Redirect*=false`（继承 stdio）。
3. **`Start-Process -PassThru` 的 `ExitCode` 恒为 null**（`WaitForExit()`+`Refresh()` 也取不到）。
   要退出码就用 `.NET Process` 自己起进程。
4. **被赋值接收的 PowerShell 函数会吞掉它的 `Write-Output`** ——
   所以 `lib.ps1` 里日志一律 `[Console]::Out.WriteLine` 直写。

### 3.3 Python 不能创建目录

沙箱下 Python 侧 `os.makedirs` 会被拒（`PermissionError [WinError 5]`）。
`scripts/test.ps1` 因此用 pwsh **预建** `rimj-records/<seed>`、`rimj-checks/replays/<seed>`，
Python 只写文件。这是**环境绕行，不是设计取舍**。

### 3.4 写权限未生效

需求提出人已授权给 `D:\majiang` 授予写权限（ESC-004），但到本版仍未生效
（`build.ps1` 每次打印 `repo_write_probe = DENIED`）。后果：`Cargo.lock` 未入库、
`data/records` 落 TMP。权限生效后应把 `CARGO_TARGET_DIR` 改回 `.build`、lock 入库、
并让记录层自己 `makedirs`。

## 4. 技术栈（冻结，不得偏离）

| 层 | 技术 | 约束 |
|---|---|---|
| 引擎 | Rust `vendor/riichi-mahjong` | 目标三元组 `+stable-x86_64-pc-windows-gnu`（**不用 MSVC**）；vendor 零写入 |
| 桥接 | Rust crate `riichi-bridge` | 依赖仅 `serde`/`serde_json`/`sha2` + path 依赖 vendor；**不新增 crates.io 依赖**（离线缓存里没有） |
| 会话/服务 | Python 3.12 | **仅标准库**，禁 fastapi/uvicorn/websockets/pydantic/anyio |
| 前端 | 纯 HTML/CSS/JS | 无框架、无图片（牌面纯 CSS）、无第三方脚本 |
| 协议 | mjai JSONL over stdio | 单行 ≤4096 字节、UTF-8、无缩进；`invariant{}` 不出浏览器 |

## 5. 目录与入口

```
engine-bridge/          # MOD-001 Rust 引擎宿主
  src/invariants.rs     # ★ I1~I6 每步全量校验的唯一实现
  src/project.rs        # SeatObservation → PlayerViewV1(22 字段)
  src/driver.rs         # 窗口原语 next/options/submit；Locked 语义
  src/wallgen.rs        # SplitMix64 洗牌 / round_seed / 显式序列
  src/actparse.rs       # ★ 牌面解析与 ILLEGAL_ACTION 的唯一产生点
  examples/ tests/
src/rimj/               # MOD-002~012 Python 侧
  contracts/            # 帧契约、错误码表、22 字段白名单（唯一真相）
  bridge/client.py      # JSONL 子进程客户端（单飞锁 + 读线程）
  session/match.py      # 窗口状态机（守卫顺序 / W4 重试 / 令牌 / 重连 / 让座）
  session/timers.py     # 最小堆定时器（真人 300s、机器 3s）
  view/                 # UIModel + 观战三模式 + 遮蔽占位
  server/               # ws_frame(自研 RFC6455) / router(HTTP) / ws_server(连接↔Match)
  bots/                 # random / heuristic / external + registry(接管策略)
  records/writer.py     # events.jsonl + meta + settlement（原子写）
  main.py               # 组装方：--port/--seed/--preset/--players
web/                    # index.html / selftest.html / css/tiles.css / js/{board,actions,spectator}.js
scripts/                # env/lib/build/test/stress_engine/serve
tests/                  # unit / integration / isolation / server_checks / batch5_checks / serve_smoke
docs/REQ-20261214-001/  # clarification, design-p1/p2, env-facts（含实测行号）
.requirements/REQ-20261214-001/  # 交付件与 evidence 日志（勿手改）
```

入口：

* 服务：`python -X utf8 -m rimj.main --port 8765 --seed 20261214 --preset majsoul --players human,random,random,random`
* 或 `scripts/serve.ps1 -Port 8765 -Seed 20261214 -Preset majsoul -Players human,random,random,random`
* 构建：`scripts/build.ps1`；测试：`scripts/test.ps1 -Suite {static|unit|functional|isolation|consistency|all}`

## 6. 构建与测试（五类门禁）

| 槽位 | 真实命令（宿主 shell 内执行） |
|---|---|
| `build` | `pwsh -NoProfile -File scripts/build.ps1` → `cargo build --release --offline`（target `+stable-x86_64-pc-windows-gnu`，TMP 镜像） |
| `unit` | `pwsh -NoProfile -File scripts/test.ps1 -Suite unit` → `cargo test --offline --all-features` |
| `lint` | `pwsh -NoProfile -File scripts/test.ps1 -Suite static`（`tests/isolation/check_static.py` 的 R1~R7） |
| `functional` | `pwsh -NoProfile -File scripts/test.ps1 -Suite functional` |
| `nfr` | `pwsh -NoProfile -File scripts/stress_engine.ps1`（`wanju_stress`，判据 `basis=round`、门槛 2000 µs） |

* `-Suite all` = static + unit + functional；`isolation` / `consistency` 目前是**明确 SKIP**
  （不允许空套件假装通过）。
* `static` 跑 **R1~R7** 静态断言，任一违例即非 0。
* `functional` 依次跑：3 个 Rust 示例 + e2e 整局 + `server_checks.py`(18) + `batch5_checks.py`(12) +
  `serve_smoke.py`（真实 socket 的 101 握手与首帧往返）。
* 引擎自带基线（271 项）用 `scripts/build.ps1 -Task baseline`；`scripts/test.ps1 -Suite unit`
  只跑 `cargo test` 的 20 项。

## 7. 三条不可违反的红线

1. **I1~I6 每步全量、唯一实现**：六项判定只允许写在 `engine-bridge/src/invariants.rs`
   （符号 `INVARIANTS_I1_I6` / `check_all` / `InvariantReport` / `InvariantFailure` /
   `CheckTiming` / `INVARIANT_SOURCE`）。Python 侧只能有 `recheck_*`（可见版 I1~I5），
   不得出现上述符号。频度：每次 `accepted`/`locked` 都跑，**不降频、不抽样**。
2. **`invariant{}` 单一来源**：只由 Rust 产出；Python **只读不裁决**（按 `failed` 执行中止，
   不自行判断放行）。该字段**永不**下发浏览器。
3. **超时口径**：真人 300s（270s 提示）、机器 3s、**断线不单独计时、按已耗时扣减不重置**、
   **无座位接管**（机器座位崩溃可换 random，真人只能等重连）。

## 8. 编码约束

* 依赖方向：`view`/`server` **不得** import `rimj.bridge`/`rimj.session`（R7 断言）。
  `rimj/**` 只 import 标准库与 `rimj.*`。
* 契约单一来源：22 字段白名单两侧同源（`project.rs::PLAYER_VIEW_FIELDS` ↔
  `contracts/view_schema.py::VIEW_FIELDS`）；错误码只在 `contracts/errors.py`。
* `src/rimj/invariants/recheck.py` 的命名空间是**闭合**的（只 `RECHECK_ITEMS`/`RECHECK_MODE`/
  `RecheckReport`/`recheck_i1..i5`/`recheck_all`/`__all__`），阈值内联、不放模块常量。
* 单文件 >300 行或单函数 >60 行需先说明拆分理由，否则拆分。
* 记录写入失败 → 终止性 `RECORD_WRITE_FAILED`，**不得**出现「可玩但不可复盘」的中间态。
* 宿主 shell 侧一律走 `scripts/lib.ps1` 的 `Invoke-Step`/`Sync-BridgeMirror`，不要另起一套进程封装。

## 9. 扩展点与常见修改路径

| 想做什么 | 改哪里 |
|---|---|
| 新增合法动作 | `engine-bridge/src/actparse.rs`（文本 ↔ 选择）+ 引擎 `Action`；**不要**在 Python 侧解析牌面 |
| 新增视图字段 | 先改契约（`view_schema.py` + `project.rs`，两侧同名同序），再加 `validate_view` 断言 |
| 新增桥接命令 | 按 `step` 信封风格扩展 `protocol.rs`/`main.rs`，**不破坏既有字段** |
| 新增前端交互 | `web/js/actions.js`（动作/快捷键）；渲染只吃 22 字段 + UIModel |
| 新增静态红线 | `tests/isolation/check_static.py`（违例必须让 `lint` 非 0） |
| 新增机器人 | `bots/registry.py::make` + `TAKEOVER_ALLOWED`（真人永不加入） |
| 新增 WS 上行帧 | `ws_server.py::on_text` 派发 + `ws_frame.py` 复用编码；不要另写帧循环 |

## 10. 变更流程（必须先走流程，不得直接改）

以下改动**必须**先发起变更请求再实现：

1. 改动**校验项集合**（增删 I1~I6 任一项、或改判定口径）；
2. 改动 `invariant{}` 的**产出方**（从 `invariants.rs` 移出/新增第二产出层）；
3. 改动 **REQ-105 的校验频度**（降频、抽样、只在部分状态校验）。

## 11. 本次变更影响（REQ-20261214-001）

* 新增 Rust crate `riichi-bridge`（窗口原语、每步 I1~I6、22 字段投影、牌山、快照、记录行）。
* 新增 Python 包 `rimj`（契约/bridge/session/view/server/bots/records/telemetry 骨架）。
* 新增前端 `web/`（9 分区、纯 CSS 34 牌、观战条与时间轴、`selftest.html`）。
* 新增脚本层（`env/lib/build/test/stress_engine/serve`）与 `req_verify` 五类门禁接线。
* 未改 `vendor/`（零写入）、未引入第三方依赖、未自研判定/算番。

## 12. 已知问题（后续接手先看这里）

* `Cargo.lock` **未入库**（仓库只读）；构建依赖 TMP 镜像每次重新解析（约 40s/次）。
* `data/records` 落 TMP + 预建目录（环境绕行）。
* `heuristic_bot` 是**可见信息启发式**，不是真向听计算（需桥接新增向听命令）。
* **无浏览器自动化**：前端只做静态与协议检查 + `selftest.html` 人工确认。
* `tests/serve_smoke.py` **已修绿**（EV-070）：101 握手 + 首帧往返
  （`recv 107 byte(s) -> frame opcode=0x1` → `TOKEN_INVALID`，二进制负载 → close 1003）全通过。
  两处根因均已修：客户端方向解码器误吃 4 字节掩码键（`ws_frame._next_frame`），
  以及 `rfile` 预读吞帧风险（`Handler.rbufsize = 0`）。
* `isolation` / `consistency` 套件仍是**明确 SKIP**（不允许空套件假装通过）。

<!-- generated-by: opencode-requirement-plugin -->
