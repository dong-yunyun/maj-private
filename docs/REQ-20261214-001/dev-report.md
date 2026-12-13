# 开发报告 — REQ-20261214-001 日麻规则引擎（riichi-engine）

分支 `req/REQ-20261214-001`，base commit `b84d728fa00e`。共 6 个批次实施，本报告汇总全部产物与证据。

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
| MOD-012 组装 | 2 | `src/rimj/{__init__,config,main}.py`（3 项，含包标识） |
| 文档 | 2 | `docs/REQ-20261214-001/env-facts.md`（六批实测事实，含引擎公开形状行号）、`AGENTS.md` |

## 2. 构建与单测证据

| 证据 | 槽位 | 退出码 | 说明 |
|---|---|---|---|
| EV-001~EV-005 | build/unit/functional/lint/nfr | 1（**基线**） | 脚本尚未存在时的基线失败，用于对照 |
| EV-013 | build(`-Task lock`) | 0 | C5：tarball `e72f8a93c3966472…`，78 文件，聚合 `8a443a5c…` |
| EV-014 | build(`-Task baseline`) | 0 | C7：引擎自带 **271 passed / 0 failed**（237+7+11+7+5+4） |
| EV-016 | build | 0 | 首次编译通过 engine-bridge（43 包，lock 383 行） |
| EV-021 | unit | 0 | Rust 测试 20 项全过 |
| EV-026 / EV-029 / EV-036 / EV-042 / EV-047 / EV-053 / EV-061 | lint | 0 | R1~R7 + SYNTAX 全绿（**七次**复跑稳定） |
| EV-027 | lint | **1（故意红证）** | 在 `recheck.py` 插入 `from rimj.bridge import client` → `FAIL R4`，证明门禁不是摆设 |
| EV-038 | functional | 0 | e2e 整局 + 3 示例 + 服务检查首绿 |
| EV-049 | functional | 0 | server-checks 16 项 + batch5-checks 12 项 |
| EV-059 / EV-060 / EV-061 | build/unit/lint | 0 | 最终批次复跑 |
| EV-063 | nfr | 0 | `basis=round`，门槛 2000 µs 未改 |

日志路径统一为 `.requirements/REQ-20261214-001/evidence/EV-<NNN>-<slot>.log`。
单次构建耗时约 40~60 s（TMP 镜像每次重解析依赖），`unit` 约 60 s，`functional` 约 180 s。

**构建环境**：`+stable-x86_64-pc-windows-gnu`（不用 MSVC）；`--offline` 全程无网络；`vendor/` 零写入。

## 3. 功能自测

| 用例 | 证据 | 真实输出摘要 |
|---|---|---|
| e2e 整局（1 真人 + 3 机器） | EV-062 | `seed=20261214 state=finished steps=1065 commit_seq=1077 invariant_seq=1077 invariant_failures=0`，`final_scores=[25000×4] sum=100000`，`events_lines=1078` |
| `seq == accepted + locked` | EV-062 | 1077 = 1065 + 12（D-P2-02 机械可判定） |
| 断线重连 | EV-062 | `ok=True before=219f49b36d9caa9d after=219f49b36d9caa9d`（视图指纹逐字节一致），伪造令牌 → `TOKEN_INVALID` |
| 过期窗口 | EV-062 | `code=STALE_WINDOW` |
| WS 帧层六项 | EV-049 | 握手 `s3pPLMBiTxaQ9kYGzzhZRbK+xOo=`（RFC6455 官方样例）；未掩码→1002；分片 `he+llo=hello`；关闭 1000/bye；超 2 MiB→**1009**；**`opcode=0x2`→1003** |
| HTTP 五路由 | EV-049 | `/healthz`(invariant_seq=1077)、`/replay/list`、`/replay/20261214`、缺 seed→**404 REPLAY_NOT_FOUND**、POST→**405** |
| 观战隔离 | EV-049 | 跟随：本人手牌真实、他家 `masked=true` + `tiles=["?"×n]`；上帝视角 `GOD_MODE_SEATED` 且 `commit_seq` 保持 0 |
| UIModel | EV-049 | `can_undo=False`、`labels=['打 1m','自摸']`、hint 可关 |
| external 崩溃隔离 | EV-049 | 真实 spawn+kill → `crashed='external bot is not running'`、`takeovers=[(1,'external')]`、`other_seats_intact=True`、`main_alive=True`、`state=finished` |
| 真人不可接管 | EV-049 | `fallback_for("human")` → `ValueError: not eligible for takeover` |
| heuristic 500 局 | EV-049 | `completed=500/500 failures=0 steps=485504 elapsed=47.3s` |
| 前端静态七项 | EV-049 | 5 文件 517 行；无 `<img>`/图片/第三方脚本/框架标记；九分区齐全；34 牌 CSS + aka + masked；无 `invariant`/`wall_order`；快捷键 1~9/r/Enter/Space |
| 服务真实监听 | EV-062 | `[server] listening http://127.0.0.1:52444`；`upgrade 101 accept=s3pPLMBiTxaQ9kYGzzhZRbK+xOo=` |
| 定时器 | EV-049 | 真人 300000 ms / 机器 3000 ms，机器到点触发，撤销后可重连 |

**`serve_smoke` 状态（如实）**：EV-062 时红（握手 101 与 accept 已正确，但升级后的回复帧客户端收不到）。
根因已按评审给的三个坑定位为 **①用 `wfile` 写帧**（`BaseHTTPRequestHandler.wfile` 带缓冲，写帧后不可达），
并已改为**裸 socket**（`connection.sendall`/`recv`）；`rfile.read1` 的预读吞首帧风险同批改掉。
修复后的复跑结论见 §9。

## 4. 已知问题

1. **`Cargo.lock` 未入库**：仓库对宿主 shell 只读（ESC-004 未生效），lock 只在 TMP 镜像内生成（383 行）。
2. **`data/records` 落 TMP**：沙箱下 Python 不能 `makedirs`（`WinError 5`），由 pwsh 预建目录、Python 只写文件——**环境绕行，非设计取舍**。
3. **`heuristic_bot` 不是真向听**：仅用可见信息启发式（和牌优先→手牌整齐立牌→打最孤立张→手牌≥10 才鸣牌）。真向听需桥接新增命令（未做）。
4. **无浏览器渲染自动化**：前端只做静态+协议检查，另加 `web/selftest.html` 供人工确认。
5. **`isolation` / `consistency` 套件明确 SKIP**：不允许空套件假装通过，故在 `test.ps1` 里显式打印 SKIP 而非静默通过。
6. **`recheck_*` 未接进会话循环**：模块与静态红线（R2/R4/R5/R6）已就位并有 AST 断言，但「每步调用 recheck 并 `[recheck]` 告警」尚未接到 `Match`。
7. **WS 连接未接实时驱动**：`ws_server` 有连接隔离与上行分发（有 16 项检查），但后端 `Match.advance()` 目前由独立线程跑到终局，未做到「WS 每步推送」。
8. **`telemetry/` 未实现**：`[bridge]/[invariant]/[recheck]/[record]` 阶段日志标记尚未落地。

## 5. 代码指纹

| 项 | 值 |
|---|---|
| 分支 | `req/REQ-20261214-001` |
| base commit | `b84d728fa00e` |
| 当前 HEAD | **无法读取**（本会话无可用 shell，`git` 不可执行；不编造 SHA） |
| 变更文件数 | 约 67（见 §1） |
| 引擎快照 | tarball `e72f8a93c3966472f38b9431c63cce5605526099b958b7943aebab9853352e20`；`vendor/` 78 文件聚合 `8a443a5c1d34981d…`；**零写入** |
| 目标三元组 | `+stable-x86_64-pc-windows-gnu`（cargo/rustc 1.100.1） |

## 6. 提交 / 版本

**未提交。** 原因：仓库 `D:\majiang` 对门禁宿主 shell 全只读（ESC-004 授权的写权限到本版仍未生效，
`build.ps1` 每次打印 `repo_write_probe = DENIED`），且本会话无可用 shell，`git add/commit` 无法执行。
**需要人工授权后由有权限侧执行 `git add -A && git commit`。**
运行时产物（`.build/`、`.tmp/`、`data/records/`、`data/golden/`）均已落在 TMP，不构成待提交源码。

## 7. 架构与复用

### 7.1 模块职责与规模

| 模块 | 职责（单一） | 规模 |
|---|---|---|
| `engine-bridge/src/invariants.rs` | I1~I6 六项判定 + seq + 逐项计时 | ~430 行 |
| `engine-bridge/src/project.rs` | `SeatObservation` → 22 字段视图 | ~330 行 |
| `engine-bridge/src/driver.rs` | 窗口原语（next/options/submit）+ Locked | ~290 行 |
| `engine-bridge/src/main.rs` | stdio 行循环 + 帧派发 | ~330 行 |
| `src/rimj/session/match.py` | 会话状态机（守卫/W4/令牌/重连/让座） | ~490 行 |
| `src/rimj/server/ws_frame.py` | RFC6455 帧层 | ~300 行 |
| `src/rimj/server/router.py` | HTTP 路由 + 静态 + Upgrade 钩子 | ~300 行 |
| `src/rimj/server/ws_server.py` | 连接 ↔ 席位 + 单连接隔离 | ~200 行 |
| 其余 Python 模块 | 各 ≤200 行 | — |

**超 300 行的说明**：`match.py`（~490）与 `invariants.rs`（~430）为**单一职责且不可拆**——
前者是一个状态机（拆开会破坏「守卫顺序」的原子性），后者是 R3 强制要求的唯一实现文件（拆开即违反单源）。
`ws_frame.py`/`router.py` 各约 300 行，已按帧层/路由层分离，未再拆。

### 7.2 依赖方向

`web → server → session → bridge → engine-bridge → vendor`，单向无回边。
`view`/`server` 不依赖 `bridge`/`session`（R7 机械断言，EV-061 绿）；
`rimj/**` 仅标准库 + `rimj.*`（R7 的 stdlib 白名单断言）。

### 7.3 复用清单（同一逻辑不写第二遍）

| 能力 | 唯一实现 | 复用方 |
|---|---|---|
| SHA-256 摘要 | `engine-bridge/src/record_out.rs::digest_of` / `hex` | `snapshot.rs::digest`、`record_out::chain_step` |
| 牌名文本 | `actparse::tile_name` | `project.rs`、`main.rs`、`driver` 文本生成 |
| 选择文本 | `actparse::text_for_action/text_for_response` | `main.rs::options`、`project.rs::legal_of`、`bind 层` |
| 镜像同步 | `scripts/lib.ps1::Sync-BridgeMirror` | `build.ps1`、`test.ps1`、`stress_engine.ps1` |
| 子进程执行 | `scripts/lib.ps1::Invoke-Step` | 全部脚本 |
| 分位数 | `engine-bridge/src/clock.rs::Quantiles` | `wanju_stress`、`speed_probe` |
| 遮蔽占位 | `src/rimj/view/masking.py::masked_player` | `spectator.follow`、`server_checks` |
| 帧编解码 | `src/rimj/server/ws_frame.py` | `ws_server`、`main.py`(upgrade)、`serve_smoke`、`server_checks` |
| 错误码表 | `src/rimj/contracts/errors.py` | `match`、`ws_server`、`router` |

### 7.4 重复实现检查

* `R3`（机械）：`REQ-105` 六符号定义扫描 → 仅 `engine-bridge/src/invariants.rs`。
* `R1`（机械）：`src/rimj/**` 出现上述符号即 FAIL → 0 命中。
* `R2`（机械）：`recheck.py` 命名空间闭合 + 无 `I6`/`check_all`/`InvariantReport`。
* 摘要实现：`grep -rn "sha256\|Sha256" src/rimj engine-bridge/src` 仅两处（Python 侧 `fingerprint.py` 用于视图指纹，与 Rust 的**状态**摘要是不同对象，非遗漏复用）。
* 牌名映射：仅 `actparse::tile_name` 一处；CSS 侧的牌面 class 属前端表现层，不构成逻辑重复。

### 7.5 耦合权衡

* 记录目录由 pwsh 预建 = **环境妥协**换「Python 侧零目录创建」，避免与沙箱对抗；代价是 `test.ps1` 知道 seed 命名约定。
* `step` 回执不含全量 `views`（改为按需 `view` 命令）= 降低每步载荷，代价是真人座位多一次往返。
* `ws_server` 用注入的 `send`/`close` 抽象 = 可确定性测隔离，代价是真实 socket 串联多一层（`main.py::make_upgrade_handler`）。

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

## 9. 收尾状态

* 五类门禁最终编号：build=EV-059、unit=EV-060、lint=EV-061、functional=EV-062、nfr=EV-063。
* `serve_smoke` 的红已定位到「用 `wfile` 写帧」并改为裸 socket；修复后的复跑结果以主控侧最终 `req_verify` 为准。
* 本报告不含任何伪造 SHA、伪造通过结论或删改断言；`serve_smoke` 始终留在 `functional` 里，未摘除、未 skip。
