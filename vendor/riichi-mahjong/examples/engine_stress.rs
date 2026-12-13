//! 引擎压测：固定牌山完整对局、确定性与吞吐

use std::time::Instant;

use riichi_mahjong::core::{Action, GameMode, Response, Seat, Tile, Wall};
use riichi_mahjong::engine::{Choice, ChoiceOptions, Engine, GameMessage, NextStep, SubmitStatus};
use riichi_mahjong::rules::{GameConfig, GameLength};

const SEATS: [Seat; 4] = [Seat::EAST, Seat::SOUTH, Seat::WEST, Seat::NORTH];

struct Lcg(u64);

impl Lcg {
    fn new(seed: u64) -> Self {
        Lcg(seed.wrapping_mul(2862933555777941757).wrapping_add(3037000493))
    }
    fn next(&mut self) -> u64 {
        self.0 = self
            .0
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        self.0 >> 11
    }
}

fn build_wall(seed: u64) -> Wall {
    let mut rng = Lcg::new(seed);
    let mut tiles: Vec<Tile> = GameMode::FourPlayer.tile_set().tiles().collect();
    let n = tiles.len();
    for i in (1..n).rev() {
        let j = (rng.next() % (i as u64 + 1)) as usize;
        tiles.swap(i, j);
    }
    Wall::new(&tiles).expect("wall")
}

/// 返回 (步数, 状态指纹)
fn play(seed: u64) -> Result<(usize, String), String> {
    let config = GameConfig::tenhou(GameMode::FourPlayer, GameLength::Tonpuu);
    let mut engine = Engine::new(config).map_err(|e| format!("new: {e:?}"))?;
    let wall = build_wall(seed);

    let mut steps = 0usize;
    loop {
        match engine.next() {
            NextStep::AwaitWall { window_id } => {
                let r = engine.submit(GameMessage::Wall {
                    window_id,
                    wall: wall.clone(),
                });
                if !matches!(r.status, SubmitStatus::Accepted) {
                    return Err(format!("wall rejected: {:?}", r.status));
                }
            }
            NextStep::Choose { window_id, pending } => {
                steps += 1;
                if steps > 50_000 {
                    return Err("step overflow".into());
                }
                let mut responded = 0;
                for seat in SEATS {
                    if !pending[seat] {
                        continue;
                    }
                    responded += 1;
                    let opts = engine
                        .options(window_id, seat)
                        .ok_or_else(|| "no options".to_string())?;
                    let choice = match opts {
                        ChoiceOptions::Actions(actions) => {
                            let a = actions
                                .iter()
                                .find(|a| matches!(a, Action::Tsumo))
                                .or_else(|| actions.iter().find(|a| matches!(a, Action::Discard(_))))
                                .or_else(|| actions.first())
                                .ok_or_else(|| "empty actions".to_string())?;
                            Choice::Action(a.clone())
                        }
                        ChoiceOptions::Responses(responses) => {
                            let r = responses
                                .iter()
                                .find(|r| matches!(r, Response::Ron))
                                .or_else(|| responses.iter().find(|r| matches!(r, Response::Pass)))
                                .or_else(|| responses.first())
                                .ok_or_else(|| "empty responses".to_string())?;
                            Choice::Response(r.clone())
                        }
                    };
                    let res = engine.submit(GameMessage::Choose {
                        window_id,
                        seat,
                        choice,
                    });
                    match res.status {
                        SubmitStatus::Accepted => {}
                        // 窗口已被其他座位的选择结算关闭：重新取下一步
                        SubmitStatus::Locked => break,
                        SubmitStatus::Rejected(r) => {
                            return Err(format!(
                                "rejected at step {steps} seat {seat:?}: {r:?}"
                            ))
                        }
                    }
                }
                if responded == 0 {
                    return Err("window with no pending seats".into());
                }
            }
            NextStep::Finished => break,
        }
    }

    let fp = format!("{:?}", engine.state());
    Ok((steps, fp))
}

fn main() {
    println!("=== 1) 单局演示 ===");
    let t0 = Instant::now();
    match play(42) {
        Ok((steps, fp)) => println!(
            "种子42: 完成, 交互步数={steps}, 用时={:?}, 状态指纹长度={}",
            t0.elapsed(),
            fp.len()
        ),
        Err(e) => println!("种子42 失败: {e}"),
    }

    println!("\n=== 2) 确定性验证 ===");
    let a = play(123);
    let b = play(123);
    match (&a, &b) {
        (Ok((s1, f1)), Ok((s2, f2))) => println!(
            "同种子两次: 步数 {s1}/{s2} 指纹一致={}",
            f1 == f2
        ),
        _ => println!("失败: {a:?} / {b:?}"),
    }

    println!("\n=== 3) 吞吐压测 ===");
    let n = 500;
    let t0 = Instant::now();
    let mut ok = 0;
    let mut errs = 0;
    let mut total_steps = 0usize;
    for seed in 0..n {
        match play(seed) {
            Ok((s, _)) => {
                ok += 1;
                total_steps += s;
            }
            Err(e) => {
                if errs == 0 {
                    println!("  首个错误(种子{seed}): {e}");
                }
                errs += 1;
            }
        }
    }
    let el = t0.elapsed();
    println!(
        "{n} 局: 成功 {ok}, 失败 {errs}, 总耗时 {:?}, 均 {:?}/局, 均步数 {}",
        el,
        el / (n as u32),
        total_steps / ok.max(1)
    );
}
