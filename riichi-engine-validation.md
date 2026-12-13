# 日麻引擎方案 A / B / C 验证报告

| 项 | 内容 |
|---|---|
| 文档版本 | v1.0 |
| 日期 | 2026-12-13 |
| 对应计划书 | riichi-engine-plan.md v1.2 |
| 验证方式 | 真实安装 + 编译 + 运行基准用例 |
| 结论用途 | 技术选型最终决策 |

---

## 1. 结论（先看这里）

**推荐方案 C（riichi-mahjong，Rust）作为主体引擎。**

理由一句话：**它是三个方案里唯一自带「外部玩家窗口协议 + 观测隔离 + 规则集预设 + mjai 协议」的实现，
恰好覆盖了计划书里最贵、最容易返工的那部分（P3 契约与仲裁）。**

同时：

- **方案 A（pyriichi）**：作为 Python 侧原型与对拍参照，**不作为生产引擎**（单局 3.7 秒，且无契约层）
- **方案 B（mahjong 算番库）**：**降级为算番对拍基准**，不单独担纲（它完全没有对局流程）

**三个方案在算番上的结果完全一致**——这一点本身很有价值：说明 B01 基准可信，可以冻结为验收用例。

---

## 2. 验证环境

| 项 | 实测值 |
|---|---|
| OS | Windows |
| Python | 3.12.14 |
| pip | 26.2.1 |
| Rust | 1.100.1（本次安装） |
| 链接器 | **无 MSVC**；使用 MinGW gcc 16.2.0（GNU 目标） |
| git | 2.56.0 |

### 环境障碍与绕行（重要，影响落地成本）

| 障碍 | 现象 | 绕行方案 |
|---|---|---|
| `%USERPROFILE%\.cargo` 不可写 | rustup-init 报 `os error 5 拒绝访问` | `CARGO_HOME` / `RUSTUP_HOME` 指向 D 盘 |
| `%TEMP%` 不可写 | gcc / dlltool 报 `Cannot create temporary file` | `TMP` / `TEMP` 指向 D 盘 |
| `github.com:443` 不通 | `git clone` 连接被重置 | 改用 `codeload.github.com` 下载 tarball |
| 无 MSVC 链接器 | cargo 报 `linker link.exe not found` | 安装 Rust **GNU 目标**，复用本机 MinGW |
| PyPI 可达 | — | pip 安装无障碍 |

**结论**：Rust 路线在本机**可行**，但需要上述 4 处环境处置；Python 路线**零摩擦**。

---

## 3. 测试方法

### 3.1 基准用例 B01

取自计划书附录 A，已人工核算并由三库交叉验证：

**手牌**：`567m 567p 567s 22p 發發`（立直），宝牌 1 张（5s）

| 用例 | 期望 |
|---|---|
| 荣和 發 | 立直1 + 三色同顺2 + 役牌發1 + ドラ1 = **5番 満貫 8000** |
| 荣和 2p | 立直1 + 三色同顺2 + ドラ1 = **4番 40符 満貫 8000** |
| 自摸 發 | 立直1 + 自摸1 + 三色2 + 發1 + ドラ1 = **6番 跳満 3000/6000** |
| 自摸 2p | 立直1 + 自摸1 + 三色2 + ドラ1 = **5番 満貫 2000/4000** |

### 3.2 其它验证项

- 役种覆盖：平和、断幺、七对子、国士无双、大三元、混一色
- 对局流程：完整一局能否跑通、能否批量
- 确定性：同牌山两次结果是否一致
- 性能：算番、向听、整局吞吐
- 工程质量：自带测试数量与通过率
- 契约能力：窗口协议、观测隔离、规则集、mjai、牌谱解析

---

## 4. 验证结果

### 4.1 B01 算番基准 —— 三库全部通过

| 用例 | 期望 | mahjong 2.3.0 | pyriichi 0.1.1 | riichi-mahjong 0.1.0 |
|---|---|---|---|---|
| 荣和 發 | 5番 8000 | **5番 40符 8000 ✓** | **5番 40符 8000 ✓** | **5番 40符 base2000 ✓** |
| 荣和 2p | 4番40符 8000 | **4番 40符 8000 ✓** | **4番 40符 8000 ✓** | **4番 40符 base2000 ✓** |
| 自摸 發 | 6番 3000/6000 | **6番 30符 12000 ✓** | **6番 30符 12000 ✓** | **6番 30符 base3000 ✓** |
| 自摸 2p | 5番 2000/4000 | **5番 30符 8000 ✓** | **5番 30符 8000 ✓** | **5番 30符 base2000 ✓** |

**三色同顺全部被正确识别**（这正是计划书担心的漏判点）。

**符计算明细可信度对比**：

- `mahjong`：只给最终 fu 值
- `pyriichi`：只给最终 fu 值
- `riichi-mahjong`：**给出符的逐项构成**，例如荣和 2p 为
  `Base 20 + ClosedRon 10 + Triplet(2p, open) 2 + ValuePair(發) 2 = 34 → 40`
  与人工核算完全一致——**可审计性最强**

### 4.2 能力覆盖矩阵

对照计划书第 5 章「判定机制清单」：

| 计划书要求 | mahjong | pyriichi | riichi-mahjong |
|---|---|---|---|
| 算番 / 役 / 符 | ✓ | ✓ | ✓ |
| 向听 / 有效牌 | ✓ | 部分 | ✓ |
| 发牌 / 牌山 | ✗ | ✓ 但**无法注入固定牌山** | ✓ **牌山由调用方提供** |
| 对局流程状态机 | ✗ | ✓ | ✓ |
| 立直 / 一发 / 双立直 | ✗ | ✓ | ✓ |
| 吃 / 碰 / 杠 / 抢杠 | ✗ | ✓ | ✓ |
| 振听（三种） | ✗ | ✓ 三个独立函数 | ✓ |
| 流局（6 种） | ✗ | ✓ 6 种枚举 | ✓ |
| 点数 / 本场 / 连庄 / 终局 | ✗ | 部分 | ✓ 含顺位与结算 |
| 规则集 Profile | 部分（OptionalRules） | ✓ RulesetConfig | ✓ **18 个预设** |
| **外部玩家窗口协议** | ✗ | ✗ | ✓ **NextStep / GameMessage / options** |
| **观测隔离（PlayerView）** | ✗ | ✗ | ✓ **EventTracker::for_seat / SeatObservation** |
| mjai 协议 | ✗ | ✗ | ✓ |
| 牌谱解析与对拍 | ✗ | ✗ | ✓ 天凤 / 雀魂 / 立直市 |
| 确定性重放 | ✗ | △ 依赖 `random.seed` | ✓ 状态指纹一致 |
| 许可 | MIT | MIT | **MIT / Apache-2.0 双许可** |

**关键差异**：计划书 P3 要求的「观测契约 + 仲裁层」，只有 riichi-mahjong 现成具备。

### 4.3 性能实测

| 指标 | mahjong | pyriichi | riichi-mahjong |
|---|---|---|---|
| 算番单次 | 32 µs | 役判定 163 µs | **583 ns** |
| 和牌分解 | 32 µs（含） | **2.65 ms** | 含在上项 |
| 向听单次 | 6.8 µs | 未单独测 | **14 ns** |
| **完整一局** | 不支持 | **3.7 秒** | **0.9 ms** |
| 万局压测预估 | — | **约 10 小时** | **约 9 秒** |

**这是最悬殊的一项**：完整对局相差约 **4000 倍**。
计划书 P6 要求「万局压测」，pyriichi 路线在这个环节基本不可行（需降级到千局或过夜跑）。

### 4.4 工程质量

| 项 | mahjong | pyriichi | riichi-mahjong |
|---|---|---|---|
| 版本 | 2.3.0 | 0.1.1 | 0.1.0 |
| 自带测试 | 有 | 未跑 | **271 项全部通过** |
| 测试耗时 | — | — | 46.7 秒 |
| 代码规模 | 中型 | 中型 | **约 3.0 万行 Rust** |
| 子模块 | 算番 | 算番 + 规则 | core / rules / algorithm / engine / record / mjai / replay / runner / mortal |
| 维护活跃度 | 高（社区常用） | 单作者，早期 | 单作者，但测试与文档密度高 |
| 文档 | 好 | 一般 | 好（README + docs.rs + 147 个 doc 引用） |

riichi-mahjong 的自带测试里**已经包含**这些关键项：

- `queries_watches_and_subscribers_cannot_see_an_unconfirmed_step`（观测隔离）
- `draw_identity_initial_hand_and_furiten_are_observer_specific`（座位投影）
- `complete_round_replays_message_for_message_in_four_and_three_player`（完整重放）
- `imports_ranked_four_player_tenhou_json_with_real_calls_and_settlements`（真实牌谱对拍）
- `majsoul_protobuf_v210715_v0_and_json_produce_consistent_events`（雀魂牌谱）

### 4.5 额外验证（riichi-mahjong）

| 验证项 | 结果 |
|---|---|
| 500 局全量对局 | **500/500 成功，0 失败** |
| 单局耗时 | 0.90 ms（均 669 个交互步） |
| 同牌山两次运行 | **状态指纹完全一致** |
| 牌山注入 | `Wall::new(...)` 一等公民，无需 hack |
| 单座观测 | `EventTracker::for_seat(EAST)` 公开可用 |
| 窗口协议 | `NextStep::Choose { pending: SeatMap<bool> }` 直接给出「哪些座位必须响应」 |

---

## 5. 逐方案结论

### 方案 A：pyriichi（Python 全能）

**评级：可用但不推荐做主引擎**

**优势**

- Python 生态，零构建摩擦（`pip install` 即可）
- 规则完整：三种振听、六种流局、规则集配置、双响等都有
- B01 四项精确通过
- 特殊形（七对子 / 国士）可通过 `YakuChecker` 直接判定

**硬伤**

| 问题 | 影响 |
|---|---|
| **完整一局 3.7 秒** | 万局压测不可行；AI 自我对弈训练不可行 |
| **无法注入固定牌山**（`tileset` 无 setter） | 只能靠 `random.seed` 全局种子；且我实测注入自定义牌山会破坏宝牌指示牌结构 |
| **无外部玩家契约** | `PlayerView` / 仲裁窗口必须 100% 自研 |
| **宝牌需调用方自行计数**（`Yaku` 枚举里没有 DORA） | 赤宝牌 / 表宝牌 / 里宝牌都要自己算，易错 |
| 七对子 / 国士 的和牌分解返回空 | 计分路径需为特殊形单独写分支 |
| 版本 0.1.1，单作者 | 长期维护风险 |

### 方案 B：mahjong 算番库（Python）

**评级：不成立为主方案，但应保留为对拍基准**

- 算番（含赤宝牌、里宝牌、拔北）**32 µs，且 B01 精确通过**
- 向听 6.8 µs
- MIT 许可，社区成熟

但**完全没有对局流程**：无牌山、无摸打、无振听、无流局、无点数移动。
按计划书，方案 B 意味着「除算番外全部自研」——P1~P5 的工作量一点没省。

**建议用途**：作为**算番对拍的第三方基准**（三库互验），性价比很高。

### 方案 C：riichi-mahjong（Rust 全栈）

**评级：推荐作为主体**

**优势（逐条对应计划书痛点）**

| 计划书痛点 | 该库提供 |
|---|---|
| P1 发牌 + 可复现 | `Wall::new` / `Wall::from_tile_sequence`，调用方给牌山 |
| P2 状态机 | `Engine::next/submit/options/state` |
| **P3 契约 + 仲裁** | **`NextStep::Choose{pending}` + `ChoiceOptions` + `SubmitStatus`** |
| **观测隔离** | `EventTracker::for_seat` / `SeatObservation` |
| P4 判定 | 振听、流局、抢杠、双响、九种九牌、四杠散了全部覆盖 |
| P5 结算 | 整数结算 + 有理数顺位，17 项结算测试 |
| 规则集 | 18 个预设（雀魂/天凤/立直市/M-League/WRC/EMA…） |
| 生态 | mjai 协议 + Mortal 适配器 + 三平台牌谱解析 |
| 许可 | MIT / Apache-2.0 |
| 性能 | 万局压测 9 秒 |

**代价**

| 问题 | 影响 |
|---|---|
| 需要 Rust 工具链 | 本机需绕 4 个环境障碍（见 2 节） |
| 与 Python 生态隔断 | 界面/AI 若要 Python，需 FFI 或子进程/mjai 桥接 |
| 版本 0.1.0，单作者 | 需评估长期维护；好在 MIT 可自持 |
| API 有内部细节（`query` 模块私有） | 部分能力需走 `EventTracker` 而非直接查状态 |

---

## 6. 决策建议

### 6.1 推荐组合

```
主体引擎 : riichi-mahjong（Rust，MIT）
协议桥   : 内置 mjai JSONL（外部 AI 直接接）
对拍基准 : mahjong 2.3.0（Python，只用于算番互验）
原型/实验: pyriichi（Python，快速验证想法，不进生产）
```

### 6.2 三种情形的选择

| 你的约束 | 选择 |
|---|---|
| 想要最快跑通、能接受慢 | 方案 A + 自研契约 |
| 想留在 Python、且只要算番 | 方案 B（但工作量不会减少） |
| 想少写判定与契约代码、要万局压测 | **方案 C** |
| 想两者兼得 | 方案 C 做引擎 + mjai 桥接 Python 侧 AI/界面 |

### 6.3 决策要点（按权重）

| 权重 | 维度 | 结论 |
|---|---|---|
| ★★★ | 契约与仲裁是否现成 | C 独占 |
| ★★★ | 万局压测可行性 | C 独有（A 差 4000 倍） |
| ★★ | 确定性 / 固定牌山 | C 一等公民；A 需 hack |
| ★★ | 落地摩擦 | A 最低；C 需处理工具链 |
| ★★ | 长期维护风险 | 三者都是小项目，MIT 可自持 |
| ★ | 算番准确度 | 三者等价 |

---

## 7. 未验证项（诚实声明）

| 项 | 原因 |
|---|---|
| Mortal 实际对弈 | 需模型权重文件，本次未下载 |
| 真实天凤 / 雀魂牌谱重放 | 未准备真实牌谱样本（该库自带测试已覆盖，但我未独立复现） |
| riichi-mahjong 的 Web/UI 集成 | 属于后续开发内容，非选型验证范围 |
| pyriichi 特殊形的完整计分 | 仅验证了役判定可返回，未验证 `ScoreCalculator` 对空分解的处理 |
| 三库的**放铳/包牌**等边角 | 仅验证 riichi-mahjong 有对应测试，未逐一独立复核 |

---

## 8. 复现步骤

### Python 候选

```powershell
$py = 'C:\Users\PC\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py -m pip install --target D:\harnesstest\verify\vendor pyriichi mahjong
& $py -X utf8 D:\harnesstest\verify\t2_fixed.py     # B01 与役种覆盖
& $py -X utf8 D:\harnesstest\verify\t4_flow.py      # 对局流程与确定性
```

### Rust 候选

```powershell
$tmp = 'D:\harnesstest\verify\tmp'
$env:CARGO_HOME      = 'D:\harnesstest\verify\rust\cargo'
$env:RUSTUP_HOME     = 'D:\harnesstest\verify\rust\rustup'
$env:PATH            = "$env:CARGO_HOME\bin;C:\mingw64\bin;$env:PATH"
$env:TMP = $tmp; $env:TEMP = $tmp

cd D:\harnesstest\verify\rm_src\RiichiMahjong-main
cargo +stable-x86_64-pc-windows-gnu build --all-features
cargo +stable-x86_64-pc-windows-gnu test --all-features
cargo +stable-x86_64-pc-windows-gnu run --release --all-features --example b01
cargo +stable-x86_64-pc-windows-gnu run --release --all-features --example engine_stress
```

### 本次产出的验证脚本

| 文件 | 用途 |
|---|---|
| `verify\t2_fixed.py` | B01 四用例 + 役种覆盖（三库） |
| `verify\t3_probe.py` | pyriichi 特殊形 / 牌山注入 / 流程探测 |
| `verify\t4_flow.py` | pyriichi 对局压测与确定性 |
| `examples\b01.rs` | riichi-mahjong B01 四用例 |
| `examples\engine_stress.rs` | 500 局压测 + 确定性 |
| `examples\verify_extra.rs` | 性能 + 观测接口 |

---

## 9. 一句话总结

> **算番不是难点（三个库都对），难点是「契约 + 仲裁 + 规模验证」——
> 而这三样只有方案 C 现成具备。代价是要接受 Rust 工具链的一次性落地成本。**
