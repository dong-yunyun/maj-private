//! I1~I6 六项越界注入：每项构造一个**只违反该项**的局面，断言当步 `failed` 命中该符号。
//!
//! 构造方式：手工搭 `RoundPlay::Playing`（公开枚举/公开字段），使「已离开牌山的张数」
//! 与「场上张数」严格相等，从而 I1/I2 在注入前恒成立，注入只破坏目标项。
//! 校验入口与生产路径同一个 `check_all`（`Driver::submit` 内部走的也是它）。
//!
//! **I5 的特别说明**：引擎把 `Meld` 的每个变体都标了 `#[non_exhaustive]` 且
//! `#[serde(try_from = "WireMeld")]`，构造器与反序列化都会校验形状 —— 因此
//! 「副露结构非法」在本版本引擎里**类型不可达**，无法注入。本文件改为**契约测试**：
//! 断言三条注入路径都会被引擎在源头拒绝，并断言 I5 在合法局面上保持通过。

use riichi_mahjong::core::{Discards, GameMode, Hand, KitaTiles, Melds, Meld, Seat, SeatMap, Tile};
use riichi_mahjong::engine::{
    ActionPhase, ActionTurn, ActionWindow, FuritenState, GameStage, GameState, Phase, PlayerState,
    RiichiKind, RiichiState, RoundPlay, WindowId,
};
use riichi_mahjong::rules::{GameConfig, GameLength};
use riichi_bridge::invariants::{check_all, INVARIANTS_I1_I6};
use riichi_bridge::wallgen::wall_from_seed;
use serde_json::json;

const SEED: u64 = 0x6d61_686a_6f6e_6701;

fn tile(id: u8) -> Tile {
    Tile::from_id(id).expect("valid tile id")
}

fn empty_player() -> PlayerState {
    PlayerState {
        hand: Hand::new(Vec::new()).expect("empty hand"),
        melds: Melds::new(Vec::new()).expect("empty melds"),
        discards: Discards::new(Vec::new()).expect("empty discards"),
        kita: KitaTiles::default(),
        riichi: RiichiState::None,
        furiten: FuritenState::default(),
        suukantsu_pao: None,
    }
}

/// 造一个「庄家已摸牌、轮到東家行动」的合法局面（I1~I6 全绿）。
///
/// 发牌 13×4 = 52 张，再从牌山摸 1 张作为 **phase 上的持牌**（引擎不在摸牌阶段把牌放进手牌），
/// 因此「已取出 53」= 「场上 53」，I2 成立；持牌座位为 14，其余 13，I4 成立。
fn action_state() -> GameState {
    let config = GameConfig::majsoul(GameMode::FourPlayer, GameLength::Hanchan);
    let mut state = GameState::new(config).expect("new state");
    let mut wall = wall_from_seed(SEED, GameMode::FourPlayer).expect("wall");

    let mut drawn = Vec::with_capacity(52);
    for _ in 0..52 {
        drawn.push(wall.draw_live().expect("live draw"));
    }
    let held = wall.draw_live().expect("dealer draw");
    let mut pool = drawn.into_iter();
    let players = SeatMap::from_fn(GameMode::FourPlayer, |_seat: Seat| {
        let hand: Vec<Tile> = pool.by_ref().take(13).collect();
        let mut player = empty_player();
        player.hand = Hand::new(hand).expect("valid hand");
        player
    });

    let phase = Phase::Action(ActionPhase {
        turn: ActionTurn::AfterDraw { drawn_tile: held, rinshan: false, rinshan_pao: None },
        window: ActionWindow { window_id: WindowId::new(2), seat: Seat::EAST, options: Vec::new() },
    });

    let GameStage::InRound(round) = &mut state.stage else { panic!("expected InRound") };
    round.play = RoundPlay::Playing { wall, players, revealed_indicator_count: 1, phase };
    state
}

fn players_mut(state: &mut GameState) -> &mut SeatMap<PlayerState> {
    let GameStage::InRound(round) = &mut state.stage else { panic!("expected InRound") };
    let RoundPlay::Playing { players, .. } = &mut round.play else { panic!("expected Playing") };
    players
}

#[test]
fn inv001_i1_detects_point_conservation_break() {
    let mut state = action_state();
    assert!(check_all(&state).ok(), "baseline must be clean");

    state.points[Seat::EAST] += 100;

    let report = check_all(&state);
    assert_eq!(report.failed, Some("I1"), "detail={:?}", report.detail);
    assert!(report.detail.unwrap_or_default().contains("points_sum"));
}

#[test]
fn inv002_i2_detects_tile_count_break() {
    let mut state = action_state();
    assert!(check_all(&state).ok(), "baseline must be clean");

    // 从非行动座位的手牌里移除一张：场上张数比已取出少 1 → I2。
    let players = players_mut(&mut state);
    let south = &mut players[Seat::SOUTH];
    let mut hand: Vec<Tile> = south.hand.tiles().to_vec();
    hand.pop();
    south.hand = Hand::new(hand).expect("valid hand");

    let report = check_all(&state);
    assert_eq!(report.failed, Some("I2"), "detail={:?}", report.detail);
    assert!(report.detail.unwrap_or_default().contains("consumed="));
}

#[test]
fn inv003_i3_detects_fifth_copy() {
    let config = GameConfig::majsoul(GameMode::FourPlayer, GameLength::Hanchan);
    let mut state = GameState::new(config).expect("new state");
    let mut wall = wall_from_seed(SEED, GameMode::FourPlayer).expect("wall");
    // 取 5 张，使「已取出」=5；随后场上也放 5 张，I2 成立。
    for _ in 0..5 {
        wall.draw_live().expect("live draw");
    }

    // 同一牌型：東家 4 副本 + 南家 1 副本（跨座位复用同一物理 id）→ 共 5 副本。
    let kind = Tile::from_id(0).expect("tile").tile_type();
    let east_hand: Vec<Tile> = (0..4).map(|copy| kind.with_copy(copy).expect("copy")).collect();
    let west_hand = vec![kind.with_copy(0).expect("copy")];

    let players = SeatMap::from_fn(GameMode::FourPlayer, |seat: Seat| {
        let mut player = empty_player();
        player.hand = match seat {
            Seat::EAST => Hand::new(east_hand.clone()).expect("east hand"),
            Seat::SOUTH => Hand::new(west_hand.clone()).expect("south hand"),
            _ => Hand::new(Vec::new()).expect("empty hand"),
        };
        player
    });

    let GameStage::InRound(round) = &mut state.stage else { panic!("expected InRound") };
    round.play = RoundPlay::Playing {
        wall,
        players,
        revealed_indicator_count: 1,
        phase: Phase::Start,
    };

    let report = check_all(&state);
    assert_eq!(report.failed, Some("I3"), "detail={:?}", report.detail);
    assert!(report.detail.unwrap_or_default().contains("copies=5"));
}

#[test]
fn inv004_i4_detects_hand_size_mismatch() {
    let mut state = action_state();
    assert!(check_all(&state).ok(), "baseline must be clean");

    // 把東家一张牌挪到南家：总数不变（I2 成立），但张数分布错误 → I4。
    let players = players_mut(&mut state);
    let moved = {
        let east = &mut players[Seat::EAST];
        let mut hand: Vec<Tile> = east.hand.tiles().to_vec();
        let moved = hand.pop().expect("non-empty hand");
        east.hand = Hand::new(hand).expect("valid hand");
        moved
    };
    let south = &mut players[Seat::SOUTH];
    let mut hand: Vec<Tile> = south.hand.tiles().to_vec();
    hand.push(moved);
    south.hand = Hand::new(hand).expect("valid hand");

    let report = check_all(&state);
    assert_eq!(report.failed, Some("I4"), "detail={:?}", report.detail);
    assert!(report.detail.unwrap_or_default().contains("expected="));
}

/// I5 契约：非法副露在**构造层**就被拒绝，因此不可注入；I5 在合法局面上通过。
#[test]
fn inv005_i5_illegal_meld_is_rejected_at_source() {
    let state = action_state();
    let report = check_all(&state);
    assert!(report.ok(), "I5 must be clean on a legal state: {:?}", report.detail);

    // 路径 1：构造器拒绝非同型 Pon。
    let mixed = Meld::pon([tile(0), tile(4)], tile(8), Seat::SOUTH);
    assert!(mixed.is_err(), "Meld::pon must reject mixed tile types");

    // 路径 2：反序列化同样经 WireMeld 校验并拒绝。
    let wire = json!({
        "pon": { "tiles": [0, 4], "called": 8, "from": "south" }
    });
    let parsed: Result<Meld, _> = serde_json::from_value(wire);
    assert!(parsed.is_err(), "serde must reject an illegal meld");

    // 路径 3：副露组数上限 4。
    let valid_pon = |base: u8| Meld::pon([tile(base), tile(base + 1)], tile(base + 2), Seat::SOUTH);
    let mut melds = Vec::new();
    for base in [0u8, 12, 24, 36] {
        if let Ok(meld) = valid_pon(base) {
            melds.push(meld);
        }
    }
    melds.push(Meld::pon([tile(48), tile(49)], tile(50), Seat::SOUTH).expect("valid pon"));
    assert!(Melds::new(melds).is_err(), "Melds must cap at 4 melds");
}

#[test]
fn inv006_i6_detects_riichi_without_matching_discard() {
    let mut state = action_state();
    assert!(check_all(&state).ok(), "baseline must be clean");

    // 立直宣言号 5，但牌河为空 → 非法组合（I1~I5 均不受影响）。
    let players = players_mut(&mut state);
    players[Seat::EAST].riichi =
        RiichiState::Active { kind: RiichiKind::Normal, ippatsu: false, declaration: 5 };

    let report = check_all(&state);
    assert_eq!(report.failed, Some("I6"), "detail={:?}", report.detail);
    assert!(report.detail.unwrap_or_default().contains("riichi"));
}

/// 六项全跑：`checked` 顺序与 R3 清单一致，逐项耗时字段齐备（含 0），证明没有短路。
#[test]
fn inv007_report_lists_all_six_items() {
    let state = action_state();
    let report = check_all(&state);
    assert_eq!(report.checked, INVARIANTS_I1_I6);
    assert_eq!(report.source, "engine-bridge");
    let timing = serde_json::to_value(report.us).expect("timing serializes");
    for item in INVARIANTS_I1_I6 {
        assert!(timing.get(item).is_some(), "missing timing for {item}");
    }
}

/// 六项全跑（无短路）：同时制造 I1 与 I3 非法，报告仍须给出两者的证据。
#[test]
fn inv008_no_short_circuit_reports_every_failure() {
    let mut state = action_state();
    assert!(check_all(&state).ok(), "baseline must be clean");

    // I1：点数不守恒。
    state.points[Seat::EAST] += 100;
    // I4：把東家一张牌挪到南家。
    let players = players_mut(&mut state);
    let moved = {
        let east = &mut players[Seat::EAST];
        let mut hand: Vec<Tile> = east.hand.tiles().to_vec();
        let moved = hand.pop().expect("non-empty hand");
        east.hand = Hand::new(hand).expect("valid hand");
        moved
    };
    let south = &mut players[Seat::SOUTH];
    let mut hand: Vec<Tile> = south.hand.tiles().to_vec();
    hand.push(moved);
    south.hand = Hand::new(hand).expect("valid hand");

    let report = check_all(&state);
    assert_eq!(report.failed, Some("I1"), "first failure must be I1");
    let detail = report.detail.unwrap_or_default();
    assert!(detail.contains("I1:"), "detail must carry I1 evidence: {detail}");
    assert!(detail.contains("I4:"), "detail must ALSO carry I4 evidence (no short-circuit): {detail}");
}
