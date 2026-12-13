# 日麻规则引擎（riichi-engine）: 规则服务器 + 真人网页界面 + 观战复盘

- 需求 ID：REQ-20261214-001
- 类型：normal
- 提出人：user
- 创建时间：2026-12-13T16:35:44.717Z
- 代码目录：D:\majiang

## 原始需求描述

## 需求来源

当前工作目录 `D:\majiang` 下的两份文档：

- `D:\majiang\riichi-engine-plan.md`（项目计划书 v2.0，1274 行）—— 主需求文档
- `D:\majiang\riichi-engine-validation.md`（方案 A/B/C 验证报告 v1.0，327 行）—— 选型验证与实测证据

以下摘要以计划书 v2.0 为准；冲突处以计划书为准，验证报告作为实测证据引用。

## 项目定位

交付一个**本地日麻规则核心（规则服务器，不是游戏）**：负责发牌、合法性判定、和牌判定、算番算点，并对外提供**标准化玩家接入契约**，使外部 AI 或真人玩家可以接入对局。同时提供**真人网页操作界面**与**实时观战/复盘界面**。

范围边界（计划书 1.2）：

- 在范围内：牌山生成与发牌、合法动作判定、和牌/听牌/振听判定、流局与终局判定、符/番/点数结算、观测与动作契约、仲裁（优先级/超时/非法动作）、对局记录与可复现重放、真人网页操作界面、实时观战与复盘界面、终端调试视图
- 不在范围内：AI 决策（由接入方提供）、美术/音效素材、联网匹配与账号系统、移动端适配、商业运营功能、语音社交、多真人局域网对局

核心设计原则（计划书 1.3）：引擎纯净、确定性（同一 `(seed, rules, actions)` 字节级一致）、信息隔离（外部只能通过 `PlayerView` 观测）、规则可配置（RuleProfile 写入观测）、判定可对拍、界面走契约（界面禁止直读引擎内部 `State`）。

## 技术选型（已定案，方案 C）

计划书 2.3 / 2.4 与验证报告 4~6 章的定案：

```
主体引擎 : riichi-mahjong（Rust，MIT/Apache-2.0，vendor 源码 + 锁定 commit）
协议桥   : 内置 mjai JSONL（外部 AI 直接接）
对拍基准 : mahjong 2.3.0（Python，仅用于算番互验）
原型实验 : pyriichi（Python，快速验证想法，不进生产）
服务端语言：建议全 Rust（D2）
默认规则预设：建议 GameConfig::majsoul（4 人半庄，D5）
```

选型依据（三库实测，B01 基准四用例全部精确通过）：算番三库等价；差异在流程、契约、隔离、规模四项——riichi-mahjong 独占「外部玩家窗口协议（`NextStep`/`GameMessage`/`options`/`pending: SeatMap<bool>`）」「观测隔离（`EventTracker::for_seat`/`SeatObservation`）」「固定牌山注入为一等公民」「完整一局 0.9ms（对比 pyriichi 3.7 秒，差约 4000 倍）」「18 个规则集预设」「mjai 协议」「自带上 271 项测试全通过」。

代价：需要 Rust 工具链；与 Python 生态隔断（用 mjai 桥接）。

## 系统架构（计划书第 3 章）

分层：外部 AI/真人玩家 → 传输层（进程内 / 子进程 JSON / WebSocket / mjai）→ UI 层（只读 PlayerView）→ Proto 层（observation/actions/transport）→ Session 层（座位/超时/重连/生命周期）→ Arbiter 层（引擎窗口协议 + 会话兜底）→ Engine 层（riichi-mahjong）→ Rule Profile。

目录结构为 **cargo workspace**：`crates/session`（seeded_wall / driver / seat_io / timeout）、`crates/view`（player_view / spectator_view / schema）、`crates/server`（routes / ws / auth）、`crates/bots`（random_bot / heuristic_bot / mjai_bridge）、`web/`（纯 HTML/CSS/JS，无框架，CSS 画牌）、`scripts/`（env.ps1 / build.ps1 / test.ps1 / stress.ps1）、`vendor/riichi-mahjong/`。

核心数据流（3.3）：Arbiter 索取动作 → Player 从 PlayerView 决策 → 仲裁校验（合法性/冲突/应用/不变量/提交）→ Engine 产出事件 → Recorder 记录 → 生成新 PlayerView 分发。任一步失败必须回滚，禁止半更新状态。

## 核心契约（计划书第 4 章）

- **PlayerView**（4.1）：外部玩家唯一信息来源，frozen 不可变、可序列化、带契约版本号、信息最小化；严禁包含牌山顺序、别家手牌、别家听牌状态
- **动作契约**（4.2）：13 种规范编码（dahai/tsumogiri/chi/pon/ankan/daiminkan/kakan/riichi/tsumo/ron/pass/kyuushu/nukidora），同一动作只有一种字符串形式，`decode(encode(a)) == a` 必须成立
- **仲裁层**（4.3）：和>碰/明杠>吃；同优先级按座次顺时针；双响/三响由 RuleProfile 决定；抢杠；非法动作拒绝并允许重试一次；**超时按玩家类型区分**（AI 2~5 秒摸切/PASS；真人 ≥300 秒弹窗后自动摸切）
- **RuleProfile**（4.4）：19 个字段，默认「天凤标准规则」
- **人类玩家契约**（4.5）：HumanPlayer 是 Player 的一个实现，只能读 PlayerView，动作必须经 Arbiter 校验，不可撤销，超时策略独立；界面额外获得 UIModel（view + legal_actions + action_labels + can_undo 恒 False + hint 可关闭）
- **观战与复盘契约**（4.6）：SpectatorView 三模式——跟随视角（进行中，他家 AI 手牌遮蔽）/ 上帝视角（进行中，开启后本局不可切回玩家座位）/ 复盘（已结束，全部可见，任意跳转后状态须与确定性重放一致）

## 判定机制清单（计划书第 5 章，8 组）

5.1 发牌层（136 张种子化洗牌、配牌 13×4、王牌 14 张构成、赤宝牌替换、可指定牌山、牌山耗尽）
5.2 摸打（手切/摸切、立直后摸切限制、摸牌来源区分）
5.3 副露（吃仅下家、碰、明杠/暗杠/加杠、优先级仲裁、抢杠、杠后岭上摸牌与杠宝牌、四杠散了）
5.4 立直（条件：门清+听牌+点数≥1000+牌山≥4 巡、宣言牌处理、立直后暗杠限制、一发、双立直）
5.5 和牌判定（基本形、七对子、国士无双、役判定含食い下がり与门前限定、符计算、番数、形式听牌）
5.6 振听三种分别实现（自家振听、同巡振听、立直后振听；明确只限制荣和不影响自摸）
5.7 流局（荒牌流局听牌者 3000 点分配、九种九牌、四风连打、四杠散了、三家和了）
5.8 结算与对局（本场/供托/连庄、点数移动、包牌、飞び/箱割れ、南入/西入、顺位与终局判定）

**实现来源**：本章判定逻辑全部由 riichi-mahjong 引擎提供；本项目职责是**配置正确 + 端到端验证**，不重新实现。

## 测试策略（计划书第 6 章）

- **不变量 I1~I6** 每步执行：总点数守恒、牌数守恒（136）、每种牌≤4、手牌张数符合阶段、副露结构合法、状态迁移无非法组合
- **三层对拍**：算番对拍（mahjong/pyriichi 抽样双向比对，番/符/点全一致）、牌谱对拍（导入后确定性重放，每局最终点数一致）、自对局压测（随机 AI 1 万局无人工干预）
- **一致性用例 conformance**：固定局面+期望合法动作集、非法动作+期望错误码，可独立运行供接入方自测
- **可复现性**：同 `(seed, rules, actions)` 重放 100 次字节级一致
- **UI 信息边界测试 U1~U6**：UIModel 不含 Wall/他家手牌、观战跟随视角 AI 手牌遮蔽、进行中开上帝视角后该座位不可提交动作、复盘任意跳转与重放一致、界面非法动作被拒局面不变、`ui/` 不 import 引擎内部对象

## 实施计划 S0~S9（计划书第 7 章）

前置 **环境固化（7.2）**：`scripts/env.ps1` 必须处理 5 个实测障碍——`CARGO_HOME`/`RUSTUP_HOME` 指向工作盘、`TMP`/`TEMP` 指向授权工作区内目录、github.com 不通改用 `codeload.github.com` 下载 tarball、无 MSVC 改用 Rust GNU 目标 + MinGW gcc、**临时目录必须落在授权工作区内**（否则 rustc 报 os error 5）。引擎获取用 codeload tarball 并锁定 commit 归档。

- **S0 项目骨架与构建管线**（0.5 天）：cargo workspace 四个 crate；依赖锁定（riichi-mahjong path+full、tokio、serde、serde_json、tokio-tungstenite）；build/test/stress 脚本；B01 转正式回归测试
- **S1 种子牌山**（0.5 天）：`wall_from_seed(seed, mode)` 用 LCG 洗牌 + `Wall::new`；seed 写入对局元数据；`from_tile_sequence` 供测试；同 seed 两次牌山逐元素相同
- **S2 会话驱动层**（2 天，核心）：循环处理 `NextStep::AwaitWall / Choose{pending} / Finished`。**实测坑**：同窗口首个座位提交后窗口即结算，后续 submit 返回 `Locked`，**必须 break 出座位循环**（未处理时 500 局失败 246 局）；`Rejected` 记录后给一次重试仍失败取 options 首个合法项；多座位同窗口必须全部响应，用 pending 精确遍历不要自己推断；超时真人 300s/AI 3s 取 `Discard(drawn)` 或 `Pass`；断线用 `Engine::from_state` + 序列化 GameState 恢复。验收：随机策略 500 局 0 失败、非法动作被拒局面不变、断线重连可恢复
- **S3 观测投影层**（1.5 天，安全关键）：优先用引擎自带 `EventTracker::for_seat` 隔离，不自己删字段；对外版本化 Schema `PlayerViewV1`（含 schema_version、seat、round_wind/seat_wind、round_no、honba、kyotaku、scores、wall_remaining、hand、drawn、melds、furiten、riichi、discards、melds_public、riichi_flags、ippatsu_flags、dora_indicators、turn、phase、legal）。隔离测试 V1~V5
- **S4 传输与协议**（1.5 天）：WebSocket JSON 消息定义（服务端→客户端 view/event/options/error/end；客户端→服务端 choose/reconnect）；座位令牌防冒名、窗口号防重放竞态、服务端计时超时自动默认动作；先只支持 1 浏览器=1 座位。验收：真人客户端+脚本 AI 打完一整局、刷新后重连继续
- **S5 AI 接入**（1 天）：同进程 `SeatDriver` trait（自研 AI/测试）；mjai 子进程（外部 AI）；参考实现 random_bot（合法动作随机，已 500 局 0 失败）与 heuristic_bot（向听+有效牌+立直/防守）。接 Mortal 需权重文件且注意 AGPL-3.0 传染性
- **S6 真人网页界面**（3 天，最大工作量）：6 个可独立验收小步——CSS 画牌（萬/筒/索/字，48×64px，`#F5F2E8` 底）、静态排版（顶栏/三家/中央牌河/手牌/摸牌位/动作栏）、渲染 PlayerViewV1、交互（点牌出牌+动作按钮+choose 上行）、面板（点数/宝牌/余牌/巡目/立直/一发/振听）、提示区（向听/待牌可隐藏）+二次确认+快捷键。前端只吃 PlayerViewV1、不引入框架、牌面纯 CSS 不用图片、支持断线重连。验收 U1~U6 通过、浏览器能完整打一局
- **S7 观战与复盘**（1 天）：三模式；引擎 record feature 产出事件流（JSON/JSONL）；复盘用「重放事件→更新视图」；底部时间轴 ◀◀ ◀ [n/N] ▶ ▶▶。验收：任意历史对局逐步回放，跳转后状态与引擎重放一致
- **S8 测试与压测**（2 天）：三层对拍；会话层端到端再校验 I1~I5；一致性用例可独立运行交付接入方。验收：万局 0 失败、与 Python 侧算番抽样一致率 100%
- **S9 加固**（1 天）：超时分档、非法动作拒绝+一次重试+降级默认、断线会话保留令牌重连、崩溃恢复 GameState 快照落盘续局、每局 seed+事件流+结算日志可复盘、观战鉴权上帝视角需显式确认并留痕

**里程碑与工时**（7.4）：M0 环境+骨架+B01 回归（1 天）→ M1 种子牌山+会话驱动+观测投影（4 天）→ M2 WS 服务+3 AI+伪真人（6.5 天）→ M3 网页界面可打牌（9.5 天）→ M4 观战+复盘（10.5 天）→ M5 万局压测+算番对拍+一致性用例（12.5 天）→ M6 加固（13.5 天）。总工时约 13.5 天。

**裁剪版方案**（7.6，若需更快）：只做「摸打+和牌判定+立直」，界面先用最简版，工期可压至 6~8 天（S0→S2→S3→S4 最小版→S5→S6 简版），后续按 S7→S9 补齐；风险是 PlayerViewV1 需预留副露与观战字段避免后期破坏契约。

**明确不做**（7.7）：多真人局域网对局（约 +3~4 天）、美术/音效素材、手机端适配、撤销/悔棋、判定/算番自研。

## 风险清单（计划书第 8 章，R1~R18）

R1 观测契约泄漏牌山 → 契约禁止引用 Wall + 字段白名单单测；R2 动作编码不统一 → 规范化+往返测试；R3 振听三种混为一谈 → 三种独立实现+独立用例；R4 符计算遗漏 → 依赖库+手算抽样对拍；R5 无固定种子 → S1 强制种子化；R6 无不变量检查 → 每次状态迁移后校验；R7 规则集未声明 → RuleProfile 写入观测；R8 超时/非法动作无兜底 → 降级摸切/PASS；R9 引擎判定不完整 → B01 三库验证 + 271 项自带测试 + 抽样对拍；R10 契约频繁变更 → 版本化+变更评审；R11 **界面绕过契约直读引擎状态** → `ui/` 禁止 import engine.state + 单测断言依赖方向；R12 **进行中观战泄漏他家手牌** → 观战分模式，上帝视角须让出座位或作废该局；R13 真人超时被按 AI 处理 → 按玩家类型区分；R14 上游单作者项目可能停更 → vendor 源码+锁定 commit，MIT 可自持；R15 工具链环境反复出问题 → env.ps1 固化；R16 **窗口 Locked 未处理** → 驱动层强制 break + 500 局回归；R17 引擎部分能力为私有模块 query → 只走公开接口 EventTracker/SeatObservation；R18 与 Python 生态隔断 → mjai JSONL 桥接

## 验收基准（计划书第 9 章）

- **B01（已冻结）**：门清已立直，手牌 `567m 567p 赤5s67s 22p 發發`，双碰听 `2p`/`發`，宝牌仅赤五索 1 张。荣和發=5番40符8000（亲12000）；荣和2p=4番40符8000（亲12000）；自摸發=6番30符3000/6000；自摸2p=5番30符2000/4000。三库实测全部精确通过。
- **B02~B14 待补齐**：平和、断幺九（食い断两种条件）、七对子（含赤宝牌）、国士无双（十三面/单骑）、三种振听、抢杠、双响、三响（流局 vs 都算）、立直一发、九种九牌、四杠散了、四风连打、荒牌流局听牌分配、符计算边界、杠宝牌与岭上顺序、包牌。建立流程：人工核算→参考库复算→一致后冻结为 golden。

## 真人界面元素清单（计划书 3.4 / 12 章）

布局 9 个分区（顶栏 / 他家区×3 / 中央牌河 / 我的座位 / 手牌区 / 摸牌位 / 动作栏 / 提示区 / 观战条），各分区数据来源明确（PublicInfo / PlayerView / UIModel / SpectatorView）。必需元素 12 项、建议元素 6 项、明确不提供 4 项（他家手牌、牌山顺序、他家听牌状态、撤销悔棋）。视觉规格：最小视窗 1280×800、CSS 画牌不引图片、单张牌约 48×64px、手牌区高约 110px、配色 桌面`#1E3A5F`/牌面`#F5F2E8`/强调金`#D4A017`/危险红`#C0392B`、快捷键 `1`~`9` 选牌 `r` 立直 `Enter` 确认 `Space` 跳过、动画可在设置中关闭。关键状态视觉表现 12 项（轮到自己/刚摸牌/可立直/已立直/他家立直/一发中/振听/可和牌/宝牌/他家思考中/观战横幅/复盘时间轴）。

## 决策项（计划书 7.5）

D1 主体引擎 ✅ 已定案 riichi-mahjong（Rust）；D2 服务端语言建议全 Rust；D3 对外协议建议自研 WS JSON 给人 + mjai 给 AI 两套并行；D4 AI 接入建议子进程 stdio（AI 崩溃不拖垮服务端）；D5 默认规则预设建议 `GameConfig::majsoul`（4 人半庄）；D6 引擎锁定建议 vendor 源码 + 锁定 commit。

## 本地已有素材（实施时需先核查）

工作目录已存在 `.rust/cargo`（Rust 工具链已装在项目内）、`vendor/riichi-mahjong.tar.gz`（引擎源码包，未解压）、`verify/`（验证脚本目录，含 README.md）。设计阶段需确认这些与计划书 7.2 约定是否一致（尤其是 `TMP` 指向的授权工作区路径——计划书写的 `D:\harnesstest\tmp` 与本工作区 `D:\majiang` 不同，需重新确认）。

## 待澄清要点（初步识别，交由澄清阶段处理）

1. **本次需求的实际交付范围**：整包 M0~M6（13.5 天），还是裁剪版（6~8 天，S0→S2→S3→S4 最小版→S5→S6 简版），还是仅 M0~M1（4 天，可脚本对局无界面）？这决定验收边界。
2. **环境与沙箱**：`TMP` 授权工作区路径、Rust 工具链可用性、vendor tarball 是否可信/可否离线、网络是否可达 codeload（github.com:443 实测不通）。
3. **D5 规则预设**：确认 `GameConfig::majsoul`（4 人半庄）还是「天凤标准规则」（计划书 4.4 默认写的 tenhou-standard，与 7.5 的 D5 建议不一致，需裁决）。
4. **并行/分阶段交付**：是否允许把 S0~S9 切成多个独立需求分批验收。
5. **B02~B14 golden 期望值由谁核算**：人工核算需要领域专家，本项目内无法自动生成「正确答案」。
6. **真人界面的实际使用场景**：单人自娱（1 真人 + 3 AI）是否就是目标形态，还是需要预留多真人。
