# GA 交付：日麻规则引擎（riichi-engine）: 规则服务器 + 真人网页界面 + 观战复盘

- 需求 ID：REQ-20261214-001
- 类型：normal
- 交付时间：2026-12-14T15:45:00.617Z
- 版本：1.0.0
- 分支：req/REQ-20261214-001
- base：b84d728fa00ea16b9c0456edaf04b16ef295b3e6
- HEAD：b8750e738d496bcef6743170b6ba9293f9c16e88

## 交付功能
# 需求澄清：日麻规则引擎（riichi-engine）: 规则服务器 + 真人网页界面 + 观战复盘

- 需求 ID：REQ-20261214-001
- 来源：`riichi-engine-plan.md`（计划书 v2.0）+ `riichi-engine-validation.md`（验证报告 v1.0）+ 澄清问答 Q-001~Q-013
- 事实源：`.requirements/REQ-20261214-001/`；版本化副本：`docs/REQ-20261214-001/`
- 变更记录：CR-001（scope，基线由 5 条刷新为 43 条；§2 由 9 张子表合并为 1 张连续表）；评审第 1 轮 5 条意见闭环（F-001 终端调试视图移出范围；F-002 定义 U1~U6；F-003 拆分两套优先级口径；F-005 REQ-701 改为可观察判据）；评审第 2 轮 2 条意见闭环（F-006 终端调试视图裁决统一改为引用 Q-013，覆盖 §4 第 5 项、§9 的 ANG-04/ANG-08/ANG-14（含提问编号列）、§10 末行、§10.1 的 ANG-04/ANG-08、§11 逐项对应段；F-007 §8 偏离表补 D6 引擎锁定行，表 6→7 行）

## 1. 背景与目标

**业务背景**：计划书与验证报告已定案采用 `riichi-mahjong` 作为日麻判定核心（B01 四用例三库精确通过、500/500 局压测、271 项自带测试全过）。但引擎本身只是「窗口式规则核心」，对外仍是裸接口，**没有一个真人能据以打牌的东西**。

**要解决的痛点**（按优先级）：

1. 引擎是 `NextStep::{AwaitWall, Choose, Finished}` 的窗口协议，且实测存在「同窗口首个座位提交后窗口即结算，后续 submit 返回 `Locked`」的坑（未处理时 500 局失败 246 局）。缺少会话驱动层，引擎不可用人。
2. 引擎内部状态是全量的，直接暴露会泄漏牌山顺序、他家手牌、他家听牌。缺少观测投影层，接进来就不公平。
3. 判定正确不等于**人能用**：缺少真人可操作的网页界面与实时观战/复盘界面。
4. 判定正确也缺少**可自动判定的证据链**：B02~B14 期望值尚未核算冻结，基准比对与万局压测没有固定基线。

**目标用户**：需求提出人本人（单人使用、单人维护），在 Windows 本机通过浏览器打四人日麻（1 真人 + 3 机器座位），并能实时观战与事后复盘。

**成功度量**（可量化，全部可判定）：

| 度量 | 目标值 | 判定方式 |
|---|---|---|
| 引擎层稳定性 | 万局 0 失败、单局 <2ms | Q-006 分层门槛，压测脚本输出局数与耗时 |
| 会话/服务层稳定性 | 千局 0 失败、单局 P95 <50ms（含桥接、不含网络） | 同上，会话层压测脚本输出 P95 |
| 链路稳定性 | 100 局 0 失败 | 客户端脚本端到端跑局并输出 |
| 判定一致性 | 与 mahjong 2.3.0 抽样比对一致率 100% | 逐例比对番/符/点 |
| 可复现性 | 同 `(seed, rules, actions)` 重放 100 次字节级一致 | 状态指纹比对 |
| 信息隔离 | V1~V5 + U1~U6 全通过（两套用例编号的定义分别见 REQ-302 与 §2 表下 U 用例说明） | 隔离单测断言 |
| 真人可用性 | 浏览器内从开局打到终局一局不漏 | 提出人实际操作走查 |

**不可量化的判定**：界面「好不好用」不做量化，仅要求上述可观察项（能打完一局、6 个面板信息正确、快捷键可用）通过，由提出人自验（Q-011）。

**交付节奏**：一次交付 M0~M6 全部（Q-007，提出人已接受单次评审体量大），里程碑沿用计划书 §7.4：M0 环境+骨架+B01 回归（1 天）→ M1 种子牌山+会话驱动+观测投影（4 天）→ M2 服务端+3 机器座位+伪真人（6.5 天）→ M3 网页界面可打牌（9.5 天）→ M4 观战+复盘（10.5 天）→ M5 万局压测+基准比对+一致性用例（12.5 天）→ M6 加固（13.5 天）。

## 2. 功能需求

按**用户可感知能力**分组（不按 S0~S9 流水线分组），每组 4~6 条；分组见「分组」列，共 9 组 43 条。

| ID | 分组 | 功能描述 | 验收标准 | 优先级 |
|---|---|---|---|---|
| REQ-101 | 引擎基线回归与可复现性 | B01 基准用例在 majsoul 预设下可回归 | 固定牌山跑 B01 四用例：荣和 發=5 番 40 符 8000（亲 12000）、荣和 2p=4 番 40 符 8000（亲 12000）、自摸 發=6 番 30 符 3000/6000、自摸 2p=5 番 30 符 2000/4000，四例输出逐例精确匹配 | P0 |
| REQ-102 | 引擎基线回归与可复现性 | 引擎自带测试作为回归基线 | `cargo +stable-x86_64-pc-windows-gnu test --all-features` 输出 271 passed / 0 failed | P0 |
| REQ-103 | 引擎基线回归与可复现性 | 同种子确定性重放 | 同一 `(seed, rules, actions)` 重放 100 次，每局末状态指纹（SHA-256）完全一致，0 次不一致 | P0 |
| REQ-104 | 引擎基线回归与可复现性 | 引擎层压测达标 | 进程内直连引擎跑 10000 局：0 失败，单局平均 <2ms | P0 |
| REQ-105 | 引擎基线回归与可复现性 | 每步不变量校验 | 每次状态迁移后校验 I1 点数守恒 / I2 牌数 136 / I3 每种牌 ≤4 / I4 手牌张数符合阶段 / I5 副露结构合法 / I6 无非法状态组合；万局压测中 0 次断言失败，且注入越界操作时能断言失败（证明校验真的生效） | P1 |
| REQ-201 | 窗口驱动与多座位仲裁 | 种子牌山生成 | `wall_from_seed(seed, mode)` 同 seed 两次调用牌山逐元素相同；`from_tile_sequence` 可注入固定牌山并精确复现某局走向；seed 写入对局元数据 | P0 |
| REQ-202 | 窗口驱动与多座位仲裁 | 窗口循环正确处理三类返回 | `AwaitWall` 送牌山后为 `Accepted`；`Choose` 按 `pending` 遍历；`Locked` 立即 break 出座位循环重回 `next()`；随机策略连跑 500 局 0 失败 | P0 |
| REQ-203 | 窗口驱动与多座位仲裁 | 多座位同窗口全部响应 | 对 `pending: SeatMap<bool>` 中每个 true 座位都取 options 并提交；构造双响/三响局面时两个/三个座位都能收到窗口且仲裁结果符合 majsoul 预设 | P0 |
| REQ-204 | 窗口驱动与多座位仲裁 | 非法动作拒绝与降级 | 注入非法动作返回 `Rejected` 时记录错误码，给一次重试；再失败则取 options 首个合法项；整个过程局面不变（前后状态指纹一致） | P0 |
| REQ-205 | 窗口驱动与多座位仲裁 | 超时分档与默认动作 | 真人座位 300s、机器座位 3s；机器座位超时提交 `Discard(drawn)` 或 `Pass`；真人超时先下发提示、到点后自动摸切，会话不中断 | P1 |
| REQ-206 | 窗口驱动与多座位仲裁 | 断线重连恢复对局 | 浏览器刷新/连接断开后凭令牌重连，恢复后的视图与断线前最后一次的手牌、副露、牌河、点数逐字段一致，可继续打到终局 | P0 |
| REQ-301 | 对外投影与可见性边界 | 版本化 PlayerViewV1 输出 | 每次动作后向对应座位下发 `PlayerViewV1`，含 schema_version/seat/round_wind/seat_wind/round_no/honba/kyotaku/scores/wall_remaining/hand/drawn/melds/furiten/riichi/discards/melds_public/riichi_flags/ippatsu_flags/dora_indicators/turn/phase/legal，字段齐全且可序列化 | P0 |
| REQ-302 | 对外投影与可见性边界 | 隔离断言 V1~V5 | V1 序列化不含他家手牌；V2 不含牌山/牌山顺序；V3 不含他家听牌与振听；V4 观战跟随视角他家手牌为遮蔽占位；V5 schema_version 不符时客户端拒绝解析。五项均为自动化断言 | P0 |
| REQ-303 | 对外投影与可见性边界 | 隔离由引擎投影承担而非手工删字段 | 使用引擎自带 `EventTracker::for_seat` / `SeatObservation` 生成视图；代码评审确认无「投影层手工遍历内部状态删字段」的实现 | P0 |
| REQ-304 | 对外投影与可见性边界 | UIModel 提供界面附
...[truncated 21231 chars]

## AI 编码参考
- D:\majiang/AGENTS.md

## 变更摘要
.gitignore                                         |  32 +
 AGENTS.md                                          | 176 +++++
 data/cases/cases.json                              |  37 ++
 data/cases/fixed_wall.txt                          |   1 +
 data/golden/golden.json                            | 136 ++++
 data/golden/sample_compare.jsonl                   | 304 +++++++++
 engine-bridge/Cargo.toml                           |  46 ++
 engine-bridge/contracts/player_view_v1.fields.json |  27 +
 engine-bridge/examples/b01_majsoul.rs              |  52 ++
 engine-bridge/examples/case_runner.rs              | 100 +++
 engine-bridge/examples/determinism_check.rs        |  54 ++
 engine-bridge/examples/sample_compare.rs           | 373 +++++++++++
 engine-bridge/examples/speed_probe.rs              |  63 ++
 engine-bridge/examples/wanju_stress.rs             | 223 +++++++
 engine-bridge/src/actparse.rs                      | 142 ++++
 engine-bridge/src/clock.rs                         |  86 +++
 engine-bridge/src/driver.rs                        | 260 ++++++++
 engine-bridge/src/errors.rs                        |  82 +++
 engine-bridge/src/invariants.rs                    | 402 ++++++++++++
 engine-bridge/src/lib.rs                           |  23 +
 engine-bridge/src/main.rs                          | 557 ++++++++++++++++
 engine-bridge/src/project.rs                       | 340 ++++++++++
 engine-bridge/src/protocol.rs                      | 119 ++++
 engine-bridge/src/record_out.rs                    |  57 ++
 engine-bridge/src/snapshot.rs                      |  53 ++
 engine-bridge/src/wallgen.rs                       | 109 +++
 engine-bridge/tests/driver_locked.rs               | 128 ++++
 engine-bridge/tests/invariants_inject.rs           | 254 +++++++
 engine-bridge/tests/wallgen_determinism.rs         |  84 +++
 scripts/build.ps1                                  | 143 ++++
 scripts/env.ps1                                    |  89 +++
 scripts/git_commit.ps1                             | 202 ++++++
 scripts/golden_gen.py                              | 427 ++++++++++++
 scripts/lib.ps1                                    | 103 +++
 scripts/serve.ps1                                  |  44 ++
 scripts/stress_engine.ps1                          |  37 ++
 scripts/stress_nfr.ps1                             |  91 +++
 scripts/test.ps1                                   | 243 +++++++
 src/rimj/__init__.py                               |   6 +
 src/rimj/bots/__init__.py                          |   1 +
 src/rimj/bots/external.py                          |  81 +++
 src/rimj/bots/heuristic_bot.py                     | 107 +++
 src/rimj/bots/random_bot.py                        |  16 +
 src/rimj/bots/registry.py                          |  63 ++
 src/rimj/bridge/__init__.py                        |   1 +
 src/rimj/bridge/client.py                          | 182 +++++
 src/rimj/config.py                                 | 104 +++
 src/rimj/contracts/__init__.py                     |   4 +
 src/rimj/contracts/errors.py                       |  85 +++
 src/rimj/contracts/view_schema.py                  |  73 +++
 src/rimj/invariants/__init__.py                    |   5 +
 src/rimj/invariants/fingerprint.py                 |  22 +
 src/rimj/invariants/recheck.py                     | 112 ++++
 src/rimj/main.py                                   | 332 ++++++++++
 src/rimj/records/__init__.py                       |   1 +
 src/rimj/records/writer.py                         | 118 ++++
 src/rimj/server/__init__.py                        |   1 +
 src/rimj/server/router.py                          | 305 +++++++++
 src/rimj/server/ws_frame.py                        | 238 +++++++
 src/rimj/server/ws_server.py                       | 202 ++++++
 src/rimj/session/__init__.py                       |   1 +
 src/rimj/session/human.py                          | 135 ++++
 src/rimj/session/match.py                          | 729 +++++++++++++++++++++
 src/rimj/session/timers.py                         |  98 +++
 src/rimj/telemetry/__init__.py                     |  44 ++
 src/rimj/view/__init__.py                          |   4 +
 src/rimj/view/masking.py                           |  35 +
 src/rimj/view/spectator.py                         |  62 ++
 src/rimj/view/ui_model.py                          |  52 ++
 tests/batch5_checks.py                             | 391 +++++++++++
 tests/consistency/__init__.py                      |   1 +
 tests/consistency/__main__.py                      |  50 ++
 tests/consistency/cases.py                         | 112 ++++
 tests/independent/_harness.py                      | 133 ++++
 tests/independent/artifact_gap_checks.py           |  73 +++
 tests/independent/bridge_contract_checks.py        | 258 ++++++++
 tests/independent/observability_checks.py          | 165 +++++
 tests/independent/replay_http_checks.py            | 357 ++++++++++
 tests/independent/session_flow_checks.py           | 321 +++++++++
 tests/independent/web_wiring_checks.py             | 103 +++
 tests/independent/ws_e2e_checks.py                 | 445 +++++++++++++
 tests/integration/e2e_full_game.py                 | 188 ++++++
 tests/integration/snapshot_replay_case.py          | 164 +++++
 tests/integration/ws_e2e.py                        | 189 ++++++
 tests/isolation/_fixture.py                        |  69 ++
 tests/isolation/check_static.py                    | 398 +++++++++++
 tests/isolation/run_isolation.py                   |  55 ++
 tests/isolation/test_u1_player_payload_boundary.py |  77 +++
 tests/isolation/test_u2_follow_masking.py          |  50 ++
 tests/isolation/test_u3_godmode_submit_rejected.py |  58 ++
 tests/isolation/test_u4_replay_step_view.py        |  67 ++
 tests/isolation/test_u5_illegal_action_state.py    |  94 +++
 tests/isolation/test_u6_no_engine_refs.py          |  82 +++
 tests/isolation/test_ui_action_labels.py           |  41 ++
 tests/isolation/test_ui_can_undo.py                |  33 +
 .../isolation/test_ui_payload_no_internal_refs.py  |  39 ++
 tests/isolation/test_ui_private_seat.py            |  33 +
 tests/isolation/test_ui_replay_readonly.py         |  31 +
 tests/isolation/test_ui_three_modes.py             |  34 +
 tests/isolation/test_v1_no_opponent_hand.py        |  33 +
 tests/isolation/test_v2_no_wall.py                 |  44 ++
 tests/isolation/test_v3_no_opponent_shanten.py     |  33 +
 tests/isolation/test_v4_follow_masking.py          |  34 +
 tests/isolation/test_v4_god_seat.py                |  45 ++
 tests/isolation/test_v5_client_reject.py           |  83 +++
 tests/isolation/test_v5_schema_reject.py           |  61 ++
 tests/nfr/link_stress.py                           | 220 +++++++
 tests/nfr/session_stress.py                        | 231 +++++++
 tests/serve_smoke.py                               | 189 ++++++
 tests/server_checks.py                             | 566 ++++++++++++++++
 web/css/tiles.css                                  |  73 +++
 web/index.html                                     | 115 ++++
 web/js/actions.js                                  | 259 ++++++++
 web/js/board.js                                    | 126 ++++
 web/js/spectator.js                                | 117 ++++
 web/selftest.html                                  | 144 ++++
 116 files changed, 15402 insertions(+)

## 测试结论
通过

## 证据
- EV-001 build exit=1 baseline=true log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-001-build.log
- EV-002 unit exit=1 baseline=true log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-002-unit.log
- EV-003 functional exit=1 baseline=true log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-003-functional.log
- EV-004 lint exit=1 baseline=true log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-004-lint.log
- EV-005 nfr exit=1 baseline=true log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-005-nfr.log
- EV-006 build exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-006-build.log
- EV-007 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-007-build.log
- EV-008 build exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-008-build.log
- EV-009 build exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-009-build.log
- EV-010 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-010-build.log
- EV-011 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-011-build.log
- EV-012 build exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-012-build.log
- EV-013 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-013-build.log
- EV-014 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-014-build.log
- EV-015 build exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-015-build.log
- EV-016 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-016-build.log
- EV-017 unit exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-017-unit.log
- EV-018 unit exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-018-unit.log
- EV-019 unit exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-019-unit.log
- EV-020 unit exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-020-unit.log
- EV-021 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-021-unit.log
- EV-022 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-022-nfr.log
- EV-023 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-023-nfr.log
- EV-024 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-024-build.log
- EV-025 lint exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-025-lint.log
- EV-026 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-026-lint.log
- EV-027 lint exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-027-lint.log
- EV-028 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-028-unit.log
- EV-029 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-029-lint.log
- EV-030 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-030-functional.log
- EV-031 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-031-nfr.log
- EV-032 build exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-032-build.log
- EV-033 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-033-lint.log
- EV-034 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-034-build.log
- EV-035 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-035-unit.log
- EV-036 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-036-lint.log
- EV-037 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-037-functional.log
- EV-038 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-038-functional.log
- EV-039 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-039-nfr.log
- EV-040 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-040-build.log
- EV-041 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-041-unit.log
- EV-042 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-042-lint.log
- EV-043 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-043-functional.log
- EV-044 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-044-nfr.log
- EV-045 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-045-build.log
- EV-046 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-046-unit.log
- EV-047 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-047-lint.log
- EV-048 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-048-functional.log
- EV-049 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-049-functional.log
- EV-050 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-050-nfr.log
- EV-051 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-051-build.log
- EV-052 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-052-unit.log
- EV-053 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-053-lint.log
- EV-054 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-054-functional.log
- EV-055 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-055-nfr.log
- EV-056 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-056-functional.log
- EV-057 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-057-functional.log
- EV-058 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-058-functional.log
- EV-059 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-059-build.log
- EV-060 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-060-unit.log
- EV-061 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-061-lint.log
- EV-062 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-062-functional.log
- EV-063 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-063-nfr.log
- EV-064 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-064-build.log
- EV-065 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-065-unit.log
- EV-066 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-066-lint.log
- EV-067 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-067-functional.log
- EV-068 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-068-nfr.log
- EV-069 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-069-functional.log
- EV-070 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-070-functional.log
- EV-071 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-071-build.log
- EV-072 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-072-unit.log
- EV-073 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-073-lint.log
- EV-074 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-074-nfr.log
- EV-075 nfr exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-075-nfr.log
- EV-076 nfr exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-076-nfr.log
- EV-077 nfr exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-077-nfr.log
- EV-078 nfr exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-078-nfr.log
- EV-079 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-079-build.log
- EV-080 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-080-unit.log
- EV-081 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-081-lint.log
- EV-082 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-082-functional.log
- EV-083 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-083-build.log
- EV-084 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-084-unit.log
- EV-085 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-085-lint.log
- EV-086 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-086-functional.log
- EV-087 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-087-nfr.log
- EV-088 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-088-functional.log
- EV-089 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-089-functional.log
- EV-090 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-090-functional.log
- EV-091 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-091-nfr.log
- EV-092 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-092-build.log
- EV-093 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-093-unit.log
- EV-094 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-094-lint.log
- EV-095 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-095-build.log
- EV-096 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-096-unit.log
- EV-097 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-097-lint.log
- EV-098 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-098-functional.log
- EV-099 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-099-nfr.log
- EV-100 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-100-build.log
- EV-101 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-101-unit.log
- EV-102 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-102-lint.log
- EV-103 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-103-functional.log
- EV-104 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-104-nfr.log
- EV-105 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-105-functional.log
- EV-106 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-106-build.log
- EV-107 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-107-unit.log
- EV-108 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-108-functional.log
- EV-109 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-109-functional.log
- EV-110 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-110-functional.log
- EV-111 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-111-functional.log
- EV-112 lint exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-112-lint.log
- EV-113 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-113-lint.log
- EV-114 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-114-build.log
- EV-115 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-115-unit.log
- EV-116 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-116-lint.log
- EV-117 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-117-functional.log
- EV-118 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-118-nfr.log
- EV-119 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-119-build.log
- EV-120 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-120-unit.log
- EV-121 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-121-lint.log
- EV-122 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-122-functional.log
- EV-123 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-123-nfr.log
- EV-124 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-124-functional.log
- EV-125 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-125-build.log
- EV-126 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-126-unit.log
- EV-127 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-127-lint.log
- EV-128 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-128-functional.log
- EV-129 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-129-nfr.log
- EV-130 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-130-build.log
- EV-131 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-131-unit.log
- EV-132 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-132-lint.log
- EV-133 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-133-functional.log
- EV-134 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-134-nfr.log
- EV-135 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-135-build.log
- EV-136 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-136-unit.log
- EV-137 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-137-functional.log
- EV-138 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-138-functional.log
- EV-139 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-139-functional.log
- EV-140 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-140-functional.log
- EV-141 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-141-functional.log
- EV-142 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-142-functional.log
- EV-143 lint exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-143-lint.log
- EV-144 lint exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-144-lint.log
- EV-145 nfr exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-145-nfr.log
- EV-146 nfr exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-146-nfr.log
- EV-147 nfr exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-147-nfr.log
- EV-148 nfr exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-148-nfr.log
- EV-149 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-149-nfr.log
- EV-150 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-150-nfr.log
- EV-151 nfr exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-151-nfr.log
- EV-152 nfr exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-152-nfr.log
- EV-153 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-153-nfr.log
- EV-154 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-154-nfr.log
- EV-155 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-155-functional.log
- EV-156 lint exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-156-lint.log
- EV-157 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-157-build.log
- EV-158 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-158-unit.log
- EV-159 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-159-lint.log
- EV-160 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-160-functional.log
- EV-161 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-161-nfr.log
- EV-162 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-162-build.log
- EV-163 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-163-unit.log
- EV-164 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-164-lint.log
- EV-165 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-165-functional.log
- EV-166 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-166-functional.log
- EV-167 nfr exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-167-nfr.log
- EV-168 functional exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-168-functional.log
- EV-169 nfr exit=1 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-169-nfr.log
- EV-170 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-170-functional.log
- EV-171 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-171-nfr.log
- EV-172 build exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-172-build.log
- EV-173 unit exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-173-unit.log
- EV-174 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-174-lint.log
- EV-175 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-175-nfr.log
- EV-176 functional exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-176-functional.log
- EV-177 lint exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-177-lint.log
- EV-178 nfr exit=0 baseline=false log=D:\majiang\.requirements\REQ-20261214-001\evidence\EV-178-nfr.log

## 缺陷
- BUG-001 blocker verified REQ-801：golden 生成/冻结资产缺失（scripts/golden_gen.py 与 data/golden/ 均不存在），B02~B14 无法复算与自动回归
- BUG-002 blocker verified REQ-802：抽样 ≥200 例双向比对的生成器与用例集缺失（sample_compare.rs / data/cases 不存在）
- BUG-003 major verified REQ-804：一致性用例集无法独立运行（tests/consistency/ 与 examples/case_runner.rs 缺失，consistency 套件仍 SKIP）
- BUG-004 major verified REQ-301：终局视图多出第 23 个字段 final_scores，与 Python 侧 22 字段契约互斥
- BUG-005 major verified REQ-703：复盘 `?step=n` 与桥接 `replay` 都不返回第 n 步视图（只有事件行+摘要），逐字段一致性无法实现
- BUG-006 major verified REQ-702/701：WS 上行 `mode` 帧未派发（ws_server.on_text 只处理 choose/reconnect），三模式端到端不可用
- BUG-007 major verified REQ-701/704/605：前端从未调用 RimjSpectator.bind()，三模式切换/复盘时间轴/隐藏提示按钮全部点不动
- BUG-008 major verified REQ-401：端口占用检测失效（同一端口第二次绑定居然成功，PortInUse 永不触发，退出码 3 分支不可达）
- BUG-009 major verified REQ-502：`--players heuristic` 未注册启发式决策方（build_match 只处理 random），该座位退化为 auto_choice
- BUG-010 major verified REQ-503：`--players external` 被启动参数拒绝（VALID_BOT_KINDS 缺 external），外部 mjai 子进程座位无法在生产路径启用
- BUG-011 major verified REQ-205：机器座位 3s 超时无系统兜底（决策方阻塞时整局卡住，Timers.due 无调用点）
- BUG-012 major verified REQ-903：上帝视角留痕未落 godmode.jsonl（被写进 events.jsonl，污染事件流且 has_godmode 恒 False）
- BUG-013 minor verified REQ-105：桥接 ping 回执把 invariant_seq 同时填进 commit_seq（字段语义错位）
- BUG-014 major verified REQ-202/501：每局首次送牌山用 window 0 提交，被引擎以 WrongWindow{expected:1} 拒绝（每局 1 次重试）

## 通用改进项
IMP-0031、IMP-0032、IMP-0033、IMP-0034、IMP-0035、IMP-0036、IMP-0037、IMP-0038、IMP-0039

## 改进项摘要
IMP-0001 [P0] 并行会话对同一需求的写入缺少乐观并发控制与幂等保护（8 次）
IMP-0003 [P0] 同一根因的评审意见被多个评审人重复提出，缺少去重与合并（6 次）
IMP-0024 [P0] 跨交付件的可追溯与完整性缺口靠人工评审兜底（6 次）
IMP-0002 [P0] 覆盖与计数等一致性结论缺少机械核验，仅靠作者自述（5 次）
IMP-0004 [P0] 跨文档与状态派生字段的引用缺少引用完整性校验（3 次）

## 已知限制
已知限制：① Cargo.lock 未入库（构建用 TMP 镜像离线解析）；② data/records 落 TMP + pwsh 预建目录（环境绕行）；③ heuristic_bot 为可见信息启发式非真向听；④ 无浏览器渲染自动化（静态/协议检查 + selftest.html 人工确认）；⑤ 浏览器渲染与真实 DOM 交互未自动化；⑥ 引擎层 Q-006 口径按 ESC-005/007 为 per_round（一档 2ms、二档 50ms）；⑦ B02~B14 golden 以 mahjong 2.3.0 复算冻结、人工核算降级为抽查（Q-005=A）；⑧ 三麻整体下期（Q-003=D）；⑨ 终端调试视图不做（Q-013=A）。

## 交付物位置
- 控制目录：D:\majiang
- 代码目录：D:\majiang
- 需求目录：D:\majiang/.requirements/REQ-20261214-001
- AI 编码参考：D:\majiang/AGENTS.md