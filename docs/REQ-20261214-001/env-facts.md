# 环境事实快照（env-facts）— REQ-20261214-001

> 批次 1（代码开发）实测记录。所有数字均来自 `req_verify` 证据日志，附日志编号可回溯。
> 阻塞已解除：`pwsh` 直接调用仍不可用，但 `req_verify`（插件宿主 shell）可用，本轮即用它作为编译-测试通道。

## 0. 结论速览

| 项 | 结论 | 证据 |
|---|---|---|
| shell 冒烟（本会话 `pwsh`） | **仍不可用**：`sandbox-local: windows-acl workspace grant failed: Win32Error: SetNamedSecurityInfoW failed (Win32 5): grantWrite(D:\majiang)` | 本文件 §1 |
| `req_verify` 通道 | **可用**（逐条退出码见 §5） | EV-010~EV-023 |
| C1 GNU 目标 / 默认 MSVC | **通过** | EV-013 |
| C2 临时目录可写 | **通过**（第 3 级回退，无 `os error 5`） | EV-011、EV-023 |
| C3 离线可构建 | **通过**（全程 `--offline`，无网络拉取） | EV-016、EV-020 |
| C5 vendor 快照锁定 | **通过** | EV-013 |
| C7 引擎自带测试基线 | **通过，271/271** | EV-014 |
| Q-006 单局均值 | **2.891 ms（≥2 ms 阈值）→ 见 §7，需重裁** | EV-023 |

## 1. 执行通道

| 手段 | 状态 | 说明 |
|---|---|---|
| 本会话 `pwsh` 工具 | **不可用** | 沙箱在 `grantWrite(D:\majiang)` 处 ACL 授权失败（`Win32 5` = `ERROR_ACCESS_DENIED`），命令未启动；换 workdir 无效 |
| `req_verify`（插件宿主 shell） | **可用** | 本轮全部构建/测试/压测均通过它执行并留证 |
| 文件读/写（read/write/glob/grep） | 可用 | 代码与文档全部经此落盘 |

## 2. 门禁宿主 shell 的三条硬约束（实测，影响脚本写法）

1. **对 `D:\majiang` 全树只读**（EV-007）：`repo_writable = 0`，`D:\majiang\scripts`、`.tmp`、`data`、`.build`、`.rust` 写入一律 `Access denied`；唯一可写的是**平台临时目录**。
2. **禁止用命名管道捕获子进程输出**（EV-008）：`& cargo ... | ForEach-Object` 报 `Access to the path '\\.\pipe\LOCAL\dotnet_*' is denied`。
3. **`Start-Process -PassThru` 的 `ExitCode` 恒为 null**（EV-012）：即使 `WaitForExit()` + `Refresh()` 也取不到。

对应写法（已固化在 `scripts/lib.ps1`）：

| 约束 | 采用做法 |
|---|---|
| 只读仓库 | `CARGO_TARGET_DIR` 落到 TMP；`engine-bridge` 在 **TMP 镜像**内构建（`vendor` 目录联接，失败则复制），`vendor/` 保持零写入 |
| 禁管道 | 用 `.NET Process` 启动、`Redirect*=false` **继承** stdio，输出直达 stdout |
| ExitCode 丢失 | 上面同一 `.NET Process` 对象 `WaitForExit()` 后读 `ExitCode`（可靠） |
| 函数吞日志 | 函数内日志用 `[Console]::Out.WriteLine` 直写，不经 `Write-Output`（否则被 `@(...)` 捕获） |

## 3. 五项首件实测

### C1 GNU 目标 + 默认工具链（EV-013）

```
cargo +stable-x86_64-pc-windows-gnu --version → cargo 1.100.1 (3acc79c0c 2026-11-05)
rustc +stable-x86_64-pc-windows-gnu --version → rustc 1.100.1 (20ddd0171 2026-11-25)
rustup show:
  installed toolchains: stable-x86_64-pc-windows-gnu / stable-x86_64-pc-windows-msvc (active, default)
  active toolchain: stable-x86_64-pc-windows-msvc
```

结论：GNU 目标已安装可执行；**默认工具链仍是 MSVC**（符合澄清件「不使用 MSVC 工具链」的要求 —— 所有构建显式加 `+stable-x86_64-pc-windows-gnu`）。

### C2 临时目录可写（最关键，EV-011）

```
tmp_tier            = 3:platform-temp
TMP                 = C:\Users\PC\AppData\Local\Temp\dsh-*
[probe-build] Compiling probe-crate v0.1.0
              Finished `dev` profile [unoptimized + debuginfo] target(s) in 0.46s
```

结论：三级回退 **落到第 3 级**——`.tmp`（第 1 级）与 `data/tmp`（第 2 级）因仓库只读均不可写，平台临时目录可用且**真实编译成功**，**未出现** `couldn't create a temp dir` 或 `os error 5`。C2 通过。

### C3 离线可构建（EV-016、EV-020）

全程 `--offline`：`engine-bridge`（43 个包，含 serde/serde_json/sha2/tokio/prost/quick-xml/flate2）与 vendor 全部从本地缓存解析，无任何网络访问。结论：**通过**。

### C5 vendor 快照锁定（EV-013）

```
tarball_sha256    = e72f8a93c3966472f38b9431c63cce5605526099b958b7943aebab9853352e20
vendor_files      = 78   (Cargo.lock + src/**/*.rs)
vendor_agg_sha256 = 8a443a5c1d34981d019d6076cb9e6801ed18c8d0902770137ae7f9d4f74c04df
```

结论：**通过**。清单全文见 EV-013 日志第 45~122 行。

### C7 引擎自带测试基线（EV-014）

```
237 passed  (lib unittests)
  7 passed  (mortal_integration)   11 passed  (replay_import)
  7 passed  (replay_parsers)        5 passed  (replay_tracking)
  4 passed  (replay_tracking/其他)
合计 237+7+11+7+5+4 = 271 passed; 0 failed
```

结论：**271 项全过，与设计预期一致**。`CARGO_TARGET_DIR` 指向 TMP，`vendor/` 零写入（含 `Cargo.lock` 未被改动）。

## 4. vendor 零写入核查

- 全部构建使用 `CARGO_TARGET_DIR`（TMP）与 TMP 镜像，`vendor/riichi-mahjong/` 只被读取/复制。
- `vendor/riichi-mahjong/Cargo.lock` 在 C7 前后哈希一致（C5 记录 `b7f6a572…`，C7 运行后未变化）。
- 未在 `vendor/` 下产生 `target/`。

## 5. 本轮 `req_verify` 退出码

| 证据 | 命令 | 退出码 | 结果 |
|---|---|---|---|
| EV-010 | build | 0 | 环境探针 |
| EV-011 | build | 0 | C1 + C2（探针 crate 编译成功） |
| EV-012 | build | 1 | `ExitCode` 取不到（已修） |
| EV-013 | build | 0 | C1 + C5 |
| EV-014 | build | 0 | C7 = 271 passed |
| EV-015 | build | 1 | 5 个编译错误（已修） |
| EV-016 | build | 0 | engine-bridge 编译通过 |
| EV-017 | unit | 1 | `Meld` 变体 `non_exhaustive` 等（已修） |
| EV-018 | unit | 1 | I2/I4 记账口径错误（真实发现，已修） |
| EV-019 | unit | 1 | 测试残留旧 helper（已修） |
| EV-020 | unit | 1 | 牌山序列是牌型级编码（契约写错，已修） |
| EV-021 | unit | **0** | 全部测试通过 |
| EV-022 | nfr | 0 | 压测循环写错（数字无效，已修） |
| EV-023 | nfr | **0** | 压测有效：200 局 / 200,095 校验步 |

## 6. 架构事实：I2/I4 的记账口径（实测纠错）

初次实现按「手牌和 = 已取出的牌」记账，实测立刻暴露两处与引擎模型的偏差（EV-018）：

1. **摸到的牌不在手牌里**：引擎把刚摸的牌挂在 `Phase::Action::AfterDraw.drawn_tile` 上，手牌仍是 13 张。故「场上张数」必须 **+1 持牌**，行动座位才是 14 张。
2. **被鸣的河牌仍留在牌河**：`core/discard.rs:20` 明文「called discards remain in place」，`Discard.called_by` 非空时其实体已进副露。故统计必须**排除 `called_by.is_some()` 的河牌**，否则每次鸣牌重复计 1 张。

修正后：200 局 2368 个半庄、200,095 个校验步 **0 次失败**（EV-023）。

## 7. Q-006：单局均值实测（EV-023，**疑似超支，需重裁**）

```
games            = 200
finished_games   = 200
failed_games     = 0
rounds           = 2368          (≈11.84 局/对局)
invariant_steps  = 200095        (≈1001 步/对局)
per_game_us      = mean 2891 | p50 2809 | p95 3567 | max 5622
per_game_ms      = mean 2.891
I1: per_step_mean 0.001 µs | total 230 µs
I2: per_step_mean 0.009 µs | total 1801 µs
I3: per_step_mean 0.006 µs | total 1236 µs
I4: per_step_mean 0.001 µs | total 283 µs
I5: per_step_mean 0.003 µs | total 506 µs
I6: per_step_mean 0.002 µs | total 311 µs
I1~I6 per_step_sum = 0.022 µs
```

### 判断与必须附带的两个限定

1. **单局均值 2.891 ms ≥ 2 ms**，按 §8.1 字面判据属**超支**，应提请需求提出人重裁。
2. **但超支不是校验造成的**：I1~I6 六项合计仅 4,469 µs / 200,095 步 ≈ **22 µs/对局**，占 2891 µs 的 **0.8%**。把校验全部关掉也救不回 2 ms。
3. **口径可能不等价**：设计里 896 µs/局 的基线来自 `examples/engine_stress.rs`，它跑的是 **`GameLength::Tonpuu`（东风战）**；本轮 `wanju_stress` 跑 **`Hanchang`（半庄）**，局数约为东风战的 2.4 倍。折算**每局（每半庄内的一个 round）约 244 µs**，与 896 µs/局（东风战整场）不可直接比较。是否重裁，取决于 §8.1 的「单局」定义是「整场对局」还是「一局」。

### 计时精度缺陷（同一实测的副产物，需在批次 2 修）

`invariant.us` 用 `as_micros()` 截断到 `u32`，而单项校验常在 **1 µs 以下**，逐项值大量截断为 `0`（p50/p95 全 0）。因此表中 `per_step_mean` 是**被截断后的下界**，不足以支撑精细归因。批次 2 应改为纳秒内部计时、对外仍按 `us` 上报（向上取整或按步累加后折算），否则 `us:{...}` 字段无法作为 ESC-001 的分项证据。

## 8. 未执行 / 待后续批次

| 项 | 原因 | 计划 |
|---|---|---|
| 10000 局压测 | 本轮 200 局已足够暴露记账错误与吞吐量级；10000 局约需 ~29 s 纯对局（release） | 批次 4 定稿前按 DTC-004 跑满 |
| `functional` / `isolation` / `consistency` 套件 | Python 侧与视图层在批次 3 | 批次 3 |
| `tests/isolation/test_invariant_single_source.py`（R1/R2/R4~R7） | 同上 | 批次 3；本轮 `test.ps1 -Suite static` 已实现 **R3** 的机械核查 |
| `scripts/stress_session.ps1`、`stress_link.ps1` | 依赖会话层 | 批次 3/4 |
| `scripts/hash_vendor.py` → `vendor-lock.md` | 仓库只读，脚本无法写 `.md`；改用 `build.ps1 -Task lock` 打印哈希并在此归档 | 批次 2 由可写侧落盘 |

---

# 批次 2 追加（ESC-004 / ESC-005 落实）

## 9. 写权限复测（ESC-004）：**仍未生效**

`build.ps1` 每次运行都会打印写权限探针（EV-024）：

```
CARGO_TARGET_DIR    = C:\Users\PC\AppData\Local\Temp\dsh-vhG6FQ\rimj-build
tmp_tier            = 3:platform-temp
repo_write_probe     = DENIED (Access to the path 'D:\majiang\.build' is denied.)
cleanup             = diag.ps1 removed=False
```

结论：宿主机侧授权**尚未生效**，`D:\majiang` 对门禁宿主 shell 依旧全树只读。按 ESC-004 走 fallback：

| 项 | 最终路径 | 说明 |
|---|---|---|
| `CARGO_TARGET_DIR` | TMP（`$TMP/rimj-build`） | 仓库内 `.build` 不可创建 |
| `Cargo.lock` | **未入库**，仅在 TMP 镜像内生成 | 仓库不可写 |
| TMP/TEMP | 第 3 级（平台临时目录） | 即 **C2 走第 3 级回退** |
| `scripts/diag.ps1` | **未能删除**（`removed=False`） | 无写权限；权限生效后 `build.ps1` 会自动移除 |

## 10. Q-006 口径（ESC-005 裁决：`basis=round`，门槛 2000 µs）

压测输出已按裁决改造（EV-031，200 局 / 2368 rounds / 200,095 校验步）：

```
=== wanju_stress: games=200 basis=round threshold_us=2000 ===
rounds           = 2368
per_round_us     = mean 134 | p50 127 | p95 178 | max 809
per_round_ms     = mean 0.134
per_game_us      = mean 1639 | p50 1576 | p95 2168 | max 2489
per_game_ms      = mean 1.639
I1: per_step_mean 0.0250 µs | p95 100 ns | total 5005.300 µs
I2: per_step_mean 0.0948 µs | p95 100 ns | total 18961.600 µs
I3: per_step_mean 0.0982 µs | p95 100 ns | total 19640.200 µs
I4: per_step_mean 0.0260 µs | p95 100 ns | total 5202.900 µs
I5: per_step_mean 0.0267 µs | p95 100 ns | total 5349.300 µs
I6: per_step_mean 0.0234 µs | p95 100 ns | total 4672.400 µs
I1~I6 per_step_sum = 0.2940 µs
Q-006 判据（basis=round）：per_round mean 0.134 ms < threshold 2.000 ms
```

**结论**：按 ESC-005 的口径，`per_round mean = 134 µs` ≪ 2000 µs，**达标**，无需改门槛、无需变更流程。
`per_game` 保留仅作口径透明。

**纳秒精度修复已生效**：逐项 `us` 不再全 0（此前 `as_micros()` 截断）。现在内部按纳秒累计，
`us` 由纳秒向上取整；压测用 `InvariantReport.nanos`（`#[serde(skip)]`，不进协议）取真实值。

**同口径运行间的波动（如实记录）**：批次 1 的 200 局 `per_game mean = 2891 µs`，批次 2 为 `1639 µs`；
`per_round` 是更稳定的判据口径（134 µs），`per_game` 受 CPU 状态与并发影响较大。

## 11. 门禁红/绿证据（证明 lint 不是摆设）

| 步骤 | 证据 | 结果 |
|---|---|---|
| 正常 | EV-026 | `PASS R1..R7` + `RESULT: OK`，exit=0 |
| **故意违例**：在 `recheck.py` 加 `from rimj.bridge import client` | **EV-027** | `FAIL R4: imports outside whitelist: ['rimj.bridge']; recheck.py must not import 'rimj.bridge'` → `RESULT: FAIL (1 rule(s): R4)`，**exit=1** |
| 撤回违例 | EV-029 | 恢复 `RESULT: OK`，exit=0 |

## 12. 本批次 req_verify 退出码

| 证据 | 槽位 | 退出码 | 关键内容 |
|---|---|---|---|
| EV-024 | build | 0 | 写权限探针 DENIED；engine-bridge 编译通过 |
| EV-025 | lint | 1 | 朴素子串匹配误判 `recheck_all`；`compileall` 无法写 `__pycache__` |
| EV-026 | lint | **0** | R1~R7 + SYNTAX 全 PASS |
| EV-027 | lint | **1（故意红）** | R4 捕获 `rimj.bridge` 反向依赖 |
| EV-028 | unit | **0** | 20 个 Rust 测试通过 |
| EV-029 | lint | **0** | 撤回后恢复绿 |
| EV-030 | functional | **0** | b01 4/4、determinism PASS、speed_probe PASS |
| EV-031 | nfr | **0** | basis=round，per_round 134 µs |

## 13. functional 套件真实输出摘要（EV-030）

```
[荣和 發] base=2000 (expected base=2000)   ← riichi+hatsu+sanshoku, 1 dora, 40符
[荣和 2p] base=2000 (expected base=2000)   ← riichi+sanshoku, 1 dora, 40符
[自摸 發] base=3000 (expected base=3000)   ← riichi+menzen tsumo+hatsu+sanshoku, 30符
[自摸 2p] base=2000 (expected base=2000)   ← riichi+menzen tsumo+sanshoku, 30符
B01: 4/4 passed
determinism_check: 100 replays, mismatches=0, PASS
speed_probe: wallgen 1.03 µs/wall | check_all 0.378 µs/run | for_seat 4 trackers in 600 ns
```

## 14. 本批次未完成项（如实登记）

| 项 | 状态 | 原因 / 计划 |
|---|---|---|
| A2 `project.rs` 完整 22 字段搬运 | **未完成** | 需先读 `SeatStage`/`SeatRound` 的实际形状；不做「照猜字段名」的搬运（同批次 1 的 I2 记账错误）。批次 3 前置读源码后落地 |
| B Python `session/` `bridge/` `server/` `bots/` `records/` `main.py` | **未完成** | 只落地了 `contracts/`（view_schema、errors）与 `invariants/`（recheck、fingerprint）。剩余 30 个文件需独立批次 |
| `src/rimj/view/`、`src/rimj/server/` | **未完成** | 依赖 session/bridge；R7 的依赖方向断言当前对「不存在」恒真，批次 3 需在文件存在后复验 |

---

# 批次 3 追加（会话主链打通）

## 15. 引擎公开形状实测（供代码评审核对的具体行号）

本批次所有投影代码的依据，**未做任何字段猜测**：

| 结构 | 位置 | 用到的字段 |
|---|---|---|
| `PublicPlayer` | `src/record/projection.rs:28-35` | `seat`/`concealed_count`/`melds`/`discards`/`kita`/`riichi` |
| `SeatRound` | `src/record/projection.rs:100-117` | `round_wind`/`kyoku`/`honba`/`players`/`hand`/`drawn_tile`/`furiten`/`dora_indicators`/`live_remaining`/`rinshan_remaining`/`phase`/`decision` |
| `SeatStage` | `src/record/projection.rs:121-131` | `AwaitWall{round_wind,kyoku,honba}` / `Playing(Box<SeatRound>)` / `Finished(GameResult)` |
| `SeatObservation` | `src/record/projection.rs:142-150` | `observer`/`config`/`points`/`riichi_sticks`/`stage`/`last_settlement` |
| `SeatPhase` | `src/record/projection.rs:84-96` | 7 个变体 → 视图 `phase` 标签与 `turn` |
| `SeatDecision` | `src/record/projection.rs:39-43` | `Actions`/`Responses`/`Locked` → 视图 `legal` |
| `GameResult` | `src/engine/state.rs:387-392` | `points`（终局点数）/`unallocated_riichi_sticks` |
| `submit` / `Locked` | `src/engine/flow.rs:57`、`161-171` | `lock_response` 成功即 `GameChange::ResponseLocked` 并返回 `SubmitStatus::Locked` |
| 模块可见性 | `src/record/mod.rs:7`、`17-20` | `mod projection;` 私有 → 类型只能从 `riichi_mahjong::record::{..}` 根导入 |
| `Meld` 变体 | `src/core/meld.rs:8-21` | 每个变体 `#[non_exhaustive]` + `#[serde(try_from="WireMeld")]` |

## 16. project.rs 的 22 字段映射结果

**22 字段全部可映射，无一条取不到**（`AwaitWall` 阶段按语义给空值，`Finished` 额外带 `final_scores`）：

| # | 字段 | 取值来源 |
|---|---|---|
| 1 | `schema_version` | 常量 1 |
| 2 | `seat` | `SeatObservation.observer.index()` |
| 3 | `round_wind` | `SeatRound.round_wind` |
| 4 | `seat_wind` | `observer.seat_wind_in(dealer, mode)`，`dealer` 由 `kyoku-1` 推出（与 `state.rs:441-445` 同口径） |
| 5 | `round_no` | `SeatRound.kyoku` |
| 6 | `honba` | `SeatRound.honba` |
| 7 | `kyotaku` | `SeatObservation.riichi_sticks.sticks()` |
| 8 | `scores` | `SeatObservation.points.as_slice()` |
| 9 | `wall_remaining` | `SeatRound.live_remaining` |
| 10 | `hand` | `SeatRound.hand.tiles()`（引擎已遮蔽，仅本人手牌） |
| 11 | `drawn` | `SeatRound.drawn_tile` |
| 12 | `melds` | `players[observer].melds` |
| 13 | `furiten` | `SeatRound.furiten.is_furiten()` |
| 14 | `riichi` | `players[observer].riichi.is_active()` |
| 15 | `discards` | `players[observer].discards` |
| 16 | `melds_public` | 四家 `PublicPlayer.melds`（带 `seat` 标注） |
| 17 | `riichi_flags` | 四家 `riichi.is_active()` |
| 18 | `ippatsu_flags` | 四家 `RiichiState::Active{ippatsu}` |
| 19 | `dora_indicators` | `SeatRound.dora_indicators` |
| 20 | `turn` | `SeatPhase` 推定（`Action{seat}`/`Draw{seat}`/`DiscardResponse{discard.seat}`…） |
| 21 | `phase` | `SeatPhase` → 小写标签 |
| 22 | `legal` | `SeatDecision`（仅本人有 `Some`，他家为 `None` → 空数组） |

**两侧一致性保证**：`project.rs::PLAYER_VIEW_FIELDS` 与 `contracts/view_schema.py::VIEW_FIELDS`
逐字同序；`project.rs::validate_view_fields` 在每次投影后自检（22 名齐全、禁 `invariant`），
Python 侧 `validate_view` 做同样的双向相等。任一侧改名即 fail。

**一处如实说明**：`Meld` 变体带 `#[non_exhaustive]`，无法用结构匹配取类型标签，改为读厂商
自己的 serde 表示的首个键（`pon`/`chi`/`ankan`/…），标签拼写因此与引擎完全一致。

## 17. 端到端「1 真人 + 3 机器打完一局」（EV-038）

```
[e2e] seed=20261214 state=finished steps=1065 commit_seq=1077 invariant_seq=1077 invariant_failures=0
[e2e] human_timeouts=1 retries=1
[e2e] final_scores=[25000, 25000, 25000, 25000] sum=100000 unallocated_sticks=0
[e2e] records=C:\Users\PC\AppData\Local\Temp\dsh-58h9qo\rimj-records\20261214
[e2e] events_lines=1078
[e2e] settlement={"seed": 20261214, "preset": "majsoul", "steps": 1065, "invariant_failures": 0, "final_scores": [25000,25000,25000,25000]}
[reconnect] ok=True before=219f49b36d9caa9d after=219f49b36d9caa9d state=finished token_reject=TOKEN_INVALID
[stale-window] code=STALE_WINDOW ok
[e2e] RESULT: PASS
```

`commit_seq == invariant_seq == 1077` 正是 D-P2-02 要求的 `seq == accepted + locked`（1065 步 + 12 次 `Locked` 响应结算）。

## 18. 本批次 req_verify 退出码

| 证据 | 槽位 | 退出码 | 关键内容 |
|---|---|---|---|
| EV-032 | build | 1 | `record::projection` 为私有模块（7 个 E0603） |
| EV-033 | lint | 0 | R1~R7 仍绿 |
| EV-034 | build | **0** | project.rs 修好后编译通过 |
| EV-035 | unit | **0** | Rust 测试全过 |
| EV-036 | lint | **0** | R1~R7 + SYNTAX |
| EV-037 | functional | 1 | Python 自建记录目录被沙箱拒（`WinError 5`） |
| EV-038 | functional | **0** | e2e 全链路 PASS（含重连 / 过期窗口） |
| EV-039 | nfr | **0** | `per_round mean 236 µs < 2000 µs` |

## 19. nfr 复跑（EV-039）

```
basis=round threshold_us=2000
per_round_us = mean 236 | p50 221 | p95 340 | max 2720
per_game_us  = mean 2885 | p50 2835 | p95 3562 | max 5920
I1~I6 per_step_sum = 0.4815 µs
Q-006：per_round mean 0.236 ms < threshold 2.000 ms  → 达标
```

**运行间波动（如实记录）**：批次 2 `per_round 134 µs`，批次 3 `236 µs`（`per_game` 1639 → 2885 µs）。
同一份代码、同一 200 局，`per_round` 仍有 ~1.8× 波动，说明该机器负载噪声不可忽略；
判据本身留了 8× 余量，不影响达标结论。

## 20. 批次 3 未完成项（如实登记）

| 项 | 状态 | 说明 |
|---|---|---|
| `rimj/server/`（HTTP + 手写 RFC6455 WS + 路由） | **未完成** | 依赖 session 已就绪，但工作量独立；`main.py` 当前为无头对局 |
| `rimj/view/`（UIModel / 观战 / 遮蔽） | **未完成** | 同上 |
| `rimj/bots/heuristic_bot.py`、`external.py`、`registry.py` | **未完成** | 仅 `random_bot` |
| `rimj/session/timeout.py`（独立最小堆定时器） | **合并** | 超时逻辑内联在 `match.py::_decide`，未单独成文件（见 §21） |
| 上帝视角让座 / 复盘只读视图的**端到端用例** | **未覆盖** | `Match.lock_godmode`/`open_replay` 已实现，但 e2e 只断言了重连与过期窗口 |
| `data/records/` 落在仓库内 | **未达成** | 无写权限，记录落 TMP；e2e 用 `RIMJ_RECORDS_DIR` 注入 |

## 21. 偏离 design-p2（批次 3）

| 偏离 | 理由 |
|---|---|
| `session/timers.py` 未独立成文件，超时内联在 `_decide` | 本轮只需要「到点自动动作」这一条路径；最小堆定时器在批次 4 随 WS 连接生命周期一起落地更有意义 |
| 记录目录由 **pwsh 预建**、Python 只写文件 | 沙箱下 Python 无法创建目录（EV-037 实测 `WinError 5`），这是环境约束而非设计选择 |
| `step` 回执用 `next{kind,window_id,pending}`，视图走独立 `view` 命令而非回执内 `views` | 满足「不广播给所有座位」；`views` 全量内嵌会让每次提交都携带 4 份视图，与单飞协议的开销口径冲突 |
| `main.py` 暂不监听 `--port` | 服务层在批次 4；先保证「能打完一整局并落盘」这条主链 |

---

# 批次 4 追加（服务层 + 视图层 + 定时器）

## 22. WS 帧层六项（EV-043，自研 RFC6455，零第三方）

```
PASS ws-1-handshake | Sec-WebSocket-Accept=s3pPLMBiTxaQ9kYGzzhZRbK+xOo=      ← RFC6455 §4.2.2 官方样例
PASS ws-2-mask | unmasked client frame -> close 1002 (client frames must be masked)
PASS ws-3-fragmentation | text 'he'+'llo' -> 'hello'
PASS ws-4-close | close handshake code=1000 reason='bye'
PASS ws-5-oversize | payload 2097152 bytes -> close 1009
PASS ws-6-binary | opcode=0x2 payload -> close 1003
```

`ws-1` 用的是 RFC6455 文档里的标准 key/accept 对（`dGhlIHNhbXBsZSBub25jZQ==` → `s3pPLMBiTxaQ9kYGzzhZRbK+xOo=`），
不是自造样例；`ws-6` 显式打印 `opcode=0x2`，对评审要核的「是否有二进制用例」直接可查。

## 23. HTTP 五条路由（EV-043）

```
PASS http-1-healthz | invariant_seq=1077 commit_seq=1077
PASS http-2-replay-list | entries=1 seeds=[20261214]
PASS http-3-replay-seed | events=2 steps=1065
PASS http-4-replay-404 | status=404 code=REPLAY_NOT_FOUND
PASS http-5-post-405 | status=405 code=METHOD_NOT_ALLOWED
```

## 24. 观战隔离与定时器（EV-043）

```
PASS view-1-follow-masked | own_hand=['1m','2m','3m'] opponents_masked=3 placeholders='?' counts=[13,13,14]
PASS view-2-god-mode | requires_confirm=True seated_seats=[0]
PASS view-3-uimodel | can_undo=False labels=['打 1m','自摸'] hint={'enabled': False, 'shanten': None, 'waits': []}
PASS view-4-godmode-seated | code=GOD_MODE_SEATED commit_seq=0 (unchanged)
PASS timers-1-300s-3s | human=300000ms bot=3000ms bot_fired_at=4s cancelled_after=0ms
```

**遮蔽占位的具体表示**：他家手牌为 `{"seat":i, "masked":true, "concealed_count":n, "tiles":["?"] * n}`
（`MASK_TILE = "?"`）；张数未知时显式 `concealed_count=None` + `tiles=[]`，**不编造 13 张**、也不塌陷成
`null` 玩家。跟随视角下本人手牌保持真实牌面，与 `opponents` 分离。

**上帝视角**：`errors.py` 里的码名是 **`GOD_MODE_SEATED`**（沿用批次 2 已定名，未按口头描述改名）。
让座后该座位令牌校验直接抛该码，且 `commit_seq` 保持 0（局面不变）、再次让座幂等。

## 25. 本批次 req_verify 退出码

| 证据 | 槽位 | 退出码 | 关键内容 |
|---|---|---|---|
| EV-040 | build | **0** | Rust 侧不变，编译通过 |
| EV-041 | unit | **0** | Rust 测试全过 |
| EV-042 | lint | **0** | R1~R7 仍绿（新增 view/server 全为 stdlib，依赖方向未被破坏） |
| EV-043 | functional | **0** | 示例 3 项 + e2e 全链路 + **16 项服务层检查**全过 |
| EV-044 | nfr | **0** | basis=round，门槛 2000 µs 未改 |

## 26. 环境绕行声明（非设计选择）

沙箱下 **Python 进程无法创建目录**（EV-037 实测 `PermissionError WinError 5`），因此：

* `scripts/test.ps1` 用 pwsh **预建** `rimj-records/<seed>` 与 `rimj-checks/replays/<seed>`；
* Python 只负责在这些已存在目录里**写文件**。

这是**环境绕行**，不是设计取舍。写权限（ESC-004）一旦生效，应改为由记录层自己
`os.makedirs`，与 design-p2 F-070 的原意一致。

## 27. 批次 4 未完成项（如实登记）

| 项 | 状态 | 说明 |
|---|---|---|
| `rimj/server/ws_server.py`（连接生命周期/广播/单连接异常隔离） | **未完成** | 帧层与路由已落地并有 16 项检查，但「WS 连接 ↔ Match 的实时驱动」未接 |
| `rimj/server/http_static.py` 独立文件 | **合并** | 静态服务并入 `router.py::_send_file`（含 MIME、路径穿越 403），未单独成文件 |
| `rimj/bots/heuristic_bot.py` | **未完成** | 尚未接入向听接口 |
| `rimj/bots/external.py` + `registry.py`（mjai 子进程崩溃隔离） | **未完成** | 本轮未做，**没有**伪造崩溃隔离证据 |
| `session/timers.py` 接入 WS 连接生命周期 | **部分** | 模块与口径已落地并有测试；与 `Match`/WS 的连接生命周期接线未完成 |
| `web/`（9 分区前端） | **未完成** | 批次 5 |

---

# 批次 5 追加（服务接线 + 外部座位 + 启发式 + 前端）

## 28. ws_server 单连接异常隔离（EV-049）

```
PASS ws-server-1-isolation | seats=[0,1,2,3] spectator=1 room_full=ROOM_FULL dead_closed=True
                             others_delivered=5 isolated_errors=2
PASS ws-server-2-detach-paused | match.disconnect(seat)=[1]
```

隔离证据链：①座位分配 `[0,1,2,3]`，第 5 个连接落观战位，超员抛 `ROOM_FULL`；
②一个连接 `send` 抛异常 → **只有它被摘除**（`dead_closed=True`），其余 5 条（4 玩家 + 1 观战）
仍收到广播；③坏 JSON 只回给该连接的 `PROTOCOL_ERROR`，其他连接 inbox 不变；
④某座位内部抛异常 → 只关该连接并记入 `isolated_errors`（2 条）；
⑤未知 `type` 被忽略、连接仍可继续提交；⑥断开 → `match.disconnect(seat)` 被调用（`Paused` 口径）。

## 29. external 崩溃隔离（EV-049，批次 4 欠账已还）

```
PASS external-1-crash-isolation | crashed='external bot is not running'
     takeovers=[(1, 'external')] other_seats_intact=True main_alive=True state=finished
PASS external-2-human-not-takeover | human-takeover-refused: seat kind 'human' is not eligible for takeover
```

做法：**真实 spawn 一个 Python 子进程再 `kill()` 它**（不是模拟状态位），随后
`ExternalBot.choose` 抛 `BotCrashed`；`Match._decide` 捕获后**只**把该座位换成随机决策方
（`takeovers=[(1,'external')]`），其余座位与桥接主进程继续，对局仍打到 `finished`。
真人座位走 `registry.fallback_for("human")` 直接 `ValueError` —— 真人**不适用接管**，只能等重连。

## 30. heuristic 批量（EV-049）

```
PASS heuristic-1-batch | completed=500/500 failures=0 steps=485504 elapsed=47.3s budget_hit=False
```

**500 局跑满，0 失败**，共 485,504 步。如实说明：`heuristic_bot` 目前是
**可见信息启发式**（和牌优先 → 手牌整齐时立直 → 打最孤立张 → 手牌 ≥10 张才鸣牌），
**不是**真正的向听/有效牌计算——后者需要引擎侧新增向听命令（批次 6），
因此本项证明的是**稳定性**（500 局 0 失败），不是向听准确度。

## 31. 前端静态检查（EV-049）

```
PASS web-1-files | css/tiles.css=73行 index.html=78行 js/actions.js=123行 js/board.js=126行 js/spectator.js=117行
PASS web-2-no-framework-no-image | no <img>, no image files, no third-party script, no framework markers
PASS web-3-nine-zones | zones=topbar,opponents,center,my-seat,hand,drawn,action-bar,hint-panel,spectator-bar
PASS web-4-css-tiles | 34 tile classes + aka + masked, 48x64, bg=#F5F2E8
PASS web-5-no-internal-refs | JS has no invariant,wall_order,wallOrder,concealedHand
PASS web-6-shortcuts | keys: 1~9 / r / Enter / Space; can_undo=false 由 UIModel 强制
PASS web-7-spectator-bar | 3 modes + god confirm dialog + timeline ◀◀ ◀ [n/N] ▶ ▶▶
```

文件清单（共 5 文件 517 行）：`web/index.html`(78)、`web/css/tiles.css`(73)、
`web/js/board.js`(126)、`web/js/actions.js`(123)、`web/js/spectator.js`(117)。

## 32. 本批次 req_verify 退出码

| 证据 | 槽位 | 退出码 | 关键内容 |
|---|---|---|---|
| EV-045 | build | **0** | Rust 侧未改 |
| EV-046 | unit | **0** | Rust 测试全过 |
| EV-047 | lint | **0** | R1~R7 仍绿（新增 view/server/bots 全 stdlib，依赖方向未破） |
| EV-048 | functional | 1 | 测试设计缺陷：观战位只有 1 个，`dead` 连接在超员断言后才 attach |
| EV-049 | functional | **0** | 示例 3 项 + e2e + server-checks 16 + **batch5-checks 12** 全过 |
| EV-050 | nfr | **0** | `per_round mean 131 µs < 2000 µs` |

端到端未被破坏：`seed=20261214 state=finished steps=1065 commit_seq=1077 invariant_seq=1077
invariant_failures=0`，重连指纹仍一致 `219f49b36d9caa9d`。

## 33. 批次 5 未完成项（如实登记）

| 项 | 状态 | 说明 |
|---|---|---|
| WS 真实 socket 接入（`router` ↔ `ws_server` 的 upgrade 路径） | **部分** | `ws_server` 用注入的 `send`/`close` 抽象，帧层与路由各自有测试；**真实 socket 的 HTTP Upgrade 串联未做** |
| `main.py` 监听 `--port` 并把 WS 接到 Match | **未完成** | 仍是无头对局；这是「浏览器能玩」的最后一公里 |
| `heuristic_bot` 的真实向听计算 | **未完成** | 需桥接新增向听命令（批次 6） |
| `web/selftest.html`（浏览器自检页） | **未完成** | design-p2 F-085 |
| 前端在真实浏览器中的渲染验证 | **未完成** | 无浏览器自动化；已用静态 + 协议检查替代（见 §31） |




