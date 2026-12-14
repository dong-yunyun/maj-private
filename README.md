# riichi-engine — 日麻规则服务器

一个本地运行的立直麻将（日麻）规则服务器：Rust 引擎宿主 `engine-bridge` 负责全部规则裁决，
Python 3.12 会话服务 `src/rimj/` 负责对局流程与 HTTP/WebSocket 服务，`web/` 是纯静态前端。
四个座位 = 1 个真人 + 3 个机器，支持观战与终局复盘；同 `(seed, rules, actions)` 必得同一状态。

## 环境要求

- Windows + PowerShell 7（所有脚本都要用 `pwsh` 执行）。
- Python 3.12，且 `python` 命令在 PATH 中可用（服务端只用标准库）。
- Rust 工具链无需全局安装：项目自带 `.rust\` 下的 cargo，`scripts\env.ps1` 会自动配置
  `CARGO_HOME`、`RUSTUP_HOME`、PATH 与 GNU 目标工具链。

## 首次使用 / 改代码后构建

```powershell
cd D:\majiang
pwsh -NoProfile -File scripts\build.ps1
```

构建会把 `engine-bridge` 与 `vendor` 的副本镜像到临时目录再编译（不改动仓库内容），
生成桥接可执行文件 `riichi-bridge.exe`。产物路径：

```text
$env:CARGO_TARGET_DIR\release\riichi-bridge.exe
```

`scripts\env.ps1` 默认把 `CARGO_TARGET_DIR` 设为仓库内的 `.build`；若该目录不可写，
会自动回退到 `$TMP\rimj-build`。服务启动时会从 `CARGO_TARGET_DIR\release`（或 `debug`）下查找该可执行文件；
也可以直接设置环境变量 `RIMJ_BRIDGE_BIN` 指向 `riichi-bridge.exe`。

## 启动服务

```powershell
cd D:\majiang
pwsh -NoProfile -File scripts\serve.ps1
```

等价的手工方式：

```powershell
. .\scripts\env.ps1
cd src
python -X utf8 -m rimj.main --port 8765 --seed 20261214 --preset majsoul --players human,random,random,random
```

参数说明：

| 参数 | 默认值 | 说明 |
|---|---|---|
| `--port` | `8765` | 监听端口（仅绑定 `127.0.0.1`） |
| `--seed` | `20261214` | 随机种子，同时决定记录目录名与确定性对局 |
| `--preset` | `majsoul` | 规则预设，目前仅 `majsoul` |
| `--players` | `human,random,random,random` | 正好 4 个座位，逗号分隔；可用 `human`、`random`、`heuristic`、`external`；默认第一个是真人 |

启动成功会打印：

```text
[server] listening http://127.0.0.1:8765
[server] ws endpoint ws://127.0.0.1:8765
```

（随后还有一行 `[server] seed=... preset=... players=...`。）

## 访问页面

**服务不会自动打开浏览器**，需要手动在浏览器打开：<http://127.0.0.1:8765/>。
页面通过同端口的 WebSocket 连接服务。

其它入口：

| 地址 | 用途 |
|---|---|
| `http://127.0.0.1:8765/healthz` | 健康检查（JSON） |
| `http://127.0.0.1:8765/replay/list` | 已有复盘列表 |
| `http://127.0.0.1:8765/replay/<seed>?step=n` | 第 n 步复盘（真实重放并对账） |
| `web/selftest.html` | 前端自检页（独立 HTML 文件，服务路由不直接提供该页面） |

## 关闭服务

推荐在任意 PowerShell 窗口用 `scripts\stop.ps1` 按端口停止服务：

```powershell
pwsh -NoProfile -File scripts\stop.ps1          # 默认 8765
pwsh -NoProfile -File scripts\stop.ps1 -Port 18765
```

- 前台运行：在终端按 `Ctrl+C`，现在会自动终止服务及其桥接子进程。
- 终端无响应，或服务是从别处启动的：用上面的 `scripts\stop.ps1`（已封装“按监听端口查进程并结束”的逻辑，
  会终止监听进程的整个进程树，并清理残留的 `riichi-bridge` 子进程）。
- 如有残留桥接子进程：

```powershell
Get-Process riichi-bridge -ErrorAction SilentlyContinue | Stop-Process -Force
```

## 运行数据

记录默认写到 `D:\majiang\data\records\<seed>\`，可用环境变量 `RIMJ_RECORDS_DIR` 改根目录
（实际目录为 `<RIMJ_RECORDS_DIR>\<seed>\`）。每局包含：

- `meta.json`：对局元信息
- `events.jsonl`：引擎记录行（事件流）
- `settlement.json`：结算与复盘的链式校验信息
- `snapshot.json`：快照（用于恢复；定期写入）

（启用上帝视角留痕时还会有 `godmode.jsonl`，不属于公开事件流。）

该目录必须可写，否则服务在启动时以退出码 `6` 终止（`RECORD_WRITE_FAILED`），
不会出现「能玩但不可复盘」的状态。

## 常见问题与退出码

| 退出码 | 含义 | 处理 |
|---|---|---|
| `0` | 对局正常结束 | — |
| `1` | 对局失败或未完成 | 看 stderr 中的 `[fault]` / `[session]` 信息 |
| `2` | 配置错误（参数非法） | 检查 `--port/--seed/--preset/--players` |
| `3` | 端口被占用 | 换 `--port`，或释放该端口 |
| `4` | 桥接不可用 | 先执行 `scripts\build.ps1`，或设置 `RIMJ_BRIDGE_BIN` 指向 `riichi-bridge.exe` |
| `5` | 会话错误 | 看 stderr 中的 `[session]` 信息 |
| `6` | 记录写入失败（`RECORD_WRITE_FAILED`） | 确认 `RIMJ_RECORDS_DIR` / `data\records` 可写 |

- 页面打不开或连接失败：确认服务已打印 `listening` 行并已起完、浏览器端口与 `--port` 一致、刷新页面重试。
- 记录目录在受限环境下可能无法创建：Python 侧建目录失败会直接以退出码 `6` 退出，请换一个可写目录或预先创建 `<seed>` 目录。

## 测试

按需运行，不影响正常使用（首次运行前请先构建过）：

```powershell
pwsh -NoProfile -File scripts\test.ps1 -Suite static
pwsh -NoProfile -File scripts\test.ps1 -Suite unit
pwsh -NoProfile -File scripts\test.ps1 -Suite functional
```

- `static`：静态红线与隔离断言（R1~R8 + V1~V5 / U1~U6）。
- `unit`：Rust 桥接单元/集成测试。
- `functional`：真实整局、HTTP/WS 服务检查、快照恢复与复盘对账等（耗时较长）。
- 引擎压测（默认 10000 局，可加 `-Games` 减小）：

```powershell
pwsh -NoProfile -File scripts\stress_engine.ps1
pwsh -NoProfile -File scripts\stress_engine.ps1 -Games 100
```

## 注意

- `vendor/riichi-mahjong` 是只读第三方引擎，**不要修改**。
- 不要自行实现规则判定或算番：所有裁决由引擎承担。
