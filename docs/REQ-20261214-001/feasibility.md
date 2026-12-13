# 可行性评估：日麻规则引擎（riichi-engine）: 规则服务器 + 真人网页界面 + 观战复盘

- 需求 ID：REQ-20261214-001
- 评估人：需求澄清人（req-clarifier）
- 评估时间：2026-12-14
- 关联交付件：`clarification.md`（同批提交，v4；CR-001 后基线 43 条）
- 技术栈口径：以澄清件 §8 为准（需求提出人确认，Q-001 = B）
- 变更记录：v2 修 F-001 结论措辞；v3 修 F8 计数；v4 修 F-004（C5 对澄清件 §8.1 的断链引用改指 §8 的「与计划书的偏离」表）；**v5 已核对 C5 指向有效**——澄清件 v4 的该表已补「D6 引擎锁定」行（原口径 vendor + 锁定 commit / 冻结口径 tarball SHA-256 + 源码树指纹、main 快照未钉 commit），C5 引用的「未钉 commit」事实可在该表直接命中，其余内容未改

## 1. 结论

**结论：有条件可行（Feasible under conditions）**。

**一句话理由**：判定核心本体已被实测证明可用（B01 四用例三库精确通过、500/500 局压测、271 项自带测试全过、0.9 ms/局），且引擎源码、编译工具链（含 GNU 目标）与 MinGW 链接器**都已在本机盘上、无需联网即可开工**；所选「引擎层原生 + 会话/服务层脚本」的分层方案引入两个新增硬条件（长连接层零第三方依赖需自研帧协议、默认编译目标不可直接使用），加上三项环境事实本轮未能实测，因此判定为**有条件可行**——条件成立即可推进。

**前置条件（10 条，逐条的验证方式、通过判据与回退见 §3）**：

1. C1 显式指定 GNU 编译目标（默认目标是 MSVC）。
2. C2 临时目录可被子进程写入（`os error 5` 不复现）。
3. C3 离线可构建（不新增 crates.io 依赖）。
4. C4 长连接层零第三方依赖的帧协议可自研并有单测。
5. C5 引擎快照可用内容哈希 + 源码树指纹锁定。
6. C6 比对基准（mahjong 2.3.0）可离线运行。
7. C7 引擎自带 271 项测试构成有效基线。
8. C8 会话层仅在标准库上运行。
9. C9 首轮评审体量可承受（一次交付 M0~M6）。
10. C10 验收判据可判定（REQ 全通过 + 三档压测门槛）。

**条件不成立时的返工情形**：若开发阶段首件实测出现下列任一情况，则需回到设计阶段调整方案，届时判定为条件不成立，回退设计阶段并走 CR：
- 项目内工具链无法在授权工作区内产出临时文件（`os error 5` 复现）且无可用回退目录；
- 引擎 vendor 源码缺失或损坏，且 codeload 无法访问（无网络补齐手段）。

## 2. 依据（本轮真实探测证据）

> 探测手段限于本角色工具集（`read` / `glob` / `grep`），**不含命令执行**，故下表「证据」列给出的是文件系统层面的可复核事实，而非命令输出。凡未能实测者一律标注「未验证」，不推测、不编造。

| # | 探测项 | 结论 | 证据（可复核） |
|---|---|---|---|
| E1 | 项目内是否有原生编译工具链 | 有，且两套目标都已安装 | `D:\majiang\.rust\cargo\bin\{cargo,rustc,rustup,rustfmt,cargo-clippy}.exe` 均存在；`.rust\rustup\toolchains\` 下同时存在 `stable-x86_64-pc-windows-msvc` 与 `stable-x86_64-pc-windows-gnu` |
| E2 | GNU 目标组件是否齐全 | 齐全（cargo / rust-mingw / rust-std / rustc） | `.rust\rustup\toolchains\stable-x86_64-pc-windows-gnu\lib\rustlib\multirust-config.toml`（21 行，4 个 components） |
| E3 | 工具链版本 | stable = 1.100.1（发行日 2026-11-27），满足引擎最低编译器版本 1.88 | `.rust\rustup\toolchains\stable-x86_64-pc-windows-gnu\lib\rustlib\multirust-channel-manifest.toml:2-5`：`date = "2026-11-27"`、`[pkg.cargo] version = "0.101.0 …"`、下载 URL 含 `cargo-1.100.1` |
| E4 | 默认编译目标是哪个 | **默认是 MSVC，直接构建会因缺 link.exe 失败** | `.rust\rustup\settings.toml:2`：`default_toolchain = "stable-x86_64-pc-windows-msvc"`，`profile = "minimal"` |
| E5 | GNU 目标链接器是否可用 | 可用 | `C:\mingw64\bin\{gcc.exe, ld.exe, mingw32-make.exe}` 均存在 |
| E6 | 引擎源码是否可用 | 可用，已解压为完整源码树（非仅压缩包） | `vendor\riichi-mahjong\Cargo.toml`（77 行：name=riichi-mahjong、v0.1.0、edition 2021、rust-version 1.88、features record/mjai/replay/runner/mortal、`full`）；`src/` 下 core/engine/rules/algorithm/record/mjai/replay/runner/mortal 全在；`data\shanten_lookup.bin` 在 |
| E7 | 引擎示例与集成测试是否齐备 | 齐备 | `vendor\riichi-mahjong\examples\{b01.rs, engine_stress.rs, verify_extra.rs}`；`tests\{mortal_integration, replay_import, replay_parsers, replay_tracking}.rs` |
| E8 | 引擎是否被钉到具体提交 | **否，是 main 分支快照** | 解压树内无 `.cargo_vcs_info.json`；`Cargo.toml:9` 只有 `repository = https://github.com/danxiaogu520/RiichiMahjong`，无 commit 记录（该事实已在澄清件 §8 偏离表 D6 行登记） |
| E9 | 压缩包是否仍在 | 在（与解压树并存） | `vendor\riichi-mahjong.tar.gz` 存在 |
| E10 | 是否已有可复用的构建产物 | **没有，需首次全量编译** | 探测 `vendor\riichi-mahjong\target` 返回 `os error 2 系统找不到指定的文件`（目录不存在，验证报告 §8 亦记载 target 已被清理以省 1.6 GB） |
| E11 | 验证脚本是否在盘 | 在，且与验证报告 §8 清单一致 | `verify\python\{t2_fixed, t3_probe, t4_flow, t1_score, b01_test, introspect, introspect_pyriichi}.py` |
| E12 | 比对基准是否离线可用 | 可用（mahjong 2.3.0 + pyriichi 0.1.1 已随目录提供） | `verify\vendor\mahjong\…`、`verify\vendor\pyriichi-0.1.1.dist-info\METADATA` |
| E13 | `verify/README.md` 记载是否全部属实 | **有 2 处过期** | README 声明的 `verify/results/` 目录与 `verify/rustup-init.exe` 均不存在（glob 无结果） |
| E14 | 会话/服务层运行时是否存在 | 存在，版本 3.12 | `C:\Users\PC\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`；同目录 `python312.dll`、`python3.dll` |
| E15 | 该运行时是否可用 pip | 可用 | `…\Lib\site-packages\pip\__init__.py:3`：`__version__ = "26.2.1"` |
| E16 | 是否已装 Web/长连接第三方库 | **均未安装** | 直接读取 `…\site-packages\{fastapi,uvicorn}\__init__.py` 均返回 not found；`pydantic`/`anyio` glob 无结果 |
| E17 | 离线 crate 缓存覆盖范围 | **只覆盖引擎自身依赖** | `.rust\cargo\registry\src\index.crates.io-…/` 内仅 tokio、serde、serde_json、prost、quick-xml、flate2、sha2、anyhow 等；`*tungstenite*`、`base64`、`http`、`httparse`、`rand`、`byteorder` 全部无结果 |
| E18 | 根目录是否已有既有工程文件 | **没有**（项目尚未初始化） | `D:\majiang\Cargo.toml` 读取返回 not found；根层无 `pyproject.toml` / `package.json` / `go.mod` / `pom.xml` |
| E19 | git 仓库与分支状态 | 仓库在，当前 `master`；需求分支尚未创建 | `.git\HEAD` 内容为 `ref: refs/heads/master`（符合预期：开发启动时才切 `req/REQ-20261214-001`） |
| E20 | 版本库内是否已有文档副本 | 有，本轮澄清件提交已归档 | `docs\REQ-20261214-001\clarification.md`（事实源在 `.requirements/`，`docs/` 为版本化副本） |

## 3. 前置条件（逐条可验证）

> 「回退」列写明触发后的处置；无回退手段者明确标注。

| 编号 | 条件 | 验证方式（谁 / 何时 / 怎么验） | 通过判据 | 不满足时的回退 |
|---|---|---|---|---|
| C1 | **必须显式指定 GNU 编译目标**（默认目标是 MSVC，缺 link.exe） | 开发阶段首件：`req_verify` 跑 `cargo +stable-x86_64-pc-windows-gnu build --all-features` | 退出码 0，且 `target/x86_64-pc-windows-gnu/` 下有产物 | 回退：在 `scripts\env.ps1` 与所有构建/测试脚本中固化目标后缀；若 GNU 目标本身缺失则**不可回退，需人工介入**（改用 MSVC 需安装完整 VS 构建工具，超出本机现状） |
| C2 | **临时目录必须可被子进程写入**（计划书点名的 `os error 5`） | 开发阶段首件：在 `D:\majiang\.tmp` 下执行一次真实编译（`req_verify` 记录退出码与日志） | 编译成功；若失败，日志含 `couldn't create a temp dir` / `os error 5` | 回退：把 `TMP`/`TEMP` 依次改指 `D:\majiang\.tmp` → `D:\majiang\data\tmp` → 用户可写的平台临时目录，逐个重试；全部失败则**不可回退，需人工介入**（需放宽会话授权工作区） |
| C3 | **离线可构建**（codeload/crates.io 无法访问时不阻塞） | 开发阶段首件：断网（或确认网络不通）后跑一次 `cargo … build --all-features`（纯 vendor path 依赖） | 构建成功且未触发任何网络拉取 | 回退：只用 vendor path 依赖、不新增任何 crates.io 依赖（已写入澄清件 §8 关键依赖） |
| C4 | **长连接层零第三方依赖可自研**（本机无任何 Web/长连接库，离线也无法安装） | 设计阶段给出帧层模块设计；开发阶段对握手/分片/掩码/关闭帧/超大帧逐项写单测（REQ-402） | 五项单测全绿，且不与任何第三方包耦合 | 回退：无第三方回退路径（澄清件已排除 fastapi/uvicorn/websockets 与 SSE/HTTP 轮询）；若自研帧层无法在工期内稳定，**不可回退，需人工介入**并评估是否放宽排除项 |
| C5 | **引擎快照锁定方式可执行**（未钉 commit） | 开发阶段首件：对 `vendor/riichi-mahjong.tar.gz` 计算 SHA-256，并对 `Cargo.lock` + `src/**` 生成哈希清单写入文档 | 文档中出现 tar.gz SHA-256 与源码树指纹清单，且注明「main 快照、未钉 commit」 | 回退：无网络补 commit 的手段；只能以「内容哈希 + 源码树指纹」作为事实锁定，并在文档显式声明该局限（已写入澄清件 §8 的「与计划书的偏离」表 D6 行） |
| C6 | **比对基准可离线运行** | 开发阶段：用 `verify/vendor` 下的 mahjong 2.3.0 跑 REQ-801 的复算，记录 golden 输出 | golden 文件生成成功，且 B01 四用例与其一致 | 回退：若该包不可用，则 REQ-801/802 失去自动判定依据，需降级为人工抽查（会削弱验收，须走 CR） |
| C7 | **引擎自带测试为有效基线** | 开发阶段首件：跑 `cargo … test --all-features` | 271 passed / 0 failed（与验证报告「预期结果」一致） | 回退：若数量或结果与验证报告不符，判定为「引擎快照与验证报告不一致」，暂停开发并走 CR（不可自行放宽） |
| C8 | **会话层仅在标准库上运行** | 评审阶段：检查依赖清单与运行环境（`pip list` 无新增包） | 无任何第三方依赖被引入 | 回退：无（澄清件已冻结该口径），如确需依赖必须走 CR |
| C9 | **首轮评审体量可承受**（一次交付 M0~M6，13.5 天量） | 流程层：开发阶段完成后由代码评审/测试评审实际执行 | 评审能在一个周期内完成并给出结论 | 回退：若评审无法收敛，由主控与提出人重新切分批次（属范围变更，走 CR） |
| C10 | **验收可判定** | 验收阶段：按澄清件 §1 七项度量逐项复核 | 七项度量全部达标（含 Q-006 三档压测门槛） | 回退：无（判据已冻结），不达标即不通过验收 |

## 4. 本轮无法实测的项（诚实声明）

**原因**：本角色（需求澄清人）在本会话的工具集为 `read` / `glob` / `grep` / `req_*` 等**只读与流程工具，不含命令执行能力**（无 shell、无 exec、无子进程调用），因此凡需要「运行一条命令看结果」的探测都无法完成。下列各项**均未实测**，本文档不对其给出任何结论性描述。

| 未验证项 | 为何无法验证 | 影响 | 补测责任与时机 |
|---|---|---|---|
| `TMP` 在 `D:\majiang` 内可被子进程写（`os error 5` 是否复现） | 需创建目录并让 `rustc` 真实写临时文件，属命令执行 | **高**：直接决定首次编译能否进行（C2） | 开发阶段首件，由开发角色用 `req_verify` 执行一次真实 `cargo build` 并留日志 |
| `github.com:443` 是否连通 / `codeload.github.com` 是否可达 | 需 `curl -I` 或 `Test-NetConnection` | 中：只影响「是否必须补 commit / 是否需重新下载」的选项，不影响首次编译（源码已在盘） | 开发阶段首件，由开发角色记录探测输出 |
| `vendor/riichi-mahjong.tar.gz` 的 SHA-256 与源码树指纹 | 需哈希计算命令 | 中：C5 的锁定证据缺一项，属可后补的文档证据 | 开发阶段首件，由开发角色计算并写入 `docs/REQ-20261214-001/` |
| 首次全量编译实际耗时（验证报告记约 30 秒，但那是旧工作区 + 已有缓存的记录） | 需真实构建 | 低：只影响工时估算精度 | 开发阶段首件，随 C1 一并记录 |
| 运行时实际版本字符串（本文档只依据 `python312.dll` 与工具链清单推断） | 需 `--version` | 低：3.12 与 1.100.1 的判定证据已足够强（DLL 名 + 发行清单） | 开发阶段首件，随 C1 一并记录 |

> 上述五项**不改变**「有条件可行」的结论方向，但 C2 是唯一可能使结论从「有条件可行」下修为「条件不成立」的项：若 `os error 5` 在 `D:\majiang` 内复现且三种回退目录全部失败，则需人工介入放宽授权工作区。

## 5. 主要风险与对策

| 编号 | 风险 | 概率 | 影响 | 对策 | 收敛判据 |
|---|---|---|---|---|---|
| F1 | 首次编译因临时目录权限失败（计划书实测过 `os error 5`，但结论来自旧工作区 `D:\harnesstest`，**不能直接继承**） | 中 | 高 | 开发阶段首件即实测；`TMP` 优先指 `D:\majiang\.tmp`；准备三级回退目录（C2） | 一次真实构建退出码 0 |
| F2 | 默认目标为 MSVC 导致「明明装了工具链却构建失败」 | 高（若忘记显式指定） | 中 | 所有脚本固化 GNU 目标后缀；`env` 脚本先校验目标存在 | `cargo … build` 在无额外人工步骤下成功 |
| F3 | 长连接层自研帧协议的边界（分片、掩码、超大帧、半包）踩坑 | 中 | 中 | 把帧层独立成模块并先写单测再集成（REQ-402）；对关闭码做明确映射 | 五项帧层单测全绿 |
| F4 | 会话层与引擎子进程之间的桥接稳定性（崩溃、半行 JSON、背压） | 中 | 中 | 子进程崩溃视为座位故障并替换（REQ-503）；桥接侧做逐行读取与超时 | 1000 局压测 0 失败（REQ-805） |
| F5 | 引擎快照未钉 commit，上游后续变更导致「同代码不同结果」 | 低 | 中 | 以 tar.gz SHA-256 + 源码树指纹锁定（C5），并在文档显著声明（澄清件 §8 偏离表 D6 行） | 指纹写入文档且后续构建可复算一致 |
| F6 | `Locked` 坑未正确处理导致大规模失败（历史上 500 局失败 246 局） | 中 | 高 | 驱动层强制 break 并以 500 局回归守住（REQ-202） | 500 局 0 失败 |
| F7 | golden 期望值口径漂移（以比对库复算为准，未经人工核算） | 中 | 中 | 复核人抽查；golden 文件随代码版本化，变更需评审（REQ-801） | 自动回归 0 偏差 + 抽查无异议 |
| F8 | 一次交付 13.5 天量导致评审无法收敛 | 中 | 中 | 澄清件已按能力分组给出 43 条可判定 REQ，便于逐组评审；若仍不收敛走 CR 分批（C9） | 评审在一个周期内出具结论 |
| F9 | `verify/README.md` 有 2 处过期描述（`results/`、`rustup-init.exe` 不存在），误导后续复现 | 高（已发生） | 低 | 本评估已列明（E13）；开发阶段以实际目录为准 | 开发阶段复跑 `verify/python/t2_fixed.py` 成功 |

## 6. 与计划书的口径差异（供设计阶段对齐）

| 计划书 | 现状/本需求口径 | 影响 |
|---|---|---|
| §7.5 D2「建议全 Rust（少一层桥接）」 | 提出人选定「引擎层原生 + 会话/服务层脚本」分层（澄清件 §8，已接受代价，Q-001） | 目录结构与构建/测试命令需重新框定；多一层序列化与子进程管理 |
| §3.2 cargo workspace 四 crate | 该结构作废，需 design-p1 重新框定（澄清件 §8 偏离表） | 设计阶段必须产出新目录结构 |
| §4.4 默认 `tenhou-standard` | 被 Q-002 取代为 `majsoul` | 所有 golden 与压测基线按 majsoul |
| §7.2 `TMP = D:\harnesstest\tmp` | 属旧工作区；本会话授权工作区为 `D:\majiang`，需改指（待实测） | 见 C2/F1 |
| §S0 依赖 `tokio-tungstenite = "0.24"` | 离线缓存无此 crate；长连接层改自研（Q-009） | 见 C4/F3 |
| §S8「万局 0 失败约 9 秒」单层 | 细化为三档（Q-006）：引擎万局 <2ms/局、会话千局 P95 <50ms、链路 100 局 0 失败 | 验收判据更严且可分层定位 |
| D6 引擎锁定 | vendor 源码 + 锁定 commit → 改为 tarball SHA-256 + 源码树指纹，main 快照未钉 commit（Q-008；澄清件 §8 偏离表 D6 行） | C5 的锁定证据方式据此确定 |
| §1.2「在范围内」含终端调试视图 | 经 Q-013 裁决（= A）移入澄清件 §4 范围外，不作为交付物验收 | 澄清件 §4/§10/§10.1/§11 已同步；设计阶段不再为该项预留 MOD |

## 7. 建议

1. **开发阶段的第一件事必须是 C1+C2+C5 的三项实测**（真实 `cargo build`、临时目录可写性、tarball 哈希），并把日志与哈希写入 `docs/REQ-20261214-001/`；这三项完成前，不应开始写业务代码。
2. 设计阶段必须先解决**目录结构重新框定**（§3.2 作废的后果），否则后续所有 REQ 的落地位置都无法评审。
3. 长连接帧层建议**先单测后集成**（REQ-402 的判据本来就是单测），避免把协议问题拖到整体联调时才暴露。
4. 若 F1 实测失败且三级回退目录全部不可写，属**不可回退**情形，应立即由主控升级为人工裁决，而不是继续在本地试错。
