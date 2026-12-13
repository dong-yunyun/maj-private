//! 性能探针（F-026）：牌山生成、每步校验、`for_seat` 冒烟。
//!
//! 批次 1 覆盖：牌山生成吞吐、`check_all` 吞吐、`EventTracker::for_seat` 构造。
//! 向听/算番吞吐在批次 2 接入（需先锁定 `algorithm::shanten`/`scoring` 的入口签名）。

use std::time::Instant;

use riichi_mahjong::core::GameMode;
use riichi_mahjong::engine::{EventTracker, NextStep};
use riichi_mahjong::rules::{GameConfig, GameLength};
use riichi_bridge::driver::Driver;
use riichi_bridge::invariants::check_all;
use riichi_bridge::wallgen::{round_seed, wall_from_seed};

fn main() {
    println!("=== speed_probe ===");

    let iterations = 2_000usize;

    let started = Instant::now();
    for index in 0..iterations {
        let seed = round_seed(0x2026_1214, (index % 64) as u16);
        let _ = wall_from_seed(seed, GameMode::FourPlayer).expect("wall");
    }
    let wall_us = started.elapsed().as_micros() as u64;
    println!(
        "wallgen          = {iterations} walls in {:.2} ms (mean {:.2} µs/wall)",
        wall_us as f64 / 1000.0,
        wall_us as f64 / iterations as f64
    );

    // 走到一个可校验的局面，然后重复全量校验。
    let config = GameConfig::majsoul(GameMode::FourPlayer, GameLength::Hanchan);
    let mut driver = Driver::new(config.clone()).expect("engine");
    let NextStep::AwaitWall { window_id } = driver.next() else { panic!("expected AwaitWall") };
    let wall = wall_from_seed(round_seed(0x2026_1214, 0), GameMode::FourPlayer).expect("wall");
    let _ = driver.submit_wall(window_id, wall);
    let _ = driver.respond_one_window(|options| options.default_action());

    let state = driver.state().clone();
    let loops = 20_000usize;
    let started = Instant::now();
    for _ in 0..loops {
        let report = check_all(&state);
        std::hint::black_box(report);
    }
    let check_us = started.elapsed().as_micros() as u64;
    println!(
        "check_all        = {loops} runs in {:.2} ms (mean {:.3} µs/run)",
        check_us as f64 / 1000.0,
        check_us as f64 / loops as f64
    );

    let started = Instant::now();
    for seat_index in 0..4 {
        let seat = riichi_mahjong::core::Seat::from_index_in(seat_index, GameMode::FourPlayer).unwrap();
        let tracker = EventTracker::for_seat(config.clone(), seat).expect("tracker for seat");
        std::hint::black_box(tracker);
    }
    println!("for_seat         = 4 trackers in {:?}", started.elapsed());

    println!("speed_probe: PASS");
}
