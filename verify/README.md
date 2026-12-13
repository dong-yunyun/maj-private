# 验证脚本（riichi-engine 选型与回归基线）

本目录保存 **计划书 v2.0 第 9.2 节「三库实测记录」与 S8 压测**所用的全部脚本，
可独立复跑，用于：

- 选型结论的复核（方案 A / B / C 对拍）
- 后续集成的**回归基线**（引擎升级后重跑，确认结果不变）

---

## 目录结构

```
verify/
├── python/                       # Python 侧对拍脚本
│   ├── t2_fixed.py               # ★ B01 四用例 + 役种覆盖（三库）
│   ├── t3_probe.py               # pyriichi 特殊形 / 牌山注入 / 流程探测
│   ├── t4_flow.py                # pyriichi 对局压测与确定性
│   ├── t1_score.py               # 早期版（含性能测量，已被 t2 取代）
│   ├── b01_test.py               # 最早版（保留作历史，建议用 t2_fixed）
│   ├── introspect.py             # mahjong 库 API 转储
│   └── introspect_pyriichi.py    # pyriichi 库 API 转储
├── results/                      # 各脚本的输出留档
├── vendor/                       # pip 依赖（mahjong 2.3.0 + pyriichi 0.1.1）
└── rustup-init.exe               # Rust 安装器（留档，便于在新机器复现）

../vendor/riichi-mahjong/         # 引擎源码（Rust 示例在其 examples/ 下）
└── examples/
    ├── b01.rs                    # ★ B01 四用例（riichi-mahjong）
    ├── engine_stress.rs          # ★ 500 局压测 + 确定性
    └── verify_extra.rs           # 性能 + 观测接口
```

---

## 一、Python 侧（零构建，最快）

### 依赖

已随目录提供（`vendor/`），**无需联网安装**。脚本会自动定位该目录：

```python
sys.path.insert(0, os.path.abspath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "vendor")))
```

若需在新机器重建：

```powershell
python -m pip install --target ..\vendor mahjong==2.3.0 pyriichi==0.1.1
```

### 运行

```powershell
cd D:\majiang\verify\python

# ★ 核心：B01 四用例 + 役种覆盖（三库对拍）
python -X utf8 t2_fixed.py

# pyriichi 对局压测（较慢，每局约 3.7 秒，100 局约 6 分钟）
python -X utf8 t4_flow.py

# pyriichi 能力探测（牌山注入、特殊形、振听/流局接口）
python -X utf8 t3_probe.py
```

### 预期结果

| 脚本 | 预期 |
|---|---|
| `t2_fixed.py` | 打印三库的 B01 结果；`mahjong` 与 `riichi-mahjong` 段应全为 PASS |
| `t4_flow.py` | `无副露策略` 100 局全成功；确定性两次一致；每局约 3.7 s |
| `t3_probe.py` | 报告 pyriichi **牌山注入失败**（这是选型结论的证据之一） |

> 输出同时写入 `results/` 对应文件。

---

## 二、Rust 侧（引擎基准，需工具链）

### 环境（本机已实测可用，勿跳过）

```powershell
$env:CARGO_HOME  = 'D:\majiang\.rust\cargo'
$env:RUSTUP_HOME = 'D:\majiang\.rust\rustup'
$env:TMP         = 'D:\harnesstest\tmp'   # ★ 必须在会话授权工作区内
$env:TEMP        = $env:TMP
$env:PATH        = "$env:CARGO_HOME\bin;C:\mingw64\bin;$env:PATH"
$T = '+stable-x86_64-pc-windows-gnu'      # 本机无 MSVC，必须用 GNU 目标
```

> **★ 临时目录必须在 `D:\harnesstest` 之内。**
> 实测：`rustc` 在 `D:\majiang` 下创建临时目录会被沙箱拒绝（`os error 5 拒绝访问`），
> 换成工作区内的 `D:\harnesstest\tmp` 后构建立即成功（15.5 秒）。
> 这是本会话的沙箱授权范围所致，换到普通终端不受此限。

> **五项环境障碍的成因与处置**见计划书 7.2 节。

### 运行

```powershell
cd D:\majiang\vendor\riichi-mahjong

# 首次构建（约 30 秒；target/ 已清空）
cargo $T build --all-features

# 引擎自带测试（271 项，约 47 秒）
cargo $T test --all-features

# ★ B01 四用例：应输出 5番8000 / 4番40符8000 / 6番跳満 / 5番満貫
cargo $T run --release --all-features --example b01

# ★ 压测：应 500/500 成功，约 0.9 ms/局，同种子指纹一致
cargo $T run --release --all-features --example engine_stress

# 性能与观测接口：向听 14ns、算番 583ns、EventTracker::for_seat 可用
cargo $T run --release --all-features --example verify_extra
```

### 预期结果（2026-12-13 实测）

| 项目 | 结果 |
|---|---|
| 自带测试 | 271 passed, 0 failed |
| B01 荣和 發 | `han=5, fu=40, base=2000` |
| B01 荣和 2p | `han=4, fu=40, base=2000` |
| B01 自摸 發 | `han=6, fu=30, base=3000` |
| B01 自摸 2p | `han=5, fu=30, base=2000` |
| 压测 | 500/500 成功，896 µs/局 |
| 确定性 | 同种子状态指纹一致 |

---

## 三、这些脚本与计划书的对应关系

| 计划书位置 | 对应脚本 |
|---|---|
| 9.1 基准用例 B01 | `python/t2_fixed.py`、`examples/b01.rs` |
| 9.2 三库实测记录 | 两个 B01 脚本 + `results/` 留档 |
| 6.2 三层对拍 | `t2_fixed.py`（算番对拍）、`engine_stress.rs`（压测） |
| 7.3 S8 测试与压测 | 上述全部 |
| 附录 E 复现命令 | 本 README 即该节的展开版 |

---

## 四、注意事项

1. **`t4_flow.py` 很慢**（每局 3.7 秒），这是 pyriichi 的性能短板，也是选型结论之一；日常回归不必每次都跑。
2. **Rust 目标必须带 `+stable-x86_64-pc-windows-gnu`**，否则会因缺 `link.exe` 失败。
3. **`_fix_paths.py`** 仅用于本次目录迁移，属一次性工具，可删。
4. 跑 Rust 侧前务必先设置上面 5 行环境变量，否则会命中 4 个环境坑。
5. `vendor/riichi-mahjong/target/` 已被清理（节省 1.6 GB），首次构建需重新编译。
