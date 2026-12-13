//! B01 基准用例：验证本库算番正确性
//! 手牌 567m 567p 567s 22p 發發，立直；以 4s 为宝牌指示牌使 5s 成为 1 张宝牌
//! 期望：荣和發 5番満貫8000、荣和2p 4番40符満貫8000、自摸發 6番跳満、自摸2p 5番満貫

use riichi_mahjong::algorithm::{agari_info, AgariContext, AgariMethod, AgariRiichi};
use riichi_mahjong::core::{GameMode, Hand, Melds, TileType};
use riichi_mahjong::rules::{GameConfig, GameLength};

fn run(label: &str, hand_str: &str, win: TileType, method: AgariMethod, expect: &str) {
    let config = GameConfig::tenhou(GameMode::FourPlayer, GameLength::Hanchan);
    let hand: Hand = match hand_str.parse() {
        Ok(h) => h,
        Err(e) => {
            println!("[{label}] HAND PARSE ERROR: {e:?}");
            return;
        }
    };
    let dora = TileType::SOU_4.with_copy(0).unwrap();

    let ctx = AgariContext {
        mode: GameMode::FourPlayer,
        round_wind: TileType::EAST,
        seat_wind: TileType::SOUTH,
        method,
        riichi: AgariRiichi::Normal { ippatsu: false },
        kita: Vec::new(),
        dora_indicators: vec![dora],
        ura_indicators: Vec::new(),
    };

    let win_tile = match win.with_copy(2) {
        Some(t) => t,
        None => win.with_copy(0).unwrap(),
    };

    match agari_info(&hand, &Melds::default(), win_tile, &ctx, &config.agari) {
        Ok(info) => {
            let base = info.base_points();
            let total = match method {
                AgariMethod::Tsumo => base * 4,
                _ => base * 4,
            };
            println!(
                "[{label}] han={:?} fu={:?} base={} 总额={} | 期望 {expect}",
                info.han, info.fu, base, total
            );
        }
        Err(e) => println!("[{label}] AGARI ERROR: {e:?} | 期望 {expect}"),
    }
}

fn main() {
    let h13 = "567m22567p567s66z";

    println!("=== B01 基准（宝牌指示 4s => 5s 为 1 张宝牌）===");
    run("荣和 發", h13, TileType::HATSU, AgariMethod::Ron, "5番 満貫 base=2000 total=8000");
    run("荣和 2p", h13, TileType::PIN_2, AgariMethod::Ron, "4番40符 満貫 base=2000 total=8000");
    run("自摸 發", h13, TileType::HATSU, AgariMethod::Tsumo, "6番 跳満 base=3000");
    run("自摸 2p", h13, TileType::PIN_2, AgariMethod::Tsumo, "5番 満貫 base=2000");
}
