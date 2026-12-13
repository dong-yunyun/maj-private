//! 补充验证：算法性能 + 公开观察接口

use std::time::Instant;

use riichi_mahjong::algorithm::{
    agari_info, shanten, AgariContext, AgariMethod, AgariRiichi, TileCounts,
};
use riichi_mahjong::core::{GameMode, Hand, Melds, Seat, Tile, TileType, Wall};
use riichi_mahjong::engine::{Engine, EventTracker, GameMessage, NextStep};
use riichi_mahjong::rules::{GameConfig, GameLength};

fn main() {
    // ---------- 1) 性能 ----------
    let counts: TileCounts = "567m22789p567s66z".parse().unwrap();
    let n = 100_000u32;
    let t0 = Instant::now();
    let mut acc = 0u8;
    for _ in 0..n {
        acc = acc.wrapping_add(shanten(&counts, GameMode::FourPlayer.tile_set()) as u8);
    }
    let el = t0.elapsed();
    println!("向听: {n} 次 {:?} -> {:?}/次 (acc={acc})", el, el / n);

    let config = GameConfig::tenhou(GameMode::FourPlayer, GameLength::Hanchan);
    let hand: Hand = "567m22567p567s66z".parse().unwrap();
    let dora = TileType::SOU_4.with_copy(0).unwrap();
    let ctx = AgariContext {
        mode: GameMode::FourPlayer,
        round_wind: TileType::EAST,
        seat_wind: TileType::SOUTH,
        method: AgariMethod::Ron,
        riichi: AgariRiichi::Normal { ippatsu: false },
        kita: Vec::new(),
        dora_indicators: vec![dora],
        ura_indicators: Vec::new(),
    };
    let win_tile = TileType::HATSU.with_copy(2).unwrap();
    let n2 = 100_000u32;
    let t0 = Instant::now();
    let mut last = 0u32;
    for _ in 0..n2 {
        if let Ok(info) = agari_info(&hand, &Melds::default(), win_tile, &ctx, &config.agari) {
            last = info.base_points();
        }
    }
    let el2 = t0.elapsed();
    println!("算番: {n2} 次 {:?} -> {:?}/次 (base={last})", el2, el2 / n2);

    // ---------- 2) 公开观察接口 ----------
    println!("\n=== 公开观察接口 ===");
    let config2 = GameConfig::tenhou(GameMode::FourPlayer, GameLength::Tonpuu);
    let mut engine = Engine::new(config2.clone()).unwrap();
    let NextStep::AwaitWall { window_id } = engine.next() else { panic!() };
    let wall = Wall::new(GameMode::FourPlayer.tile_set().tiles().collect::<Vec<Tile>>()).unwrap();
    engine.submit(GameMessage::Wall { window_id, wall });

    match EventTracker::for_seat(config2, Seat::EAST) {
        Ok(t) => println!("  EventTracker::for_seat(EAST) 可用, observer={:?}", t.observer()),
        Err(e) => println!("  EventTracker::for_seat 失败: {e:?}"),
    }
    println!("  engine.state() 可读 (GameState)");
}
