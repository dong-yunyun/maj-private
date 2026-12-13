# 测试计划 — REQ-20261214-001 日麻规则引擎（riichi-engine）

- 需求：REQ-20261214-001（规则服务器 + 真人网页界面 + 观战复盘）
- 阶段：test_design；作者：req-tester（测试角色）
- **版本 v1**；输入：`clarification.md`（`34e1d378a9f9`，43 REQ / 16 类 NFR）、`design-p1.md`（v5·`20c410896d00`，43 FP / 68 TP）、`design-p2.md`（v3·`0c521eacc8f5`，12 MOD / 89 IF / 108 WB / 68 DTC）、`dev-report.md`（v9）、`code_review-r3`（approved + 10 条非阻塞观察）
- 代码基线：HEAD `ee1e9dd`，五槽 EV-130~134 全绿，指纹 `b3977c6ad9`
- 用例规模：**59 条 TC**（P0 40 / P1 18 / P2 1）；新增自动化代码 8 个用例脚本 + 1 个 NFR 入口脚本 + `scripts/test.ps1` 接线
- 本阶段只交付计划与测试代码；执行在 `test_code_review` 通过后进入 testing 阶段（§9 证据列对未执行项写「待执行」，不预填、不伪造）

---

## 1. 独立设计

### 1.1 顺序（先独立，后对照）

```
澄清件 43 条 REQ → ① 只提取「可观察的判定点」（不看设计、不看 DTC）
→ ② 按 M-01~M-10 逐条推导 → ③ 按 H-01~H-22 逐类发散「如果……会怎样」
→ ④ 去重 + 按风险×频率排序 → 59 条 TC → ⑤ 核对既有资产已覆盖哪些（只补盲）
→ ⑥ 最后才读 design-p2 §10 的 DTC 做差异对照
```

### 1.2 判定点（先于用例）

| 判定点 | 一句话判据 | 关联 REQ |
|---|---|---|
| P-01 番符点精确 | B01 四例的番/符/点逐例相等 | REQ-101 |
| P-02 确定性 | 同 `(seed,rules,actions)` 指纹/记录逐字节一致 | REQ-103、REQ-201 |
| P-03 每步校验计数 | `invariant.seq == accepted + locked`，失败当步中止 | REQ-105 |
| P-04 窗口与多座位 | `Locked` 立即收窗；每个 pending 座位都被询问 | REQ-202、REQ-203 |
| P-05 非法动作降级 | 拒绝 → 重试 1 次 → 取首个合法项 → 局面不变 | REQ-204 |
| P-06 超时三档 | 真人 300s（270s 提示）/机器 3s，到点自动且继续 | REQ-205 |
| P-07 断线重连 | 视图逐字段一致、计时不重置、旧窗动作被拒 | REQ-206 |
| P-08 22 字段契约 | 下发视图恰好等于契约 22 名且被同一白名单接受 | REQ-301~304 |
| P-09 会话校验 | 令牌/窗口/让座三层拒绝都不改局面 | REQ-403、REQ-404、REQ-702 |
| P-10 协议健壮 | 畸形帧按 1002/1003/1007/1009 处置且不扩散 | REQ-402、REQ-405 |
| P-11 机器座位 | 随机/启发式/外部座位可跑、故障只隔离到座位 | REQ-501~504 |
| P-12 界面可用 | 34 牌/九区/快捷键/提示开关/三模式/时间轴**点得动** | REQ-601~606、REQ-701、REQ-704 |
| P-13 复盘一致 | `?step=n` 给出第 n 步视图且与重放一致；不一致显式报警 | REQ-703、REQ-801、REQ-802 |
| P-14 落盘与隐私 | 每局五文件齐全、可复盘、无身份信息、写失败终止性中止 | REQ-901~904、REQ-805 |

### 1.3 独立设计刻意不做的三件事

1. 不照抄 DTC（DTC 多为「命令 + 期望」，默认实现存在）：先问「提出人怎么看到 P-01 成立」，才发现 REQ-801/802/804 的资产缺口（TC-045/046/048）。
2. 不把「库里有函数」当「端到端可用」：P-12 的判据是「点得动」，因此把「handler 只在 `RimjSpectator.bind()` 注册、全站无调用点」做成可执行断言（TC-035/037/044）。
3. 不把「摘要一致」当「逐字段一致」：P-13 要求第 n 步**视图**，既有复盘用例只比指纹/链摘要，故 TC-041 直接断言 `?step=n` 响应体里的 `view`。

---

## 2. 测试范围

- 覆盖澄清件 §3 的 9 组 43 条 REQ 与 §7 的 16 类 NFR（10 类判、2 类仅登记、4 类须实测记录）。
- 不在范围：沿用澄清件 §4 的 21 项（三麻、多真人、美术/音效、手机端、终端调试视图、悔棋、判定自研、第三方 Web 框架、SSE、牌谱导入导出、观战社交、账号/数据库、Mortal 权重、跨平台/容器化、灰度/APM、TLS、崩溃自愈/限流、保留期清理、合规认证、术语改名），不新增功能。
- 既有资产盘点见 §6：`server_checks.py`（26 项）、`batch5_checks.py`（12 项）、`serve_smoke.py`、`integration/{e2e_full_game,ws_e2e,snapshot_replay_case}.py`、`isolation/`（R1~R8 + 13 项）、`stress_engine.ps1`。

---

## 3. NFR 验证方案

| 指标 | 验证方法 | 工具/数据 | 通过标准 |
|---|---|---|---|
| 三档压测门槛 | ①引擎层：`req_verify(nfr)` 跑一万局（判据 `per_round mean < 2000µs`，ESC-005 裁示 A）；②会话层：新增 `tests/nfr/session_stress.py --games 1000`；③链路层：新增 `tests/nfr/link_stress.py --games 100` | EV-134（一档）；新 EV 的 stderr `[nfr-session-evidence]`/`[nfr-link-evidence]` | 一档 0 失败且 per_round mean <2ms；二档 1000 局 0 失败且 **P95(per_round) < 50ms**（per_game 并列打印不作判据）；三档 100 局 0 失败 |
| 失败回滚与超时降级 | 假桥接注入 + 假时钟 + 关闭的记录流（TC-011/TC-013/TC-057） | `session_flow_checks.py`、`observability_checks.py` | 失败步骤后局面指纹不变；300s/270s/3s 生效；不留半更新状态 |
| 可扩展性 | 不适用（P3，仅登记）：三麻/多真人不在本期，不建抽象层 | — | 仅登记 |
| 观测泄漏与会话校验 | V1~V5/U1~U6（EV-132）+ 伪造令牌/旧窗口/让座后提交（TC-024/025/040） | 既有 isolation + 新 WS 用例 | 0 泄漏；三类拒绝率 100% 且局面不变 |
| 真人身份信息 | 记录/日志目录字段白名单正则扫描（TC-054） | `observability_checks.py` | 身份类字段 0 处（扫描文件数 > 0） |
| 许可证合规 | 依赖清单审查 + R7（`rimj/**` 零第三方） | EV-132、`docs/…/deps.md` | 仅 MIT OR Apache-2.0；AGPL 0 个 |
| 对外 Schema | V5 用例 + 客户端版本分支断言（TC-019、TC-033） | 既有 isolation | `schema_version≠1` 客户端拒绝解析 |
| 契约版本化与依赖方向 | R1~R8（EV-132）+ 终局视图跨语言互认（TC-018） | 既有 lint + 新桥接用例 | R1~R8 全绿；桥接视图被 Python 白名单接受 |
| 确定性与用例独立性 | 100 次重放（EV-133）+ 记录独立重放对账（EV-133） | 既有 | 100/100 指纹一致 |
| 每局可复盘 | 五文件齐全（TC-051）+ 三跳转点（TC-041/042）+ 污染报警（TC-043）+ 清单（TC-059） | `replay_http_checks.py` | 每局有 seed/events/settlement/snapshot；跳转可取视图或明确报警 |
| 界面可用性 | 九区/34 牌/快捷键静态（EV-133 batch5）+ **接线可达性**（TC-035/037/044） | batch5 + `web_wiring_checks.py` | 静态齐全且 handler 有可达调用点 |
| 运行环境收敛 | 五槽命令固定 GNU 三元组与 TMP 镜像（EV-130）+ R7 | 既有 | 构建命令含 `+stable-x86_64-pc-windows-gnu`；零三方依赖 |
| 本地化/国际化 | 不适用（P3，仅登记）：仅中文、单人本地 | — | 仅登记 |
| 记录保留策略 | 记录目录只追加、不清理；目录数 = 完成局数（TC-051/TC-059） | `replay_http_checks.py` | 不清理；不完整目录不入清单 |
| 记录体积与构建资源 | 逐文件 `os.path.getsize` 汇总（并入 TC-051 输出） | `replay_http_checks.py` | 单局 <1MB（P2，不作失败判据） |
| 启动与排障 | 端口占用（TC-022）+ `/healthz` 9 字段与阶段标记（TC-055）+ 人工重启续局（TC-052） | `session_flow_checks.py`、`observability_checks.py` | PortInUse 可达；healthz 字段齐全；`[invariant]/[recheck]/[record]` 有行 |

### 3.1 Q-006 三档的可执行方案（针对评审观察 7 的实质缺口）

| 档 | 现状 | 本计划方案 | 判据与证据 |
|---|---|---|---|
| 一档 引擎万局 | 已有（EV-134：per_round mean 229µs） | `scripts/stress_engine.ps1` 复跑 | `per_round mean < 2000µs` 且 `failed=0` |
| 二档 会话 1000 局 P95<50ms | **无入口**（`scripts/` 无 `stress_session.ps1`，DTC-058 的命令不存在） | 新增 `tests/nfr/session_stress.py`（复用单个桥接进程 + 3 随机座位 + 脚本真人，不落盘） | stderr `[nfr-session-evidence] games=1000 finished=1000 failures=0 p95_round_us=… threshold_us=50000 p95_game_ms=…` |
| 三档 链路 100 局 0 失败 | **无入口**（DTC-059 的命令不存在） | 新增 `tests/nfr/link_stress.py`（`serve()` 生产路径 + 真实 socket + 真人网关） | stderr `[nfr-link-evidence] games=100 games_finished=100 failures=0` |
| 串跑入口 | — | 新增 `scripts/stress_nfr.ps1`（一档 → 二档 → 三档，任一非 0 即整体非 0） | 一次 `req_verify(nfr)` 拿到三档证据 |

**两处前置条件（测试角色无权限，见 §12.2）**：
1. `req_config(commands.nfr="pwsh -NoProfile -File scripts/stress_nfr.ps1")`——否则二/三档没有执行通道（本会话 shell 不可用，`req_verify` 是唯一通道）。
2. **Q-006 第二档口径裁示**：ESC-005 只把「单局 <2ms」读作 per_round；半庄约 1000 步、每步多次子进程往返，`per_game` 在 1s 量级，把 50ms 当 per_game 判据在任何实现下都不成立。本计划按 per_round 实现判据并并列打印 per_game，口径本身仍建议一次真人裁示。

### 3.2 环境事实与绕行（决定方案边界）

| 事实 | 影响 | 绕行 |
|---|---|---|
| 测试角色 shell 不可用（`windows-acl workspace grant failed: Win32 5`） | 只能经 `req_verify` 五槽执行 | 用例挂 `test.ps1 -Suite functional`；NFR 挂 `stress_nfr.ps1` |
| stdout 过长只保留尾部 | PASS 行被截断 | 每条用例真值写 **stderr**（`[TC-0xx] PASS/FAIL`），沿用 `[timers-evidence]` 做法 |
| Python 不能创建目录（WinError 5） | 记录/探针目录必须预建 | `test.ps1` 预建 `rimj-records/<seed+10..13>`、`rimj-checks/probe/{424242,515151,records}` |
| 无浏览器/DOM | 无法做真实渲染断言 | 沿用项目已登记方案（源码级可执行断言，`test_v5_client_reject.py` 先例）+ §9.1 G-01 如实登记 |
| 千局会话压测墙钟成本（估算 5~15 分钟） | 可能超单次门禁预算 | 默认跑满 1000；若超时按 §10.3 分批累计，门槛不变 |

---

## 4. 测试用例

> 第二列显式列出所有关联 TP（不用范围写法，便于机械复核）；「实现」列指向新增代码里的 **同名 TC** 或既有资产。

| ID | 对应TP/REQ | 类型 | 前置 | 步骤 | 预期 | 优先级 |
|---|---|---|---|---|---|---|
| TC-001 | REQ-101 / TP-002 | 验收·正常 | release 构建；majsoul | `--example b01_majsoul` | 四例番符点逐例相等（5番40符子8000/亲12000；4番40符子8000/亲12000；6番30符3000/6000；5番30符2000/4000） | P0 |
| TC-002 | REQ-102 / TP-001 | 回归 | GNU 三元组 + TMP 镜像 | `test.ps1 -Suite unit` | 271 passed / 0 failed，退出码 0 | P0 |
| TC-003 | REQ-103 / TP-003 | 确定性 | 同上 | `--example determinism_check`（100 次） | 100 个指纹完全相同 | P0 |
| TC-004 | REQ-104 / TP-004 | 性能 | release + 每步全量校验 | nfr 槽一万局 | 0 失败；per_round mean <2000µs；逐项 µs 打印 | P0 |
| TC-005 | REQ-105 / TP-005 | 白盒·计数 | 真实桥接整局 | 驱动到 finished 后读 `invariant.seq`/`pong` | `invariant.seq == accepted+locked`；0 次失败 | P0 |
| TC-006 | REQ-105 / TP-005 | 白盒·契约 | 同上 | 同一次运行 `ping` | `pong.invariant_seq == accepted+locked`；出现 locked 时 `pong.commit_seq == accepted`（两字段不是同一量） | P1 |
| TC-007 | REQ-201 / TP-007, TP-008, TP-009 | 等价类 | 同 seed | 两次 `wall_from_seed`；显式序列；首步送牌山 | 牌山逐元素相同；显式序列可复现；`AwaitWall` 回执 accepted；`meta.json` 含 seed | P0 |
| TC-008 | REQ-202 / TP-010 | 判定表 | 假桥接 pending `[T,T,F,F]` | 座位 0 accepted → 座位 1 locked | 只提交 2 次；locked 后回到 `await_wall`（窗口推进、pending 由回执重算） | P0 |
| TC-009 | REQ-203 / TP-012, TP-013 | 判定表 | 假桥接同窗口双 pending | 逐个 true 座位询问 | 两个 true 座位都被 options 询问并提交；false 座位不被询问 | P0 |
| TC-010 | REQ-204 / TP-014 | 错误推测 | 真实桥接 choose 窗口 | 提交 `choice_text="dahai 0z"` | `ILLEGAL_ACTION{reason:"unmappable",fatal:false}`；digest 不变；invariant.seq 不变 | P0 |
| TC-011 | REQ-204 / TP-014 | 判定表·降级 | 假桥接连续 rejected | 走 W4 | 只重试 1 次并取首个合法项；再拒 → Failed(ILLEGAL_ACTION)；invariant_seq 不变 | P0 |
| TC-012 | REQ-205 / TP-016 | 边界·时间 | 假时钟 + 网关 | 推进到 270s / 300s | 270s 一条 hint（不提交）；300s TimeoutError 走自动动作；会话不中断 | P1 |
| TC-013 | REQ-205 / TP-015 | 边界·时间 | 假桥接 + 4s 慢决策方 | 机器座位待答 | 3s 到点由系统兜底并记 1 次超时；实测决策耗时 | P1 |
| TC-014 | REQ-206 / TP-017 | 状态迁移 | 一局进行中 | 断线→300s 内重连；另一轮超窗重连 | 22 字段一致；按已耗时扣减不重置；超窗只重发视图且旧动作 STALE_WINDOW | P0 |
| TC-015 | REQ-206 / TP-017, TP-047 | 状态迁移·链路 | 真实 WS 进行中 | 关连接→新连接→reconnect 帧 | hand/drawn/melds/discards/scores/wall_remaining/round_wind/round_no/honba/kyotaku 全等，并再收到 options | P0 |
| TC-016 | REQ-301 / TP-018 | 契约·双向 | 真实桥接一局中 | 取 `view(0)` | 字段集合恰好等于契约 22 名；无 `invariant{}`；无牌山字段 | P0 |
| TC-017 | REQ-301 / TP-018, TP-026 | 契约·链路 | 真实 WS 首帧 | 读 welcome + 首个 options.view | welcome{seat=0,token≥16,schema_version=1}；view 恰好 22 字段 | P0 |
| TC-018 | REQ-301, REQ-703 / TP-018 | 契约·跨语言 | 打到终局 | 终局 view 交给 Python `validate_view` | 桥接视图必须被 Python 同一白名单接受（单一来源） | P0 |
| TC-019 | REQ-302 / TP-019, TP-020, TP-021, TP-022, TP-023 | 隔离·负向 | 13 个 isolation 用例 | `run_isolation.py` | V1 无他家手牌；V2 无牌山；V3 无他家听牌/振听；V4 跟随遮蔽；V5 版本拒绝 | P0 |
| TC-020 | REQ-303 / TP-024 | 静态·单源 | 代码终态 | R1~R8 | invariant 单源、failed 只读、recheck 命名空间、零三方、22 字段跨语言对拍 | P0 |
| TC-021 | REQ-304 / TP-025 | 契约 | 任一会话 | 取 UIModel | 含 view/legal_actions/action_labels/can_undo/hint；can_undo 恒 False；关提示后 legal 不变 | P1 |
| TC-022 | REQ-401 / TP-027 | 边界·环境 | 已占用端口 | 同端口再起一个 `RimjHttpServer` | 抛 `PortInUse`；main 映射退出码 3 并提示换端口 | P0 |
| TC-023 | REQ-502 / TP-038 | 等价类·接线 | 无 | `build_match(players=[human,heuristic,random,random])` | 座位 1 注册的是 HeuristicBot（不退化成 auto_choice） | P1 |
| TC-024 | REQ-403 / TP-033 | 安全·负向 | 已下发令牌 | 提交 `seat_token="bogus-token"` | `TOKEN_INVALID`；局面不变 | P1 |
| TC-025 | REQ-404 / TP-034, TP-035 | 安全·重放 | 一局进行中 | 提交 `window-1` | `STALE_WINDOW`；局面不变 | P1 |
| TC-026 | REQ-405 / TP-036 | 错误推测·契约 | 一局进行中 | 发非 JSON；再发未知 type | 非 JSON → error{PROTOCOL_ERROR}；未知 type 无任何应答、连接存活、后续 choose 生效 | P0 |
| TC-027 | REQ-402 / TP-028, TP-029, TP-030, TP-031, TP-032, TP-064 | 边界·帧层 | 帧层单测环境 | 握手/掩码/分片/关闭/超限/二进制 | accept 正确 101；无掩码 1002；非法 UTF-8 1007；>1MB 1009；二进制 1003；服务端帧不带掩码 | P0 |
| TC-028 | REQ-501 / TP-011, TP-037 | 统计 | 随机座位 | 会话层千局（与 TC-049 同一次运行） | 0 失败；retries=0（0 非法动作） | P0 |
| TC-029 | REQ-503 / TP-039 | 等价类·接线 | 无 | `parse_argv(["--players","human,external,random,random"])` | 接受 external 座位（mjai stdio 子进程可在生产路径启用） | P1 |
| TC-030 | REQ-504 / TP-040 | 场景·整局 | 1 真人 + 3 机器 | 东 1 打到终局（含断线/过期窗） | 一局不漏；点数守恒；事件流可复核 | P0 |
| TC-031 | REQ-601 / TP-041 | 静态·资源 | `web/` | 扫描图片 + 34 牌类 | 0 图片；34 类 + 赤宝 + 遮蔽齐全；48×64；底色 #F5F2E8 | P1 |
| TC-032 | REQ-602 / TP-042 | 静态·布局 | `web/` | 九区 id 与栅格 | 九区齐全 | P1 |
| TC-033 | REQ-603 / TP-043 | 隔离·链路 | 一局进行中 | 扫下行帧 + 扫 `web/**` 引用 | U1 无牌山/他家手牌；U6 0 处引擎内部标识 | P0 |
| TC-034 | REQ-604 / TP-044 | 交互·负向 | 一局进行中 | 提交非法动作 | 被拒后局面不变；动作栏回到当前可行动作集（U5） | P0 |
| TC-035 | REQ-605 / TP-045 | 交互·接线 | `web/` 源 | 检索 `#hint-toggle` 处理注册点 | 存在可达点击处理（`RimjSpectator.bind(...)` 有调用点） | P1 |
| TC-036 | REQ-606 / TP-046 | 场景·端到端 | 真实浏览器 | 只用浏览器打完整局并刷新续局 | 到终局、无卡死、刷新不丢局面 | P0 |
| TC-037 | REQ-701 / TP-048 | 交互·接线 | `web/` 源 | 检索三模式按钮绑定 + mode 上行 + mode 下行 | 三处都可达，横幅随模式同步 | P0 |
| TC-038 | REQ-701 / TP-049 | 隔离 | 跟随视角 | 看机器座位 | 遮蔽占位（非真实牌面），张数 = concealed_count | P0 |
| TC-039 | REQ-702 / TP-050 | 状态迁移·链路 | 一局进行中 | 上行 `mode{god,confirm:true}` | 下行 mode 帧（含横幅）出现 | P0 |
| TC-040 | REQ-702 / TP-050 | 安全·越权 | 让座之后 | 提交该座位动作 | `GOD_MODE_SEATED`；commit_seq 不变；不可切回 | P0 |
| TC-041 | REQ-703 / TP-051, TP-066 | 一致性·逐字段 | 有历史对局 | `?step=1 / N/2 / N` | 三点均 200 且响应含 view（22 字段，含 hand/discards/melds/scores/dora_indicators） | P0 |
| TC-042 | REQ-703 / TP-051 | 边界·负例 | 有历史对局 | `?step=` 取 0/-1/N+1/999999/abc/1.5/空 | 一律 4xx（422），不得 5xx、不得静默 200 | P0 |
| TC-043 | REQ-703 / TP-052 | 故障注入 | 污染一条 message 的记录副本 | `?step=n` | 422 REPLAY_MISMATCH；不带 step 的详情仍 200（只读） | P0 |
| TC-044 | REQ-704 / TP-053 | 交互·接线 | `web/` 源 | 检索时间轴绑定与 replay_seek | 四个控件有可达处理；存在 replay_seek 上行路径 | P1 |
| TC-045 | REQ-801 / TP-054 | 资产·P0 | 仓库 | 检查 `scripts/golden_gen.py` 与 `data/golden/` | 均在位且 golden 非空 | P0 |
| TC-046 | REQ-802 / TP-055 | 资产·P0 | 仓库 | 检查 `sample_compare.rs` 与 `data/cases/` | 均在位 | P0 |
| TC-047 | REQ-803 / TP-056 | 观测·日志 | 会话层千局 | 统计 `[recheck]` 行 | 有 `[recheck] mode=visible` 行；0 次再校验失败 | P1 |
| TC-048 | REQ-804 / TP-057 | 资产·P1 | 仓库 | 检查 `tests/consistency/` 与 `case_runner.rs` | 均在位，`python -m tests.consistency` 可跑 | P1 |
| TC-049 | REQ-805 / TP-058 | 性能·P0 | 会话层 | 1000 局 | 0 失败；**P95(per_round) <50ms**；P50/P95 打印（per_game 并列） | P0 |
| TC-050 | REQ-805 / TP-059 | 稳定性·P0 | 服务已起 | 100 局真实 WS | 100 局全部 finished、0 失败 | P0 |
| TC-051 | REQ-901 / TP-060 | 落盘 | 一局结束 | 查记录目录 | events/meta/settlement/snapshot 齐全；meta 含 seed+preset；events 首行 header | P0 |
| TC-052 | REQ-902 / TP-061 | 故障恢复 | 一局进行中 | 杀桥接进程 → restore | 摘要命中、无半更新、可续打到终局（点数与不中断基线一致） | P1 |
| TC-053 | REQ-903 / TP-062 | 观测·留痕 | 写入器打开 | `lock_godmode(0)` 后查文件 | 产出 godmode.jsonl（含 session_id/seat）；events.jsonl 不得混入非 RecordLine 行 | P1 |
| TC-054 | REQ-904 / TP-063 | 隐私·扫描 | 记录目录有内容 | 字段白名单正则扫描 | 身份类字段 0 处（扫描文件数 >0） | P0 |
| TC-055 | NFR 观测面 / TP-005 | 观测·单源 | 无 | `/healthz` 装配 + 未知阶段标记 | 9 字段齐全；未知 stage 被拒；设计 11 标记 vs 实现 4 的差写观察真值 | P2 |
| TC-056 | NFR 可维护性 / TP-005 | 静态·一致性 | 无 | 四处 300/270/3 常量比对 | 秒/毫秒/网关/计时器四处一致；human.py 是否复用 timers.py 写真值 | P1 |
| TC-057 | REQ-901 / TP-068 | 低概率高后果·故障注入 | 记录流已关闭 | 再追加一行并让会话记录一步 | RECORD_WRITE_FAILED 且会话转 Failed（不留「能玩不可复盘」中间态） | P0 |
| TC-058 | REQ-105 / TP-006 | 白盒·注入 | 六类注入源 | `cargo test --all-features invariants_inject -- --include-ignored` | I1~I6 各自当步 failed=Ix、不 panic、计数自洽 | P1 |
| TC-059 | REQ-703, REQ-901 / TP-065, TP-067 | 边界·清单 | 有完整 + 不完整目录 | `/replay/list`、`/replay/<坏 seed>` | 清单只含三件齐全目录；不完整/不存在 → 404 REPLAY_NOT_FOUND | P0 |

---

## 5. 与开发视角用例差异（P2 DTC-001~068 对照）

| 维度 | design-p2 §10（DTC 68 条） | 本计划（TC 59 条） |
|---|---|---|
| 组织 | TP 1:1，「命令 + 期望」 | 14 个判定点 → 59 条 TC，一条可覆盖多个 TP（§9.2 给反向映射） |
| 失败隔离 | 以命令退出码为粒度 | 每条用例独立捕获并写 stderr 真值，一次执行收集全部结论（`tests/independent/_harness.py`） |
| 期望来源 | 多取自设计文本 | 取自澄清件可观察判据；对设计与实现不一致处取「行为互认」而非写死修法（TC-018/022/041/053） |
| 断言对象 | 跑通 + 关键字段 | 追加接线可达性（TC-035/037/044）、响应体形状（TC-041）、字段语义独立性（TC-006） |
| 压测 | 二/三档只有命令名（脚本不存在） | 给出可执行脚本 + 口径兜底（TC-049/050 + `stress_nfr.ps1`） |

**补盲对照（DTC 未覆盖或只覆盖一半）**：①DTC-005 只在引擎压测里数 seq → TC-005/006 在真实对局里数并查字段独立性；②DTC-018 只比字段集合 → TC-018 加「终局视图被 Python 白名单接受」；③DTC-048 只要「可进」→ TC-037 要求浏览器端可达（发现 handler 未接线）；④DTC-051 只要「摘要一致」→ TC-041 要求响应含第 n 步 view；⑤DTC-053 时间轴边界 → TC-044 先要求控件有绑定；⑥DTC-054/055/057 golden/抽样/一致性 → TC-045/046/048 先要求资产在位；⑦DTC-015 机器超时 → TC-013 用 4s 慢决策方把「无强制兜底」变可观察；⑧DTC-039 外部子进程 → TC-029 要求启动参数可启用；⑨DTC-058/059 → TC-049/050 补入口；⑩DTC-062 留痕 → TC-053 要求落 godmode.jsonl 且不污染 events.jsonl；⑪TP-068 → TC-057 真实注入；⑫DTC-012 三响仲裁 → 未补（无固定牌山资产，§9.1 G-03）；⑬遮障/帧层/路径穿越 → 只用既有，不重复。

---

## 6. 既有资产覆盖与新用例分工

| 资产 | 覆盖判定点 | 证据 |
|---|---|---|
| `tests/server_checks.py`（26 项） | WS 帧层 8 项、HTTP 五路由 + 穿越 + `?step` 摘要对账、观战遮蔽、让座后令牌拒绝（库层）、计时器 elapsed/扣减、网关 270/300s、W3/W4、telemetry 4 标记、seed 白名单 | EV-133 |
| `tests/batch5_checks.py`（12 项） | ws_server 连接隔离/超员/未知帧、external 崩溃隔离 + 真人不接管、heuristic 500 局、前端静态（九区/34 牌/快捷键/观战条字符串） | EV-133 |
| `tests/serve_smoke.py` | 真实监听 + Upgrade + welcome + 伪造令牌 + 二进制 1003 + healthz | EV-133 |
| `tests/integration/e2e_full_game.py` | 整局 + 断线重连 + 过期窗口 | EV-133 |
| `tests/integration/ws_e2e.py` | 真人 WS 全链路 269 次决策 | EV-133 |
| `tests/integration/snapshot_replay_case.py` | 快照恢复续局、首/中/末三点摘要级复盘对账 | EV-133 |
| `tests/isolation/`（R1~R8 + 13 项） | 单源门禁、22 字段跨语言对拍、V1~V5、U1~U6 | EV-132 |
| `scripts/test.ps1` / `stress_engine.ps1` | 五槽接线、万局压测 | EV-130~134 |

**未被任何既有用例覆盖**（新增 7+2 个文件的理由）：桥接字段语义与终局视图互认、前端接线可达性、`?step` 响应体形状与负例、座位类型接线、留痕文件归位、golden/抽样/一致性资产在位、二/三档压测入口。

### 6.1 新增自动化文件与接入

| 文件 | 覆盖 TC | 接入 |
|---|---|---|
| `tests/independent/_harness.py` | 公共骨架（逐条用例独立留证、stderr 真值） | 被下列 7 个脚本 import |
| `tests/independent/bridge_contract_checks.py` | TC-005, TC-006, TC-010, TC-016, TC-018 | `test.ps1 -Suite functional`（新增 `[indep-bridge_contract_checks]` 步骤） |
| `tests/independent/ws_e2e_checks.py` | TC-015, TC-017, TC-024, TC-025, TC-026, TC-039, TC-040 | 同上 |
| `tests/independent/replay_http_checks.py` | TC-041, TC-042, TC-043, TC-051, TC-059 | 同上 |
| `tests/independent/session_flow_checks.py` | TC-008, TC-009, TC-011, TC-013, TC-022, TC-023, TC-029, TC-053 | 同上 |
| `tests/independent/web_wiring_checks.py` | TC-035, TC-037, TC-044 | 同上 |
| `tests/independent/artifact_gap_checks.py` | TC-045, TC-046, TC-048 | 同上 |
| `tests/independent/observability_checks.py` | TC-054, TC-055, TC-056, TC-057 | 同上 |
| `tests/nfr/session_stress.py` | TC-028, TC-047, TC-049 | NFR 槽：`scripts/stress_nfr.ps1` |
| `tests/nfr/link_stress.py` | TC-050 | 同上 |
| `scripts/stress_nfr.ps1` | 三档串跑入口 | `req_verify(nfr)`（需主控改 nfr 命令） |

`scripts/test.ps1` 两处接线（测试角色新增）：①functional 块内预建记录/探针目录；②functional 块末尾按序调用 7 个 independent 脚本，任一非 0 计入 `$failed`。**未改产品代码。**

---

## 7. 代码评审移交的 10 条观察：逐条处置

| # | 观察 | 处置 | 落地 |
|---|---|---|---|
| 1 | Ping 回执把 `invariant_seq` 标成 `commit_seq` | **提缺陷（minor）**：字段语义错位，且 pong 是 `/healthz.invariant_seq` 唯一来源 | TC-006（出现 locked 时断言 `commit_seq == accepted`） |
| 2 | Finished 视图 23 键靠 `final_scores_checked` 旁路放行 | **提缺陷（major）**：契约单一来源被破坏 | TC-018（终局视图必须被 Python `validate_view` 接受）；TC-016/TC-017 保证运行中恰好 22 |
| 3 | `STAGE_TAGS` 只有 4 个，设计写 11 个 | **归测试用例 + 记为文档偏差**（非缺陷：澄清件只要求「日志含阶段标记」，评审 F-044 已按 4 个闭环；`[session]/[server]/[fault]` 由 main.py 裸 print 输出） | TC-055（断言 4 个白名单 + healthz 9 字段；11 vs 4 写 stderr 观察项）；§12.2 D-3 |
| 4 | 计时常量多处并存，human.py 未复用 timers.py | **归测试用例（守一致性）+ 记为文档不实**：实际 4 处（match/timers/human/config），取值一致但复用声明不实 | TC-056（四处取值一致 + 是否 import 的真值） |
| 5 | ESC-005 未登记进 design-p2 §1.5 | **不适用（不可执行项）**：纯设计文档追溯性，无行为可断言；dev-report §2 与 AGENTS §6 已有可追溯出处 | 记入 §12.2 D-3 |
| 6 | AGENTS.md §12 仍称 diag.ps1 在库（实际已删） | **提缺陷（minor，文档）**：会误导后续接手者重复 `git rm` | §12.2 D-4；不写测试断言（无验收判据） |
| 7 | Q-006 第二/三档门槛未测 | **必须补测** | TC-049/TC-050 + `scripts/stress_nfr.ps1`（§3.1） |
| 8 | 上帝视角让座后 WS 上行被拒端到端未测 | **必须补测，根因已定位**：`ws_server.on_text` 只派发 choose/reconnect，`mode` 上行完全未处理；前端也无 mode 上行 | TC-039（上行 mode→下行 mode 帧）+ TC-040（让座后 GOD_MODE_SEATED 且 commit_seq 不变） |
| 9 | 复盘 `?step=n` 越界/负例覆盖是否充分 | **归测试用例**：补 7 类非法下标 + 响应体形状 + 污染报警 + 清单完整性 | TC-041、TC-042、TC-043、TC-059 |
| 10 | 浏览器渲染无自动化 | **不适用（环境限制）+ 替代证据**：无浏览器/DOM，沿用项目已登记的源码级可执行断言；真实渲染仍由提出人按 Q-011 自验 | TC-035/037/044；§9.1 G-01/TC-036 如实登记 |

**额外发现（测试设计阶段静态核对，全部将按缺陷流程提交）**：`PortInUse` 从未被抛出（TC-022）；`--players heuristic/external` 未接线（TC-023/TC-029）；复盘响应缺第 n 步视图（TC-041）；留痕写进 `events.jsonl` 且无 `godmode.jsonl`（TC-053）；golden/抽样/一致性资产缺失（TC-045/046/048）。

---

## 8. 测试方法与启发式遍历

### 8.1 测试方法（M-01～M-10 逐条过一遍）

| 方法 | 是否适用 | 代表性 TC | 不适用/无产出理由 |
|---|---|---|---|
| M-01 验收测试 | 适用 | TC-001、TC-017、TC-041 | — |
| M-02 等价类划分 | 适用 | TC-024（合法/伪造/缺失/他人令牌）、TC-026（合法 JSON/非 JSON/未知 type）、TC-029（四类座位） | — |
| M-03 边界值分析 | 适用 | TC-042（step 0/-1/N+1/超界/非数字）、TC-013（3s）、TC-012（270/300s）、TC-027（125/126/65535/65536/>1MB） | — |
| M-04 判定表/因果图 | 适用 | TC-008（status×pending×窗口变化）、TC-009（pending 组合）、TC-011（rejected×attempts）、TC-039/TC-040（mode×confirm×seat） | — |
| M-05 状态迁移 | 适用 | TC-014、TC-015（Running→Paused→Running）、TC-040（让座不可逆）、TC-057（→Failed） | — |
| M-06 场景法 | 适用 | TC-030（整局）、TC-036（浏览器整局）、TC-005（整局驱动） | — |
| M-07 错误推测 | 适用 | TC-010（`dahai 0z`）、TC-022（同端口二次绑定）、TC-053（留痕写错文件）、TC-057（记录流已关闭） | — |
| M-08 组合/正交 | 适用（有限） | TC-027（长度×掩码×分片）、TC-026（帧类型×内容合法性） | 全组合爆炸，取 pairwise 代表；前端「模式×座位×阶段」组合无浏览器不可测（§9.1 G-01） |
| M-09 探索式 | 适用 | TC-019（负向键名检索）、TC-054（记录目录扫描）、TC-059（目录完整性） | — |
| M-10 故障注入/非功能 | 适用 | TC-004/TC-049/TC-050（三档）、TC-013（慢决策方）、TC-043（污染记录）、TC-057（写失败）、TC-052（杀进程） | — |

### 8.2 启发式（H-01～H-22 逐类过一遍）

| 启发式 | 是否适用 | 触发问句 | 产出的 TC | 不适用/无产出理由 |
|---|---|---|---|---|
| H-01 结构与功能（SFDIPOT） | 适用 | 如果视图多一个字段、桥接少一个字段、或端口/平台变化，会怎样？ | TC-016、TC-018、TC-022 | — |
| H-02 状态与生命周期 | 适用 | 如果 Locked 后继续问剩余座位、或断线后计时被重置、或让座可逆，会怎样？ | TC-008、TC-014、TC-015、TC-040 | — |
| H-03 业务规则与边界 | 适用 | 如果番符点算错 1 符、或 step 取 0/N+1、或等 3s 差 1ms，会怎样？ | TC-001、TC-042、TC-013 | — |
| H-04 交互与可用性 | 适用 | 如果按钮点了没反应、或提示隐藏后不能出牌、或横幅不同步，会怎样？ | TC-035、TC-037、TC-044 | 真实鼠标/键盘事件无浏览器不可测（G-01） |
| H-05 数据形态与生命周期（CRUD+） | 适用 | 如果一局记录缺 meta、或目录不完整、或留痕写进错误文件，会怎样？ | TC-051、TC-053、TC-059 | — |
| H-06 数据一致性与持久化 | 适用 | 如果快照摘要不符、或记录写一半、或终局视图字段数与运行中不同，会怎样？ | TC-052、TC-057、TC-018 | — |
| H-07 隐私与合规 | 适用 | 如果记录里出现昵称/IP/令牌、或引入 AGPL 组件，会怎样？ | TC-054（隐私） | 许可证走 NFR 第 6 项人工清单审查，无自动化判据（G-07） |
| H-08 输入攻击 | 适用 | 如果上行塞入 dahai 0z、非 JSON、超长行、路径穿越，会怎样？ | TC-010、TC-026、TC-024、TC-059 + 既有 http-6/ws-5/ws-6 | — |
| H-09 安全与越权 | 适用 | 如果伪造他人令牌、或让座后仍提交、或前端引用引擎内部对象，会怎样？ | TC-024、TC-040、TC-033 | — |
| H-10 时间与时序 | 适用 | 如果 270s 提示与 300s 到点竞争、或重连发生在到点瞬间，会怎样？ | TC-012、TC-013、TC-015 | 跨时区/夏令时不适用（单机 monotonic） |
| H-11 并发与共享状态 | 适用 | 如果 WS 线程与会话线程同时动状态、或两个连接抢同一座位，会怎样？ | TC-008、TC-009（串行语义）+ 既有 batch5 ws-server-1 | 高并发/多标签压测不做（多真人属范围外，G-04） |
| H-12 环境与平台 | 适用 | 如果 Windows 上 SO_REUSEADDR 让同端口二次绑定成功、或 TMP 不可写，会怎样？ | TC-022（已发现真实问题）、TC-002、TC-004 | — |
| H-13 资源与容量 | 适用 | 如果跑 1000 局会话/100 局链路/万局引擎，耗时与内存可接受吗？ | TC-004、TC-049、TC-050 | 记录体积仅登记（P2） |
| H-14 安装/升级/迁移 | 适用 | 如果记录来自旧版本（无 replay_chain）、或客户端是旧 schema，会怎样？ | TC-019、TC-043、TC-059 | 无安装器/无跨平台迁移（范围外） |
| H-15 变更影响（RCRCRC） | 适用 | 如果改 22 字段契约、错误码或计时口径，哪些用例必须回归？ | §10.5 回归范围 + TC-018、TC-056 | — |
| H-16 兼容与回滚 | 适用 | 如果回滚到旧版本、或旧记录被新代码读取，会怎样？ | TC-019、TC-052 | 无数据迁移/安装器（仅 git 回退） |
| H-17 性能与成本 | 适用 | 如果每步都过一次子进程往返，千局墙钟与 P95 还能达标吗？ | TC-049、TC-050、TC-004 | — |
| H-18 可靠性与故障恢复 | 适用 | 如果桥接被 kill、记录盘不可写、机器决策方卡死，会话怎么收场？ | TC-052、TC-057、TC-013 | 磁盘写满/限流不做（范围外） |
| H-19 可观测性 | 适用 | 如果出错只打印一行没有 code/窗口/座位，能定位吗？ | TC-055、TC-047、TC-006 | — |
| H-20 文档与契约一致性 | 适用 | 如果设计写 11 个阶段标记而实现 4 个、或 dev-report 声称复用而实际没复用，会怎样？ | TC-055、TC-056、TC-018 | 纯文档项（AGENTS/ESC-005 登记）无验收判据，见 §12.2 |
| H-21 判定标准（FEW HICCUPPS） | 适用 | 如果 P95<50ms 的 per_round/per_game 口径不明，结论还一致吗？ | TC-049（per_round 判据 + per_game 并列）、TC-001、TC-042 | — |
| H-22 探索式与历史缺陷（含 fuzz） | 适用 | 如果历史上修过的 elapsed_ms 恒 0、服务端帧被误当掩码、chain_ok 硬编码 True 复发，会怎样？ | TC-012、TC-027、TC-043、TC-010、TC-026 | — |

---

## 9. 覆盖矩阵与缺口

### 9.1 REQ → 验收 → TC → 证据（43/43）

| REQ | 验收标准（摘要） | TC | 证据 |
|---|---|---|---|
| REQ-101 | B01 四例精确匹配 | TC-001 | EV-133 |
| REQ-102 | 271 passed / 0 failed | TC-002 | EV-131 |
| REQ-103 | 重放 100 次指纹全同 | TC-003 | EV-133 |
| REQ-104 | 万局 0 失败、单局(per_round) <2ms | TC-004 | EV-134 |
| REQ-105 | 每步 I1~I6、0 失败、注入可失败、计数式 | TC-005, TC-006, TC-058 | 待执行 + EV-131 |
| REQ-201 | 同 seed 牌山相同、可注入、seed 入元数据 | TC-007 | EV-131 + 待执行 |
| REQ-202 | 三类返回、Locked 立即 break、随机 500 局 0 失败 | TC-008, TC-028 | 待执行 |
| REQ-203 | 每个 pending 座位都被询问、仲裁符合预设 | TC-009 | 待执行（三响见 G-03） |
| REQ-204 | 非法动作拒绝 + 1 次重试 + 局面不变 | TC-010, TC-011 | 待执行 |
| REQ-205 | 真人 300/270、机器 3s、到点自动不中断 | TC-012, TC-013 | EV-133 + 待执行 |
| REQ-206 | 重连逐字段一致、可继续打 | TC-014, TC-015 | EV-133 + 待执行 |
| REQ-301 | 22 字段齐全可序列化、终局仍合契约 | TC-016, TC-017, TC-018 | 待执行 |
| REQ-302 | V1~V5 五项自动化断言 | TC-019 | EV-132 |
| REQ-303 | 投影由引擎 for_seat 承担、无手工删字段 | TC-020 | EV-132 |
| REQ-304 | UIModel 含 view/legal/labels/can_undo/hint | TC-021 | EV-133 |
| REQ-401 | 单命令可访问、端口占用报错非 0 | TC-022 | 待执行 + EV-133 |
| REQ-402 | 握手/帧/掩码/分片/关闭/超限 | TC-027 | EV-133 |
| REQ-403 | 伪造/缺失/他人令牌被拒 | TC-024 | 待执行 + EV-133 |
| REQ-404 | 过期 window → STALE_WINDOW、重复提交一次生效 | TC-025 | 待执行 + EV-133 |
| REQ-405 | 双向帧齐全、未知 type 忽略不崩 | TC-026 | 待执行 |
| REQ-501 | 随机座位 500 局 0 失败 0 非法动作 | TC-028 | 待执行 |
| REQ-502 | 启发式座位 500 局 0 失败 | TC-023 | 待执行 + EV-133（库层） |
| REQ-503 | 外部 mjai 子进程接入 + 崩溃只隔离座位 | TC-029 | 待执行 + EV-133（batch5） |
| REQ-504 | 1 真人 + 3 机器打完整局 | TC-030 | EV-133 |
| REQ-601 | 34 牌纯样式、48×64、底色 | TC-031 | EV-133 |
| REQ-602 | 九区齐全（1280×800 不重叠见 G-02） | TC-032 | EV-133 |
| REQ-603 | 渲染 22 字段；U1/U6 | TC-033 | EV-132 + 待执行 |
| REQ-604 | 点牌出牌/按钮/快捷键/二次确认；U5 | TC-034 | EV-132 + 待执行 |
| REQ-605 | 六面板正确、提示可隐藏 | TC-035 | 待执行 |
| REQ-606 | 只用浏览器打完整局、刷新续局 | TC-036 | **不可自动化（G-01）**；替代 EV-133 + 人工自验 |
| REQ-701 | 三模式可进、横幅同步、切换入口；U2 | TC-037, TC-038 | 待执行 + EV-132 |
| REQ-702 | 让座不可逆、提交被拒、显式确认；U3 | TC-039, TC-040 | 待执行 |
| REQ-703 | 跳转第 n 步逐字段一致、不一致报警；U4 | TC-041, TC-042, TC-043, TC-059 | 待执行 + EV-133 |
| REQ-704 | 时间轴四控件、边界禁用 | TC-044 | 待执行 |
| REQ-801 | golden 冻结并纳入回归、0 偏差 | TC-045 | 待执行 |
| REQ-802 | ≥200 例双向比对 100% | TC-046 | 待执行 |
| REQ-803 | 会话层 I1~I5 再校验千局 0 失败 | TC-047 | 待执行 |
| REQ-804 | 一致性用例集可独立运行 | TC-048 | 待执行 |
| REQ-805 | 会话层千局 P95<50ms、链路百局 0 失败 | TC-049, TC-050 | 待执行 |
| REQ-901 | 每局 events+settlement+seed+preset、可复盘 | TC-051, TC-057 | 待执行 + EV-133 |
| REQ-902 | 快照恢复续局、无半更新 | TC-052 | EV-133 |
| REQ-903 | 让座留痕可查 | TC-053 | 待执行 |
| REQ-904 | 记录/日志 0 处身份信息 | TC-054 | 待执行 |

### 9.2 TP 覆盖（68/68）

TP-001→TC-002、TP-002→TC-001、TP-003→TC-003、TP-004→TC-004、TP-005→TC-005/TC-006/TC-055/TC-056、TP-006→TC-058、TP-007→TC-007、TP-008→TC-007、TP-009→TC-007、TP-010→TC-008、TP-011→TC-028、TP-012→TC-009（三响见 G-03）、TP-013→TC-009、TP-014→TC-010/TC-011、TP-015→TC-013、TP-016→TC-012、TP-017→TC-014/TC-015、TP-018→TC-016/TC-017/TC-018、TP-019→TC-019、TP-020→TC-019、TP-021→TC-019、TP-022→TC-019/TC-038、TP-023→TC-019、TP-024→TC-020、TP-025→TC-021、TP-026→TC-017/TC-050、TP-027→TC-022、TP-028→TC-027、TP-029→TC-027、TP-030→TC-027、TP-031→TC-027、TP-032→TC-027、TP-033→TC-024、TP-034→TC-025、TP-035→TC-025、TP-036→TC-026、TP-037→TC-028、TP-038→TC-023、TP-039→TC-029、TP-040→TC-030、TP-041→TC-031、TP-042→TC-032、TP-043→TC-033、TP-044→TC-034、TP-045→TC-035、TP-046→TC-036、TP-047→TC-015、TP-048→TC-037、TP-049→TC-038、TP-050→TC-039/TC-040、TP-051→TC-041/TC-042、TP-052→TC-043、TP-053→TC-044、TP-054→TC-045、TP-055→TC-046、TP-056→TC-047、TP-057→TC-048、TP-058→TC-049、TP-059→TC-050、TP-060→TC-051、TP-061→TC-052、TP-062→TC-053、TP-063→TC-054、TP-064→TC-027、TP-065→TC-059、TP-066→TC-041、TP-067→TC-059、TP-068→TC-057。

### 9.3 未覆盖项与风险（诚实登记）

| 编号 | 未覆盖项 | 原因 | 风险 | 替代证据 / 接受理由 |
|---|---|---|---|---|
| G-01 | 真实浏览器渲染、布局不重叠、真实鼠标/键盘事件、REQ-606 只用浏览器整局 | 本环境无浏览器/DOM，无可驱动的 headless 浏览器 | 中：真机仍可能遮挡/不可点 | 源码级可执行断言（TC-035/037/044、既有 V5 方案）+ `selftest.html` 人工走查（Q-011 明确由提出人自验）；不假装已覆盖 |
| G-02 | 1280×800 内九区不重叠、不滚动出界 | 同 G-01，无法测量 box | 中：布局回归只能靠肉眼 | 静态断言九区 id 与栅格（TC-032）+ 人工走查 |
| G-03 | TP-012 三响/双响的预设联动仲裁 | 无固定牌山/可注入牌序夹具（`data/cases/` 缺失，见 TC-046） | 中：仲裁语义可能与 majsoul 预设不符 | 单窗口双 pending 全询问由 TC-009 覆盖；三响待 REQ-802 资产补齐后补测（报告遗留项） |
| G-04 | 高并发/多标签抢座、真并发竞态压测 | 澄清件 §4 明确不做多真人；单机单人 | 低 | 连接隔离由现有 ws-server-1 覆盖；锁序由 R 系列静态断言 + 代码评审 |
| G-05 | 会话层 1000 局一次性墙钟成本 | 每步 2~3 次子进程往返，估算 5~15 分钟 | 中：可能超单次门禁预算 | 默认跑满 1000；超时按 §10.3 分批累计，门槛与判据不变 |
| G-06 | 记录体积 <1MB、首次构建耗时 | 澄清件 §7 标 P2（须测量、不作失败判据） | 低 | 报告阶段用 `os.path.getsize` 汇总登记 |
| G-07 | 许可证合规自动扫描 | 离线无第三方扫描工具 | 低：依赖清单极短 | 依赖清单人工审查 + R7 断言（EV-132） |
| G-08 | I5 的「类型系统外」注入路径 | 既有以契约测试替代，评审已登记 | 低 | TC-058 沿用既有注入资产；不为测试改产品代码 |
| G-09 | `?step=+1` 等宽松解析 | 仅影响 URL 手输 | 低 | TC-042 覆盖 7 类非法；宽松接受 +1 不改语义，不算缺陷 |

---

## 10. 退出准则与风险

### 10.1 进入准则

1. `test-plan` 与新增测试代码经 test_code_review 通过。
2. 五槽命令就绪；`nfr` 命令已改指 `scripts/stress_nfr.ps1`（§12.2 D-1）。
3. 记录/探针目录由 `test.ps1` 预建；`RIMJ_BRIDGE_BIN` 已导出。
4. 缺陷分级口径（§10.4）确认；Q-006 第二档口径有裁决或被接受（§12.2 D-2）。

### 10.2 退出准则

1. **59 条 TC 全部执行**且各有 PASS/FAIL 结论与证据（EV 或 stderr 真值行）。
2. 适用 NFR 达标：一档 per_round mean <2ms 且 0 失败；二档 0 失败且 P95(per_round)<50ms；三档 100 局 0 失败；其余 P0/P1 项有实测结论。
3. blocker/major 缺陷全部闭环；minor 全部闭环或经主控书面接受（纪律：所有缺陷闭环才 GA）。
4. 最终代码指纹 == 最后一次成功 functional 的指纹。
5. §9.3 未覆盖项逐条有替代证据或接受理由。

### 10.3 暂停与恢复条件

- 触发：`req_verify` 非 0 且原因在环境（TMP/镜像/端口/沙箱），或需求/设计出现新歧义。
- 处置：记录暂停点与证据 id；不改期望值、不删用例、不改判据；恢复后只重跑受影响用例。
- 千局压测超时：按批（如 200 局/批）累计，报告写明「累计 N 局」与每批证据 id；门槛与判据不变，不得以「样本少」当结论。

### 10.4 缺陷分级标准

| 级别 | 判定标准（本项目口径） | 示例（本轮已定位） | 处理要求 |
|---|---|---|---|
| blocker | 主流程不可用、验收必过项完全缺失、数据损坏、泄密/越权 | golden/抽样/一致性资产缺失（若确认无替代实现）；留痕污染 events.jsonl 致重放计数错位 | 立即停止验证 → 修复 → 全槽回归 |
| major | 主要功能错误但有绕过；验收必过项不可达 | mode 上行未派发（三模式/让座端到端不可用）、`?step=n` 无第 n 步视图、Finished 视图与 Python 契约互斥、heuristic/external 座位未接线、PortInUse 不可达 | 修复后回归受影响范围（§10.5） |
| minor | 文案/日志/文档/非关键路径；字段语义错位但无消费方 | pong.commit_seq 写成 invariant_seq、AGENTS §12 过期、dev-report §7.3 复用声明不实 | 修复后跑最小回归；须闭环 |

### 10.5 回归范围依据（按影响面，不照抄 TP 列表）

| 修复面 | 影响模块 | 必回归 |
|---|---|---|
| 桥接字段/回执（main.rs/protocol.rs/driver.rs） | MOD-001 → 会话/WS | unit + functional（TC-005/006/010/016/018）+ nfr 一档 |
| 22 字段契约（contracts JSON、project.rs、view_schema.py） | MOD-001/008 → 前端 | lint（R8）+ functional（TC-016/017/018、V1~V5） |
| 会话状态机（match.py） | MOD-003 | functional（TC-008/009/011/013/014/053）+ nfr 二档 |
| WS 帧层/路由（ws_frame/ws_server/router） | MOD-005 | functional（TC-017/024/025/026/027/041~043/059） |
| 前端 web/** | MOD-010 | lint（U6/V5）+ functional（TC-031/032/035/037/044 + batch5） |
| 记录/留痕（writer.py、_finish） | MOD-007 | functional（TC-051/053/057/059 + snapshot_replay） |
| 计时/超时（timers/human/match 常量） | MOD-003 | functional（TC-012/013/015）+ unit |
| 座位注册/启动参数（config/registry/build_match） | MOD-006/012 | functional（TC-023/029）+ unit |
| 压测脚本 | MOD-011 | nfr 三档 |
| 文档（AGENTS/design/dev-report） | 无代码影响 | 不触发回归，只作文档核对（§12.2） |

---

## 11. 自检（TS-01～TS-13）

| 检查项 | 结论 | 位置 |
|---|---|---|
| TS-01 独立设计，不直接套用开发视角用例 | pass：先 14 判定点 + 59 TC，再在 §5 做 DTC 对照，列 13 处补盲 | §1、§5 |
| TS-02 覆盖全部 TP 与 REQ | pass：REQ 43/43（§9.1）、TP 68/68（§9.2） | §9.1、§9.2 |
| TS-03 含正常、异常、边界、回归 | pass：正常 TC-001/030/050；异常 TC-010/011/022/026/043/057；边界 TC-013/027/042；回归 TC-002/003/052 | §4 |
| TS-04 每个适用 NFR 有验证方法与证据 | pass：§3 十六类逐行 + 二/三档可执行脚本 | §3 |
| TS-05 所有用例执行并有结果 | 待 testing 阶段；已为每条 TC 指定执行入口 | §4、§6.1 |
| TS-06 缺陷可复现、有关联用例与级别 | pass（待提）：§7 与 §9.3 每条缺口挂 TC，§10.4 给分级 | §7、§10.4 |
| TS-07 所有缺陷验证关闭 | 待 testing 阶段 | — |
| TS-08 最终指纹与最后一次成功功能测试一致 | 待 testing 阶段复核（当前基线 b3977c6ad9） | §10.2 |
| TS-09 回归范围基于影响面 | pass | §10.5 |
| TS-10 §8.1 M-01~M-10 全部过一遍 | pass：10/10（适用 10） | §8.1 |
| TS-11 §8.2 H-01~H-22 全部过一遍，不跳行 | pass：22/22（适用 22，子项限制写在单元格） | §8.2 |
| TS-12 §9 覆盖矩阵逐条 REQ 有 TC 与证据 | pass：43/43；未执行项写「待执行」 | §9.1 |
| TS-13 §10 进入/退出、缺陷分级、回归依据明确 | pass | §10 |

---

## 12. 评审与主控待办

### 12.1 请 test_code_review 重点看的 3 个点

1. 用例是否真的独立于开发用例：新增 59 条里哪些与既有 `server_checks.py`/`batch5_checks.py` 实质重复（本计划判断 W3/W4 断言对象不同，见 §6；若评审认为重复可删对应 case 而不影响覆盖）。
2. 预期失败用例是否「判定点清晰、修法不唯一也不妨碍通过」：TC-018/022/041/053 都写成行为互认而非写死实现。
3. NFR 口径与执行通道：TC-049 的 per_round 判据、`stress_nfr.ps1` 三档串跑、`test.ps1` 两处接线是否越界（只加测试入口，未改产品代码）。

### 12.2 需要主控处理的事项

| 编号 | 事项 | 建议动作 |
|---|---|---|
| D-1 | `nfr` 槽只跑一档，二/三档无执行通道 | `req_config(commands.nfr="pwsh -NoProfile -File scripts/stress_nfr.ps1")`（testing 前） |
| D-2 | Q-006 第二档 per_round/per_game 口径未裁 | 建议开真人裁决（ESC-007），写明会话层/链路层是否同按 per_round 计 |
| D-3 | ESC-005 未进 design-p2 §1.5；STAGE_TAGS 4 vs 设计 11；dev-report §7.3 复用声明与代码不符 | 转交设计/开发登记偏离或勘误（不阻塞执行） |
| D-4 | AGENTS.md §12 仍称 scripts/diag.ps1 在库 | 转交开发勘误（minor 缺陷） |
| D-5 | 本计划新增 `scripts/stress_nfr.ps1` 与 `scripts/test.ps1` 两处接线 | 由 test_code_review 确认「未改产品代码、只加测试入口」 |

**版本自检**：v1；REQ 43 → TC 59（P0 40 / P1 18 / P2 1）→ TP 68/68；§8.1 10/10 行、§8.2 22/22 行、§9.1 43/43 行、§9.3 9 条缺口、§10 五小节齐全。
