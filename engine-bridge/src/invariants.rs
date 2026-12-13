//! REQ-105 每步 I1~I6 全量校验的**唯一实现**（design-p2 §2.2 F-006 / §3.2 / §12.5 R3）。
//!
//! 约束（R3）：`INVARIANTS_I1_I6` / `check_all` / `InvariantReport` / `InvariantFailure` /
//! `CheckTiming` / `INVARIANT_SOURCE` 六个符号**只允许出现在本文件**；`rimj/**` 不得出现，
//! Python 侧只能有 `recheck_*`（R4）。
//!
//! 语义（D-P2-02）：仅 `status ∈ {accepted, locked}` 时产出 `invariant{}`，各使 `seq` +1；
//! `rejected` 不校验、不推 `seq`。`failed != null` ⇒ 该步不落地、会话转 `Failed`。
//!
//! 六项全跑，**不短路、不早退**（WB-039）：`failed` 取首个失败项，`detail` 累积所有失败证据。

use std::time::Instant;

use riichi_mahjong::core::{GameMode, SeatMap, Tile};
use riichi_mahjong::engine::{
    ActionTurn, GameStage, GameState, Phase, PlayerState, ResponseSource, RoundPlay,
};
use serde::Serialize;

/// 六项不变量的规范顺序。
pub const INVARIANTS_I1_I6: [&str; 6] = ["I1", "I2", "I3", "I4", "I5", "I6"];

/// `invariant{}` 的 `source` 字段取值。
pub const INVARIANT_SOURCE: &str = "engine-bridge";

/// 逐项耗时（µs），序列化为 `{"I1":..,..,"I6":..}`。
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize)]
pub struct CheckTiming {
    #[serde(rename = "I1")]
    pub i1: u32,
    #[serde(rename = "I2")]
    pub i2: u32,
    #[serde(rename = "I3")]
    pub i3: u32,
    #[serde(rename = "I4")]
    pub i4: u32,
    #[serde(rename = "I5")]
    pub i5: u32,
    #[serde(rename = "I6")]
    pub i6: u32,
}

impl CheckTiming {
    pub fn get(&self, index: usize) -> u32 {
        match index {
            0 => self.i1,
            1 => self.i2,
            2 => self.i3,
            3 => self.i4,
            4 => self.i5,
            _ => self.i6,
        }
    }

    pub fn set(&mut self, index: usize, us: u32) {
        match index {
            0 => self.i1 = us,
            1 => self.i2 = us,
            2 => self.i3 = us,
            3 => self.i4 = us,
            4 => self.i5 = us,
            _ => self.i6 = us,
        }
    }

    /// 六项耗时之和（µs）：即本步校验的总开销。
    pub fn total(&self) -> u32 {
        self.i1 + self.i2 + self.i3 + self.i4 + self.i5 + self.i6
    }
}

/// 单次失败的证据。
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct InvariantFailure {
    /// `"I1"`..`"I6"`
    pub item: &'static str,
    pub detail: String,
}

/// 一次全量校验的报告，直接对应 `invariant{}` 载荷（§3.2）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct InvariantReport {
    pub source: &'static str,
    pub seq: u32,
    pub checked: [&'static str; 6],
    pub failed: Option<&'static str>,
    pub detail: Option<String>,
    pub us: CheckTiming,
    /// 纳秒级原始计时（**不进协议**：`us` 才是 §3.2 契约字段）。
    ///
    /// 批次 1 实测（EV-022/EV-023）：单项校验常在 1 µs 以下，`as_micros()` 截断后
    /// 逐项 `us` 大量为 0，无法支撑 ESC-001 的分项归因。故内部按纳秒累计，
    /// `us` 由纳秒**向上取整**得到，本字段供压测/探针取真实值。
    #[serde(skip)]
    pub nanos: [u64; 6],
}

impl InvariantReport {
    pub fn ok(&self) -> bool {
        self.failed.is_none()
    }

    /// 全部失败项（`failed` 只保留首个，证据在 `detail` 中以 `Ix: …` 累积）。
    pub fn is_fatal(&self) -> bool {
        self.failed.is_some()
    }
}

/// `invariant.seq` 计数器：与「`accepted + locked` 次数」恒等（D-P2-02）。
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct SeqCounter {
    seq: u32,
}

impl SeqCounter {
    pub const fn new() -> Self {
        Self { seq: 0 }
    }

    /// 推进一步并返回新 `seq`；**只允许**在 `accepted` / `locked` 路径调用。
    pub fn bump_seq(&mut self) -> u32 {
        self.seq += 1;
        self.seq
    }

    pub const fn current(&self) -> u32 {
        self.seq
    }
}

/// IF-R05：自由函数形态的 `seq` 推进。
pub fn bump_seq(counter: &mut SeqCounter) -> u32 {
    counter.bump_seq()
}

/// 全量校验（`seq` 由调用方提供；供测试与离线复算使用）。
pub fn check_all(state: &GameState) -> InvariantReport {
    check_all_with_seq(state, 0)
}

/// 一步的校验：推进 `seq` 后全量执行。
pub fn check_step(state: &GameState, counter: &mut SeqCounter) -> InvariantReport {
    let seq = bump_seq(counter);
    check_all_with_seq(state, seq)
}

/// 六项全跑，逐项计时；不短路。
pub fn check_all_with_seq(state: &GameState, seq: u32) -> InvariantReport {
    let mut us = CheckTiming::default();
    let mut first: Option<&'static str> = None;
    let mut evidence: Vec<String> = Vec::new();
    let mut nanos = [0u64; 6];

    for (index, check) in CHECKS.iter().enumerate() {
        let started = Instant::now();
        let outcome = check(state);
        let elapsed_ns = u64::try_from(started.elapsed().as_nanos()).unwrap_or(u64::MAX);
        nanos[index] = elapsed_ns;
        // 向上取整到 µs：保证 sub-µs 的项不会退化成 0（批次 1 实测缺陷）。
        us.set(index, u32::try_from(elapsed_ns.div_ceil(1_000)).unwrap_or(u32::MAX));
        if let Some(detail) = outcome {
            let item = INVARIANTS_I1_I6[index];
            if first.is_none() {
                first = Some(item);
            }
            evidence.push(format!("{item}: {detail}"));
        }
    }

    InvariantReport {
        source: INVARIANT_SOURCE,
        seq,
        checked: INVARIANTS_I1_I6,
        failed: first,
        detail: if evidence.is_empty() { None } else { Some(evidence.join("; ")) },
        us,
        nanos,
    }
}

type CheckFn = fn(&GameState) -> Option<String>;

/// 六项判定的规范顺序（与 `INVARIANTS_I1_I6` 一一对应）。
const CHECKS: [CheckFn; 6] = [check_i1, check_i2, check_i3, check_i4, check_i5, check_i6];

/// (牌山, 各家状态, 阶段)，仅在 `InRound(Playing)` 时可用。
fn playing(state: &GameState) -> Option<(&riichi_mahjong::core::Wall, &SeatMap<PlayerState>, &Phase)> {
    match &state.stage {
        GameStage::InRound(round) => match &round.play {
            RoundPlay::Playing { wall, players, phase, .. } => Some((wall, players, phase)),
            RoundPlay::AwaitWall => None,
        },
        GameStage::Finished(_) => None,
    }
}

/// 把「摸到但尚未入手的牌」从阶段里取出（引擎把它挂在 phase 上而非手牌里）。
///
/// 依据：`vendor/.../record/projection.rs:189-205` 的 `held_draw`（同名同义，厂商侧为私有
/// 函数，故在此按同一口径复述；这是**读取**语义而非第二套校验实现）。
fn held_draw(phase: &Phase) -> Option<(riichi_mahjong::core::Seat, Tile)> {
    match phase {
        Phase::Action(action) => match action.turn {
            ActionTurn::AfterDraw { drawn_tile, .. } => Some((action.window.seat, drawn_tile)),
            ActionTurn::AfterCall { .. } => None,
        },
        Phase::Response(response) => match response.source {
            ResponseSource::Kan { seat, drawn_tile, .. }
            | ResponseSource::Kita { seat, drawn_tile, .. } => Some((seat, drawn_tile)),
            ResponseSource::Discard { .. } => None,
        },
        _ => None,
    }
}

/// 场上一张牌的去向：手牌 + 副露 + 牌河（**不含被鸣走的**）+ 北拔 + 手上的摸牌。
///
/// 被鸣的河牌 `called_by.is_some()` 仍留在牌河原位（`core/discard.rs:20` 明文保证），
/// 但其实体已进入鸣牌者的副露，故统计时必须排除，否则每次鸣牌都会重复计 1 张。
fn in_play_tiles(players: &SeatMap<PlayerState>, held: Option<Tile>) -> (usize, [u16; 34]) {
    let mut total = 0usize;
    let mut per_type = [0u16; 34];
    let mut count = |tile: Tile| {
        total += 1;
        per_type[tile.tile_type().index()] += 1;
    };
    for player in players.values() {
        for tile in player.hand.tiles() {
            count(*tile);
        }
        for meld in player.melds.as_slice() {
            for tile in meld.all_tiles() {
                count(tile);
            }
        }
        for discard in player.discards.as_slice() {
            if discard.called_by.is_none() {
                count(discard.tile);
            }
        }
        for tile in player.kita.as_slice() {
            count(*tile);
        }
    }
    if let Some(tile) = held {
        count(tile);
    }
    (total, per_type)
}

/// I1 点数守恒：`Σ points + 供托 = 起配点 × 人数`。
fn check_i1(state: &GameState) -> Option<String> {
    let mode = state.config.mode;
    let expected = i64::from(state.config.starting_points) * mode.player_count() as i64;
    let sum: i64 = state.points.values().map(|p| i64::from(*p)).sum();
    let sticks = i64::from(state.riichi_sticks.points());
    let actual = sum + sticks;
    if actual == expected {
        None
    } else {
        Some(format!(
            "points_sum={sum} sticks={sticks} total={actual} expected={expected} mode={mode:?}"
        ))
    }
}

/// I2 牌数：牌山长度符合模式，且「已离开牌山的张数」==「场上张数」。
fn check_i2(state: &GameState) -> Option<String> {
    let Some((wall, players, phase)) = playing(state) else {
        return None;
    };
    let mode = state.config.mode;
    let mut problems = Vec::new();

    let wall_len = wall.tiles().len();
    if wall_len != mode.wall_len() {
        problems.push(format!("wall_len={wall_len} expected={}", mode.wall_len()));
    }

    // 已取出的张数 = 活牌山已推进 + 王牌已摸（rinshan）
    let initial_back = mode.wall_len().saturating_sub(1);
    let live_drawn = wall.front();
    let rinshan_drawn = initial_back.saturating_sub(wall.back());
    let consumed = live_drawn + rinshan_drawn;

    let held = held_draw(phase).map(|(_, tile)| tile);
    let (accounted, _) = in_play_tiles(players, held);
    if accounted != consumed {
        problems.push(format!(
            "consumed={consumed} (live={live_drawn}+rinshan={rinshan_drawn}) but in_play={accounted}"
        ));
    }

    if problems.is_empty() {
        None
    } else {
        Some(problems.join(", "))
    }
}

/// I3 每种牌不超过 4 张副本。
fn check_i3(state: &GameState) -> Option<String> {
    let Some((_, players, phase)) = playing(state) else {
        return None;
    };
    let held = held_draw(phase).map(|(_, tile)| tile);
    let (_, per_type) = in_play_tiles(players, held);
    let mut problems = Vec::new();
    for (index, count) in per_type.iter().enumerate() {
        if *count > 4 {
            problems.push(format!("type_index={index} copies={count}"));
        }
    }
    if problems.is_empty() {
        None
    } else {
        Some(problems.join(", "))
    }
}

/// I4 手牌张数符合阶段：行动座位 14，其余 13（`Start`/`Draw`/`End` 不判定）。
fn check_i4(state: &GameState) -> Option<String> {
    let Some((_, players, phase)) = playing(state) else {
        return None;
    };
    // 行动座位 / 持摸牌的座位为 14，其余 13。`Start`/`End` 不判定（发牌与结算期张数在变）。
    let acting = match phase {
        Phase::Action(action) => Some(action.window.seat),
        Phase::Response(_) => held_draw(phase).map(|(seat, _)| seat),
        _ => return None,
    };
    let held_owner = held_draw(phase).map(|(seat, _)| seat);

    let mut problems = Vec::new();
    for (seat, player) in players.iter() {
        let held = usize::from(held_owner == Some(seat));
        let concealed = player.hand.len() + 3 * player.melds.len() + player.kita.len() + held;
        let expected = if Some(seat) == acting { 14 } else { 13 };
        if concealed != expected {
            problems.push(format!("seat={seat:?} tiles={concealed} expected={expected}"));
        }
    }
    if problems.is_empty() {
        None
    } else {
        Some(problems.join(", "))
    }
}

/// I5 副露结构合法：每组副露自身合法，且组数不超过 4。
fn check_i5(state: &GameState) -> Option<String> {
    let Some((_, players, _)) = playing(state) else {
        return None;
    };
    let mut problems = Vec::new();
    for (seat, player) in players.iter() {
        if player.melds.len() > 4 {
            problems.push(format!("seat={seat:?} melds={}", player.melds.len()));
        }
        for (index, meld) in player.melds.as_slice().iter().enumerate() {
            if let Err(error) = meld.validate() {
                problems.push(format!("seat={seat:?} meld[{index}] invalid: {error:?}"));
            }
        }
    }
    if problems.is_empty() {
        None
    } else {
        Some(problems.join(", "))
    }
}

/// I6 无非法状态组合：立直者门前清（暗杠允许）、且立直宣言有对应的打牌。
fn check_i6(state: &GameState) -> Option<String> {
    let Some((_, players, _)) = playing(state) else {
        return None;
    };
    let mut problems = Vec::new();
    for (seat, player) in players.iter() {
        if let riichi_mahjong::engine::RiichiState::Active { declaration, .. } = player.riichi {
            if player.melds.as_slice().iter().any(|meld| meld.is_open()) {
                problems.push(format!("seat={seat:?} riichi with open meld"));
            }
            if declaration > player.discards.len() {
                problems.push(format!(
                    "seat={seat:?} riichi declaration={declaration} discards={}",
                    player.discards.len()
                ));
            }
        }
    }
    if problems.is_empty() {
        None
    } else {
        Some(problems.join(", "))
    }
}

/// 供测试断言：某模式下牌山应有长度。
pub const fn wall_len_for(mode: GameMode) -> usize {
    mode.wall_len()
}
