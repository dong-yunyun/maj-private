//! B01 基准用例（majsoul 预设）：荣和發 / 荣和 2p / 自摸發 / 自摸 2p。
//!
//! 移植自 `vendor/riichi-mahjong/examples/b01.rs`（F-024）：
//!   * 预设 `tenhou` → **`majsoul`**；
//!   * `println!` 的"期望"说明 → **断言**（基准值不符即失败）。
//!
//! 期望（宝牌指示 4s ⇒ 5s 为 1 张宝牌）：
//!   * 荣和 發：5 番 満貫（base=2000）
//!   * 荣和 2p：4 番 40 符 満貫（base=2000）
//!   * 自摸 發：6 番 跳満（base=3000）
//!   * 自摸 2p：5 番 満貫（base=2000）

use riichi_mahjong::algorithm::{agari_info, AgariContext, AgariMethod, AgariRiichi};
use riichi_mahjong::core::{GameMode, Hand, Melds, TileType};
use riichi_mahjong::rules::{GameConfig, GameLength};

fn check(label: &str, hand_str: &str, win: TileType, method: AgariMethod, expected_base: u32) {
    let config = GameConfig::majsoul(GameMode::FourPlayer, GameLength::Hanchan);
    let hand: Hand = hand_str.parse().expect("hand must parse");
    let dora = TileType::SOU_4.with_copy(0).expect("valid dora copy");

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

    let win_tile = win.with_copy(2).unwrap_or_else(|| win.with_copy(0).expect("valid copy"));
    let info = agari_info(&hand, &Melds::default(), win_tile, &ctx, &config.agari)
        .unwrap_or_else(|error| panic!("[{label}] agari failed: {error:?}"));

    let base = info.base_points();
    println!("[{label}] han={:?} fu={:?} base={base} (expected base={expected_base})", info.han, info.fu);
    assert_eq!(base, expected_base, "[{label}] base points mismatch");
}

fn main() {
    let h13 = "567m22567p567s66z";
    println!("=== B01 基准（majsoul 预设；宝牌指示 4s ⇒ 5s 为 1 张宝牌）===");

    check("荣和 發", h13, TileType::HATSU, AgariMethod::Ron, 2000);
    check("荣和 2p", h13, TileType::PIN_2, AgariMethod::Ron, 2000);
    check("自摸 發", h13, TileType::HATSU, AgariMethod::Tsumo, 3000);
    check("自摸 2p", h13, TileType::PIN_2, AgariMethod::Tsumo, 2000);

    println!("B01: 4/4 passed");
}
