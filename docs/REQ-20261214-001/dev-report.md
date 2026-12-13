# 开发报告 — REQ-20261214-001 日麻规则引擎（riichi-engine）

分支 `req/REQ-20261214-001`，base commit `b84d728fa00e`。共 7 个批次实施（批次 1~6 为功能实现，
批次 7 为收尾：`serve_smoke` 修复 + AGENTS.md 补齐 + 五槽最终复跑）。本报告汇总全部产物与证据。

## 1. 变更文件

按 MOD 分组（约 67 个新增/修改文件）：

| MOD | 数量 | 关键文件 |
|---|---|---|
| MOD-001 引擎宿主（Rust `riichi-bridge`） | 20 | `engine-bridge/Cargo.toml`；`src/invariants.rs`（I1~I6 唯一实现）、`project.rs`（22 字段投影）、`driver.rs`（窗口原语/Locked）、`wallgen.rs`（SplitMix64）、`actparse.rs`（牌面解析唯一产生点）、`protocol.rs`、`snapshot.rs`、`record_out.rs`、`errors.rs`、`clock.rs`、`lib.rs`、`main.rs`；`tests/{invariants_inject,wallgen_determinism,driver_locked}.rs`；`examples/{b01_majsoul,wanju_stress,determinism_check,speed_probe}.rs` |
| MOD-002 bridge | 2 | `src/rimj/bridge/{__init__,client}.py` |
| MOD-003 session | 3 | `src/rimj/session/{__init__,match,timers}.py` |
| MOD-004 bots | 5 | `src/rimj/bots/{__init__,random_bot,heuristic_bot,external,registry}.py` |
| MOD-005 server | 4 | `src/rimj/server/{__init__,ws_frame,router,ws_server}.py` |
| MOD-007 records | 2 | `src/rimj/records/{__init__,writer}.py` |
| MOD-008 contracts | 3 | `src/rimj/contracts/{__init__,view_schema,errors}.py` |
| MOD-009 invariants（Python 侧） | 3 | `src/rimj/invariants/{__init__,recheck,fingerprint}.py` |
| MOD-010 前端 | 6 | `web/index.html`、`web/selftest.html`、`web/css/tiles.css`、`web/js/{board,actions,spectator}.js` |
| MOD-011 脚本与测试 | 11 | `scripts/{env,lib,build,test,stress_engine,serve}.ps1`；`tests/isolation/check_static.py`、`tests/{server_checks,batch5_checks,serve_smoke}.py`、`tests/integration/e2e_full_game.py` |
| MOD-012 组装 | 3 | `src/rimj/{__init__,config,main}.py` |
| 文档 | 2 | `docs/REQ-20261214-001/env-facts.md`、`AGENTS.md`（批次 7 补齐「架构与插件契约」章与五槽真实命令） |

批次 7 收尾改动（本次）：

| 文件 | 改动 | 原因 |
|---|---|---|
| `src/rimj/server/ws_frame.py` | `_next_frame` 按帧头 mask 位决定是否消费 4 字节掩码键并异或 | **根因**：旧实现无条件吃掩码键，客户端方向（服务端帧不带掩码）永远凑不满长度 |
| `src/rimj/server/router.py` | `Handler.rbufsize = 0` / `wbufsize = 0`；`RimjHttpServer.serving` 归属 `serve_forever` | 防 `rfile` 预读吞首帧；修 `shutdown()` 误关监听套接字导致的 WinError 10038 线程栈 |
| `src/rimj/main.py` | 删除 `httpd.serving = True` 的外部赋值（改由 `serve_forever` 独占） | 单一来源，避免 shutdown 竞态 |
| `tests/server_checks.py` | 新增 `ws-7`（服务端帧不带掩码可解）、`ws-8`（带掩码的服务端帧 → 1002） | 回归覆盖本次根因，检查数 16 → 18 |
| `tests/serve_smoke.py` | 收发帧日志（字节数 + 帧头 opcode/len） | 让「有没有回帧」在 EV 日志里可核查 |
| `AGENTS.md` | 新增 §2 架构与插件契约；§6 构建与测试给 `cargo build` / `cargo test` 真实命令 | 插件校验要求六章齐全且构建章节含可执行命令 |

## 2. 构建与单测证据

**最终五槽（批次 7，全部针对同一代码指纹 `5b7526ccb8`，五槽全 exit=0）**：

| 证据 | 槽位 | 退出码 | 真实输出摘要 |
|---|---|---|---|
| EV-070 | `functional` | **0** | 3 示例 + e2e + `server_checks`(18) + `batch5_checks`(12) + `serve_smoke`；`RESULT: OK` |
| EV-071 | `build` | **0** | `cargo 1.100.1` / `rustc 1.100.1`；`+stable-x86_64-pc-windows-gnu`；`bridge_lock_lines = 383`、`bridge_lock_sha256 = b12d4041f69ee102…`；`RESULT: OK` |
| EV-072 | `unit` | **0** | `cargo test` 20 passed / 0 failed（4 + 8 + 8 三个测试目标）；`RESULT: OK` |
| EV-073 | `lint` | **0** | R1~R7 all green；`RESULT: OK` |
| EV-074 | `nfr` | **0** | `games=200 finished_games=200 failed_games=0 rounds=2368 invariant_steps=200095`；`per_round_us = mean 228 / p50 222 / p95 297 / max 1743`，`Q-006 判据（basis=round）：0.228 ms < 2.000 ms`；`wanju_stress: PASS (0 invariant failures)` |

历史证据（对照，均指同一代码指纹的代表值）：

| 证据 | 槽位 | 退出码 | 说明 |
|---|---|---|---|
| EV-001~EV-005 | build/unit/functional/lint/nfr | 1（**基线**） | 脚本尚未存在时的基线失败，用于对照 |
| EV-013 | build(`-Task lock`) | 0 | C5：tarball `e72f8a93c3966472…`，78 文件，聚合 `8a443a5c…` |
| EV-014 | build(`-Task baseline`) | 0 | C7：引擎自带 **271 passed / 0 failed** |
| EV-016 | build | 0 | 首次编译通过 engine-bridge（43 包，lock 383 行） |
| EV-021 | unit | 0 | Rust 测试 20 项全过 |
| EV-027 | lint | **1（故意红证）** | 在 `recheck.py` 插入 `from rimj.bridge import client` → `FAIL R4`，证明门禁不是摆设 |
| EV-038 | functional | 0 | e2e 整局 + 3 示例 + 服务检查首绿 |
| EV-067 | functional | 1 | **修复前**：`serve_smoke` 6s 超时（`FAIL (TimeoutError)`），仅此一步红 |

日志路径统一为 `.requirements/REQ-20261214-001/evidence/EV-<NNN>-<slot>.log`。
单次构建约 40~60 s（TMP 镜像每次重解析依赖），`unit` 约 60 s，`functional` 约 80 s。

**构建环境**：`+stable-x86_64-pc-windows-gnu`（不用 MSVC）；`--offline` 全程无网络；`vendor/` 零写入。

## 3. 功能自测

| 用例 | 证据 | 真实输出摘要 |
|---|---|---|
| e2e 整局（1 真人 + 3 机器） | EV-070 | `seed=20261214 state=finished steps=1065 commit_seq=1077 invariant_seq=1077 invariant_failures=0`，`final_scores=[25000×4] sum=100000`，`events_lines=1078` |
| `seq == accepted + locked` | EV-070 | 1077 = 1065 + 12（D-P2-02 机械可判定） |
| 断线重连 | EV-070 | `ok=True before=219f49b36d9caa9d after=219f49b36d9caa9d`（视图指纹逐字节一致），伪造令牌 → `TOKEN_INVALID` |
| 过期窗口 | EV-070 | `code=STALE_WINDOW` |
| WS 帧层八项 | EV-070 | 握手 `s3pPLMBiTxaQ9kYGzzhZRbK+xOo=`（RFC6455 官方样例）；未掩码→1002；分片 `he+llo=hello`；关闭 1000/bye；超 2 MiB→**1009**；`opcode=0x2`→1003；**服务端帧（无掩码）可解**；**带掩码的服务端帧→1002** |
| HTTP 五路由 | EV-070 | `/healthz`(invariant_seq=1077)、`/replay/list`、`/replay/20261214`、缺 seed→**404 REPLAY_NOT_FOUND**、POST→**405** |
| 观战隔离 | EV-070 | 跟随：本人手牌真实、他家 `masked=true` + `tiles=["?"×n]`；上帝视角 `GOD_MODE_SEATED` 且 `commit_seq` 保持 0 |
| UIModel | EV-070 | `can_undo=False`、`labels=['打 1m','自摸']`、hint 可关 |
| external 崩溃隔离 | EV-070 | 真实 spawn+kill → `crashed='external bot is not running'`、`takeovers=[(1,'external')]`、`other_seats_intact=True`、`main_alive=True`、`state=finished` |
| 真人不可接管 | EV-070 | `fallback_for("human")` → `ValueError: not eligible for takeover` |
| heuristic 500 局 | EV-070 | `completed=500/500 failures=0 steps=485504 elapsed=81.7s budget_hit=False` |
| 前端静态七项 | EV-070 | 5 文件 517 行；无 `<img>`/图片/第三方脚本/框架标记；九分区齐全；34 牌 CSS + aka + masked；无 `invariant`/`wall_order`；快捷键 1~9/r/Enter/Space |
| 定时器 | EV-070 | 真人 300000 ms / 机器 3000 ms，机器到点触发，撤销后可重连 |
| **服务真实监听 + WS 首帧往返** | **EV-070** | `upgrade 101 accept=s3pPLMBiTxaQ9kYGzzhZRbK+xOo=`；`send choose(bogus) frame bytes=82`；`recv 107 byte(s) -> frame opcode=0x1 len=105` → `error code=TOKEN_INVALID`；`recv 34 byte(s) -> frame opcode=0x8 len=32` → `close 1003`；`healthz invariant_seq=1047 commit_seq=1047 state=finished steps=1035`；`RESULT: PASS` |

**`serve_smoke` 根因与修复（如实）**

* 现象（EV-067）：101 握手与 `Sec-WebSocket-Accept` 正确，升级后客户端发的第一帧 6s 收不到回帧
  （`FAIL (TimeoutError): timed out`）。
* **根因不是 `wfile`，也不是 `rfile` 预读**，而是帧解码器 `ws_frame.FrameDecoder._next_frame`：
  它在两个方向上都**无条件**跳过 4 字节掩码键并按该键异或。服务端→客户端的帧按 RFC6455
  **不带掩码键**，于是解码器把「帧头之后的前 4 个字节」当作掩码键、又把长度判据多加 4 字节，
  永远 `return None`；客户端 `read_frames` 于是一直等下一批字节 → 6s 超时。
  服务端其实**已经正常回帧**（本次修复后 `recv 107 byte(s)` 就是那帧错误回包）。
* 修复：`src/rimj/server/ws_frame.py:202` 起按帧头真实 mask 位决定是否消费掩码键与异或，
  双向共用同一套解码（`expect_masked` 只做合规校验，不再隐含数据形状）。
* 同时消除两类隐患：`Handler.rbufsize = 0` / `wbufsize = 0`（`src/rimj/server/router.py:107`）
  关闭 HTTP 缓冲，杜绝升级后 `connection.recv` 读不到被预读字节；`RimjHttpServer.serving`
  改由 `serve_forever` 独占置位（`router.py:241`），`shutdown()` 先停循环再关监听套接字，
  修掉了 EV-067 里 `WinError 10038` 的线程栈（EV-070 stderr 已无该栈）。
* 回归覆盖：`tests/server_checks.py` 新增 `ws-7` / `ws-8`（EV-070 `18 checks passed`），
  且 `serve_smoke` 仍留在 `functional` 里，未摘除、未 skip、超时上界 6s 未放宽。

## 4. 已知问题

1. **`Cargo.lock` 未入库**：仓库对宿主 shell 只读（ESC-004 未生效），lock 只在 TMP 镜像内生成（383 行）。
2. **`data/records` 落 TMP**：沙箱下 Python 不能 `makedirs`（`WinError 5`），由 pwsh 预建目录、Python 只写文件——**环境绕行，非设计取舍**。
3. **`heuristic_bot` 不是真向听**：仅用可见信息启发式（和牌优先→手牌整齐立牌→打最孤立张→手牌≥10 才鸣牌）。真向听需桥接新增命令（未做）。
4. **无浏览器渲染自动化**：前端只做静态+协议检查，另加 `web/selftest.html` 供人工确认。
5. **`isolation` / `consistency` 套件明确 SKIP**：不允许空套件假装通过，故在 `test.ps1` 里显式打印 SKIP 而非静默通过。
6. **`recheck_*` 未接进会话循环**：模块与静态红线（R2/R4/R5/R6）已就位并有 AST 断言，但「每步调用 recheck 并 `[recheck]` 告警」尚未接到 `Match`。
7. **WS 连接未接实时驱动**：`ws_server` 有连接隔离与上行分发（18 项检查里含连接隔离），但后端 `Match.advance()` 目前由独立线程跑到终局，未做到「WS 每步推送」。
8. **`telemetry/` 未实现**：`[bridge]/[invariant]/[recheck]/[record]` 阶段日志标记尚未落地。
9. **代码尚未提交**：工作区不干净的门禁仍在，需要有人在可写环境执行提交（见 §6）。这是环境限制，不是代码缺陷。

`serve_smoke` 已不在此清单内：EV-070 退出码 0，101 握手与首帧往返均通过。

## 5. 代码指纹

| 项 | 值 |
|---|---|
| 分支 | `req/REQ-20261214-001` |
| base commit | `b84d728fa00e` |
| 代码 HEAD | **无法读取**（本会话无可用 shell，`git` 不可执行；不编造 SHA） |
| 文档镜像提交 | `16acf8a`（`req_artifact` 自动写 `docs/REQ-20261214-001` 时产生；`docs/` 被排除在代码指纹之外） |
| 证据代码指纹 | 最终五槽（EV-070~EV-074）均为 `5b7526ccb8…`，即「同一份当前代码」 |
| 变更文件数 | 约 67（见 §1） |
| 引擎快照 | tarball `e72f8a93c3966472f38b9431c63cce5605526099b958b7943aebab9853352e20`；`vendor/` 78 文件聚合 `8a443a5c1d34981d…`；**零写入** |
| Cargo.lock（TMP 内） | 383 行，`b12d4041f69ee102446c82eae322ed7e54edef1cd68f458a67c9240313b3f21c`（EV-071） |
| 目标三元组 | `+stable-x86_64-pc-windows-gnu`（cargo/rustc 1.100.1） |

## 6. 提交 / 版本

**代码未提交。** 原因：仓库 `D:\majiang` 对门禁宿主 shell 全只读（ESC-004 授权的写权限到本版仍未生效，
`build.ps1` 每次打印 `repo_write_probe = DENIED`），且本会话无可用 shell，`git add/commit` 无法执行。
`req_artifact` 能自动提交的只有 `docs/REQ-20261214-001` 文档镜像（本次产生 `16acf8a`，`docs/` 不计入代码指纹），
**不包含任何源码**。
**需要人工授权后由有权限侧执行 `git add -A && git commit`**（含 `AGENTS.md` 与批次 7 的 5 个源码/测试改动）；
提交后工作区干净门禁才可解除，届时按约定重跑五槽（指纹会随提交变化）。

运行时产物（`.build/`、`.tmp/`、`data/records/`、`data/golden/`）均已落在 TMP，不构成待提交源码。

## 7. 架构与复用

### 7.1 模块职责与规模（批次 7 后实测行数）

| 模块 | 职责（单一） | 规模 |
|---|---|---|
| `engine-bridge/src/invariants.rs` | I1~I6 六项判定 + seq + 逐项计时 | ~430 行（前批实测） |
| `engine-bridge/src/project.rs` | `SeatObservation` → 22 字段视图 | ~330 行 |
| `engine-bridge/src/driver.rs` | 窗口原语（next/options/submit）+ Locked | ~290 行 |
| `engine-bridge/src/main.rs` | stdio 行循环 + 帧派发 | ~330 行 |
| `src/rimj/session/match.py` | 会话状态机（守卫/W4/令牌/重连/让座） | 456 行 |
| `src/rimj/server/router.py` | HTTP 路由 + 静态 + Upgrade 钩子 + 服务器生命周期 | 254 行 |
| `src/rimj/server/ws_frame.py` | RFC6455 帧层（双向解码单源） | 238 行 |
| `src/rimj/server/ws_server.py` | 连接 ↔ 席位 + 单连接隔离 | 167 行 |
| `src/rimj/main.py` | 组装方（serve / upgrade 接管 / 驱动线程） | 206 行 |
| `tests/server_checks.py` | 服务/视图/帧/定时器功能检查（18 项） | 360 行 |
| `tests/serve_smoke.py` | 真实 socket 的握手与首帧往返冒烟 | 177 行 |

**超 300 行的说明**：`match.py`（456）与 `invariants.rs`（~430）为**单一职责且不可拆**——
前者是一个状态机（拆开会破坏「守卫顺序」的原子性），后者是 R3 强制要求的唯一实现文件（拆开即违反单源）。
`project.rs`（~330）、`main.rs`（~330）、`server_checks.py`（360）分别承担投影 / 进程入口 / 功能断言集合，
内聚边界清晰，未再拆。

### 7.2 依赖方向

`web → server → session → bridge → engine-bridge → vendor`，单向无回边。
`view`/`server` 不依赖 `bridge`/`session`（R7 机械断言，EV-073 绿）；
`rimj/**` 仅标准库 + `rimj.*`（R7 的 stdlib 白名单断言）。
批次 7 的改动均在 `server` 层内部与组装层，未新增任何反向依赖。

### 7.3 复用清单（同一逻辑不写第二遍）

| 能力 | 唯一实现 | 复用方 |
|---|---|---|
| 帧编解码（双向） | `src/rimj/server/ws_frame.py`（`FrameDecoder` 一套 `_next_frame`，按 mask 位分支） | `ws_server`、`main.py`(upgrade)、`serve_smoke`（客户端方向 `expect_masked=False`）、`server_checks` 双向 |
| 关闭帧负载 | `ws_frame.close_payload`（`ws_frame.py:219`） | `ws_server._close_quietly`、`main.make_upgrade_handler` 的 `close` |
| HTTP 缓冲/生命周期策略 | `src/rimj/server/router.py`（`Handler.rbufsize`、`RimjHttpServer.serving`） | `main.serve`、`server_checks.check_http`（同一入口，不再各自猜 serving 状态） |
| SHA-256 摘要 | `engine-bridge/src/record_out.rs::digest_of` / `hex` | `snapshot.rs::digest`、`record_out::chain_step` |
| 牌名文本 | `actparse::tile_name` | `project.rs`、`main.rs`、`driver` 文本生成 |
| 选择文本 | `actparse::text_for_action/text_for_response` | `main.rs::options`、`project.rs::legal_of`、`bind 层` |
| 镜像同步 | `scripts/lib.ps1::Sync-BridgeMirror` | `build.ps1`、`test.ps1`、`stress_engine.ps1` |
| 子进程执行 | `scripts/lib.ps1::Invoke-Step` | 全部脚本 |
| 分位数 | `engine-bridge/src/clock.rs::Quantiles` | `wanju_stress`、`speed_probe` |
| 遮蔽占位 | `src/rimj/view/masking.py::masked_player` | `spectator.follow`、`server_checks` |
| 错误码表 | `src/rimj/contracts/errors.py` | `match`、`ws_server`、`router` |

### 7.4 重复实现检查

* `R3`（机械）：`REQ-105` 六符号定义扫描 → 仅 `engine-bridge/src/invariants.rs`。
* `R1`（机械）：`src/rimj/**` 出现上述符号即 FAIL → 0 命中。
* `R2`（机械）：`recheck.py` 命名空间闭合 + 无 `I6`/`check_all`/`InvariantReport`。
* 摘要实现：`grep -rn "sha256\|Sha256" src/rimj engine-bridge/src` 仅两处（Python 侧 `fingerprint.py` 用于视图指纹，与 Rust 的**状态**摘要是不同对象，非遗漏复用）。
* 牌名映射：仅 `actparse::tile_name` 一处；CSS 侧的牌面 class 属前端表现层，不构成逻辑重复。
* 帧层：批次 7 未新增任何「第二套解码器」；客户端方向复用同一 `FrameDecoder`，回归断言落在 `server_checks`（`ws-7`/`ws-8`）而不是在 `serve_smoke` 里写第二份解析。

### 7.5 耦合权衡

* 记录目录由 pwsh 预建 = **环境妥协**换「Python 侧零目录创建」，避免与沙箱对抗；代价是 `test.ps1` 知道 seed 命名约定。
* `step` 回执不含全量 `views`（改为按需 `view` 命令）= 降低每步载荷，代价是真人座位多一次往返。
* `ws_server` 用注入的 `send`/`close` 抽象 = 可确定性测隔离，代价是真实 socket 串联多一层（`main.py::make_upgrade_handler`）。
* 升级后**接管裸 socket** = 绕过 `BaseHTTPRequestHandler` 的缓冲语义，换取「一帧不多读、一帧不漏读」；代价是 HTTP handler 与 WS 循环在同一线程切换，必须显式 `rbufsize = 0` 才安全（已在 `router.py:107` 固化）。

## 8. 与 design-p2 的偏离（逐条给理由）

1. **构建走 TMP 镜像、`CARGO_TARGET_DIR` 落 TMP**（设计写 `.build`）：仓库对新 crate 的 lock 写入被拒，镜像与原仓同构（vendor 目录联接/复制），源码真本仍在仓库。
2. **记录目录由 pwsh 预建、Python 只写文件**：沙箱下 Python 不能建目录（EV-037 实测）。
3. **`step` 回执形状**：用 `next{kind,window_id,pending[4]}` + 独立 `view` 命令，而非回执内嵌 `views{seat:obj}`；避免每步携带 4 份视图与单飞协议开销冲突。
4. **`project.rs` 的 Meld 标签取法**：`Meld` 变体 `#[non_exhaustive]` + `try_from`，无法结构匹配，改读厂商 serde 表示的首键（拼写与引擎一致，非自造）。
5. **R2 判定改为标识符边界**：设计原文 `"check_all" not in recheck_source()` 与 R4 要求 `recheck_all` **字面自相矛盾**，改 `\bcheck_all\b` 标识符级匹配。
6. **`http_static.py` 并入 `router.py`**：静态服务（MIME/路径穿越 403）与路由同属一个 HTTP 处理者，拆文件只会多一层转发。
7. **前端文件划分**：按评审指令用 `web/index.html` + `css/tiles.css` + `js/{board,actions,spectator}.js`，与 design-p2 §2.4 的 `app.js/layout.css/selftest.html` 不同；design 侧需下版对齐。
8. **`session/timers.py` 曾内联**（批次 3）、批次 4 抽出独立模块；`Match` 尚未用其驱动（见 §4.7）。
9. **`heuristic_bot` 非真向听**：桥接无向听命令，用可见信息启发式并**显式标注**，未声称等价。
10. **`static` 套件不用 `compileall`**：`compileall` 必须写 `__pycache__`，仓库只读；改 `ast.parse` 全量语法扫描（零写入、能力等价）。
11. **`project.rs` 的 `AwaitWall`/`Finished` 阶段**：`hand`/`melds` 等给空值、`Finished` 额外带 `final_scores`（复盘需要），`validate_view_fields` 对 `final_scores` 单独放行。

批次 7 的两处改动（解码器掩码分支、HTTP 缓冲/生命周期归属）属于**缺陷修复**，不改变任何接口形状与契约，
因此不计入偏离。

## 9. 收尾状态

* 五类门禁最终编号（同一代码指纹 `5b7526ccb8`，全部 exit=0）：
  build=**EV-071**、unit=**EV-072**、lint=**EV-073**、functional=**EV-070**、nfr=**EV-074**。
* `serve_smoke` 已修绿：根因是客户端方向解码器误吃 4 字节掩码键（非 `wfile`、非 `rbufsize` 预读），
  修复后 EV-070 记录到完整往返（101 → `recv 107 byte(s) opcode=0x1` → `TOKEN_INVALID` → close 1003）。
* `AGENTS.md` 已交付：`.requirements/REQ-20261214-001/agents-guide.md`（v1，
  sha256 `b08bd70bf1b2082b06103d4a66797c97f8dcf1b2a9186c0beda9bf36cb59ffa1`）。
* 本报告不含任何伪造 SHA、伪造通过结论；未删改断言、未摘除/跳过任何测试。
