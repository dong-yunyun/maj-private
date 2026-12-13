//! MOD-001 引擎宿主库根（design-p2 §2.2 F-002）。
//!
//! 依赖方向：本 crate 依赖 `vendor/riichi-mahjong`；vendor 不得反向依赖本 crate。
//! 引擎对象（`Tile` / `Meld` / `SeatMap` …）不出桥接进程：对外只暴露字符串牌名、
//! 整数、布尔与数组（design-p2 §3.1）。

pub mod actparse;
pub mod clock;
pub mod driver;
pub mod errors;
pub mod invariants;
pub mod project;
pub mod protocol;
pub mod record_out;
pub mod snapshot;
pub mod wallgen;

pub use errors::BridgeError;
pub use invariants::{
    bump_seq, check_all, check_step, CheckTiming, InvariantFailure, InvariantReport, SeqCounter,
    INVARIANTS_I1_I6, INVARIANT_SOURCE,
};
pub use wallgen::{round_seed, tile_sequence, wall_from_seed, SplitMix64, WallError};
