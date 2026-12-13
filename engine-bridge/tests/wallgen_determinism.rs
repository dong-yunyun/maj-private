//! 牌山确定性：同 seed 同牌山、异 seed 异牌山、长度与牌型范围、`round_seed` 派生。

use riichi_mahjong::core::GameMode;
use riichi_bridge::wallgen::{round_seed, tile_sequence, wall_from_seed, SplitMix64};

const SEED: u64 = 0x6d61_686a_6f6e_6701;

#[test]
fn wall_001_same_seed_same_wall() {
    let a = wall_from_seed(SEED, GameMode::FourPlayer).unwrap();
    let b = wall_from_seed(SEED, GameMode::FourPlayer).unwrap();
    assert_eq!(a.tiles().len(), b.tiles().len());
    for (left, right) in a.tiles().iter().zip(b.tiles().iter()) {
        assert_eq!(left.id(), right.id(), "same seed must shuffle identically");
    }
}

#[test]
fn wall_002_different_seed_differs() {
    let a = wall_from_seed(SEED, GameMode::FourPlayer).unwrap();
    let b = wall_from_seed(SEED ^ 1, GameMode::FourPlayer).unwrap();
    let differs = a.tiles().iter().zip(b.tiles().iter()).any(|(l, r)| l.id() != r.id());
    assert!(differs, "different seeds must produce different walls");
}

#[test]
fn wall_003_length_and_copy_bounds() {
    let wall = wall_from_seed(SEED, GameMode::FourPlayer).unwrap();
    assert_eq!(wall.tiles().len(), GameMode::FourPlayer.wall_len());
    let mut per_type = [0u8; 34];
    for tile in wall.tiles() {
        per_type[tile.tile_type().index()] += 1;
    }
    assert!(per_type.iter().all(|count| *count == 4), "every type must have exactly 4 copies");
}

#[test]
fn wall_004_sequence_has_272_chars() {
    let wall = wall_from_seed(SEED, GameMode::FourPlayer).unwrap();
    let sequence = tile_sequence(&wall, |tile| tile.copy_index() == 0);
    assert_eq!(sequence.len(), 272, "136 tiles * 2 chars");
}

#[test]
fn wall_005_round_seed_is_deterministic_and_round_dependent() {
    let first = round_seed(SEED, 0);
    let again = round_seed(SEED, 0);
    let later = round_seed(SEED, 1);
    assert_eq!(first, again, "round_seed must be pure");
    assert_ne!(first, later, "different round_index must derive a different seed");
}

#[test]
fn wall_006_splitmix64_is_stable() {
    // 同一 seed 两次取值必须一致（PRNG 自身确定性）。
    let mut a = SplitMix64::new(SEED);
    let mut b = SplitMix64::new(SEED);
    for _ in 0..8 {
        assert_eq!(a.next_u64(), b.next_u64());
    }
}

#[test]
fn wall_007_explicit_sequence_round_trip() {
    // 牌山序列是**牌型级**编码（`0m/0p/0s` 表示赤五，重建时副本索引按规则重排），
    // 契约是「牌型序列一致」，不是「物理副本 id 一致」。
    let wall = wall_from_seed(SEED, GameMode::FourPlayer).unwrap();
    let sequence = tile_sequence(&wall, |tile| tile.copy_index() == 0);
    let rebuilt = riichi_bridge::wallgen::wall_from_sequence(GameMode::FourPlayer, &sequence).unwrap();
    assert_eq!(rebuilt.tiles().len(), wall.tiles().len());
    for (left, right) in wall.tiles().iter().zip(rebuilt.tiles().iter()) {
        assert_eq!(
            left.tile_type(),
            right.tile_type(),
            "explicit sequence must round-trip tile types"
        );
    }
}

#[test]
fn wall_008_bad_sequence_is_rejected() {
    let err = riichi_bridge::wallgen::wall_from_sequence(GameMode::FourPlayer, "1m2m").unwrap_err();
    assert_eq!(err.code(), "WALL_INVALID");
}
