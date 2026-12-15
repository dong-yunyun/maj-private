# 待做事项

> 记录尚未排期/暂不修改的问题。代码保持现状，后续排期时按条处理。

## 网页界面与交互

### 1. 手牌与摸牌区不能像牌块一样选中出牌，动作栏重复显示一排「打 X」按钮
- 状态：待做（2026-12-15 记录；按需求提出人要求先记录，不改代码）
- 现象：
  - 自己回合时底部动作栏出现一整排「打 6m / 打 2p / …」按钮；
  - 点击手牌只高亮选中，不能通过「选中 → 出牌」提交；摸牌区的牌块没有绑定点击，无法像手牌区一样选中；
  - 新摸的牌显示在右侧摸牌区，但对应的「打 2m」按钮按引擎动作顺序排在最左，看起来与牌面顺序不一致。
- 原因：
  - `web/js/actions.js` 的 `buildActions` 把 `options.actions` 全部渲染为按钮，其中包含每个可出牌的 `dahai <tile>` 动作，动作按钮栏由 `options.actions` 的 `dahai` 项铺满；
  - 手牌来自 `view.hand`（按手牌显示顺序），新摸牌单独来自 `view.drawn` 并显示在右侧摸牌区；而 `options.actions` 的顺序是引擎合法动作顺序（按牌型等排序，且把摸牌与手牌动作混在同一列表），二者并不保证一致；
  - `web/index.html` 的选牌逻辑只遍历 `#hand-tiles .tile`，没有包含 `#drawn-tile .tile`；且点击只调用 `toggleToken` 高亮，没有统一的「选中 → 提交出牌」入口。
- 期望行为（待排期）：
  - 手牌区和摸牌区的牌块都支持点击选中并高亮（共用同一套选中态；按具体牌块/位置选中，避免同 token 的多张牌同时被高亮；摸牌区同样可选中）；
  - 选中后按 `Enter` 或点击统一的「出牌」入口提交 `dahai <选中牌的 token>`；选中摸牌区的牌即摸切；当前没有合法 `dahai` 动作时不动作；
  - 动作栏不再为每张手牌铺一排 `dahai` 按钮，只保留/提供一个统一的「出牌」入口与其它动作按钮（碰/吃/杠/立直/自摸/荣和/过等）；
  - 保留并适配键盘 `1~9` 选牌、`Enter` 确认、`Space` 摸切/跳过、`r` 立直；
  - 相关前端测试与真实浏览器冒烟同步更新。
- 涉及文件（预估）：`web/index.html`、`web/js/actions.js`、`web/js/board.js`、`web/css/layout.css`（少量）、`tests/batch5_checks.py`。

### 2. 看不到别家打出的牌（四家牌河缺失）
- 状态：待做（原因已查明，暂不修改）
- 现象：顶栏余牌减少、动作栏出现「碰/过」说明他家刚打了牌，但中央牌河和三家区域都显示不出他家的牌河，只显示自己的弃牌。
- 原因：`engine-bridge/src/project.rs` 的 `discards` 只投影了观察者自己的 `me.discards`（平铺数组），计划书规定的是四家牌河数组（`[Vec<String>; 4]`）；`melds_public` 只含四家副露，设计中的 `event` 下行帧尚未实现，前端 `board.js` 只能渲染 `view.discards`。22 字段的名称/数量不变，属于 `discards` 形状偏离原计划。
- 修复方向：把桥接投影的 `discards` 改成四家嵌套数组，同步更新 `src/rimj/session/match.py` 的 recheck 取自家牌河方式、前端 `board.js` 渲染四家牌河、测试样例与断言；或在契约评审后改走事件帧方案。

### 3. 赤宝牌（赤五）在实时界面没有红色标记
- 状态：待做（2026-12-15 记录；按需求提出人要求先记录，不改代码）
- 现象：实时页面摸到赤五时看起来与普通五相同（无红色文字、右下角无红点）；只有 `web/selftest.html` 里用 `{ aka: true }` 手工构造的示例能显示赤宝牌样式。
- 样式现状：`web/css/tiles.css` 里 `.tile.aka { color: var(--aka-ink); }`（`--aka-ink: #c0392b`）把牌面文字变红，`.tile.aka::before` 在右下角画红点；底色仍是 `#F5F2E8`，不是整张牌变红。
- 原因：`engine-bridge/src/project.rs` 用 `tile_name(tile.tile_type())` 序列化牌面，赤五与普通五都输出 `5m`/`5p`/`5s`，视图与动作串里没有 aka 标记；`web/js/board.js` 的 `renderView` 渲染手牌/摸牌/牌河/副露时也没有传 `aka: true`。也就是样式有定义，但 `aka` 信息没有从桥接传到前端。
- 修复方向：在桥接投影中保留赤五标识（例如用 `0m`/`0p`/`0s` 约定或单独的 aka 标记/字段），同步 `web/js/board.js` 在渲染时传 `aka: true`、更新 `tests/` 中相关样例与断言；注意 `PlayerViewV1` 22 字段契约与 `tests/isolation/check_static.py` 的字段白名单/测试。

### 4. 其它已知界面/协议缺口（此前排查发现，待排期）
- `src/rimj/server/ws_server.py` 未处理上行 `replay_seek`、`hint` 帧；前端 `actions.js` 会发送但服务端静默忽略，复盘时间轴 `[n/N]` 也没有被真实数据喂过。
- 设计 IF-W05 的 `end` 帧形状与 `src/rimj/main.py` 实际下发字段不一致。
- 跟随视角的 `masked` 占位没有在界面上按 `concealed_count` 渲染牌背，仅显示遮蔽文案。
- 22 字段契约没有他家牌河、自家立直/振听标记（部分字段可读但 UI 未全部展示）、向听/待牌/巡目（`turn` 是行动座位号，不是巡目）；需改契约或调整验收口径。
- 设计文档 F-081 的 `web/app.js`、F-085/DTC-042 的 `selftest.html?case=layout` 与实际实现（多 JS 文件 + 内联脚本）漂移，`selftest.html` 没有真实九区重叠检查。
- 前端验证仍以源码静态断言为主，快捷键/点击链路缺少浏览器级自动化用例（目前是静态断言 + headless 截图/人工冒烟）。

### 5. 复盘/观战全知视角与时间轴未实现（前期未登记为“不做”）

- 状态：待做（2026-12-15 记录；前期无“不做”决定，属于遗漏未实现）
- 需求依据：澄清件 REQ-701（P0：跟随/上帝/复盘三模式，复盘为已结束对局**全可见**只读）、REQ-703、REQ-704；设计 `docs/REQ-20261214-001/design-p2.md` 定义 `GodViewV1`（22 字段 + 四家 `hand` + 真实 `wall_remaining`，仅观战/复盘）、桥接 `IF-R10 god_view`、前端上行 `IF-W11 replay_seek`。
- 当前实现：
  - `engine-bridge/src` 未实现 `god_view` / `GodViewV1`；
  - `src/rimj/server/ws_server.py::_on_mode` 对 `mode=replay` 只返回 `spectator.replay({})`（空 view），没有加载历史对局或推送步进视图；`on_text` 未处理上行 `replay_seek`、`hint`；
  - 前端 `web/js/spectator.js` 的“复盘”按钮只改横幅并发送 `mode` 帧；时间轴 `[n/N]` 没有被真实数据喂过；
  - HTTP `GET /replay/<seed>?step=n` 有真实重放，但 `engine-bridge/src/main.rs:466-469` 固定取座位 0（东家）的 `PlayerViewV1`（只含该座位视角），不是四家全知；前端也没有消费该接口。
- 前期记录情况：
  - 需求与设计把它列为范围内（非“不做”）；
  - `docs/REQ-20261214-001/env-facts.md:369` 记录了“上帝视角让座 / 复盘只读视图的端到端用例未覆盖”；
  - `docs/REQ-20261214-001/test-report.md` 的 G-01/G-02 只记录了真实浏览器渲染/布局无自动化并交由提出人人工走查；
  - `docs/REQ-20261214-001/ga.md` 的“已知限制”没有列出本项缺口；
  - 本条目是后续补记。
- 修复方向：实现 `GodViewV1`/`god_view` 或等价的全知复盘投影；WS 侧支持 `replay_seek` 并加载历史记录逐步推送视图（或前端消费 HTTP `/replay/<seed>?step=n`）；补 `replay_seek`/时间轴/三模式的端到端测试与真实浏览器冒烟。

### 6. 白板（z5）显示「白」字，应为空白牌面

- 状态：待做（2026-12-15 记录；按当前“只记录不改”处理）
- 现象：游戏里白板渲染出「白」字；按用户预期白板应是一张没有字的空白牌面，不需要写「白」。
- 原因：`web/css/tiles.css` 的 `.tile.z5::after { content: "白"; }` 把白板画成了文字；`web/js/board.js` 的 `tileElement` 对 `z5` 仍加 class `z5`，所以 `::after` 生效。
- 修复方向：把白板样式改成空白牌面（例如 `.tile.z5::after { content: ""; }`，可保留底色/边框，或给 `.tile.z5` 单独空白样式）；同步检查 `web/selftest.html` 的白板显示；注意 `tests/batch5_checks.py` 目前要求 `.tile.z5::after` 选择器存在，保留该选择器、只改 `content` 即可避免破坏既有断言。

### 7. 人类计时改为雀魂式思考时间池，并显眼、每秒刷新剩余时间

- 状态：待做（2026-12-15 记录；需求提出人要求先记录，不改代码）
- 目标规则（需求提出人确认的雀魂式口径）：
  - 每局配牌时，每位玩家重置基础思考时间 20 秒；局内跨巡累计保留，不跨局/本场继承；
  - 庄家开局第一次摸牌后的首打：20 + 6 = 26 秒（在 20 秒基础上加 6 秒）；
  - 其他玩家及所有人后续每次自己的摸牌后决策：在当前剩余时间上 +5 秒（即基础 20 秒 + 5 秒口径）；
  - 鸣牌后的打牌不额外 +5 秒，沿用当前剩余时间池；立直宣言、和牌/跳过等与当次手番共用同一时间池；碰/吃/杠/和/跳过等响应不单独重置时间，按当前剩余思考时间扣减；
  - 优先消耗加的时间，之后继续消耗基础 20 秒；每次消耗后的剩余时间保留到后续决策并显示为“剩余决策时间”；
  - 时间耗尽时自动执行（摸切/跳过等）。
- UI 要求：剩余决策时间要放到显眼位置并放大字号（当前只有小横幅“剩余 30 秒”），且必须**每秒准时刷新**；建议服务端在人类等待决策期间按秒下发剩余时间（沿用/扩展 `hint` 帧），前端同时按 `deadline_ms`/`remaining_ms` 显示，避免只在单个 270 秒节点提示一次。
- 当前实现差异：`src/rimj/session/human.py`/`match.py`/`timers.py` 目前是 ESC-002 固定真人 300 秒、270 秒提示一次；与上述雀魂式时间池不同。改为该口径需要按变更流程修订澄清/设计/测试中的冻结计时口径，并同步断线重连、暂停、超时自动动作与相关测试。
- 涉及文件（预估）：`src/rimj/session/human.py`、`src/rimj/session/match.py`、`src/rimj/session/timers.py`、`src/rimj/server/ws_server.py`（如需新帧/字段）、`src/rimj/view/ui_model.py`、`web/js/actions.js`、`web/index.html`、`web/css/layout.css`、`tests/` 中网关/计时/前端断言。
