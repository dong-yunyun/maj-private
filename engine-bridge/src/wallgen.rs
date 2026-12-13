//! 牌山生成（design-p2 §2.2 F-007 / IF-R06~R08 / D-P2-05）。
//!
//! PRNG 复刻 `vendor/riichi-mahjong/benches/algorithm_perf.rs:40-68` 的
//! `SplitMix64` + `below` + `shuffle`；**不沿用** `examples/engine_stress.rs:11-24` 的 LCG。
//! 不引入任何新依赖（纯 `u64` 运算）。

use riichi_mahjong::core::{GameMode, Tile, Wall};

const SPLITMIX_GOLDEN: u64 = 0x9e37_79b9_7f4a_7c15;
const SPLITMIX_MIX1: u64 = 0xbf58_476d_1ce4_e5b9;
const SPLITMIX_MIX2: u64 = 0x94d0_49bb_1331_11eb;

/// 牌山相关错误（映射 `WALL_INVALID`）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum WallError {
    /// 显式序列不是 136 张 / 含非法 token / 某牌超过 4 副本。
    InvalidSequence(String),
    /// 由引擎拒绝的牌山构造错误。
    Build(String),
}

impl WallError {
    pub const fn code(&self) -> &'static str {
        "WALL_INVALID"
    }

    pub fn detail(&self) -> String {
        match self {
            Self::InvalidSequence(detail) | Self::Build(detail) => detail.clone(),
        }
    }
}

impl std::fmt::Display for WallError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(&self.detail())
    }
}

impl std::error::Error for WallError {}

/// SplitMix64：与 `benches/algorithm_perf.rs` 同名同常量。
#[derive(Debug, Clone, Copy)]
pub struct SplitMix64 {
    state: u64,
}

impl SplitMix64 {
    pub const fn new(seed: u64) -> Self {
        Self { state: seed }
    }

    pub fn next_u64(&mut self) -> u64 {
        self.state = self.state.wrapping_add(SPLITMIX_GOLDEN);
        let mut z = self.state;
        z = (z ^ (z >> 30)).wrapping_mul(SPLITMIX_MIX1);
        z = (z ^ (z >> 27)).wrapping_mul(SPLITMIX_MIX2);
        z ^ (z >> 31)
    }

    /// `[0, upper)` 均匀取值；`upper == 0` 时返回 0（调用方保证不传 0）。
    pub fn below(&mut self, upper: u64) -> u64 {
        if upper == 0 {
            0
        } else {
            self.next_u64() % upper
        }
    }

    /// Fisher–Yates，自尾向头。
    pub fn shuffle<T>(&mut self, items: &mut [T]) {
        for i in (1..items.len()).rev() {
            let j = self.below(i as u64 + 1) as usize;
            items.swap(i, j);
        }
    }
}

/// IF-R06：`seed` + `mode` → 一副 fresh 136 张牌山。
pub fn wall_from_seed(seed: u64, mode: GameMode) -> Result<Wall, WallError> {
    let mut tiles: Vec<Tile> = mode.tile_set().tiles().collect();
    let mut rng = SplitMix64::new(seed);
    rng.shuffle(&mut tiles);
    Wall::new_for_mode(mode, &tiles).map_err(|error| WallError::Build(format!("{error:?}")))
}

/// IF-R07：由对局 seed 与局序号派生该局牌山 seed（确定性、无状态）。
pub fn round_seed(seed: u64, round_index: u16) -> u64 {
    let mut mixer = SplitMix64::new(seed ^ u64::from(round_index).wrapping_mul(SPLITMIX_GOLDEN));
    mixer.next_u64()
}

/// IF-R08：牌山 → 2 字符一张、共 272 字符的序列串。
pub fn tile_sequence(wall: &Wall, is_aka: impl Fn(Tile) -> bool) -> String {
    wall.to_tile_sequence(is_aka)
}

/// 显式序列注入（`source:"explicit"`）：长度、token、副本数全部校验后构造牌山。
pub fn wall_from_sequence(mode: GameMode, sequence: &str) -> Result<Wall, WallError> {
    let expected_chars = mode.wall_len() * 2;
    if sequence.len() != expected_chars {
        return Err(WallError::InvalidSequence(format!(
            "sequence has {} chars, expected {expected_chars} for {mode:?}",
            sequence.len()
        )));
    }
    Wall::from_tile_sequence(mode, sequence)
        .map_err(|error| WallError::InvalidSequence(format!("{error:?}")))
}
