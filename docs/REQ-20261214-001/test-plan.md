# 测试计划 — REQ-20261214-001 日麻规则引擎（riichi-engine）

- 需求：REQ-20261214-001（规则服务器 + 真人网页界面 + 观战复盘）
- 阶段：test_design；作者：req-tester（测试角色）
- **版本 v2**（test_code_review r1 的 F-053~F-061 闭环版）：
  - v1：首版（TC 59）。
  - **v2 变更**：①§6 按「本需求开发阶段交付的测试资产 / 测试角色本轮新增 / 未交付资产」三分重写（F-053）；
  ②新增 §9.4「U1~U6 编号映射」并把 isolation 层的 U 载体补齐/改名（F-055）；③新增 TC-060（U4 逐字段比较，
  functional）与 U4/U5 的离线载体；④§8.1/§8.2 保持 10/22 行全量；⑤§7.1 登录本轮评审意见处置；
  ⑥§9.3 缺口重排（G-01~G-10）。规模 **TC 60**（P0 41 / P1 18 / P2 1）。
- 输入：`clarification.md`（`34e1d378a9f9`，43 REQ / 16 类 NFR）、`design-p1.md`（v5·`20c410896d00`，43 FP / 68 TP）、`design-p2.md`（v3·`0c521eacc8f5`）、`dev-report.md`（v9）、`code_review-r3`（approved + 10 条非阻塞观察）、`test_code_review-r1`（changes_requested，9 条）
- 代码基线：HEAD `ee1e9dd`，五槽 EV-130~134 全绿，指纹 `b3977c6ad9`
- 本阶段只交付计划与测试代码；执行在 `test_code_review` 通过后进入 testing 阶段（§9 证据列对未执行项写「待执行」，不预填、不伪造）

---

## 1. 独立设计

### 1.1 顺序（先独立，后对照）

```
澄清件 43 条 REQ → ① 只提取「可观察的判定点」（不看设计、不看 DTC）
→ ② 按 M-01~M-10 逐条推导 → ③ 按 H-01~H-22 逐类发散「如果……会怎样」
→ ④ 去重 + 按风险×频率排序 → TC 集 → ⑤ 核对已有测试已覆盖哪些（只补盲）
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
| P-13 复盘一致 | `?step=n` 给出第 n 步视图且与重放逐字段一致；不一致显式报警 | REQ-703、REQ-801、REQ-802 |
| P-14 落盘与隐私 | 每局五文件齐全、可复盘、无身份信息、写失败终止性中止 | REQ-901~904、REQ-805 |

### 1.3 独立设计刻意不做的三件事

1. 不照抄 DTC（DTC 多为「命令 + 期望」，默认实现存在）：先问「提出人怎么看到 P-01 成立」，才发现 REQ-801/802/804 的资产缺口（TC-045/046/048）。
2. 不把「库里有函数」当「端到端可用」：P-12 的判据是「点得动」，因此把「handler 只在 `RimjSpectator.bind()` 注册、全站无调用点」做成可执行断言（TC-035/037/044）。
3. 不把「摘要一致」当「逐字段一致」：P-13 要求第 n 步**视图**，既有复盘用例只比指纹/链摘要，故 TC-041 断言响应含 `view`、TC-060 做逐字段比较。

---

## 2. 测试范围

- 覆盖澄清件 §3 的 9 组 43 条 REQ 与 §7 的 16 类 NFR（10 类判、2 类仅登记、4 类须实测记录）。
- 不在范围：沿用澄清件 §4 的 21 项（三麻、多真人、美术/音效、手机端、终端调试视图、悔棋、判定自研、第三方 Web 框架、SSE、牌谱导入导出、观战社交、账号/数据库、Mortal 权重、跨平台/容器化、灰度/APM、TLS、崩溃自愈/限流、保留期清理、合规认证、术语改名），不新增功能。
- 测试资产归属与覆盖见 §6（三分：本需求开发阶段新增 / 测试角色本轮新增 / 未交付）。

---

## 3. NFR 验证方案

| 指标 | 验证方法 | 工具/数据 | 通过标准 |
|---|---|---|---|
| 三档压测门槛 | ①引擎层：`req_verify(nfr)` 跑一万局（判据 `per_round mean < 2000µs`，ESC-005 裁示 A）；②会话层：`tests/nfr/session_stress.py --games 1000`；③链路层：`tests/nfr/link_stress.py --games 100` | EV-134（一档）；新 EV 的 stderr `[nfr-session-evidence]`/`[nfr-link-evidence]` | 一档 0 失败且 per_round mean <2ms；二档 1000 局 0 失败且 **P95(per_round) < 50ms**（per_game 并列打印不作判据）；三档 100 局 0 失败 |
| 失败回滚与超时降级 | 假桥接注入 + 假时钟 + 关闭的记录流（TC-011/TC-013/TC-057） | `session_flow_checks.py`、`observability_checks.py`、isolation U5 | 失败步骤后局面指纹/计数器不变；300s/270s/3s 生效；不留半更新状态 |
| 可扩展性 | 不适用（P3，仅登记）：三麻/多真人不在本期，不建抽象层 | — | 仅登记 |
| 观测泄漏与会话校验 | V1~V5/U1~U6（lint 槽）+ 伪造令牌/旧窗口/让座后提交（TC-024/025/040） | isolation 19 个用例 + 新 WS 用例 | 0 泄漏；三类拒绝率 100% 且局面不变 |
| 真人身份信息 | 记录/日志目录字段白名单正则扫描（TC-054） | `observability_checks.py` | 身份类字段 0 处（扫描文件数 > 0） |
| 许可证合规 | 依赖清单审查 + R7（`rimj/**` 零第三方） | EV-132、`docs/…/deps.md` | 仅 MIT OR Apache-2.0；AGPL 0 个 |
| 对外 Schema | V5 用例 + 客户端版本分支断言（TC-019、TC-033） | isolation + `check_static.py` | `schema_version≠1` 客户端拒绝解析 |
| 契约版本化与依赖方向 | R1~R8（EV-132）+ 终局视图跨语言互认（TC-018）+ U6 源码扫描 | lint + 新桥接用例 | R1~R8 全绿；桥接视图被 Python 白名单接受；`web/**` 0 处内部标识 |
| 确定性与用例独立性 | 100 次重放（EV-133）+ 记录独立重放对账（EV-133） | 既有 | 100/100 指纹一致 |
| 每局可复盘 | 五文件齐全（TC-051）+ 三跳转点（TC-041/042）+ **逐字段**（TC-060）+ 污染报警（TC-043）+ 清单（TC-059） | `replay_http_checks.py` | 每局有 seed/events/settlement/snapshot；跳转可取视图并与重放逐字段一致 |
| 界面可用性 | 九区/34 牌/快捷键静态（EV-133 batch5，已改为结构断言）+ 接线可达性（TC-035/037/044） | batch5 + `web_wiring_checks.py` | 静态齐全且 handler 有可达调用点 |
| 运行环境收敛 | 五槽命令固定 GNU 三元组与 TMP 镜像（EV-130）+ R7 | 既有 | 构建命令含 `+stable-x86_64-pc-windows-gnu`；零三方依赖 |
| 本地化/国际化 | 不适用（P3，仅登记）：仅中文、单人本地 | — | 仅登记 |
| 记录保留策略 | 记录目录只追加、不清理；目录数 = 完成局数（TC-051/TC-059） | `replay_http_checks.py` | 不清理；不完整目录不入清单 |
| 记录体积与构建资源 | 逐文件 `os.path.getsize` 汇总（并入 TC-051 输出） | `replay_http_checks.py` | 单局 <1MB（P2，不作失败判据） |
| 启动与排障 | 端口占用（TC-022）+ `/healthz` 9 字段与阶段标记（TC-055）+ 人工重启续局（TC-052） | `session_flow_checks.py`、`observability_checks.py` | PortInUse 可达；healthz 字段齐全；`[invariant]/[recheck]/[record]` 有行 |

### 3.1 Q-006 三档的可执行方案（评审观察 7）

| 档 | 现状 | 本计划方案 | 判据与证据 |
|---|---|---|---|
| 一档 引擎万局 | 已有（EV-134：per_round mean 229µs） | `scripts/stress_engine.ps1` 复跑 | `per_round mean < 2000µs` 且 `failed=0` |
| 二档 会话 1000 局 P95<50ms | DTC-058 引用的 `scripts/stress_session.ps1` **不存在** | `tests/nfr/session_stress.py`（复用单个桥接进程 + 3 随机座位 + 脚本真人，不落盘） | stderr `[nfr-session-evidence] games=1000 finished=1000 failures=0 p95_round_us=… threshold_us=50000 p95_game_ms=…` |
| 三档 链路 100 局 0 失败 | DTC-059 引用的 `scripts/stress_link.ps1` **不存在** | `tests/nfr/link_stress.py`（`serve()` 生产路径 + 真实 socket + 真人网关） | stderr `[nfr-link-evidence] games=100 games_finished=100 failures=0` |
| 串跑入口 | — | `scripts/stress_nfr.ps1`（一档 → 二档 → 三档，任一非 0 即整体非 0） | 一次 `req_verify(nfr)` 拿到三档证据 |

**两处前置条件（测试角色无权限，见 §12.2）**：①`req_config(commands.nfr="pwsh -NoProfile -File scripts/stress_nfr.ps1")`（否则二/三档无执行通道）；②Q-006 第二档 per_round/per_game 口径裁示（ESC-005 只裁了「单局 <2ms」，半庄 per_game 在 1s 量级，把 50ms 当 per_game 判据在任何实现下都不成立）。

### 3.2 环境事实与绕行

| 事实 | 影响 | 绕行 |
|---|---|---|
| 测试角色 shell 不可用（`windows-acl workspace grant failed: Win32 5`） | 只能经 `req_verify` 五槽执行 | 用例挂 `test.ps1 -Suite functional`；NFR 挂 `stress_nfr.ps1` |
| 工作区无法删除/重命名文件（无 shell） | 旧 U 命名文件无法自行 `git mv` | §12.3 给主控 6 条 `git mv` 清单；新 U 载体已按定义建好 |
| stdout 过长只保留尾部 | PASS 行被截断 | 每条用例真值写 **stderr**（`[TC-0xx] PASS/FAIL`），沿用 `[timers-evidence]` 做法 |
| Python 不能创建目录（WinError 5） | 记录/探针目录必须预建 | `test.ps1` 预建 `rimj-records/<seed+10..13>`、`rimj-checks/probe/{424242,515151,records}` |
| 无浏览器/DOM | 无法做真实渲染断言 | 沿用项目已登记方案（源码级可执行断言）+ §9.3 G-01 如实登记 |
| 千局会话压测墙钟成本（估算 5~15 分钟） | 可能超单次门禁预算 | 默认跑满 1000；超时按 §10.3 分批累计，门槛不变 |

---

## 4. 测试用例

> 第二列显式列出所有关联 TP（不用范围写法，便于机械复核）；「实现」列指向用例脚本里的 **同名 TC** 或具体检查项名。

| ID | 对应TP/REQ | 类型 | 前置 | 步骤 | 预期 | 优先级 |
|---|---|---|---|---|---|---|
| TC-001 | REQ-101 / TP-002 | 验收·正常 | release 构建；majsoul | `--example b01_majsoul` | 四例番符点逐例相等（5番40符子8000/亲12000；4番40符子8000/亲12000；6番30符3000/6000；5番30符2000/4000） | P0 |
| TC-002 | REQ-102 / TP-001 | 回归 | GNU 三元组 + TMP 镜像 | `test.ps1 -Suite unit` | 271 passed / 0 failed，退出码 0 | P0 |
| TC-003 | REQ-103 / TP-003 | 确定性 | 同上 | `--example determinism_check`（100 次） | 100 个指纹完全相同 | P0 |
| TC-004 | REQ-104 / TP-004 | 性能 | release + 每步全量校验 | nfr 槽一万局 | 0 失败；per_round mean <2000µs；逐项 µs 打印 | P0 |
| TC-005 | REQ-105 / TP-005 | 白盒·计数 | 真实桥接整局 | 驱动到 finished 后读 `invariant.seq`/`pong` | `invariant.seq == accepted+locked`；0 次失败 | P0 |
| TC-006 | REQ-105 / TP-005 | 白盒·契约 | 同上 | 同一次运行 `ping` | `pong.invariant_seq == accepted+locked`；出现 locked 时 `pong.commit_seq == accepted` | P1 |
| TC-007 | REQ-201 / TP-007, TP-008, TP-009 | 等价类 | 同 seed | 两次生成牌山；显式序列；首步送牌山 | 牌山逐元素相同；显式序列可复现；`AwaitWall` 回执 accepted；`meta.json` 含 seed | P0 |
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
| TC-019 | REQ-302 / TP-019, TP-020, TP-021, TP-022, TP-023 | 隔离·负向 | isolation 19 个用例 | `run_isolation.py` | V1 无他家手牌；V2 无牌山；V3 无他家听牌/振听；V4 跟随遮蔽；V5 版本拒绝；U1~U6 见 §9.4 | P0 |
| TC-020 | REQ-303 / TP-024 | 静态·单源 | 代码终态 | R1~R8 | invariant 单源、failed 只读、recheck 命名空间、零三方、22 字段跨语言对拍 | P0 |
| TC-021 | REQ-304 / TP-025 | 契约 | 任一会话 | 取 UIModel | 含 view/legal_actions/action_labels/can_undo/hint；can_undo 恒 False；关提示后 legal 不变 | P1 |
| TC-022 | REQ-401 / TP-027 | 边界·环境 | 已占用端口 | 同端口再起一个 `RimjHttpServer` | 抛 `PortInUse`；main 映射退出码 3 并提示换端口 | P0 |
| TC-023 | REQ-502 / TP-038 | 等价类·接线 | 无 | `build_match(players=[human,heuristic,random,random])` 且 heuristic 批量跑满 | 座位 1 注册 HeuristicBot；批量 `completed==500 且 failures==0`（预算耗尽即失败） | P1 |
| TC-024 | REQ-403 / TP-033 | 安全·负向 | 已下发令牌 | 提交 `seat_token="bogus-token"` | `TOKEN_INVALID`；局面不变 | P1 |
| TC-025 | REQ-404 / TP-034, TP-035 | 安全·重放 | 一局进行中 | 提交 `window-1` | `STALE_WINDOW`；局面不变 | P1 |
| TC-026 | REQ-405 / TP-036 | 错误推测·契约 | 一局进行中 | 发非 JSON；再发未知 type | 非 JSON → error{PROTOCOL_ERROR}；未知 type 无任何应答、连接存活、后续 choose 生效 | P0 |
| TC-027 | REQ-402 / TP-028, TP-029, TP-030, TP-031, TP-032, TP-064 | 边界·帧层 | 帧层单测环境 | 握手/掩码/分片/关闭/超限/二进制 | accept 正确 101；无掩码 1002；非法 UTF-8 1007；>1MB 1009；二进制 1003；服务端帧不带掩码 | P0 |
| TC-028 | REQ-501 / TP-011, TP-037 | 统计 | 随机座位 | 会话层千局（与 TC-049 同一次运行） | 0 失败；retries=0（0 非法动作） | P0 |
| TC-029 | REQ-503 / TP-039 | 等价类·接线 | 无 | `parse_argv(["--players","human,external,random,random"])` | 接受 external 座位（mjai stdio 子进程可在生产路径启用） | P1 |
| TC-030 | REQ-504 / TP-040 | 场景·整局 | 1 真人 + 3 机器 | 东 1 打到终局（含断线/过期窗） | 一局不漏；点数守恒；事件流可复核 | P0 |
| TC-031 | REQ-601 / TP-041 | 静态·资源 | `web/` | 扫描图片 + 34 牌类 | 0 图片；34 类 + 赤宝 + 遮蔽齐全；48×64；底色 #F5F2E8（大小写不敏感正则） | P1 |
| TC-032 | REQ-602 / TP-042 | 静态·布局 | `web/` | 九区 id 与栅格 | 九区齐全 | P1 |
| TC-033 | REQ-603 / TP-043 | 隔离·链路 | 一局进行中 | 扫下行帧 + 扫 `web/**` 引用 | U1 无牌山/他家手牌；U6 0 处引擎内部标识 | P0 |
| TC-034 | REQ-604 / TP-044 | 交互·负向 | 一局进行中 | 提交非法动作 | 被拒后局面不变（`commit_seq`/`invariant_seq` 快照不变）；动作栏回到当前可行动作集（U5） | P0 |
| TC-035 | REQ-605 / TP-045 | 交互·接线 | `web/` 源 | 检索 `#hint-toggle` 处理注册点 | 存在可达点击处理（`RimjSpectator.bind(...)` 有调用点） | P1 |
| TC-036 | REQ-606 / TP-046 | 场景·端到端 | 真实浏览器 | 只用浏览器打完整局并刷新续局 | 到终局、无卡死、刷新不丢局面 | P0 |
| TC-037 | REQ-701 / TP-048 | 交互·接线 | `web/` 源 | 检索三模式按钮绑定 + mode 上行 + mode 下行 | 三处都可达，横幅随模式同步 | P0 |
| TC-038 | REQ-701 / TP-049 | 隔离 | 跟随视角 | 看机器座位 | 遮蔽占位（非真实牌面），张数 = concealed_count（U2） | P0 |
| TC-039 | REQ-702 / TP-050 | 状态迁移·链路 | 一局进行中 | 上行 `mode{god,confirm:true}` | 下行 mode 帧（含横幅）出现 | P0 |
| TC-040 | REQ-702 / TP-050 | 安全·越权 | 让座之后 | 提交该座位动作 | `GOD_MODE_SEATED`；commit_seq 不变；不可切回（U3） | P0 |
| TC-041 | REQ-703 / TP-051, TP-066 | 一致性·形状 | 有历史对局 | `?step=1 / N/2 / N` | 三点均 200 且响应含 view（22 字段，含 hand/discards/melds/scores/dora_indicators） | P0 |
| TC-042 | REQ-703 / TP-051 | 边界·负例 | 有历史对局 | `?step=` 取 0/-1/N+1/999999/abc/1.5/空 | 一律 4xx（422），不得 5xx、不得静默 200 | P0 |
| TC-043 | REQ-703 / TP-052 | 故障注入 | 污染一条 message 的记录副本 | `?step=n` | 422 REPLAY_MISMATCH；不带 step 的详情仍 200（只读） | P0 |
| TC-044 | REQ-704 / TP-053 | 交互·接线 | `web/` 源 | 检索时间轴绑定与 replay_seek | 四个控件有可达处理；存在 replay_seek 上行路径；计数为 `[step/total]` 格式化表达式且边界禁用 | P1 |
| TC-045 | REQ-801 / TP-054 | 资产·P0 | 仓库 | 检查 `scripts/golden_gen.py` 与 `data/golden/` | 均在位且 golden 非空 | P0 |
| TC-046 | REQ-802 / TP-055 | 资产·P0 | 仓库 | 检查 `sample_compare.rs` 与 `data/cases/` | 均在位 | P0 |
| TC-047 | REQ-803 / TP-056 | 观测·日志 | 会话层千局 | 统计 `[recheck]` 行 | 有 `[recheck] mode=visible` 行；0 次再校验失败 | P1 |
| TC-048 | REQ-804 / TP-057 | 资产·P1 | 仓库 | 检查 `tests/consistency/` 与 `case_runner.rs` | 均在位，`python -m tests.consistency` 可跑（当前缺失，见 §9.3 G-09） | P1 |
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
| TC-060 | REQ-703 / TP-051 | 一致性·逐字段 | 有历史对局 + 桥接 | 对首/中/末三点：`bridge.replay(events,n).view` 与 `GET ?step=n` 的 `view` 逐字段比对 | 22 字段逐一相等（U4 的完整判据；TC-041 只判形状） | P0 |

---

## 5. 与开发视角用例差异（P2 DTC-001~068 对照）

| 维度 | design-p2 §10（DTC 68 条） | 本计划（TC 60 条） |
|---|---|---|
| 组织 | TP 1:1，「命令 + 期望」 | 14 个判定点 → 60 条 TC，一条可覆盖多个 TP（§9.2 反向映射） |
| 失败隔离 | 以命令退出码为粒度 | 每条用例独立捕获并写 stderr 真值（`tests/independent/_harness.py`） |
| 期望来源 | 多取自设计文本 | 取自澄清件可观察判据；对设计与实现不一致处取「行为互认」而非写死修法 |
| 断言对象 | 跑通 + 关键字段 | 追加接线可达性（TC-035/037/044）、响应体形状（TC-041）、**逐字段**（TC-060）、字段语义独立性（TC-006） |
| 压测 | 二/三档只有命令名（脚本不存在） | 可执行脚本 + 口径兜底（TC-049/050 + `stress_nfr.ps1`） |
| U 系列 | 设计 F-115~F-120 给 U1~U6 定义 | isolation 层按定义补齐 6 个载体 + §9.4 映射；U4 的逐字段判据落在 TC-060（需引擎） |

**补盲对照**：①DTC-005 只在引擎压测里数 seq → TC-005/006 在真实对局里数并查字段独立性；②DTC-018 只比字段集合 → TC-018 加「终局视图被 Python 白名单接受」；③DTC-048 只要「可进」→ TC-037 要求浏览器端可达；④DTC-051 只要「摘要一致」→ TC-041/TC-060 要求响应含视图并逐字段比较；⑤DTC-053 时间轴边界 → TC-044 先要求控件有绑定；⑥DTC-054/055/057 golden/抽样/一致性 → TC-045/046/048 先要求资产在位；⑦DTC-015 机器超时 → TC-013 用 4s 慢决策方把「无强制兜底」变可观察；⑧DTC-039 外部子进程 → TC-029 要求启动参数可启用；⑨DTC-058/059 → TC-049/050 补入口；⑩DTC-062 留痕 → TC-053 要求落 godmode.jsonl 且不污染 events.jsonl；⑪TP-068 → TC-057 真实注入。

---

## 6. 测试资产三级分类与覆盖（F-053 闭环：不再混称「既有」）

**口径**：本需求在 `base..HEAD`（base `b84d728fa00e`）里**首次新增**的测试文件一律称「本需求开发阶段交付的测试资产」；
本阶段（test_design）由测试角色在工作区新增/修改的才叫「测试角色本轮新增」；两者都不许写成「既有资产」。

### 6.1 本需求开发阶段交付的测试资产（`base..HEAD` 新增；EV-131/132/133 由它们产生）

| 资产 | 规模 | 覆盖判定点 |
|---|---|---|
| `tests/server_checks.py` | 26 项 | WS 帧层 8 项、HTTP 五路由 + 穿越 + `?step` 摘要对账、观战遮蔽（本轮改为共用 helper）、让座后令牌拒绝（库层）、计时器 elapsed/扣减、网关 270/300s、W3/W4、telemetry 4 标记、seed 白名单 |
| `tests/batch5_checks.py` | 12 项 | ws_server 连接隔离/超员/未知帧、external 崩溃隔离 + 真人不接管、heuristic 批量（本轮改为 500 局硬判据）、前端静态（九区/34 牌/快捷键/时间轴/观战条，本轮改为结构断言） |
| `tests/serve_smoke.py` | 1 | 真实监听 + Upgrade + welcome + 伪造令牌 + 二进制 1003 + healthz |
| `tests/integration/e2e_full_game.py` | 3 场景 | 整局 + 断线重连 + 过期窗口 |
| `tests/integration/ws_e2e.py` | 1 局 | 真人 WS 全链路（269 次决策） |
| `tests/integration/snapshot_replay_case.py` | 3+3 | 快照恢复续局、首/中/末三点摘要级复盘对账 |
| `tests/isolation/`（`check_static.py` R1~R8 + `run_isolation.py` + `_fixture.py` + V 系列） | 见 §6.4 | 单源门禁、22 字段跨语言对拍、V1~V5 |
| `scripts/test.ps1` / `scripts/build.ps1` / `scripts/stress_engine.ps1` 等 | 7 脚本 | 五槽接线、万局压测 |

### 6.2 测试角色本轮新增（工作区，待主控提交；F-053/F-054 的载体）

| 文件 | 覆盖 TC | 说明 |
|---|---|---|
| `tests/independent/_harness.py` | — | 骨架：逐条用例独立留证、真值写 stderr |
| `tests/independent/bridge_contract_checks.py` | TC-005, TC-006, TC-010, TC-016, TC-018 | 直接对桥接 JSONL 断言 |
| `tests/independent/ws_e2e_checks.py` | TC-015, TC-017, TC-024, TC-025, TC-026, TC-039, TC-040 | 真实 socket 的边界行为 |
| `tests/independent/replay_http_checks.py` | TC-041, TC-042, TC-043, TC-051, TC-059, TC-060 | 复盘 HTTP 形状/负例/逐字段/落盘 |
| `tests/independent/session_flow_checks.py` | TC-008, TC-009, TC-011, TC-013, TC-022, TC-023, TC-029, TC-053 | 假桥接驱动的会话分支与接线 |
| `tests/independent/web_wiring_checks.py` | TC-035, TC-037, TC-044 | 观战条/时间轴/提示开关的接线可达性 |
| `tests/independent/artifact_gap_checks.py` | TC-045, TC-046, TC-048 | REQ-801/802/804 资产在位 |
| `tests/independent/observability_checks.py` | TC-054, TC-055, TC-056, TC-057 | 隐私/healthz/计时口径/记录失败终止性 |
| `tests/nfr/session_stress.py` | TC-028, TC-047, TC-049 | Q-006 二档（1000 局） |
| `tests/nfr/link_stress.py` | TC-050 | Q-006 三档（100 局 WS） |
| `scripts/stress_nfr.ps1` | 三档串跑入口 | 由 `req_verify(nfr)` 调用（需主控改 nfr 命令） |
| `tests/isolation/test_u1_player_payload_boundary.py` | U1 | 见 §9.4 |
| `tests/isolation/test_u2_follow_masking.py` | U2 | 见 §9.4 |
| `tests/isolation/test_u3_godmode_submit_rejected.py` | U3 | 见 §9.4 |
| `tests/isolation/test_u4_replay_step_view.py` | U4（离线可判部分） | AST 断言 `?step=n` 分支必须返回 view |
| `tests/isolation/test_u5_illegal_action_state.py` | U5 | 假桥接快照证明被拒提交不改局面 |
| `tests/isolation/test_u6_no_engine_refs.py` | U6 | `web/**` 标识符边界扫描 + 命中自检 |
| `tests/isolation/_fixture.py`（修改） | F-059 | 新增 `assert_masked_opponents()`（遮蔽断言单一实现） |
| `tests/batch5_checks.py`（修改） | F-056/057/058/061 | heuristic 硬判据、隔离快照比对、前端结构断言、去掉 no-op replace |
| `tests/server_checks.py`（修改） | F-059 | `check_spectator` 改用共用 helper |
| `tests/isolation/test_v5_client_reject.py`（修改） | F-059 | 按大括号配对取函数体（不再依赖声明顺序） |
| `engine-bridge/tests/driver_locked.rs`（修改） | F-060 | `checked > 0` 改为从 pending 分布推 None 分支数 |
| `scripts/test.ps1`（修改，仅接线） | F-054 | 预建目录 + 按序调用 7 个 independent 脚本；任一非 0 计入 `$failed`；未改任何构建/产品命令 |

**F-055 的重命名（需主控执行 `git mv`，工作区无删除能力）**：见 §12.3 的 6 条清单；重命名后 `tests/isolation/test_*.py` 共 **19 个**（13 个原有用例 + 6 个 U 载体），`run_isolation.py` 按前缀自动收集、数量下限（13）仍满足。

### 6.3 本需求未交付的资产（缺口，进入 §9.3）

| 资产 | 关联 REQ | 处置 |
|---|---|---|
| `scripts/golden_gen.py`、`data/golden/` | REQ-801 | TC-045 报缺陷；报告阶段按 blocker/major 评估 |
| `engine-bridge/examples/sample_compare.rs`、`data/cases/` | REQ-802 | TC-046 报缺陷 |
| `tests/consistency/`、`examples/case_runner.rs` | REQ-804 | TC-048 报缺陷；同时在 §9.3 G-09 登记「一致性用例集不可独立运行」的风险与替代（RECORD/replay 对账仍在 functional 覆盖） |
| `engine-bridge/tests/invariants_count.rs` | TP-005 | 计数式由 TC-005（真实对局）+ 既有 `invariants_inject.rs` 覆盖；缺口登记 G-08 |

### 6.4 与设计文件名的偏离（登记，不改代码）

| 设计（design-p2） | 实现 | 处置 |
|---|---|---|
| F-018 `engine-bridge/tests/wallgen_seed.rs` | `engine-bridge/tests/wallgen_determinism.rs` | 内容等价（同 seed 两次牌山逐元素相同），**登记为文件名偏离**；不重命名（避免与 `cargo test` 目标名/证据基线漂移） |
| F-014/F-015 `invariants_inject.rs`/`invariants_count.rs` | 仅有 `invariants_inject.rs`（含计数断言） | 登记为偏离，缺口见 G-08 |

---

## 7. 代码评审移交的 10 条非阻塞观察：逐条处置

| # | 观察 | 处置 | 落地 |
|---|---|---|---|
| 1 | Ping 回执把 `invariant_seq` 标成 `commit_seq` | **提缺陷 minor** | TC-006 |
| 2 | Finished 视图 23 键靠旁路放行 | **提缺陷 major** | TC-018 |
| 3 | `STAGE_TAGS` 4 vs 设计 11 | **归 TC + 文档偏差** | TC-055 |
| 4 | 计时常量多处并存、复用声明不实 | **归 TC + 文档不实** | TC-056 |
| 5 | ESC-005 未登记进 §1.5 | **不适用（文档项）** | §12.2 D-3 |
| 6 | AGENTS §12 仍称 diag.ps1 在库 | **提缺陷 minor（文档）** | §12.2 D-4 |
| 7 | Q-006 二/三档未测 | **已补** | TC-049/050 + `stress_nfr.ps1` |
| 8 | 上帝视角让座端到端未测 | **已补，根因定位**：`mode` 上行未派发 | TC-039/040 |
| 9 | `?step=n` 越界/负例 | **已补** | TC-041/042/043/059 |
| 10 | 浏览器渲染无自动化 | **不适用（环境限制）** | §9.3 G-01 |

### 7.1 本轮 test_code_review（F-053~F-061）处置

| 意见 | 处置 | 证据（文件:行 / 改动） |
|---|---|---|
| F-053 major 新增脚本不在 diff | 11 个文件全部已在工作区；§6 按三级重写，不再把本需求新文件写成「既有资产」 | `tests/independent/*`（8）、`tests/nfr/*`（2）、`scripts/stress_nfr.ps1`（1）；本文件 §6.1/§6.2 |
| F-054 major test.ps1 无 diff | 改动仅为「预建目录 + 按序调用 7 个 independent 脚本」，未改构建/产品命令 | `scripts/test.ps1:118-127`（预建）、`:148-165`（调用循环） |
| F-055 major U 编号错位、U4/U5 缺用例 | **按定义补齐 6 个 U 载体** + 旧文件改名（§12.3）+ §9.4 映射；U4 逐字段落 TC-060 | `test_u1_player_payload_boundary.py`、`test_u2_follow_masking.py`、`test_u3_godmode_submit_rejected.py`、`test_u4_replay_step_view.py`、`test_u5_illegal_action_state.py`、`test_u6_no_engine_refs.py`；`replay_http_checks.py::TC-060` |
| F-056 major heuristic 预算到点仍 PASS | 硬判据 `completed == target and failures == 0`，预算耗尽即失败并打印速率/已完成局数 | `tests/batch5_checks.py::check_heuristic`（`RIMJ_HEURISTIC_GAMES`/`_BUDGET_S` 仅排查用） |
| F-057 major 隔离用例恒真断言 | 改为「发送前后快照比对 + 肇事连接必须收到一条 PROTOCOL_ERROR」 | `tests/batch5_checks.py::check_ws_isolation` |
| F-058 major 前端两段近似恒真 | 时间轴改 `[step/total]` 格式化表达式 + 边界禁用；快捷键改 `digitToIndex`+`parseInt`+1..9 边界+三键分支 | `tests/batch5_checks.py::check_frontend`（web-6/web-7） |
| F-059 major 遮蔽断言 4 处重复 | 收敛为 `_fixture.assert_masked_opponents()`；占位符统一 `MASK_TILE`，删除 `"?"` 字面量；`server_checks.check_spectator` 同步改用 | `tests/isolation/_fixture.py:38-72`；`test_v1_no_opponent_hand.py`、`test_u6_private_seat.py`、`test_v4_follow_masking.py`、`tests/server_checks.py::check_spectator` |
| F-060 major `checked > 0` 依赖发牌时序 | 改为从 `pending` 分布推出应有 None 分支数并断言相等；四家全 pending 时记观察项 | `engine-bridge/tests/driver_locked.rs:101-127` |
| F-061 minor 自身 replace 残留 | 删除 no-op replace，改 `re.search(r"#f5f2e8", css, re.I)` | `tests/batch5_checks.py::check_frontend`（web-4） |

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
| M-08 组合/正交 | 适用（有限） | TC-027（长度×掩码×分片）、TC-026（帧类型×内容合法性） | 全组合爆炸，取 pairwise 代表；前端「模式×座位×阶段」组合无浏览器不可测（§9.3 G-01） |
| M-09 探索式 | 适用 | TC-019（负向键名检索）、TC-054（记录目录扫描）、TC-059（目录完整性）、U6（源码标识符扫描） | — |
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
| H-09 安全与越权 | 适用 | 如果伪造他人令牌、或让座后仍提交、或前端引用引擎内部对象，会怎样？ | TC-024、TC-040、TC-033（U6） | — |
| H-10 时间与时序 | 适用 | 如果 270s 提示与 300s 到点竞争、或重连发生在到点瞬间，会怎样？ | TC-012、TC-013、TC-015 | 跨时区/夏令时不适用（单机 monotonic） |
| H-11 并发与共享状态 | 适用 | 如果 WS 线程与会话线程同时动状态、或两个连接抢同一座位，会怎样？ | TC-008、TC-009 + 既有 batch5 ws-server-1 | 高并发/多标签压测不做（多真人属范围外，G-04） |
| H-12 环境与平台 | 适用 | 如果 Windows 上 SO_REUSEADDR 让同端口二次绑定成功、或 TMP 不可写，会怎样？ | TC-022（已发现真实问题）、TC-002、TC-004 | — |
| H-13 资源与容量 | 适用 | 如果跑 1000 局会话/100 局链路/万局引擎，耗时与内存可接受吗？ | TC-004、TC-049、TC-050 | 记录体积仅登记（P2） |
| H-14 安装/升级/迁移 | 适用 | 如果记录来自旧版本（无 replay_chain）、或客户端是旧 schema，会怎样？ | TC-019、TC-043、TC-059 | 无安装器/无跨平台迁移（范围外） |
| H-15 变更影响（RCRCRC） | 适用 | 如果改 22 字段契约、错误码或计时口径，哪些用例必须回归？ | §10.5 回归范围 + TC-018、TC-056 | — |
| H-16 兼容与回滚 | 适用 | 如果回滚到旧版本、或旧记录被新代码读取，会怎样？ | TC-019、TC-052 | 无数据迁移/安装器（仅 git 回退） |
| H-17 性能与成本 | 适用 | 如果每步都过一次子进程往返，千局墙钟与 P95 还能达标吗？ | TC-049、TC-050、TC-004 | — |
| H-18 可靠性与故障恢复 | 适用 | 如果桥接被 kill、记录盘不可写、机器决策方卡死，会话怎么收场？ | TC-052、TC-057、TC-013 | 磁盘写满/限流不做（范围外） |
| H-19 可观测性 | 适用 | 如果出错只打印一行没有 code/窗口/座位，能定位吗？ | TC-055、TC-047、TC-006 | — |
| H-20 文档与契约一致性 | 适用 | 如果设计写 11 个阶段标记而实现 4 个、或设计文件名与实现不符，会怎样？ | TC-055、TC-056、TC-018 + §6.4 偏离登记 | 纯文档项（AGENTS/ESC-005）无验收判据，见 §12.2 |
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
| REQ-302 | V1~V5 五项自动化断言 | TC-019 | EV-132 + 待执行（U 载体） |
| REQ-303 | 投影由引擎 for_seat 承担、无手工删字段 | TC-020 | EV-132 |
| REQ-304 | UIModel 含 view/legal/labels/can_undo/hint | TC-021 | EV-133 |
| REQ-401 | 单命令可访问、端口占用报错非 0 | TC-022 | 待执行 + EV-133 |
| REQ-402 | 握手/帧/掩码/分片/关闭/超限 | TC-027 | EV-133 |
| REQ-403 | 伪造/缺失/他人令牌被拒 | TC-024 | 待执行 + EV-133 |
| REQ-404 | 过期 window → STALE_WINDOW、重复提交一次生效 | TC-025 | 待执行 + EV-133 |
| REQ-405 | 双向帧齐全、未知 type 忽略不崩 | TC-026 | 待执行 |
| REQ-501 | 随机座位 500 局 0 失败 0 非法动作 | TC-028 | 待执行 |
| REQ-502 | 启发式座位 500 局 0 失败 | TC-023 | 待执行（500 局硬判据已改） |
| REQ-503 | 外部 mjai 子进程接入 + 崩溃只隔离座位 | TC-029 | 待执行 + EV-133（batch5） |
| REQ-504 | 1 真人 + 3 机器打完整局 | TC-030 | EV-133 |
| REQ-601 | 34 牌纯样式、48×64、底色 | TC-031 | EV-133 |
| REQ-602 | 九区齐全（1280×800 不重叠见 G-02） | TC-032 | EV-133 |
| REQ-603 | 渲染 22 字段；U1/U6 | TC-033 | EV-132 + 待执行（U1/U6 载体） |
| REQ-604 | 点牌出牌/按钮/快捷键/二次确认；U5 | TC-034 | EV-132 + 待执行（U5 载体） |
| REQ-605 | 六面板正确、提示可隐藏 | TC-035 | 待执行 |
| REQ-606 | 只用浏览器打完整局、刷新续局 | TC-036 | **不可自动化（G-01）**；替代 EV-133 + 人工自验 |
| REQ-701 | 三模式可进、横幅同步、切换入口；U2 | TC-037, TC-038 | 待执行 + EV-132（V4/U2） |
| REQ-702 | 让座不可逆、提交被拒、显式确认；U3 | TC-039, TC-040 | 待执行（U3 载体已补） |
| REQ-703 | 跳转第 n 步逐字段一致、不一致报警；U4 | TC-041, TC-042, TC-043, TC-059, TC-060 | 待执行 + EV-133（摘要级） |
| REQ-704 | 时间轴四控件、边界禁用 | TC-044 | 待执行 |
| REQ-801 | golden 冻结并纳入回归、0 偏差 | TC-045 | 待执行（资产缺失，G-09 类） |
| REQ-802 | ≥200 例双向比对 100% | TC-046 | 待执行（资产缺失） |
| REQ-803 | 会话层 I1~I5 再校验千局 0 失败 | TC-047 | 待执行 |
| REQ-804 | 一致性用例集可独立运行 | TC-048 | 待执行（资产缺失，G-09） |
| REQ-805 | 会话层千局 P95<50ms、链路百局 0 失败 | TC-049, TC-050 | 待执行 |
| REQ-901 | 每局 events+settlement+seed+preset、可复盘 | TC-051, TC-057 | 待执行 + EV-133 |
| REQ-902 | 快照恢复续局、无半更新 | TC-052 | EV-133 |
| REQ-903 | 让座留痕可查 | TC-053 | 待执行 |
| REQ-904 | 记录/日志 0 处身份信息 | TC-054 | 待执行 |

### 9.2 TP 覆盖（68/68）

TP-001→TC-002、TP-002→TC-001、TP-003→TC-003、TP-004→TC-004、TP-005→TC-005/TC-006/TC-055/TC-056、TP-006→TC-058、TP-007→TC-007、TP-008→TC-007、TP-009→TC-007、TP-010→TC-008、TP-011→TC-028、TP-012→TC-009（三响见 G-03）、TP-013→TC-009、TP-014→TC-010/TC-011、TP-015→TC-013、TP-016→TC-012、TP-017→TC-014/TC-015、TP-018→TC-016/TC-017/TC-018、TP-019→TC-019、TP-020→TC-019、TP-021→TC-019、TP-022→TC-019/TC-038、TP-023→TC-019、TP-024→TC-020、TP-025→TC-021、TP-026→TC-017/TC-050、TP-027→TC-022、TP-028→TC-027、TP-029→TC-027、TP-030→TC-027、TP-031→TC-027、TP-032→TC-027、TP-033→TC-024、TP-034→TC-025、TP-035→TC-025、TP-036→TC-026、TP-037→TC-028、TP-038→TC-023、TP-039→TC-029、TP-040→TC-030、TP-041→TC-031、TP-042→TC-032、TP-043→TC-033、TP-044→TC-034、TP-045→TC-035、TP-046→TC-036、TP-047→TC-015、TP-048→TC-037、TP-049→TC-038、TP-050→TC-039/TC-040、TP-051→TC-041/TC-042/TC-060、TP-052→TC-043、TP-053→TC-044、TP-054→TC-045、TP-055→TC-046、TP-056→TC-047、TP-057→TC-048、TP-058→TC-049、TP-059→TC-050、TP-060→TC-051、TP-061→TC-052、TP-062→TC-053、TP-063→TC-054、TP-064→TC-027、TP-065→TC-059、TP-066→TC-041、TP-067→TC-059、TP-068→TC-057。

### 9.3 未覆盖项与风险（诚实登记）

| 编号 | 未覆盖项 | 原因 | 风险 | 替代证据 / 接受理由 |
|---|---|---|---|---|
| G-01 | 真实浏览器渲染、布局不重叠、真实鼠标/键盘事件、REQ-606 只用浏览器整局 | 本环境无浏览器/DOM，无可驱动的 headless 浏览器 | 中：真机仍可能遮挡/不可点 | 源码级可执行断言（TC-035/037/044、U6、V5）+ `selftest.html` 人工走查（Q-011 明确由提出人自验）；不假装已覆盖 |
| G-02 | 1280×800 内九区不重叠、不滚动出界 | 同 G-01，无法测量 box | 中：布局回归只能靠肉眼 | 静态断言九区 id 与栅格（TC-032）+ 人工走查 |
| G-03 | TP-012 三响/双响的预设联动仲裁 | 无固定牌山/可注入牌序夹具（`data/cases/` 缺失，见 TC-046） | 中：仲裁语义可能与 majsoul 预设不符 | 单窗口双 pending 全询问由 TC-009 覆盖；三响待 REQ-802 资产补齐后补测（报告遗留项） |
| G-04 | 高并发/多标签抢座、真并发竞态压测 | 澄清件 §4 明确不做多真人；单机单人 | 低 | 连接隔离由既有 ws-server-1 覆盖；锁序由 R 系列静态断言 + 代码评审 |
| G-05 | 会话层 1000 局一次性墙钟成本 | 每步 2~3 次子进程往返，估算 5~15 分钟 | 中：可能超单次门禁预算 | 默认跑满 1000；超时按 §10.3 分批累计，门槛与判据不变 |
| G-06 | 记录体积 <1MB、首次构建耗时 | 澄清件 §7 标 P2（须测量、不作失败判据） | 低 | 报告阶段用 `os.path.getsize` 汇总登记 |
| G-07 | 许可证合规自动扫描 | 离线无第三方扫描工具 | 低：依赖清单极短 | 依赖清单人工审查 + R7 断言（EV-132） |
| G-08 | I5 的「类型系统外」注入路径、`invariants_count.rs` 缺失 | 既有以契约测试替代；设计 F-015 未实现 | 低 | TC-058 沿用既有注入资产；§6.4 已登记偏离 |
| G-09 | `tests/consistency/`（REQ-804）与 golden/抽样资产（REQ-801/802） | 开发阶段未交付（diff 内不存在） | **高**：REQ-801/802/804 是验收必过项 | TC-045/046/048 以「资产在位」为判据报缺陷；本阶段不改产品代码、不代写实现。替代证据不成立时按 blocker/major 处置 |
| G-10 | U4 的**离线**逐字段比较 | isolation 槽无引擎进程，第 n 步视图只能由桥接重放产出 | 中：离线侧只能判「接口是否返回 view」 | 离线：`test_u4_replay_step_view.py`（AST 断言）；逐字段：TC-060（functional，需桥接）；两者共同构成 U4 判据 |

### 9.4 U1~U6 编号映射（F-055 闭环；定义见澄清件 §2 表下说明）

| U | 定义（澄清件原文） | 载体（isolation，lint 槽） | 端到端佐证（functional） |
|---|---|---|---|
| U1 | 下发数据不含牌山/他家手牌（REQ-603） | `test_u1_player_payload_boundary.py`（view/UIModel/follow 三载荷键集合 + 递归扫描） | TC-017（WS 首帧 22 字段） |
| U2 | 跟随视角机器座位手牌遮蔽（REQ-701） | `test_u2_follow_masking.py`（四座位逐个跟随 + 探针牌面不泄漏） | TC-038 + `server_checks::view-1-follow-masked` |
| U3 | 上帝视角开启后该座位不可提交（REQ-702） | `test_u3_godmode_submit_rejected.py`（`GOD_MODE_SEATED` + `commit_seq` 不变 + 无解锁入口） | TC-040（真实 WS 上被拒） |
| U4 | 复盘跳转与确定性重放逐字段一致（REQ-703） | `test_u4_replay_step_view.py`（AST：`?step=n` 分支必须返回 view；离线可判部分） | **TC-060**（逐字段比较）+ TC-041（形状） |
| U5 | 界面非法动作被拒且局面不变（REQ-604） | `test_u5_illegal_action_state.py`（假桥接快照证明被拒提交不推进局面） | TC-010（真实桥接 digest/seq 不变）+ TC-034 |
| U6 | 界面代码不引用引擎内部对象（REQ-603） | `test_u6_no_engine_refs.py`（`web/**` 标识符边界扫描 + 扫描自检） | TC-033（扫下行帧 + `web/**` 引用） |

**编号纪律**：原 6 个以 `test_u*` 命名但内容与定义无关的文件（can_undo / action_labels / replay_readonly /
payload_no_internal_refs / three_modes / private_seat）已改为**按内容命名**（`test_ui_*.py`，见 §12.3 的 `git mv` 清单），
并在文件头注明「不承担 U 编号」，避免 U1~U6 出现第二套口径。

---

## 10. 退出准则与风险

### 10.1 进入准则

1. `test-plan` 与测试代码经 test_code_review 通过（本轮 F-053~F-061 全闭环）。
2. 五槽命令就绪；`nfr` 命令已改指 `scripts/stress_nfr.ps1`（§12.2 D-1）。
3. 记录/探针目录由 `test.ps1` 预建；`RIMJ_BRIDGE_BIN` 已导出。
4. 缺陷分级口径（§10.4）确认；Q-006 第二档口径有裁决或被接受（§12.2 D-2）。

### 10.2 退出准则

1. **60 条 TC 全部执行**且各有 PASS/FAIL 结论与证据（EV 或 stderr 真值行）。
2. 适用 NFR 达标：一档 per_round mean <2ms 且 0 失败；二档 0 失败且 P95(per_round)<50ms；三档 100 局 0 失败；其余 P0/P1 项有实测结论。
3. blocker/major 缺陷全部闭环；minor 全部闭环或经主控书面接受（纪律：所有缺陷闭环才 GA）。
4. 最终代码指纹 == 最后一次成功 functional 的指纹。
5. §9.3 未覆盖项逐条有替代证据或接受理由。

### 10.3 暂停与恢复条件

- 触发：`req_verify` 非 0 且原因在环境（TMP/镜像/端口/沙箱），或需求/设计出现新歧义。
- 处置：记录暂停点与证据 id；不改期望值、不删用例、不改判据；恢复后只重跑受影响用例。
- 千局压测（TC-049）或 500 局启发式（TC-023）超预算：按批累计并在报告写明「累计 N 局」与每批证据 id；门槛与判据不变，不得以「样本少」当结论。

### 10.4 缺陷分级标准

| 级别 | 判定标准（本项目口径） | 示例（已定位） | 处理要求 |
|---|---|---|---|
| blocker | 主流程不可用、验收必过项完全缺失、数据损坏、泄密/越权 | REQ-801/802/804 资产缺失（确认无替代实现时）；留痕污染 events.jsonl 致重放计数错位 | 停止验证 → 修复 → 全槽回归 |
| major | 主要功能错误但有绕过；验收必过项不可达 | mode 上行未派发、`?step=n` 无第 n 步视图、Finished 视图与 Python 契约互斥、heuristic/external 座位未接线、PortInUse 不可达 | 修复后回归受影响范围（§10.5） |
| minor | 文案/日志/文档/非关键路径；字段语义错位但无消费方 | pong.commit_seq 写成 invariant_seq、AGENTS §12 过期、dev-report §7.3 复用声明不实 | 修复后跑最小回归；须闭环 |

### 10.5 回归范围依据（按影响面，不照抄 TP 列表）

| 修复面 | 影响模块 | 必回归 |
|---|---|---|
| 桥接字段/回执（main.rs/protocol.rs/driver.rs） | MOD-001 → 会话/WS | unit + functional（TC-005/006/010/016/018/060）+ nfr 一档 |
| 22 字段契约（contracts JSON、project.rs、view_schema.py） | MOD-001/008 → 前端 | lint（R8）+ functional（TC-016/017/018/V1~V5/U1~U6） |
| 会话状态机（match.py） | MOD-003 | functional（TC-008/009/011/013/014/053）+ isolation U3/U5 + nfr 二档 |
| WS 帧层/路由（ws_frame/ws_server/router） | MOD-005 | functional（TC-017/024/025/026/027/041~043/059/060） |
| 前端 web/** | MOD-010 | lint（U6/V5）+ functional（TC-031/032/035/037/044 + batch5） |
| 记录/留痕（writer.py、_finish） | MOD-007 | functional（TC-051/053/057/059 + snapshot_replay） |
| 计时/超时（timers/human/match 常量） | MOD-003 | functional（TC-012/013/015）+ unit |
| 座位注册/启动参数（config/registry/build_match） | MOD-006/012 | functional（TC-023/029）+ unit |
| 压测脚本/测试代码本身 | MOD-011 | lint（isolation 19 项 + R1~R8）+ functional + nfr 三档 |
| 文档（AGENTS/design/dev-report） | 无代码影响 | 不触发回归，只作文档核对（§12.2） |

---

## 11. 自检（TS-01～TS-13）

| 检查项 | 结论 | 位置 |
|---|---|---|
| TS-01 独立设计，不直接套用开发视角用例 | pass：先 14 判定点 → 60 TC，再 §5 做 DTC 对照并列补盲 | §1、§5 |
| TS-02 覆盖全部 TP 与 REQ | pass：REQ 43/43（§9.1）、TP 68/68（§9.2） | §9.1、§9.2 |
| TS-03 含正常、异常、边界、回归 | pass：正常 TC-001/030/050；异常 TC-010/011/022/026/043/057；边界 TC-013/027/042；回归 TC-002/003/052 | §4 |
| TS-04 每个适用 NFR 有验证方法与证据 | pass：§3 十六类逐行 + 二/三档可执行脚本 | §3 |
| TS-05 所有用例执行并有结果 | 待 testing 阶段；已为每条 TC 指定执行入口 | §4、§6.2 |
| TS-06 缺陷可复现、有关联用例与级别 | pass（待提）：§7/§7.1/§9.3 每条缺口挂 TC，§10.4 给分级 | §7、§10.4 |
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

1. 新增/改写的断言是否都已「可证伪」：U1/U2/U5/U6 与 batch5 三处（隔离快照、时间轴格式化表达式、快捷键结构）是否还有恒真成分；`check_heuristic` 的 `completed==target` 硬判据是否会因吞吐不足而红（计划口径：红即按 §10.3 分批，不降门槛）。
2. U4 的两段式判据（离线 AST + functional TC-060）是否可接受：离线侧只判「接口是否返回 view」，逐字段依赖桥接 `replay.view`（IF-B11），当前两者均缺，会在 testing 阶段作为同一缺陷族闭环。
3. `scripts/test.ps1` 与 `engine-bridge/tests/driver_locked.rs` 的改动是否越界：前者只加目录预建与调用循环，后者只把时序假设换成从 `pending` 推导（未改被测逻辑）。

### 12.2 需要主控处理的事项

| 编号 | 事项 | 建议动作 |
|---|---|---|
| D-1 | `nfr` 槽只跑一档，二/三档无执行通道 | `req_config(commands.nfr="pwsh -NoProfile -File scripts/stress_nfr.ps1")`（testing 前） |
| D-2 | Q-006 第二档 per_round/per_game 口径未裁 | 建议开真人裁决（ESC-007），写明会话层/链路层是否同按 per_round 计 |
| D-3 | ESC-005 未进 design-p2 §1.5；STAGE_TAGS 4 vs 设计 11；dev-report §7.3 复用声明与代码不符 | 转交设计/开发登记偏离或勘误（不阻塞执行） |
| D-4 | AGENTS.md §12 仍称 scripts/diag.ps1 在库 | 转交开发勘误（minor 缺陷） |
| D-5 | 测试资产提交：11 个新文件 + 6 个 U 载体 + 本轮修改的 6 个文件 | 见 §12.3 |
| D-6 | `tests/consistency/`、`scripts/golden_gen.py`、`examples/sample_compare.rs` 缺失（REQ-801/802/804） | testing 阶段按 blocker/major 提缺陷，由开发补齐 |

### 12.3 需主控在提交时执行的 `git mv`（工作区无删除/重命名能力）

| 现文件名 | 目标文件名 | 理由（F-055/§9.4） |
|---|---|---|
| `tests/isolation/test_u1_no_undo.py` | `tests/isolation/test_ui_can_undo.py` | 内容为 can_undo/无撤销入口，与 U1 定义无关 |
| `tests/isolation/test_u2_action_labels.py` | `tests/isolation/test_ui_action_labels.py` | 内容为动作标签/提示开关 |
| `tests/isolation/test_u3_replay_readonly.py` | `tests/isolation/test_ui_replay_readonly.py` | 内容为复盘只读/chain_ok |
| `tests/isolation/test_u4_no_internal_refs.py` | `tests/isolation/test_ui_payload_no_internal_refs.py` | 内容为界面载荷无内部字段（U6 载荷侧） |
| `tests/isolation/test_u5_three_modes.py` | `tests/isolation/test_ui_three_modes.py` | 内容为三模式/确认闸门 |
| `tests/isolation/test_u6_private_seat.py` | `tests/isolation/test_ui_private_seat.py` | 内容为每座位只见自己手牌 |

**版本自检**：v2；REQ 43 → TC 60（P0 41 / P1 18 / P2 1）→ TP 68/68；§8.1 10/10 行、§8.2 22/22 行、§9.1 43/43 行、§9.3 10 条缺口、§9.4 U 映射 6/6、§10 五小节齐全。
