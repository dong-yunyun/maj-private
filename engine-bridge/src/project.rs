//! 座位投影（design-p2 §2.2 F-008 / IF-R09~R10 / §3.8）。
//!
//! **数据来源唯一**：`record::projection::project_state`（厂商已做遮蔽的 `SeatObservation`），
//! 本文件只做「观察 → 22 字段视图」的搬运，**不自行删减/改写引擎字段**。
//!
//! `PLAYER_VIEW_FIELDS` 与 Python `src/rimj/contracts/view_schema.py::VIEW_FIELDS`
//! 是同一份白名单的两侧引用，顺序与拼写逐字一致（由 `tests/isolation/check_static.py`
//! 的 T-STATIC 对拍 + `project_view_fields_match_python` 单测双向保证）。
//!
//! 依据的引擎公开形状（行号见 `docs/REQ-20261214-001/env-facts.md` §15）：
//!   * `record/projection.rs:28-35`   `PublicPlayer { seat, concealed_count, melds, discards, kita, riichi }`
//!   * `record/projection.rs:100-117` `SeatRound { round_wind, kyoku, honba, players, hand, drawn_tile, furiten, dora_indicators, live_remaining, rinshan_remaining, phase, decision }`
//!   * `record/projection.rs:121-131` `SeatStage { AwaitWall {..}, Playing(Box<SeatRound>), Finished(GameResult) }`
//!   * `record/projection.rs:142-150` `SeatObservation { observer, config, points, riichi_sticks, stage, last_settlement }`
//!   * `engine/state.rs:387-392`      `GameResult { points, unallocated_riichi_sticks, rounding_remainder, rankings }`

use riichi_mahjong::core::{Meld, Seat, Tile, TileType};
use riichi_mahjong::engine::GameState;
use riichi_mahjong::record::{
    project_state, PublicPlayer, SeatDecision, SeatObservation, SeatPhase, SeatRound, SeatStage,
};
use serde_json::{json, Map, Value};

use crate::actparse::tile_name;
use crate::errors::BridgeError;

/// `PlayerViewV1` 的 22 个字段名（§3.8，唯一真相；与 Python `VIEW_FIELDS` 同源）。
pub const PLAYER_VIEW_FIELDS: [&str; 22] = [
    "schema_version",
    "seat",
    "round_wind",
    "seat_wind",
    "round_no",
    "honba",
    "kyotaku",
    "scores",
    "wall_remaining",
    "hand",
    "drawn",
    "melds",
    "furiten",
    "riichi",
    "discards",
    "melds_public",
    "riichi_flags",
    "ippatsu_flags",
    "dora_indicators",
    "turn",
    "phase",
    "legal",
];

/// 视图 schema 版本。
pub const SCHEMA_VERSION: u32 = 1;

fn tiles_to_names(tiles: &[Tile]) -> Vec<Value> {
    tiles.iter().map(|tile| json!(tile_name(tile.tile_type()))).collect()
}

fn meld_to_json(meld: &Meld) -> Value {
    // 变体带 `#[non_exhaustive]`，不直接做结构匹配；改读厂商自己的 serde 表示取标签，
    // 既避免与厂商内部形状耦合，也保证标签拼写跟引擎一致（`pon`/`chi`/`ankan`/`minkan`/`kakan`）。
    let serialized = serde_json::to_value(meld).unwrap_or(Value::Null);
    let kind = match &serialized {
        Value::Object(map) => map
            .keys()
            .next()
            .cloned()
            .unwrap_or_else(|| "unknown".to_string()),
        Value::String(tag) => tag.clone(),
        _ => "unknown".to_string(),
    };
    let tiles: Vec<Tile> = meld.all_tiles().collect();
    json!({
        "kind": kind,
        "tiles": tiles_to_names(&tiles),
        "open": meld.is_open(),
        "kan": meld.is_kan(),
    })
}

fn melds_to_json(melds: &riichi_mahjong::core::Melds) -> Vec<Value> {
    melds.as_slice().iter().map(meld_to_json).collect()
}

fn phase_label(phase: &SeatPhase) -> &'static str {
    match phase {
        SeatPhase::Start => "start",
        SeatPhase::Draw { .. } => "draw",
        SeatPhase::Action { .. } => "action",
        SeatPhase::DiscardResponse { .. } => "discard_response",
        SeatPhase::KanResponse { .. } => "kan_response",
        SeatPhase::KitaResponse { .. } => "kita_response",
        SeatPhase::End => "end",
    }
}

fn acting_seat(phase: &SeatPhase) -> Option<Seat> {
    match phase {
        SeatPhase::Draw { seat, .. }
        | SeatPhase::Action { seat }
        | SeatPhase::KanResponse { seat, .. }
        | SeatPhase::KitaResponse { seat, .. } => Some(*seat),
        SeatPhase::DiscardResponse { discard, .. } => Some(discard.seat),
        SeatPhase::Start | SeatPhase::End => None,
    }
}

fn legal_of(decision: &Option<SeatDecision>) -> Vec<Value> {
    match decision {
        Some(SeatDecision::Actions { options, .. }) => {
            options.iter().map(|action| json!(crate::actparse::text_for_action(action))).collect()
        }
        Some(SeatDecision::Responses { options, .. }) => options
            .iter()
            .map(|response| json!(crate::actparse::text_for_response(response)))
            .collect(),
        Some(SeatDecision::Locked { response, .. }) => {
            vec![json!(crate::actparse::text_for_response(response))]
        }
        None => Vec::new(),
    }
}

/// 把 `SeatObservation` 搬成 22 字段视图（`AwaitWall` 阶段除座位/点数外多为空）。
fn view_from_observation(observation: &SeatObservation) -> Value {
    let seat = observation.observer;
    let mode = observation.config.mode;
    let mut view = Map::with_capacity(22);

    view.insert("schema_version".into(), json!(SCHEMA_VERSION));
    view.insert("seat".into(), json!(seat.index()));
    view.insert("kyotaku".into(), json!(observation.riichi_sticks.sticks()));
    view.insert("scores".into(), json!(observation.points.as_slice()));

    match &observation.stage {
        SeatStage::Playing(round) => fill_round(&mut view, observation, round, seat, mode),
        SeatStage::AwaitWall { round_wind, kyoku, honba } => {
            view.insert("round_wind".into(), json!(tile_name(*round_wind)));
            view.insert("round_no".into(), json!(kyoku));
            view.insert("honba".into(), json!(honba));
            view.insert("seat_wind".into(), json!(Value::Null));
            view.insert("wall_remaining".into(), json!(Value::Null));
            view.insert("hand".into(), json!([]));
            view.insert("drawn".into(), json!(Value::Null));
            view.insert("melds".into(), json!([]));
            view.insert("furiten".into(), json!(false));
            view.insert("riichi".into(), json!(false));
            view.insert("discards".into(), json!([]));
            view.insert("melds_public".into(), json!([]));
            view.insert("riichi_flags".into(), json!([false, false, false, false]));
            view.insert("ippatsu_flags".into(), json!([false, false, false, false]));
            view.insert("dora_indicators".into(), json!([]));
            view.insert("turn".into(), json!(Value::Null));
            view.insert("phase".into(), json!("await_wall"));
            view.insert("legal".into(), json!([]));
        }
        SeatStage::Finished(result) => {
            view.insert("round_wind".into(), json!(Value::Null));
            view.insert("round_no".into(), json!(Value::Null));
            view.insert("honba".into(), json!(Value::Null));
            view.insert("seat_wind".into(), json!(Value::Null));
            view.insert("wall_remaining".into(), json!(0));
            view.insert("hand".into(), json!([]));
            view.insert("drawn".into(), json!(Value::Null));
            view.insert("melds".into(), json!([]));
            view.insert("furiten".into(), json!(false));
            view.insert("riichi".into(), json!(false));
            view.insert("discards".into(), json!([]));
            view.insert("melds_public".into(), json!([]));
            view.insert("riichi_flags".into(), json!([false, false, false, false]));
            view.insert("ippatsu_flags".into(), json!([false, false, false, false]));
            view.insert("dora_indicators".into(), json!([]));
            view.insert("turn".into(), json!(Value::Null));
            view.insert("phase".into(), json!("finished"));
            view.insert("legal".into(), json!([]));
            view.insert("final_scores".into(), json!(result.points.as_slice()));
        }
    }
    Value::Object(view)
}

fn fill_round(
    view: &mut Map<String, Value>,
    observation: &SeatObservation,
    round: &SeatRound,
    seat: Seat,
    mode: riichi_mahjong::core::GameMode,
) {
    // 庄家由 kyoku 推出（`engine/state.rs:441-445` 的 `RoundState::dealer` 同一口径）。
    let dealer = Seat::from_index_in(usize::from(round.kyoku.saturating_sub(1)), mode).unwrap_or(Seat::EAST);
    let me = &round.players[seat];

    view.insert("round_wind".into(), json!(tile_name(round.round_wind)));
    view.insert("round_no".into(), json!(round.kyoku));
    view.insert("honba".into(), json!(round.honba));
    view.insert("seat_wind".into(), json!(tile_name(seat.seat_wind_in(dealer, mode))));
    view.insert("wall_remaining".into(), json!(round.live_remaining));
    view.insert("hand".into(), Value::Array(tiles_to_names(round.hand.tiles())));
    view.insert(
        "drawn".into(),
        match round.drawn_tile {
            Some(tile) => json!(tile_name(tile.tile_type())),
            None => Value::Null,
        },
    );
    view.insert("melds".into(), Value::Array(melds_to_json(&me.melds)));
    view.insert("furiten".into(), json!(round.furiten.is_furiten()));
    view.insert("riichi".into(), json!(me.riichi.is_active()));
    let my_discards: Vec<Tile> = me.discards.as_slice().iter().map(|d| d.tile).collect();
    view.insert("discards".into(), Value::Array(tiles_to_names(&my_discards)));
    view.insert("melds_public".into(), Value::Array(public_melds(&round.players)));
    view.insert("riichi_flags".into(), Value::Array(flags(&round.players, BOTH_RIICHI)));
    view.insert("ippatsu_flags".into(), Value::Array(flags(&round.players, IPPATSU)));
    view.insert(
        "dora_indicators".into(),
        Value::Array(tiles_to_names(&round.dora_indicators)),
    );
    view.insert(
        "turn".into(),
        match acting_seat(&round.phase) {
            Some(acting) => json!(acting.index()),
            None => Value::Null,
        },
    );
    view.insert("phase".into(), json!(phase_label(&round.phase)));
    view.insert("legal".into(), Value::Array(legal_of(&round.decision)));
    let _ = observation;
}

const BOTH_RIICHI: u8 = 0;
const IPPATSU: u8 = 1;

fn flags(players: &riichi_mahjong::core::SeatMap<PublicPlayer>, which: u8) -> Vec<Value> {
    players
        .values()
        .map(|player| {
            let (active, ippatsu) = match player.riichi {
                riichi_mahjong::engine::RiichiState::Active { ippatsu, .. } => (true, ippatsu),
                riichi_mahjong::engine::RiichiState::None => (false, false),
            };
            json!(if which == BOTH_RIICHI { active } else { ippatsu })
        })
        .collect()
}

fn public_melds(players: &riichi_mahjong::core::SeatMap<PublicPlayer>) -> Vec<Value> {
    let mut all = Vec::new();
    for (seat, player) in players.iter() {
        for meld in player.melds.as_slice() {
            let mut value = meld_to_json(meld);
            if let Value::Object(map) = &mut value {
                map.insert("seat".to_string(), json!(seat.index()));
            }
            all.push(value);
        }
    }
    all
}

/// IF-R09：`project_state` → 22 字段视图。
pub fn player_view(state: &GameState, seat: Seat) -> Result<Value, BridgeError> {
    if !state.config.mode.contains_seat(seat) {
        return Err(BridgeError::InternalError {
            detail: format!("seat {seat:?} not in mode {:?}", state.config.mode),
        });
    }
    let observation = project_state(state, seat);
    let view = view_from_observation(&observation);
    validate_view_fields(&view)?;
    Ok(view)
}

/// 视图字段白名单校验（22 名 + 禁 `invariant`）。
pub fn validate_view_fields(view: &Value) -> Result<(), BridgeError> {
    let object = view.as_object().ok_or_else(|| BridgeError::InternalError {
        detail: "view is not a JSON object".to_string(),
    })?;
    // Finished 视图额外携带 final_scores，供复盘页显示终局点数。
    let allowed_extra = if object.contains_key("final_scores") && !object.contains_key("final_scores_checked") {
        1
    } else {
        0
    };
    if object.len() != PLAYER_VIEW_FIELDS.len() + allowed_extra {
        return Err(BridgeError::InternalError {
            detail: format!("view has {} fields, expected 22", object.len()),
        });
    }
    for field in PLAYER_VIEW_FIELDS {
        if !object.contains_key(field) {
            return Err(BridgeError::InternalError { detail: format!("view missing {field}") });
        }
    }
    if object.contains_key("invariant") {
        return Err(BridgeError::InternalError {
            detail: "invariant{} must never appear in a view".to_string(),
        });
    }
    Ok(())
}

/// 供静态对拍：22 名导出为 JSON 数组。
pub fn view_fields_json() -> Value {
    json!(PLAYER_VIEW_FIELDS)
}

#[cfg(test)]
mod contract_tests {
    use super::{view_fields_json, PLAYER_VIEW_FIELDS};

    /// 单一来源：`engine-bridge/contracts/player_view_v1.fields.json`（Python 同读此文件）。
    const CONTRACT_JSON: &str = include_str!("../contracts/player_view_v1.fields.json");

    #[test]
    fn player_view_fields_match_contract_json() {
        let parsed: serde_json::Value = serde_json::from_str(CONTRACT_JSON).expect("contract json");
        let fields: Vec<String> = parsed["fields"]
            .as_array()
            .expect("fields array")
            .iter()
            .map(|value| value.as_str().expect("field name").to_string())
            .collect();
        assert_eq!(fields.len(), 22, "contract must list 22 fields");
        let declared: Vec<String> = PLAYER_VIEW_FIELDS.iter().map(|name| name.to_string()).collect();
        assert_eq!(declared, fields, "project.rs PLAYER_VIEW_FIELDS != contract json");
        // 实际投影白名单（`validate_view_fields` 用的同一常量）逐字等于契约。
        let projected: Vec<String> =
            serde_json::from_value(view_fields_json()).expect("fields json");
        assert_eq!(projected, fields, "view_fields_json() != contract json");
    }

    #[test]
    fn player_view_fields_are_unique() {
        let mut names: Vec<&str> = PLAYER_VIEW_FIELDS.to_vec();
        names.sort_unstable();
        names.dedup();
        assert_eq!(names.len(), 22, "duplicate field name in PLAYER_VIEW_FIELDS");
    }
}

#[allow(dead_code)]
fn _unused(_: TileType) {}
