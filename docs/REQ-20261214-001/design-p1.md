# 第一阶段需求设计

- 需求 ID：REQ-20261214-001
- 阶段：design_p1（第一阶段设计）
- 作者：req-designer-p1
- 输入：`clarification.md`（43 条 REQ，9 组；§4 范围外 21 条；§7 NFR 16 类；§8 技术栈冻结口径含 7 行偏离表）、`feasibility.md`（有条件可行 + C1~C10）
- 技术栈来源：澄清件 §8（需求提出人确认，Q-001 = B）。**本设计不引入未经评审的偏离**：D-3、D-4 两项已由 design_p1_review **r2** 评审确认（见 §11），不存在未登记的偏离项
- 规模：43 FP / 68 TP，REQ 覆盖率 43/43
- 关联：`feasibility.md` §4 的 5 项未实测已转为本设计的 5 条设计假设（§1.4）
- 范围外承接：见 §12（逐条声明澄清件 §4 的 21 项与 §10.1 各角度不做项）
- 真人裁决：**ESC-001**（恢复每步全量校验 I1~I6，不降频、不改 REQ-105 措辞）、**ESC-002**（移除自行新增的「真人断线自动摸切」规则）、**ESC-003**（第 4 轮第二轮批准范围：限本文件 F-027 的四处职责级修正，不动设计骨架）——均已落入本文件
- 版本：v5（第 4 轮评审闭环版：F-027——把 `invariant{}` 的单一来源门禁由"符号目录黑名单"改为**职责级判定**，使 REQ-803 的 I1~I5 交叉校验与门禁不再互斥；v4 为第 3 轮闭环版）

---

## 变更影响（门禁项；当前无打开中的 CR）

**结论：无既有模块受影响，全部为新建。** CR-001 已于澄清阶段关闭，本阶段无打开中的 CR；`req_status` 显示未关闭变更 0。

理由与证据：

1. **项目尚未初始化**：`D:\majiang` 根层无 `Cargo.toml` / `pyproject.toml` / `package.json` / `go.mod` / `pom.xml`（feasibility E18；本阶段 `glob` 复核：根层不含我方工程文件，命中的 `*.toml|*.py|*.json` 全在 `.rust/` 缓存目录内）；
2. **无我方业务代码可改**：`glob {scripts,src,pysrc,server,session,web,frontend,data,tests}/**/*` 返回 0 个文件；不存在可被"就地扩展"的既有 MOD；
3. **既有资产只读**：`vendor/riichi-mahjong/`（引擎快照，受 C5 内容哈希锁定）、`verify/`（验证资产）、`docs/`、`.requirements/` 均不属可改代码。

| 受影响条目 | 既有内容摘要 | 变更后内容 | 兼容性 | 需更新的既有测试 |
|---|---|---|---|---|
| REQ（43 条） | 澄清件冻结的 43 条验收基线 | 无变化；本次全部新建实现 | 兼容（不变更） | 无（首次实现） |
| FP | 不存在 | 本文件新建 FP-001~FP-043（1:1 映射 43 条 REQ）；其中 **FP-005（REQ-105）挂 MOD-01**，FP-037（REQ-803）挂 MOD-09 | 新建 | 无 |
| MOD | 不存在 | 本文件 §3.2 首次定义 MOD-01~MOD-12（作为后续 CR 的就地扩展锚点）。**MOD-01 内含 `src/invariants.rs`，是 REQ-105 每步 I1~I6 的唯一实现；MOD-09 只承担 REQ-803 的 I1~I5 再校验（其中 I3 为可见牌计数版）与计数转发** | 新建 | 无 |
| 接口/契约 | 不存在 | 新建：桥接帧契约（含 `invariant{}`，**产出方唯一=engine-bridge**）、WS 帧契约、HTTP 路由（含复盘读取）、`PlayerViewV1` 字段白名单（§5.3/§7.3） | 新建 | 无 |
| 状态 | 不存在 | 新建 4 条状态机（§5.2.1~§5.2.4）：会话生命周期 / 观战模式 / 复盘游标 / 机器座位；`Committing*` 守卫顺序固定为"status → invariant → next.kind" | 新建 | 无 |
| 测试点 | 不存在 | 新建 TP-001~TP-068 | 新建 | 无 |
| 澄清件 §8 偏离表 §3.2 行 | 「cargo workspace 四 crate 作废，design-p1 须重新框定」 | 由 §3.2 新目录与模块划分落地 | 取代（文档级） | 无 |
| 澄清件 §8 偏离表 §7.2 行（TMP） | 「旧工作区 `D:\harnesstest\tmp`，待实测」 | 由 §1.4 A-2 设计假设 + 构建脚本探测链落地 | 兼容（不改需求） | `verify/README.md` §二 的 TMP 段落需改写 |
| 澄清件 §8 偏离表 D6 行（引擎锁定） | 「tar.gz SHA-256 + 源码树指纹，待补」 | 由 §1.4 A-3 设计假设 + `scripts/hash_vendor.py`（标准库）落地 | 兼容 | 无 |
| `verify/README.md` | §二 写明 `TMP='D:\harnesstest\tmp'`（旧工作区），并声明不存在的 `verify/results/` 与 `rustup-init.exe`（feasibility E13） | 开发期改为本工作区口径并删除不存在项 | **破坏（仅文档）** | 无自动测试；人工复核 |
| `verify/python/t2_fixed.py` | 三库 B01 对拍脚本，输出为文本 | 复用为 golden 生成器，追加 JSON 输出与输出目录 | 兼容（保留原文本输出） | 复用后需复跑一次确认原输出不变 |
| `verify/python/t4_flow.py` | pyriichi 压测；末行写不存在的 `verify/results/`（feasibility F9） | **不改动**（不复用，见 §4） | 兼容（不触碰） | 无 |
| `vendor/riichi-mahjong/**` | 只读引擎快照 | **禁止任何新增或修改**（会破坏 C5 指纹） | 兼容（零写入；构建产物改到 `.build/`） | 引擎自带 271 测试保持原样并作为 REQ-102 基线 |

**后续 CR 的就地扩展规则（本设计先立约定）**：任何后续变更若落在 `rimj.session` / `rimj.view` / `rimj.server` / `rimj.bots` / `engine-bridge` 等域内，必须修改对应 MOD 的职责、接口、字段、状态、错误分支与数据表，不得在文末追加"新增模块"平行实现；同域新增能力必须扩展既有 MOD，确需新建须写明"为何不能复用既有 MOD"。

---

## 1. 设计目标与可行性确认

### 1.1 设计目标（对齐澄清件 §1 七项成功度量）

| 澄清件度量 | 本设计的落地承诺 | 落点 |
|---|---|---|
| 引擎层稳定性：万局 0 失败、单局 <2ms | 复用 `engine_stress.rs` 的驱动算法，扩到 10000 局，`--release` 进程内直连；**每次状态迁移后由 `engine-bridge/src/invariants.rs` 执行 I1~I6 全量校验**（REQ-105 字面，见 §7.2 第 8 条），计时口径包含该开销；若实测超 2ms，按 §1.5 提请重裁 Q-006，设计阶段不放宽 | FP-004 → TP-004；FP-005 → TP-005、TP-006 |
| 会话/服务层：千局 0 失败、P95 <50ms（含桥接，不含网络） | 桥接常驻单进程 + 单行 JSONL + 视图按需 + 记录异步落盘（§7.2 九条硬约束，含逐项预算） | FP-039 → TP-058 |
| 链路 100 局 0 失败 | 客户端脚本直连本机 WS 跑完整局 | FP-039 → TP-059 |
| 判定一致性 100% | `verify/vendor/mahjong` 2.3.0 复算冻结 golden + 抽样 ≥200 例双向比对 | FP-035 / FP-036 → TP-054 / TP-055 |
| 可复现性：重放 100 次字节级一致 | 引擎 SHA-256 语义指纹（复用 `record::fingerprint`）+ 同 `(seed, rules, actions)` 重放 | FP-003 → TP-003 |
| 信息隔离 V1~V5 + U1~U6 | 投影只在 Rust 侧用 `EventTracker::for_seat` / `project_state` 生成；字段白名单常量 + 分层 import 断言；U2/V5 的 UI 级断言经 `web/selftest.html` 输出 JSON 结果 | FP-013 / FP-014 / FP-027 / FP-031（U2） / FP-033（U4） → TP-019~023、TP-043、TP-049、TP-051 |
| 真人可用性：浏览器内打完一局 | 9 分区 + 快捷键 `1~9/r/Enter/Space` + 破坏性动作二次确认；UI 级可判定项（分区不重叠、快捷键、底色）由自检页输出 JSON，整局实打由人工走查 | FP-025 / FP-026 / FP-028 / FP-030 → TP-041 / TP-042 / TP-044 / TP-046（人工实打一局） |

### 1.2 对 feasibility C1~C10 的设计响应

| 条件 | 设计响应 | 落点 |
|---|---|---|
| C1 显式 GNU 目标 | `scripts/env.ps1` 固化 `+stable-x86_64-pc-windows-gnu`；所有命令走该脚本；脚本先校验工具链目录存在，缺失即非 0 退出并提示（不提供 MSVC 路径，澄清件 §4 已禁止） | MOD-11 / A-1 |
| C2 临时目录可写 | `scripts/env.ps1` 按 `D:\majiang\.tmp` → `D:\majiang\data\tmp` → 平台临时目录三级探测（真实建目录+写文件+删），首个成功者写入 `TMP`/`TEMP` 并在启动日志打印；运行期不需要 TMP（仅构建期需要） | A-2 / MOD-11 |
| C3 离线可构建 | 仅 path 依赖 `vendor/riichi-mahjong`（features `full`），不新增任何 crates.io 依赖；`CARGO_TARGET_DIR` 指向 `.build/target` 使 vendor 树零写入 | MOD-01/MOD-11 |
| C4 自研帧层 | 帧层独立模块 `rimj.server.ws_frame`，先单测后集成（握手/文本帧/二进制帧/掩码/分片/关闭/超大帧） | FP-017 |
| C5 引擎快照锁定 | `scripts/hash_vendor.py`（仅标准库：`hashlib` + `os.walk`）生成 tar.gz SHA-256 + `src/**`+`Cargo.lock` 清单，写入 `docs/REQ-20261214-001/vendor-lock.md` | A-3 / MOD-11 |
| C6 比对基准可离线运行 | golden 由 `verify/vendor/mahjong` 2.3.0 复算生成，产物落 `data/golden/`，纳入自动回归 | FP-035 |
| C7 271 测试为基线 | `cargo +… test --all-features`（`CARGO_TARGET_DIR` 外置）作为 M0 门禁命令 | FP-001 |
| C8 会话层仅标准库 | `rimj.*` 全部只 import 标准库；用静态 import 白名单测试守住（禁止 fastapi/uvicorn/websockets/pydantic/anyio） | TP-001 附带断言 / §7.7 |
| C9 单次评审体量 | 设计按 9 组能力分组（与澄清件 §2 分组同构），便于逐组评审 | §2 分组列 |
| C10 验收可判定 | 每条 REQ 都有可判定 TP；三档压测与 V/U 用例全部自动化 | §8/§9 |

### 1.3 关键设计原则（贯穿全文）

1. **单一事实源在引擎侧**：判定、算番、合法动作、窗口仲裁、投影全部由 `riichi-mahjong` 承担；本设计不重写任何判定。
2. **投影是唯一出口**：界面与服务层永远拿不到引擎内部对象，只能拿 `PlayerViewV1`/`GodViewV1` 的 JSON（§3.2 依赖方向）。
3. **每步校验的产出只有一个来源（职责级）**：REQ-105 的每步 I1~I6 **判定与 `invariant{}` 的产出**只在 `engine-bridge/src/invariants.rs`（桥接与万局压测共用）；`rimj/**` **不产出、不覆盖、不放行** `invariant{}`，**不判断** `failed`，**不参与中止决策**。与此并行且互不冲突：Python 按 REQ-803 另做一次 **I1~I5 交叉校验**（不同信息面，结果只用于独立对照与告警，不写回 `invariant{}`），见 FP-037（§5.3/§7.6）。
4. **窗口推进以回执为准**：每次提交后用引擎返回的 `next` 重新计算 pending，绝不缓存 pending（R16 风险的根治点，§5.1 W3 规则）。
5. **Locked 不是错误**：`Locked` 表示"本座位回答已锁定、窗口尚未结算"，必须重回外层循环而非中断对局（§5.1）。
6. **记录不可丢**：REQ-901 为 P0「每局 100% 产出且任意一局可完整复盘」，因此记录写失败必须**中止**，不存在"降级为不可复盘"的中间态。
7. **不自愈**：不做崩溃自愈（澄清件 §10.1 ANG-05），故障后由人工重启，启动时按快照恢复（REQ-902 口径）。
8. **持久化不与延迟预算争路**：记录/快照异步写、批量 flush；提交热路径不做 fsync（§7.2）。
9. **不自行加严也不自行放宽澄清件口径**：设计可以细化实现方式，但不得修改 REQ 的判据文字；实例见 ESC-001（每步全量校验）与 ESC-002（不新增断线阈值）。

### 1.4 设计假设与开发首件验证点（feasibility §4 的 5 项未实测）

> 这 5 项**不作为已知事实**使用。全部标为设计假设，开发首件用 `req_verify` 落实测证据；不成立时按"设计侧回退"列处置。

| 编号 | 设计假设 | 若不成立的影响 | 开发首件验证点 | 设计侧回退 |
|---|---|---|---|---|
| A-1 | GNU 目标 `stable-x86_64-pc-windows-gnu` 组件齐全，`cargo build --all-features` 退出码 0（对应 C1） | 无法产出桥接可执行，全部 FP 阻断 | M0 首条命令：`cargo +stable-x86_64-pc-windows-gnu build --all-features`，记录退出码/日志/耗时；产物在 `.build/target/x86_64-pc-windows-gnu/` | 无代码级回退（澄清件禁止 MSVC）。`env.ps1` 探测失败即非 0 退出并提示"需人工介入"，不静默降级 |
| A-2 | `D:\majiang\.tmp` 可被子进程写，`os error 5` 不复现（对应 C2） | 无法首次编译，M0 阻断 | M0：让 `rustc` 在该目录真实写临时文件（一次真实构建即覆盖） | 三级回退链 `.tmp` → `data/tmp` → 平台临时目录；三级全失败则**不可回退**，按 feasibility §7.4 升级人工裁决。**注意**：`verify/README.md:87,93` 的 `os error 5` 结论来自旧工作区 `D:\harnesstest`，不能继承 |
| A-3 | `vendor/riichi-mahjong.tar.gz` 的 SHA-256 与源码树指纹可计算并复算一致（对应 C5） | 引擎锁定证据缺一项（不影响功能） | M0：跑 `scripts/hash_vendor.py`，产物写入 `docs/REQ-20261214-001/vendor-lock.md` 并注明"main 快照、未钉 commit" | 用 Python 标准库替代 PowerShell；两条都不可用时降级为"仅 `Cargo.lock` + `src/**` 文件清单 + mtime"，并在文档显著标注该局限 |
| A-4 | `github.com:443` 不通 / `codeload` 可达性 | 不影响本设计（全部 path 依赖 + 离线 vendor） | M0：记录一次探测输出 | 无需回退：设计保证零网络依赖（C3） |
| A-5 | 运行时版本字符串为 Python 3.12 / Rust 1.100.1 | 仅体现在版本日志 | M0：`config.py` 启动打印 `sys.version`，桥接启动打印 `rustc --version` | 非阻断：版本不符时启动日志告警并继续；若 Python < 3.12 导致语法/库不可用则启动失败并提示 |
| A-6 | 每步执行 I1~I6 全量校验后，单局仍可满足 Q-006 的 2ms 均值门槛 | 若超支，引擎层门槛需由提出人重新裁定（见 §1.5） | M0/M5：万局压测同时输出 I1~I6 **逐项耗时**与总均值/P95 | 设计侧**不得自行放宽**；只能按 §1.5 提交实测数据提请重裁 |

### 1.5 【ESC-001 裁决落地】每步全量校验与 <2ms 门槛的关系

**裁决内容（ESC-001 = A）**：恢复每步全量校验 I1~I6，不降频、不改 REQ-105 措辞；移除原有的分级校验划分与抽样参数；若开发阶段实测单局确实超过 Q-006 的 2ms 门槛，须带实测数据单独提请需求提出人重新裁定，**不得在设计阶段自行放宽**；Q-006 的三档门槛本身不变。

据此本设计的口径（与 REQ-105 字面一致）：

1. **每次状态迁移后执行 I1~I6 全部六项**：I1 点数守恒、I2 牌数 136、I3 每种牌 ≤4、I4 手牌张数符合阶段、I5 副露结构合法、I6 无非法状态组合。**不降频、不抽样、不分级**。
2. **实现位置唯一**：`engine-bridge/src/invariants.rs`（MOD-01）。桥接进程与万局压测程序**共用同一实现**，因此 TP-004 的计时必然包含校验开销；Python 侧不产出/不复算该结果（其 REQ-803 交叉校验是独立用途，见 FP-037）。
3. 引擎层「单局 <2ms」的计时口径**包含**上述每步全量校验的开销。
4. **风险与处置（写入设计，不只是口头）**：每步全量校验可能使单局耗时超过 2ms。若开发阶段实测确认超支，**必须带实测数据（局数、均值、P95、I1~I6 逐项耗时）单独提请需求提出人重新裁定 Q-006**；设计阶段与开发阶段均**不得自行放宽**（不得降频、不得抽样、不得把校验移出计时口径）。Q-006 的三档门槛保持不变。
5. 若需要修改 REQ-105 的校验频度文字，属于范围变更，必须走 `req_change`，不得由设计或开发单方决定。

---

## 2. 功能点分解

**分解口径**：一条 REQ 对应一个 FP（1:1，共 43 个），保证"不重叠、不遗漏"可机械核对；同名能力若跨 REQ，用 FP 内部子项表达，不拆平行 FP。

**优先级口径**：「优先级」列沿用其映射 REQ 在澄清件 §2 的 P0/P1。按澄清件 §2 表下说明，**P0 与 P1 同为验收必过项**，优先级只影响缺陷修复与评审整改的顺序，不表示 P1 可豁免或可延后验收。

| ID | 名称 | 对应REQ | 优先级 | 描述 | 验收标准 |
|---|---|---|---|---|---|
| FP-001 | 引擎自带测试基线 | REQ-102 | P0 | 以 `--all-features` 跑引擎自带测试作为判定正确性基线 | `cargo +stable-x86_64-pc-windows-gnu test --all-features` 输出 271 passed / 0 failed，退出码 0，日志留档 |
| FP-002 | B01 基准四用例回归 | REQ-101 | P0 | majsoul 预设下用固定牌山跑 B01 四用例并与期望精确比对 | 4 例番/符/点全部精确匹配（子家 8000、亲家 12000、自摸 3000/6000、2000/4000），0 偏差 |
| FP-003 | 同种子确定性重放 | REQ-103 | P0 | 固定 `(seed, rules, actions)` 重放 100 次比对每局末状态 SHA-256 指纹 | 100 次指纹完全一致，0 次不一致 |
| FP-004 | 引擎层万局压测 | REQ-104 | P0 | 进程内直连引擎跑 10000 局，统计失败数与均值；**计时口径包含每步 I1~I6 全量校验开销**（校验由 `engine-bridge/src/invariants.rs` 执行，与桥接同一实现） | 0 失败；单局均值 <2ms；输出局数/均值/P50/P95 与 I1~I6 逐项耗时；若超支按 §1.5 带数据提请重裁，不在设计阶段放宽 |
| FP-005 | 每步不变量校验 I1~I6 | REQ-105 | P1 | **由 `engine-bridge/src/invariants.rs` 在每次状态迁移后执行 I1~I6 全部六项**（不降频、不抽样、不分级）；结果经桥接 `invariant{}` 上报 | ①每步校验执行次数 == 状态迁移次数（万局累计相等）；②万局 0 次断言失败；③对 I1~I6 六项各至少一例越界注入均在**当步**触发断言失败（见 TP-006）；④`test_invariant_single_source.py` 按**职责级**判定通过（`rimj/**` 不产出/不覆盖/不放行 `invariant{}`、不判断 `failed`、不参与中止决策） |
| FP-006 | 种子牌山生成与固定牌山注入 | REQ-201 | P0 | 同 seed 生成同牌山；可注入固定牌序列复现走向；seed 写入对局元数据 | 同 seed 两次牌山逐元素相同；`from_tile_sequence` 注入后可精确复现指定局；`meta.json` 含 seed |
| FP-007 | 窗口循环三类返回处理 | REQ-202 | P0 | `AwaitWall` 送牌山、`Choose` 按 pending 遍历、`Locked` 立即重回 `next()` | 三类返回各按 §5.1 W1~W3 规则处理；随机策略连跑 500 局 0 失败 |
| FP-008 | 多座位同窗口全响应与仲裁 | REQ-203 | P0 | 对 `pending` 中每个 true 座位取 options 并提交；双响/三响仲裁结果与**从预设读出的取值**一致 | 双响/三响局面下两/三座位都收到窗口；仲裁结果 == 所加载预设的 `play.ron` / `play.abortive_draw.triple_ron` 语义（**不硬编码结论**，见 TP-012） |
| FP-009 | 非法动作拒绝与降级 | REQ-204 | P0 | 非法动作 → 记录错误码 → 重试一次 → 再失败取 options 首个合法项；全过程局面不变 | 前后状态指纹一致；错误码可观测；降级后对局继续 |
| FP-010 | 超时分档与默认动作 | REQ-205 | P1 | 机器座位 3s、真人座位 300s（270s 先提示）；超时自动摸切/Pass | 超时后自动提交且对局不中断；真人收到提示事件 |
| FP-011 | 断线重连恢复对局 | REQ-206 | P0 | 凭令牌重连后恢复手牌/副露/牌河/点数/可行动作集；**不另设断线阈值**，重连有效窗口与 REQ-205 的真人 300s 决策窗口一致（ESC-002） | 300s 决策窗口内重连：逐字段与断线前一致且可继续打到终局；到点后按 W5 自动摸切、对局继续；超窗后重连只重发当前视图、旧窗口动作被拒（`STALE_WINDOW`）；**不引入座位接管** |
| FP-012 | PlayerViewV1 版本化输出 | REQ-301 | P0 | 每次动作后向对应座位下发**22 个字段**（与冻结 REQ-301 逐名一致）的版本化视图：`schema_version, seat, round_wind, seat_wind, round_no, honba, kyotaku, scores, wall_remaining, hand, drawn, melds, furiten, riichi, discards, melds_public, riichi_flags, ippatsu_flags, dora_indicators, turn, phase, legal` | 字段集合与上述 22 名白名单**双向完全相等**（不缺不多）、`schema_version=1`、可序列化 |
| FP-013 | 隔离断言 V1~V5 | REQ-302 | P0 | 五项泄漏用例自动化 | V1~V5 全通过，0 泄漏 |
| FP-014 | 投影由引擎承担 | REQ-303 | P0 | 用 `EventTracker::for_seat` / `SeatObservation` 生成视图，禁止手工遍历内部状态删字段 | 代码评审确认无手工删字段实现；投影模块不引用 `GameState` 遍历 |
| FP-015 | UIModel 界面附加项 | REQ-304 | P1 | 下发 view + legal_actions + action_labels + can_undo + hint | `can_undo` 恒 False 且有断言；`hint` 可关闭且关闭后 legal_actions 不变 |
| FP-016 | 单命令启动与端口 | REQ-401 | P0 | 一条启动命令监听 `127.0.0.1:<port>`，浏览器可加载并建连；端口可配置 | 启动即打印 listening 与 seed；端口占用时非 0 退出并提示换端口 |
| FP-017 | 自研 RFC6455 帧层 | REQ-402 | P0 | 握手、文本帧、**二进制帧**、掩码校验、分片拼接、关闭帧、超大帧拒绝 | 七项行为各有单测：帧层对二进制帧（opcode 0x2）按与文本帧相同的长度/掩码/分片规格解析；**协议层对本协议的二进制负载一律回 1003 关闭**（本契约只承载 JSON 文本，不做文本/二进制双路径）；非法掩码/超限帧返回 1002/1007/1009 不崩溃 |
| FP-018 | 座位令牌防冒名 | REQ-403 | P1 | 开局下发绑定座位的令牌；伪造/缺失/他人令牌提交被拒 | 三类非法令牌 100% 被拒并返回错误码，局面不变 |
| FP-019 | 窗口号防重放与幂等 | REQ-404 | P1 | 过期/不匹配 window 号提交被拒；同 window 重复提交只生效一次 | 返回 `STALE_WINDOW`，局面不变；重复提交只产生一条事件 |
| FP-020 | 双向消息契约 | REQ-405 | P0 | 下行 view/event/options/error/end，上行 choose/reconnect | 六类消息体齐备；客户端遇未知 type 忽略不崩溃 |
| FP-021 | 随机策略座位 | REQ-501 | P0 | 只从当前 legal actions 中随机选择 | 连跑 500 局 0 失败、0 非法动作 |
| FP-022 | 启发式策略座位 | REQ-502 | P1 | 综合向听数 + 有效牌 + 立直/防守出牌 | 连跑 500 局 0 失败；所有出牌均在 legal 内 |
| FP-023 | 外部子进程座位与故障隔离 | REQ-503 | P1 | 外部决策方以 mjai JSONL stdio 接入；崩溃时该座位被接管 | 子进程被 kill 后其他座位继续、主进程不退出、记录出现一次故障事件 |
| FP-024 | 1 真人 + 3 机器完整对局 | REQ-504 | P0 | 东 1 局打到终局结算（含荣和/自摸/流局） | 一局不漏打完；结算点数守恒且事件流可复核 |
| FP-025 | 纯样式绘制牌面 | REQ-601 | P1 | 34 种牌 + 赤宝标记全用 CSS/Unicode，无图片 | 图片文件数 0；34 类牌齐全；单张约 48×64px、底色 `#F5F2E8` |
| FP-026 | 9 分区布局 | REQ-602 | P1 | 顶栏/他家×3/中央牌河/我的座位/手牌区/摸牌位/动作栏/提示区/观战条 | 1280×800 内九区齐全、不重叠、不滚动出界 |
| FP-027 | 渲染 PlayerViewV1 + U1/U6 | REQ-603 | P0 | 六类显示信息全部来自视图；约束 U1/U6 | 数据来源断言通过；下发数据无牌山/他家手牌；界面 0 处引用引擎内部对象 |
| FP-028 | 操作与快捷键 + U5 | REQ-604 | P0 | 点选→出牌、按钮随 options、快捷键、破坏性动作二次确认 | 四项交互可用；非法动作被拒后局面不变并刷新为当前可行动作集 |
| FP-029 | 信息面板与提示区 | REQ-605 | P1 | 点数/宝牌/余牌/巡目/立直/一发/振听正确显示；提示可隐藏 | 各面板数值与视图一致；隐藏提示不影响出牌 |
| FP-030 | 浏览器内打完一局并刷新续局 | REQ-606 | P0 | 仅用浏览器完成整局（含立直/副露/和牌） | 打完一局；中途刷新重连不丢局面 |
| FP-031 | 三模式观战/复盘 + U2 | REQ-701 | P0 | 跟随视角/上帝视角/复盘三模式 + 横幅 + 切换入口 | 三模式可进入；横幅显示模式名与跟随座位号；跟随视角机器座位手牌为遮蔽占位 |
| FP-032 | 上帝视角让座不可逆 + U3 | REQ-702 | P0 | 进行中开上帝视角需显式确认，之后该座位不可提交且本局不可切回 | 确认弹窗出现；之后该座位任何提交被拒（`GOD_MODE_SEATED`）且局面不变 |
| FP-033 | 复盘跳转与重放一致 + U4 | REQ-703 | P0 | 任意历史对局可打开（列清单 → 按 seed 打开）；跳转第 n 步与确定性重放逐字段一致；不一致必须告警 | 历史局可枚举并可打开；首/中/末 3 个跳转点逐字段一致；污染后跳转显式告警并停住；不存在的 seed 返回 `REPLAY_NOT_FOUND` |
| FP-034 | 复盘时间轴 | REQ-704 | P1 | `◀◀ ◀ [n / N] ▶ ▶▶` 四控件 | 步进/首末跳转正确；边界按钮禁用 |
| FP-035 | B02~B14 golden 冻结 | REQ-801 | P0 | 用 mahjong 2.3.0 复算番/符/点写入 golden 并纳入自动回归 | golden 文件生成；引擎输出与 golden 逐例相等，0 偏差 |
| FP-036 | 抽样比对一致率 | REQ-802 | P0 | ≥200 例（立直/副露/七对/国士/流局罚符）双向比对 | 番/符/点三项一致率 100% |
| FP-037 | 会话层不变量再校验 | REQ-803 | P1 | 会话层跑局时**用公开投影聚合量**再做一次 I1~I5 端到端校验（与 Rust 实现独立，构成交叉校验；**不承担 REQ-105 的每步 I1~I6**）。**信息面边界**：I1/I2/I4/I5 可由公开聚合量判（`scores`、`wall_remaining`、各座位 `concealed_count`、`melds_public`、`discards`、`phase`）；**只有 I3（每种牌 ≤4）需要全量牌身份，会话层只能做"可见牌计数版"**（仅统计已见于自己手牌/副露/牌河/宝牌指示的每种牌数，能发现"可见牌已超过 4"这类明显违规）；**I3 的全量版只在 `engine-bridge/src/invariants.rs`** | 千局 0 次失败（I1~I5 按上述信息面口径）；再校验执行次数与迁移次数一致；仅在 `rimj.invariants` 内实现；`test_invariant_single_source.py` 职责级断言通过；I3 判定强度差异须在日志标注 `mode=visible` |
| FP-038 | 一致性用例可独立交付 | REQ-804 | P1 | 固定牌山+期望合法动作集、非法动作+期望错误码用例集可脱离服务端运行 | 独立命令退出码 0，接入方可直接自测 |
| FP-039 | 会话层与链路层压测 | REQ-805 | P0 | 会话层 1000 局、链路 100 局 | 会话层 0 失败且 P95 <50ms；链路 0 失败 |
| FP-040 | 每局记录落盘 | REQ-901 | P0 | 每局产出 JSONL 事件流 + 结算 JSON + seed + 预设名；**记录写失败即中止该局**（不降级、不允许"可玩但不可复盘"） | `data/records/<seed>/` 三件齐全；任取一局可完整复盘；写失败时会话转 `Failed`、非 0 退出、无半更新 |
| FP-041 | 快照恢复续局 | REQ-902 | P1 | **人工重启**（进程被强制结束后由人重新启动）时凭快照 + 记录恢复到最近一致窗口 | 无半更新状态；恢复指纹与最后提交一致；可继续打完 |
| FP-042 | 旁观鉴权留痕 | REQ-903 | P1 | 上帝视角开启需确认并在该局记录留痕（时间 + 会话标识） | 记录中出现留痕条目，复盘可查到 |
| FP-043 | 记录隐私白名单 | REQ-904 | P0 | 落盘与日志不含账号/IP/昵称等身份信息 | 白名单扫描记录目录与日志，身份类字段 0 处 |

> 分组分布（与澄清件 §2 的 9 组同构）：引擎基线 FP-001~005；窗口驱动 FP-006~011；投影边界 FP-012~015；协议端口 FP-016~020；机器座位 FP-021~024；网页界面 FP-025~030；观战复盘 FP-031~034；基准一致性 FP-035~039；落盘加固 FP-040~043。

---

## 3. 现状与影响分析

### 3.1 现状：四类既有资产、零业务代码

| 资产 | 位置 | 状态 | 本需求的处置 |
|---|---|---|---|
| 引擎源码快照 | `vendor/riichi-mahjong/`（v0.1.0，edition 2021，`rust-version 1.88`，features `full`） | 只读，受 C5 内容哈希锁定 | 作为唯一引擎来源，桥接以 path 依赖引用；**禁止任何写入**（构建产物改到 `.build/target`） |
| 离线 crate 缓存 | `.rust/cargo/registry/` | 只覆盖引擎自身依赖 | 不新增 crates.io 依赖（C3） |
| 验证资产 | `verify/python/*.py`、`vendor/riichi-mahjong/examples/{b01,engine_stress,verify_extra}.rs`、`vendor/riichi-mahjong/tests/*` | 可独立复跑 | 按 §4 复用为"我方可执行入口"；因 vendor 只读，**等价重建到 `engine-bridge/` 下**，禁止改 vendor 文件 |
| 文档与流程产物 | `.requirements/`、`docs/REQ-20261214-001/` | 事实源 + 版本化副本 | 设计件归档到 `docs/REQ-20261214-001/design-p1.md` |

### 3.2 新目录与模块划分（澄清件 §8 偏离表"§3.2 cargo workspace 四 crate 作废"的处置）

**作废后为什么这样框定**：栈 B 把会话/服务层交给 Python，因此原四 crate 中 `session`/`view`/`server`/`bots` 的**职责**必须在 Python 侧重新落地，而 Rust 侧只保留"最小桥接可执行"（澄清件 §8 原文）。所以新结构 = **1 个 Rust 桥接工程 + 1 个 Python 包（10 个职责子域）+ 1 个纯静态前端 + 工具/数据目录**。

**REQ-105 的落点（F-026 闭环，F-027 校正）**：每步 I1~I6 全量校验**只存在于 Rust 侧** `engine-bridge/src/invariants.rs`，桥接进程与万局压测程序共用该文件。Python 侧**不产出** `invariant{}`、**不判断** `failed`、**不参与中止决策**；它只读取桥接上报的 `invariant{}` 做计数核对与日志转发，另按 REQ-803 用公开投影聚合量做 **I1~I5 交叉校验**（其中 I3 是"可见牌计数版"，全量版只在 Rust；见 FP-037 与 §5.3）。

```
D:\majiang\
├─ engine-bridge\                 # Rust 侧唯一业务工程（crate: riichi-bridge）
│  ├─ Cargo.toml                  # 仅 path 依赖 ../vendor/riichi-mahjong (features=["full"])
│  ├─ src\main.rs                 # stdio 行循环：读请求帧→派发→写响应帧
│  ├─ src\driver.rs               # 窗口推进原语（next/submit/options），Locked 语义在此层
│  ├─ src\invariants.rs           # ★ REQ-105 每步 I1~I6 全量校验的唯一实现 + 执行计数 + 逐项耗时
│  ├─ src\project.rs              # PlayerViewV1 / GodViewV1 构建（只调 EventTracker::for_seat / project_state）
│  ├─ src\snapshot.rs             # GameState 快照 + SHA-256 指纹（复用 record::fingerprint）
│  ├─ src\record_out.rs           # 记录行生成（复用 record::codec）
│  ├─ tests\invariants_*.rs       # I1~I6 六项注入用例（当步触发）+ 执行计数一致性
│  └─ examples\                   # b01_majsoul / wanju_stress（万局压测，链接 invariants.rs）/ speed_probe
├─ src\rimj\                      # Python 包（仅标准库）
│  ├─ main.py / config.py / telemetry\        # 入口、参数、日志阶段标记
│  ├─ contracts\{messages,errors,view_schema}.py   # 帧契约、错误码、PlayerViewV1 22 字段白名单
│  ├─ bridge\{client,lifecycle}.py                 # 行协议 + 子进程启停/健康检查（**不做自动重启**）
│  ├─ session\{match,window,seats,timers,recovery}.py   # ★ 会话层：窗口循环、仲裁、超时、断线、恢复
│  ├─ view\{ui_model,spectator,masking}.py         # ★ 视图层：UIModel 附加项、观战视图、遮蔽占位
│  ├─ server\{http_static,ws_frame,ws_server,router,auth}.py  # ★ 服务层：静态 + RFC6455 + 路由（含 /replay/*）+ 鉴权
│  ├─ bots\{random_bot,heuristic_bot,external,registry}.py   # ★ 机器座位
│  ├─ records\{writer,reader,replay,privacy}.py    # 落盘（flush 失败即终止）/复盘读取/隐私扫描
│  ├─ invariants\{recheck,fingerprint}.py           # REQ-803：用公开投影聚合量做 I1~I5 交叉校验（I3=可见牌计数版）+ 指纹 + `invariant{}` 计数转发；不产出/不放行 invariant{}
│  └─ __init__.py
├─ web\                           # 纯静态前端（无框架、CSS 画牌）
│  ├─ index.html / app.js / board.js / tiles.css / layout.css
│  └─ selftest.html               # 浏览器内自检页（测试工具，不计入 REQ-6xx 九分区）
├─ tests\                         # Python 测试：unit / integration / isolation / perf / fakes / fixtures / consistency
├─ scripts\                       # env.ps1 / build.ps1 / serve.ps1 / test.ps1 / hash_vendor.py / stress_*.ps1
├─ data\records\<seed>\           # meta.json / events.jsonl / settlement.json / snapshot.json / godmode.jsonl
├─ .build\                        # CARGO_TARGET_DIR（gitignore），保证 vendor 零写入
├─ .tmp\                          # TMP/TEMP 首选目录（A-2）
├─ vendor\riichi-mahjong\         # 只读
├─ verify\                        # 既有验证资产（只读复用）
└─ docs\REQ-20261214-001\
```

**模块职责边界与依赖方向（单向，禁止反向 import）**

```
web (JS) ──HTTP/WS JSON──> rimj.server ──> rimj.session ──> rimj.bridge ──stdio JSONL──> engine-bridge (Rust) ──> vendor engine
                                     └──> rimj.view ──> rimj.contracts
rimj.bots ──> rimj.bridge（只拿 options/actions，不拿他人视图）
rimj.records ──> rimj.contracts（只消费桥接产出的记录行）
rimj.invariants ──> rimj.contracts（只读公开投影聚合量；只读 invariant{} 做计数核对，不用它作为自身再校验的输入）
```

| MOD | 名称 | 职责（一句话） | 允许依赖 | 禁止依赖 | 承载 FP |
|---|---|---|---|---|---|
| MOD-01 | `engine-bridge`（Rust） | 引擎宿主：窗口原语、**每步 I1~I6 全量校验（`src/invariants.rs`，REQ-105 唯一实现）**、座位投影、快照、记录行、指纹 | `riichi-mahjong`（`full`） | 网络/目录策略/会话仲裁策略 | FP-002~005、FP-012~014、FP-035、FP-040~041 |
| MOD-02 | `rimj.bridge` | 行协议与子进程**启停/健康检查**（常驻、超时、半行容错；**明确不做自动重启**）；转发 `invariant{}` | stdlib | `rimj.session`/`server` | FP-023、FP-041 |
| MOD-03 | `rimj.session` | 窗口循环、多座位仲裁、计时、断线、恢复、上帝视角让座；按 `invariant.failed` 决定是否中止 | MOD-02、MOD-04、MOD-08、MOD-09 | 引擎内部对象；`rimj.server` | FP-006~011、FP-018~019、FP-024、FP-032、FP-041 |
| MOD-04 | `rimj.view` | UIModel 附加、观战/上帝/复盘视图组装、遮蔽占位 | MOD-08 | MOD-02/MOD-03（不得自行取引擎数据） | FP-012、FP-015、FP-027、FP-031 |
| MOD-05 | `rimj.server` | HTTP 静态 + 复盘路由 + RFC6455 帧层 + 令牌/窗口校验 | MOD-03、MOD-04、MOD-07、MOD-08 | MOD-02（不得绕过会话直接调桥接） | FP-016~020、FP-030、FP-033、FP-042 |
| MOD-06 | `rimj.bots` | 随机/启发式/外部子进程三种决策方 | MOD-02、MOD-08 | MOD-04（不得看他人视图） | FP-021~023 |
| MOD-07 | `rimj.records` | 落盘布局、复盘读回、隐私白名单扫描 | MOD-08、MOD-09 | MOD-02（记录行由桥接产出） | FP-033~034、FP-040、FP-043 |
| MOD-08 | `rimj.contracts` | 帧契约、错误码表、`PlayerViewV1` 22 字段白名单、schema 版本 | stdlib | 其余全部（叶子模块） | FP-012、FP-020、FP-043 |
| MOD-09 | `rimj.invariants` | **REQ-803 会话层端到端再校验（I1~I5，仅用公开投影聚合量；其中 I3 为"可见牌计数版"，全量版只在 engine-bridge）**、指纹比对、**`invariant{}` 计数核对与日志转发**。**职责级禁令**：不产出/不覆盖/不放行 `invariant{}`、不判断 `failed`、不参与中止决策；**不承担 REQ-105 的每步 I1~I6** | MOD-08 | MOD-02/03 的内部状态；引擎内部对象 | FP-037（**不含 FP-005**） |
| MOD-10 | `web/` | 9 分区布局、CSS 画牌、交互、观战条、时间轴、自检页 | 仅 WS/HTTP 契约（JSON） | 任何 Python/Rust 概念名 | FP-025~031、FP-034 |
| MOD-11 | `scripts/` + `.build/` | 环境固化、构建、压测、哈希锁定 | `req_verify` 命令 | 业务模块 | FP-001、FP-016、FP-039 |
| MOD-12 | `rimj.main/config/telemetry` | 参数、路径、阶段日志、启动自检 | 全部（组装方） | — | FP-016、FP-042 |

**"界面/服务层不得直接读引擎内部状态，只能读投影视图"在模块结构上如何落实（可验证，不是口号）**

1. **物理隔离**：引擎类型（`GameState`/`Action`/`Response`/`Tile`/`Meld`/`SeatMap`）只允许出现在 `engine-bridge/**`；Python 侧仅以字符串牌名（`"3p"`）、整数、布尔在 `contracts` 定义的字典里流通。
2. **通道隔离**：`rimj.server` 与 `rimj.view` 只与 `rimj.session` 交互，而会话层从 `rimj.bridge` 得到的每一帧都已被 `engine-bridge` 投影过；`rimj.bridge` 的对外接口按设计**只返回 dict/str/int/bool**，不暴露任何"引擎对象代理"。
3. **校验产出的单一来源（F-026 建立，F-027 收窄为职责级）**：`invariant{}` 只能由 `engine-bridge/src/invariants.rs` **产出**。`rimj/**` 的禁令是**职责级**的三条：①不得**产出/覆盖/放行** `invariant{}`（不得对其字段赋值、不得把自算结论写回、不得因自算通过而跳过桥接给出的 `failed`）；②不得**判断** `failed`（该判断只发生在 `rimj/session/**` 的中止决策里，且只读桥接值）；③不得**参与中止决策**以外的用途。**明确允许**：`rimj/invariants/recheck.py` 做 REQ-803 的 I1~I5 **交叉校验**——它只读公开投影聚合量、结果仅用于独立对照与告警（日志 `[recheck] mode=visible`），不写回 `invariant{}`、不影响中止判断。**被禁止的**是在 `rimj/**` 另造一套 REQ-105 的每步 I1~I6 判定并把它当作放行依据（那才是"双实现漂移"）。
4. **静态断言**（`tests/isolation/`）：
   - `test_layering.py`（AST 扫 import + 标识符黑名单）：`rimj.server` 不得 import `rimj.bridge`；`rimj.view` 不得 import `rimj.bridge` / `rimj.session`；除 `rimj.bridge` 外任何 Python 模块不得 import 桥接内部；
   - `test_web_refs.py`：`web/**` 不得出现 `engine|GameState|SeatMap|riichi_mahjong` 等标识（U6）；
   - `test_project_boundary.py`：`engine-bridge/src/project.rs` 不得出现 `GameState` 字段访问（只允许 `EventTracker`/`SeatObservation`，U6 的引擎侧对偶）；
   - **`test_invariant_single_source.py`（F-026 建立，F-027 改为职责级判定 + 显式白名单）**：**不再按"I1~I6 语义符号出现的目录"判定**（那种符号黑名单会与 REQ-803 的 I1~I5 交叉校验必然冲突、误报），改为按职责判三条：
     (a) `invariant{}` 的**构造/写回**只允许出现在 `engine-bridge/src/invariants.rs`；`rimj/**` 出现对 `invariant` 载荷的写入（赋值/合并/生成）即失败；
     (b) `failed` 的**读取**只允许出现在 `rimj/session/**`（中止决策）与 `rimj/telemetry/**`（日志转发）；任何 `rimj/**` 用自算结果覆盖/放行 `failed` 即失败（静态检查"存在对 `failed` 的写操作"）；
     (c) **显式白名单** `rimj/invariants/recheck.py`：只允许 import `rimj.contracts`；只允许读公开投影聚合量（`scores`、`wall_remaining`、`concealed_count`、`melds_public`、`discards`、`phase`）；**禁止** import `rimj.bridge` / `rimj.session` 内部、禁止把 `invariant{}` 作为自身输入、禁止写任何状态。
     三条全满足即通过；任一违背即失败。
5. **失败即红**：上述断言纳入 `req_config` 的 `unit` 命令，任何一条违例即构建失败，而不是靠评审人肉眼发现。

### 3.3 受影响调用方与受影响测试

- **受影响调用方：无**（无既有业务代码）。
- **受影响既有测试**：`vendor` 271 项测试**不修改**，作为 REQ-102 基线被"继承"；`verify/python/t2_fixed.py` 需小幅扩展（见 §4.1）；`verify/python/t4_flow.py` 不动；`verify/README.md` 有过期表述需人工更新（不构成自动回归）。
- **需回归的既有用例**：REQ-101/102/103/104/105（引擎基线五条）——它们是"引擎快照未变 + 校验强度未变"的守门人，任何构建配置变更（目标三元组、features、target-dir）或校验项变更都必须重跑。

### 3.4 使用的工具与回退说明

| 期望工具 | 是否可用 | 处置 |
|---|---|---|
| `ci_codegraph_explore/query/impact`、`ci_ast_search` | **不可用**（本会话工具集未提供该 MCP/二进制，无法调用） | 回退 `read`/`grep`/`glob`；回退影响：拿不到跨模块调用图与"调用方 fan-in"，只能做**符号级定位 + 引用点枚举**。已在 §3.1/§4 与下表逐条给出 `文件:行号` 证据；开发期若 `ci_*` 可用，须重跑 impact 复核 MOD-01~MOD-12 的边界与 fan-in |

回退调研的关键证据（可复核）：

| 事实 | 证据 |
|---|---|
| 窗口协议三态与提交状态 | `vendor/riichi-mahjong/src/engine/state.rs:726-730`（`NextStep`）、`:741-745`（`SubmitStatus`） |
| `Locked` 的确切语义 | `src/engine/flow.rs:159-173`：座位回答被 `lock_response` 锁定后，`can_close_early` 为假即返回 `Locked`（窗口未结算、引擎不推进） |
| 提交回执带权威 `next` | `src/engine/flow.rs:57-68`：`StepResult { status, changes, next: self.next() }` |
| 窗口号不匹配即拒 | `src/engine/flow.rs:107-117`：`received != expected` → `WrongWindow` |
| 座位投影入口 | `src/engine/tracker.rs:263`（`new` 全知）、`:279`（`for_seat`）、`:342-356`（`shanten/waits` 在手牌隐藏时返回 None） |
| 状态投影入口 | `src/record/projection.rs:142`（`SeatObservation`）、`:209`（`project_state`） |
| 语义指纹（SHA-256） | `src/record/fingerprint.rs:75-77`；`record/README.md:169` 说明域分隔与排除项 |
| 牌山序列注入 | `src/core/wall.rs:193`（`from_tile_sequence`） |
| 快照恢复 | `src/engine/flow.rs:37-43`（`from_state` + `validate_snapshot_fields`）；`state.rs:97-111`（`SnapshotError`） |
| mjai 事件与编解码 | `src/mjai.rs:18-104`（`Event`）、`:255`（`encode_jsonl`）、`:296`（`filter_for_seat`） |
| 外部决策方接口形态 | `src/mortal/process.rs:35`（`MortalBackend`）、`:56-67`（`MortalProcessConfig` 含 `ReplyMode`/`reply_timeout`） |
| majsoul 预设的仲裁取值 | `src/rules/presets.rs:203-217`（`MAJSOUL_PLAY`，其中 `:204` `ron: RonClaims::Multiple`、`:217` `abortive_draw: MAJSOUL_ABORTIVE_DRAWS`）；`:160-166`（`MAJSOUL_ABORTIVE_DRAWS`，其中 `:165` `triple_ron: false`）；`:444,453`；`:1027` 表驱动测试 `triple_ron: matches!(name, "tenhou" \| "riichi_city")` |
| runner 两阶段持久化契约 | `src/runner/README.md:5,58-68`；`src/runner/store.rs:68,96`（`RecordStore`/`RecordWriter`） |
| 既有驱动循环（含 Locked break） | `vendor/riichi-mahjong/examples/engine_stress.rs:44-111`，尤其 `:94-103` |
| 旧工作区 TMP 结论（不可继承） | `verify/README.md:87,93` |

---

## 4. 原流程复用与改造分析

**总体判断**：无既有业务代码可复用（项目未初始化），因此"复用"的对象是**验证资产与引擎能力**，而不是业务流程。改造一律落在新建的 `engine-bridge`/`rimj`/`web` 内，**vendor 树零写入**（改 vendor 会破坏 C5 指纹，并使"引擎基线"失去意义）。

### 4.1 原流程/调用链与处理方式

| 原流程 | 现有实现/入口 | 处理方式 | 改造点 | 兼容/回归边界 |
|---|---|---|---|---|
| 窗口驱动主循环 | `vendor/riichi-mahjong/examples/engine_stress.rs:44-111`（`play()`） | **复用（算法）+ 改造（语言与位置）** | 算法搬到 `rimj.session.match` + `engine-bridge/src/driver.rs`；保留 `AwaitWall→Wall→Choose→pending 遍历→Locked 立即 break` 骨架；步数上限 50000 保留；指纹由 `format!("{:?}", state)` 改为 SHA-256（复用 `record::fingerprint`）；错误由 `Result<_, String>` 改为结构化错误码 | 兼容：不改引擎；回归范围 = REQ-202（500 局）、REQ-805（1000 局）。**禁止**在 vendor 下新增等价入口，改在 `engine-bridge/examples/` 重建 |
| 引擎原语调用（next/submit/options） | `src/engine/flow.rs:49-68`、`src/engine/query.rs:28-49` | **复用（原样）** | 无 | 兼容：只读调用 |
| 单座位投影 | `EventTracker::for_seat`（`tracker.rs:279`）+ `project_state`/`SeatObservation`（`projection.rs:209,142`） | **复用（核心）** | 桥接侧把 `TrackedRound/TrackedPlayer` 组装为 `PlayerViewV1`（22 字段白名单在 `contracts/view_schema.py`） | 兼容：不改引擎；回归 = V1~V3 断言（TP-019~021） |
| mjai 事件编解码 | `src/mjai.rs:18-104,255,296` | **复用** | 桥接信封（D-4，已评审确认 r2）：事件行保持 mjai 词表原样，另加 `view/step/snapshot` 信封行 | 兼容：mjai 字段名不改（澄清件 §4 明确禁止改 mjai 字段名） |
| SHA-256 语义指纹 | `src/record/fingerprint.rs:75` | **复用** | 用于 REQ-103 重放比对与 REQ-902 恢复校验 | 兼容：只读调用 |
| 记录 JSONL 编解码 | `src/record/codec.rs:68`（`encode_jsonl`）、`record/mod.rs:11-24` 导出面 | **复用** | 桥接只产出记录行，目录布局/隐私扫描/复盘读取由 `rimj.records` 负责；**flush 失败即判定记录失败并终止该局**（不降级） | 兼容：不改格式；回归 = REQ-901（TP-060/TP-068） |
| 引擎快照恢复 | `Engine::from_state`（`flow.rs:37`）+ `SnapshotError`（`state.rs:97`） | **复用** | 快照文件布局、`commit_seq`、原子替换由 Python 定义；**只用于人工重启后的恢复，不用于自动自愈** | 兼容：回归 = REQ-902（TP-061） |
| runner 每消息两阶段持久化 | `src/runner/README.md:5,58-68`；`store.rs:68,96` | **不直接复用（已评审确认 r2，D-3）** | — | **理由**：其契约要求"收到消息即 durable append、处理结果再 durable append"，即每消息两次同步落盘；按本机典型 100~150 次提交/局，会引入约 200~300 次同步写，与 Q-006 的"会话层 P95 <50ms/局"直接冲突；且澄清件把持久化边界限定为"单步失败必回滚、不留半更新"+"凭快照 + 记录恢复最近一致窗口"（§4 范围外第 18 条），runner 的 WAL 语义**超出需求**。保留升级路径 |
| 外部决策方（mjai stdio）适配 | `src/mortal/process.rs:35,56-67` | **借鉴接口形态，Python 侧重实现** | 照抄其设计要点：`ReplyMode`（每条事件回/仅提示回）、`reply_timeout`、子进程崩溃即座位故障；`rimj.bots.external` 用 `subprocess` + 行协议实现 | **为何不能直接复用**：它是 Rust `async` trait（依赖 tokio），Python 无法直接调用；且澄清件要求会话/服务层仅标准库，未要求引入 tokio 进程模型 |
| B01 基准四用例 | `vendor/riichi-mahjong/examples/b01.rs:52-60` | **复用 + 改造** | 预设由 `tenhou` 改为 `majsoul`（Q-002 取代计划书 §4.4）；输出改为"期望值断言"（子家/亲家分别断言）；在 `engine-bridge/examples/b01_majsoul.rs` 重建 | 兼容：不改 vendor；回归 = REQ-101（TP-002） |
| 引擎万局压测 | `engine_stress.rs:117-166`（`main`） | **复用 + 改造** | 500 → 10000 局；**压测程序（`engine-bridge/examples/wanju_stress.rs`）与桥接共用同一 `src/invariants.rs`**，因此每步 I1~I6 校验开销必然计入 TP-004 的计时；输出失败数/均值/P50/P95 与 **I1~I6 逐项耗时**；指纹改 SHA-256；统计口径排除进程启动 | 兼容；回归 = REQ-104 + REQ-105（TP-004/TP-005/TP-006）。TP-004 的证据对象 = `examples/wanju_stress.rs` + `src/invariants.rs`（同一实现）。若均值超 2ms，按 §1.5 带数据提请重裁，不在设计/开发阶段放宽 |
| mahjong 2.3.0 复算 | `verify/python/t2_fixed.py` | **复用（作为 golden 生成器）** | 追加 JSON 输出到 `data/golden/`；去掉 pyriichi 分支（不进生产/不作基准）；保留原文本输出 | 兼容：原输出不变；回归 = REQ-801/802（TP-054/055）。无网络依赖（C6） |
| pyriichi 流程压测 | `verify/python/t4_flow.py` | **不复用** | — | 理由：①pyriichi 牌山注入失败（`verify/README.md:74` 明确记载），不能满足 REQ-201 的可注入要求；②3.7s/局，与三档压测无关；③非生产库，且末行会写不存在的 `verify/results/`（feasibility F9）。仅作历史证据保留 |
| 观测接口探测 | `vendor/riichi-mahjong/examples/verify_extra.rs:49-61` | **复用为冒烟** | 作为 REQ-303 的"投影入口可用"冒烟（`for_seat` 可用性） | 兼容；回归 = REQ-303（TP-024） |
| 引擎自带 271 测试 | `cargo +… test --all-features` | **复用（不改）** | 构建产物改到 `.build/target`，vendor 树保持零写入 | 兼容；回归 = REQ-102（TP-001） |
| 静态文件 + 长连接 + 复盘读取 | 无既有实现（本机无 WS 库，feasibility E16） | **新建** | `rimj.server`：`http.server` 供静态文件与握手升级 + `/replay/*` 只读路由；RFC6455 帧层自研（C4） | 无兼容包袱；回归 = REQ-401/402/703（TP-026~032、TP-064~067） |
| 会话驱动 / 投影 / 界面 / 落盘 / **每步校验** | 计划书 §3.2 四 crate 已作废 | **新建** | 由 §3.2 的 MOD-03/04/05/07/10 承载会话与界面；**MOD-01 的 `src/invariants.rs` 承载 REQ-105 每步校验** | 见 §变更影响 |

### 4.2 兼容与回归边界（明确写死）

1. **兼容**：引擎调用全部走公开 API（`Engine`/`EventTracker`/`record::*`/`mjai::*`），不改 vendor 一行；mjai 字段名不改；`PlayerViewV1` 只支持 v1（不做向后兼容，澄清件 ANG-11）。
2. **不兼容（仅文档级）**：`verify/README.md` 的 TMP 旧工作区段落与两处不存在文件描述需改写；不影响任何自动测试。
3. **回归清单（每轮构建必跑）**：**REQ-101、REQ-102、REQ-103、REQ-104、REQ-105**（引擎基线五条）→ "引擎快照 + 构建配置 + 校验强度未漂移"的证据；REQ-202（500 局）→ `Locked` 处理未退化；`rimj` 侧分层断言与 V/U 用例全量。
4. **回归触发条件**：改 `features`、改目标三元组、改 `CARGO_TARGET_DIR`、改预设（`majsoul`）、**改 `invariants.rs` 的校验项集合（任何增删都视为 REQ-105 口径变更，须走变更流程）**、升级引擎快照——任一发生必须重跑上述清单并在 `req_verify` 留证。

---

## 5. 流程与状态设计

### 5.1 流程说明

**主流程（一局）**

1. `scripts/serve.ps1 -Port 8765 -Seed 20261214 -Preset majsoul -Players human,random,random,random` → `rimj.main` 解析参数 → 启动（或复用）`engine-bridge` 子进程 → 打印 `[env] link target = gnu` / `[engine] riichi-mahjong 0.1.0` / `[session] seed=… preset=majsoul` / `[server] listening on http://127.0.0.1:8765` / `[records] D:\majiang\data\records\20261214\`（与澄清件 §6.3 输出逐行对应）。
2. 会话层请求桥接 `new(seed, preset, seats)` → 桥接建引擎 → 返回 `AwaitWall{window_id}`。
3. 会话层按 `wall_from_seed(seed, mode)` 生成牌山 → `submit Wall` → 返回首个 `Choose{pending}`（首发配牌 + 第 1 巡摸牌）；**每一步之后由桥接的 `invariants.rs` 执行 I1~I6 全量校验**，并把结果放进回执 `invariant{}`；`invariant.failed != null` 时该步不落地。
4. 浏览器建连 → 服务层下发首帧 `view`（`PlayerViewV1` 22 字段）+ `options`（`UIModel.legal_actions`）。
5. 真人提交 → `rimj.server` 校验（令牌、窗口号、类型）→ `rimj.session` 提交桥接 → 桥接 `submit Choose` → 回执 `{status, invariant, changes, next, views}` → 会话层先判 `invariant`（见 §5.2.1 守卫顺序），再广播 `event`、给相关座位下发新 `view`/`options`。
6. 窗口推进直至 `Finished` / 局末 → 写结算 → 判定连庄/进庄/终局 → 下一局或终局。

**历史局打开流程（REQ-703）**：浏览器 `GET /replay/list` 取历史清单 → 选择 seed → `GET /replay/<seed>` 取该局只读数据 → 前端进入复盘（游标机见 §5.2.3）；seed 不存在或记录不完整时返回 `REPLAY_NOT_FOUND`，界面提示"该局记录不存在或不完整"。

**窗口推进五条硬规则（W1~W5，R16 风险的根治点）**

- **W1（AwaitWall）**：`AwaitWall` 只能以 `Wall` 回应；回执必须为 `Accepted`，否则视为实现缺陷（记录错误码并终止该局，不静默重试）。
- **W2（Choose / pending 遍历）**：对回执 `next.pending` 中每个 `true` 座位依次取 `options` 并提交；**每次提交后 pending 一律以新回执的 `next` 重算，绝不缓存**。
- **W3（Locked）**：`Locked` = "本座位回答已锁定、窗口尚未结算"（`flow.rs:159-173`：`lock_response` 成功后 `can_close_early` 为假）。此时**立即跳出座位循环、回到外层 `next()`**（等价于 `engine_stress.rs:96-97` 的 `Locked => break`），由新的 `next()` 决定：
  - 同一 `window_id` 仍是 `Choose` → 窗口未结算，继续对剩余 pending 座位征求；
  - `window_id` 变化 / 变成 `AwaitWall` / `Finished` → 窗口已结算，原 pending 集合作废；
  - **禁止**对同一 `window_id` 再次提交（`flow.rs:115-117` 会判 `WrongWindow`，对外表现为 `STALE_WINDOW`）；**禁止**对已锁定座位重复提交（`RejectReason::AlreadyLocked`）。
- **W4（Rejected 降级）**：记录错误码 → 重试一次 → 再失败取 `options[0]`；全过程不得推进状态（前后指纹一致）。
- **W5（超时）**：真人 300s（到 270s 先提示），机器 3s；超时提交 `Discard(drawn)` 或 `Pass`（取当前 options 中的合法项），会话不中断。

> 未处理 `Locked` 的历史后果是 500 局失败 246 局（澄清件 §1 痛点 1）；W3 是本设计对该风险的结构化对策，由 TP-010/TP-011 守住。

**异常流程（与澄清件 §6.4 一一对应）**

- **非法动作**：引擎回 `Rejected(IllegalChoice)` → 走 W4 → 下行 `error{code:ILLEGAL_ACTION}`；局面不变；允许一次重试。
- **过期窗口号**：服务层比对当前 `window` 后拒绝 → 下行 `error{code:STALE_WINDOW}`；界面提示"操作已过期，已刷新"；局面不变。
- **超时**：`rimj.session.timers` 触发 W5 → 收到 `event` 与提示，对局继续，不卡死。
- **真人断线**：进入 `Paused`（仅停止向该连接下发，**不另设断线计时器**）；真人座位仍按 REQ-205 的 300s 决策计时（270s 先提示），到点按 W5 自动摸切；**300s 未到期前重连即恢复**，超窗后重连只重发当前视图、旧窗口动作被拒（`STALE_WINDOW`）；**不引入座位接管**（ESC-002）。
- **上帝视角后提交**：会话层 `seat_locked_by_godmode` 锁 → `error{code:GOD_MODE_SEATED}`；座位区只读；本局不可切回。
- **回放跳转不一致**：`rimj.records.replay` 校验失败 → 界面显式告警并停在该步，**不得静默展示**。
- **回放目标不存在**：`GET /replay/<seed>` 记录缺失 → `404 + REPLAY_NOT_FOUND`，界面提示，不进入复盘。
- **畸形 WS 帧**：`ws_frame` 返回关闭码（1002/1007/1009）；本协议收到二进制负载回 1003 → 进程不退出，其他连接不受影响。
- **端口占用**：`rimj.server` 绑定失败 → 打印换端口提示，退出码非 0。
- **外部决策子进程异常**：`rimj.bots.external` 捕获退出 → 座位接管（`B5 TookOver`）→ 其他座位继续、主进程不退出、记录一条故障事件（**仅限外部子进程座位；真人座位不适用**）。
- **桥接进程异常退出**：`rimj.bridge` 读到 EOF/心跳超时 → 会话转 `Failed`，打印"桥接异常退出，请人工重启服务"（**不做自动重启**，澄清件 §10.1 ANG-05）；人工重启后按快照恢复（`Recovering`）。
- **记录写失败**：`rimj.records.writer` 在提交边界 flush 失败 → **立即中止该局**（转 `Failed`）、打印错误上下文、非 0 退出；**不提供"对局继续但记录不完整"的降级**（REQ-901 为 P0，澄清件未授权记录可丢）。
- **不变量校验失败**：桥接回执 `invariant.failed = Ix` → 该步不提交、会话转 `Failed`、保存现场（`seed`/`window`/`seat`/失败项）用于定位；**不得跳过校验继续推进**，也不得用 Python 侧再校验结果覆盖或放行 `failed`（放行裁决权只属于桥接）。

### 5.2 状态转移

#### 5.2.1 状态机一：对局会话生命周期（MOD-03）

> **`Committing*` 的守卫判定顺序（固定，不得乱序，F-026）**：①看回执 `status`（`accepted` / `locked` / `rejected{reason}`）→ ②看当步 `invariant.failed` 是否为 `null`（该字段**只由 `engine-bridge/src/invariants.rs` 产出**）→ ③再做 `next.kind` 分派。若②非 `null`，立即转 `Failed`，**不进入** ③ 的任何分支，也不重试、不降级、不写结算。下表 `Committing*` 各行守卫中的"当步校验通过"均指②为 `null`。

| 当前状态 | 事件 | 守卫 | 下一状态 | 动作 |
|---|---|---|---|---|
| `Idle` 未开局 | `launch` | 参数合法、端口可用、**无未完成快照** | `AwaitWall` | 建会话、发 seed、启动计时器、规则预设=majsoul |
| `Idle` | `launch` | 检测到未完成快照（`snapshot.json` + 记录） | `Recovering` | 进入恢复流程（REQ-902 的"人工重启后恢复"入口） |
| `Idle` | `launch` | 参数非法/端口占用 | `Failed` | 打印原因，退出码非 0 |
| `Idle` | `open_replay(seed)` | seed 存在且记录完整（`meta+events+settlement`） | `Replay` | 只读打开历史局（REQ-703） |
| `Idle` | `open_replay(seed)` | 记录缺失/不完整 | `Idle` | 回 `REPLAY_NOT_FOUND`，不进入复盘 |
| `Idle` | `peer_disconnected` | 无活动会话（无座位待答） | `Idle` | 仅记录连接状态，不进入 `Paused` |
| `Recovering` 快照恢复 | `restore_ok` | 快照字段校验通过（`validate_snapshot_fields`）且指纹可复算 | `Choose{pending}` 或 `AwaitWall` | 按快照内 `next` 落位；记录 `[session] recovered seq=… fingerprint=…` |
| `Recovering` | `restore_failed` | 校验失败或快照与记录不一致 | `Failed` | 放弃快照，打印差异并提示人工处理 |
| `AwaitWall` 等待送牌山 | `bridge.next == AwaitWall` | window 号匹配 | `CommittingWall` | 生成 `wall_from_seed`，记录 `round_started` |
| `AwaitWall` | `peer_disconnected` | 真人在 `AwaitWall` 无待答 | `AwaitWall` | 仅标记连接断开；牌山由会话层生成，不阻塞推进 |
| `AwaitWall` | `god_mode_on` | 会话进行中 + 用户显式确认 | `AwaitWall`（godmode） | 让座（不可逆）、写留痕；界面座位区只读 |
| `CommittingWall` | `submit_result(Accepted)` | ①status=accepted ②`invariant.failed == null` ③`next.kind == Choose` | `Choose{pending}` | 依 `next.pending` 建待答队列，启动座位计时器 |
| `CommittingWall` | `submit_result(Accepted)` | ①status=accepted ②`invariant.failed != null` | `Failed` | 保存失败项（Ix）与现场，终止该局（不进入③） |
| `CommittingWall` | `submit_result(其他)` | ①status ≠ accepted | `Failed` | W1 视为实现缺陷，终止该局并留证 |
| `Choose{pending}` 等待座位选择 | `decision(seat, choice)` | seat∈pending 且非 god-mode 且令牌有效且窗口号匹配 | `Committing{seat}` | 冻结该座位输入、停该座位计时器 |
| `Choose{pending}` | `stale_window` | 提交窗口 ≠ 当前窗口 | `Choose{pending}` | 回 `STALE_WINDOW`，不下发 view，局面不变 |
| `Choose{pending}` | `illegal_token` | 令牌缺失/伪造/他人 | `Choose{pending}` | 回 `TOKEN_INVALID`，局面不变 |
| `Choose{pending}` | `godmode_submit` | 该座位已让座 | `Choose{pending}` | 回 `GOD_MODE_SEATED`，局面不变 |
| `Choose{pending}` | `timeout(seat)` | 真人到 270s | `Choose{pending}` | 下发提示事件（不提交） |
| `Choose{pending}` | `timeout(seat)` | 到硬阈值（真人 300s / 机器 3s） | `CommittingAuto` | 取 `Discard(drawn)` 或 `Pass` 自动提交 |
| `Choose{pending}` | `peer_disconnected` | 有断线座位待答 | `Paused` | 停止向该连接下发；**不新增断线计时器**；真人座位 300s 决策计时器照常运行（ESC-002） |
| `Committing{seat}` 提交在途 | `submit_result(Accepted)` | ①status=accepted ②`invariant.failed == null` ③`next.kind == Choose` 且 window 变化 | `Choose{pending'}` | **以回执重算 pending**；广播 `event`；给相关座位发 `view`/`options` |
| `Committing{seat}` | `submit_result(Accepted)` | ①status=accepted ②`invariant.failed == null` ③`next.kind == AwaitWall` | `RoundEnd` | 局末处理入口：写结算、清 pending |
| `Committing{seat}` | `submit_result(Accepted)` | ①status=accepted ②`invariant.failed == null` ③`next.kind == Finished` | `Finished` | 写终局结算与顺位 |
| `Committing{seat}` | `submit_result(Locked)` | status=locked（`Locked` 属于已锁定未结算，不做校验判定） | `Locked` | **W3**：作废本次座位循环、保留 `receipt.next`、广播"该座位已锁定，等待他家/结算"、把锁定座位移出待答队列 |
| `Locked` 窗口结算等待 | `next_recheck` | `next.kind == Choose` 且 `window_id` 不变 | `Choose{pending''}` | 继续对剩余 pending 征求（不再询问已锁定座位） |
| `Locked` | `next_recheck` | `next.kind == Choose` 且 `window_id` 变化 | `Choose{pending'}` | 窗口已结算：作废旧待答队列，按新回执重建 |
| `Locked` | `next_recheck` | `next.kind == AwaitWall` | `RoundEnd` | 窗口结算完成，进入局末 |
| `Locked` | `next_recheck` | `next.kind == Finished` | `Finished` | 窗口结算完成，进入终局 |
| `Committing{seat}` | `submit_result(Rejected)` | ①status=rejected ②重试计数 = 0 | `Committing{seat}` | W4：记录错误码，同座位重试一次 |
| `Committing{seat}` | `submit_result(Rejected)` | ①status=rejected ②重试计数 = 1 | `CommittingFallback` | W4：取 `options[0]` 提交；仍失败则 `Failed` |
| `Committing*` | `invariant_violated` | ②`invariant.failed != null`（I1~I6 任一失败） | `Failed` | 该步不提交、保存失败项与现场、终止该局（每步全量校验，不降频；放行裁决只认桥接值） |
| `Paused` 连接暂停 | `reconnect(token)` | 令牌有效、座位一致、且该座位 300s 决策窗口**未到期** | `Choose{pending}` | 重发当前 `view`+`options`+锁定态；计时器按已耗时继续扣减（不重置） |
| `Paused` | `reconnect_late(token)` | 令牌有效、座位一致、但 300s 已到期且已按 W5 自动摸切 | `Choose{pending'}` | 仅重发当前视图；旧窗口动作一律拒（`STALE_WINDOW`）；**不引入座位接管** |
| `Paused` | `timeout(seat)` | 该座位 300s 决策计时到点（断线与否同一口径） | `CommittingAuto` | 按 W5 自动摸切，对局继续（无独立断线阈值，ESC-002） |
| `Paused` | `bridge_failed` | 桥接不可用 | `Failed` | 打印"请人工重启服务"，不自动重启 |
| `Paused` | `session_abort` | 人工停止 | `Failed` | 终止该局并保留现场记录 |
| `Choose{pending}` | `god_mode_on` | 进行中 + 用户显式确认 | `Choose{pending}`（godmode） | 标记 `godmode=on`；该座位让座且**本局不可逆**；写留痕（REQ-903） |
| `Choose{pending}` | `round_end` | `next.phase == End` | `RoundEnd` | 写 `settlement.json`、flush 记录、算连庄/进庄 |
| `RoundEnd` 局间结算 | `next_round` | 未到终局条件 | `AwaitWall` | 新一局（牌山 seed 派生）、保留供托/本场 |
| `RoundEnd` | `game_finished` | 到终局条件 | `Finished` | 写终局结算与顺位、冻结会话 |
| `Finished` 终局 | `open_replay(seed)` | 记录完整 | `Replay` | 进入只读复盘 |
| `Finished` | `peer_disconnected` | 只读态 | `Finished` | 仅标记连接状态，不暂停 |
| `Replay` 复盘只读 | `seek(n)` | `0 ≤ n ≤ N` | `Replay` | 见 §5.2.3 游标机 |
| `Replay` | `open_replay(other)` | 另一局记录完整 | `Replay` | 切换目标局并重置游标 |
| `Replay` | `peer_disconnected` | 只读态 | `Replay` | 仅标记连接状态；重连后重发当前步视图 |
| `Replay` | `close_replay` | — | `Finished` | 释放复盘游标 |
| `AwaitWall` / `Choose{pending}` / `Committing{seat}` / `RoundEnd` | `bridge_failed` | 桥接 EOF 或心跳超时（2s） | `Failed` | 打印"桥接异常退出，请人工重启服务"；**不做自动重启/自愈** |
| `Choose{pending}` / `Committing{seat}` / `RoundEnd` | `record_write_failed` | 提交边界 flush 失败 | `Failed` | 立刻中止该局、打印错误上下文、非 0 退出；**不得降级为"可玩但不可复盘"** |
| `Failed` 失败终止 | `—`（终态） | — | — | 打印上下文（window/seat/reason/失败校验项）、保留现场记录；由人排查后重新启动 |

#### 5.2.2 状态机二：观战模式（MOD-04/MOD-05，对应 REQ-701/702）

> 本节"进行中"的统一定义：**会话阶段 ∈ {`AwaitWall`, `Choose{pending}`} 且未 `Finished`**（即 §5.2.1 中的这两个状态）。`Idle`/`RoundEnd`/`Finished`/`Replay`/`Failed` 不满足"进行中"守卫，因此 `open_follow`/`open_god` 在这些状态下不可达。

| 当前状态 | 事件 | 守卫 | 下一状态 | 动作 |
|---|---|---|---|---|
| `M0` 未开观战 | `open_follow(seat)` | 进行中（阶段 ∈ {`AwaitWall`,`Choose`}） | `M1 Follow{seat}` | 订阅该座位视图；机器座位手牌用遮蔽占位 |
| `M0` | `open_god` | 进行中（同上）+ 确认弹窗确认 | `M2 God` | 让座（不可逆）、写留痕、改订阅全知视图 |
| `M1 Follow{seat}` | `switch_mode(god)` | 进行中 + 用户确认 | `M2 God` | 同上；**该会话失去座位提交能力** |
| `M1 Follow{seat}` | `switch_mode(follow, other)` | 进行中 | `M1 Follow{other}` | 重订阅；横幅座位号更新 |
| `M1 Follow{seat}` | `round_end` | 局/场结束 | `M3 Replay{step=N}` | 切换为复盘全可见视图 |
| `M2 God` | `switch_mode(follow)` | — | `M2 God` | **拒绝**：提示"上帝视角不可逆"，横幅不变 |
| `M2 God` | `submit(seat)` | — | `M2 God` | 回 `GOD_MODE_SEATED`，局面不变（U3） |
| `M2 God` | `game_finished` | — | `M3 Replay{step=N}` | 进入复盘 |
| `M3 Replay{step}` | `seek(n)` | `0 ≤ n ≤ N` | `M3 Replay{n}` | 见 §5.2.3 游标机 |
| `M3 Replay{step}` | `switch_mode(follow)` | 对局已结束 | `M3 Replay{step}` | **拒绝**：提示"复盘仅对已结束对局" |

> 三模式与横幅：任何转移完成后，横幅文案 = `{模式名} · 跟随座位 {seat|—}`，并保证三个切换入口的可用态（跟随可切、上帝仅在 `M0/M1` 且进行中可切、复盘在结束时可用）。

#### 5.2.3 状态机三：复盘游标（MOD-07，对应 REQ-703/704）

> `seed` 来源：`GET /replay/list` 返回的清单项，或 `GET /replay/<seed>` 路径参数；两种来源都先经"记录完整性"守卫（`meta+events+settlement` 三件齐全），不通过则回 `REPLAY_NOT_FOUND` 且不进入 `R1`。

| 当前状态 | 事件 | 守卫 | 下一状态 | 动作 |
|---|---|---|---|---|
| `R0 Idle` | `load(seed)` | seed 存在且 `meta/events/settlement` 三件齐全 | `R1 Loaded{N}` | 读 `events.jsonl` 建步索引，`N` = 步数 |
| `R0 Idle` | `load(seed)` | seed 不存在或记录不完整 | `R0 Idle` | 回 `REPLAY_NOT_FOUND`，界面提示，不渲染任何局面 |
| `R1 Loaded{N}` | `seek(n)` | `0 ≤ n ≤ N` | `R2 Seeking{n}` | 触发"第 n 步重放" |
| `R2 Seeking{n}` | `replay_matches` | 逐字段（手牌/牌河/副露/点数/宝牌）一致 | `R3 InSync{n}` | 渲染该步视图；时间轴 `[n/N]` 更新 |
| `R2 Seeking{n}` | `replay_mismatch` | 任一字段不一致 | `R4 Mismatch{n}` | **显式告警**并停在该步；禁用 ▶/▶▶（禁止静默展示） |
| `R3 InSync{n}` | `step(±1)/first/last` | 目标在 `[0,N]` | `R2 Seeking{n'}` | 边界处按钮禁用（`n=0` 禁 ◀◀/◀，`n=N` 禁 ▶/▶▶） |
| `R4 Mismatch{n}` | `acknowledge` | 用户确认 | `R1 Loaded{N}` | 清除告警，回到安全位置 |

#### 5.2.4 状态机四：机器座位（MOD-06，对应 REQ-205/501/502/503）

| 当前状态 | 事件 | 守卫 | 下一状态 | 动作 |
|---|---|---|---|---|
| `B0 Stopped` | `spawn` | 策略=random/heuristic/external | `B1 Starting` | 建实例或子进程 |
| `B1 Starting` | `ready` | 握手/首行正常 | `B2 Ready` | 打印座位就绪日志 |
| `B1 Starting` | `spawn_failed` | — | `B5 TookOver` | 降级为启发式接管，记录故障事件 |
| `B2 Ready` | `prompt(window, options)` | 该座位在 pending | `B3 Waiting` | 下发 options，启动 3s 计时器 |
| `B3 Waiting` | `reply(choice)` | choice ∈ options | `B2 Ready` | 提交给会话层 |
| `B3 Waiting` | `reply(choice)` | choice ∉ options | `B3 Waiting` | 按 W4 降级（记录错误码） |
| `B3 Waiting` | `timer_fire` | 超过 3s | `B4 TimedOut` | W5：取 `Discard(drawn)`/`Pass` 提交 |
| `B4 TimedOut` | `submitted` | — | `B2 Ready` | 记录一次超时事件（可观测） |
| `B3 Waiting` | `child_exit` | 外部策略崩溃/EOF | `B5 TookOver` | 该座位由启发式接管，其他座位不中断，主进程不退出 |
| `B5 TookOver` | `round_end` | 外部策略允许重试 | `B1 Starting` | 本局结束再拉起一次（不打断当前局） |

#### 5.2.5 有状态组件覆盖说明

有状态组件共四类，已全部由上表覆盖：会话生命周期（§5.2.1，含 `Idle`/`Recovering`/`AwaitWall`/`Committing*`/`Choose`/`Locked`/`Paused`/`RoundEnd`/`Finished`/`Replay`/`Failed`，其中 `Failed` 为终态且每个非终态都有出口——含 `Paused` 的五条出口：`reconnect`/`reconnect_late`/`timeout`/`bridge_failed`/`session_abort`）、观战模式（§5.2.2）、复盘游标（§5.2.3）、机器座位（§5.2.4）。`rimj.contracts`（纯常量与白名单校验）与 `rimj.invariants`（纯函数断言）**无状态可转移**，理由：只做字段白名单校验与不变量断言，不持有跨事件状态。

### 5.3 接口契约（设计级，非代码）

- **HTTP 路由**：`GET /`（静态界面）、`GET /<静态资源>`、`GET /healthz`（返回 `{engine_ready, seat, commit_seq}`）、**`GET /replay/list`**（历史对局清单 `[{seed, started_at, preset, steps, has_godmode}]`，供复盘选择）、**`GET /replay/<seed>`**（该局 `meta`+`events`+`settlement` 只读数据，供时间轴与跳转）、**`GET /replay/<seed>?step=n`**（可选：服务端直接返回第 n 步视图，供 U4 校验）。`/replay/*` 只读，不接受写操作；未知/不完整 seed → `404 + error{code:REPLAY_NOT_FOUND}`。
- **桥接请求（Python→Rust）**：`type ∈ {new, wall, submit_action, submit_response, view, god_view, snapshot, restore, fingerprint, ping}`；关键字段：`window_id`、`seat`、`choice`（动作或应答）、`view_kind`、`schema_version`。
- **桥接响应（Rust→Python）**：`type ∈ {step, view, god_view, snapshot, fingerprint, error}`；关键字段：`status ∈ {accepted, locked, rejected{reason}}`、**`invariant{source:"engine-bridge", seq, checked:["I1".."I6"], failed:null|"I1".."I6", us:{I1:µs,…,I6:µs}}`**、`next{kind, window_id, pending}`、`changes[]`、`records[]`、`views{seat: …}`。
- **`invariant{}` 的产出方唯一（F-026 建立，F-027 收窄为职责级）**：`invariant{}` **只由 `engine-bridge/src/invariants.rs` 产出**（`source` 字段恒为 `"engine-bridge"`，`seq` 单调递增 = 状态迁移序号）。**Python 侧的职责级边界**：只允许①读取该字段做计数核对（`seq`/行数 == 迁移次数）②日志转发 ③在 `rimj/session` 的中止决策里读取 `failed`；**不得产出/覆盖/放行 `invariant{}`**（不得对其字段赋值、不得把自算结论写回、不得因自算通过而跳过桥接给出的 `failed`），**不得用任何自算结果替代 `failed` 的裁决**，也不得把 `invariant{}` 当作 `PlayerViewV1` 的一部分下发给浏览器。**同时明确允许**：`rimj/invariants/recheck.py` 按 REQ-803 用公开投影聚合量做 I1~I5 交叉校验（I3 为可见牌计数版），结果只进日志（`[recheck] mode=visible`），不写回、不影响中止。两条断言由 `tests/isolation/test_invariant_single_source.py`（职责级）与 TP-056 共同守住（§3.2 第 4 条）。
- **客户端下行（服务→浏览器）**：`type ∈ {view, event, options, error, end}`；与澄清件 §6.3 示例逐字段一致；`view` 使用下述 22 字段白名单；**不含 `invariant{}`**（内部诊断面，不下发）。
- **客户端上行（浏览器→服务）**：`type ∈ {choose, reconnect}`；`{type, window, seat_token, action}`，`reconnect` 带 `seat_token`。
- **错误码**：`ILLEGAL_ACTION`、`STALE_WINDOW`、`TOKEN_INVALID`、`GOD_MODE_SEATED`（以上四个与澄清件 §6.4 命名一致）、`REPLAY_MISMATCH`、`REPLAY_NOT_FOUND`、`BRIDGE_UNAVAILABLE`、`RECORD_WRITE_FAILED`（终止性：会话转 `Failed`）、`INVARIANT_VIOLATED`（终止性：某步 I1~I6 失败，来自 `invariant.failed`）、`PORT_IN_USE`、`PROTOCOL_ERROR`。**不设记录降级态**：记录不可丢，无降级分支。
- **`PlayerViewV1` 字段白名单（冻结，22 个，与 REQ-301 逐名一致）**：`schema_version`、`seat`、`round_wind`、`seat_wind`、`round_no`、`honba`、`kyotaku`、`scores`、`wall_remaining`、`hand`、`drawn`、`melds`、`furiten`、`riichi`、`discards`、`melds_public`、`riichi_flags`、`ippatsu_flags`、`dora_indicators`、`turn`、`phase`、`legal`；新增/删除字段必须评审（数量以本清单为准，正文所有"22"均指此清单）。

---

## 6. 可靠性设计

### 6.1 故障模式与影响

| 故障模式 | 触发条件 | 影响 | 检测 | 缓解 | 恢复 |
|---|---|---|---|---|---|
| 桥接进程异常退出 | 引擎 panic / OOM / 被杀 | 该局中断（会话转 `Failed`） | `rimj.bridge` 读 EOF 或心跳超时（2s） | **不做自动重启/自愈**（澄清件 §10.1 ANG-05）；立即打印"桥接异常退出，请人工重启服务" | 进程退出 → **由人重启服务** → 启动时读快照恢复到最近一致窗口（REQ-902）；记录一次故障事件 |
| 半行/畸形 JSONL | 写出被截断、编码错误 | 该行无法解析 | 解析失败即捕获（不 panic） | 单行失败不污染后续；丢弃并记 `PROTOCOL_ERROR` | 连续 3 行失败 → 视为桥接不可用 → 转 `Failed` 并提示人工重启（不自动重启） |
| 引擎 `Rejected` | 非法动作、窗口号错、重复锁定 | 该次提交无效 | 回执 `status=rejected{reason}` | W4：一次重试 + 降级首个合法项 | 局面不变（前后指纹一致），流程继续 |
| 不变量校验失败（I1~I6 任一） | 引擎/桥接实现缺陷、越界注入 | 该步不推进；该局中断 | 回执 `invariant.failed`（由 `engine-bridge/src/invariants.rs` 产出） | 该步不提交、打印失败项与 `seed/window/seat` | 会话转 `Failed`；由人定位修复；**不得跳过校验继续推进**，也不得用 Python 再校验结果放行 |
| `Locked` 误当错误 | 未实现 W3 | 待答座位被跳过 → 卡死/失败（历史 246/500） | 单测 + 500 局回归 | W3 规则 + TP-010/011 | 修代码（唯一恢复手段），回归守住 |
| 真人断线/刷新 | 浏览器关闭/网络栈重置 | 该座位待答悬空 | WS 关闭事件 | 会话进入 `Paused`（停止下发，**不另设断线计时**）；真人 300s 决策计时继续（ESC-002） | 300s 内凭令牌重连即恢复（REQ-206，逐字段一致）；到点按 W5 自动摸切继续；超窗后重连仅重发当前视图、旧窗口动作被拒；**不引入座位接管** |
| 机器座位超时 | 决策慢/子进程卡 | 拖慢对局 | 3s 计时器 | W5 自动摸切 | 记超时事件；下一窗口正常 |
| 外部子进程崩溃 | 被 kill / 异常退出 | 该座位无决策方 | 读到 EOF | 启发式接管（`B5 TookOver`），主进程不退出 | 局末尝试重启一次；记录故障事件 |
| **记录写失败** | 磁盘满/权限/IO 错误 | **该局必须中止**（REQ-901 为 P0，记录不可丢） | 提交边界 flush 异常 | fail-fast：不提供"可玩但不可复盘"的降级；先 flush 记录再写结算，flush 失败即 `RECORD_WRITE_FAILED` | 会话转 `Failed`、打印错误上下文、非 0 退出；人工排查磁盘后重启（按快照恢复，REQ-902） |
| 快照与记录不一致 | 写到一半 / 快照被手改 | 恢复后状态错 | 恢复时比对 `commit_seq` 与指纹（`validate_snapshot_fields` + 指纹复算） | 快照原子替换（临时文件 + rename）+ `commit_seq` 单调 | `Recovering.restore_failed` → 转 `Failed`，提示人工处理（不从错误快照继续） |
| 端口占用 | 端口已在用 | 无法启动 | `bind` 异常 | 立即失败 | 提示换端口，非 0 退出 |
| WS 畸形帧 / 二进制负载 | 无掩码/超 1MB/非法 opcode/opcode 0x2 | 该连接异常 | 帧层校验 | 1002/1007/1009；本协议二进制负载回 1003 | 进程与其它连接不受影响 |
| 复盘数据被污染 | 人为改动 `events.jsonl` | 复盘视图错误 | 跳转时逐字段比对 | 显式告警并停住，禁止继续前进 | 回到安全步；修记录后重开 |
| 复盘目标不存在 | seed 错/记录被删 | 无法进入复盘 | `GET /replay/<seed>` 记录检查 | 回 `REPLAY_NOT_FOUND` | 界面提示并返回清单页 |
| 观战者跟随泄漏 | 投影实现错误 | 公平性破坏（最高危） | V1~V5/U1~U2 断言 | 投影只在 Rust 侧由 `for_seat` 产出 + 22 字段白名单 | 断言失败即构建失败，禁止进入验收 |
| 上帝视角后仍可提交 | 权限未收口 | 作弊可能 | U3 断言 + 留痕审计 | 会话层 seat 级 `godmode` 锁 | 断言/评审双守；记录留痕可回溯 |

### 6.2 重试/超时/幂等/降级/一致性

- **重试**：仅两处允许，且均有次数上限——①非法动作重试 1 次（W4）；②外部子进程局末重启 1 次。**桥接进程不做自动重启**；**不变量校验失败不重试、不降级、不复算**；其余路径一律不自动重试（避免掩盖缺陷）。
- **超时（数值表）**：真人决策 **300s**（提前 270s 提示；**断线不另设计时，与这 300s 同一口径**）；机器决策 3s；桥接单次往返 2s（超时即判桥接不可用）；子进程回复 3s；快照恢复 5s；观战跳转重放 1s。全部超时都走"降级动作 + 记录事件"，不抛出未捕获异常。
- **幂等**：以 `(window_id, seat)` 为幂等键；同一键重复提交只生效一次，第二次直接回 `STALE_WINDOW`（不触碰引擎）。视图中转按 `commit_seq` 单调递增，客户端重复渲染同一 `commit_seq` 不改变状态。
- **降级**：外部策略崩溃 → 启发式接管；真人超时 → 自动摸切（唯一入口是 300s 决策计时）；桥接不可用 → `Failed` + 提示人工重启（不静默丢弃输入）；提示（向听/待牌）可一键关闭且不影响 legal_actions。**记录写失败与不变量校验失败都不在降级之列**：直接中止。
- **一致性**：单步提交是唯一一致性边界——失败不推进（指纹不变）；窗口未结算（`Locked`）不视为推进，`Locked` 不做校验判定；**每步提交前必须由 `engine-bridge` 通过 I1~I6 全量校验**（`invariant.failed == null`），未通过则该步不落地；局末/终局结算以引擎结果为准，落盘前先 `flush` 记录再写结算，保证"记录不落后于结算"，`flush` 失败即中止。`commit_seq` + SHA-256 指纹作为可复算的强校验点（引擎 `record::fingerprint`）。
- **恢复一致性约束**：恢复只允许在"已 flush 的提交边界"上发生，因此**永不产生半更新状态**（REQ-902 的可判定口径）；恢复由**人工重启**触发，不做自动自愈。

### 6.3 安全与可观测性

- **输入校验（按信任边界分层）**：WS 帧层（长度/掩码/opcode/UTF-8）→ 契约层（`type` 白名单、字段类型、`schema_version`）→ 授权层（座位令牌、窗口号、god-mode 锁）→ 引擎层（合法性由 `Rejected` 兜底）。
- **权限**：真人仅能提交自己座位；令牌与座位一一绑定且开局下发；上帝视角 = 让座且不可逆（会话级锁，非 UI 隐藏）。
- **敏感数据**：无账号、无密码、无 IP/昵称持久化（REQ-904）；日志只写 `seed/seat/window/action/status/耗时`；记录白名单扫描在验收前执行。
- **日志与错误上下文**：阶段标记 `[env][engine][session][server][records][replay][invariant][recheck]`；每条错误带 `code + window_id + seat + seed`；不变量失败额外带失败项编号（I1~I6）与当步序号；结构化 JSONL 日志便于检索；**不打印手牌与牌山**（避免日志本身成为泄漏源）。
- **可观测性**：`meta.json` 记录引擎版本、预设、seed、`schema_version`、commit 序号、指纹；压测脚本输出局数/均值/P50/P95/失败数与 I1~I6 逐项耗时（由 `invariants.rs` 计量）；浏览器自检页输出 JSON 结果（用于 UI 级判定）。

---

## 7. DFX 设计

### 7.1 可靠性/可用性

- **故障隔离**：进程级 + 座位级两级——引擎在独立桥接进程（崩溃不带走服务层的静态资源与已落盘记录）；外部决策方在独立子进程（崩溃不带走对局）；观战/复盘连接异常不影响对局连接。
- **恢复**：快照（`GameState` + `commit_seq` + 指纹）在提交边界原子替换；**进程被强制结束后由人重新启动**，启动时 `Recovering` 按快照恢复到最近一致窗口（REQ-902）。
- **不自愈**：不实现崩溃自动重启/自动重连（澄清件 §10.1 ANG-05）；故障后统一由人工重启并读快照恢复。
- **可用性口径**：单机单用户，不做高可用/集群（澄清件 ANG-09 明确不承诺）；目标是"人工重启后能继续玩"，不是 7×24。

### 7.2 性能/容量

**三档门槛的设计责任划分**：引擎层（Rust 进程内，不经桥接）→ 桥接/会话层（含桥接开销）→ 链路（含 WS）。

**栈 B 的桥接开销如何在设计上被约束到 P95 <50ms（逐条硬约束 + 预算）**

预算推导：引擎实测 0.9ms/局（`verify/README.md:130`，500 局 896µs/局；**该基线未包含每步 I1~I6 全量校验，按 ESC-001 恢复全量校验后需重新实测，见 §1.5**）；会话层门槛 50ms/局 → 留给桥接与调度约 49ms/局；一局约 100~150 次提交往返 → 单次往返预算 ≈ 330~490µs，设计目标 ≤150µs。据此定 9 条硬约束：

1. **一个会话一个常驻子进程**，生命期 = 会话生命期；**禁止每次决策重启子进程**（Windows 进程创建 10~50ms，一次就击穿预算）。
2. **单行 JSON 往返**：无缩进、短键、牌用 `"3p"` 两字符；单行 ≤4KB；禁止把整局数组一次性写出。
3. **热路径不全量序列化**：提交响应只带 `changes`（增量）+ 目标座位 `views`；**禁止**每步序列化 `GameState`。
4. **视图按需**：只有"真人座位 + 显式开启的观战者"需要 `view`；3 个机器座位只消费 `options`（动作列表），不生成视图（省 3 次投影/步）。
5. **一次往返办完**：`submit` 响应同时携带 `status/invariant/changes/views`，不引入"先提交再单独取视图"的第二次往返。
6. **投影用增量**：常驻 `EventTracker` 逐事件 `apply_mjai_event`（O(1)）；全量 `project_state` 只用于重连与复盘跳转（低频）。
7. **落盘不进热路径**：记录与快照入队由后台线程写；提交路径只入队，flush 发生在提交边界（局末/结算前），不逐条 `fsync`。
8. **每步 I1~I6 全量校验（REQ-105 字面，ESC-001 裁决）**：**每次状态迁移后由 `engine-bridge/src/invariants.rs` 执行 I1 点数守恒、I2 牌数 136、I3 每种牌 ≤4、I4 手牌张数、I5 副露结构、I6 非法状态组合**六项**全部**校验；**不降频、不抽样、不分级**——本设计不存在任何分级划分与抽样参数，且**REQ-105 的每步六项判定只有这一处实现**（桥接与万局压测共用；Python 侧按 REQ-803 另做 I1~I5 交叉校验，信息面不同、不写回、不放行）。校验执行必须可观察（TP-005 断言"每步校验执行次数 == 状态迁移次数"，防"接线缺漏也算 0 失败"）。**该形态可能使单局超过 Q-006 的 2ms 门槛**：若实测超支，须按 §1.5 带实测数据（局数、均值、P95、I1~I6 逐项耗时）提请需求提出人重新裁定 Q-006，**设计/开发阶段不得自行放宽**；如需修改 REQ-105 的频度文字，须走变更流程（`req_change`）。**本段即为此口径的显式登记：本设计遵循 REQ-105 字面（每步全量），不存在频度放宽；任何放宽须先经变更流程修改 REQ-105。**
9. **分层定位**：万局压测走 Rust 进程内直连（不经桥接），避免把桥接开销混入引擎门槛；但**不排除**每步全量校验开销（该校验由同一 `invariants.rs` 在进程内执行，必须计入引擎层计时口径）。

**容量边界**：单局记录 <1MB（≈100~300 行事件 × ~200B + 快照 ≈ 数十 KB）；`data/records/` 全量保留不清理（Q-012），万局量级约数百 MB，按 `<seed>/` 分目录无单文件膨胀；浏览器端同时只维护 1 个对局视图 + 1 个观战视图。

**若 P95 实测不达标**（降级顺序，前 4 项不改架构）：视图按需化 → `changes` 合并输出 → 快照间隔拉长 → 记录按批 flush → **最后手段：把窗口循环下移到桥接进程内**。该项会改变 Q-001 的分层分工，已登记为独立决策 **D-7**（仅在 P95 不达标时启用，启用需评审确认，不得自行实施）。注意：上述降级**只针对会话层 P95<50ms，不涉及减少 I1~I6 校验频度**。

### 7.3 安全/隐私

- **信任边界**：浏览器 ↔ 服务层（唯一不可信输入）；服务层 ↔ 桥接（本地管道，仍做长度/类型校验）；桥接 ↔ 引擎（同进程，视为可信）。
- **信息隔离可验证性（V1~V5 / U1~U6 的模块与断言映射）**：

| 用例 | 保证模块 | 机制 | 自动化断言 |
|---|---|---|---|
| V1 不含他家手牌 | MOD-01 `project.rs` | `EventTracker::for_seat` 把非观察者 `hand` 置 None（`tracker.rs:1403-1405`） | `tests/isolation/test_v1.py`（构造可区分牌，断言序列化中不含他家牌面） |
| V2 不含牌山/牌山顺序 | MOD-01 + MOD-08 | `EventTracker` 结构上不持有牌山；22 字段白名单无任何 `wall_*` 字段 | `test_v2.py`（白名单字段集双向相等 + 负向检索） |
| V3 不含他家听牌与振听 | MOD-01 + MOD-08 | 他家 `shanten/waits/is_tenpai` 返回 None（`tracker.rs:342-356`）；`furiten` 仅对可见手牌座位输出 | `test_v3.py`（构造他家听牌+振听局面，断言无泄漏键值） |
| V4 跟随视角遮蔽 | MOD-04 `spectator.py` | 用 `concealed_count` 占位，从不请求他家手牌 | `test_v4.py` + 浏览器自检 `selftest.html?case=U2` |
| V5 版本不符拒绝解析 | MOD-10 `app.js` | `parseView` 校验 `schema_version===1`，否则拒绝渲染并告警 | `selftest.html?case=V5`（服务端可下发故意升版本的探针帧） |
| U1 下发数据不含牌山/他家手牌 | MOD-05 | 下发帧只由 `contracts` 22 字段白名单组装 | `test_u1.py`（录一局全部下行帧做字段白名单扫描） |
| U2 跟随遮蔽 | MOD-04 | 同 V4 | 同 V4（TP-049） |
| U3 上帝视角不可提交 | MOD-03 | 会话级 `seat_locked_by_godmode` 锁 | `test_u3.py`（TP-050） |
| U4 复盘跳转一致 | MOD-07 | 跳转后与确定性重放逐字段比对 | `test_u4.py`（首/中/末三点，TP-051） |
| U5 非法动作局面不变 | MOD-03/05 | 拒绝且不推进 + 回发当前 options | `test_u5.py`（TP-044） |
| U6 界面不引用引擎内部 | MOD-10 + 分层断言 | `web/**` 标识符黑名单 + import 图断言 | `test_layering.py` / `test_web_refs.py`（TP-043） |

- **隐私**：记录与日志字段白名单（`seed, round, seat, tile, action, scores, timestamp, session_id`）；`session_id` 为随机不透明串，不派生自任何身份信息；`rimj.records.privacy` 提供扫描器，验收时对 `data/records/` 与日志执行，输出"可疑字段 0"。
- **传输**：仅监听 `127.0.0.1`，不做 TLS（澄清件 §4 明确）；绑定地址硬编码回环，禁止从配置改成 `0.0.0.0`（评审检查项）。

### 7.4 可维护性

- **模块边界**：§3.2 的 MOD 表 + 单向依赖 + 分层断言，使"越界"在构建级别红掉；REQ-105 的**每步六项判定**只有 `engine-bridge/src/invariants.rs` 一处实现（避免双实现漂移）；REQ-803 的会话层再校验是**另一用途的交叉校验**，不被当作放行依据。
- **契约版本化**：`schema_version` 必填、变更需评审；`contracts/view_schema.py` 是 22 字段白名单的唯一真相，前端字段常量由自检页交叉验证。
- **"引擎知识"单一职责**：所有引擎概念（`NextStep`/`SubmitStatus`/`RejectReason`/`Seat`/`Tile`）只出现在 `engine-bridge`，Python 侧用契约枚举表达，避免"半懂引擎"的散落判断。
- **错误码集中**：`contracts/errors.py` 一张表（含中文提示文案与"是否终止性"标记），新增错误码必须登记场景与 TP。
- **口径变更须走流程**：REQ 判据的任何收紧/放宽都不得由设计或开发单方决定（ESC-001/ESC-002 即为实例），只能在评审或变更流程内调整。

### 7.5 可测试性

- **确定性**：seed 决定牌山；`(seed, rules, actions)` 完全复现（REQ-103）；测试用固定牌山（`from_tile_sequence`）构造指定局面。
- **测试替身**：`tests/fakes/fake_bridge.py`（回放预录 JSONL 帧，含 `invariant{}` 字段）使会话/服务/界面层测试**不依赖 Rust 构建**；真实桥接只在集成测试里跑。
- **可观测状态**：`commit_seq` + 指纹 + `meta.json` + 每步 `invariant.seq/checked` 计数，让"当前状态"和"校验是否真跑"都可断言；浏览器自检页把 UI 级判定（九分区不重叠、快捷键、V5/U2）转成 JSON 结果。
- **独立性**：一致性用例集（REQ-804）可脱离服务端运行（`python -m tests.consistency --cases data/cases/`）。
- **预设联动而非硬编码**：凡依赖规则预设取值的断言（如三响仲裁）一律读预设后比较，预设变更时用例自动跟随（见 TP-012）。

### 7.6 可观测性

- 启动五行固定日志（与澄清件 §6.3 一致）；每局 `[session] round_start/round_end`；每次拒绝 `[session] rejected code=… window=… seat=…`；每次故障 `[fault] …`（座位接管、桥接异常退出、记录写失败）。
- **`[invariant]` 行的产出方唯一（F-026/F-027）**：每步 `[invariant] seq=… checked=I1..I6 result=ok|Ix us={…}` **由 `engine-bridge/src/invariants.rs` 写出**（桥接 stdout；万局压测写自身 stdout）；Python 侧**只转发/归档该行**（`rimj.telemetry` 原样落 `data/logs/`），不生成、不改写、不补写。TP-005 的"行数 == 迁移次数"即以此行为准。
- **`[recheck]` 行（REQ-803，独立用途）**：`rimj/invariants/recheck.py` 产出 `[recheck] seq=… mode=visible result=ok|Ix`，仅作交叉校验留痕与告警，**不参与中止决策**、不写回 `invariant{}`。
- **运行期自检**：`GET /healthz` 返回 `{engine_ready, seat, commit_seq, invariant_seq}`（后者直接取自桥接最近一次 `invariant.seq`，用于确认校验面在跑）；浏览器自检页结果可选回传写入 `data/records/<seed>/selftest.json` 作为验收证据。
- **可回溯**：每局目录自带 seed + preset + 引擎版本 + 指纹，使"这一局怎么来的"自包含（REQ-901/903）。

### 7.7 兼容性/可移植性

- **平台**：仅 Windows x86_64 + GNU 目标；`scripts/env.ps1` 固化 `CARGO_HOME/RUSTUP_HOME/TMP/TEMP/PATH` 与目标三元组；不提供 Linux/macOS 路径（澄清件 §4）。
- **依赖零扩张**：Rust 侧不新增 crates.io 依赖（C3）；Python 侧仅标准库，用静态 import 白名单断言守住（禁 fastapi/uvicorn/websockets/pydantic/anyio）。
- **Schema**：只支持 `PlayerViewV1`；版本不符拒绝解析；不做 V0 兼容、不做旧数据迁移（ANG-11）。
- **数据格式**：记录格式由 `record` 模块固定，本设计只增加目录布局与 `meta.json` 外层，不改内部行格式。

### 7.8 NFR/DFX 设计响应

| 指标（澄清件 §7 原文） | 设计措施 | 验证方式 |
|---|---|---|
| 性能/容量：三档压测门槛 | 引擎层进程内直连 + `--release`，**计时含每步 I1~I6 全量校验（同一 `invariants.rs`）**；会话层 §7.2 九条硬约束（常驻进程、单行 JSONL、视图按需、一次往返、增量投影、异步落盘）；链路层 WS 帧层分片拼接 + 单连接广播；若引擎层超 2ms 按 §1.5 提请重裁、不放宽 | 三档脚本分别输出局数/均值/P50/P95/失败数与 I1~I6 逐项耗时（TP-004 / TP-058 / TP-059）；TP-005 断言"每步校验次数 == 迁移次数" |
| 可用性/可靠性：失败回滚与超时降级 | 单步提交为唯一一致性边界；**每步 I1~I6 校验通过（`invariant.failed == null`）才落地**；W1~W5 降级路径；**人工重启**后按快照恢复到最近一致窗口 | 故障注入 + 超时用例自动化（TP-014/015/016/017/061/068）；TP-006 六项注入当步触发 |
| 可扩展性：后续扩展点 | **不适用（P3）**：三麻下期、多真人不在本期范围，本期**不预留**扩展点，且**不建**抽象层（避免过度设计） | 仅登记，无验证 |
| 安全：观测泄漏与会话校验 | 投影只在 Rust 侧用 `for_seat`；22 字段白名单；令牌/窗口号/god-mode 三把锁；分层 import 断言；`invariant{}` 不下发浏览器 | V1~V5 + U1~U6 自动化：TP-019~023、TP-033、TP-043~044、TP-049（U2）、TP-050、TP-051（U4）；伪造/重放/并发负面用例 |
| 隐私/数据保护：真人身份信息 | 记录/日志字段白名单；`session_id` 不透明；不采集 UA/IP/昵称 | `rimj.records.privacy` 扫描 `data/records/` 与日志（TP-063） |
| 合规：许可证合规 | 只用 vendor 引擎（MIT OR Apache-2.0）；不接 Mortal 权重（AGPL 0 个）；比对基准只在 `verify/`、不进交付运行时；生成 `docs/REQ-20261214-001/deps.md` 依赖清单 | 依赖清单审查 + 许可证文件核对 |
| 兼容性：对外 Schema | 只支持 `PlayerViewV1`（22 字段）；`schema_version` 白名单 + 客户端拒绝解析 + 未知 type 忽略 | TP-018（22 字段双向比对 + 不含 invariant）、TP-023 |
| 可维护性：契约版本化与依赖方向 | `contracts` 单一真相；分层断言；错误码集中；**REQ-105 每步判定单一实现 + `invariant{}` 产出方唯一（职责级）**；口径变更须走评审/变更流程（ESC-001/ESC-002 为实例） | 分层/白名单断言（TP-024、TP-043）+ `test_invariant_single_source.py`（职责级，纳入 TP-005 ④）+ 代码评审 |
| 可测试性：确定性与用例独立性 | seed 复现；固定牌山；假桥接替身（含 `invariant{}`）；一致性用例可独立运行；预设取值联动断言；**校验执行计数可观察** | 指纹比对脚本（TP-003）+ 独立运行命令（TP-057）+ TP-005/TP-012 |
| 可观测性：每局可复盘 | 每局 `meta/events/settlement/snapshot` 四件 + 指纹；阶段日志；`[invariant]` 每步记录（产出方 engine-bridge）；`/replay/list` 可枚举 | 目录覆盖率检查 + 抽查 5 局完整复盘（TP-060）+ 清单枚举（TP-065） |
| 易用性/可访问性：界面可用性 | 9 分区固定栅格（1280×800）；快捷键 `1~9/r/Enter/Space`；破坏性动作二次确认 | 浏览器自检页 + 人工走查（TP-042 / TP-044 / TP-046） |
| 可移植性/部署：运行环境收敛 | `env.ps1` 固化目标三元组与目录；零三方 Python 依赖；离线可构建 | 断网构建 + import 白名单断言（TP-001 附带断言） |
| 本地化/国际化：多语言 | **不适用（P3）**：仅中文界面、单人本地使用，无 i18n 需求；文案集中在 `contracts/errors.py` 与前端常量 | 仅登记，无验证 |
| 数据保留/备份：记录保留策略 | 全部保留、不自动清理；单局自包含可复盘；记录写失败即中止（不产生不可复盘的局） | 跑 N 局后核对目录数 = N；抽查自包含性；TP-068 |
| 成本/资源：记录体积与构建资源 | 单局 <1MB；`CARGO_TARGET_DIR` 外置到 `.build/`（避免 vendor 膨胀）；首次全量构建计时写入文档 | 目录体积统计 + 构建计时（写入 `docs/REQ-20261214-001/build-log.md`） |
| 运维/可操作性：启动与排障 | 端口占用非 0 退出并提示；五行启动日志 + 阶段标记；`/healthz` 带 `invariant_seq`；人工重启可续局（含 `[session] recovered` 标记） | 手工演练 + 日志抽查（TP-027 / TP-061） |

---

## 8. 功能测试点

> 判定口径：全部"可执行 + 可判定"，预期结果均为可观察事实（退出码/字段/计数/指纹/日志行）。UI 级判定通过 `web/selftest.html` 输出 JSON 结果，或人工走查（Q-011 允许）。
> 优先级口径：TP 的「优先级」= 其对应 FP 所映射 REQ 在澄清件 §2 的 P0/P1；**两档均为验收必过项**，仅影响整改顺序。

| ID | 对应FP | 优先级 | 前置条件 | 步骤 | 预期结果 |
|---|---|---|---|---|---|
| TP-001 | FP-001 | P0 | GNU 目标工具链就绪，`env.ps1` 已设 `CARGO_TARGET_DIR` | 执行 `cargo +stable-x86_64-pc-windows-gnu test --all-features` | 271 passed / 0 failed，退出码 0；`rimj` import 白名单断言通过 |
| TP-002 | FP-002 | P0 | 固定牌山 + `majsoul` 预设 | 跑 B01 四用例并与期望比对 | 荣和發=5番40符 子8000/亲12000；荣和2p=4番40符 子8000/亲12000；自摸發=6番30符 3000/6000；自摸2p=5番30符 2000/4000 |
| TP-003 | FP-003 | P0 | 同 `(seed, rules, actions)` 可重放 | 重放 100 次，逐次算末状态 SHA-256 | 100 个指纹完全相同，0 次不一致 |
| TP-004 | FP-004 | P0 | release 构建完成；**每步 I1~I6 全量校验开启**，且校验由 `engine-bridge/src/invariants.rs` 执行（与桥接同一实现，ESC-001） | 跑 `engine-bridge/examples/wanju_stress.rs` 10000 局（与 TP-005 同一运行） | 失败 0 局；**含每步全量校验**的单局均值 <2ms；输出局数/均值/P50/P95 与 I1~I6 逐项耗时；若均值超 2ms，按 §1.5 带实测数据提请重裁，**不在设计阶段放宽**。证据对象 = `examples/wanju_stress.rs` + `src/invariants.rs` |
| TP-005 | FP-005 | P1 | 同上（同一运行） | 在同一次万局运行内统计两个独立计数器：`状态迁移次数` 与 `invariant.seq` 最大值（每次迁移应恰好 +1），并核对 `[invariant]` 日志行数 | ①**每步校验执行次数 == 状态迁移次数**（`invariant.seq` 逐局连续且累计相等；任一不等即失败，防"校验接线缺漏但 0 失败"）；②I1~I6 断言 0 次失败；③`[invariant]` 行数 == 迁移次数；④`test_invariant_single_source.py` 按**职责级**判定通过（`rimj/**` 不产出/不覆盖/不放行 `invariant{}`、不判断 `failed`、不参与中止决策） |
| TP-006 | FP-005 | P1 | 构造 I1~I6 六类越界注入源（注入方式见下表） | 对六项各注入至少一例，观察断言触发时机 | 六项**各自**在**当步**即触发断言失败（不是局末才发现）：注入后该步 `invariant.failed=Ix`（该字段只由 `engine-bridge` 产出）、会话转 `Failed`、错误被捕获不崩溃；六项全部有命中记录 |
| TP-007 | FP-006 | P0 | 同一 seed | 两次生成牌山逐元素比对 | 完全相同（136 元素逐一相同） |
| TP-008 | FP-006 | P0 | 一段固定 136 元素序列 | `from_tile_sequence` 注入并打完整局 | 走向与指定局一致；`meta.json` 内含该 seed |
| TP-009 | FP-007 | P0 | 新开局 | 处理首个 `AwaitWall` | 送牌山后回执 `Accepted` |
| TP-010 | FP-007 | P0 | 构造双座位待答窗口（双响） | 座位 A 提交 Ron，读回执后按 W3 重回 `next()` | 回执为 `Locked`；不报错、不跳过 B；下一轮 `next()` 仍为同窗口且 pending 含 B |
| TP-011 | FP-007 | P0 | 随机策略座位 | 连跑 500 局 | 0 失败（无 `Rejected`、无卡死、无步数溢出） |
| TP-012 | FP-008 | P0 | 构造三座位同时可荣和的局面；**从所加载的 majsoul 配置读出 `play.ron` 与 `play.abortive_draw.triple_ron`** | 按 pending 逐座提交 Ron，取引擎仲裁结果 | 仲裁结果 == 所读预设语义（**不硬编码"三家和了流局"**）：本仓库 majsoul 取值为 `triple_ron=false`（`presets.rs:160-166`，:165）且 `ron=RonClaims::Multiple`（`presets.rs:203-217`，:204），因此期望为"多家荣和同时成立、不触发三家和了流局"；若预设改动，用例结果随预设联动 |
| TP-013 | FP-008 | P0 | 多座位 pending | 遍历 `pending` 中所有 true 座位 | 每个 true 座位都取到 options 且已提交；false 座位未被询问 |
| TP-014 | FP-009 | P0 | 构造非法动作 | 提交 `dahai 9z`（手牌无 9z） | 回 `Rejected(IllegalChoice)`；记录错误码；重试一次；再失败取 options 首个合法项；前后指纹一致 |
| TP-015 | FP-010 | P1 | 机器座位待答 | 不提交，等待 >3s | 自动提交 `Discard(drawn)` 或 `Pass`；对局继续；记录一次超时事件 |
| TP-016 | FP-010 | P1 | 真人座位待答 | 等待至 270s 与 300s | 270s 收到提示事件；300s 自动摸切；会话不中断 |
| TP-017 | FP-011 | P0 | 一局进行中且真人已出过牌 | ①断线后 **在 300s 决策窗口未到期前**凭令牌重连；②另一轮断线直至 300s 到期后再重连 | ①手牌/副露/牌河/点数/`legal` 逐字段与断线前一致，可继续打完（计时按已耗时扣减、不重置）；②300s 到点按 W5 自动摸切、对局继续；超窗重连只重发当前视图、旧窗口动作被拒（`STALE_WINDOW`），**无座位接管** |
| TP-018 | FP-012 | P0 | 任一动作后 | 取目标座位 `view`，与 §5.3 的 22 名白名单做**双向集合比对**，并断言 `invariant{}` 不在 `view` 内 | 字段集合与 22 名白名单完全相等（不缺不多）、`schema_version=1`、JSON 可反序列化；`invariant{}` 未下发浏览器 |
| TP-019 | FP-013 | P0 | 构造他家手牌可区分的局面 | 序列化观察者视图并断言 | 输出中不含任何他家手牌牌面（V1） |
| TP-020 | FP-013 | P0 | 同上 | 字段集比对 + 负向检索 | 无任何牌山/牌山顺序字段（V2） |
| TP-021 | FP-013 | P0 | 构造他家听牌 + 振听局面 | 检查观察者视图 | 不含他家听牌与振听信息（V3） |
| TP-022 | FP-013 | P0 | 跟随视角开启 | 检查机器座位视图 | 手牌为遮蔽占位（非真实牌面）（V4） |
| TP-023 | FP-013 | P0 | 下发故意 `schema_version=2` 的探针帧 | 客户端解析 | 客户端拒绝解析并告警（V5） |
| TP-024 | FP-014 | P0 | 代码终态 | ①评审：投影只调用 `EventTracker::for_seat`/`SeatObservation`；②静态断言：`project.rs` 不出现 `GameState` 字段访问 | 无"手工遍历内部状态删字段"的实现；断言通过 |
| TP-025 | FP-015 | P1 | 任一会话 | 取 `UIModel` | 含 `view/legal_actions/action_labels/can_undo/hint`；`can_undo` 恒 False（断言）；关闭 `hint` 后 `legal_actions` 不变 |
| TP-026 | FP-016 | P0 | 端口空闲 | 执行一条启动命令，浏览器打开 `http://127.0.0.1:<port>` | 页面加载并建立长连接；终端打印 listening 与 seed |
| TP-027 | FP-016 | P0 | 先占用目标端口 | 用被占用端口启动 | 打印"端口被占用，请用 -Port 指定其他端口"，退出码非 0 |
| TP-028 | FP-017 | P0 | 帧层单测环境 | 跑握手用例 | `Sec-WebSocket-Accept` 计算正确、101 响应；错误 key 被拒 |
| TP-029 | FP-017 | P0 | 同上 | 发无掩码客户端帧 / 非法 opcode | 分别返回 1002；进程存活，其他连接不受影响 |
| TP-030 | FP-017 | P0 | 同上 | 发分片帧（首片+续片+末片），文本帧与二进制帧各一轮 | 两者都正确拼接为完整消息；UTF-8 分片不误判 |
| TP-031 | FP-017 | P0 | 同上 | 发关闭帧 | 回关闭帧并完成握手；连接释放无泄漏 |
| TP-032 | FP-017 | P0 | 同上 | 发 >1MB 帧 | 返回 1009 并关闭；进程不退出 |
| TP-033 | FP-018 | P1 | 开局已下发座位令牌 | 分别提交伪造/缺失/他人令牌 | 三种均被拒并返回 `TOKEN_INVALID`；局面指纹不变 |
| TP-034 | FP-019 | P1 | 进行中 | 提交旧 `window`（比当前小 1） | 返回 `STALE_WINDOW`；局面指纹不变；界面提示已刷新 |
| TP-035 | FP-019 | P1 | 进行中 | 对同一 `window` 连续提交两次同一动作 | 仅第一次生效（事件流只多一条）；第二次返回 `STALE_WINDOW` |
| TP-036 | FP-020 | P0 | 一局完整流程 | 抓取全部上下行帧 | 下行 view/event/options/error/end 与上行 choose/reconnect 全部出现且字段符合契约；注入未知 `type` 时客户端忽略不崩溃 |
| TP-037 | FP-021 | P0 | 随机策略座位 | 连跑 500 局 | 0 失败；0 非法动作（全部命中 legal actions） |
| TP-038 | FP-022 | P1 | 启发式策略座位 | 连跑 500 局 | 0 失败；所有出牌均在 legal 内 |
| TP-039 | FP-023 | P1 | 外部 mjai 子进程座位在跑 | kill 子进程 | 该座位被启发式接管；其他座位继续；主进程不退出；记录出现一次故障事件 |
| TP-040 | FP-024 | P0 | 1 真人 + 3 机器 | 从东 1 局打到终局（覆盖荣和/自摸/流局） | 一局不漏打完；结算点数守恒（总和不变 + 供托/本场可解释）；事件流可复核 |
| TP-041 | FP-025 | P1 | 前端资源目录 | 扫描 + 渲染检查 | 图片文件 0 个；34 类牌与赤宝标记齐全；单张约 48×64px；底色 `#F5F2E8` |
| TP-042 | FP-026 | P1 | 1280×800 视窗 | 打开页面并检查九区 | 九区齐全、互不重叠、无横向/纵向滚动出界 |
| TP-043 | FP-027 | P0 | 一局进行中 | ①扫描录制的下行帧；②扫描 `web/**` 引用 | U1：无牌山/他家手牌；U6：0 处引用引擎内部对象；六类信息均来自 `PlayerViewV1` |
| TP-044 | FP-028 | P0 | 一局进行中 | 点牌→再点出牌；按 `1~9/r/Enter/Space`；触发立直/和牌；提交非法动作 | 选中/出牌生效；快捷键全可用；破坏性动作有二次确认；U5：非法动作被拒后局面不变且动作栏刷新为当前可行动作集 |
| TP-045 | FP-029 | P1 | 一局进行中 | 查看点数/宝牌/余牌/巡目/立直/一发/振听；一键隐藏提示 | 各面板与视图一致；隐藏提示后仍可正常出牌 |
| TP-046 | FP-030 | P0 | 全新会话 | 仅用浏览器完成一整局（含立直、副露、和牌操作） | 打到终局，无卡死、无需后台干预 |
| TP-047 | FP-030 | P0 | 一局进行中 | 刷新浏览器 | 重连后局面不丢，可继续打完 |
| TP-048 | FP-031 | P0 | 一局进行中 | 依次进入跟随/上帝/复盘；切换座位 | 三模式均可进入；横幅显示模式名与跟随座位号并随切换更新；三入口可用态正确 |
| TP-049 | FP-031 | P0 | 跟随视角 | 查看机器座位 | 手牌为遮蔽占位（U2），非真实牌面 |
| TP-050 | FP-032 | P0 | 一局进行中 | 开上帝视角并确认，然后尝试提交该座位动作 | 弹确认框；之后提交被拒（`GOD_MODE_SEATED`）且局面不变；本局不可切回座位（U3） |
| TP-051 | FP-033 | P0 | 有历史对局记录 | 分别跳到首步/中段/末步 | 视图与该局确定性重放逐字段一致（手牌/牌河/副露/点数/宝牌），三点全过（U4） |
| TP-052 | FP-033 | P0 | 人为污染某步事件流 | 跳到该步 | 界面显式告警"第 n 步与重放不一致"并停住，不静默展示 |
| TP-053 | FP-034 | P1 | 已载入复盘（N 步） | 依次点 ◀◀ ◀ ▶ ▶▶ | 步进与首末跳转正确；`n=0` 时 ◀◀/◀ 禁用、`n=N` 时 ▶/▶▶ 禁用 |
| TP-054 | FP-035 | P0 | `verify/vendor/mahjong` 2.3.0 可用 | 复算 B02~B14 写入 `data/golden/`，跑自动回归 | golden 生成成功；引擎输出与 golden 逐例相等，0 偏差 |
| TP-055 | FP-036 | P0 | golden 与用例集就绪 | 跑 ≥200 例（含立直/副露/七对/国士/流局罚符）双向比对 | 番/符/点三项一致率 100% |
| TP-056 | FP-037 | P1 | 会话层再校验开启（REQ-803：仅用公开投影聚合量做 I1~I5；I3 为"可见牌计数版"，全量版只在 engine-bridge） | 跑 1000 局；同时对 `rimj/**` 跑 `test_invariant_single_source.py`（职责级判定） | ①I1~I5 再校验 0 次失败（按上述信息面口径；`[recheck] mode=visible` 日志逐局齐全）；②再校验执行次数与迁移次数一致；③`test_invariant_single_source.py` **按职责级判定通过**——即 `rimj/**` 未产出/未覆盖/未放行 `invariant{}`、未判断 `failed`、未参与中止决策，且 `rimj/invariants/recheck.py` 仅读公开投影聚合量；④**允许** `rimj/invariants/recheck.py` 中存在 I1~I5 交叉校验实现，与本条③不冲突（门禁判的是职责而非"是否存在校验代码"） |
| TP-057 | FP-038 | P1 | 一致性用例集在盘 | 脱离服务端执行独立命令 | 退出码 0；用例含"固定牌山+期望合法动作集"与"非法动作+期望错误码"两类 |
| TP-058 | FP-039 | P0 | release 构建 + 假客户端 | 会话层跑 1000 局，逐局计时 | 0 失败；单局 P95 <50ms（含桥接、不含网络）；输出 P50/P95 |
| TP-059 | FP-039 | P0 | 服务已启动 | 客户端脚本端到端跑 100 局（经 WS） | 0 失败，输出局数与失败明细 |
| TP-060 | FP-040 | P0 | 跑若干局 | 检查 `data/records/<seed>/` | 每局有 `events.jsonl`+`settlement.json`+`meta.json`（含 seed、preset 名）；任取一局可完整复盘 |
| TP-061 | FP-041 | P1 | 一局进行中 | 强杀服务进程，**由人手工执行启动命令**（不自动重启） | 启动日志出现 `[session] recovered seq=…`；凭快照 + 记录恢复到最近一致窗口；无半更新（指纹与最后提交一致）；可继续打完 |
| TP-062 | FP-042 | P1 | 进行中开启过上帝视角 | 查该局记录 | 有留痕条目（时间 + `session_id`），复盘可查 |
| TP-063 | FP-043 | P0 | 有若干局记录与日志 | 跑隐私白名单扫描 | 账号/IP/昵称类字段 0 处 |
| TP-064 | FP-017 | P0 | 帧层单测环境 + 已建连 | ①发 opcode 0x2 二进制帧（含掩码、分段两片）；②发二进制 ping/pong 控制帧 | ①帧层按与文本帧相同规格正确解析并按掩码校验（单测断言 payload 字节一致）；②协议层对本协议的二进制**数据**负载一律回 **1003** 关闭并记录 `PROTOCOL_ERROR`；控制帧按 RFC6455 正常处理；进程不退出 |
| TP-065 | FP-033 | P0 | `data/records/` 内有 ≥2 个完整对局目录 | `GET /replay/list` | 返回清单含每个 seed 及其 `started_at/preset/steps/has_godmode`；条数 == 完整对局目录数（不含不完整目录） |
| TP-066 | FP-033 | P0 | 清单中存在 seed=S | `GET /replay/<S>` 与 `GET /replay/<S>?step=n` | 返回该局 `meta/events/settlement` 只读数据（HTTP 200）；`?step=n` 返回的第 n 步视图与 TP-051 的重放结果一致；接口不接受写方法（POST 返回 405） |
| TP-067 | FP-033 | P0 | 不存在的 seed（或 `events.jsonl` 被删） | `GET /replay/<bad-seed>` | 返回 `404` 且 body 为 `error{code:REPLAY_NOT_FOUND}`；界面提示"该局记录不存在或不完整"，不渲染任何局面 |
| TP-068 | FP-040 | P0 | 人为使 `data/records/` 不可写（如把目录设为只读/写满） | 跑一局直到提交边界触发记录 flush | 会话转 `Failed`：打印 `RECORD_WRITE_FAILED` + `seed/window/seat` 上下文、退出码非 0；**不出现"对局继续但该局不可复盘"的中间态**；日志中无降级标记 |

**I1~I6 越界注入方式（TP-006 展开，六项各自可判定；注入点均在 `engine-bridge/src/invariants.rs` 的入参构造处，不注入到 Python）**

- **I1 点数守恒**：把某座位点数 +1000 并同时把另一座位 −1000 但**不生成对应点数转移事件**（或直接改总分），使 Σ点数 ≠ 起始总分 → 当步断言失败。
- **I2 牌数 136**：向某座位牌河追加一张 `copy` 与已有牌完全相同的副本（制造物理牌 137 张）→ 当步断言失败。
- **I3 每种牌 ≤4**：向手牌注入某牌的第 5 个副本（`copy=4`，超出 0..=3）→ 当步断言失败。
- **I4 手牌张数符合阶段**：在"已摸牌待出牌（14 张）"阶段删掉 1 张再声称处于该阶段（或反之在 13 张阶段标记已摸牌）→ 当步断言失败。
- **I5 副露结构非法**：构造含 3 张牌的吃（chi 需 3 张顺子但用 2 张 + 1 张异牌）、或杠只含 3 张、或副露牌不属于同一顺子/刻子 → 当步断言失败。
- **I6 非法状态组合**：构造"立直中且已有副露"、"`phase=End` 同时仍存在 pending 响应窗口"、"同一座位既是当前行动者又在待答响应队列" → 当步断言失败。

---

## 9. 追踪矩阵

### 9.1 REQ → FP → TP（43/43 全覆盖）

- REQ-101 → FP-002 → TP-002
- REQ-102 → FP-001 → TP-001
- REQ-103 → FP-003 → TP-003
- REQ-104 → FP-004 → TP-004
- REQ-105 → FP-005 → TP-005、TP-006
- REQ-201 → FP-006 → TP-007、TP-008
- REQ-202 → FP-007 → TP-009、TP-010、TP-011
- REQ-203 → FP-008 → TP-012、TP-013
- REQ-204 → FP-009 → TP-014
- REQ-205 → FP-010 → TP-015、TP-016
- REQ-206 → FP-011 → TP-017
- REQ-301 → FP-012 → TP-018
- REQ-302 → FP-013 → TP-019、TP-020、TP-021、TP-022、TP-023
- REQ-303 → FP-014 → TP-024
- REQ-304 → FP-015 → TP-025
- REQ-401 → FP-016 → TP-026、TP-027
- REQ-402 → FP-017 → TP-028、TP-029、TP-030、TP-031、TP-032、TP-064
- REQ-403 → FP-018 → TP-033
- REQ-404 → FP-019 → TP-034、TP-035
- REQ-405 → FP-020 → TP-036
- REQ-501 → FP-021 → TP-037
- REQ-502 → FP-022 → TP-038
- REQ-503 → FP-023 → TP-039
- REQ-504 → FP-024 → TP-040
- REQ-601 → FP-025 → TP-041
- REQ-602 → FP-026 → TP-042
- REQ-603 → FP-027 → TP-043
- REQ-604 → FP-028 → TP-044
- REQ-605 → FP-029 → TP-045
- REQ-606 → FP-030 → TP-046、TP-047
- REQ-701 → FP-031 → TP-048、TP-049
- REQ-702 → FP-032 → TP-050
- REQ-703 → FP-033 → TP-051、TP-052、TP-065、TP-066、TP-067
- REQ-704 → FP-034 → TP-053
- REQ-801 → FP-035 → TP-054
- REQ-802 → FP-036 → TP-055
- REQ-803 → FP-037 → TP-056
- REQ-804 → FP-038 → TP-057
- REQ-805 → FP-039 → TP-058、TP-059
- REQ-901 → FP-040 → TP-060、TP-068
- REQ-902 → FP-041 → TP-061
- REQ-903 → FP-042 → TP-062
- REQ-904 → FP-043 → TP-063

覆盖率核对：REQ 43 条 → FP 43 个（1:1，无重复映射、无遗漏）→ TP 68 个（每个 FP ≥1 个 TP）。反向核对：TP-001~TP-068 全部至少挂一个 FP，无孤儿 TP；**FP-005 只挂 MOD-01；MOD-09 只挂 FP-037**（F-026）。

### 9.2 NFR → DFX 设计 → 验证方式

| NFR（澄清件 §7 指标） | DFX 设计位置 | 验证方式 |
|---|---|---|
| 三档压测门槛 | §7.2（九条硬约束 + 预算 + **每步全量校验口径**）、§1.5（超支处置） | TP-004 / TP-058 / TP-059（+ TP-005 校验计数断言） |
| 失败回滚与超时降级 | §6.1 / §6.2 / §7.1 | TP-014、TP-015、TP-016、TP-017、TP-061、TP-068 |
| 后续扩展点（不适用） | §7.8 登记 | 无（P3 仅登记） |
| 观测泄漏与会话校验 | §7.3（V/U 映射表） | TP-019~023、TP-033、TP-043、TP-044、TP-049、TP-050、TP-051 |
| 真人身份信息 | §6.3 / §7.3 | TP-063 |
| 许可证合规 | §7.4 / §7.7 依赖清单 | 依赖清单审查（`docs/…/deps.md`）+ 许可证核对 |
| 对外 Schema | §5.3 / §7.7 | TP-018（22 字段双向比对 + 不含 invariant）、TP-023 |
| 契约版本化与依赖方向 | §3.2 / §7.4 | TP-024、TP-043、TP-056、`test_invariant_single_source.py`（职责级）、代码评审 |
| 确定性与用例独立性 | §7.5 | TP-003、TP-012、TP-057 |
| 每局可复盘 | §6.3 / §7.6 | TP-060、TP-065 |
| 界面可用性 | §7.8 | TP-042、TP-044、TP-046 |
| 运行环境收敛 | §7.7 + `env.ps1` | TP-001（含 import 白名单断言）+ 断网构建 |
| 多语言（不适用） | §7.8 登记 | 无（P3） |
| 记录保留策略 | §7.2 / §7.8 | 跑 N 局核对目录数；抽查自包含性；TP-068（记录不可丢） |
| 记录体积与构建资源 | §7.2 | 目录体积统计 + 构建计时写入 `docs/…/build-log.md` |
| 启动与排障 | §5.1 / §7.6 | TP-027、TP-061 |

---

## 10. 明确不涉及代码级实现

本阶段只做功能、流程/状态、可靠性、DFX 与测试点设计。文档中出现的文件路径、模块名、契约字段、状态/事件命名与预算数值属**设计级约束**，不是代码：不含函数签名、数据结构定义、SQL/表结构、具体算法实现或伪代码。代码级细节留给 design_p2 与开发阶段。

## 11. 本阶段关键设计决策

| 编号 | 决策 | 依据 | 评审状态 |
|---|---|---|---|
| D-1 | 目录与模块按"Rust 只留 `engine-bridge` + Python 十个子域 + 纯静态前端"框定，并用单向依赖 + 静态 import 断言落实"界面/服务层只能读投影视图" | 澄清件 §8 偏离表 §3.2 行「四 crate 作废，须 design-p1 重新框定」 | 属澄清件明文授权本阶段解决 |
| D-2 | 投影在 Rust 侧生成（`PlayerViewV1` 由 `for_seat`/`project_state` 产出），Python 只做 UIModel 附加与转发 | REQ-303「隔离由引擎投影承担而非手工删字段」+ V1~V3 | 无需确认 |
| D-3 | 不复用 `runner` 的每消息两阶段持久化，改为"记录异步 + 提交边界 flush + 快照原子替换 + **人工重启**后恢复到最近一致窗口" | runner 契约（`runner/README.md:58-68`）与 Q-006 会话层 P95<50ms 冲突；澄清件 §4 第 18 条把持久化限定为快照恢复 | **已评审确认（design_p1_review r2）**：评审接受该取舍；保留"若需更强持久化"的升级路径（影响面 = 桥接单一进程 + 会话层去掉驱动循环，P95 需重测） |
| D-4 | 桥接通道 = mjai 事件行（词表原样）+ 必要的信封行（`view`/`step`/`snapshot`） | 澄清件 §8「引擎与会话层走 mjai JSONL 子进程 stdio」；REQ-303 要求 `PlayerViewV1` 由引擎侧投影产出，故通道需要一个视图信封 | **已评审确认（design_p1_review r2）**，并经评审认定**不构成对澄清件 §8 的实质偏离**：Q-001 只规定"两侧走 mjai JSONL 子进程 stdio"，未封闭帧类型集；view/step/snapshot 信封行是 REQ-303 的必要实现 |
| D-5 | `Locked` 作为会话生命周期的一等状态，pending 每次以回执 `next` 重算，禁止缓存与重复提交 | `flow.rs:159-173` 语义 + `engine_stress.rs:94-103` 实践 + 澄清件 §1 痛点 1（246/500） | 无需确认（REQ-202 已明文规定该行为） |
| D-6 | **每步执行 I1~I6 全量校验**（不降频、不抽样、不分级），**REQ-105 判定唯一实现在 `engine-bridge/src/invariants.rs`（桥接与万局压测共用）**；**`invariant{}` 产出方唯一、Python 侧按职责级边界（不产出/不覆盖/不放行、不判 `failed`、不参与中止决策）**；引擎层 <2ms 的计时口径包含该校验开销；若实测超支，按 §1.5 带实测数据提请重裁 Q-006，设计/开发阶段不得自行放宽 | REQ-105 字面 + **ESC-001（= A）** + **评审 F-026/F-027（校验须落到可被 TP-004 计量的 Rust 模块；门禁须为职责级以兼容 REQ-803）** | **已裁定（ESC-001）+ 已按 F-026/F-027 落到 MOD-01 与职责级门禁**：本设计不存在任何校验频度放宽；REQ-803 的 I1~I5 交叉校验与门禁互不冲突；如需放宽必须先经变更流程修改 REQ-105 |
| D-7 | 兜底方案：**仅在 P95 实测不达标时**，把窗口循环下移到桥接进程内（会话层退化为命令通道） | §7.2 最后一级性能降级；该改动会改变 Q-001 的分层分工 | **待评审/CR**：仅为登记项，**本期不实现**；若需启用，必须单独评审并走变更流程 |

## 12. 范围外承接声明（继承澄清件 §4 与 §10.1，本期均不做）

**本期不做（逐条承接澄清件 §4 的 21 项）**：

1. 三麻（3 人麻将）整体下期：nukidora 拔北、108 张牌山、三麻分区与适配，**本期不做**。
2. 多真人局域网对局与房间管理：**不支持多真人同局**，不做多标签抢座、房间列表与开局协调。
3. 美术资源与音效素材：不引入任何图片、字体包、音频文件。
4. 手机端适配：仅桌面浏览器（≥1280×800），不做响应式、不做触控布局。
5. 终端调试视图（TUI / 文本牌局渲染 / 独立调试命令行）：不做；终端打印仅作开发期排障，不作为交付物验收（Q-013）。
6. 撤销 / 悔棋：不做，`can_undo` 恒 False。
7. 判定 / 算番自研：不做，全部由 `riichi-mahjong` 承担，本项目只做配置与端到端比对。
8. 第三方 Web 框架依赖（fastapi / uvicorn / websockets / pydantic / anyio）：不引入。
9. SSE / HTTP 长轮询回退：不实现。
10. 外部牌谱导入（天凤 XML/JSON、雀魂 protobuf、Riichi City、MJAI 文件）：不做。
11. 牌谱批量导出 / 录像视频导出：不做。
12. 观战聊天 / 社交互动：不做。
13. 账号系统 / 多用户权限 / 数据库：**不做账号登录与游客/管理员角色分级**，**不做账号系统、多用户权限与数据库**，无 SQL/NoSQL 依赖。
14. Mortal 权重与自我对弈训练：不做（AGPL 传染性风险）。
15. 跨平台、容器化与安装器：不支持 Linux/macOS，**不使用 MSVC 工具链**，不做容器化打包与安装器。
16. 灰度发布 / 自动回滚 / APM 监控告警 / 试运行期：不做，提出人自验即上线（Q-011）。
17. 传输加密（TLS / HTTPS）：不做，仅监听 `127.0.0.1` 回环。
18. 崩溃自愈、跨进程事务级回滚、磁盘写满保护、限流防 DoS：不做；只做到"单步失败必回滚、不留半更新"与"人工重启后按快照恢复"（**不实现自动重启/自愈**）。
19. 保留期自动清理 / 身份信息持久化 / 数据删除权流程：不做；记录全保留且不含身份信息（Q-012）。
20. 商用授权申请 / 合规认证（等保、GDPR）/ 服务器预算与云资源：不做，本地单机。
21. 自研役种、mjai 字段改名、术语表替换：不做，术语以计划书 §11 为准。

**本期不做（逐条承接澄清件 §10.1 各角度）**：

- ANG-01：不做商业运营、排行榜、匹配系统、赛事组织；不做跨对局长期积分与段位体系；不做面向多人的运营后台。
- ANG-02：不支持多真人同局；不做账号登录与游客/管理员角色分级；不做账号系统、多用户权限与数据库；不做多人观战权限分级；不设独立运维角色。
- ANG-03：不做像素级视觉还原比对；不做 WCAG 无障碍达标；不做跨浏览器矩阵；不做移动端触控验收；不做外部专家评审；不做判定/算番自研。
- ANG-04：不做三麻流程与 nukidora 拔北；不做人工接管对局；不做暂停与撤销/悔棋（**断线暂停属 REQ-206 的恢复路径，不是"暂停功能"**）；不做回退到历史步骤继续打；不做多真人房间状态机；**不做途中流局的特殊续局策略**；不做终端调试视图。
- ANG-05：**不做引擎崩溃自愈**（桥接异常退出后由人工重启，不自动重启）；不做跨进程事务级回滚；不做磁盘写满保护与自动清理；不做限流与 DoS 防护；不做网络抖动重试队列；不做传输加密。
- ANG-06：不做外部牌谱导入；不做牌谱批量导出/录像导出；不做数据格式版本迁移；不做保留期自动清理；不做身份信息持久化与数据删除权流程。
- ANG-07：不接 Mortal 权重与自我对弈训练；不接天凤/雀魂等在线服务；不接 OAuth 与账号系统；不接数据库；不接任何外部 HTTP 第三方 API；不做 SSE / 长轮询回退。
- ANG-08：不做多真人局域网对局与房间管理；不做观战聊天/社交互动；不做自我对弈训练与模型调优；不做录像视频导出；不做手机端适配；不做三麻；不做终端调试视图。
- ANG-09：不承诺公网部署与公网并发；不承诺跨机/集群与高可用；不承诺 SLA 与 7×24；**不承诺万局以上规模的更严指标**；不承诺移动端性能。
- ANG-10：不做跨平台、容器化与安装器；不使用 MSVC 工具链；不引入第三方 Web 框架；不引入任何第三方运行时包；不提供自动环境安装脚本以外的部署方案。
- ANG-11：不做 PlayerViewV0 兼容；不做旧牌谱格式迁移；不做旧接口兼容层；不提供数据回滚工具。
- ANG-12：不做灰度发布；不做自动回滚；不做 APM/监控告警通道；不做试运行期与观察窗口。
- ANG-13：不申请商用授权与法务审查；不做 AGPL 规避设计；不申请服务器预算与云资源；不做合规认证。
- ANG-14：不新增自研役种与规则术语；不改 mjai 协议字段名；不引入简称替换计划书 §11 术语表；**不把「上帝视角」「跟随视角」「复盘」改名**。

**本期纳入（附理由）**：无——本设计未新增任何澄清件之外的功能；`web/selftest.html`、`tests/fakes/`、`engine-bridge/src/invariants.rs`、`rimj/invariants/recheck.py` 与 `/replay/*` 只读路由均为澄清件既有 REQ（REQ-105、REQ-803、REQ-703、REQ-302/304）的实现载体，不构成新增功能范围。

---

**版本与自检**：design-p1 **v5**（第 4 轮评审闭环版）。
- v1：首版。
- v2：第 1 轮闭环（字段数 22、删除记录降级、去自动自愈、偏离声明与 D-3/D-4 登记、二进制帧 TP-064、FP/TP 优先级列、TP-049/051 引用、D-7 登记、复盘路由与 TP-065~067、TP-004/005 关系、TP-012 预设联动、状态机缺口、§1.1 落点）。
- v3：第 2 轮闭环（按 ESC-001 恢复每步 I1~I6 全量校验、按 ESC-002 移除断线自动摸切、F-021 校验可观察证明、F-022 登记"无频度放宽"、F-025 轮次改 r2）。
- v4：第 3 轮闭环（F-026：新增 `engine-bridge/src/invariants.rs` 作为 REQ-105 每步 I1~I6 的唯一实现，FP-005 改挂 MOD-01；MOD-09 收窄为 REQ-803 的 I1~I5 再校验 + 计数转发；`invariant{}` 唯一来源；`Committing*` 守卫顺序固定；新增 `test_invariant_single_source.py`）。
- v5：第 4 轮闭环（**F-027**：把 `invariant{}` 单一来源门禁从"符号目录黑名单"改为**职责级判定**——`rimj/**` 不产出/不覆盖/不放行 `invariant{}`、不判断 `failed`、不参与中止决策，并**显式白名单** `rimj/invariants/recheck.py`；§3.2 第 3/4 条、MOD-09、FP-037、TP-056 与 §1.3/§1.5/§5.3/§7.4/§7.6/§9.2 的同一表述同步改写；FP-037 与 MOD-09 明确"只有 I3 需全量牌身份，会话层 I3 为可见牌计数版，全量版只在 engine-bridge"）。
自检：FP 43 / TP 68 / REQ 覆盖 43-43 / 范围外 21 项 + 14 角度逐条承接 / 每步全量校验无降频口径残留（ESC-001 未动）/ 断线 300s 同口径与无座位接管（ESC-002 未动）/ 单一来源门禁为职责级且与 REQ-803 不互斥 / 未进入代码级 / 未修改任何冻结口径（REQ-301 的 22 字段、REQ-105 字面、REQ-205/206 文字均按原文呈现）。
