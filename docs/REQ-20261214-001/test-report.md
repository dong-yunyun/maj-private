# 测试报告 — REQ-20261214-001 日麻规则引擎（riichi-engine）

- 需求：REQ-20261214-001（规则服务器 + 真人网页界面 + 观战复盘）
- 阶段：testing；作者：req-tester（测试角色）
- 测试计划：`test-plan.md` v2（`61dd858fc3ac4cdca65556c57ad831207313c28eb580bfa9c200f4232014487b`）
- 代码：分支 `req/REQ-20261214-001`，HEAD `3e9313d`，最终代码指纹 `b5f1da6918`
- 证据：EV-170~EV-174（开发角色在当前 HEAD 上跑的五槽）、EV-175（本次引擎层单档复测）、EV-176~EV-178（测试角色本人当前 HEAD 复跑：functional / lint / nfr）

## 1. 执行摘要

| 槽位 | 命令 | 退出码 | 证据 | 最终指纹 |
|---|---|---|---|---|
| build | `pwsh -NoProfile -File scripts/build.ps1` | 0 | EV-172 | b5f1da6918 |
| unit | `pwsh -NoProfile -File scripts/test.ps1 -Suite unit` | 0 | EV-173 | b5f1da6918 |
| functional | `pwsh -NoProfile -File scripts/test.ps1 -Suite functional` | 0 | EV-170（开发角色）；EV-176（测试角色复跑，262.3s） | b5f1da6918 |
| lint | `pwsh -NoProfile -File scripts/test.ps1 -Suite static` | 0 | EV-174（开发角色）；EV-177（测试角色复跑） | b5f1da6918 |
| nfr | `pwsh -NoProfile -File scripts/stress_nfr.ps1` | 0 | EV-171（开发角色，577.9s）；EV-178（测试角色复跑，564.9s） | b5f1da6918 |

- 60 条 TC 全部执行并 PASS（59 条自动化 + TC-036 以替代证据判定，见 §2/§6）；**重跑后仍红 0 条**。
- 缺陷 **14 条全部 verify 通过并关闭**（BUG-001~BUG-014，含 blocker 2 条）。
- 测试角色在当前 HEAD 上自行复跑了 functional/lint/nfr（EV-176/177/178）与引擎层单档（EV-175），结果与开发角色所留 EV-170~174 一致。

## 2. 用例结果

> 证据列给出本报告采信的 EV；「EV-176」为测试角色在当前 HEAD 复跑的 functional（exit=0），「EV-177」为 lint（exit=0），「EV-178」为 nfr（exit=0），「EV-175」为引擎层单档复测，「EV-170/171/172/173/174」为开发角色在同指纹上的运行。

| TC | 结果 | 证据（摘要） |
|---|---|---|
| TC-001 | PASS | EV-176：b01 四例 han/total 与期望一致（b01_ron_hatsu 5 番 40 符 8000；b01_ron_2p 4 番 40 符 8000；b01_tsumo_hatsu 6 番 30 符 12000；b01_tsumo_2p 5 番 30 符 8000），golden compare cases=11 diffs=0 |
| TC-002 | PASS | EV-173：本需求 crate 单测全过（2+4+8+8=22 passed，0 failed）。REQ-102 的 271 passed 为 vendor 引擎自带基线（EV-014：237+7+11+7+5+4=271 passed，0 failed；vendor 只读零写入，本需求未改 vendor） |
| TC-003 | PASS | EV-176：functional exit=0，含 `example-determinism_check`（100 次重放）步骤退出 0；EV-173 的 wall_001/wall_005 确定性用例通过 |
| TC-004 | PASS | EV-175：`wanju_stress --games 10000` → finished_games=10000、failed_games=0、per_round mean 221µs（p50 217 / p95 246）< 2000µs 门槛、per_game mean 2711µs；EV-178 三档全跑 exit=0 |
| TC-005 | PASS | EV-176：`accepted=1074 locked=4 rejected=1 steps=1079 seq=1078 finished=True`（invariant.seq == accepted+locked） |
| TC-006 | PASS | EV-176：`pong={'invariant_seq': 1078, 'commit_seq': 1074}`，与 accepted=1074/locked=4 对齐 |
| TC-007 | PASS | EV-173：wall_001~wall_008 全过（同 seed 同牌山、不同 seed 不同、显式序列往返、长度/副本边界、round_seed 确定性）；EV-176 bridge 整局驱动 |
| TC-008 | PASS | EV-176：`submitted=[(5, 0), (5, 1)] -> next='await_wall'`（Locked 立即收窗、pending 由回执重算） |
| TC-009 | PASS | EV-176：`asked=[0, 1] submitted=[0, 1]`（两个 true 座位都被询问并提交，false 座位不被询问） |
| TC-010 | PASS | EV-176：`code=ILLEGAL_ACTION reason=unmappable fatal=False digest_equal=True seq=1->1`（无法映射的上行不改局面、不推 seq） |
| TC-011 | PASS | EV-176：`submitted=['dahai 9z', 'pass'] state=failed seq=0`（W4 只重试 1 次、用尽转 Failed、rejected 不推 seq） |
| TC-012 | PASS | EV-176：`[timers-evidence] elapsed_ms=120000 (>0) remaining_ms=180000 reconnect=180000->170000 cancel_elapsed_ms=130000 cancel_remaining_ms=0 bot_due_elapsed_ms=4000`（server-checks 步骤 exit=0） |
| TC-013 | PASS | EV-176：`elapsed=3.01s timeouts=1 elapsed_ms=3016`（4s 慢决策方在 3s 门槛处被系统兜底） |
| TC-014 | PASS | EV-176：functional exit=0 含 `e2e-full-game`（整局 + 断线重连 + 过期窗口）；EV-170/EV-176 同指纹 |
| TC-015 | PASS | EV-176：`fields_equal=10 decided=options window=104`（重连后 10 个字段逐字段一致并收到 options 可继续） |
| TC-016 | PASS | EV-176：运行中 view `fields=22 schema_version=1`，且无 invariant{} |
| TC-017 | PASS | EV-176：`seat=0 token_len=32 view_fields=22`（welcome + options.view 契约） |
| TC-018 | PASS | EV-176：`finished fields=22 schema_version=1 extra=[] missing=[]`（终局视图被 Python `validate_view` 接受） |
| TC-019 | PASS | EV-177：`RESULT: OK (19 isolation tests)`（V1~V5、U1~U6 等 19 项全过） |
| TC-020 | PASS | EV-177：`RESULT: OK (R1~R8 all green)` |
| TC-021 | PASS | EV-176：functional exit=0（server-checks 中 view-1/view-2/view-3 与 UIModel 检查全部通过） |
| TC-022 | PASS | EV-176：`按需端口=50898 复现=PortInUse；main.py 退出码=3 且带换端口提示` |
| TC-023 | PASS | EV-176：`bots={1: 'HeuristicBot', 2: 'RandomBot', 3: 'RandomBot'}`；`[heuristic-evidence] completed=500/500 failures=0 steps=496007 elapsed=193.9s rate=2.58 games/s` |
| TC-024 | PASS | EV-176：`code=TOKEN_INVALID retry_allowed=False` |
| TC-025 | PASS | EV-176：`code=STALE_WINDOW retry_allowed=True` |
| TC-026 | PASS | EV-176：`garbage=PROTOCOL_ERROR unknown_reply=None match_state='running'` |
| TC-027 | PASS | EV-176：functional exit=0（server-checks ws-1~ws-8 全过：握手/掩码/分片/关闭/1009/1003/服务端帧无掩码） |
| TC-028 | PASS | EV-178：`games=1000 finished=1000 failures=0 … retries=0`（会话层千局 0 非法动作重试） |
| TC-029 | PASS | EV-176：`players=['human', 'external', 'random', 'random']`（`--players external` 被接受） |
| TC-030 | PASS | EV-176：functional exit=0 含 `e2e-full-game`（1 真人 + 3 机器整局，点数守恒） |
| TC-031 | PASS | EV-176：functional exit=0（batch5 web-4-css-tiles：34 牌类 + aka + masked、48×64、底色 F5F2E8，已用正则断言） |
| TC-032 | PASS | EV-176：functional exit=0（batch5 web-3-nine-zones：九区 id 齐全） |
| TC-033 | PASS | EV-177：test_u1_player_payload_boundary / test_u6_no_engine_refs PASS；EV-176 TC-017 view 22 字段 |
| TC-034 | PASS | EV-177：test_u5_illegal_action_state PASS；EV-176 TC-011 W4 行为 |
| TC-035 | PASS | EV-176：`hint-toggle=['web/index.html x1', 'web/js/spectator.js x1'] bind_calls=['web/index.html x2']` |
| TC-036 | PASS | 自动化替代证据：EV-176 的 `ws-e2e`（真实 socket 整局，非脚本真人）+ TC-035/037/044 的绑定可达性断言；真实浏览器走查由提出人按 Q-011 自验（test-plan §9.3 G-01 已登记「不可自动化」，本行按替代证据判定，不声称已做像素级自动化） |
| TC-037 | PASS | EV-176：`bind=['web/index.html x2'] up=['web/js/actions.js x2'] down=['web/js/actions.js x1']` |
| TC-038 | PASS | EV-177：test_u2_follow_masking / test_v4_follow_masking PASS（遮蔽占位 = MASK_TILE，张数 = concealed_count） |
| TC-039 | PASS | EV-176：`mode='god' banner='上帝视角 · 全可见（开启后本局不可切回玩家座位）'` |
| TC-040 | PASS | EV-176：`code=GOD_MODE_SEATED commit_seq=56->56` |
| TC-041 | PASS | EV-176：`first step=1 fields=22 | mid step=589 fields=22 | last step=1179 fields=22` |
| TC-042 | PASS | EV-176：`'-1'->422, '0'->422, '1.5'->422, '1180'->422, '999999'->422, 'abc'->422，''(空)->200 全量详情` |
| TC-043 | PASS | EV-176：`tampered step -> 422 REPLAY_MISMATCH；detail -> 200` |
| TC-044 | PASS | EV-176：`timeline=['web/index.html x1', 'web/js/spectator.js x2'] bind=['web/index.html x2'] replay_seek=2` |
| TC-045 | PASS | EV-176：`golden_gen.py 在盘；data/golden=['golden.json', 'sample_compare.jsonl']`；`[golden] compare golden=… golden.json cases=11 diffs=0` |
| TC-046 | PASS | EV-176：`sample_compare 在盘；data/cases=['cases.json', 'fixed_wall.txt']`；`[sample-compare] total=304 compared=304 mismatches=0 rate=100.00%`（categories 含 chiitoitsu/kokushi/open/riichi/ryuukyoku） |
| TC-047 | PASS | EV-178：`recheck_emits=3920`；EV-176 `[recheck] mode=visible detail="" failed=null … tag="periodic"` |
| TC-048 | PASS | EV-176：`tests/consistency=['__init__.py', '__main__.py', 'cases.py']`；`[consistency] RESULT: OK`、`[consistency] passed=2 total=2` |
| TC-049 | PASS | EV-178：`games=1000 finished=1000 failures=0 … p50_round_us=32824.3 p95_round_us=37079.2 threshold_us=50000 … p50_game_ms=393.5 p95_game_ms=451.3 … retries=0`；EV-171 复证 `p95_round_us=38054.2`。判据按 ESC-007 裁定 A：per_round P95 < 50ms；per_game 仅透明记录 |
| TC-050 | PASS | EV-178：`[nfr-link-evidence] games=100 failures=0 decisions=28186 elapsed_s=101.3`；EV-171 同（`games=100 failures=0`） |
| TC-051 | PASS | EV-176：`files=['events.jsonl', 'meta.json', 'settlement.json', 'snapshot.json'] meta.seed=20261224 preset=majsoul replay_steps=1179` |
| TC-052 | PASS | EV-176：`[snapshot-replay] RESULT: PASS`（恢复前后摘要命中、点数一致、replay 首/中/末三点对账 ok=True） |
| TC-053 | PASS | EV-176：`godmode.jsonl lines=1 events_lines=1` |
| TC-054 | PASS | EV-176：`scanned_files=22 identity_hits=0` |
| TC-055 | PASS | EV-176：`healthz_fields=10 emit_stages=('bridge', 'invariant', 'recheck', 'record') design_tags=11`（11 vs 4 为已登记观察项，不是失败判据） |
| TC-056 | PASS | EV-176：`constants={HUMAN_TIMEOUT_S:300, HUMAN_WARN_S:270, BOT_TIMEOUT_S:3, HUMAN_TIMEOUT_MS:300000, HUMAN_WARN_MS:270000, BOT_TIMEOUT_MS:3000, human.HUMAN_TIMEOUT_S:300, human.HUMAN_HINT_S:270} human_imports_timers=False`（已记为观察项，非失败判据） |
| TC-057 | PASS | EV-176：`append -> RECORD_WRITE_FAILED；session -> failed/RECORD_WRITE_FAILED` |
| TC-058 | PASS | EV-173：invariants_inject 8 项全过（inv001~inv008：I1~I6 各自当步触发、报告 6 项、不短路） |
| TC-059 | PASS | EV-176：`list_entries=4 incomplete_seed=20261227 -> 404 REPLAY_NOT_FOUND` |
| TC-060 | PASS | EV-176：`first step=1 fields=22 | mid step=589 fields=22 | last step=1179 fields=22`（桥接 replay 视图 == /replay?step=n 视图，逐字段相等） |

重跑后仍为 FAIL 的用例：**无**。

## 3. NFR 验证结果

> 每行给出结果与证据 ID；口径与 test-plan §3 一致，Q-006 第二档按 **ESC-007 裁定 A**（per_round，门槛 50ms 不变）。

| 指标 | 结果 | 验证方法与证据 |
|---|---|---|
| 三档压测门槛 | **PASS** | 一档引擎：EV-175 `games=10000 finished_games=10000 failed_games=0 rounds=118949 invariant_steps=10062343 per_round mean=221µs p95=246µs < 2000µs`（EV-178 三档全跑 exit=0 复证）。二档会话：EV-178 `games=1000 finished=1000 failures=0 p95_round_us=37079.2 < 50000`（EV-171 `38054.2` 复证），ESC-007 per_round 口径；`per_game p95=451.3ms` 仅透明记录、不作判据。三档链路：EV-178 `games=100 failures=0`（EV-171 同）。 |
| 失败回滚与超时降级 | PASS | EV-176：TC-011（W4 重试/不再降级）、TC-013（机器 3s 兜底 `elapsed=3.01s timeouts=1`）、TC-057（记录写失败终止性 Failed）、TC-051/052（落盘与快照恢复）；EV-178 `retries=0`（1000 局 0 次被拒提交） |
| 后续扩展点 | 不适用 | 澄清件 §7 标 P3（三麻/多真人不在本期，不建抽象层），仅登记 |
| 观测泄漏与会话校验 | PASS | EV-177：19 isolation tests（V1~V5、U1~U6）+ R1~R8；EV-176：TC-016/TC-017（22 字段无 invariant）、TC-024（TOKEN_INVALID）、TC-025（STALE_WINDOW）、TC-040（GOD_MODE_SEATED 且 commit_seq 不变） |
| 真人身份信息 | PASS | EV-176：TC-054 `scanned_files=22 identity_hits=0`（记录/日志目录字段白名单扫描） |
| 许可证合规 | PASS | 依赖清单审查：仅 vendor 引擎（MIT OR Apache-2.0）+ 缓存内 serde 系；Python 服务层零第三方依赖由 EV-177 R7 断言（`rimj/**` 仅标准库与 `rimj.*`） |
| 对外 Schema | PASS | EV-177：test_v5_client_reject / test_v5_schema_reject PASS（schema_version≠1 拒绝解析）；EV-176 TC-017 schema_version=1 |
| 契约版本化与依赖方向 | PASS | EV-177：R1~R8 all green（含 R8 22 字段跨语言对拍）；EV-176：TC-018 终局视图被 Python 白名单接受、TC-016/TC-017 字段集合恰好 22 |
| 确定性与用例独立性 | PASS | EV-176：functional 含 `determinism_check`（100 次重放）exit=0、`[replay] step=1/541/1083 ok=True` 重放对账、TC-048 `tests.consistency` 独立运行 passed=2/2 |
| 每局可复盘 | PASS | EV-176：TC-051（events/meta/settlement/snapshot 齐全）、TC-041/042（?step 三点可取、非法下标 422）、TC-043（污染 422）、TC-059（list/404）、TC-060（逐字段一致） |
| 界面可用性 | PASS | EV-176：TC-035/TC-037/TC-044（`RimjSpectator.bind` 调用点、mode 上下行、replay_seek、时间轴计数器与边界禁用）；batch5 静态检查（九区/34 牌/快捷键）在 EV-176 中 exit=0。浏览器像素级渲染与 1280×800 不重叠无自动化（G-01/G-02 已登记），由提出人按 Q-011 走查（替代证据见 TC-036 行） |
| 运行环境收敛 | PASS | EV-172 build exit=0（GNU 三元组 `+stable-x86_64-pc-windows-gnu`、TMP 镜像、离线）；EV-173/EV-177 单测与静态断言；EV-177 R7 零第三方 |
| 多语言 | 不适用 | 澄清件 §7 标 P3（仅中文、单人本地），仅登记 |
| 记录保留策略 | PASS | EV-176：TC-051 记录四文件齐全；TC-059 list 只列完整对局（4 条）；无自动清理路径（代码评审确认） |
| 记录体积与构建资源 | PASS | 澄清件 §7 标 P2、仅记录不作失败判据：EV-176 TC-051 输出单局记录文件清单；构建耗时见 EV-172/EV-173 的 durationMs；未设阈值 |
| 启动与排障 | PASS | EV-176：TC-022（同端口二次绑定抛 PortInUse、main.py 退出码 3 + 换端口提示）、TC-055（/healthz 10 字段）、TC-047（[recheck] 行，EV-178 recheck_emits=3920）、TC-052（重启续局） |

**Q-006 三档数字（最终 HEAD，EV-178 / EV-175）**

| 档 | 局数 | 失败 | 关键数字 | 判定 |
|---|---|---|---|---|
| 一档 引擎 | 10000 | 0 | per_round mean **221 µs**（p50 217 / p95 246），per_game mean 2711 µs（EV-175） | PASS（per_round < 2000µs；ESC-005） |
| 二档 会话 | 1000 | 0 | per_round p50 **32.8 ms** / p95 **37.1 ms**；per_game p50 393.5 ms / p95 451.3 ms；`retries=0`；`invariant_emits == invariant_seq_sum == 1,069,508`；`recheck_emits=3920` | PASS（per_round P95 < 50ms；ESC-007 裁定 A） |
| 三档 链路 | 100 | 0 | decisions=28,186，elapsed 101.3s | PASS |

## 4. 缺陷闭环情况

| 缺陷 | 严重度 | 关联 TC | 状态 | 复验证据 |
|---|---|---|---|---|
| BUG-001 REQ-801 golden 资产缺失 | blocker | TC-045 | **verified / closed** | EV-176：golden cases=11 diffs=0，`golden_gen.py`/`data/golden` 在盘 |
| BUG-002 REQ-802 抽样比对资产缺失 | blocker | TC-046 | **verified / closed** | EV-176：sample_compare 304/304，mismatches=0，rate=100%，`data/cases` 在盘 |
| BUG-003 REQ-804 一致性用例集缺失 | major | TC-048 | **verified / closed** | EV-176：`python -m tests.consistency --cases data/cases` exit=0，passed=2/2 |
| BUG-004 REQ-301 终局视图 23 键 | major | TC-018 | **verified / closed** | EV-176：`finished fields=22 extra=[] missing=[]` |
| BUG-005 REQ-703 复盘无第 n 步 view | major | TC-041/TC-060 | **verified / closed** | EV-176：TC-041/TC-060 三点 fields=22；EV-177：test_u4_replay_step_view PASS |
| BUG-006 REQ-702/701 mode 上行未派发 | major | TC-039 | **verified / closed** | EV-176：`mode='god' banner='上帝视角 · 全可见…'` |
| BUG-007 REQ-701/704/605 前端 bind 未调用 | major | TC-035/037/044 | **verified / closed** | EV-176：bind_calls/up/down/replay_seek 全部命中 |
| BUG-008 REQ-401 PortInUse 不可达 | major | TC-022 | **verified / closed** | EV-176：PortInUse 复现 + main 退出码 3 |
| BUG-009 REQ-502 heuristic 未接线 | major | TC-023 | **verified / closed** | EV-176：bots[1]=HeuristicBot；heuristic 500/500 failures=0 |
| BUG-010 REQ-503 external 不可启用 | major | TC-029 | **verified / closed** | EV-176：`players=['human','external','random','random']` 被接受 |
| BUG-011 REQ-205 机器 3s 无兜底 | major | TC-013 | **verified / closed** | EV-176：`elapsed=3.01s timeouts=1 elapsed_ms=3016` |
| BUG-012 REQ-903 留痕未落 godmode.jsonl | major | TC-053 | **verified / closed** | EV-176：`godmode.jsonl lines=1 events_lines=1` |
| BUG-013 REQ-105 ping commit_seq 语义错位 | minor | TC-006 | **verified / closed** | EV-176：`pong={'invariant_seq': 1078, 'commit_seq': 1074}` 与 accepted=1074 对齐 |
| BUG-014 REQ-202/501 每局首局块山 window 0 | major | TC-049 | **verified / closed** | EV-178：`retries=0`（1000 局）；EV-176 中 `status="rejected"` 仅剩 TC-011 假桥接故意注入的 2 条；TC-051 replay_steps=1179 |

- 当前未关闭缺陷：**0**（14 条全部 verified/closed）。
- 缺陷发现过程：14 条全部由测试角色的独立用例/诊断发现（BUG-014 由 nfr 二档回执诊断钩子发现，设计阶段未预判）。

## 5. 代码指纹与一致性

- 分支 `req/REQ-20261214-001`；代码 HEAD `3e9313d`（`perf: drop per-decision thread in bot timeout path keep 3s guarantee`），其前为 `7dc3139`（14 条缺陷修复）。
- 最终代码指纹 **`b5f1da6918`**：EV-170~EV-174（开发角色）与 EV-176~EV-178（测试角色复跑）指纹一致。
- EV-175（引擎层单档复测）的指纹为 `9354423141`：该次运行时临时把 `scripts/stress_nfr.ps1` 的 `-Tiers` 默认值收窄为 `engine`，跑完已恢复为 `engine,session,link`；故**最终指纹以 EV-176/177/178 为准**，EV-175 只作一档数值依据，且 EV-178 在最终指纹上三档全跑 exit=0 复证。
- TS-08：最后一次成功功能测试 EV-176（functional exit=0）指纹 `b5f1da6918` == 最终代码指纹。

## 6. 已知限制与未覆盖项

| 编号 | 未覆盖项 | 原因与风险 | 替代证据 / 处置 |
|---|---|---|---|
| G-01 | 真实浏览器渲染、像素级布局、真实鼠标/键盘事件、REQ-606 只用浏览器整局 | 环境无浏览器/DOM，无 headless 浏览器（风险中：真机仍可能遮挡/不可点） | 源码级可执行断言（TC-035/037/044、U6、V5）+ EV-176 `ws-e2e` 真实 socket 整局 + `selftest.html` 由提出人按 Q-011 走查；TC-036 以替代证据记 PASS，不声称已自动化 |
| G-02 | 1280×800 内九区不重叠、不滚动出界 | 同 G-01，无法测量 box | 静态断言九区 id（TC-032/EV-176 batch5）+ 人工走查 |
| G-03 | TP-012 三响/双响预设联动仲裁 | 无固定牌山/可注入牌序夹具（`data/cases` 现已存在但仍无三响牌山） | 单窗口双 pending 全询问由 TC-009 覆盖（EV-176）；三响待补（报告遗留项，非本期阻断） |
| G-04 | 高并发/多标签抢座、真并发竞态压测 | 澄清件 §4 明确不做多真人；单机单人 | 连接隔离由 EV-176 batch5 ws-server-1 覆盖；锁序由 R 系列静态断言 + 代码评审 |
| G-05 | 会话层 1000 局一次性墙钟成本 | 实测 EV-178 二档 elapsed 384s、整体 nfr 565s，接近平台 600s 命令上限 | 已跑满 1000 局并给出 EV-178；若后续机器更慢，按 test-plan §10.3 分批累计（门槛与判据不变） |
| G-06 | 记录体积 <1MB、首次构建耗时 | 澄清件 §7 标 P2（须测量、不作失败判据） | 仅登记（TC-051 文件清单、EV-172/173 durationMs），未设阈值 |
| G-07 | 许可证合规自动扫描 | 离线无第三方扫描工具 | 依赖清单人工审查 + EV-177 R7 断言 |
| G-08 | I5 的类型系统外注入路径、`invariants_count.rs` 缺失 | 既有以契约测试替代；设计 F-015 未实现 | TC-058 沿用既有注入资产（EV-173 8 项全过）；偏离已登记（test-plan §6.4） |
| G-09 | `tests/consistency/`、golden、sample_compare 缺失 | 原为开发未交付（REQ-801/802/804 = BUG-001/002/003） | **已修复闭环**（EV-176），G-09 关闭 |
| G-10 | U4 离线逐字段比较 | isolation 槽无引擎进程 | 离线 `test_u4_replay_step_view`（EV-177 PASS）+ functional TC-041/TC-060（EV-176 PASS）双段判据，已闭环 |

其他如实登记（非失败判据的观察项）：
- `STAGE_TAGS` 白名单 4 个 vs 设计 11 个（TC-055 观察项，评审 F-044 已按 4 个闭环；其余标记由 `main.py` 裸 print 输出）。
- `human.py` 未 import `timers.py`（TC-056 观察项：取值四处一致 300/270/3，仅复用声明不实）。
- TC-005 桥接驱动首步 `rejected=1`：来自测试脚本 `bridge_contract_checks.py` 首步硬编码 window 0 的初始猜测（随后按回执重算），不是产品路径；产品路径 EV-178 `retries=0`。该条同时充当「rejected 不推 invariant.seq」证据（seq=1078 == accepted 1074 + locked 4，rejected 不计）。
- `isolation` / `consistency` 聚合套件在 `test.ps1` 的 SKIP 占位仍在（V1~V5/U1~U6 19 项已接入 `lint` 槽并全过 EV-177；`tests.consistency` 已由 functional 槽直接调用 exit=0，EV-176）。

## 最终结论

**最终结论：PASS（通过）。**

- 60 条 TC 全部 PASS（59 条自动化 + TC-036 以替代证据判定），重跑后仍红 0 条。
- 适用 NFR 全部达标（EV-175/176/177/178 证据可追溯）；Q-006 三档：EV-178/EV-175 → 引擎 10000 局 0 失败 per_round mean 221µs < 2000µs；会话 1000 局 0 失败 per_round P95 37.1ms < 50ms（ESC-007 per_round 口径）；链路 100 局 0 失败。
- 14 条缺陷（blocker 2 / major 11 / minor 1）全部 verified/closed，无遗留缺陷。
- 最终代码指纹 `b5f1da6918` 与最后一次成功功能测试 EV-176 一致；build/unit/lint/functional/nfr 五槽在当前 HEAD 全绿（EV-172~EV-178）。
- 已知限制（§6）已如实登记并给出替代证据；无未闭环的评审意见、无未关闭变更。
