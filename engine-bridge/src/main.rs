//! stdio 行循环（design-p2 §2.2 F-003 / IF-B01~IF-B14）。
//!
//! 读一行 → 解析 → 派发 → 写一行；`BufWriter` + **显式 flush**。
//! `stderr` 只走日志，绝不混入协议流（§3.1）。

use std::io::{self, BufRead, BufWriter, Write};

use riichi_mahjong::core::{GameMode, Seat};
use riichi_mahjong::rules::{GameConfig, GameLength};
use riichi_bridge::driver::{Driver, SubmitOutcome};
use riichi_bridge::protocol::{self, Request};
use riichi_bridge::wallgen;
use serde_json::{json, Value};

struct Bridge {
    driver: Option<Driver>,
    seed: u64,
    invariant_seq: u32,
}

impl Bridge {
    fn new() -> Self {
        Self { driver: None, seed: 0, invariant_seq: 0 }
    }

    fn handle(&mut self, line: &str) -> Value {
        let request = match protocol::parse_line(line) {
            Ok(request) => request,
            Err(error) => {
                return json!({
                    "t": "error",
                    "id": 0,
                    "code": error.code(),
                    "detail": error.detail(),
                    "fatal": error.fatal(),
                })
            }
        };
        match request {
            Request::New { id, seed, preset, mode, players } => {
                let game_mode = if mode == "three_player" {
                    GameMode::ThreePlayer
                } else {
                    GameMode::FourPlayer
                };
                let config = GameConfig::majsoul(game_mode, GameLength::Hanchan);
                match Driver::new(config) {
                    Ok(driver) => {
                        self.driver = Some(driver);
                        self.seed = seed;
                        json!({
                            "t": "ready",
                            "id": id,
                            "engine": format!("riichi-mahjong {}", env!("CARGO_PKG_VERSION")),
                            "schema": 1,
                            "preset": preset,
                            "seats": game_mode.player_count(),
                            "players": players,
                        })
                    }
                    Err(error) => json!({
                        "t": "error", "id": id, "code": "INTERNAL_ERROR",
                        "detail": format!("{error:?}"), "fatal": true,
                    }),
                }
            }
            Request::Wall { id, window_id, round_index, source, sequence } => {
                let Some(driver) = self.driver.as_mut() else {
                    return json!({"t":"error","id":id,"code":"INTERNAL_ERROR","detail":"no engine","fatal":true});
                };
                let mode = driver.state().config.mode;
                let seed = wallgen::round_seed(self.seed, round_index);
                let wall = match (source.as_str(), sequence.as_deref()) {
                    ("explicit", Some(sequence)) => wallgen::wall_from_sequence(mode, sequence),
                    _ => wallgen::wall_from_seed(seed, mode),
                };
                match wall {
                    Ok(wall) => {
                        let outcome = driver.submit_wall(
                            riichi_mahjong::engine::WindowId::new(u64::from(window_id)),
                            wall,
                        );
                        self.invariant_seq = driver.invariant_seq();
                        describe_outcome(id, outcome)
                    }
                    Err(error) => json!({
                        "t": "error", "id": id, "code": error.code(),
                        "detail": error.detail(), "fatal": true,
                    }),
                }
            }
            Request::Submit { id, window_id, seat, choice_index, choice_text } => {
                let Some(driver) = self.driver.as_mut() else {
                    return json!({"t":"error","id":id,"code":"INTERNAL_ERROR","detail":"no engine","fatal":true});
                };
                let mode = driver.state().config.mode;
                let Some(choice_seat) = Seat::from_index_in(usize::from(seat), mode) else {
                    return json!({"t":"error","id":id,"code":"PROTOCOL_ERROR","detail":"bad seat","fatal":false});
                };
                // 唯一牌面解析点：把线上串映射为引擎选择（D-P2-04）。
                let owned = match driver.options(
                    riichi_mahjong::engine::WindowId::new(u64::from(window_id)),
                    choice_seat,
                ) {
                    Some(riichi_mahjong::engine::ChoiceOptions::Actions(actions)) => {
                        riichi_bridge::driver::OwnedChoiceOptions::Actions(actions.to_vec())
                    }
                    Some(riichi_mahjong::engine::ChoiceOptions::Responses(responses)) => {
                        riichi_bridge::driver::OwnedChoiceOptions::Responses(responses.to_vec())
                    }
                    None => {
                        return json!({"t":"error","id":id,"code":"STALE_WINDOW",
                            "detail":format!("seat {seat} not pending in window {window_id}"),"fatal":false});
                    }
                };
                let wires: Vec<riichi_bridge::actparse::ChoiceWire> = match &owned {
                    riichi_bridge::driver::OwnedChoiceOptions::Actions(actions) => actions
                        .iter()
                        .enumerate()
                        .map(|(index, action)| riichi_bridge::actparse::ChoiceWire {
                            index: index as u32,
                            text: riichi_bridge::actparse::text_for_action(action),
                            label: String::new(),
                        })
                        .collect(),
                    riichi_bridge::driver::OwnedChoiceOptions::Responses(responses) => responses
                        .iter()
                        .enumerate()
                        .map(|(index, response)| riichi_bridge::actparse::ChoiceWire {
                            index: index as u32,
                            text: riichi_bridge::actparse::text_for_response(response),
                            label: String::new(),
                        })
                        .collect(),
                };
                let resolved = riichi_bridge::actparse::resolve(choice_index, choice_text.as_deref(), &wires);
                let index = match resolved {
                    Ok(index) => index,
                    Err(error) => {
                        // 不调用引擎、不产 invariant、不推 seq。
                        return json!({
                            "t": "error", "id": id, "code": "ILLEGAL_ACTION",
                            "detail": error.detail(), "reason": "unmappable",
                            "fatal": false,
                        });
                    }
                };
                let choice = match &owned {
                    riichi_bridge::driver::OwnedChoiceOptions::Actions(actions) => {
                        riichi_mahjong::engine::Choice::Action(actions[index].clone())
                    }
                    riichi_bridge::driver::OwnedChoiceOptions::Responses(responses) => {
                        riichi_mahjong::engine::Choice::Response(responses[index].clone())
                    }
                };
                let outcome = driver.submit(riichi_mahjong::engine::GameMessage::Choose {
                    window_id: riichi_mahjong::engine::WindowId::new(u64::from(window_id)),
                    seat: choice_seat,
                    choice,
                });
                self.invariant_seq = driver.invariant_seq();
                describe_outcome(id, outcome)
            }
            Request::View { id, seat, .. } => {
                let Some(driver) = self.driver.as_ref() else {
                    return json!({"t":"error","id":id,"code":"INTERNAL_ERROR","detail":"no engine","fatal":true});
                };
                let mode = driver.state().config.mode;
                let Some(view_seat) = Seat::from_index_in(usize::from(seat), mode) else {
                    return json!({"t":"error","id":id,"code":"PROTOCOL_ERROR","detail":"bad seat","fatal":false});
                };
                match riichi_bridge::project::player_view(driver.state(), view_seat) {
                    Ok(view) => json!({"t":"view","id":id,"view":view}),
                    Err(error) => json!({
                        "t": "error", "id": id, "code": error.code(),
                        "detail": error.detail(), "fatal": error.fatal(),
                    }),
                }
            }
            Request::Options { id, seat } => {
                let Some(driver) = self.driver.as_ref() else {
                    return json!({"t":"error","id":id,"code":"INTERNAL_ERROR","detail":"no engine","fatal":true});
                };
                let mode = driver.state().config.mode;
                let Some(option_seat) = Seat::from_index_in(usize::from(seat), mode) else {
                    return json!({"t":"error","id":id,"code":"PROTOCOL_ERROR","detail":"bad seat","fatal":false});
                };
                let next = driver.next();
                let window_id = match next {
                    riichi_mahjong::engine::NextStep::Choose { window_id, .. } => window_id,
                    _ => {
                        return json!({"t":"options","id":id,"window_id":0,"choices":[],"responses":[]});
                    }
                };
                let mut choices: Vec<Value> = Vec::new();
                let mut responses: Vec<Value> = Vec::new();
                match driver.options(window_id, option_seat) {
                    Some(riichi_mahjong::engine::ChoiceOptions::Actions(actions)) => {
                        for (index, action) in actions.iter().enumerate() {
                            choices.push(json!({
                                "index": index,
                                "text": riichi_bridge::actparse::text_for_action(action),
                                "label": "",
                            }));
                        }
                    }
                    Some(riichi_mahjong::engine::ChoiceOptions::Responses(options)) => {
                        for (index, response) in options.iter().enumerate() {
                            responses.push(json!({
                                "index": index,
                                "text": riichi_bridge::actparse::text_for_response(response),
                                "label": "",
                            }));
                        }
                    }
                    None => {}
                }
                json!({
                    "t": "options", "id": id, "window_id": window_id.raw(),
                    "choices": choices, "responses": responses,
                })
            }
            Request::Ping { id } => json!({
                "t": "pong", "id": id,
                "invariant_seq": self.invariant_seq,
                "commit_seq": self.invariant_seq,
            }),
            Request::Bye { id } => json!({"t": "bye", "id": id}),
        }
    }
}

fn describe_outcome(id: u32, outcome: SubmitOutcome) -> Value {
    let invariant = outcome
        .invariant()
        .map(|report| serde_json::to_value(report).unwrap_or(Value::Null));
    let (status, reject) = match &outcome {
        SubmitOutcome::Accepted { .. } => ("accepted", Value::Null),
        SubmitOutcome::Locked { .. } => ("locked", Value::Null),
        SubmitOutcome::Rejected { reason, .. } => {
            ("rejected", json!(format!("{reason:?}")))
        }
    };
    // 回执必须带 next{kind,window_id,pending}：会话层每次提交后据此**重算** pending，绝不缓存。
    let next = match outcome.next() {
        riichi_mahjong::engine::NextStep::AwaitWall { window_id } => json!({
            "kind": "await_wall",
            "window_id": window_id.raw(),
            "pending": [false, false, false, false],
        }),
        riichi_mahjong::engine::NextStep::Choose { window_id, pending } => json!({
            "kind": "choose",
            "window_id": window_id.raw(),
            "pending": pending.as_slice(),
        }),
        riichi_mahjong::engine::NextStep::Finished => json!({
            "kind": "finished",
            "window_id": 0,
            "pending": [false, false, false, false],
        }),
    };
    json!({
        "t": "step",
        "id": id,
        "status": status,
        "reject": reject,
        "invariant": invariant,
        "next": next,
    })
}

fn main() {
    let stdin = io::stdin();
    let mut out = BufWriter::new(io::stdout());
    let mut bridge = Bridge::new();

    for line in stdin.lock().lines() {
        let Ok(line) = line else { break };
        let is_bye = line.contains("\"bye\"");
        let response = bridge.handle(&line);
        let encoded = serde_json::to_string(&response).unwrap_or_else(|_| "{\"t\":\"error\"}".to_string());
        if writeln!(out, "{encoded}").is_err() {
            break;
        }
        // 显式 flush：单飞请求-响应不得缓冲。
        if out.flush().is_err() {
            break;
        }
        if is_bye {
            break;
        }
    }
}
