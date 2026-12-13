# 第二阶段需求设计

- 需求 ID：REQ-20261214-001
- 阶段：design_p2（第二阶段·代码级详细设计）
- 作者：req-designer-p2
- 输入：`clarification.md`（`34e1d378a9f9`，43 REQ / §4 范围外 21 / §7 NFR 16 类 / §8 冻结技术栈）、`design-p1.md`（`20c410896d00`，**v5**：43 FP / 68 TP / 12 MOD / 四条状态机 / DFX 七维）、`feasibility.md`（`391c2c23d244`）
- 技术栈来源：**澄清件 §8（需求提出人确认，Q-001 = B）**；无未评审偏离；模块/依赖/运行时版本与 §8 逐项一致（§1.2）
- 规模：**12 MOD / 131 文件 / 89 IF / 108 WB / 68 DTC**；FP 覆盖 43/43、TP 覆盖 68/68（§11 自查）
- **MOD 编号口径**：一阶段两位（`MOD-01`~`MOD-12`）↔ 本阶段三位（`MOD-001`~`MOD-012`），**一一对应、职责与依赖方向不变**
- 与一阶段的关系：**细化，不重做**。MOD 划分、四条状态机骨架与状态/事件文字、DFX 七维、Q-006 三档口径、ESC-001/002/003 全部保持
- **版本：v3**（评审 r1 的 F-028~F-035 一次性闭环）
  - v1：首版；v2：推翻 v1 的 A-7 假阴性、补 §1.3.1。
  - **v3（本轮）**：①**两处 ★ 裁定落文**——D-P2-01 = 方案 A（`Locked` 也执行 I1~I6），D-P2-02 定稿为 **`invariant.seq == accepted + locked`（`rejected` 不计数）**，全部分支句与「方案 B」路径按评审要求**移除**；②按 F-032 明确 `Rejected` **不产生 `invariant{}`、不推 `seq`、无 `failed` 守卫**，§7 节首措辞改为「`Accepted`/`Locked` 行」；③按 F-033 为 `CommittingAuto`/`CommittingFallback` **各补 8 行出口转移**（共 16 行）+ §7.6「每个非终态都有出口」可核验清单；④按 F-034 定死**唯一解析归属**（Python 只做 `validate_choice_shape` 帧形状校验 → `PROTOCOL_ERROR`；牌面解析与 `ILLEGAL_ACTION` 的产生层唯一 = **桥接进程**），新增 §3.7.1 错误码归属表；⑤按 F-029 **把 FP-035 承载恢复为 MOD-001**（与 P1 §3.2 一致）；⑥按 F-030/F-035 修正 §2 计数为可机械复算的 **131**，并说明 **F-139 = 预留号**。
  - **未动基线**：MOD 划分与依赖方向、四条状态机骨架、DFX 七维与 16 类 NFR、三档压测与 ESC-001 计时口径、ESC-002、ESC-003 的 R1~R7、**FP 43 / TP 68 / DTC 68 / WB 108** 的基数与编号、范围外 21 项 + 14 角度。

---

## 变更影响（门禁项；当前无打开中的 CR）

**结论：无既有业务代码受影响，全部为新建；无打开中的 CR（`req_status`：未关闭变更 0）。**

| 受影响条目 | 既有内容摘要（P1 v5） | 本阶段内容 | 兼容性 | 需回归的既有用例 |
|---|---|---|---|---|
| REQ（43 条） | 澄清件冻结验收基线 | 无变化 | 兼容 | 无（首次实现） |
| FP（43 个） | FP-001~FP-043 | 无增删；每个 FP 增补文件与 WB | 兼容 | 无 |
| MOD（12 个） | MOD-01~MOD-12 职责与依赖方向 | 无增删、无职责改写；编号三位化并落到文件（§2） | 兼容 | 无 |
| **FP-035 承载 MOD（v3 更正）** | P1 §3.2：FP-035 承载 = MOD-01 | **恢复为 MOD-001**（v2 误记到 MOD-011）；`scripts/golden_gen.py` 仍物理位于 `scripts/`（工具属性），但 **FP 承载归属 = MOD-001**，§2.1 / §11.1 / §5.2 / 本表四处同步（D-P2-10） | 兼容（回归 P1 口径） | REQ-801（TP-054） |
| **状态迁移计数口径（v3 定稿）** | P1 §8 TP-005：「校验执行次数 == 状态迁移次数」（未定迁移的计数式） | 定稿为 **`invariant.seq == accepted + locked`**，`rejected` 与只读请求均不计数（D-P2-02）；TP-005①/DTC-005/WB-037 同式 | 兼容（细化） | TP-005、TP-014、DTC-005、DTC-014、WB-037、WB-062 |
| 接口契约 | 桥接/WS 帧类型集、22 字段、11 个错误码 | 89 个 IF；错误码 13 个；**新增 §3.7.1 归属表**（谁产生/谁转发/谁展示）；`IF-B05.invariant` 允许 `null`；`IF-P11` 改为 `validate_choice_shape` | 兼容（细化） | TP-018/TP-020/TP-027/TP-033/TP-034/TP-044 |
| 状态机 | 会话/观战/复盘/机器座位四条 | 逐状态逐事件细化（68 行，P1 的 52 行逐字保留 + 16 行出口补齐） | 兼容（细化） | TP-010/TP-011/TP-015/TP-016/TP-017/TP-050 |
| 记录布局 | `data/records/<seed>/` 五文件 | 保持五文件；`events.jsonl` = 引擎 `RecordLine`；`settlement.json` 增 `replay_chain` | 兼容（细化，D-P2-03） | TP-051/TP-052/TP-060/TP-061 |
| 测试点 | TP-001~TP-068 | 无增删；每 TP 落 1 个 DTC | 兼容 | — |
| 复用资产（v2 更正保留） | P1 §3.3/§4.1 登记的 `examples/`、`tests/`、`verify/python/` | v2 已复核全部在盘，按 P1 原意**真实复用 18 项**（§5.2） | 兼容 | REQ-101/102/103/104/105、REQ-801/802，并用 `verify/results/*.txt` 对照 |

---

## 1. 设计范围与输入

### 1.1 输入文件与版本

| 输入 | 路径 | 版本/哈希 | 使用方式 |
|---|---|---|---|
| 澄清件 | `.requirements/REQ-20261214-001/clarification.md` | `34e1d378a9f9` | 43 REQ 判据、§4 范围外、§7 NFR、§8 技术栈、§6.4 错误与边界 |
| 一阶段设计 | `.requirements/REQ-20261214-001/design-p1.md` | v5·`20c410896d00` | FP/TP/MOD/状态机/DFX/压测口径的唯一上游 |
| 可行性 | `.requirements/REQ-20261214-001/feasibility.md` | `391c2c23d244` | C1~C10、5 项未实测假设 |
| 评审 r1 | `docs/REQ-20261214-001/reviews/design_p2_review-r1.md` | F-028~F-035 | 本版逐条闭环的输入 |
| 引擎源码 | `vendor/riichi-mahjong/` | v0.1.0，edition 2021，`rust-version 1.88`，features `full` | **只读**；每个 API 给 `文件:行号` |
| 引擎示例（复用） | `examples/{b01,engine_stress,verify_extra}.rs` | 60 / 167 / 62 行 | 复制改造（RA-1~RA-3） |
| 引擎测试（复用） | `tests/{replay_import,replay_parsers,replay_tracking,mortal_integration}.rs` | `Cargo.toml:63-77` | 原样复用（271 项基线） |
| 验证脚本（复用） | `verify/python/*.py`（7 个） | `t2_fixed.py` 224 行 | golden / 字段核对 / 历史对照（RA-5~RA-9） |
| 验证留档（复用） | `verify/results/*.txt`（7 个） | 历史输出 | 「原输出不变」对照基线（RA-18） |
| 比对基准 | `verify/vendor/mahjong/` | 2.3.0（离线） | golden 复算（REQ-801/802） |

### 1.2 技术栈落地（澄清件 §8，冻结）

| 技术项（§8 原文） | 冻结口径 | 本设计落点 | 偏离 |
|---|---|---|---|
| 主体引擎 | `riichi-mahjong`（Rust，vendor 源码，features `full`） | `engine-bridge/Cargo.toml` path 依赖 + `features=["full"]`（F-001） | 无 |
| 编译目标 | **必须显式 `+stable-x86_64-pc-windows-gnu`** | F-140 固化；`CARGO_TARGET_DIR=D:\majiang\.build\target` | 无 |
| 会话/服务层 | Python 3.12，**仅标准库**（`http.server` + 手写 RFC6455 + `json` + `subprocess` + `threading`/`asyncio`） | `src/rimj/**` import 白名单断言（F-106）；**禁** fastapi/uvicorn/websockets/pydantic/anyio | 无 |
| 桥接 | mjai JSONL 子进程 stdio | F-003 行循环 + `rimj/bridge/*`；记录行复用 `record::codec` | 无 |
| 前端 | 纯 HTML/CSS/JS，无框架，CSS 画牌 | `web/{index.html,app.js,board.js,tiles.css,layout.css}` | 无 |
| 引擎树 | `vendor/**` 零写入 | 产物落 `.build/`；F-108 目录 diff 断言 | 无 |
| Rust 依赖 | 不新增 crates.io 依赖 | 只用缓存内既有 `serde`/`serde_json`/`sha2` | 无 |
| 预设 | 默认 `majsoul`（四人半庄） | `GameConfig::majsoul(...)`（`rules/presets.rs:444`） | 无 |

### 1.3 关键决策登记（D-P2-01~D-P2-10，**全部已定，无 ★ 待确认项**）

| 编号 | 决策 | 依据 | 状态 |
|---|---|---|---|
| D-P2-01 | **`Locked` 也执行 I1~I6 全量校验并上报 `invariant{}`**（方案 A）。会话层在 `status=locked` 时**只读 `failed`**，且**不以 `Locked` 触发重试/降级/窗口结算、不改 `commit_seq`、不写结算**（W3 全部语义保留）。**P1 §5.2.1 括注「Locked 属于已锁定未结算，不做校验判定」按 ESC-001 读作「不以 `Locked` 触发重试/降级/窗口结算」，不是「不校验」；该括注已被 ESC-001 取代。**「方案 B（`Locked` 跳过校验）」**已否决，不得实施** | 评审 r1 两评审人一致裁定（方案 A）；ESC-001 为真人裁决，优先级高于 P1 括注；`flow.rs:159-173` 显示 `lock_response` 成功即产生 `GameChange::ResponseLocked`（`:162-164`），属真实状态迁移，符合 REQ-105「每次状态迁移后」字面 | **已裁定（评审 r1）** |
| D-P2-02 | **「状态迁移次数」＝引擎实际应用并改变状态的提交次数 ＝ `accepted + locked`**；`invariant.seq` 与之 1:1 递增。**`rejected` 不计入**（引擎未改变状态，故不产生校验）；`ping/view/options/snapshot/replay` 等只读请求不计入。**另一读法「= `submit` 次数」不采用**：它把被拒提交计入，与 REQ-105「每次状态迁移后」字面不一致；且 W4 重试会产生 `rejected`（TP-014 正是该场景），按 `submit` 计数会把正常对局误判为「校验次数少于迁移次数」 | 评审 r1 裁决口径（TP-005 可判定性 + REQ-105 字面）；ESC-001 明确「不改 REQ-105 措辞」 | **已定稿（评审 r1）** |
| D-P2-03 | `events.jsonl` = 引擎 `RecordLine` JSONL（首行 `header`，其后 `message_received`/`message_processed` 双行对），由 `record::codec::encode_line` 逐行产出；`settlement.json` 增 `replay_chain{algo,tip,steps[]}` 作为独立于重放路径的篡改证据 | REQ-901/903 + REQ-703 需第二证据源；`record/codec.rs:49,68,87` | 已定（细化） |
| D-P2-04 | **上行选择的解析归属唯一 = 桥接进程**（`engine-bridge`）。Python 侧只做 **`validate_choice_shape`（帧形状校验）**：`type/window/seat_token` 存在性、`choice_index`/`action` 至少一个、`action` 长度 ≤64 且无控制字符、`choice_index` 为整数——失败抛 `PROTOCOL_ERROR`，**不解析牌面、不判定合法性、不抛 `ILLEGAL_ACTION`**。牌面解析（`dahai 3p` → `Action::Discard`）与非法动作判定**全部在桥接**：①`actparse` 无法把串映射为任何引擎 `Choice`（如 `dahai 9z`）→ 桥接回 `ILLEGAL_ACTION{reason:"unmappable"}`，**不调用引擎、不产 `invariant{}`、不推 `seq`**；②引擎判定不在合法集（`Rejected(IllegalChoice)`）→ 桥接上报 `step.reject` | 评审 r1 F-034（唯一解析归属）+ 澄清件 §6.4（`dahai 9z` 期望 `ILLEGAL_ACTION`）+ 强化 U6（牌身份只在 Rust） | **已定稿（评审 r1）** |
| D-P2-05 | `wall_from_seed` 落 `wallgen.rs`，PRNG 复刻 `benches/algorithm_perf.rs:40-68` 的 `SplitMix64`+`below`+`shuffle`；**不沿用** `engine_stress.rs:11-24` 的 LCG | REQ-201；不引入新依赖 | 已定（细化） |
| D-P2-06 | 复盘视图 = 按 `events.jsonl` 重放到第 n 步 → `project_state`，不落盘视图；`N` = `message_processed` 行数 | REQ-703 + `record/validate.rs:739` | 已定（细化） |
| D-P2-07 | 定时器用单线程最小堆（`heapq`）+ 一条定时线程 | 避免线程爆炸；三档可精确排序 | 已定（细化） |
| D-P2-08 | `replay_chain` 按步 O(1) 摘要 | §8.2 预算 | 已定（细化） |
| D-P2-09 | **`Rejected` 提交的处理契约**：不产生 `invariant{}`（`step.invariant = null`）、不推 `invariant.seq`、不改变引擎状态、**无 `failed` 守卫**（该次不存在校验）；会话按 W4 处理（记录错误码 → 重试 1 次 → 取 `choices[0]`）。因此「`rejected` ∧ `failed != null`」这一组合**由构造不可达**，测试以 `step.invariant == null` + `seq` 不变作反向断言 | 评审 r1 F-032（二选一，取「有意豁免 `Rejected`」分支）+ D-P2-02 的计数口径 | **已定稿（评审 r1）** |
| D-P2-10 | **FP-035 承载 MOD 恢复为 MOD-001**（v2 曾误记 MOD-011）：`scripts/golden_gen.py`（F-148）与 `tests/fixtures/mjai/*`（F-137）物理位于工具目录，但 **FP 承载归属 = MOD-001**（golden 复算属引擎侧判定一致性职责，与 P1 §3.2 一致）；§2.1 / §11.1 / §5.2 / 变更影响表四处同步 | 评审 r1 F-029（取「恢复 MOD-001」方案，改动最小） | **已定（v3 更正）** |

### 1.3.1 D-P2-01 裁定结果与实现要点（单一路径，**方案 B 已否决**）

| 口径项 | 裁定后的唯一实现（方案 A） |
|---|---|
| `step.invariant` 是否出现于 `Locked` 回执 | **是**（`failed` 通常 `null`；真违规时非 `null`） |
| `invariant.seq` 递增时机 | 仅 `accepted` 与 `locked` 各 +1；`rejected`、`ping/view/options/snapshot/replay` **0 次**（D-P2-02） |
| 「迁移次数」定义 | `accepted + locked` 次数（与 `seq` 恒等） |
| `[invariant]` 日志行数 | == `accepted + locked` 次数 |
| TP-005① 断言 | `invariant.seq == accepted 次数 + locked 次数`（一次运行内逐局累计相等） |
| DTC-005 断言 | 同上；**并额外构造 1 次 `rejected`（W4 重试路径），断言该次 `step.invariant == null` 且 `seq` 不变**（防误判证据） |
| WB-037 断言 | `seq == accepted + locked`；`checked` 恒 6 项；无早退 |
| §7.1 对应行 | `Committing{seat}` 的 `submit_result(Locked)` 行守卫固定 ②`failed==null`；同时保留 W3 全部语义（不重试、不降级、不改 `commit_seq`、不写结算） |
| 实现改动量 | 0（本设计当前即按此写）；F-006 只在 `Ok(Accepted/Locked)` 路径调用 `check_all` |
| 残余风险 | 无「状态已变但未校验」窗口；`Locked` 期间若违规同样当步转 `Failed` |

> **方案 B（`Locked` 跳过校验）已否决、不得实施**（评审 r1 两位评审人一致意见）。全文无任何 `方案 B` 分支句。

### 1.4 设计假设与开发首件实测点（承接 P1 §1.4）

| 编号 | 假设 | 若不成立的影响 | 开发首件验证点 | 回退 |
|---|---|---|---|---|
| A-1~A-6 | 同 P1 §1.4（GNU 目标、TMP 可写、vendor 指纹可算、网络、版本字符串、**每步全量校验后单局仍 <2ms**） | 同 P1 | 同 P1（M0 `req_verify`） | 同 P1（A-6 超支按 §1.5 提请重裁，不放宽） |
| A-7 | `vendor/…/examples/{b01,engine_stress,verify_extra}.rs`（60/167/62 行）、`tests/*.rs`（4 个 `[[test]]`）、`verify/python/*.py`（7 个）、`verify/results/*.txt`（7 个）**全部在盘可直接复用**（§4.2）；假设可在 **vendor 零写入**前提下复用＝「复制到自有工程后改造」 | 若某复用必须原地改 vendor（如往 vendor `Cargo.toml` 加 `[[example]]`），会破坏 C5 指纹、使 REQ-102 基线失效 | M0：复制改造后跑 F-024/F-025/F-026/F-148，`git status vendor/ verify/` 必须为空 | 改为「在 `engine-bridge/` 内自建同名 example 并保持算法等价」，并登记为偏离提请评审 |
| A-8 | `benches/fixtures/{ron,sanma,kan-riichi-pon}.jsonl` 是合法 `RecordLine` JSONL，可被 `record::decode_jsonl` 解析 | REQ-804 夹具来源失效 | M0：`example case_runner` 解析三份夹具并跑通 | 用 `wanju_stress` 自生成用例替代 |
| A-9 | `benches/algorithm_perf.rs:40-68` 的 `SplitMix64/below/shuffle` 可复刻 | `wall_from_seed` 需另定 PRNG（须评审） | M0：对 `seed=0x6d61686a6f6e6701` 断言前 8 个输出固定值 | 显式记录 PRNG 常量表并由评审确认 |
| A-10 | `verify/python/t2_fixed.py:222` 硬编码输出到 `verify/results/t2_out.txt`；该目录**存在且可写**（7 个历史输出） | 直接复用会覆盖既有验证留档（RA-18 基线被破坏） | M0：`golden_gen.py --json data/golden` 跑完核对 `verify/results/*` 的 mtime 与内容未变 | 输出到 `data/golden/`，需历史对照时显式 `--also-write-legacy` |

### 1.5 与一阶段的口径保持声明

1. **不推翻**：12 MOD 职责/依赖；四条状态机状态集与事件文字；DFX 七维；Q-006 三档门槛（10000 局 <2ms / 1000 局 P95 <50ms / 100 局 0 失败）。
2. **ESC-001**：每次状态迁移后由 `engine-bridge/src/invariants.rs` 全量执行 I1~I6，不降频、不抽样、不分级；计时口径含校验开销；超 2ms 带「局数/均值/P95/I1~I6 逐项耗时」提请重裁，不得自行放宽。**迁移次数按 D-P2-02 = `accepted + locked`。**
3. **ESC-002**：无「真人断线 60s 自动摸切」；真人 300s（270s 提示、到点自动摸切）；断线不单独计时、重连同 300s 口径、按已耗时扣减不重置；超窗重连只重发视图、旧窗口动作判 `STALE_WINDOW`；**不引入座位接管**。
4. **ESC-003（职责级单源门禁）**：`invariant{}` 只能由 `engine-bridge/src/invariants.rs` 产出；`rimj/**` **不产出/不覆盖/不放行**、**不判断** `failed`、**不参与放行裁决**；`recheck.py` 仅做 REQ-803 的 I1~I5 交叉校验（只读公开聚合量、只告警不写回、`mode=visible`）。**统一措辞**：`rimj.session` **不参与放行裁决、只按桥接结论执行中止**。**上行解析归属见 D-P2-04（产生层唯一 = 桥接）**。

---

## 2. 模块与文件清单

### 2.1 模块清单（12 个；MOD 划分与 P1 完全一致）

| ID | 路径 | 职责 | 对应FP |
|---|---|---|---|
| MOD-001 | `engine-bridge/`（Rust crate `riichi-bridge`） | 引擎宿主：窗口原语、**每步 I1~I6 全量校验（唯一实现）**、座位投影、快照、记录行、指纹、**上行解析与合法性判定（D-P2-04）**、**golden 复算职责（FP-035 承载）**（P1 的 MOD-01） | FP-002、FP-003、FP-004、FP-005、FP-006、FP-007、FP-008、FP-009、FP-012、FP-013、FP-014、FP-019、FP-033、FP-035、FP-036、FP-038、FP-040、FP-041 |
| MOD-002 | `src/rimj/bridge/` | 行协议、子进程启停/健康检查（**不自动重启**）、`invariant{}` 只读转发（MOD-02） | FP-023、FP-041 |
| MOD-003 | `src/rimj/session/` | 窗口循环、多座位仲裁、计时、断线、恢复、上帝视角让座；**只按桥接结论执行中止**（MOD-03） | FP-007、FP-008、FP-009、FP-010、FP-011、FP-019、FP-024、FP-032、FP-039、FP-041、FP-042 |
| MOD-004 | `src/rimj/view/` | UIModel 附加、观战/上帝/复盘视图组装、遮蔽占位（MOD-04） | FP-012、FP-015、FP-027、FP-031、FP-033 |
| MOD-005 | `src/rimj/server/` | HTTP 静态 + 复盘路由 + RFC6455 帧层 + 令牌/窗口校验（MOD-05） | FP-016、FP-017、FP-018、FP-020、FP-030、FP-033、FP-042 |
| MOD-006 | `src/rimj/bots/` | 随机/启发式/外部子进程三种决策方（MOD-06） | FP-021、FP-022、FP-023 |
| MOD-007 | `src/rimj/records/` | 落盘布局、复盘读回、隐私白名单扫描（MOD-07） | FP-033、FP-034、FP-040、FP-042、FP-043 |
| MOD-008 | `src/rimj/contracts/` | 帧契约、错误码表、22 字段白名单、schema 版本（叶子）（MOD-08） | FP-012、FP-013、FP-020、FP-028、FP-043 |
| MOD-009 | `src/rimj/invariants/` | REQ-803 I1~I5 交叉校验（`mode=visible`）、指纹、`invariant{}` 计数转发（MOD-09） | FP-037、FP-041 |
| MOD-010 | `web/` | 9 分区、CSS 画牌、交互、观战条、时间轴、自检页（MOD-10） | FP-025、FP-026、FP-027、FP-028、FP-029、FP-030、FP-031、FP-034 |
| MOD-011 | `scripts/`、`tests/`、`.build/` | 环境固化、构建、压测、哈希锁定、测试资产（**golden 脚本为工具提供方，FP-035 承载不在此**）（MOD-11） | FP-001、FP-004、FP-016、FP-036、FP-037、FP-038、FP-039、FP-043 |
| MOD-012 | `src/rimj/main.py`、`config.py`、`telemetry/` | 参数、路径、阶段日志、启动自检（组装方）（MOD-12） | FP-016、FP-039、FP-042、FP-043 |

### 2.2 MOD-001 文件清单（Rust `engine-bridge`，30 文件）

| 文件编号 | 路径 | 职责 | 对应FP |
|---|---|---|---|
| F-001 | `engine-bridge/Cargo.toml` | crate 元数据；path 依赖 vendor（`features=["full"]`）；依赖仅 `serde`/`serde_json`/`sha2`；七个 `[[example]]` | FP-002、FP-004、FP-005 |
| F-002 | `engine-bridge/src/lib.rs` | 库根：模块声明与 `pub use` | FP-005 |
| F-003 | `engine-bridge/src/main.rs` | stdio 行循环：读一行 → 解析 → 派发 → 写一行；`BufWriter` + 显式 `flush` | FP-007、FP-012 |
| F-004 | `engine-bridge/src/protocol.rs` | 请求/响应帧 `serde` 结构；`deny_unknown_fields`；单行 ≤4KB 校验 | FP-020 |
| F-005 | `engine-bridge/src/driver.rs` | 窗口原语 `next/options/submit`；`Locked` 语义；`pending` 重算；幂等键（骨架取自 `examples/engine_stress.rs:38-115`） | FP-007、FP-008、FP-009 |
| F-006 | `engine-bridge/src/invariants.rs` | **REQ-105 每步 I1~I6 全量校验唯一实现** + `seq`（仅 accepted/locked +1，D-P2-02）+ 逐项 µs + `InvariantReport` | FP-004、FP-005 |
| F-007 | `engine-bridge/src/wallgen.rs` | `wall_from_seed`（SplitMix64+shuffle）、`round_seed`、`tile_sequence`、显式序列校验 | FP-006 |
| F-008 | `engine-bridge/src/project.rs` | `PlayerViewV1`（22 字段）/`GodViewV1` 组装：只调 `EventTracker::for_seat`/`project_state` | FP-012、FP-013、FP-014 |
| F-009 | `engine-bridge/src/snapshot.rs` | 快照捕获/校验/恢复（`Engine::from_state`）+ 状态摘要 | FP-041 |
| F-010 | `engine-bridge/src/record_out.rs` | `RecordLine` 产出（`encode_line`）、`replay_chain` 步摘要、结算片段 | FP-040、FP-041 |
| F-011 | `engine-bridge/src/actparse.rs` | **上行解析唯一归属（D-P2-04）**：`choice_text`/`choice_index` → 引擎 `Choice`；无法映射 → `ActParseError::Unmappable` → `ILLEGAL_ACTION{reason:"unmappable"}`（不调引擎、不产 `invariant`、不推 `seq`） | FP-009、FP-019 |
| F-012 | `engine-bridge/src/errors.rs` | 桥接错误码枚举与 `detail` 文案 | FP-020 |
| F-013 | `engine-bridge/src/clock.rs` | µs 计时与分位数收集（P50/P95） | FP-004、FP-039 |
| F-014 | `engine-bridge/tests/invariants_inject.rs` | I1~I6 六项越界注入 → 当步断言失败 | FP-005 |
| F-015 | `engine-bridge/tests/invariants_count.rs` | `invariant.seq == accepted + locked`；`rejected` 不 +1；六项全跑 | FP-005 |
| F-016 | `engine-bridge/tests/driver_locked.rs` | `Locked` → break → 同窗口继续 / 窗口变化 / AwaitWall / Finished 四分支 | FP-007 |
| F-017 | `engine-bridge/tests/window_and_idempotency.rs` | `WrongWindow`→`STALE_WINDOW`；`AlreadyLocked`；幂等键；**`Rejected` 不产 `invariant`** | FP-008、FP-019 |
| F-018 | `engine-bridge/tests/wallgen_seed.rs` | 同 seed 同牌山、异 seed 异、边界 seed、136 长度、赤五 | FP-006 |
| F-019 | `engine-bridge/tests/project_isolation.rs` | 22 字段双向相等；V1/V2/V3；`invariant{}` 不入 view | FP-012、FP-013 |
| F-020 | `engine-bridge/tests/snapshot_and_record.rs` | 快照往返、`validate_snapshot_fields` 失败、chain 摘要、`decode_jsonl_recovering_tail` | FP-040、FP-041 |
| F-021 | `engine-bridge/tests/protocol_frames.rs` | 帧解析/拒未知字段/超长行/错误码映射 | FP-020 |
| F-022 | `engine-bridge/tests/b01_majsoul.rs` | B01 四用例精确断言（移植自 `examples/b01.rs`，预设改 majsoul） | FP-002 |
| F-023 | `engine-bridge/tests/stdio_e2e.rs` | 起进程走 `new→wall→submit×N→Finished` 全链路 | FP-007、FP-024 |
| F-024 | `engine-bridge/examples/b01_majsoul.rs` | B01 四用例可执行回归：复制 `examples/b01.rs` 后改造（`tenhou`→`majsoul`，`println!`→断言） | FP-002 |
| F-025 | `engine-bridge/examples/wanju_stress.rs` | 10000 局压测：复制 `examples/engine_stress.rs` 后改造（500→10000、指纹 SHA-256、接入 `invariants.rs`、输出 P50/P95 与逐项 µs） | FP-003、FP-004、FP-005 |
| F-026 | `engine-bridge/examples/speed_probe.rs` | 性能探针：复制 `examples/verify_extra.rs` 后改造 | FP-004 |
| F-027 | `engine-bridge/examples/replay_ref.rs` | 独立二进制：读 `events.jsonl` → `verify_replay` → 输出第 n 步 22 字段视图（U4 参照） | FP-033 |
| F-028 | `engine-bridge/examples/case_runner.rs` | REQ-804 用例独立运行（固定牌山+期望合法集 / 非法动作+期望错误码） | FP-038 |
| F-029 | `engine-bridge/examples/determinism_check.rs` | 同 `(seed,rules,actions)` 重放 100 次、输出 100 指纹（改造自 `engine_stress.rs:129-138`） | FP-003 |
| F-030 | `engine-bridge/examples/sample_compare.rs` | REQ-802 抽样 ≥200 例用例生成与逐例输出（供 golden 比对） | FP-036 |

### 2.3 MOD-002~MOD-009、MOD-012 文件清单（Python `src/rimj/`，36 文件，仅标准库）

| 文件编号 | 路径 | 职责 | 对应FP |
|---|---|---|---|
| F-040 | `src/rimj/__init__.py` | 包标识与 `__version__`；不 import 子模块 | — |
| F-041 | `src/rimj/main.py` | 组装方：参数 → 环境自检 → 建 `Match` → 起 `ThreadingHTTPServer` → 五行启动日志 | FP-016 |
| F-042 | `src/rimj/config.py` | `Config` + `parse_argv` + `validate` + 默认值表 | FP-016 |
| F-043 | `src/rimj/telemetry/log.py` | 十一条阶段标记日志，JSONL 落 `data/logs/` | FP-042 |
| F-044 | `src/rimj/telemetry/metrics.py` | `commit_seq`/`invariant_seq`/P50/P95 收集，`/healthz` 取值 | FP-039 |
| F-045 | `src/rimj/contracts/messages.py` | 上/下行帧解析与构造；`StepReceipt`（frozen dataclass；`invariant` 可为 `null`；`failed` 只读） | FP-012、FP-020 |
| F-046 | `src/rimj/contracts/errors.py` | 错误码表（13 应用码 + 5 关闭码）+ §3.7.1 归属元数据（owner/forwarders/presenter） | FP-020、FP-043 |
| F-047 | `src/rimj/contracts/view_schema.py` | `VIEW_FIELDS`（22 名唯一真相）、`validate_view`、`assert_schema_version` | FP-012、FP-013 |
| F-048 | `src/rimj/contracts/actions.py` | **`validate_choice_shape`（仅帧形状校验 → `PROTOCOL_ERROR`）** + `action_labels`；**不解析牌面、不判合法性、不抛 `ILLEGAL_ACTION`（D-P2-04）** | FP-015、FP-028 |
| F-049 | `src/rimj/bridge/client.py` | 行协议：`request(msg,timeout_ms)`（`id` 关联 + 单飞锁）、`invariant_seq` 跟踪 | FP-023、FP-041 |
| F-050 | `src/rimj/bridge/lifecycle.py` | 子进程启动/探活/心跳（500ms `ping`、2s 超时）/EOF（**不自动重启**） | FP-023 |
| F-051 | `src/rimj/bridge/frames.py` | 帧常量与字段校验（方向、必填键、长度上限） | FP-020 |
| F-052 | `src/rimj/session/match.py` | 会话主循环 `start/advance/on_choose/on_timeout/_gate`；**`Accepted`/`Locked` 守卫顺序 ①status ②failed ③next.kind；`Rejected` 无②（D-P2-09）** | FP-007~FP-011、FP-024 |
| F-053 | `src/rimj/session/window.py` | 窗口状态与 `pending` 重算（绝不缓存）；`Locked` 后座位排除集；`STALE_WINDOW` 判定 | FP-007、FP-019 |
| F-054 | `src/rimj/session/seats.py` | 座位表、令牌绑定、连接绑定、`Paused/godmode` 标记 | FP-011、FP-018、FP-032 |
| F-055 | `src/rimj/session/timers.py` | 单线程最小堆定时器（300s/270s/3s），`arm/cancel/remaining` | FP-010、FP-011 |
| F-056 | `src/rimj/session/recovery.py` | 未完成快照探测、恢复流程、指纹复核、失败转 `Failed` | FP-041 |
| F-057 | `src/rimj/session/godmode.py` | 让座锁（不可逆）、`GOD_MODE_SEATED` 判定、留痕回调 | FP-032、FP-042 |
| F-058 | `src/rimj/view/ui_model.py` | `{view, legal_actions, action_labels, can_undo(恒 False), hint}` | FP-015 |
| F-059 | `src/rimj/view/spectator.py` | 跟随/上帝/复盘三视图组装；横幅文案 | FP-031、FP-033 |
| F-060 | `src/rimj/view/masking.py` | `concealed_count` 遮蔽占位（不含真实牌） | FP-031 |
| F-061 | `src/rimj/server/http_static.py` | 静态服务：MIME、路径穿越阻断、`/healthz` | FP-016 |
| F-062 | `src/rimj/server/ws_frame.py` | RFC6455：握手 accept、帧解析（掩码/分片/控制帧/长度三档）、`encode`、关闭码 | FP-017 |
| F-063 | `src/rimj/server/ws_server.py` | 连接生命周期、广播、单连接异常隔离（1002/1003/1007/1009/1011） | FP-017、FP-020 |
| F-064 | `src/rimj/server/router.py` | 路由表（`/`、`/healthz`、`/replay/list`、`/replay/{seed}[?step]`）；405/404/403 | FP-016、FP-033 |
| F-065 | `src/rimj/server/auth.py` | 座位令牌签发/校验（`secrets.token_urlsafe`，绑定 seat + 进程内随机盐） | FP-018 |
| F-066 | `src/rimj/bots/random_bot.py` | 只在 `choices` 中均匀随机取 | FP-021 |
| F-067 | `src/rimj/bots/heuristic_bot.py` | 向听+有效牌+立直/防守；只用 `legal`/`hint` | FP-022 |
| F-068 | `src/rimj/bots/external.py` | mjai JSONL 子进程决策方；`reply_timeout=3s`；EOF → 故障事件 | FP-023 |
| F-069 | `src/rimj/bots/registry.py` | `make(kind,seat)`；`human` 走会话占位实现 | FP-021、FP-022 |
| F-070 | `src/rimj/records/writer.py` | 追加 `events.jsonl`、`flush` 失败即 `RECORD_WRITE_FAILED`、`settlement/snapshot` 原子替换、`godmode.jsonl` | FP-040、FP-042 |
| F-071 | `src/rimj/records/reader.py` | `list_matches`（只列三件齐全）、`load(seed)`、尾行恢复 | FP-033、FP-041 |
| F-072 | `src/rimj/records/replay.py` | 复盘游标、跳转、逐字段比对、`REPLAY_MISMATCH` 定位 | FP-033、FP-034 |
| F-073 | `src/rimj/records/privacy.py` | 白名单扫描（字段名 + 值形态） | FP-043 |
| F-074 | `src/rimj/invariants/recheck.py` | **REQ-803** I1~I5 交叉校验（`mode=visible`，I3 可见牌计数版）；`recheck_*` 独立命名空间 | FP-037 |
| F-075 | `src/rimj/invariants/fingerprint.py` | 视图/状态摘要（与桥接 `state_fp` 对账），只计算不裁决 | FP-037、FP-041 |

### 2.4 MOD-010 文件清单（前端 `web/`，6 文件）

| 文件编号 | 路径 | 职责 | 对应FP |
|---|---|---|---|
| F-080 | `web/index.html` | 9 分区骨架；观战条与时间轴挂载点 | FP-026、FP-031 |
| F-081 | `web/app.js` | WS 客户端、上行构造、`parseView` 版本校验（V5）、快捷键、二次确认、时间轴、模式切换 | FP-027、FP-028、FP-030、FP-031、FP-034 |
| F-082 | `web/board.js` | 手牌/摸牌/副露/牌河/宝牌/点数渲染（全部来自 22 字段） | FP-027、FP-029 |
| F-083 | `web/tiles.css` | 34 牌 + 赤宝纯 CSS；`48×64px`；底色 `#F5F2E8` | FP-025 |
| F-084 | `web/layout.css` | 1280×800 九分区栅格（不重叠、不溢出） | FP-026 |
| F-085 | `web/selftest.html` | 浏览器自检页：U2/V5/九分区不重叠/快捷键 → JSON 结果 | FP-013、FP-025、FP-026 |

### 2.5 MOD-011 文件清单（`tests/` 与 `scripts/`，**59 文件**）

| 文件编号 | 路径 | 职责 | 对应FP |
|---|---|---|---|
| F-090 | `tests/unit/test_ws_frame_handshake.py` | 握手 `Sec-WebSocket-Accept` | FP-017 |
| F-091 | `tests/unit/test_ws_frame_masking.py` | 掩码校验（未掩码 → 1002） | FP-017 |
| F-092 | `tests/unit/test_ws_frame_fragmentation.py` | 分片/控制帧交错 | FP-017 |
| F-093 | `tests/unit/test_ws_frame_close.py` | 关闭握手与关闭码 | FP-017 |
| F-094 | `tests/unit/test_ws_frame_oversize.py` | 长度三档与 >1MB → 1009 | FP-017 |
| F-095 | `tests/unit/test_ws_frame_binary.py` | 二进制帧解析 + 协议层 1003 | FP-017 |
| F-096 | `tests/unit/test_view_schema.py` | 22 字段双向相等/版本/无 `invariant` | FP-012 |
| F-097 | `tests/unit/test_errors_table.py` | 错误码表完整性、文案、终止性、`code_for`、**§3.7.1 归属元数据完整** | FP-020、FP-043 |
| F-098 | `tests/unit/test_actions.py` | **上行串形状检查**（非空/长度/字符集/至少一个通道 → `PROTOCOL_ERROR`）；**牌面解析与 `ILLEGAL_ACTION` 不在本层（D-P2-04）** | FP-028 |
| F-099 | `tests/unit/test_timers.py` | 三档定时、270 提示、剩余时间、边界 | FP-010 |
| F-100 | `tests/unit/test_ui_model.py` | `can_undo` 恒 False、`hint` 开关不改 legal | FP-015 |
| F-101 | `tests/unit/test_replay_cursor.py` | `[n/N]` 边界、首末禁用 | FP-034 |
| F-102 | `tests/unit/test_records_writer.py` | 追加/flush 失败/原子替换/chain | FP-040 |
| F-103 | `tests/unit/test_privacy.py` | 白名单扫描命中与未命中 | FP-043 |
| F-104 | `tests/unit/test_auth.py` | 伪造/缺失/他人令牌 | FP-018 |
| F-105 | `tests/unit/test_config.py` | 参数解析、默认值、非法值 | FP-016 |
| F-106 | `tests/isolation/test_layering.py` | 分层 import 图 + 标准库白名单（禁 5 个第三方） | FP-020 |
| F-107 | `tests/isolation/test_web_refs.py` | `web/**` 标识符黑名单（U6） | FP-027 |
| F-108 | `tests/isolation/test_project_boundary.py` | `project.rs` 不含 `GameState` 字段访问 + `vendor/**`/`verify/**` 零写入 diff | FP-014 |
| F-109 | `tests/isolation/test_invariant_single_source.py` | **职责级单源门禁 R1~R7**（§12.5） | FP-005、FP-037 |
| F-110 | `tests/isolation/test_v1.py` | V1 不含他家手牌 | FP-013 |
| F-111 | `tests/isolation/test_v2.py` | V2 不含牌山/顺序 | FP-013 |
| F-112 | `tests/isolation/test_v3.py` | V3 不含他家听牌与振听 | FP-013 |
| F-113 | `tests/isolation/test_v4.py` | V4 跟随视角遮蔽 | FP-013 |
| F-114 | `tests/isolation/test_v5.py` | V5 版本不符拒绝解析 | FP-013 |
| F-115 | `tests/isolation/test_u1.py` | U1 下发数据无牌山/他家手牌 | FP-027 |
| F-116 | `tests/isolation/test_u2.py` | U2 跟随遮蔽 | FP-031 |
| F-117 | `tests/isolation/test_u3.py` | U3 上帝视角不可提交 | FP-032 |
| F-118 | `tests/isolation/test_u4.py` | U4 复盘跳转逐字段一致（首/中/末） | FP-033 |
| F-119 | `tests/isolation/test_u5.py` | U5 非法动作局面不变 | FP-028 |
| F-120 | `tests/isolation/test_u6.py` | U6 界面不引用引擎内部对象 | FP-027 |
| F-121 | `tests/integration/test_session_flow.py` | 会话主流程与守卫顺序（含 `Rejected` 无②） | FP-024、FP-007 |
| F-122 | `tests/integration/test_multi_claim.py` | 双响/三响（读预设取值，不硬编码） | FP-008 |
| F-123 | `tests/integration/test_godmode.py` | 让座不可逆 + 留痕 | FP-032、FP-042 |
| F-124 | `tests/integration/test_reconnect.py` | 300s 内重连逐字段一致 / 超窗只重发视图 | FP-011、FP-030 |
| F-125 | `tests/integration/test_recovery.py` | 强杀后人工重启恢复、无半更新 | FP-041 |
| F-126 | `tests/integration/test_record_fail.py` | 记录写失败 → `Failed`、非 0 退出 | FP-040 |
| F-127 | `tests/integration/test_bridge_crash.py` | 桥接 EOF → `Failed`、不自动重启 | FP-023、FP-041 |
| F-128 | `tests/integration/test_http_and_replay_routes.py` | `/replay/list`、`/replay/{seed}[?step]`、405/404 | FP-033 |
| F-129 | `tests/integration/test_link_100.py` | 链路 100 局 0 失败 | FP-039 |
| F-130 | `tests/integration/test_bots.py` | 三类机器座位 500 局 0 失败 | FP-021、FP-022 |
| F-131 | `tests/perf/test_session_1000.py` | 会话层 1000 局、P50/P95 | FP-039 |
| F-132 | `tests/perf/test_record_volume.py` | 单局记录 <1MB、目录体积 | FP-040 |
| F-133 | `tests/consistency/__main__.py` | REQ-804 独立运行入口（退出码 0） | FP-038 |
| F-134 | `tests/consistency/cases.py` | 用例集（固定牌山+期望合法集 / 非法动作+期望错误码） | FP-036、FP-038 |
| F-135 | `tests/fakes/fake_bridge.py` | 回放预录 JSONL（含 `invariant{}` 与 `invariant:null` 两种），测试不依赖 Rust 构建 | FP-007 |
| F-136 | `tests/fakes/fake_ws.py` | 原始字节级 WS 客户端（打帧层） | FP-017 |
| F-137 | `tests/fixtures/mjai/*.jsonl` | 夹具：复制 `benches/fixtures/*.jsonl` + 自生成（FP 归属 MOD-001，物理在 MOD-011 目录，见 D-P2-10） | FP-035、FP-038 |
| F-138 | `tests/conftest.py` | 路径注入、临时记录目录、超时夹具 | — |
| F-139 | 预留号（不分配文件） | 预留给后续 `tests/checks/` 扩展；**全文对 F-139 零引用**，编号连续性由 §2.6 换算式核对 | — |
| F-140 | `scripts/env.ps1` | 固化 `CARGO_HOME/RUSTUP_HOME/PATH/TMP/TEMP/CARGO_TARGET_DIR` + 目标三元组；TMP 三级探测 | FP-001 |
| F-141 | `scripts/build.ps1` | `cargo +… build/test --all-features` 封装、退出码透传（**含 vendor 4 个 `[[test]]`**） | FP-001 |
| F-142 | `scripts/serve.ps1` | `-Port/-Seed/-Preset/-Players` → `python -X utf8 -m rimj.main` | FP-016 |
| F-143 | `scripts/test.ps1` | unit/integration/isolation/consistency 聚合入口 | FP-001 |
| F-144 | `scripts/hash_vendor.py` | tar.gz SHA-256 + `src/**`+`Cargo.lock`+`examples/**`+`tests/**` 清单 → `docs/…/vendor-lock.md` | FP-001 |
| F-145 | `scripts/stress_engine.ps1` | 万局压测封装（解析逐项 µs） | FP-004 |
| F-146 | `scripts/stress_session.ps1` | 千局会话压测封装（P50/P95） | FP-039 |
| F-147 | `scripts/stress_link.ps1` | 链路 100 局封装 | FP-039 |
| F-148 | `scripts/golden_gen.py` | 复制改造自 `verify/python/t2_fixed.py`：保 B01+役种覆盖断言框架与 `../vendor` 定位，加 `--json/--compare`，输出 `data/golden/`（默认不覆盖 `verify/results/`）。**工具位于 scripts/，FP-035 承载归属 MOD-001（D-P2-10）** | FP-035 |
| F-149 | `scripts/privacy_scan.ps1` | `data/records/` + `data/logs/` 白名单扫描 | FP-043 |

### 2.6 文件计数换算式（可机械复算，F-030/F-035 闭环）

- **按 MOD 相加**：`MOD-001 30 + MOD-002 3 + MOD-003 6 + MOD-004 3 + MOD-005 5 + MOD-006 4 + MOD-007 4 + MOD-008 4 + MOD-009 2 + MOD-010 6 + MOD-011 59 + MOD-012 5 = 131`
- **按编号段相加**：`F-001~F-030 (30) + F-040~F-075 (36) + F-080~F-085 (6) + F-090~F-138 (49) + F-139 (预留 0) + F-140~F-149 (10) = 131`
- **交叉校验**：`MOD-002~MOD-009 + MOD-012 = 3+6+3+5+4+4+4+2+5 = 36` = `F-040~F-075` 的 36 个；`MOD-011 = 49 (F-090~F-138) + 10 (F-140~F-149) = 59`。
- **无合并行、无去重**：131 即逐项文件行数之和（v2 的「136 行含 5 行合并行、去重后 131」表述已删除）。
- **F-139 缺号原因**：**预留号**（不分配文件），已在上表显式登记；校验方式：`grep -c "F-139" design-p2.md` 仅命中「预留」行本身，无其他悬空引用。

**孤儿核查**：43 个 FP 每个至少挂 1 个模块 + 1 个文件（§11.1）；131 个文件每个都挂到某个 MOD 与至少 1 个 FP（`F-040`/`F-138`/`F-139` 为纯基础设施或预留号，随宿主 MOD 计入）。

---

## 3. 接口设计

### 3.1 桥接协议总则（Python ↔ Rust，mjai JSONL 子进程 stdio）

- 传输：子进程 `stdin`/`stdout`，**UTF-8、一行一个 JSON、无缩进**；单行 ≤4096 字节（超限 → `PROTOCOL_ERROR`）。
- 字段：`t`（类型）、`id`（请求序号，u32，单调；响应回填同 `id`）。
- 请求-响应严格单飞：`BridgeClient` 一把锁保证**同时只有 1 个在途请求**；2s 未回 → `BRIDGE_UNAVAILABLE`。
- `stderr` 只走日志（`[invariant]`/`[bridge]`），**不得**混入协议流。
- 引擎对象（`Tile`/`Meld`/`SeatMap`…）**不出桥接进程**；对外只是字符串牌名、整数、布尔、数组。

### 3.2 桥接消息（IF-B01~IF-B14）

| ID | 方向 | 签名（字段级） | 出参 / 错误码 |
|---|---|---|---|
| IF-B01 | py→rs | `new{t:"new",id,seed:u64,preset:"majsoul",mode:"four_player",players:[str;4],rule_override:null}` | —（见 B02） |
| IF-B02 | rs→py | `ready{t:"ready",id,engine:"riichi-mahjong 0.1.0",schema:1,config_digest:hex64,seats:4}` | `INTERNAL_ERROR` |
| IF-B03 | py→rs | `wall{t:"wall",id,window_id:u32,round_index:u16,source:"seed"|"explicit",sequence?:str(272)}` | — |
| IF-B04 | py→rs | `submit{t:"submit",id,window_id:u32,seat:u8,choice_index?:u32,choice_text?:str}` | — |
| IF-B05 | rs→py | `step{t:"step",id,seq:u32,status:"accepted"|"locked"|"rejected",reject:str|null,invariant:obj|null,next:{kind,window_id,pending:[bool;4]},changes:[obj],committed_lines:[{line:int,digest:hex64}],views:{seat:obj},options:{seat:[obj]}}` | — |
| IF-B06 | py→rs | `view{t:"view",id,seat:u8,kind:"player"|"god"}` | `view{view:obj22}` / `INTERNAL_ERROR` |
| IF-B07 | py→rs | `options{t:"options",id,seat:u8}` | `options{window_id,choices:[{index,text,label}],responses:[]}` |
| IF-B08 | py→rs | `snapshot{t:"snapshot",id}` | `snapshot{state:obj,digest:hex64,commit_seq:u32,round_index:u16}` |
| IF-B09 | py→rs | `restore{t:"restore",id,state:obj,commit_seq:u32,expect_digest:hex64}` | `restored{next:obj,digest:hex64}` / `INTERNAL_ERROR`（摘要不符） |
| IF-B10 | py→rs | `fingerprint{t:"fingerprint",id}` | `fingerprint{record_fp:hex64,state_fp:hex64,commit_seq:u32}` |
| IF-B11 | py→rs | `replay{t:"replay",id,seed:u64,step:u32,seat:u8|null,events_path:str}` | `replay{n:u32,N:u32,view:obj22,chain_tip:hex64}` / `REPLAY_MISMATCH{step,field}` / `REPLAY_NOT_FOUND` |
| IF-B12 | py→rs | `ping{t:"ping",id}` | `pong{id,invariant_seq:u32,commit_seq:u32}`（2s 无回 → `BRIDGE_UNAVAILABLE`） |
| IF-B13 | rs→py | `error{t:"error",id,code:str,detail:str,fatal:bool,reason?:str}` | `fatal=true` → 会话转 `Failed` |
| IF-B14 | py→rs | `bye{t:"bye",id}` | 子进程退出；`close()` 幂等 |

**`invariant{}`（`step` 内，产出方唯一 = `engine-bridge/src/invariants.rs`）**

`{source:"engine-bridge", seq:u32, checked:["I1","I2","I3","I4","I5","I6"], failed:null|"I1".."I6", us:{"I1":u32,…,"I6":u32}, detail:null|str}`

- **产生条件（D-P2-02）**：仅 `status ∈ {accepted, locked}` 时产出，各使 `seq` +1；`seq` 与「`accepted + locked` 次数」恒等。
- **`status = rejected` 时该字段为 `null`**（不校验、不推 `seq`，D-P2-09）——因此「`rejected` ∧ `failed != null`」由构造不可达。
- `failed != null` ⇒ 该步不落地、会话转 `Failed`（`INVARIANT_VIOLATED`），不重试、不降级、不写结算。
- **任何情况下不得**出现在下发浏览器的帧里（TP-018）。

### 3.3 Rust 内部接口（IF-R01~IF-R18）

| ID | 模块 | 签名 | 入参 | 出参 | 错误码 |
|---|---|---|---|---|---|
| IF-R01 | F-005 | `next(&Engine) -> NextFrame` | — | `{kind,window_id,pending}` | — |
| IF-R02 | F-005 | `options(&Engine, WindowId, Seat) -> Option<Vec<ChoiceWire>>` | 窗口/座位 | 合法选择集 | `None` = 不在 pending |
| IF-R03 | F-005 | `submit(&mut Engine,&mut GameRecord,GameMessage) -> StepOutcome` | 消息 | `{status,reject,changes,next,invariant:Option<InvariantReport>}` | 见 §3.7 |
| IF-R04 | F-006 | `check_all(&GameState,&StepCtx) -> InvariantReport` | 当步上下文 | §3.2 `invariant{}` | 失败置 `failed=Some(Ix)`，不 panic；**只在 accepted/locked 调用** |
| IF-R05 | F-006 | `bump_seq(&mut SeqCounter) -> u32` | — | 新 `seq` | — |
| IF-R06 | F-007 | `wall_from_seed(seed:u64, mode:GameMode) -> Result<Wall,WallError>` | seed/mode | 136 张 fresh `Wall` | `WALL_INVALID` |
| IF-R07 | F-007 | `round_seed(seed:u64, round_index:u16) -> u64` | seed/局序号 | 派生 seed | — |
| IF-R08 | F-007 | `tile_sequence(&Wall, AkaDora) -> String` | 牌山 | 272 字符 | — |
| IF-R09 | F-008 | `player_view(&SeatObservation,&EventTracker,CommitSeq) -> PlayerViewV1` | 投影/跟踪器 | 22 字段对象 | `INTERNAL_ERROR` |
| IF-R10 | F-008 | `god_view(&SeatObservation,&EventTracker) -> GodViewV1` | 同上 | 全知对象（仅观战/复盘） | 同上 |
| IF-R11 | F-009 | `capture(&GameState,commit_seq,round_index) -> Snapshot` | 状态 | `{state,digest,commit_seq}` | — |
| IF-R12 | F-009 | `restore(&Snapshot,expect_digest) -> Result<Engine,SnapshotError>` | 快照 | `Engine` | `INTERNAL_ERROR` |
| IF-R13 | F-009 | `digest(&GameState) -> Hex64` | 状态 | 摘要 | — |
| IF-R14 | F-010 | `append_processed(&mut GameRecord,MessageId,StepResult) -> RecordLine` | 结果 | 记录行 | `RECORD_WRITE_FAILED` |
| IF-R15 | F-010 | `chain_step(&PrevDigest,&RecordLine) -> ChainEntry` | 前行/行 | `{n,digest}` | — |
| IF-R16 | F-011 | `actparse::parse(Option<u32>,Option<&str>,&[ChoiceWire]) -> Result<Choice,ActParseError>` | 上行 | 引擎 `Choice`；无法映射 → `ActParseError::Unmappable` | **`ILLEGAL_ACTION{reason:"unmappable"}`（唯一牌面解析点，D-P2-04）** |
| IF-R17 | F-012 | `BridgeError::{code(),detail(),fatal()}` | — | 码/文/fatal | — |
| IF-R18 | F-013 | `Scope` + `Quantiles::{push,snapshot}` | — | µs / `{p50,p95,max}` | — |

### 3.4 Python 内部接口（IF-P01~IF-P54）

| ID | 模块 | 签名 | 入参 | 出参 | 错误码 |
|---|---|---|---|---|---|
| IF-P01 | F-042 | `config.parse_argv(argv:list[str]) -> Config` | 命令行 | `Config` | `ConfigError`（退出码 2） |
| IF-P02 | F-042 | `Config.validate() -> None` | — | — | `PORT_IN_USE`/`BAD_SEED`/`BAD_PRESET` |
| IF-P03 | F-043 | `log.emit(stage:str,msg:str,**fields) -> None` | 阶段标记 | 一行 JSONL | 日志失败降级 stderr（不阻断） |
| IF-P04 | F-045 | `messages.parse_upstream(raw:str,size:int) -> UpFrame` | 原始帧 | `{type,window,seat_token,choice_index,choice_text}` | `PROTOCOL_ERROR`；未知 type → `Unknown` |
| IF-P05 | F-045 | `messages.build_view(view:dict,commit_seq:int) -> str` | 22 字段 | 下行 JSON | `ViewSchemaError` |
| IF-P06 | F-045 | `StepReceipt`（frozen dataclass）：`.status/.failed/.invariant_present/.next_kind/.window_id/.pending/.views/.options/.seq` | — | 只读 | 赋值即 `FrozenInstanceError` |
| IF-P07 | F-046 | `errors.code_for(reject:str) -> ErrorCode` | 引擎 reject | 错误码 | 未知 → `INTERNAL_ERROR` |
| IF-P08 | F-046 | `errors.frame(code,**ctx) -> str` | 码/上下文 | 下行 `error` 帧 | — |
| IF-P09 | F-047 | `view_schema.validate_view(v:dict) -> None` | 视图 | — | `ViewSchemaError` |
| IF-P10 | F-047 | `view_schema.VIEW_FIELDS: tuple[str,...]`（22 常量） | — | 常量 | — |
| IF-P11 | F-048 | **`actions.validate_choice_shape(frame:UpFrame) -> None`**（仅帧形状：至少一个通道、`action` 长度 ≤64 且无控制字符、`choice_index` 为 int；**不解析牌面、不判合法性**） | 上行帧 | — | **`PROTOCOL_ERROR`**（**不产生 `ILLEGAL_ACTION`**，D-P2-04） |
| IF-P12 | F-048 | `actions.label(choice:ChoiceWire) -> str` | 选择 | 中文标签 | — |
| IF-P13 | F-049 | `client.request(msg:dict,timeout_ms:int=2000) -> dict` | 请求 | 响应 | `BRIDGE_UNAVAILABLE` |
| IF-P14 | F-049 | `client.start()/close()/alive() -> bool` | — | — | `BRIDGE_UNAVAILABLE` |
| IF-P15 | F-050 | `lifecycle.ensure(cfg:Config) -> BridgeClient` | 配置 | 客户端 | `BRIDGE_UNAVAILABLE` |
| IF-P16 | F-052 | `Match.start(cfg) -> None` | 配置 | — | 转 `Failed` |
| IF-P17 | F-052 | `Match.on_choose(conn,frame:UpFrame) -> None` | 连接/上行 | — | `STALE_WINDOW`/`TOKEN_INVALID`/`GOD_MODE_SEATED`/`PROTOCOL_ERROR`；`ILLEGAL_ACTION` 由桥接回传后转发 |
| IF-P18 | F-052 | `Match.advance() -> None` | — | — | 转 `Failed` |
| IF-P19 | F-052 | `Match._gate(r:StepReceipt) -> GateDecision` | 回执 | `PROCEED/ABORT` | **只读 `r.failed`，不计算**（R2）；`status=rejected` 时不调用（D-P2-09） |
| IF-P20 | F-052 | `Match.pending() -> list[bool]` | — | 待答表 | — |
| IF-P21 | F-055 | `Timers.arm(seat:int,ms:int,kind:str,cb) -> Handle` | 座位/毫秒 | 句柄 | — |
| IF-P22 | F-055 | `Timers.cancel(handle) -> int` | 句柄 | 已耗时 ms | — |
| IF-P23 | F-056 | `recovery.detect(cfg) -> Optional[RestorePlan]` | 配置 | 恢复计划 | — |
| IF-P24 | F-056 | `recovery.restore(plan) -> RestoreResult` | 计划 | `{ok,seq,digest}` | `INTERNAL_ERROR` → `Failed` |
| IF-P25 | F-057 | `godmode.lock(seat:int,session_id:str) -> None` | 座位 | — | 幂等 |
| IF-P26 | F-057 | `godmode.is_locked(seat:int) -> bool` | 座位 | 布尔 | — |
| IF-P27 | F-058 | `ui_model.build(view:dict,choices:list,hint_on:bool) -> dict` | 视图/选择 | UIModel | — |
| IF-P28 | F-059 | `spectator.follow(seat:int) -> dict` | 座位 | 跟随视图 | — |
| IF-P29 | F-059 | `spectator.god() -> dict` | — | 上帝视图 | — |
| IF-P30 | F-059 | `spectator.replay_seek(seed:int,n:int) -> dict` | seed/步 | 第 n 步视图 | `REPLAY_NOT_FOUND`/`REPLAY_MISMATCH` |
| IF-P31 | F-060 | `masking.placeholders(n:int) -> list[str]` | 张数 | 占位牌名 | `ValueError`（`n<0`） |
| IF-P32 | F-062 | `ws_frame.accept_key(client_key:str) -> str` | 握手 key | accept 值 | `PROTOCOL_ERROR` |
| IF-P33 | F-062 | `FrameDecoder.feed(data:bytes) -> list[Frame]` | 字节流 | 完整帧（含 `Close`） | `Close{1002/1003/1007/1009}` |
| IF-P34 | F-062 | `ws_frame.encode(opcode:int,payload:bytes) -> bytes` | 帧 | 服务端帧（不掩码） | — |
| IF-P35 | F-063 | `Connection.send_text(s:str) -> None` | 文本 | — | 断链即注销连接 |
| IF-P36 | F-063 | `ws_server.broadcast(seats:list[int],s:str) -> None` | 座位/文本 | — | 单连接异常不影响其他 |
| IF-P37 | F-064 | `router.route(method,path,query,body) -> (int,dict,bytes)` | 方法/路径 | `(status,headers,body)` | `404/405/403` |
| IF-P38 | F-065 | `auth.issue(seat:int) -> str` | 座位 | 不透明令牌 | — |
| IF-P39 | F-065 | `auth.verify(token:str,seat:int) -> bool` | 令牌/座位 | 布尔 | `TOKEN_INVALID` |
| IF-P40 | F-070 | `writer.append(line:str) -> None` | 一行 | — | `RECORD_WRITE_FAILED` |
| IF-P41 | F-070 | `writer.flush() -> None` | — | — | `RECORD_WRITE_FAILED`（→`Failed`，非 0 退出） |
| IF-P42 | F-070 | `writer.write_settlement(obj:dict) -> None` | 结算 | — | `RECORD_WRITE_FAILED` |
| IF-P43 | F-070 | `writer.snapshot_atomic(obj:dict) -> None` | 快照 | — | `RECORD_WRITE_FAILED`（tmp+`os.replace`） |
| IF-P44 | F-071 | `reader.list_matches() -> list[MatchMeta]` | — | 三件齐全清单 | — |
| IF-P45 | F-071 | `reader.load(seed:int) -> MatchData` | seed | `{meta,events,settlement}` | `REPLAY_NOT_FOUND` |
| IF-P46 | F-072 | `replay.seek(seed:int,n:int) -> dict` | seed/步 | 第 n 步视图 | `REPLAY_MISMATCH{step,field}` |
| IF-P47 | F-072 | `replay.compare(a:dict,b:dict) -> list[str]` | 两视图 | 差异字段（空=一致） | — |
| IF-P48 | F-074 | `recheck.run(obs:dict,seq:int) -> RecheckReport` | 公开聚合量 | `{seq,mode:"visible",failed:null|I1..I5}` | 只告警，不写回（R2/R5） |
| IF-P49 | F-074 | `recheck.recheck_i1..recheck_i5(obs:dict) -> bool` | 聚合量 | 通过/不通过 | — |
| IF-P50 | F-075 | `fingerprint.of_view(view:dict) -> str` | 视图 | 摘要 | — |
| IF-P51 | F-069 | `registry.make(kind:str,seat:int) -> Bot` | 座位类型 | 决策方 | `ConfigError` |
| IF-P52 | F-066/067/068 | `Bot.decide(choices:list,deadline_ms:int) -> ChoiceWire` | 选择集 | 选择 | 超时由 `Timers` 兜底 |
| IF-P53 | F-068 | `ExternalBot.spawn()/reply(event:dict) -> Choice` | 事件 | 选择 | EOF → `B5 TookOver` |
| IF-P54 | F-073 | `privacy.scan(roots:list[str]) -> list[Finding]` | 目录 | 可疑字段 | — |

### 3.5 浏览器 ↔ 服务（WS）契约（IF-W01~IF-W13）

| ID | 方向 | 帧 | 字段 |
|---|---|---|---|
| IF-W01 | 下 | `view` | `{type:"view",commit_seq:int,data:PlayerViewV1(22)}` |
| IF-W02 | 下 | `options` | `{type:"options",window:int,actions:[str],labels:[str],choices:[{index,text,label}],responses:[],can_undo:false,hint:{shanten:int,waits:[str],enabled:bool}}` |
| IF-W03 | 下 | `event` | `{type:"event",seq:int,mjai:{type:"dahai"|"tsumo"|"pon"|…}}`（mjai 词表原样） |
| IF-W04 | 下 | `error` | `{type:"error",code:str,detail:str,window:int,retry_allowed:bool,reason?:str}` |
| IF-W05 | 下 | `end` | `{type:"end",data:{reason:str,scores:[int;4],deltas:[int;4],settlement:obj}}` |
| IF-W06 | 上 | `choose` | `{type:"choose",window:int,seat_token:str,action?:str,choice_index?:int}`（至少一个） |
| IF-W07 | 上 | `reconnect` | `{type:"reconnect",seat_token:str,last_commit_seq:int}` |
| IF-W08 | 下 | `event`（锁定提示） | `{type:"event",mjai:{type:"none"},detail:"locked",seat:int}`，不新增顶层 type |
| IF-W09 | 下 | `mode` | `{type:"mode",mode:"follow"|"god"|"replay",follow_seat:int|null,banner:str}` |
| IF-W10 | 上 | `mode` | `{type:"mode",mode:"follow"|"god"|"replay",follow_seat?:int,confirm?:bool}` |
| IF-W11 | 上 | `replay_seek` | `{type:"replay_seek",seed:int,step:int}` |
| IF-W12 | 上 | `hint` | `{type:"hint",enabled:bool}` |
| IF-W13 | — | 关闭码 | 1002 协议错、1003 二进制负载、1007 非法 UTF-8、1009 帧过大、1011 内部错误 |

**下行禁止项**：`invariant{}`、牌山实体、他家手牌/听牌/振听、引擎内部标识。

### 3.6 HTTP 路由（IF-H01~IF-H06）

| ID | 方法 | 路径 | 200 出参 | 错误 |
|---|---|---|---|---|
| IF-H01 | GET | `/`、`/assets/*` | 静态文件（MIME 正确） | 404；路径穿越 → 403 |
| IF-H02 | GET | `/healthz` | `{engine_ready,seat,commit_seq,invariant_seq,bridge_pid,uptime_s,preset,seed,schema_version}` | 503 |
| IF-H03 | GET | `/replay/list` | `[{seed,started_at,preset,steps,has_godmode}]` | 200 + `[]` |
| IF-H04 | GET | `/replay/{seed}` | `{meta,events:[RecordLine],settlement}` | 404 `REPLAY_NOT_FOUND` |
| IF-H05 | GET | `/replay/{seed}?step=n` | `{n,N,view:PlayerViewV1,chain_ok:bool}` | 404；422 `REPLAY_MISMATCH` |
| IF-H06 | * | `/replay/*` 非 GET | — | 405 |

### 3.7 错误码总表（13 应用码 + 5 关闭码）

| 码 | 触发 | 终止性 | 下行/退出 | 日志标记 | 登记 TP |
|---|---|---|---|---|---|
| `ILLEGAL_ACTION` | **产生层唯一 = 桥接进程**（两处：`actparse` 无法映射 → `reason:"unmappable"`；引擎 `Rejected(IllegalChoice)` → `reason:"illegal_choice"`），见 §3.7.1 | 否（W4 重试 1 次） | `error{retry_allowed:true}` | `[session]`/`[bridge]` | TP-014、TP-044 |
| `STALE_WINDOW` | 窗口号≠当前（`WrongWindow`/幂等键命中/超窗重连） | 否 | `error{retry_allowed:false}` | `[session]` | TP-034、TP-035、TP-017 |
| `TOKEN_INVALID` | 令牌缺失/伪造/他人座位 | 否 | `error` | `[server]` | TP-033 |
| `GOD_MODE_SEATED` | 该座位已让座 | 否 | `error` | `[session]` | TP-050 |
| `REPLAY_NOT_FOUND` | seed 不存在或记录不完整 | 否 | HTTP 404 | `[replay]` | TP-067 |
| `REPLAY_MISMATCH` | 重放/链摘要不一致 | 否（停住+告警） | HTTP 422 | `[replay]` | TP-052 |
| `INVARIANT_VIOLATED` | `invariant.failed != null`（仅 accepted/locked 可达） | **是**（→`Failed`） | 停止下发 + 打印失败项 | `[invariant]` | TP-006 |
| `RECORD_WRITE_FAILED` | 记录/快照 flush 或 `os.replace` 失败 | **是**（→`Failed`，非 0 退出） | 打印上下文 | `[record]` | TP-068 |
| `BRIDGE_UNAVAILABLE` | 桥接 EOF / 2s 无 `pong` / 连续 3 行解析失败 | **是**（→`Failed`，不自动重启） | 「请人工重启服务」 | `[bridge]` | TP-039、TP-061 |
| `PORT_IN_USE` | `bind` 失败 | **是**（退出码非 0） | 「端口 N 被占用，请用 -Port 指定其他端口」 | `[server]` | TP-027 |
| `PROTOCOL_ERROR` | 非 JSON、必填缺失、行 >4KB、帧层违规、**`validate_choice_shape` 失败** | 否（单连接/单行） | WS 1002/1007 | `[server]`/`[bridge]` | TP-029、TP-036 |
| `WALL_INVALID` | 显式序列≠136/牌>4 副本/非法 token；`AwaitWall` 回执非 `Accepted` | 是（→`Failed`） | 打印序列位置 | `[session]` | TP-008、TP-009 |
| `INTERNAL_ERROR` | 未捕获异常、快照摘要不符、投影失败 | 是（→`Failed`） | WS 1011/打印栈 | `[fault]` | TP-036、TP-061 |
| WS `1002` | 无掩码、非法 opcode、保留位、close 负载长度 1 | 连接级 | close 帧 | `[server]` | TP-029 |
| WS `1003` | 收到二进制数据帧（本契约只承载 JSON 文本） | 连接级 | close 帧 | `[server]` | TP-064 |
| WS `1007` | 文本帧非法 UTF-8 | 连接级 | close 帧 | `[server]` | TP-029 |
| WS `1009` | 单帧 >1MB | 连接级 | close 帧 | `[server]` | TP-032 |
| WS `1011` | 连接线程未捕获异常 | 连接级 | close 帧 | `[fault]` | TP-036 |

### 3.7.1 错误码归属表（谁产生 / 谁转发 / 谁展示；F-034 闭环）

> **唯一性口径**：每个错误码**只有一个产生层**；其他层只允许「转发」与「展示」，不允许自行生成同名错误码。

| 码 | 唯一产生层（产生点） | 转发方 | 展示方 | 备注 |
|---|---|---|---|---|
| `ILLEGAL_ACTION` | **桥接（MOD-001）**：①`F-011 actparse`（`reason:"unmappable"`，不调引擎、无 `invariant`）；②引擎 `Rejected(IllegalChoice)` 经 `F-005` 上报（`reason:"illegal_choice"`） | `F-052`（W4：记录→重试 1 次→取 `choices[0]`）、`F-046 code_for` | `F-081` 动作栏提示 | **Python 侧 `F-048 validate_choice_shape` 不产生该码**（只抛 `PROTOCOL_ERROR`） |
| `STALE_WINDOW` | 会话（MOD-003，`F-053`） | `F-052` | `F-081` | 幂等键/旧窗口/超窗重连 |
| `TOKEN_INVALID` | 服务（MOD-005，`F-065`） | `F-063` | `F-081` | 不落盘、不进日志 |
| `GOD_MODE_SEATED` | 会话（MOD-003，`F-057`） | `F-052` | `F-081` | 上帝视角后 |
| `REPLAY_NOT_FOUND` | 记录层（MOD-007，`F-071`/`F-064`） | `F-064`（HTTP 404） | `F-081` 复盘页 | |
| `REPLAY_MISMATCH` | 桥接（`F-027 replay_ref` 同源逻辑）+ 记录层比对（`F-072`） | `F-064`（HTTP 422） | `F-081` 显式告警 | 禁止静默展示 |
| `INVARIANT_VIOLATED` | **桥接（MOD-001，`F-006` 产出 `failed`）** | 会话 `F-052` 二分执行 | 终端日志（**不下发浏览器**） | 唯一放行裁决来源 |
| `RECORD_WRITE_FAILED` | 记录层（MOD-007，`F-070`） | `F-052` | 终端日志 | 终止性 |
| `BRIDGE_UNAVAILABLE` | 桥接客户端（MOD-002，`F-049`/`F-050`） | `F-052` | 终端日志 | 终止性，不自动重启 |
| `PORT_IN_USE` | 服务（MOD-005，`F-061`） | `F-041` | 终端 | 退出码非 0 |
| `PROTOCOL_ERROR` | 帧层（`F-062`）/契约层（`F-045`/`F-048`）/桥接行协议（`F-004`） | 各对应层 | `F-081`（若连接仍可用） | 单连接/单行不扩散 |
| `WALL_INVALID` | 会话（MOD-003，`F-053` 判 `AwaitWall` 回执）+ 桥接（`F-007` 序列校验） | `F-052` | 终端日志 | 终止性 |
| `INTERNAL_ERROR` | 任意层的**未捕获异常兜底**（唯一兜底点 `F-041` 顶层 `except`） | — | 终端日志 | 终止性 |

### 3.8 关键数据结构（唯一真相）

| 结构 | 定义位置 | 字段/约束 |
|---|---|---|
| `PlayerViewV1` | F-047（Python 常量）/F-008（Rust 产出） | **22 名**：`schema_version, seat, round_wind, seat_wind, round_no, honba, kyotaku, scores, wall_remaining, hand, drawn, melds, furiten, riichi, discards, melds_public, riichi_flags, ippatsu_flags, dora_indicators, turn, phase, legal`；`schema_version=1` |
| `GodViewV1` | F-008 | 22 名 + `players[4].hand`、真实 `wall_remaining`；仅观战/复盘 |
| `UIModel` | F-058 | `{view, legal_actions, action_labels, can_undo:false, hint:{shanten,waits,enabled}}` |
| `invariant{}` | F-006 | 见 §3.2（含 `null` 语义） |
| `snapshot.json` | F-009/F-043 | `{commit_seq,round_index,digest,state,captured_at}` |
| `settlement.json` | F-010/F-042 | `{seed,preset,engine_version,schema_version,final_scores,placement,rounds,replay_chain:{algo,tip,steps[]}}` |
| `meta.json` | F-070 | `{seed,preset,started_at,schema_version,commit_seq,engine_version,players}`（无身份信息） |
| `godmode.jsonl` | F-070 | 每行 `{seq,at,session_id,seat,commit_seq}` |

---

## 4. 代码现状与影响分析

### 4.1 现状复核（工具：`glob`/`grep`/`read`；`ci_*` 不可用见 §4.4）

| 复核项 | 证据 | 结论 |
|---|---|---|
| 根层是否已有我方工程 | `glob(path=D:\majiang, **/*)` 根层：`.rust/`、`vendor/`、`verify/`、`docs/`、`.requirements/` | **无 `Cargo.toml`/`pyproject.toml`/`package.json`**；项目未初始化 |
| 我方业务代码 | `glob` 业务目录 | **0 个文件** |
| 引擎源码+示例+测试 | `vendor/riichi-mahjong/**/*`；`examples/*` → 3；`tests/*` → 4 | 存在，只读复用 |
| 验证资产 | `verify/python/*` → 7；`**/verify/results/*` → 7 | 存在，可复用 |
| 确实不在盘 | `verify/*` → 仅 `README.md`（无 `rustup-init.exe`）；`vendor/…/target/**` → 0 | 2 项（1 未归档 + 1 按计划清理） |

**本设计引用的引擎 API 证据**

| 机制 | 证据（`文件:行号`） |
|---|---|
| 窗口三态 / 提交三态 / 拒绝原因 | `src/engine/state.rs:726-730`、`:741-745`、`:749-758` |
| 提交回执带权威 `next` | `src/engine/flow.rs:57-68` |
| `Locked` 语义 + `ResponseLocked` 变更 | `src/engine/flow.rs:159-173`（`:162-164` 为 `GameChange::ResponseLocked`） |
| 窗口号不匹配 | `src/engine/flow.rs:107-117` |
| 座位投影 / 隐藏座位 `shanten/waits` | `src/engine/tracker.rs:279`、`:342-356`、`:1347` |
| 状态投影 / 重放 | `src/record/projection.rs:142,209,471,490`、`src/record/validate.rs:739-757` |
| 记录行/JSONL/尾行恢复 | `src/record/types.rs:129-149`、`src/record/codec.rs:49,68,87` |
| 语义指纹 | `src/record/fingerprint.rs:74-77` |
| 牌山构造/注入 | `src/core/wall.rs:66,76,193,249` |
| 快照恢复 | `src/engine/flow.rs:37-43`、`src/engine/state.rs:179` |
| mjai 词表 | `src/mjai.rs:18-105,221,237,255,296` |
| majsoul 预设 | `src/rules/presets.rs:444,160-166,203-217,1027` |
| 可复用示例（驱动骨架） | `examples/engine_stress.rs:38-115`、`:57`、`:94-103`（`Locked => break` `:97`）、`:113`、`:129-138`、`:141,146` |
| 可复用示例（B01） | `examples/b01.rs:9-50,10,18,53-59` |
| 可复用示例（探针） | `examples/verify_extra.rs:14-22,38-47,57-60` |
| 可复用测试形态 | `tests/replay_tracking.rs:7-13,15-30` |
| 可复用验证脚本 | `verify/python/t2_fixed.py:6-7,15-19,31-39,180-213,216-223` |
| 引擎 `[[test]]` 声明 | `Cargo.toml:63-77` |
| PRNG 复刻源 | `benches/algorithm_perf.rs:40-68` |
| 记录夹具 | `benches/fixtures/{ron,sanma,kan-riichi-pon}.jsonl` |

### 4.2 输入清单核实（v2 更正，v3 保持）

**结论：P1 §3.3/§4.1 与 feasibility E11 登记的验证资产全部在盘，P1 的复用计划成立；v1 §4.2 的「不存在」是 glob 用法导致的假阴性。**

| 条目 | v1 错误结论 | v2/v3 复核（正） | 复核命令 | 处置 |
|---|---|---|---|---|
| `vendor/…/examples/*.rs` | 不存在 | **3 个**：`b01.rs`(60)、`engine_stress.rs`(167)、`verify_extra.rs`(62) | `glob(path=D:\majiang, vendor/riichi-mahjong/examples/*)` | 复制改造（RA-1~RA-3） |
| `vendor/…/tests/*.rs` | 未单列 | **4 个** `[[test]]` | `glob(… tests/*)` + `Cargo.toml:63-77` | 原样复用（RA-4/RA-13） |
| `verify/python/*.py` | 不存在 | **7 个** | `glob(path=D:\majiang, verify/python/*)` | 复用 3 个 + 依据 4 个（RA-5~RA-9） |
| `verify/results/` | 不存在 | **7 个历史输出** | `glob(path=D:\majiang, **/verify/results/*)` | 对照基线（RA-18） |
| `verify/rustup-init.exe` | 不存在 | **确实不存在** | `glob(path=D:\majiang, verify/*)` | 不再引用 |
| `vendor/…/target/` | 不存在 | **确实不存在**（已清理） | `glob(… target/**)` | 正常状态 |

**工具用法教训**：`path` 指向子目录时用相对 pattern（`examples/*`）在本会话返回 0；`**/*` 的返回又会被截断为 100 条。**0 条结果在排除 pattern 用法问题前不能当缺失证据。**

### 4.3 受影响调用方 / 受影响测试 / 影响面

| 维度 | 结论 |
|---|---|
| 受影响调用方 | **无**（无既有业务代码；我方**只读复制** `vendor/**`、`verify/**`） |
| 被调用方（只读复用） | 引擎公开 API；`examples/*.rs`（复制源）；`tests/*.rs`（原样跑）；`verify/python/t2_fixed.py`（改造源）；`verify/vendor/mahjong` |
| 受影响既有测试 | vendor 内联 `#[cfg(test)]` + 4 个 `[[test]]`（不改，作 REQ-102 基线）；`verify/python/*.py`（不改，复制后改造）；`verify/results/*`（不覆盖） |
| 受影响文件 | 无（全部新建）；**禁止写入** = `vendor/**`（零写入）、`verify/**`（只读） |
| 需回归的既有用例 | REQ-101/102/103/104/105；改 `features`/三元组/`CARGO_TARGET_DIR`/`invariants.rs` 校验项集合/引擎快照 → 必须重跑；复用改造后用 `verify/results/*.txt` 对照确认原输出不变 |
| 文档待更新 | `verify/README.md` 仅 1 处（§二 `TMP` 旧工作区段）；其余目录描述经复核准确 |

### 4.4 工具与回退说明

`ci_codegraph_explore/query/impact`、`ci_ast_search` **本会话不可用**。回退 `read`/`grep`/`glob`：拿不到跨模块调用图与 fan-in，只能做符号级定位 + 引用点枚举；本设计所有引擎证据均给 `文件:行号`（§4.1）。开发期若 `ci_*` 可用，须重跑 impact 复核 MOD-001~MOD-012 边界。

---

## 5. 原流程改造设计

**结论：无既有业务流程改造**（新建项目，盘上 0 行业务代码）。本节对象是**验证资产与引擎能力的复用**；所有落地代码写在新建目录内，**`vendor/**` 与 `verify/**` 零写入**。**复用验证资产 18 项，全部在盘**：直接复用/复制改造 12 项、仅作依据 2 项、明确不复用 4 项；另有确实不在盘 1 项（`verify/rustup-init.exe`）与按计划清理 1 项（`vendor/…/target/`），不计入清单。

### 5.1 改造表（改造前后、变更点、数据/状态、兼容/回滚）

| 原流程步骤 | 现有实现/入口 | 改造后流程 | 变更点（文件/符号） | 数据/状态变化 | 兼容/回滚 |
|---|---|---|---|---|---|
| B01 基准四用例 | `vendor/…/examples/b01.rs`（`run()` `:9-50`，牌串 `:53`，宝牌 `:18`） | 复制为 `examples/b01_majsoul.rs`：保四例结构与牌串；`:10` `tenhou`→`majsoul`；`println!` 期望改**断言**（子/亲分别断言）；同源断言移植 `tests/b01_majsoul.rs` | F-024、F-022 | 期望值来自澄清件 §2（不动） | 兼容；回滚 = 删新增 example/test |
| 窗口驱动主循环 | `examples/engine_stress.rs:38-115`（`:94-103` **`Locked => break`**、`:57` 50000 上限、`:113` 指纹） | 复制骨架到 `src/driver.rs` + `session/match.py`：保四分支与上限；错误改结构化码；指纹改 SHA-256；牌山 LCG（`:11-35`）→ `wallgen` | F-005、F-052 | 无既有数据 | 兼容；回滚 = git |
| 万局压测 | `examples/engine_stress.rs`（`:141-166` + `:129-138`） | 复制为 `examples/wanju_stress.rs`：500→10000、接入 `invariants.rs`、输出 P50/P95 与逐项 µs；确定性段 → `determinism_check.rs` | F-025、F-029、F-006 | 计时口径含校验开销（ESC-001） | 兼容；超 2ms 按 §1.5 提请重裁 |
| 性能与观测探针 | `examples/verify_extra.rs` | 复制为 `examples/speed_probe.rs`：保两段探针与 `for_seat` 冒烟，补投影/校验单项耗时 | F-026 | 无 | 兼容 |
| 引擎自带回归基线 | `vendor/…/tests/*.rs`（4 个 `[[test]]`）+ 内联 `#[cfg(test)]` | **原样复用零改动**：`cargo +… test --all-features`；`CARGO_TARGET_DIR` 外置保 vendor 零写入 | F-140、F-141 | 无 | 兼容；REQ-102（271 项） |
| 每步不变量校验 | 引擎无该能力 | `invariants.rs` 六项全量 + `seq`（**仅 accepted/locked +1**）+ 逐项 µs | F-006 | 新增 `invariant{}`（`rejected` 时 `null`） | 兼容；改校验项集合须走变更流程 |
| 座位投影 | `tracker.rs:279`、`projection.rs:209` | `project.rs` 组装 22 字段 | F-008、F-019 | 新增外发面 | 兼容 |
| 记录持久化 | `record/codec.rs:49,68,87` | 桥接产 `RecordLine` → writer 追加 + 提交边界 flush + 原子替换；尾行恢复用 `decode_jsonl_recovering_tail` | F-010、F-070、F-009 | 新增五文件 + `replay_chain` | 兼容；flush 失败即中止 |
| golden 复算 | `verify/python/t2_fixed.py`（`:6-7`、`:15-19`、`:31-39`、`:180-213`、`:222`） | 复制为 `scripts/golden_gen.py`：保断言框架与覆盖；输出改 `data/golden/`；加 `--json/--compare`；默认不写 `verify/results/` | F-148（**FP-035 承载 MOD-001**，D-P2-10） | 新增 `data/golden/*` | 兼容；REQ-801/802 |
| 历史输出对照 | `verify/results/*.txt`（7 个） | 只读比对，确认改造后原输出不变 | 不产生新文件 | 无 | 兼容；RA-18 |
| 字段清单核对 | `verify/python/introspect*.py` | 复用为 22 字段漂移核对 | F-047 证据 | 无 | 兼容 |
| pyriichi 探测/压测 | `t3_probe.py`、`t4_flow.py` | **不复用**（选型证据 / 3.7s/局、注入失败） | — | 无 | 无 |
| 早期脚本 | `t1_score.py`、`b01_test.py` | **不复用**（历史版） | — | 无 | 无 |
| 记录夹具复用 | `benches/fixtures/*.jsonl` | 复制到 `tests/fixtures/mjai/` 作一致性用例与恢复回归夹具 | F-137、F-028、F-020 | 新增夹具目录 | 兼容 |
| 外部决策方进程 | `src/mortal/process.rs:35,56-67` | 借鉴形态，Python `subprocess` 重写 | F-068 | 新增座位子进程 | 兼容 |
| 快照恢复 | `flow.rs:37-43`、`state.rs:179` | `snapshot.rs` 捕获/校验；Python 原子写；仅人工重启后恢复 | F-009、F-056 | 新增 `snapshot.json` | 兼容 |
| mjai 编解码 | `mjai.rs:18-105,221,237,255,296` | `GameChange` → mjai `Event` 下发；字段名原样 | F-008、F-045 | 新增 `event` 帧 | 兼容 |
| 一致性用例独立运行 | 无 | `tests/consistency/__main__.py` + `examples/case_runner.rs` 双入口 | F-133、F-134、F-028 | 新增 `data/cases/*` | 兼容 |
| Web 服务（静态+长连接+复盘） | 本机无 WS 库 | `http.server` 静态 + 自研 RFC6455 + `/replay/*` 只读 | F-061~F-065 | 新增 HTTP/WS 面 | 兼容 |

### 5.2 复用资产清单（18 项，全部在盘；逐项到符号/行级）

| 复用编号 | 资产 | 盘上状态 | 复用方式 | 落点文件（FP 归属） | 回归 |
|---|---|---|---|---|---|
| RA-1 | `examples/b01.rs`（60 行） | 在盘 | 复制改造：保 `run()`（`:9-50`）、牌串（`:53`）、宝牌（`:18`）；`:10` 预设改 majsoul；期望改断言 | F-024、F-022（MOD-001） | REQ-101 / FP-002 / TP-002 |
| RA-2 | `examples/engine_stress.rs`（167 行） | 在盘 | 复制改造：`play()`（`:38-115`）、`Locked => break`（`:97`）、50000 上限（`:57`）逐字保留；`:113` 指纹改 SHA-256；`:11-35` LCG → wallgen；`:141` 500→10000；接入 invariants；`:129-138` → determinism_check | F-005、F-025、F-029、F-006（MOD-001） | REQ-103/104 / TP-003/004/005 |
| RA-3 | `examples/verify_extra.rs`（62 行） | 在盘 | 复制改造：`:14-22` 向听、`:38-47` 算番、`:57-60` `for_seat` 冒烟全保留 | F-026（MOD-001） | §8.2 预算、TP-024 冒烟 |
| RA-4 | `tests/{replay_import,replay_parsers,replay_tracking,mortal_integration}.rs` | 在盘（`Cargo.toml:63-77`） | 原样复用零改动；`replay_tracking.rs:7-13` 形态另被 F-019/F-020 借鉴 | F-140、F-141（MOD-011） | REQ-102 / TP-001（271 项） |
| RA-5 | `verify/python/t2_fixed.py`（224 行） | 在盘 | 复制改造：保 `../vendor` 定位（`:6-7`）、`ck()`（`:15-19`）、136 索引（`:31-39`）、覆盖（`:180-213`）；`:222` 输出改可配置、默认 `data/golden/`；加 `--json/--compare` | F-148（**FP-035 承载 = MOD-001**，物理在 scripts/） | REQ-801/802 / TP-054/055 |
| RA-6 | `verify/python/introspect*.py` | 在盘 | 复用为字段核对工具 | F-047 证据（MOD-008） | REQ-301 / TP-018 |
| RA-7 | `verify/python/t3_probe.py` | 在盘 | 不复用（选型证据） | — | 无 |
| RA-8 | `verify/python/t4_flow.py` | 在盘 | 不复用（3.7s/局、注入失败） | — | 无 |
| RA-9 | `verify/python/t1_score.py`、`b01_test.py` | 在盘 | 不复用（历史版） | — | 无 |
| RA-10 | `verify/vendor/mahjong` 2.3.0 | 在盘 | 直接复用：golden 复算 + 抽样双向比对 | F-148、F-030、F-134 | REQ-801/802 |
| RA-11 | `verify/vendor/pyriichi` 0.1.1 | 在盘 | 不复用（仅历史证据） | — | 无 |
| RA-12 | `vendor/…/src/**` 公开 API | 在盘 | 直接复用：桥接只调 `Engine/EventTracker/project_state/record::*/mjai::*/Wall` | F-003~F-011（MOD-001） | REQ-101/103/104/105/201~206/301~304 |
| RA-13 | 引擎内联 `#[cfg(test)]`（与 RA-4 合计 271 项） | 在盘 | 直接复用 | F-140、F-141 | REQ-102 / TP-001 |
| RA-14 | `benches/fixtures/*.jsonl` | 在盘 | 直接复用：一致性用例夹具、`recovering_tail` 回归 | F-137、F-028、F-020 | REQ-804/902/703 |
| RA-15 | `benches/algorithm_perf.rs:40-68` | 在盘 | 直接复用（算法复刻）：`SplitMix64`+`below`+`shuffle` | F-007 | REQ-201 / TP-007 |
| RA-16 | `src/record/README.md` + `src/runner/README.md` | 在盘 | 仅作依据：尾行恢复语义；runner 两阶段持久化不复用（P1 D-3） | F-009、F-020、F-056 | REQ-902 / TP-061 |
| RA-17 | `verify/README.md` | 在盘 | 仅作依据；1 处 TMP 段待改写 | 文档 | 无 |
| RA-18 | `verify/results/*.txt`（7 个） | 在盘 | 复用为对照基线（禁止覆盖） | 不产生新文件 | REQ-101/801 回归守门 |

### 5.3 数据/状态变化与兼容/回滚

1. **无旧数据迁移**：全新项目（ANG-11）；只承诺 `PlayerViewV1` 与记录 `schema_version=1`。
2. **新增落盘**：`data/records/<seed>/` 五文件、`data/logs/*.jsonl`、`data/golden/*.json`、`data/cases/*.json`、`tests/fixtures/mjai/*.jsonl`。
3. **状态变化**：无既有状态被改写；四类有状态组件由 F-052/F-059/F-072/F-068 承载。
4. **回滚**：代码 = git（`req/REQ-20261214-001`）；数据 = 删 `data/`；vendor/verify 零写入；构建 = 删 `.build/`。
5. **兼容风险**：`settlement.json` 的 `replay_chain` 为新增键，旧记录缺该键时走「无链校验」并记 `[replay] chain=absent`。

---

## 6. 详细流程设计

### 6.1 主流程（启动 → 打完一局 → 终局落盘）

| 步 | 调用顺序（文件级） | 数据流 |
|---|---|---|
| 1 | `scripts/serve.ps1` → `python -X utf8 -m rimj.main --port 8765 --seed 20261214 --preset majsoul --players human,random,random,random` | argv → F-142 → F-041 |
| 2 | `F-042 parse_argv` → `validate` → `F-043 emit("[env] …")` | `Config` |
| 3 | F-140 已固化三元组；F-041 校验 `.build/target` 存在 | `[env] link target = gnu` |
| 4 | `F-050 ensure(cfg)` → `Popen(bridge.exe, stdin/stdout=PIPE, stderr=PIPE)` → `IF-B01 new` → `IF-B02 ready` | 桥接进程 + `config_digest` |
| 5 | 打印 `[engine] riichi-mahjong 0.1.0` / `[session] seed=…` | 与澄清件 §6.3 五行对应 |
| 6 | `F-061`/`F-063` 起 `ThreadingHTTPServer(("127.0.0.1",port))`；`bind` 失败 → `PORT_IN_USE` 非 0 退出 | `[server] listening …` |
| 7 | `F-070` 建 `data/records/<seed>/`；`F-023 detect` 无未完成快照 → 直接开局 | 目录 + `meta.json` |
| 8 | `F-052 start`：`IF-B03 wall{window_id:1,round_index:0,source:"seed"}`；桥接 `round_seed` + `wall_from_seed` → `Wall::from_tile_sequence` → `driver.submit(Wall)` | 牌山 136 张；`[session] round_start` |
| 9 | 回执 `IF-B05 step`：`accepted`、`invariant.failed=null`、`next={kind:"choose",window_id:2,pending:[T,F,T,F]}`（`seq` +1） | `F-052 _gate` → `PROCEED` |
| 10 | `F-053` 以 `next.pending` 建待答集（**不缓存**）；`F-055 arm`：真人 300s/270s，机器 3s | 定时器堆 |
| 11 | 对「真人 + 已开启的观战者」发 `IF-B06 view` → `F-047 validate_view` → `F-058 build` → `IF-W01 view` + `IF-W02 options`；机器座位只取 `IF-B07 options` | 下行帧 |
| 12 | 真人 `IF-W06 choose` → `F-064 route` → `F-063` → `F-045 parse_upstream` → **`F-048 validate_choice_shape`（形状）** → `F-039 verify` → `F-053` 判窗口 → `F-052 on_choose` | 上行帧 |
| 13 | `F-052` 冻结输入、`F-055 cancel`（取剩余）→ `IF-B04 submit` → 桥接 **`F-011 actparse`（唯一牌面解析）** → `driver.submit` → `F-006 check_all`（仅 accepted/locked）→ `IF-B05 step` | 回执含 `invariant{}` / `null` |
| 14 | **守卫顺序**（`Accepted`/`Locked`）：`_gate` ①`status` ②`invariant.failed` ③`next.kind`；`Rejected` 走 W4（无②，D-P2-09）；`PROCEED` 后 `F-070 append` + `F-074 recheck.run` | `commit_seq++`；`invariant.seq` 仅 accepted/locked +1 |
| 15 | 广播 `IF-W03 event`；按新 `pending` 重算并下发下一轮 `view`/`options`；`F-055` 重装定时器 | 循环 12~15 |
| 16 | `next.kind="await_wall"` → `RoundEnd`：`F-070 flush` → 写 `settlement.json`（含 `replay_chain`）→ 判连庄/进庄 → 下一局 `round_index+1` | 局末 |
| 17 | `next.kind="finished"` → `Finished`：写终局结算与顺位、`[session] game_finished`、冻结会话 | 终局 |

**历史局打开流程（REQ-703）**：`GET /replay/list` → 选 seed → `GET /replay/<seed>?step=n`（F-064 → F-072 → `IF-B11 replay`）→ `decode_jsonl_recovering_tail` → 截到第 n 个 `message_processed` → `verify_replay` → `project_state` → 22 字段 → 与 `settlement.replay_chain.steps[n].digest` 对账（`chain_ok`）→ 渲染；不一致 → `REPLAY_MISMATCH` 并停住。

### 6.2 异常流程

| 失败点 | 检测 | 处理 | 错误码 | 状态 | 回滚 |
|---|---|---|---|---|---|
| 端口占用 | `bind` `OSError` | 打印换端口提示 | `PORT_IN_USE` | → `Failed` 失败终止 | 无（未产生数据） |
| 桥接启动失败/立即退出 | `Popen` 后 2s 无 `ready` | 打印「桥接不可用，请检查构建」 | `BRIDGE_UNAVAILABLE` | → `Failed` | 删本次 `meta.json` |
| 桥接 EOF / 心跳 2s 超时 | stdout EOF、`pong` 超时 | 「请人工重启服务」，**不自动重启** | `BRIDGE_UNAVAILABLE` | → `Failed` | 保留现场；人工重启读快照 |
| 单行 JSON 解析失败 | `json.loads` 抛错 | 丢弃该行+计数；连续 3 行判不可用 | `PROTOCOL_ERROR` | 3 次后 → `Failed` | 同上 |
| `AwaitWall` 回执 ≠ `Accepted` | `IF-B05 status` | 视为实现缺陷，终止并留证 | `WALL_INVALID` | → `Failed` | 保留记录 |
| **上行串无法映射为 Choice**（如 `dahai 9z`） | `F-011 actparse` → `Unmappable` | 桥接回 `ILLEGAL_ACTION{reason:"unmappable"}`；**不调引擎、不产 `invariant`、不推 `seq`**；会话 W4 | `ILLEGAL_ACTION` | 保持 `Committing{seat}` | 局面不变 |
| 非法动作（在 options 之外） | 引擎 `Rejected(IllegalChoice)` | W4：记录 → 重试 1 次 → 取 `choices[0]`；**每次 rejected 均不产 `invariant`、不推 `seq`** | `ILLEGAL_ACTION{reason:"illegal_choice"}` | 保持 `Committing{seat}` | 局面不变（指纹一致） |
| 窗口号过期/幂等命中 | F-053 比对 | 只回错误帧，**不触碰引擎** | `STALE_WINDOW` | 保持 `Choose{pending}` | 局面不变 |
| 令牌非法 | F-039 返回 false | 回错误帧 | `TOKEN_INVALID` | 保持 | 局面不变 |
| 已让座仍提交 | F-057 `is_locked` | 回错误帧 + 界面只读 | `GOD_MODE_SEATED` | 保持 | 局面不变 |
| 超时 | F-055 到期 | 270s 提示；300s/3s 取 `Discard(drawn)` 或 `Pass` | — | → `CommittingAuto` | 对局继续 |
| 真人断线 | WS 关闭 | 停发该连接；不另设断线计时；300s 决策计时继续 | — | → `Paused` 连接暂停 | 300s 内重连即恢复 |
| 不变量失败 | `invariant.failed != null`（仅 accepted/locked） | 该步不落地、保存 `seed/window/seat/Ix`、终止该局 | `INVARIANT_VIOLATED` | → `Failed` | 保留现场记录 |
| 记录 flush 失败 | F-041 抛 | 立即中止、打印上下文、非 0 退出 | `RECORD_WRITE_FAILED` | → `Failed` | 不产生「可玩但不可复盘」中间态 |
| 快照与记录不一致 | F-024 摘要不符 | 放弃快照、打印差异、提示人工处理 | `INTERNAL_ERROR` | → `Failed` | 不从错误快照继续 |
| 复盘不一致 | `chain_ok=false` 或 `ReplayMismatch` | 界面显式告警并停在该步 | `REPLAY_MISMATCH` | `R4 Mismatch{n}` | 回安全步 |
| 复盘目标缺失 | `F-045 load` 缺件 | 提示「该局记录不存在或不完整」 | `REPLAY_NOT_FOUND` | `R0 Idle` | 不渲染 |
| WS 畸形帧 | F-033 抛 `Close{code}` | 关闭该连接，其他连接不受影响 | 1002/1003/1007/1009 | 连接级 | 会话保持 |
| 外部子进程崩溃 | F-053 EOF | 启发式接管（`B5`），记录一次故障事件 | — | `B5 TookOver` | 其他座位继续 |
| 未捕获异常 | 顶层 `except` | 该连接回 1011；会话线程异常 → `Failed` | `INTERNAL_ERROR` | → `Failed` | 保留现场 |

### 6.3 边界流程

| 场景 | 处理 |
|---|---|
| 空 JSON `{}` | 缺 `type` → `PROTOCOL_ERROR`，回 `error` 帧（不关连接） |
| 未知 `type` | **忽略**并记 `[server] unknown_type`，不崩溃（TP-036） |
| `window` 为 0/负数/非 int | `PROTOCOL_ERROR`（不进入引擎） |
| `choice_index` 越界（≥ `len(choices)`） | `PROTOCOL_ERROR`（形状非法，D-P2-04） |
| `action` 为空串 / >64 字符 / 含控制字符 | `PROTOCOL_ERROR`（形状非法） |
| 同一 `(window,seat)` 重复提交 | 第 2 次直接 `STALE_WINDOW`，不触碰引擎（幂等键） |
| `pending` 全 `false`（理论不可达） | 视为 `INTERNAL_ERROR` → `Failed`，留证 |
| 单局步数 > 50000 | `Failed`（沿用 `engine_stress.rs:57` 上限） |
| 牌山序列长度≠136 / 某牌 >4 副本 | `WALL_INVALID`，打印位置 |
| `seed=0` / `seed=u64::MAX` | 合法，PRNG 正常（WB-043） |
| `hint` 关闭后再开 | 不改 `legal_actions`（TP-025） |
| `replay step` 越界（<0 或 >N） | 前端按钮禁用 + 后端 422 `REPLAY_MISMATCH` |
| 复盘目录存在但缺 `settlement.json` | → `REPLAY_NOT_FOUND` |
| 单局记录 >1MB | 不阻断（NFR 观测项 P2） |
| 磁盘满 | `RECORD_WRITE_FAILED` → `Failed`（唯一处置） |
| 观战者在 `Finished` 才连入 | 直接进 `Replay` |
| **自动提交取不到合法默认动作** | 取 `Pass`；`Pass` 也不可用 → `Failed`（`ILLEGAL_ACTION`，不无限重试） |

### 6.4 调用与数据流

```
浏览器 ──HTTP/WS(JSON)──> F-064 router ──> F-063 ws_server ──> F-045 messages ──> F-052 match
                                   │                                              ├─> F-053 window（pending 重算）
                                   │                                              ├─> F-057 godmode（让座锁）
                                   │                                              ├─> F-055 timers
                                   │                                              └─> F-049 client ──stdio JSONL──> engine-bridge
                                   │                                                                                   ├─ F-005 driver
                                   │                                                                                   ├─ F-006 invariants ★
                                   │                                                                                   ├─ F-008 project
                                   │                                                                                   ├─ F-011 actparse（唯一牌面解析）
                                   │                                                                                   └─ F-010 record_out
                                   ├─> F-058 ui_model / F-059 spectator / F-060 masking（只消费 22 字段）
                                   ├─> F-071 reader / F-072 replay（只读 data/records）
                                   └─> F-070 writer（只在提交边界写）
```

**共享数据（唯一写入方）**

| 数据 | 写入方 | 读取方 | 约束 |
|---|---|---|---|
| `commit_seq` | F-052 | F-045/F-058/F-044 | 单调 +1，仅提交成功推进 |
| `invariant_seq` | F-049（取自 `step.invariant.seq`） | F-044、F-043 | **只读转发**，不参与裁决；只随 accepted/locked +1 |
| `pending` | F-053 | F-052/F-055/F-058 | **每轮由 `next` 重算**，绝不缓存 |
| `replay_chain` | F-070/F-043 | F-072 | 追加写，不重写 |
| 座位令牌 | F-065 | F-063/F-052 | 进程内随机盐，不落盘 |
| `godmode` 锁 | F-057 | F-052、F-070（留痕） | 不可逆 |

### 6.5 时序 / 并发 / 超时

- **线程模型**：主线程（`ThreadingHTTPServer.serve_forever`）+ 每连接 1 线程（F-063）+ 1 条会话线程（F-052）+ 1 条定时线程（F-055）+ 1 条桥接读线程（F-049）+ 1 条记录写线程（F-070）。**引擎只被会话线程调用**，桥接请求单飞。
- **锁顺序（固定）**：`session_lock` → `timers_lock` → `writer_lock`；`client_lock` 只在持有 `session_lock` 内获取；`writer_lock` 内不得取其他锁。
- **并发提交同一窗口**：两连接同时提交 → `session_lock` 串行化；后到者命中幂等键 → `STALE_WINDOW`。
- **超时表**：真人 300s（270s 提示）；机器 3s；桥接往返 2s；心跳 500ms/超时 2s；子进程回复 3s；快照恢复 5s；复盘跳转 1s。
- **定时器精度**：单线程最小堆；同座位可并存 270/300 两档；重连 `cancel` 返回已耗时（`remaining = 300s - elapsed`，不重置）。
- **失败恢复顺序**：`Failed` 后不自动重启；人工重启 → `F-023 detect` → `F-024 restore`（`expect_digest` 必须命中）→ `Recovering` → 按快照 `next` 落位。恢复点只在已 flush 的提交边界，故永不半更新。

---

## 7. 状态转移细化

> 「处理」为实现级步骤（指明函数/IF）。**守卫顺序（F-032 定稿）**：
> - **`Accepted` / `Locked` 回执**：固定 ①`status` → ②`invariant.failed` → ③`next.kind`；②非 `null` 立即 `Failed`，**不进入③任何分支**、不重试、不降级、不写结算。
> - **`Rejected` 回执**：**不存在②**（该次未产生 `invariant{}`，D-P2-09），只走 W4（①记录错误码 → 重试 1 次 → ②取 `choices[0]`）；`rejected` 不改变引擎状态、不推 `seq`。
> 状态与事件文字与 P1 §5.2.1 逐字一致；v3 新增 16 行出口见 `CommittingAuto`/`CommittingFallback`（F-033）。

### 7.1 会话生命周期（MOD-003）

| 当前状态 | 事件 | 守卫 | 处理 | 下一状态 | 副作用/错误 |
|---|---|---|---|---|---|
| `Idle` 未开局 | `launch` | 参数合法、端口可用、`F-023 detect`=None | `F-042 validate` → `F-050 ensure` → `IF-B01` → `F-070 init` → 发 `IF-B03 wall` | `AwaitWall` 等待送牌山 | 五行启动日志；`meta.json` 落盘 |
| `Idle` | `launch` | 检测到未完成快照（`snapshot.json` + 记录） | `F-024 restore(plan)`（`IF-B09`） | `Recovering` 快照恢复 | `[session] recovering seq=…` |
| `Idle` | `launch` | 参数非法/端口占用 | 打印原因 | `Failed` 失败终止 | `PORT_IN_USE`；退出码非 0 |
| `Idle` | `open_replay(seed)` | seed 存在且三件齐全 | `F-045 load` | `Replay` 复盘只读 | `[replay] open seed=…` |
| `Idle` | `open_replay(seed)` | 记录缺失/不完整 | 不进入 | `Idle` | `REPLAY_NOT_FOUND` |
| `Idle` | `peer_disconnected` | 无活动会话 | 仅标记 | `Idle` | 无 |
| `Recovering` 快照恢复 | `restore_ok` | `expect_digest` 命中且 `validate_snapshot_fields` 通过 | 按快照 `next` 落位；`commit_seq` 继承 | `Choose{pending}` 或 `AwaitWall` | `[session] recovered seq=… fingerprint=…` |
| `Recovering` | `restore_failed` | 摘要不符/校验失败 | 放弃快照，打印差异 | `Failed` | `INTERNAL_ERROR` |
| `AwaitWall` 等待送牌山 | `bridge.next == AwaitWall` | `window_id` 匹配 | `F-007 round_seed+wall_from_seed`（或显式序列）→ `IF-B03` | `CommittingWall` | `[session] round_start round_index=…` |
| `AwaitWall` | `peer_disconnected` | 真人在此态无待答 | 只标记连接断开 | `AwaitWall` | 牌山由会话层生成，不阻塞 |
| `AwaitWall` | `god_mode_on` | 进行中 + 用户确认 | `F-057 lock` + `F-070` 留痕 | `AwaitWall`（godmode） | `godmode.jsonl` 一行 |
| `CommittingWall` | `submit_result(Accepted)` | ①accepted ②`failed==null` ③`kind==choose` | `F-053` 以 `next.pending` 建队列；`F-055` 装三档计时 | `Choose{pending}` 等待座位选择 | 广播 `round_started`；`seq`+1 |
| `CommittingWall` | `submit_result(Accepted)` | ①accepted ②`failed!=null` | 保存 `Ix`+现场 | `Failed` | `INVARIANT_VIOLATED`；不进入③ |
| `CommittingWall` | `submit_result(其他)` | ①status≠accepted | W1 实现缺陷留证 | `Failed` | `WALL_INVALID` |
| `Choose{pending}` 等待座位选择 | `decision(seat, choice)` | seat∈pending ∧ 非 god ∧ 令牌有效 ∧ 窗口匹配 ∧ 形状合法 | F-052 冻结输入、`F-055 cancel`（取剩余） | `Committing{seat}` 提交在途 | `[session] decision seat=… window=…` |
| `Choose{pending}` | `stale_window` | 提交窗口≠当前 | `F-053` 直接拒，**不触碰引擎** | `Choose{pending}` | `STALE_WINDOW`；不发 view |
| `Choose{pending}` | `illegal_token` | 缺失/伪造/他人 | `F-039` 拒 | `Choose{pending}` | `TOKEN_INVALID` |
| `Choose{pending}` | `godmode_submit` | `F-057 is_locked` | 拒 | `Choose{pending}` | `GOD_MODE_SEATED` |
| `Choose{pending}` | `timeout(seat)` | 真人到 270s | 只发提示事件（不提交） | `Choose{pending}` | `event{detail:"timeout_warning"}` |
| `Choose{pending}` | `timeout(seat)` | 到硬阈值（真人 300s / 机器 3s） | 取 `Discard(drawn)` 或 `Pass` 自动提交 | `CommittingAuto` 自动提交在途 | `[session] timeout auto seat=…` |
| `Choose{pending}` | `peer_disconnected` | 有断线座位待答 | 停发该连接；**不新增断线计时**；300s 照常 | `Paused` 连接暂停 | `[session] paused seat=…` |
| `Choose{pending}` | `god_mode_on` | 进行中 + 确认 | `F-057 lock` + 留痕 | `Choose{pending}`（godmode） | 座位区只读 |
| `Choose{pending}` | `round_end` | `next.phase == End` | `F-070 flush` → 写 `settlement.json` → 算连庄/进庄 | `RoundEnd` 局间结算 | — |
| `Committing{seat}` 提交在途 | `submit_result(Accepted)` | ①accepted ②`null` ③`choose` 且 `window_id` 变化 | `F-053` 用回执重算 pending；广播 `event`；下发 `view`/`options` | `Choose{pending'}` | `commit_seq++`；`seq`+1；记录行追加 |
| `Committing{seat}` | `submit_result(Accepted)` | ①②③`kind==await_wall` | 局末入口：`F-070 flush` → 结算 | `RoundEnd` | 清 pending；`seq`+1 |
| `Committing{seat}` | `submit_result(Accepted)` | ①②③`kind==finished` | 写终局结算与顺位 | `Finished` 终局 | `[session] game_finished`；`seq`+1 |
| `Committing{seat}` | `submit_result(Locked)` | ①`locked` ②`failed==null`（**D-P2-01 方案 A：仍校验**） | **W3**：作废本轮座位循环、保留 `receipt.next`、`F-053` 把该座位移出待答集、**立刻回外层 `next()`**；**不重试、不降级、不改 `commit_seq`、不写结算** | `Locked` 窗口结算等待 | `event{mjai:{type:"none"},detail:"locked"}`；`[session] locked window=… seat=…`；`seq`+1 |
| `Committing{seat}` | `submit_result(Locked)` | ①`locked` ②`failed!=null` | 保存 `Ix`+现场 | `Failed` | `INVARIANT_VIOLATED`（`Locked` 路径同样受检） |
| `Locked` 窗口结算等待 | `next_recheck` | `kind==choose` ∧ `window_id` 不变 | `F-053` 用同一 `pending` 继续征求**未锁定**座位（已锁定座位不再问） | `Choose{pending''}` | 无事件（窗口未结算） |
| `Locked` | `next_recheck` | `kind==choose` ∧ `window_id` 变化 | 窗口已结算：清空 `asked`，按新回执重建 | `Choose{pending'}` | `commit_seq++`；广播结算事件 |
| `Locked` | `next_recheck` | `kind==await_wall` | 结算完成 → 局末 | `RoundEnd` | 清 pending |
| `Locked` | `next_recheck` | `kind==finished` | 结算完成 → 终局 | `Finished` | — |
| `Locked` | `timeout(seat)` | 其余座位到点 | 按 W5 取默认动作提交（只对剩余待答座位） | `CommittingAuto` 自动提交在途 | `[session] timeout auto` |
| `Locked` | `peer_disconnected` | 有断线待答 | 同 `Choose{pending}` 口径 | `Paused` | 不新增计时 |
| `Committing{seat}` | `submit_result(Rejected)` | ①rejected（**无②：该次不产生 `invariant{}`，D-P2-09**）②重试计数=0 | W4：记录 `ILLEGAL_ACTION{reason}`，同座位重试一次；**不推 `seq`、不推进状态** | `Committing{seat}` | `ILLEGAL_ACTION`；`invariant=null` |
| `Committing{seat}` | `submit_result(Rejected)` | ①rejected（无②）②重试计数=1 | W4：取 `choices[0]` 提交；仍失败 | `CommittingFallback` 降级提交在途 | `ILLEGAL_ACTION`；`seq` 仍不变 |
| `CommittingAuto` 自动提交在途 | `submit_result(Accepted)` | ①accepted ②`failed==null` ③`choose`（`window_id` 变化） | 与 `Committing{seat}` 同路径；记录行标 `auto=timeout` | `Choose{pending'}` | `commit_seq++`；`seq`+1；`[session] auto_committed seat=…` |
| `CommittingAuto` 自动提交在途 | `submit_result(Accepted)` | ①②③`kind==await_wall` | 局末入口：flush → 结算 | `RoundEnd` | 清 pending；`seq`+1 |
| `CommittingAuto` 自动提交在途 | `submit_result(Accepted)` | ①②③`kind==finished` | 写终局结算 | `Finished` | `seq`+1 |
| `CommittingAuto` 自动提交在途 | `submit_result(Accepted)` | ①accepted ②`failed!=null` | 保存现场 | `Failed` | `INVARIANT_VIOLATED` |
| `CommittingAuto` 自动提交在途 | `submit_result(Locked)` | ①`locked` ②`failed==null` | W3：移出待答集，回外层 `next()` | `Locked` 窗口结算等待 | `seq`+1；`[session] locked` |
| `CommittingAuto` 自动提交在途 | `submit_result(Rejected)` | ①rejected（无②） | 自动提交**再取一次**「下一个可用默认动作」（`Discard(drawn)` → `Pass`）；**若 `Pass` 也不可用 → `Failed`**（不无限重试） | `CommittingAuto`（第二次）或 `Failed` | `ILLEGAL_ACTION`；`seq` 不变 |
| `CommittingAuto` 自动提交在途 | `bridge_failed` | 桥接 EOF/2s | 打印人工重启 | `Failed` | `BRIDGE_UNAVAILABLE` |
| `CommittingAuto` 自动提交在途 | `record_write_failed` | flush 失败 | 立即中止 | `Failed` | `RECORD_WRITE_FAILED` |
| `CommittingFallback` 降级提交在途 | `submit_result(Accepted)` | ①accepted ②`failed==null` ③`choose`（`window_id` 变化） | 同 `Committing{seat}` 路径；记录行标 `fallback=true,index=0` | `Choose{pending'}` | `commit_seq++`；`seq`+1 |
| `CommittingFallback` 降级提交在途 | `submit_result(Accepted)` | ①②③`kind==await_wall` | 局末入口 | `RoundEnd` | 清 pending；`seq`+1 |
| `CommittingFallback` 降级提交在途 | `submit_result(Accepted)` | ①②③`kind==finished` | 终局 | `Finished` | `seq`+1 |
| `CommittingFallback` 降级提交在途 | `submit_result(Accepted)` | ①accepted ②`failed!=null` | 保存现场 | `Failed` | `INVARIANT_VIOLATED` |
| `CommittingFallback` 降级提交在途 | `submit_result(Locked)` | ①`locked` ②`failed==null` | W3：移出待答集，回外层 `next()` | `Locked` | `seq`+1 |
| `CommittingFallback` 降级提交在途 | `submit_result(Rejected)` | ①rejected（无②） | **W4 已用尽**（重试 1 次 + 降级 1 次均被拒）→ 终止该局 | `Failed` | `ILLEGAL_ACTION`；无第二次降级 |
| `CommittingFallback` 降级提交在途 | `bridge_failed` | 桥接不可用 | 打印人工重启 | `Failed` | `BRIDGE_UNAVAILABLE` |
| `CommittingFallback` 降级提交在途 | `record_write_failed` | flush 失败 | 立即中止 | `Failed` | `RECORD_WRITE_FAILED` |
| `Committing*` | `invariant_violated` | ②`failed!=null`（I1~I6 任一，仅 accepted/locked） | 该步不提交、保存 `Ix`+现场、终止该局 | `Failed` | `INVARIANT_VIOLATED`；不重试不复算 |
| `Paused` 连接暂停 | `reconnect(token)` | 令牌有效、座位一致、300s 未到期 | `F-055` 按**已耗时扣减**重装；`IF-B06 view` 重发 view+options+锁定态 | `Choose{pending}` | `[session] reconnected seat=… remaining=…ms` |
| `Paused` | `reconnect_late(token)` | 令牌有效、座位一致、300s 已到期且已自动摸切 | 仅重发当前视图；旧窗口动作判 `STALE_WINDOW` | `Choose{pending'}` | `[session] reconnect_late seat=…`；**无座位接管** |
| `Paused` | `timeout(seat)` | 300s 决策计时到点（断线与否同口径） | W5 自动摸切，对局继续 | `CommittingAuto` 自动提交在途 | `[session] timeout auto seat=…` |
| `Paused` | `bridge_failed` | 桥接不可用 | 打印人工重启 | `Failed` | `BRIDGE_UNAVAILABLE` |
| `Paused` | `session_abort` | 人工停止（Ctrl+C） | 终止该局并保留现场 | `Failed` | `[fault] session_abort` |
| `RoundEnd` 局间结算 | `next_round` | 未到终局条件 | `round_index+1` 派生牌山；保留供托/本场 | `AwaitWall` | `settlement.json` 已写 |
| `RoundEnd` | `game_finished` | 到终局条件 | 写终局结算与顺位、冻结会话 | `Finished` | — |
| `Finished` 终局 | `open_replay(seed)` | 记录完整 | `F-045 load` | `Replay` 复盘只读 | 只读 |
| `Finished` | `peer_disconnected` | 只读态 | 只标记 | `Finished` | 不暂停 |
| `Replay` 复盘只读 | `seek(n)` | `0≤n≤N` | 见 §7.4 游标机 | `Replay` | — |
| `Replay` | `open_replay(other)` | 另一局完整 | 切换目标并重置游标 | `Replay` | — |
| `Replay` | `peer_disconnected` | 只读态 | 重连后重发当前步视图 | `Replay` | — |
| `Replay` | `close_replay` | — | 释放游标 | `Finished` | — |
| `AwaitWall` / `Choose{pending}` / `Committing{seat}` / `RoundEnd` | `bridge_failed` | 桥接 EOF 或心跳超时（2s） | 打印「桥接异常退出，请人工重启服务」；**不做自动重启/自愈** | `Failed` | `BRIDGE_UNAVAILABLE` |
| `Choose{pending}` / `Committing{seat}` / `RoundEnd` | `record_write_failed` | 提交边界 flush 失败 | 立刻中止、打印错误上下文、非 0 退出；**不得降级为可玩不可复盘** | `Failed` | `RECORD_WRITE_FAILED` |
| `Failed` 失败终止 | `—`（终态） | — | 打印上下文（window/seat/reason/失败项）、保留现场记录 | — | 由人排查后**人工重启**；不自动恢复 |

### 7.2 `Locked` 的实现级处理（一等状态；D-P2-01 = 方案 A）

1. **进入**：`driver.submit` 返回 `status="locked"`（`flow.rs:168-172`：`lock_response` 成功但 `can_close_early` 为假，同时产生 `GameChange::ResponseLocked`，`:162-164`）。回执仍带 `next`，**`next` 是权威**。
2. **校验**：`F-006 check_all` **照常执行**并上报 `invariant{}`（`seq`+1）；`failed != null` 则当步转 `Failed`（D-P2-01）。
3. **不做的事**：不判错、不重试、不降级、不写结算、**不改 `commit_seq`**、不广播局面变更。
4. **回执 `next` 重算 pending**：`F-053.recompute(receipt.next)` —— `self.pending = next.pending`（**整体替换**，不做增量合并），并把该座位加入 `self.locked_seats`。
5. **绝不缓存 pending**：`self.pending` 只能由「最近一次 `next`」赋值；**禁止** `self.pending |= seat` / `pending[seat]=False` 这类自维护写法（评审项 + WB-024）。
6. **窗口结算唯一判据（三者取一）**：①`next.window_id` 变化；②`next.kind=="await_wall"`；③`next.kind=="finished"`。只有命中才清空 `locked_seats` 与待答集。
7. **同窗口继续**：`next.kind=="choose"` 且 `window_id` 不变 → 对 `pending` 中仍为 `true` 且不在 `locked_seats` 的座位继续征求。
8. **禁止重复提交**：已锁定座位再提交 → `RejectReason::AlreadyLocked` → 对外 `STALE_WINDOW`；同一 `window_id` 再提交 → `WrongWindow` → `STALE_WINDOW`。
9. **可观测**：每次 `Locked` 写 `[session] locked window=… seat=…` + 一条 `[invariant]`；`commit_seq` 不变，界面显示「等待其他玩家」。
10. **回归守门**：TP-010/TP-011 + WB-023~WB-027；未处理 `Locked` 的历史后果是 500 局失败 246 局（澄清件 §1 痛点 1）；骨架沿用 `examples/engine_stress.rs:94-103` 的 `Locked => break`（RA-2）。

### 7.3 观战模式（MOD-004 / MOD-005）

> 「进行中」= 会话阶段 ∈ {`AwaitWall` 等待送牌山, `Choose{pending}` 等待座位选择} 且未 `Finished`；`Idle/RoundEnd/Finished/Replay/Failed` 不满足。

| 当前状态 | 事件 | 守卫 | 处理 | 下一状态 | 副作用/错误 |
|---|---|---|---|---|---|
| `M0` 未开观战 | `open_follow(seat)` | 进行中 | `F-059 follow`；他家 `F-060` 遮蔽 | `M1` Follow{seat} | `IF-W09 mode{…banner:"跟随视角 · 跟随座位 N"}` |
| `M0` 未开观战 | `open_god` | 进行中 + `confirm=true` | `F-057 lock` + 留痕 + 改订阅全知 | `M2` God | `banner:"上帝视角 · 跟随座位 —"`；`godmode.jsonl` |
| `M0` 未开观战 | `open_god` | 进行中 + 未确认 | 不下发，回提示 | `M0` | `error{detail:"需显式确认"}` |
| `M1` Follow{seat} | `switch_mode(god)` | 进行中 + 确认 | 同 `open_god` | `M2` God | 失去座位提交能力 |
| `M1` Follow{seat} | `switch_mode(follow, other)` | 进行中 | 重订阅 | `M1` Follow{other} | 横幅座位号更新 |
| `M1` Follow{seat} | `round_end` | 局/场结束 | 切为复盘全可见 | `M3` Replay{N} | 横幅「复盘 · 跟随座位 —」 |
| `M2` God | `switch_mode(follow)` | — | **拒绝** | `M2` | `error{detail:"上帝视角不可逆"}` |
| `M2` God | `submit(seat)` | — | `F-057 is_locked` | `M2` | `GOD_MODE_SEATED`，局面不变（U3） |
| `M2` God | `game_finished` | — | 进入复盘 | `M3` | — |
| `M3` Replay{step} | `seek(n)` | `0≤n≤N` | 见 §7.4 | `M3{n}` | — |
| `M3` Replay{step} | `switch_mode(follow)` | 对局已结束 | **拒绝** | `M3` | `error{detail:"复盘仅对已结束对局"}` |
| `M3` Replay{step} | `peer_disconnected` | 只读 | 重连重发当前步 | `M3` | — |

### 7.4 复盘游标（MOD-007）

> `seed` 来源：`/replay/list` 项或路径参数；两者都先过「三件齐全」守卫，不通过 → `REPLAY_NOT_FOUND`，不进 `R1`。

| 当前状态 | 事件 | 守卫 | 处理 | 下一状态 | 副作用/错误 |
|---|---|---|---|---|---|
| `R0 Idle` | `load(seed)` | `meta+events+settlement` 齐全 | `F-045 load`；`N` = `message_processed` 行数；建步索引 | `R1 Loaded{N}` | `[replay] loaded seed=… N=…` |
| `R0 Idle` | `load(seed)` | 缺件/seed 不存在 | 不渲染 | `R0 Idle` | `REPLAY_NOT_FOUND` |
| `R1 Loaded{N}` | `seek(n)` | `0≤n≤N` | `IF-B11 replay{step:n}` | `R2 Seeking{n}` | — |
| `R2 Seeking{n}` | `replay_matches` | `F-047 compare` 空 且 `chain_ok` | 渲染第 n 步 | `R3 InSync{n}` | 时间轴 `[n/N]` |
| `R2 Seeking{n}` | `replay_mismatch` | 任一字段不同 或 `chain_ok=false` | 显式告警并停住；禁用 ▶/▶▶ | `R4 Mismatch{n}` | `REPLAY_MISMATCH{step,field}`；禁止静默展示 |
| `R3 InSync{n}` | `step(±1)/first/last` | 目标 ∈ `[0,N]` | 跳转 | `R2 Seeking{n'}` | `n=0` 禁 ◀◀/◀；`n=N` 禁 ▶/▶▶ |
| `R3 InSync{n}` | `seek(n)` | 越界 | 拒绝 | `R3` | `REPLAY_MISMATCH`（422） |
| `R4 Mismatch{n}` | `acknowledge` | 用户确认 | 清告警回安全位 | `R1 Loaded{N}` | — |
| `R4 Mismatch{n}` | `step(±1)` | — | **禁用** | `R4` | — |

### 7.5 机器座位（MOD-006）

| 当前状态 | 事件 | 守卫 | 处理 | 下一状态 | 副作用/错误 |
|---|---|---|---|---|---|
| `B0 Stopped` | `spawn` | kind∈{random,heuristic,external} | `F-069 make` 或 `F-068 spawn` | `B1 Starting` | `[session] bot_start seat=…` |
| `B1 Starting` | `ready` | 握手/首行正常 | 就绪 | `B2 Ready` | — |
| `B1 Starting` | `spawn_failed` | — | 降级启发式 | `B5 TookOver` | `[fault] bot_spawn_failed seat=…` |
| `B2 Ready` | `prompt(window, choices)` | 该座位∈pending | 下发 choices；装 3s | `B3 Waiting` | — |
| `B3 Waiting` | `reply(choice)` | choice∈choices | 提交给会话层 | `B2 Ready` | — |
| `B3 Waiting` | `reply(choice)` | choice∉choices | W4 降级 | `B3 Waiting` | `ILLEGAL_ACTION`（记录） |
| `B3 Waiting` | `timer_fire` | >3s | W5 取 `Discard(drawn)`/`Pass` | `B4 TimedOut` | `[session] bot_timeout seat=…` |
| `B4 TimedOut` | `submitted` | — | 记录一次超时 | `B2 Ready` | — |
| `B3 Waiting` | `child_exit` | EOF/崩溃 | 启发式接管，其他座位继续 | `B5 TookOver` | `[fault] bot_took_over seat=…` |
| `B5 TookOver` | `round_end` | 允许重试 | 局末再拉起一次 | `B1 Starting` | `[fault] bot_restart seat=…` |

### 7.6 无状态组件 + 「每个非终态都有出口」可核验清单（F-033 闭环）

`F-045/046/047/048`（契约与白名单校验）与 `F-074/075`（纯函数断言）**无状态可转移**；`F-006` 仅持有 `seq` 计数器与计时累加器。

| 非终态 | 出口事件（本设计已给行） | 行数 |
|---|---|---|
| `Idle` 未开局 | `launch`×3 / `open_replay(seed)`×2 / `peer_disconnected` | 6 |
| `Recovering` 快照恢复 | `restore_ok` / `restore_failed` | 2 |
| `AwaitWall` 等待送牌山 | `bridge.next == AwaitWall` / `peer_disconnected` / `god_mode_on` / `bridge_failed`（多状态行） | 4 |
| `CommittingWall` | `submit_result(Accepted)`×2 / `submit_result(其他)` | 3 |
| `Choose{pending}` 等待座位选择 | `decision` / `stale_window` / `illegal_token` / `godmode_submit` / `timeout`×2 / `peer_disconnected` / `god_mode_on` / `round_end` / `bridge_failed` / `record_write_failed` | 12 |
| `Committing{seat}` 提交在途 | `Accepted`×3 / `Locked`×2 / `Rejected`×2 / `invariant_violated` / `bridge_failed` / `record_write_failed` | 9 |
| `CommittingAuto` 自动提交在途 | `Accepted`×4 / `Locked` / `Rejected` / `bridge_failed` / `record_write_failed` | 8（v3 新增） |
| `CommittingFallback` 降级提交在途 | `Accepted`×4 / `Locked` / `Rejected` / `bridge_failed` / `record_write_failed` | 8（v3 新增） |
| `Locked` 窗口结算等待 | `next_recheck`×4 / `timeout` / `peer_disconnected` | 6 |
| `Paused` 连接暂停 | `reconnect` / `reconnect_late` / `timeout` / `bridge_failed` / `session_abort` | 5 |
| `RoundEnd` 局间结算 | `next_round` / `game_finished` / `record_write_failed` | 3 |
| `Finished` 终局 | `open_replay(seed)` / `peer_disconnected` | 2 |
| `Replay` 复盘只读 | `seek(n)` / `open_replay(other)` / `peer_disconnected` / `close_replay` | 4 |
| `M0`/`M1`/`M2`/`M3` | §7.3 各状态合计 12 行 | 12 |
| `R0`~`R4` | §7.4 各状态合计 9 行 | 9 |
| `B0`~`B5` | §7.5 各状态合计 10 行 | 10 |
| `Failed` | （终态，无出口） | — |

**核验方式**：上表每行的出口事件均可在 §7.1/§7.3/§7.4/§7.5 找到「当前状态」为对应状态的表格行；`CommittingAuto`/`CommittingFallback` 各有 8 行出口，**P1 §5.2.5「每个非终态都有出口」在本阶段可逐条核验**。

---

## 8. NFR/DFX 实现细化

### 8.1 澄清件 §7 十六类指标逐条实现

| 指标 | 实现措施 | 验证方式 |
|---|---|---|
| 性能/容量：三档压测门槛 | 引擎层 F-025（release 进程内直连，含每步 I1~I6，输出逐项 µs）；会话层常驻子进程、单行 JSONL、视图按需、一次往返、增量投影、异步落盘；链路层单连接广播 | TP-004/058/059；TP-005 计数（`accepted+locked`）；超 2ms 按 §1.5 提请重裁 |
| 可用性/可靠性：失败回滚与超时降级 | 单步提交是唯一一致性边界（F-052 只在 `PROCEED` 后 `commit_seq++`）；`failed==null` 才落地；W1~W5 降级；人工重启 + F-024 restore | TP-014/015/016/017/061/068；TP-006 |
| 可扩展性：后续扩展点 | **不适用（P3）**：不建抽象层、不预留三麻/多真人扩展点 | 仅登记 |
| 安全：观测泄漏与会话校验 | 投影只在 Rust（F-008）；22 字段白名单（F-047）；三把锁（F-065/F-053/F-057）；分层 import（F-106）；`invariant{}` 不下发 | V1~V5 + U1~U6、TP-033/034/043/049/050 |
| 隐私/数据保护：真人身份信息 | 记录/日志字段白名单（F-043/F-073）；`session_id` 不派生身份；不采集 UA/IP/昵称 | TP-063（F-149） |
| 合规：许可证合规 | 仅 vendor 引擎（MIT OR Apache-2.0）+ 缓存内 serde 系；不接 AGPL；`docs/…/deps.md` | 依赖清单审查 |
| 兼容性：对外 Schema | `schema_version=1` 必填（F-047）；`parseView` 拒绝非 1（F-081）；未知 `type` 忽略（F-045） | TP-018、TP-023、TP-036 |
| 可维护性：契约版本化与依赖方向 | F-047 单一真相；F-046 错误码单表 + §3.7.1 归属表；F-006 唯一实现；F-109 R1~R7 | TP-005④、TP-024、TP-043、TP-056③ |
| 可测试性：确定性与用例独立性 | F-007 seed 决定牌山；F-135 假桥接（含 `invariant:null`）；F-133 独立运行；F-006 计数可观察；F-122 预设联动 | TP-003/012/057/005 |
| 可观测性：每局可复盘 | 五文件 + `replay_chain`；`/replay/list`；阶段日志；`/healthz` 带 `invariant_seq` | TP-060/065/066 |
| 易用性/可访问性：界面可用性 | 9 分区固定栅格（F-084）；快捷键（F-081）；破坏性动作二次确认 | F-085 自检页 + TP-042/044/046 |
| 可移植性/部署：运行环境收敛 | F-140 固化三元组/目录；零三方 Python 依赖（F-106）；离线可构建 | TP-001 附带断言 + 断网构建 |
| 本地化/国际化：多语言 | **不适用（P3）**：文案集中 F-046 与前端常量 | 仅登记 |
| 数据保留/备份：记录保留策略 | 全保留不清理；单局自包含；`RECORD_WRITE_FAILED` 即中止；`verify/results/*` 不改写 | TP-060/068；F-132 体积 |
| 成本/资源：记录体积与构建资源 | `.build/target` 外置；单局 <1MB；首次构建计时入 `docs/…/build-log.md` | F-132 + 手工计时 |
| 运维/可操作性：启动与排障 | 端口占用非 0 退出；十一条阶段标记；`/healthz` 含 `invariant_seq`；`recovering` 标记 | TP-027/061 |

### 8.2 性能预算（会话层 P95 <50ms/局，含桥接、不含网络）

| 项 | 单次预算 | 次数/局 | 小计 |
|---|---|---|---|
| 引擎 `submit`（含 I1~I6 全量校验） | ≤0.9ms → 待 M0 重测（A-6） | 100~150 | 见下注 |
| 桥接往返 | ≤150µs | 100~150 | ≤22.5ms |
| 投影（增量 + 22 字段，只真人 1 座位） | ≤80µs | 100~150 | ≤12ms |
| 记录行追加（入队，不 fsync） | ≤5µs | 100~150 | ≤0.75ms |
| `replay_chain` 步摘要 | ≤5µs | 100~150 | ≤0.75ms |
| `recheck` I1~I5（可见量） | ≤20µs | 100~150 | ≤3ms |
| 定时器/锁/调度 | ≤10µs | 100~150 | ≤1.5ms |

> **注**：§8.1 的引擎层判据是**单局均值 <2ms**（不是每次提交）；`engine_stress.rs` 原基线 896µs/局不含校验。**每步 I1~I6 使单次 submit 变慢**，故 M0/M5 必须先测 `wanju_stress` 均值与逐项 µs；若超 2ms 按 §1.5 提请重裁（不得减少校验频度，也不得把校验移出计时口径）。会话层若超 50ms，按 P1 §7.2 四级降级；最后手段 **D-7 需评审**。

### 8.3 可靠性 / 失败恢复矩阵

| 失败 | 一致性边界 | 是否半更新 | 恢复动作 | 判据 |
|---|---|---|---|---|
| 提交前崩溃 | 未产生提交 | 否 | 人工重启 → 快照 | TP-061 |
| 提交中崩溃（记录已写、回执未处理） | 已 flush 的 `message_received` 无配对 `message_processed` | **否**（`decode_jsonl_recovering_tail` 丢弃尾行） | 人工重启 → 上一批次 | F-020 + TP-061 |
| 结算前崩溃 | flush 先于结算写 | 否 | 重算结算 | TP-060 |
| 记录写失败 | 提交边界 | 中止（不留可玩不可复盘的局） | 人工排查磁盘后重启 | TP-068 |
| 桥接崩溃 | 进程级隔离 | 否 | 人工重启 | TP-061 |
| 外部子进程崩溃 | 座位级隔离 | 否 | 局末重拉一次 | TP-039 |

### 8.4 安全 / 隐私实现

- **信任边界链路**：WS 帧层（F-062）→ 契约层（`type` 白名单、字段类型、`schema_version`、**`validate_choice_shape`**，F-045/047/048）→ 授权层（令牌 F-065、窗口 F-053、godmode F-057）→ **桥接（唯一牌面解析 + 合法性判定，D-P2-04）**。
- **单源门禁（职责级）**：`invariant{}` 构造/写回只在 F-006；`rimj/**` 只读 `failed`；F-074 白名单。**统一措辞**：`rimj.session` **不参与放行裁决、只按桥接结论执行中止**。
- **令牌**：`secrets.token_urlsafe(24)`，进程内 `{token: seat}`，不落盘、不进日志。
- **回环绑定**：`127.0.0.1` 硬编码在 F-042 常量，**不暴露**改绑配置。
- **隐私**：白名单字段 = `{seed, round, seat, tile, action, scores, timestamp, session_id, window, status, code, commit_seq, invariant_seq, dur_us, stage, msg}`；日志不打印手牌与牌山。

### 8.5 DFX 七维（继承 P1）

| 维 | 实现落点 |
|---|---|
| 可靠性 | §8.3 矩阵 + 三个进程级隔离点 |
| 性能 | §8.2 预算 + P1 §7.2 九条硬约束 |
| 安全 | §8.4 |
| 可维护性 | 单向依赖 + F-106/F-107/F-108/F-109 四道静态门禁 + §3.7.1 归属表 |
| 可测试性 | F-135 假桥接、F-136 原始 WS 客户端、F-137 夹具、F-085 自检页 |
| 可观测性 | §12.2 日志 + §12.3 `/healthz` + `replay_chain` |
| 兼容/移植 | §12.6 |

---

## 9. 白盒测试设计（WB-001~WB-108）

| ID | 模块 | 覆盖点（分支/条件/边界/异常） | 方法 | 预期 |
|---|---|---|---|---|
| WB-001 | MOD-005 | 握手：`Accept = b64(sha1(key+GUID))` | 固定 key 单测（F-090） | 与 RFC 示例值相等；101 |
| WB-002 | MOD-005 | 握手失败分支：key 长度非法 / 版本≠13 / 缺 Upgrade | 3 组畸形请求 | 400 或关闭 |
| WB-003 | MOD-005 | 客户端帧未置掩码位 | `mask=0` 文本帧 | `Close{1002}`；进程存活 |
| WB-004 | MOD-005 | opcode∈{3,4,0xB,0xF}、RSV1~3 非零 | 逐类构造 | `Close{1002}` |
| WB-005 | MOD-005 | 文本帧非法 UTF-8（含跨片断字） | 注入 `\xC3\x28` | `Close{1007}` |
| WB-006 | MOD-005 | 长度 125/126/65535/65536 与 >1MB | 六组长度 | 前四正常；>1MB → `1009` |
| WB-007 | MOD-005 | 分片：首片+续片+末片；中途插 ping | 三段 + 控制帧 | 正确拼接；ping 回 pong |
| WB-008 | MOD-005 | 二进制数据帧（0x2）与二进制分片 | 构造 | 解析成功，协议层回 `1003` |
| WB-009 | MOD-005 | 关闭帧：正常握手；负载长度 1；保留状态码 | 三组 | 正常回关；长度 1 → `1002` |
| WB-010 | MOD-005 | 缓冲下溢：半个帧头 / 半个负载 | 分两次 `feed` | 不抛异常；拼完整才产出 |
| WB-011 | MOD-005 | 单 TCP 段多帧 + 跨段单帧 | 合并/拆分投递 | 帧数与内容一致 |
| WB-012 | MOD-005 | 服务端帧编码不带掩码、FIN=1 | 编码单测 | 首字节 `0x81`；无掩码位 |
| WB-013 | MOD-002 | 半行（无 `\n`）到达 | 写半行后等待 | 不解析；超 2s → `BRIDGE_UNAVAILABLE` |
| WB-014 | MOD-002 | EOF（子进程退出） | `kill` 子进程 | `BRIDGE_UNAVAILABLE`；会话 `Failed` |
| WB-015 | MOD-002 | 连续 3 行解析失败 | 注入 3 行坏 JSON | 第 3 行后判不可用 |
| WB-016 | MOD-002 | 请求超时（2s 无响应） | 假桥接不回 | `BRIDGE_UNAVAILABLE`；不重试 |
| WB-017 | MOD-001 | 单行 >4096 字节 | 注入长行 | `PROTOCOL_ERROR`；不 panic |
| WB-018 | MOD-002 | 响应 `id` 与请求不匹配 | 假桥接回错 id | 丢弃该响应继续等待 |
| WB-019 | MOD-002 | `stderr` 混入协议流 | 日志写 stdout | 判 `PROTOCOL_ERROR` |
| WB-020 | MOD-002 | 心跳：500ms `ping`；2s 无 `pong` | 假桥接延迟 | 连续丢包后判不可用 |
| WB-021 | MOD-001 | `AwaitWall` + `Wall` → `Accepted` | 单测 | `accepted`，`next.kind=choose` |
| WB-022 | MOD-001 | `AwaitWall` 回执非 `Accepted` | 伪造回执 | `WALL_INVALID` → `Failed` |
| WB-023 | MOD-001 | `Locked` → 立即回外层 `next()` | 构造双响 | 不报错、不跳过其他座位 |
| WB-024 | MOD-003 | `Locked` 后**同窗口**继续征求剩余 pending | 断言 `pending` 来源 | `pending` 仅由 `next` 赋值 |
| WB-025 | MOD-003 | `Locked` 后 `window_id` 变化 | 构造窗口推进 | 清空 `locked_seats` |
| WB-026 | MOD-003 | `Locked` → `AwaitWall` | 构造 | 转 `RoundEnd`，清 pending |
| WB-027 | MOD-003 | `Locked` → `Finished` | 构造 | 转 `Finished` |
| WB-028 | MOD-001 | `AlreadyLocked`（重复锁定座位） | 二次提交 | `STALE_WINDOW` |
| WB-029 | MOD-001 | `WrongWindow`（旧窗口号） | 提交 `window-1` | `STALE_WINDOW`；指纹不变 |
| WB-030 | MOD-003 | 幂等键 `(window,seat)` 重复提交 | 连提两次 | 只多 1 条事件；第 2 次 `STALE_WINDOW` |
| WB-031 | MOD-001 | I1 点数守恒：Σ点数 ≠ 起始总分 | 注入改分 | 当步 `failed="I1"` |
| WB-032 | MOD-001 | I2 牌数 136：多出第 137 张 | 注入重复副本 | `failed="I2"` |
| WB-033 | MOD-001 | I3 每牌 ≤4：第 5 副本 | 注入 `copy=4` | `failed="I3"` |
| WB-034 | MOD-001 | I4 手牌张数与阶段不符 | 14 张阶段删 1 张 | `failed="I4"` |
| WB-035 | MOD-001 | I5 副露结构非法 | 三种注入 | `failed="I5"` |
| WB-036 | MOD-001 | I6 非法组合 | 三种注入 | `failed="I6"` |
| WB-037 | MOD-001 | `seq` 单调 +1 且 **== `accepted` + `locked` 次数**；`checked` 恒 6 项；`rejected` 不 +1（D-P2-02/D-P2-09） | 计数断言（含 1 次 W4 rejected） | 等式成立；注入 rejected 后 `seq` 不变；无早退 |
| WB-038 | MOD-001 | 逐项耗时累加与总耗时一致 | 计时断言 | `Σus ≤ 总us`；各项 >0 |
| WB-039 | MOD-001 | 六项全跑（无短路/早退） | 同时制造 I1 与 I3 非法 | 报告含两项证据 |
| WB-040 | MOD-001 | 失败即当步返回且不推进 | 注入 + 观察 `commit_seq` | `commit_seq` 不变；会话 `Failed` |
| WB-041 | MOD-001 | 同 seed 两次牌山逐元素相同 | 136 元素 | 完全相同 |
| WB-042 | MOD-001 | 异 seed 牌山不同（统计） | 100 个 seed | ≥99 个互不相同 |
| WB-043 | MOD-001 | 边界 seed：0 / 1 / `u64::MAX` | 三例 | 不 panic；牌山合法 |
| WB-044 | MOD-001 | `round_seed(seed,i)` 相邻局不同 | i=0..7 | 8 个值互不相同 |
| WB-045 | MOD-001 | 显式序列 134/138、非法 token、>4 副本 | 四组 | `WALL_INVALID`，含位置 |
| WB-046 | MOD-001 | 赤五分配 | `tile_sequence` 往返 | 还原一致 |
| WB-047 | MOD-001 | `to_tile_sequence` 长度恒 272 | 三种牌山 | 长度 272、字符集合法 |
| WB-048 | MOD-001 | 22 字段集合双向相等 | 集合断言 | 不缺不多；`schema_version=1` |
| WB-049 | MOD-001 | 无任何牌山字段/顺序（V2） | 键名+值负向检索 | 0 命中 |
| WB-050 | MOD-001 | 他家手牌为 `None`/缺省（V1） | 构造可区分牌 | 不含他家牌面 |
| WB-051 | MOD-001 | 他家 `shanten/waits` 为 `None`（V3） | 构造他家听牌 | 无泄漏键值 |
| WB-052 | MOD-001 | 上帝视图含他家手牌与真实余牌 | 调 `god_view` | 字段存在；仅观战通道 |
| WB-053 | MOD-001 | `invariant{}` 不出现在视图里 | 键检索 | 0 命中 |
| WB-054 | MOD-001 | `concealed_count` 与实际张数一致 | 三种副露态 | 相等 |
| WB-055 | MOD-001 | 快照往返后 `next()` 一致 | 单测 | `next` 与指纹一致 |
| WB-056 | MOD-001 | `validate_snapshot_fields` 失败分支 | 篡改快照 | `INTERNAL_ERROR`，不恢复 |
| WB-057 | MOD-001 | `replay_chain` 逐步摘要与复算一致 | 重算比对 | 逐步相等；`tip` 相等 |
| WB-058 | MOD-001 | `decode_jsonl_recovering_tail` 对「尾行只有 received」 | 截断夹具（RA-14） | 返回 `RecoveredJsonl`，尾行丢弃 |
| WB-059 | MOD-007 | 原子替换：tmp + `os.replace` | 模拟中途崩 | 无半文件 |
| WB-060 | MOD-007 | `flush` 失败注入（目录只读/写满） | 假 fs | `RECORD_WRITE_FAILED`；会话 `Failed` |
| WB-061 | MOD-003 | 守卫顺序：`accepted` 但 `failed="I3"` | 假桥接注入 | 直接 `Failed`；不进入 `next.kind` 分支 |
| WB-062 | MOD-003 | **`rejected` 回执的契约（D-P2-09）**：`step.invariant == null`、`seq` 不变、走 W4 重试 1 次、状态不推进 | 假桥接回 `rejected{invariant:null}` | 上述四项全成立；**不存在「`rejected` 且 `failed!=null`」的断言分支（由构造不可达）** |
| WB-063 | MOD-003 | 重试计数=1 → 取 `choices[0]` | 连续两次拒绝 | 第 3 次提交首个合法项 |
| WB-064 | MOD-003 | 降级项仍被拒 → `Failed` | 全拒绝 | `Failed` + 留证（无第二次降级） |
| WB-065 | MOD-003 | 270s 提示 / 300s 自动；提示不提交；**自动提交成功 → 下一窗口；自动提交被拒 → 取 `Pass`；`Pass` 不可用 → `Failed`** | 假时钟 + 假桥接（F-033 出口） | 提示 1 条；300s 才提交；出口三路均命中且 `Failed` 只在无可用默认动作时出现 |
| WB-066 | MOD-003 | 机器 3s 自动；座位间互不影响；**自动提交成功/失败各 1 次出口断言** | 假时钟 | 各自独立到期；出口与 WB-065 同构 |
| WB-067 | MOD-003 | 重连按已耗时扣减（不重置） | 已过 200s 重连 | 剩余 100s |
| WB-068 | MOD-003 | 超窗重连 → 只重发视图；旧动作 `STALE_WINDOW` | 已到期重连 | 无座位接管 |
| WB-069 | MOD-003 | 桥接 EOF → `Failed`，不自动重启 | 杀子进程 | `BRIDGE_UNAVAILABLE`；无重启调用 |
| WB-070 | MOD-003 | 记录写失败 → `Failed` + 退出码非 0 | 注入 | 无可玩不可复盘中间态 |
| WB-071 | MOD-004 | `can_undo` 恒 `False`（任何阶段） | 三种阶段断言 | 恒 `False` |
| WB-072 | MOD-004 | `hint` 关闭后 `legal_actions` 不变 | 开关对比 | 集合相等 |
| WB-073 | MOD-004 | 遮蔽占位张数 == `concealed_count` | 0/13/14 | 长度相等；非真实牌面 |
| WB-074 | MOD-004 | 横幅文案随模式与座位号变化 | 三模式 × 座位 | 含模式名与座位号（或 `—`） |
| WB-075 | MOD-004 | `M2→M1` 拒绝；`M1→M2` 允许 | 双向切换 | 前者报错、后者生效 |
| WB-076 | MOD-007 | 游标边界：`n=0` 禁左、`n=N` 禁右 | 边界点击 | 按钮禁用；索引不越界 |
| WB-077 | MOD-007 | 缺 `settlement.json` 的目录 | 造不完整目录 | `list` 不列；`load` → `REPLAY_NOT_FOUND` |
| WB-078 | MOD-007 | `verify_replay` 报 `ReplayMismatch` | 篡改一条 `message` | `REPLAY_MISMATCH{step,field}`；界面停住 |
| WB-079 | MOD-007 | `chain_ok=false` 但重放自洽 | 篡改 `changes` | 链摘要不符 → 告警 |
| WB-080 | MOD-007 | 白名单扫描：注入 `nickname`/`ip` | 造脏记录 | 命中并可定位文件行 |
| WB-081 | MOD-005 | 伪造/缺失/他人令牌 | 三组 | `TOKEN_INVALID`；局面不变 |
| WB-082 | MOD-003 | 让座后提交 | 提交 | `GOD_MODE_SEATED`；不可逆 |
| WB-083 | MOD-005 | `/replay/*` POST | POST | 405；无副作用 |
| WB-084 | MOD-005 | 未知路径 / 目录路径 / `..` 穿越 | 三组 | 404 / 404 / 403 |
| WB-085 | MOD-005 | 静态 MIME 与读取范围 | 4 类扩展名 + 越界读 | MIME 正确；`web/**` 外不可读 |
| WB-086 | MOD-011 | 分层 import 图 | AST 扫描（F-106） | 无违规边 |
| WB-087 | MOD-011 | `web/**` 标识符黑名单（U6） | 正则扫描（F-107） | 0 命中 |
| WB-088 | MOD-011 | `project.rs` 无 `GameState` 字段访问；`vendor/**`+`verify/**` 零写入 | 文本+AST+git diff（F-108） | 0 命中；diff 为空 |
| WB-089 | MOD-011 | 单源门禁 R1~R7（§12.5） | 7 条断言（F-109） | 全绿；反向注入即红 |
| WB-090 | MOD-011 | 标准库白名单：禁 5 个第三方 | AST import 扫描 | 0 命中 |
| WB-091 | MOD-011 | TMP 三级探测；三级全失败 | 逐级 `chmod`（F-140） | 依次回退；全失败非 0 退出 |
| WB-092 | MOD-011 | 构建脚本三元组与 target-dir、退出码透传；含 vendor 4 个 `[[test]]` | 假 cargo（F-141） | 命令行含 `+stable-x86_64-pc-windows-gnu`；4 个 test 名出现 |
| WB-093 | MOD-011 | `hash_vendor.py`：缺失分支 / 清单稳定 | 两种输入（F-144） | 明确错误；两次逐字节相同 |
| WB-094 | MOD-011 | golden 生成：`mahjong` 抛错分支；**不覆盖 `verify/results/*`** | 注入坏局（F-148） | 输出 `null` + 原因；`verify/results/` mtime 不变 |
| WB-095 | MOD-011 | 隐私扫描命中/未命中与退出码 | 干净/脏目录（F-149） | 命中非 0；干净 0 |
| WB-096 | MOD-006 | 随机座位只在 `choices` 内取（1000 次） | 固定 choices 集（F-066） | 100% ∈ choices |
| WB-097 | MOD-006 | 启发式座位只用 `legal`/`hint` | 两组 choices（F-067） | 输出 ∈ legal；无 hint 也可决定 |
| WB-098 | MOD-006 | 外部座位 EOF → `B5`；reply 超 3s → 兜底 | 假子进程（F-068） | 接管 + 超时兜底各 1 次事件 |
| WB-099 | MOD-008 | `validate_view`：缺字段 / 多字段 / 版本错 | 三组视图（F-096） | 三分支各自报错且可定位 |
| WB-100 | MOD-008 | `code_for` 未知 reject → `INTERNAL_ERROR`；**§3.7.1 归属元数据完整** | 遍历 reject 枚举（F-097） | 全覆盖；归属表 owner/forwarder/presenter 非空 |
| WB-101 | MOD-009 | `recheck_i1`~`recheck_i5` 命中/不命中；I3 只统计可见牌 | 5 张中 2 张不可见（F-074） | 各一真一假；不可见牌不触发 I3 |
| WB-102 | MOD-009 | `recheck.run` 不写回、不抛 | 观测对象 + 断言（F-074） | 仅产生日志；对象未改 |
| WB-103 | MOD-010 | `parseView` 版本分支（1 通过 / 2 拒绝） | `selftest.html?case=V5`（F-081） | 通过 / 拒绝且提示 |
| WB-104 | MOD-010 | 快捷键映射；二次确认否定分支不提交 | 逐键触发（F-081） | 各键生效；否定分支无上行帧 |
| WB-105 | MOD-010 | 时间轴边界禁用与步进 | 边界点击（F-081） | `n=0` 左禁用、`n=N` 右禁用 |
| WB-106 | MOD-012 | 配置优先级与非法值分支 | 三组注入（F-042） | 优先级正确；非法值退出码 2 |
| WB-107 | MOD-012 | 阶段标记 11 种齐全且字段白名单 | 跑一局抓日志（F-043） | 11 种出现；白名单外 0 |
| WB-108 | MOD-012 | 启动自检：缺 `.build/target` / 桥接可执行 | 两次启动（F-041） | 前者提示并退出；后者正常 |

---

## 10. 功能测试设计（开发视角，DTC-001~DTC-068，与 TP 1:1）

| ID | 对应TP | 前置 | 步骤 | 预期 |
|---|---|---|---|---|
| DTC-001 | TP-001 | `env.ps1` 已设三元组与 target-dir | 跑 `scripts\build.ps1 -Task test` | 271 passed / 0 failed；退出码 0；含 vendor 4 个 `[[test]]`；import 白名单断言通过 |
| DTC-002 | TP-002 | 固定牌山 + `majsoul` | 跑 `--example b01_majsoul` | 四例番/符/点全等（子 8000/亲 12000、子 8000/亲 12000、3000/6000、2000/4000）；与 `verify/results/b01_result.txt` 对照一致 |
| DTC-003 | TP-003 | release 构建 | 跑 `--example determinism_check -- --seed 20261214 --repeat 100` | 100 个指纹完全相同 |
| DTC-004 | TP-004 | release + 每步全量校验开启 | 跑 `--example wanju_stress -- --games 10000` | 0 失败；均值 <2ms；输出 P50/P95 与 I1~I6 逐项 µs |
| DTC-005 | TP-005 | 与 DTC-004 同一次运行；**另注入 1 次非法动作触发 W4（`rejected`）** | 读 stdout：`invariant.seq` 最大值、`[invariant]` 行数、`accepted` 计数、`locked` 计数、`rejected` 计数 | **①`invariant.seq == accepted + locked`（逐局累计相等）；②`[invariant]` 行数 == 同一数值；③该次 `rejected` 的 `step.invariant == null` 且 `seq` 未变（证明被拒提交不计数、不误判）；④`checked` 恒 6 项；⑤0 次断言失败** |
| DTC-006 | TP-006 | 六类注入源（`tests/invariants_inject.rs` 的 `#[ignore]` 入口） | 逐项 `cargo test --all-features invariants_inject -- --include-ignored` | 六项各自当步 `failed=Ix`；会话 `Failed`；不 panic |
| DTC-007 | TP-007 | — | `cargo test --test wallgen_seed` | 同 seed 两牌山逐元素相同 |
| DTC-008 | TP-008 | 一段 136 元素序列 | `--example case_runner -- --wall-explicit data/cases/fixed_wall.txt --full-game` | 走向一致；`meta.json.seed` 存在；非法序列 → `WALL_INVALID` |
| DTC-009 | TP-009 | 新开局 | 观察首个 `AwaitWall` 回执 | `accepted`；`next.kind=choose` |
| DTC-010 | TP-010 | 双响局面 | A 提交 `ron` 后按 W3 回 `next()` | 回执 `locked`；B 仍在 pending；无报错 |
| DTC-011 | TP-011 | 随机座位脚本 | `--games 500 --players random×4` | 0 失败、0 卡死、无步数溢出 |
| DTC-012 | TP-012 | 三响局面；从 config 读出 `play.ron` 与 `abortive_draw.triple_ron` | 三座位依次提交 `ron` | 仲裁与读出的预设取值一致；改预设则联动 |
| DTC-013 | TP-013 | 多座位 pending | 遍历提交 | 每个 `true` 座位都取到 choices 且已提交；`false` 未被询问 |
| DTC-014 | TP-014 | 真人座位手牌无 `9z` | 提交 `{"choice_text":"dahai 9z"}` | **①该帧通过 `validate_choice_shape`（形状合法）；②由桥接 `actparse` 判定 `Unmappable` → `error{code:"ILLEGAL_ACTION",reason:"unmappable",retry_allowed:true}`（Python 不预检）；③该次 `step.invariant == null`、`seq` 不变；④W4 重试一次后取 `choices[0]`；⑤前后 `state_fp` 相同** |
| DTC-015 | TP-015 | 机器座位待答 | 不提交等 >3s | 自动 `dahai <drawn>` 或 `pass`；对局继续；`[session] bot_timeout` 1 条；**自动提交成功后进入下一窗口（出口可核验）** |
| DTC-016 | TP-016 | 真人待答 | 等待至 270s / 300s（假时钟） | 270s 提示 1 条；300s 自动摸切；会话不中断；**自动提交被拒时取 `Pass`，`Pass` 不可用才 `Failed`（出口可核验）** |
| DTC-017 | TP-017 | 一局中真人已出过牌 | ①300s 内重连；②另一轮断线至 300s 后重连 | ①22 字段逐字段一致、剩余时间扣减不重置、可打完；②自动摸切后重连只重发视图、旧窗口 `STALE_WINDOW`、无接管 |
| DTC-018 | TP-018 | 任一动作后 | 抓下行 `view` 与 `VIEW_FIELDS` 双向比对并检索 `invariant` | 集合完全相等、`schema_version=1`、无 `invariant` 键 |
| DTC-019 | TP-019 | 可区分他家手牌的局面 | 序列化观察者视图 | 不含他家牌面（V1） |
| DTC-020 | TP-020 | 同上 | 字段集比对 + 负向检索 | 0 命中（V2） |
| DTC-021 | TP-021 | 他家听牌+振听局面 | 检查观察者视图 | 无他家 `shanten/waits/furiten`（V3） |
| DTC-022 | TP-022 | 跟随视角 | 看机器座位手牌 | 遮蔽占位（V4） |
| DTC-023 | TP-023 | 服务端下发 `schema_version=2` 探针 | `selftest.html?case=V5` | `parseView` 拒绝并告警（V5） |
| DTC-024 | TP-024 | 代码终态 | ①评审 `project.rs`；②`pytest tests/isolation/test_project_boundary.py`；③`--example speed_probe` 冒烟 | 无手工遍历内部状态；`for_seat` 可用 |
| DTC-025 | TP-025 | 任一会话 | 取 `options` 帧 | 含 `view/legal_actions/action_labels/can_undo/hint`；`can_undo=false`；关 `hint` 后 legal 不变 |
| DTC-026 | TP-026 | 端口空闲 | `scripts\serve.ps1 -Port 8765`；开 `http://127.0.0.1:8765` | 页面加载并建 WS；打印 listening 与 seed |
| DTC-027 | TP-027 | 先占 8765 | 同端口启动 | 打印换端口提示；退出码非 0 |
| DTC-028 | TP-028 | 帧层单测环境 | `pytest tests/unit/test_ws_frame_handshake.py` | accept 正确、101；错误 key 被拒 |
| DTC-029 | TP-029 | 同上 | 发无掩码帧 / 非法 opcode | 1002；进程存活；其他连接不受影响 |
| DTC-030 | TP-030 | 同上 | 文本与二进制各发分片帧 | 均正确拼接；UTF-8 跨片不误判 |
| DTC-031 | TP-031 | 同上 | 发关闭帧 | 回关闭帧并完成握手；连接计数归零 |
| DTC-032 | TP-032 | 同上 | 发 >1MB 帧 | 1009 并关闭；进程不退出 |
| DTC-033 | TP-033 | 已下发令牌 | 提交伪造/缺失/他人令牌 | 均 `TOKEN_INVALID`；`state_fp` 不变 |
| DTC-034 | TP-034 | 进行中 | 提交 `window-1` | `STALE_WINDOW`；`state_fp` 不变；界面提示已刷新 |
| DTC-035 | TP-035 | 进行中 | 同 window 连提两次 | 只生效一次；第 2 次 `STALE_WINDOW` |
| DTC-036 | TP-036 | 一局完整流程 | 录制全部上下行帧 + 注入未知 `type` | 六类帧齐备且字段合规；未知 `type` 被忽略、不崩溃 |
| DTC-037 | TP-037 | 随机座位 | `--games 500` | 0 失败；0 非法动作 |
| DTC-038 | TP-038 | 启发式座位 | `--games 500` | 0 失败；所有出牌 ∈ legal |
| DTC-039 | TP-039 | 外部 mjai 子进程在跑 | `taskkill` 该子进程 | 该座位接管；其他座位继续；主进程存活；记录 1 条故障事件 |
| DTC-040 | TP-040 | 1 真人 + 3 机器 | 东 1 打到终局（含荣和/自摸/流局） | 一局不漏；Σ点数守恒；事件流可复核 |
| DTC-041 | TP-041 | `web/` 资源 | 扫描图片 + 渲染 34 牌 | 图片 0 个；34 类 + 赤宝齐全；48×64px；底色 `#F5F2E8` |
| DTC-042 | TP-042 | 1280×800 视窗 | `selftest.html?case=layout` | 九区齐全、互不重叠、无溢出 |
| DTC-043 | TP-043 | 一局进行中 | ①扫下行帧；②`pytest tests/isolation/test_web_refs.py` | U1 无牌山/他家手牌；U6 0 处引擎标识 |
| DTC-044 | TP-044 | 一局进行中 | 点牌→出牌；快捷键；触发立直；提交非法动作 | 交互与快捷键可用；二次确认；U5 拒绝后局面不变且动作栏刷新 |
| DTC-045 | TP-045 | 一局进行中 | 查看六个面板；隐藏提示 | 数值与视图一致；隐藏后仍可出牌 |
| DTC-046 | TP-046 | 全新会话 | 只用浏览器打完整局 | 到终局；无卡死、无后台干预 |
| DTC-047 | TP-047 | 一局进行中 | 刷新浏览器 | 重连后 22 字段一致；可继续打完 |
| DTC-048 | TP-048 | 一局进行中 | 依次进跟随/上帝/复盘；切换跟随座位 | 三模式可进；横幅同步；三入口可用态正确 |
| DTC-049 | TP-049 | 跟随视角 | 看机器座位 | 遮蔽占位（U2） |
| DTC-050 | TP-050 | 一局进行中 | 开上帝视角并确认 → 尝试提交 | 弹确认；提交 `GOD_MODE_SEATED` 且局面不变；不可切回（U3） |
| DTC-051 | TP-051 | 有历史对局 | 跳首步/中段/末步 | 与 `replay_ref` 逐字段一致；`chain_ok=true` |
| DTC-052 | TP-052 | 人为污染某步 `message` | 跳到该步 | 显式告警并停住；▶/▶▶ 禁用 |
| DTC-053 | TP-053 | 已载入复盘（N 步） | 点 ◀◀ ◀ ▶ ▶▶ | 步进/首末正确；边界禁用 |
| DTC-054 | TP-054 | `verify/vendor/mahjong` 2.3.0 | `python -X utf8 scripts/golden_gen.py --json data/golden` → 回归 | golden 生成成功；逐例相等 0 偏差；`verify/results/*` 未被改写 |
| DTC-055 | TP-055 | golden + 用例集 | `--example sample_compare` + `golden_gen.py --compare` | ≥200 例一致率 100% |
| DTC-056 | TP-056 | 会话层再校验开启 | 跑 1000 局 + `pytest tests/isolation/test_invariant_single_source.py` | ①`[recheck] mode=visible` 齐全且 0 失败；②再校验次数==迁移次数（`accepted+locked`）；③R1~R7 全绿；④`recheck_i1..i5` 不被判违规 |
| DTC-057 | TP-057 | 用例集在盘 | `python -m tests.consistency --cases data/cases` | 退出码 0；含两类用例 |
| DTC-058 | TP-058 | release + 假客户端 | `scripts\stress_session.ps1 -Games 1000` | 0 失败；P95 <50ms；输出 P50/P95 |
| DTC-059 | TP-059 | 服务已启动 | `scripts\stress_link.ps1 -Games 100` | 0 失败；输出局数与失败明细 |
| DTC-060 | TP-060 | 跑若干局 | 查 `data/records/<seed>/` | 五文件齐全；任取一局可完整复盘 |
| DTC-061 | TP-061 | 一局进行中 | `taskkill` 服务进程 → 人工启动 | `[session] recovered seq=…`；指纹与最后提交一致；无半更新；可打完 |
| DTC-062 | TP-062 | 进行中开过上帝视角 | 查该局 `godmode.jsonl` 与 `/replay/<seed>` | 有留痕（时间 + `session_id`）；复盘可查 |
| DTC-063 | TP-063 | 有记录与日志 | `scripts\privacy_scan.ps1` | 身份类字段 0 处；退出码 0 |
| DTC-064 | TP-064 | 帧层环境 + 已建连 | ①发 opcode 0x2（掩码、分两片）；②发二进制 ping/pong | ①解析正确但协议层回 1003；②控制帧正常；进程存活 |
| DTC-065 | TP-065 | `data/records/` 有 ≥2 完整 + 1 不完整 | `GET /replay/list` | 条数 == 完整目录数；字段齐全 |
| DTC-066 | TP-066 | 清单含 seed=S | `GET /replay/S`；`?step=n`；`POST` | 前两者 200 且与 DTC-051 一致；POST 405 |
| DTC-067 | TP-067 | 不存在 seed | `GET /replay/bad` | 404 + `REPLAY_NOT_FOUND`；界面提示且不渲染 |
| DTC-068 | TP-068 | `data/records/` 不可写 | 跑一局至提交边界 flush | `RECORD_WRITE_FAILED` + 上下文；退出码非 0；无中间态 |

---

## 11. 追踪矩阵

### 11.1 FP → MOD → 文件 → WB（43/43，无孤儿）

| FP | MOD | 文件 | WB |
|---|---|---|---|
| FP-001 | MOD-011 | F-140, F-141, F-144 | WB-091, WB-092, WB-093 |
| FP-002 | MOD-001 | F-022, F-024 | —（DTC-002 直测） |
| FP-003 | MOD-001 | F-025, F-029 | WB-041~WB-043 |
| FP-004 | MOD-001 | F-025, F-026, F-145（脚本由 MOD-011 提供） | WB-037, WB-038 |
| FP-005 | MOD-001 | F-006, F-014, F-015, F-109 | WB-031~WB-040, WB-089 |
| FP-006 | MOD-001 | F-007, F-018 | WB-041~WB-047 |
| FP-007 | MOD-001 | F-005, F-016, F-135 | WB-021~WB-023, WB-062~WB-064 |
| FP-008 | MOD-001 | F-005, F-122 | WB-024~WB-027 |
| FP-009 | MOD-001 | F-011, F-053, F-121 | WB-028, WB-062~WB-064 |
| FP-010 | MOD-003 | F-055, F-099 | WB-065, WB-066 |
| FP-011 | MOD-003 | F-052, F-054, F-124 | WB-067, WB-068 |
| FP-012 | MOD-001 | F-008, F-047, F-096 | WB-048, WB-053, WB-099 |
| FP-013 | MOD-001 | F-019, F-110~F-114 | WB-049~WB-051 |
| FP-014 | MOD-001 | F-008, F-108 | WB-088 |
| FP-015 | MOD-004 | F-058, F-100 | WB-071, WB-072 |
| FP-016 | MOD-005 | F-041, F-042, F-061, F-064, F-105, F-142 | WB-084, WB-085, WB-106, WB-108 |
| FP-017 | MOD-005 | F-062, F-090~F-095, F-136 | WB-001~WB-012 |
| FP-018 | MOD-005 | F-065, F-104 | WB-081 |
| FP-019 | MOD-001 | F-053, F-017, F-121 | WB-029, WB-030 |
| FP-020 | MOD-008 | F-045, F-046, F-097 | WB-013~WB-020, WB-100 |
| FP-021 | MOD-006 | F-066, F-130 | WB-096 |
| FP-022 | MOD-006 | F-067, F-130 | WB-097 |
| FP-023 | MOD-002 | F-049, F-050, F-068, F-127 | WB-013~WB-020, WB-098 |
| FP-024 | MOD-003 | F-052, F-121 | WB-061 |
| FP-025 | MOD-010 | F-083, F-085 | —（DTC-041） |
| FP-026 | MOD-010 | F-084, F-085 | —（DTC-042） |
| FP-027 | MOD-010 | F-081, F-082, F-107, F-115, F-120 | WB-087 |
| FP-028 | MOD-010 | F-081, F-048, F-119 | WB-104 |
| FP-029 | MOD-010 | F-082 | —（DTC-045） |
| FP-030 | MOD-010 | F-081, F-124, F-129 | WB-103 |
| FP-031 | MOD-004 | F-059, F-060, F-116 | WB-073, WB-074 |
| FP-032 | MOD-003 | F-057, F-117, F-123 | WB-082 |
| FP-033 | MOD-001 | F-027, F-071, F-072, F-128, F-118 | WB-077~WB-079 |
| FP-034 | MOD-007 | F-101, F-081 | WB-076, WB-105 |
| FP-035 | MOD-001（D-P2-10；脚本物理在 MOD-011） | F-137, F-148 | —（DTC-054）；RA-5/RA-10/RA-18 |
| FP-036 | MOD-001 | F-030, F-134 | —（DTC-055）；RA-10 |
| FP-037 | MOD-009 | F-074, F-109, F-131 | WB-089, WB-101, WB-102 |
| FP-038 | MOD-001 | F-028, F-133, F-134 | —（DTC-057）；RA-14 |
| FP-039 | MOD-003 | F-131, F-129, F-146, F-147 | WB-038 |
| FP-040 | MOD-007 | F-070, F-102, F-126 | WB-057~WB-060 |
| FP-041 | MOD-001 | F-009, F-020, F-056, F-125 | WB-055, WB-056 |
| FP-042 | MOD-003 | F-057, F-070, F-123, F-044 | WB-107 |
| FP-043 | MOD-007 | F-073, F-103, F-149 | WB-080, WB-095 |

**反向核对**：WB-001~WB-108 每项都挂到某个 FP；12 个 MOD 每个至少 1 条 WB；FP 43 个每项至少 1 文件。**无孤儿 FP、无孤儿 WB、无未覆盖 MOD**。无独立 WB 的 FP（FP-002/025/026/029/035/036/038）由 DTC 直测覆盖，已注明。

### 11.2 TP → DTC（68/68，1:1）

TP-001→DTC-001、TP-002→DTC-002、TP-003→DTC-003、TP-004→DTC-004、TP-005→DTC-005、TP-006→DTC-006、TP-007→DTC-007、TP-008→DTC-008、TP-009→DTC-009、TP-010→DTC-010、TP-011→DTC-011、TP-012→DTC-012、TP-013→DTC-013、TP-014→DTC-014、TP-015→DTC-015、TP-016→DTC-016、TP-017→DTC-017、TP-018→DTC-018、TP-019→DTC-019、TP-020→DTC-020、TP-021→DTC-021、TP-022→DTC-022、TP-023→DTC-023、TP-024→DTC-024、TP-025→DTC-025、TP-026→DTC-026、TP-027→DTC-027、TP-028→DTC-028、TP-029→DTC-029、TP-030→DTC-030、TP-031→DTC-031、TP-032→DTC-032、TP-033→DTC-033、TP-034→DTC-034、TP-035→DTC-035、TP-036→DTC-036、TP-037→DTC-037、TP-038→DTC-038、TP-039→DTC-039、TP-040→DTC-040、TP-041→DTC-041、TP-042→DTC-042、TP-043→DTC-043、TP-044→DTC-044、TP-045→DTC-045、TP-046→DTC-046、TP-047→DTC-047、TP-048→DTC-048、TP-049→DTC-049、TP-050→DTC-050、TP-051→DTC-051、TP-052→DTC-052、TP-053→DTC-053、TP-054→DTC-054、TP-055→DTC-055、TP-056→DTC-056、TP-057→DTC-057、TP-058→DTC-058、TP-059→DTC-059、TP-060→DTC-060、TP-061→DTC-061、TP-062→DTC-062、TP-063→DTC-063、TP-064→DTC-064、TP-065→DTC-065、TP-066→DTC-066、TP-067→DTC-067、TP-068→DTC-068。

### 11.3 REQ → FP → TP → DTC 全链路（43 行）

REQ-101→FP-002→TP-002→DTC-002；REQ-102→FP-001→TP-001→DTC-001；REQ-103→FP-003→TP-003→DTC-003；REQ-104→FP-004→TP-004→DTC-004；REQ-105→FP-005→TP-005/006→DTC-005/006；REQ-201→FP-006→TP-007/008→DTC-007/008；REQ-202→FP-007→TP-009/010/011→DTC-009/010/011；REQ-203→FP-008→TP-012/013→DTC-012/013；REQ-204→FP-009→TP-014→DTC-014；REQ-205→FP-010→TP-015/016→DTC-015/016；REQ-206→FP-011→TP-017→DTC-017；REQ-301→FP-012→TP-018→DTC-018；REQ-302→FP-013→TP-019~023→DTC-019~023；REQ-303→FP-014→TP-024→DTC-024；REQ-304→FP-015→TP-025→DTC-025；REQ-401→FP-016→TP-026/027→DTC-026/027；REQ-402→FP-017→TP-028~032/064→DTC-028~032/064；REQ-403→FP-018→TP-033→DTC-033；REQ-404→FP-019→TP-034/035→DTC-034/035；REQ-405→FP-020→TP-036→DTC-036；REQ-501→FP-021→TP-037→DTC-037；REQ-502→FP-022→TP-038→DTC-038；REQ-503→FP-023→TP-039→DTC-039；REQ-504→FP-024→TP-040→DTC-040；REQ-601→FP-025→TP-041→DTC-041；REQ-602→FP-026→TP-042→DTC-042；REQ-603→FP-027→TP-043→DTC-043；REQ-604→FP-028→TP-044→DTC-044；REQ-605→FP-029→TP-045→DTC-045；REQ-606→FP-030→TP-046/047→DTC-046/047；REQ-701→FP-031→TP-048/049→DTC-048/049；REQ-702→FP-032→TP-050→DTC-050；REQ-703→FP-033→TP-051/052/065/066/067→DTC-051/052/065/066/067；REQ-704→FP-034→TP-053→DTC-053；REQ-801→FP-035→TP-054→DTC-054；REQ-802→FP-036→TP-055→DTC-055；REQ-803→FP-037→TP-056→DTC-056；REQ-804→FP-038→TP-057→DTC-057；REQ-805→FP-039→TP-058/059→DTC-058/059；REQ-901→FP-040→TP-060/068→DTC-060/068；REQ-902→FP-041→TP-061→DTC-061；REQ-903→FP-042→TP-062→DTC-062；REQ-904→FP-043→TP-063→DTC-063。

**覆盖率自查**：REQ 43 → FP 43（1:1）→ TP 68 → DTC 68。**遗漏：无**。孤儿：无。

### 11.4 NFR → 实现措施 → 验证方式

见 §8.1；本阶段增补验证落点：TP-005 计数口径（`accepted+locked`，D-P2-02）、TP-056 R1~R7（§12.5）、`/healthz.invariant_seq`（§12.3）、`replay_chain`（§12.4）、`verify/results/*` 对照（RA-18）、§3.7.1 归属表（WB-100）。

---

## 12. 兼容 / 迁移 / 配置 / 可观测性

### 12.1 配置项清单与默认值（F-042）

| 配置 | 默认值 | 取值域 | 说明 |
|---|---|---|---|
| `--port` | `8765` | 1024~65535 | 占用 → `PORT_IN_USE` 非 0 退出 |
| `--seed` | `0`（= 取 `time.time_ns()`，打印实际 seed） | u64 | 写入 `meta.json` |
| `--preset` | `majsoul` | 仅 `majsoul` | 其他值 → `ConfigError` |
| `--players` | `human,random,random,random` | 4 项 ∈ {human,random,heuristic,external} | 顺序 = E/S/W/N |
| `--bind` | **不可配置**（常量 `127.0.0.1`） | — | 禁止改绑 |
| `human_decision_timeout_s` | `300` | 10~3600 | REQ-205 / ESC-002 |
| `human_warn_at_s` | `270` | < 上项 | 提示事件 |
| `bot_timeout_s` | `3` | 1~10 | REQ-205 |
| `bridge_roundtrip_timeout_ms` | `2000` | 200~5000 | `BRIDGE_UNAVAILABLE` 阈值 |
| `bridge_heartbeat_ms` | `500` | 100~2000 | `ping` 间隔 |
| `subprocess_reply_timeout_s` | `3` | 1~10 | 外部决策方 |
| `snapshot_restore_timeout_ms` | `5000` | — | 恢复上限 |
| `replay_seek_timeout_ms` | `1000` | — | 复盘跳转 |
| `ws_max_frame_bytes` | `1048576` | — | >1MB → `1009` |
| `max_steps_per_round` | `50000` | — | 防死循环（沿用 `engine_stress.rs:57`） |
| `records_dir` | `data/records` | 相对项目根 | 五文件落此 |
| `logs_dir` | `data/logs` | 相对项目根 | JSONL 日志 |
| `golden_dir` | `data/golden` | 相对项目根 | golden 输出（默认不写 `verify/results/`） |
| `log_level` | `INFO` | DEBUG/INFO/WARN/ERROR | 阶段标记始终输出 |
| `hint_enabled` | `True` | bool | REQ-605 可关闭 |

加载顺序：命令行 > 环境变量（`RIMJ_*`）> 默认值；`F-042 validate` 启动早期执行，非法值 → 退出码 2。

### 12.2 日志字段与阶段标记

- **阶段标记（十一条）**：`[env]` `[engine]` `[session]` `[server]` `[records]` `[replay]` `[invariant]` `[recheck]` `[bridge]` `[record]` `[fault]`。
- **每行 JSONL 字段**：`{ts, stage, msg, seed, round, seat, window, action, status, code, commit_seq, invariant_seq, dur_us, session_id}`（白名单外禁止，F-103 扫描）。
- **`[invariant]` 由 `engine-bridge/src/invariants.rs` 写 stdout**：`[invariant] seq=… checked=I1..I6 result=ok|Ix us={…}`；Python **只原样转发/归档**。行数 == `accepted + locked`。
- **`[recheck]` 由 F-074 写**：`[recheck] seq=… mode=visible result=ok|Ix`（只告警）。
- **`[bridge]`**：`spawn pid=…`、`heartbeat lost=…`、`parse_fail n=…`、`unmappable`、`eof`。
- **`[record]`**：`append n=…`、`flush ok|fail`、`settlement written`、`chain tip=…`。
- **禁止**：不打印手牌与牌山；不打印令牌。

### 12.3 `/healthz` 字段（IF-H02）

`{engine_ready, seat, commit_seq, invariant_seq, bridge_pid, uptime_s, preset, seed, schema_version}`

`invariant_seq` 取自桥接最近一次 `pong`/`step` 的 `invariant.seq`（只读转发），用于确认「校验面在跑」。

### 12.4 记录布局、迁移与兼容

| 文件 | 内容 | 迁移/兼容 |
|---|---|---|
| `meta.json` | `seed/preset/started_at/schema_version/commit_seq/engine_version/players` | 只读；缺键按默认补 |
| `events.jsonl` | 引擎 `RecordLine`（首行 `header`，其后双行对） | `decode_jsonl`/`decode_jsonl_recovering_tail` 直读；不做格式迁移 |
| `settlement.json` | 结算 + `replay_chain` | 缺 `replay_chain` → 跳过链校验并记 `[replay] chain=absent` |
| `snapshot.json` | 快照 + `commit_seq` + `digest` | 摘要不符即拒绝恢复 |
| `godmode.jsonl` | 留痕（时间 + `session_id` + seat + `commit_seq`） | 只追加 |
| `data/logs/*.jsonl` | 阶段日志 | 可分开清理 |
| `data/golden/*.json` | golden 复算结果 | 脚本可重建 |
| `verify/results/*.txt` | 既有验证留档（**不改写**） | RA-18 对照基线，只读 |

**体积**：单局 <1MB；全量保留不清理。

### 12.5 静态可核查规则（P1 三条遗留观察的落地方案，`tests/isolation/test_invariant_single_source.py`）

**R1（`invariant{}` 构造/写回单一来源）**：`rimj/**` 出现对 `invariant` 载荷的**写入**（键/属性赋值、`dict` 合并、`json.dumps({"invariant": …})`、`dataclasses.replace(..., invariant=…)`）即 FAIL。唯一允许：F-045 中 `StepReceipt.from_wire` 的**读取性**解构（`self.invariant = payload["invariant"]`，固定行号并注释 `# RECEIVE-ONLY`）。

**R2（`failed` 只读）**：`failed` 只允许出现在 `rimj/session/**`（中止决策）与 `rimj/telemetry/**`（日志转发）；任何**写**形态即 FAIL。

**R3（REQ-105 六项核心符号清单，只允许出现在 `engine-bridge/src/invariants.rs`）**：`INVARIANTS_I1_I6`、`check_all`、`InvariantReport`、`InvariantFailure`、`CheckTiming`、`INVARIANT_SOURCE`：

```
REQ105_SYMBOLS = {"INVARIANTS_I1_I6","check_all","InvariantReport",
                  "InvariantFailure","CheckTiming","INVARIANT_SOURCE"}
assert defs(REQ105_SYMBOLS) == {"engine-bridge/src/invariants.rs"}
assert not any(sym in rimj_sources() for sym in REQ105_SYMBOLS)
```

**R4（`recheck_*` 独立命名空间，`src/rimj/invariants/recheck.py`）**：必须存在 `RECHECK_ITEMS=("I1","I2","I3","I4","I5")`、`RECHECK_MODE="visible"`、`recheck_all`、`recheck_i1`~`recheck_i5`、`RecheckReport`：

```
ALLOWED = {"RECHECK_ITEMS","RECHECK_MODE","recheck_all","recheck_i1","recheck_i2",
           "recheck_i3","recheck_i4","recheck_i5","RecheckReport"}
assert recheck_namespace() <= ALLOWED | {"__all__"}
assert "I6" not in recheck_source()
assert "check_all" not in recheck_source() and "InvariantReport" not in recheck_source()
```

**R5（`recheck.py` 的 import 白名单 + 读取字段白名单）**：

```
ALLOWED_IMPORTS = {"rimj.contracts.view_schema","rimj.contracts.errors",
                   "json","hashlib","logging","dataclasses","typing","collections","math","time"}
assert set(ast_imports("src/rimj/invariants/recheck.py")) <= ALLOWED_IMPORTS
assert not any(m.startswith(("rimj.bridge","rimj.session","rimj.server","rimj.records"))
               for m in ast_imports("src/rimj/invariants/recheck.py"))

ALLOWED_VIEW_FIELDS = {"scores","wall_remaining","concealed_count",
                       "melds_public","discards","phase"}
assert ast_subscripts("src/rimj/invariants/recheck.py") == ALLOWED_VIEW_FIELDS
```

**R6（`recheck.py` 不写状态、不做裁决）**：不得出现 `open(`（写模式）、`write(`、`os.`、`subprocess`、`socket`；`recheck_all` 返回值只被 `F-043 emit` 消费。

**R7（第三方依赖零容忍）**：`rimj/**` 的 AST import ⊆ stdlib ∪ `{"rimj.*"}`；显式断言 `{"fastapi","uvicorn","websockets","pydantic","anyio"} ∩ imports == ∅`。

> R1~R7 全部纳入 `req_config.unit` 命令：任一违例即构建失败，对应 WB-089/WB-090、DTC-005④、DTC-056③。

### 12.6 兼容 / 回滚

| 项 | 兼容性 | 回滚 |
|---|---|---|
| `PlayerViewV1` | 只支持 v1；`schema_version≠1` 客户端拒绝解析（V5） | 无（不做 V0 兼容，ANG-11） |
| 记录格式 | 引擎 `RecordLine` 格式不改；`settlement.json` 只增键 | 删 `data/` 重建 |
| mjai 字段名 | **不改**（澄清件 §4 禁止） | — |
| `invariant{}` 语义 | `null` 仅表示「该次未校验（rejected）」，不表示「校验通过」 | — |
| Rust 依赖 | 只用缓存内既有 crate | `git revert` |
| 引擎/验证树 | 只读；零写入 + 只复制 | `git status vendor/ verify/` 必须为空（WB-088） |
| 部署 | 单机单进程 + 子进程；无容器/安装器 | 手工重启 |

## 12.7 范围外继承声明（不做项逐条与「本期纳入」）

**继承澄清件 §4 的 21 项，本期一律不做**：

1. 不做三麻整体（nukidora 拔北、108 张牌山、三麻分区与适配）—— 下期（Q-003 = D）。
2. 不做多真人局域网对局与房间管理（含多标签抢座、房间列表、开局协调）。
3. 不做美术资源与音效素材（0 图片/字体包/音频；牌面纯 CSS + Unicode）。
4. 不做手机端适配（仅桌面浏览器 ≥1280×800，无响应式/触控布局）。
5. 不做终端调试视图（TUI / 文本牌局渲染 / 独立调试命令行）—— Q-013 = A；终端打印仅排障。
6. 不做撤销 / 悔棋（`can_undo` 恒 False）。
7. 不做判定 / 算番自研（全部由 `riichi-mahjong` 承担）。
8. 不引入第三方 Web 框架（fastapi / uvicorn / websockets / pydantic / anyio）。
9. 不做 SSE / HTTP 长轮询回退。
10. 不做外部牌谱导入（天凤 XML/JSON、雀魂 protobuf、Riichi City、MJAI 文件）。
11. 不做牌谱批量导出 / 录像视频导出。
12. 不做观战聊天 / 社交互动。
13. 不做账号系统 / 多用户权限 / 数据库（无 SQL/NoSQL 依赖）。
14. 不引入 Mortal 权重与自我对弈训练（AGPL 零引入）。
15. 不支持跨平台、容器化与安装器；不使用 MSVC 工具链。
16. 不做灰度发布 / 自动回滚 / APM 监控告警 / 试运行期（提出人自验即上线）。
17. 不做传输加密（仅监听 `127.0.0.1` 回环）。
18. 不做崩溃自愈 / 跨进程事务级回滚 / 磁盘写满保护 / 限流防 DoS（只做单步回滚 + 人工重启后快照恢复）。
19. 不做保留期自动清理 / 身份信息持久化 / 数据删除权流程。
20. 不申请商用授权 / 合规认证 / 服务器预算与云资源。
21. 不自研役种、不改 mjai 字段名、不替换术语表。

**继承澄清件 §10.1 十四角度的不做项（逐条原文照录）**：

1. ANG-01 背景与业务目标：不做商业运营、排行榜、匹配系统、赛事组织；不做跨对局长期积分与段位体系；不做面向多人的运营后台。
2. ANG-02 用户与干系人：不支持多真人同局；不做账号登录与游客/管理员角色分级；不做账号系统、多用户权限与数据库；不做多人观战权限分级；不设独立运维角色。
3. ANG-03 验收：不做像素级视觉还原比对；不做 WCAG 无障碍达标；不做跨浏览器矩阵（仅目标桌面浏览器）；不做移动端触控验收；不做外部专家评审；不做判定/算番自研。
4. ANG-04 流程与状态：不做三麻流程与 nukidora 拔北；不做人工接管对局；不做暂停与撤销/悔棋；不做回退到历史步骤继续打；不做多真人房间状态机；不做途中流局的特殊续局策略；不做终端调试视图（TUI / 文本牌局渲染 / 独立调试命令行）。
5. ANG-05 异常与边界：不做引擎崩溃自愈；不做跨进程事务级回滚（仅单步失败回滚）；不做磁盘写满保护与自动清理；不做限流与 DoS 防护；不做网络抖动重试队列；不做传输加密（TLS / HTTPS）。
6. ANG-06 数据：不做外部牌谱导入（天凤/雀魂/RiichiCity/MJAI 文件）；不做牌谱批量导出 / 录像视频导出；不做数据格式版本迁移；不做保留期自动清理；不做真人身份信息持久化与数据删除权流程。
7. ANG-07 集成：不接 Mortal 权重与自我对弈训练；不接天凤/雀魂等在线服务；不接 OAuth 与账号系统；不接数据库（无 SQL/NoSQL）；不接任何外部 HTTP 第三方 API；不做 SSE / HTTP 长轮询回退。
8. ANG-08 范围：不做多真人局域网对局与房间管理；不做观战聊天 / 社交互动；不做自我对弈训练与模型调优；不做录像视频导出；不做手机端适配；不做三麻；不做终端调试视图。
9. ANG-09 非功能：不承诺公网部署与公网并发；不承诺跨机/集群与高可用；不承诺 SLA 与 7×24；不承诺万局以上规模的更严指标；不承诺移动端性能。
10. ANG-10 环境：不做跨平台、容器化与安装器（不支持 Linux/macOS 运行）；不使用 MSVC 工具链；不引入第三方 Web 框架（fastapi/uvicorn/websockets）；不引入任何第三方运行时包；不提供自动环境安装脚本以外的部署方案。
11. ANG-11 兼容与迁移：不做 PlayerViewV0 兼容；不做旧牌谱格式迁移；不做旧接口兼容层；不提供数据回滚工具（仅 git 回退代码）。
12. ANG-12 上线：不做灰度发布；不做自动回滚；不做 APM/监控告警通道；不做试运行期与观察窗口。
13. ANG-13 约束：不申请商用授权与法务审查；不做 AGPL 规避设计；不做合规认证（等保/GDPR）；不申请服务器预算与云资源。
14. ANG-14 术语：不新增自研役种与规则术语；不改 mjai 协议字段名；不引入简称替换计划书 §11 术语表；不把「上帝视角」「跟随视角」「复盘」改名。

**本期纳入（附理由）**：无——本设计未新增澄清件之外的功能。`web/selftest.html`、`tests/fakes/`、`engine-bridge/src/invariants.rs`、`rimj/invariants/recheck.py`、`/replay/*` 只读路由、`tests/fixtures/mjai/` 均为既有 REQ（REQ-105、REQ-803、REQ-703、REQ-302/304、REQ-804）的实现载体。

---

## 13. 开放问题

**无。** 本阶段所有决策均已闭环，**无「待定」项、无 ★ 未决标记**（评审 r1 的两处裁定已按裁决落文，见 §1.3 / §1.3.1）。

| 编号 | 处置 | 决策人/依据 | 状态 |
|---|---|---|---|
| D-P2-01 | **已裁定＝方案 A**：`Locked` 也执行 I1~I6，`seq` +1；W3 全部语义保留（不重试、不降级、不改 `commit_seq`、不写结算）；**方案 B 已否决、不得实施**；P1 §5.2.1 括注按「不以 `Locked` 触发重试/降级/窗口结算」读，**其「不做校验判定」部分已被 ESC-001 取代** | 评审 r1（两位评审人一致） | **已闭环** |
| D-P2-02 | **已定稿**：`invariant.seq == accepted + locked`（`rejected` 不计入、只读请求不计入）；另一读法「= `submit` 次数」不采用（理由见 §1.3） | 评审 r1 裁决口径 + REQ-105 字面 | **已闭环** |
| D-P2-03~D-P2-08 | 记录行格式 / 链摘要 / PRNG 复刻 / 复盘视图来源 / 单线程定时器 / O(1) 摘要 | 引擎 API 证据（§4.1）+ §8.2 预算 | 已定（细化） |
| D-P2-09 | `Rejected` 契约：不产 `invariant{}`、不推 `seq`、无 `failed` 守卫；「`rejected` ∧ `failed!=null`」由构造不可达 | 评审 r1 F-032 | **已闭环** |
| D-P2-10 | FP-035 承载 MOD 恢复为 MOD-001（与 P1 §3.2 一致） | 评审 r1 F-029 | **已闭环** |
| A-7 | v1 的「缺失」结论已推翻：examples/tests/verify-python/verify-results 全部在盘，按 P1 原意真实复用（§4.2/§5.2） | glob 复核 + `Cargo.toml:63-77` + feasibility E11 | 已定 |
| A-8/A-9 | 夹具可用、PRNG 可复刻（v1 补充发现，保留） | §4.1 + M0 首件核对 | 已定 |
| A-10 | golden 生成器不得覆盖 `verify/results/*`（RA-18 基线） | `t2_fixed.py:222` + 7 个历史输出 | 已定（`golden_dir` + `--also-write-legacy`） |
| RA-7~RA-9、RA-11 | pyriichi / t3 / t4 / 历史脚本不复用 | §5.2 逐项理由 | 已定 |

**未实测项**（不构成本设计的开放问题，按 §1.4 在 M0 用 `req_verify` 落实测证据）：A-1~A-10。

---

**版本与自检**：design-p2 **v3**。
- v1 首版；v2 推翻 A-7 假阴性并补 §1.3.1；**v3 闭环评审 r1 的 8 条意见**：
  - **F-028**：删除全部分支句与方案 B 路径；`invariant.seq == accepted + locked` 统一到 §1.3.1/§3.2/§9 WB-037/§10 DTC-005/§12.2；DTC-005 新增「注入 1 次 `rejected` → `invariant==null` 且 `seq` 不变」防误判证据。
  - **F-029**：FP-035 承载恢复为 MOD-001；§2.1/§11.1/§5.2/变更影响表四处一致（D-P2-10）。
  - **F-030 + F-035**：MOD-011 文件数改 59；§2.6 给出两条可复算换算式（MOD 相加 = 编号段相加 = 131）；F-139 显式登记为**预留号**并说明全文零引用；删除「136 行/5 行合并/去重」表述。
  - **F-031**：裁定结果写入 §1.3 / §1.3.1 / §7.1 `Locked` 行 / §13；方案 B 删除并标「已否决、不得实施」；写明 P1 括注的正确读法与已被 ESC-001 取代。
  - **F-032**：§7 节首区分 `Accepted`/`Locked`（①②③）与 `Rejected`（无②）；两行 Rejected 守卫/处理改写；新增 D-P2-09；WB-062 改为「契约断言」并说明不可达组合；DTC-014 明确由桥接产生 `ILLEGAL_ACTION`。
  - **F-033**：新增 16 行出口（`CommittingAuto` 8 行、`CommittingFallback` 8 行）；§7.6 新增「每个非终态都有出口」核验清单（含各状态出口行数）；WB-065/066/DTC-015/016 补出口断言。
  - **F-034**：唯一解析归属定死（Python `validate_choice_shape` → `PROTOCOL_ERROR`；牌面解析与 `ILLEGAL_ACTION` 只在桥接）；IF-P11 改名改签名、F-048/F-098/DTC-014 同步；新增 §3.7.1 归属表（who produces/forwards/presents）+ WB-100 断言。
- **未动基线**：MOD 划分与依赖方向、四条状态机骨架、DFX 七维与 16 类 NFR、三档压测与 ESC-001 计时口径、ESC-002、ESC-003 的 R1~R7、FP 43 / TP 68 / DTC 68 / WB 108 基数与编号、范围外 21 项 + 14 角度。
- 自检：43 FP 全落模块与文件（0 孤儿）；68 TP 全落 DTC（1:1）；12 MOD 全部有 WB 覆盖；状态机 68 行（P1 的 52 行逐字保留 + 16 行出口）；§13 为「无」且无 ★ 标记；全文无「取消」字样。
