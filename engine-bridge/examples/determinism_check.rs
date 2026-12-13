//! 同 `(seed, rules, actions)` 重放 100 次，输出 100 个状态摘要并断言全等。
//!
//! 改造自 `vendor/riichi-mahjong/examples/engine_stress.rs:129-138`（F-029）。

use riichi_mahjong::core::GameMode;
use riichi_mahjong::engine::NextStep;
use riichi_mahjong::rules::{GameConfig, GameLength};
use riichi_bridge::driver::Driver;
use riichi_bridge::snapshot::digest;
use riichi_bridge::wallgen::{round_seed, wall_from_seed};

const SEED: u64 = 0x0000_0000_2026_1214;
const REPLAYS: usize = 100;

fn play_once(seed: u64) -> String {
    let mut driver =
        Driver::new(GameConfig::majsoul(GameMode::FourPlayer, GameLength::Hanchan)).expect("new engine");
    for _ in 0..20_000 {
        match driver.next() {
            NextStep::AwaitWall { window_id } => {
                let wall = wall_from_seed(round_seed(seed, 0), GameMode::FourPlayer).expect("wall");
                let _ = driver.submit_wall(window_id, wall);
            }
            NextStep::Choose { .. } => {
                driver
                    .respond_one_window(|options| options.default_action())
                    .expect("default choice must be legal");
            }
            NextStep::Finished => break,
        }
    }
    digest(driver.state())
}

fn main() {
    println!("=== determinism_check: {REPLAYS} replays of seed={SEED} ===");
    let baseline = play_once(SEED);
    println!("baseline_digest = {baseline}");

    let mut mismatches = 0usize;
    for index in 0..REPLAYS {
        let digest = play_once(SEED);
        if digest != baseline {
            mismatches += 1;
            println!("[{index}] MISMATCH {digest}");
        }
    }

    println!("replays={REPLAYS} mismatches={mismatches}");
    assert_eq!(mismatches, 0, "same seed must reproduce identical state digest");
    println!("determinism_check: PASS");
}

const _: u64 = SEED;
