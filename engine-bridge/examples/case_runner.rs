//! REQ-804 一致性用例独立运行器（F-028）。
//!
//! 输入固定牌山（2 字符/张、共 136 张），校验后驱动引擎打完一局（`--full-game`）；
//! 非法序列 / 牌张超 4 副本 → 打印 `WALL_INVALID` 并以非 0 退出。
//!
//! 运行：
//!     cargo run --example case_runner -- --wall-explicit data/cases/fixed_wall.txt --full-game

use std::env;
use std::fs;
use std::process;

use riichi_mahjong::core::GameMode;
use riichi_mahjong::engine::NextStep;
use riichi_mahjong::rules::{GameConfig, GameLength};
use riichi_bridge::driver::Driver;
use riichi_bridge::snapshot::digest;
use riichi_bridge::wallgen::wall_from_sequence;

fn usage() -> ! {
    eprintln!("usage: case_runner --wall-explicit <path> [--full-game]");
    process::exit(2);
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut wall_path: Option<String> = None;
    let mut full_game = false;
    let mut index = 1;
    while index < args.len() {
        match args[index].as_str() {
            "--wall-explicit" => {
                index += 1;
                if index >= args.len() {
                    usage();
                }
                wall_path = Some(args[index].clone());
            }
            "--full-game" => full_game = true,
            other => {
                eprintln!("unknown argument {other}");
                usage();
            }
        }
        index += 1;
    }
    let Some(path) = wall_path else { usage() };
    let text = fs::read_to_string(&path).unwrap_or_else(|error| {
        eprintln!("cannot read {path}: {error}");
        process::exit(2);
    });
    let sequence = text.trim();
    let mode = GameMode::FourPlayer;
    let wall = match wall_from_sequence(mode, sequence) {
        Ok(wall) => wall,
        Err(error) => {
            eprintln!("WALL_INVALID: {}", error.detail());
            process::exit(3);
        }
    };
    if !full_game {
        println!("case_runner: wall_ok chars={}", sequence.len());
        return;
    }

    let mut driver =
        Driver::new(GameConfig::majsoul(mode, GameLength::Hanchan)).expect("new engine");
    let mut steps = 0usize;
    let mut finished = false;
    for _ in 0..50_000 {
        match driver.next() {
            NextStep::AwaitWall { window_id } => {
                let outcome = driver.submit_wall(window_id, wall.clone());
                if outcome.status_str() != "accepted" {
                    eprintln!("WALL_INVALID: AwaitWall 回执为 {}", outcome.status_str());
                    process::exit(3);
                }
                steps += 1;
            }
            NextStep::Choose { .. } => {
                driver
                    .respond_one_window(|options| options.default_action())
                    .expect("default action must be legal");
                steps += 1;
            }
            NextStep::Finished => {
                finished = true;
                break;
            }
        }
    }
    if !finished {
        eprintln!("case_runner: game did not finish in 50000 steps");
        process::exit(4);
    }
    println!(
        "case_runner: full_game=finished steps={steps} digest={}",
        digest(driver.state())
    );
}
