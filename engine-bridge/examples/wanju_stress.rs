//! 万局压测（F-025 / ESC-001 / Q-006 证据）。
//!
//! **口径（ESC-005 裁决）**：`basis=round`，即「单局」= **一个 round**（不是整场半庄），
//! 门槛 `threshold_us=2000`。同时打印 `per_game`（整场半庄）以保持口径透明。
//!
//! 输出：per_round / per_game 的 mean·p50·p95·max、I1~I6 逐项真实 µs（纳秒计时折算）、
//! 0 次不变量失败（任一失败即以非 0 退出）。
//!
//! 用法：`cargo run --release --example wanju_stress -- --games 10000`

use std::time::Instant;

use riichi_mahjong::core::GameMode;
use riichi_mahjong::engine::NextStep;
use riichi_mahjong::rules::{GameConfig, GameLength};
use riichi_bridge::clock::Quantiles;
use riichi_bridge::driver::{Driver, SubmitOutcome};
use riichi_bridge::invariants::{InvariantReport, INVARIANTS_I1_I6};
use riichi_bridge::wallgen::{round_seed, wall_from_seed};

const MAX_STEPS_PER_GAME: usize = 200_000;
const THRESHOLD_US: u64 = 2_000;

fn parse_games() -> usize {
    let args: Vec<String> = std::env::args().collect();
    if let Some(position) = args.iter().position(|arg| arg == "--games") {
        if let Some(value) = args.get(position + 1).and_then(|raw| raw.parse::<usize>().ok()) {
            return value.max(1);
        }
    }
    200
}

fn elapsed_us(started: Instant) -> u32 {
    u32::try_from(started.elapsed().as_micros()).unwrap_or(u32::MAX)
}

struct Tally {
    per_item: [Quantiles; 6],
    item_total_ns: [u64; 6],
    steps: u64,
    failures: usize,
    worst: Option<String>,
}

impl Tally {
    fn new(games: usize) -> Self {
        Self {
            per_item: std::array::from_fn(|_| Quantiles::with_capacity(games * 64)),
            item_total_ns: [0; 6],
            steps: 0,
            failures: 0,
            worst: None,
        }
    }

    fn record(&mut self, report: &InvariantReport) {
        self.steps += 1;
        for index in 0..6 {
            // 用纳秒原值，避免 µs 截断把 sub-µs 项压成 0（批次 1 实测缺陷）。
            let ns = report.nanos[index];
            self.per_item[index].push(u32::try_from(ns).unwrap_or(u32::MAX));
            self.item_total_ns[index] += ns;
        }
        if !report.ok() {
            self.failures += 1;
            if self.worst.is_none() {
                self.worst = report.detail.clone();
            }
        }
    }

    fn drain(&mut self, driver: &mut Driver) {
        for report in driver.take_reports() {
            self.record(&report);
        }
    }

    fn per_step_us(&self, index: usize) -> f64 {
        if self.steps == 0 {
            return 0.0;
        }
        self.item_total_ns[index] as f64 / self.steps as f64 / 1_000.0
    }
}

fn main() {
    let games = parse_games();
    println!("=== wanju_stress: games={games} basis=round threshold_us={THRESHOLD_US} ===");
    println!("（per_round 为判据口径；per_game 为整场半庄，仅作口径透明保留）");

    let mut per_round = Quantiles::with_capacity(games * 16);
    let mut per_game = Quantiles::with_capacity(games);
    let mut tally = Tally::new(games);
    let mut finished_games = 0usize;
    let mut failed_games = 0usize;

    for game in 0..games {
        let seed = 0x6d61_686a_6f6e_6701 ^ (game as u64).wrapping_mul(0x9e37_79b9_7f4a_7c15);
        let game_started = Instant::now();
        let config = GameConfig::majsoul(GameMode::FourPlayer, GameLength::Hanchan);
        let mut driver = match Driver::new(config) {
            Ok(driver) => driver,
            Err(error) => {
                println!("[game {game}] engine new failed: {error:?}");
                failed_games += 1;
                continue;
            }
        };

        let mut round_index = 0u16;
        let mut round_started: Option<Instant> = None;
        let mut failed = false;
        let mut steps = 0usize;

        loop {
            steps += 1;
            if steps > MAX_STEPS_PER_GAME {
                println!("[game {game}] step overflow (> {MAX_STEPS_PER_GAME})");
                failed = true;
                break;
            }
            match driver.next() {
                NextStep::AwaitWall { window_id } => {
                    // 上一 round 到此结束。
                    if let Some(started) = round_started.take() {
                        per_round.push(elapsed_us(started));
                    }
                    let wall = match wall_from_seed(round_seed(seed, round_index), GameMode::FourPlayer) {
                        Ok(wall) => wall,
                        Err(error) => {
                            println!("[game {game}] wall error: {}", error.detail());
                            failed = true;
                            break;
                        }
                    };
                    round_index = round_index.saturating_add(1);
                    let outcome = driver.submit_wall(window_id, wall);
                    tally.drain(&mut driver);
                    if let SubmitOutcome::Rejected { reason, .. } = outcome {
                        println!("[game {game}] wall not accepted: {reason:?}");
                        failed = true;
                        break;
                    }
                    round_started = Some(Instant::now());
                }
                NextStep::Choose { .. } => {
                    if let Err(error) = driver.respond_one_window(|options| options.default_action()) {
                        println!("[game {game}] window error: {error}");
                        failed = true;
                        break;
                    }
                    tally.drain(&mut driver);
                }
                NextStep::Finished => {
                    if let Some(started) = round_started.take() {
                        per_round.push(elapsed_us(started));
                    }
                    break;
                }
            }
        }

        per_game.push(elapsed_us(game_started));
        if failed {
            failed_games += 1;
            continue;
        }
        if driver.is_finished() {
            finished_games += 1;
        }
    }

    let round_stats = per_round.snapshot();
    let game_stats = per_game.snapshot();
    println!("games            = {games}");
    println!("finished_games   = {finished_games}");
    println!("failed_games     = {failed_games}");
    println!("rounds           = {}", round_stats.count);
    println!("invariant_steps  = {}", tally.steps);
    println!("--- 口径：basis=round threshold_us={THRESHOLD_US} ---");
    println!(
        "per_round_us     = mean {} | p50 {} | p95 {} | max {}",
        round_stats.mean, round_stats.p50, round_stats.p95, round_stats.max
    );
    println!("per_round_ms     = mean {:.3}", round_stats.mean as f64 / 1000.0);
    println!(
        "per_game_us      = mean {} | p50 {} | p95 {} | max {}",
        game_stats.mean, game_stats.p50, game_stats.p95, game_stats.max
    );
    println!("per_game_ms      = mean {:.3}", game_stats.mean as f64 / 1000.0);
    println!("--- I1~I6 逐项（纳秒计时折算的真实每步均值 µs / 合计 µs）---");
    let mut sum_us = 0.0f64;
    for (index, item) in INVARIANTS_I1_I6.iter().enumerate() {
        let stats = tally.per_item[index].snapshot();
        let mean = tally.per_step_us(index);
        sum_us += mean;
        println!(
            "{item}: per_step_mean {mean:.4} µs | p50 {} ns | p95 {} ns | total {:.3} µs",
            stats.p50,
            stats.p95,
            tally.item_total_ns[index] as f64 / 1000.0
        );
    }
    println!("I1~I6 per_step_sum = {sum_us:.4} µs");
    println!(
        "Q-006 判据（basis=round）：per_round mean {:.3} ms {} threshold 2.000 ms",
        round_stats.mean as f64 / 1000.0,
        if round_stats.mean < THRESHOLD_US { "<" } else { ">=" }
    );
    if let Some(detail) = &tally.worst {
        println!("first_invariant_failure = {detail}");
    }

    if failed_games > 0 || tally.failures > 0 || finished_games != games {
        eprintln!(
            "wanju_stress: FAILED (failed_games={failed_games}, invariant_failures={}, finished={finished_games}/{games})",
            tally.failures
        );
        std::process::exit(1);
    }
    println!("wanju_stress: PASS (0 invariant failures)");
}
