//! stdio 行循环（design-p2 §2.2 F-003 / IF-B01~IF-B14）。
//!
//! 读一行 → 解析 → 派发 → 写一行；`BufWriter` + **显式 flush**。
//! `stderr` 只走日志，绝不混入协议流（§3.1）。

use std::io::{self, BufRead, BufWriter, Write};

use riichi_mahjong::core::{GameMode, Seat};
use riichi_mahjong::engine::{Engine, GameMessage, NextStep};
use riichi_mahjong::record::{
    decode_jsonl, encode_line, GameEvent, GameRecord, MessageId, RecordLine as EngineLine,
};
use riichi_mahjong::rules::{GameConfig, GameLength};
use riichi_bridge::driver::{Driver, SubmitOutcome};
use riichi_bridge::protocol::{self, Request};
use riichi_bridge::snapshot;
use riichi_bridge::wallgen;
use serde_json::{json, Value};

/// 记录簿：引擎 `RecordLine`（header + 双行对）与 `replay_chain` 的唯一产出点。
///
/// `events.jsonl` 的行由 `encode_line` 原样产出（Python 只追加、不改写）；
/// `replay_chain` 用 `record_out::append_processed` + `chain_step` 推进（两者因此有真实调用点）。
struct RecordBook {
    record: Option<GameRecord>,
    message_id: u64,
    prev_chain: Option<String>,
}

impl RecordBook {
    fn new() -> Self {
        Self { record: None, message_id: 0, prev_chain: None }
    }

    /// 开新局：产出 JSONL 首行（`RecordLine::Header`）。
    fn reset(&mut self, config: &GameConfig) -> Result<String, riichi_mahjong::record::RecordError> {
        let record = GameRecord::new(config.clone());
        let header = EngineLine::Header { config: config.clone() };
        self.record = Some(record);
        self.message_id = 0;
        self.prev_chain = None;
        encode_line(&header)
    }

    /// 追加一步：返回（两条 JSONL 行, replay_chain 环节）。
    fn append(
        &mut self,
        message: GameMessage,
        outcome: &SubmitOutcome,
    ) -> Result<(Vec<String>, Value), riichi_mahjong::record::RecordError> {
        let Some(record) = self.record.as_mut() else {
            return Ok((Vec::new(), Value::Null));
        };
        self.message_id += 1;
        let message_id = MessageId::new(self.message_id);
        let received_event = GameEvent::MessageReceived { message_id, message };
        let processed_event = GameEvent::MessageProcessed {
            message_id,
            status: outcome.submit_status(),
            changes: outcome.changes().to_vec(),
            next: outcome.next().clone(),
        };
        record.events.push(received_event.clone());
        record.events.push(processed_event.clone());
        let received_line = encode_line(&EngineLine::Event(received_event))?;
        let processed_line = encode_line(&EngineLine::Event(processed_event.clone()))?;
        // replay_chain：每步一环（`record_out` 的两个原语唯一实现）。
        let payload = serde_json::to_value(&processed_event).unwrap_or(Value::Null);
        let line = riichi_bridge::record_out::append_processed(self.message_id as u32, payload);
        let entry = riichi_bridge::record_out::chain_step(self.prev_chain.as_deref(), &line);
        self.prev_chain = Some(entry.digest.clone());
        Ok((vec![received_line, processed_line], serde_json::to_value(entry).unwrap_or(Value::Null)))
    }
}

fn next_json(next: &NextStep) -> Value {
    match next {
        NextStep::AwaitWall { window_id } => json!({
            "kind": "await_wall",
            "window_id": window_id.raw(),
            "pending": [false, false, false, false],
        }),
        NextStep::Choose { window_id, pending } => json!({
            "kind": "choose",
            "window_id": window_id.raw(),
            "pending": pending.as_slice(),
        }),
        NextStep::Finished => json!({
            "kind": "finished",
            "window_id": 0,
            "pending": [false, false, false, false],
        }),
    }
}

struct Bridge {
    driver: Option<Driver>,
    seed: u64,
    invariant_seq: u32,
    /// 已提交并改变引擎状态的步数（`accepted` 次数，不含 `locked`）。
    commit_seq: u32,
    book: RecordBook,
}

impl Bridge {
    fn new() -> Self {
        Self { driver: None, seed: 0, invariant_seq: 0, commit_seq: 0, book: RecordBook::new() }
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
                let header_line = match self.book.reset(&config) {
                    Ok(line) => line,
                    Err(error) => {
                        return json!({"t":"error","id":id,"code":"RECORD_WRITE_FAILED",
                            "detail":format!("record header: {error}"),"fatal":true});
                    }
                };
                match Driver::new(config) {
                    Ok(driver) => {
                        // 开局 `next` 由引擎分配（首个 AwaitWall 的窗口号 = 1）；会话层不再硬编码。
                        let next = driver.next();
                        self.driver = Some(driver);
                        self.seed = seed;
                        self.invariant_seq = 0;
                        self.commit_seq = 0;
                        json!({
                            "t": "ready",
                            "id": id,
                            "engine": format!("riichi-mahjong {}", env!("CARGO_PKG_VERSION")),
                            "schema": 1,
                            "preset": preset,
                            "seats": game_mode.player_count(),
                            "players": players,
                            "next": next_json(&next),
                            // events.jsonl 首行：引擎 RecordLine::Header 的 JSONL 原文。
                            "record_lines": [header_line],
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
                        let message = GameMessage::Wall {
                            window_id: riichi_mahjong::engine::WindowId::new(u64::from(window_id)),
                            wall,
                        };
                        let outcome = driver.submit(message.clone());
                        self.invariant_seq = driver.invariant_seq();
                        if matches!(&outcome, SubmitOutcome::Accepted { .. }) {
                            self.commit_seq += 1;
                        }
                        let digest = snapshot::digest(driver.state());
                        let (records, chain) = match self.book.append(message, &outcome) {
                            Ok(pair) => pair,
                            Err(error) => {
                                return json!({"t":"error","id":id,"code":"RECORD_WRITE_FAILED",
                                    "detail":format!("record append: {error}"),"fatal":true});
                            }
                        };
                        with_record(id, outcome, digest, records, chain)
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
                let message = riichi_mahjong::engine::GameMessage::Choose {
                    window_id: riichi_mahjong::engine::WindowId::new(u64::from(window_id)),
                    seat: choice_seat,
                    choice,
                };
                let outcome = driver.submit(message.clone());
                self.invariant_seq = driver.invariant_seq();
                if matches!(&outcome, SubmitOutcome::Accepted { .. }) {
                    self.commit_seq += 1;
                }
                let digest = snapshot::digest(driver.state());
                let (records, chain) = match self.book.append(message, &outcome) {
                    Ok(pair) => pair,
                    Err(error) => {
                        return json!({"t":"error","id":id,"code":"RECORD_WRITE_FAILED",
                            "detail":format!("record append: {error}"),"fatal":true});
                    }
                };
                with_record(id, outcome, digest, records, chain)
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
            Request::Snapshot { id, commit_seq, round_index } => {
                let Some(driver) = self.driver.as_ref() else {
                    return json!({"t":"error","id":id,"code":"INTERNAL_ERROR","detail":"no engine","fatal":true});
                };
                let snap = snapshot::capture(driver.state(), commit_seq, round_index);
                json!({"t":"snapshot","id":id,"snapshot":snap})
            }
            Request::Restore { id, path, seed, expect_digest } => {
                let text = match std::fs::read_to_string(&path) {
                    Ok(text) => text,
                    Err(error) => {
                        return json!({"t":"error","id":id,"code":"INTERNAL_ERROR",
                            "detail":format!("read {path}: {error}"),"fatal":false});
                    }
                };
                let snap: snapshot::Snapshot = match serde_json::from_str(&text) {
                    Ok(snap) => snap,
                    Err(error) => {
                        return json!({"t":"error","id":id,"code":"INTERNAL_ERROR",
                            "detail":format!("parse snapshot: {error}"),"fatal":false});
                    }
                };
                let state = match snapshot::restore(&snap, expect_digest.as_deref()) {
                    Ok(state) => state,
                    Err(error) => {
                        return json!({"t":"error","id":id,"code":"INTERNAL_ERROR",
                            "detail":format!("snapshot rejected: {error:?}"),"fatal":false});
                    }
                };
                let restored_digest = snapshot::digest(&state);
                match Driver::from_state(state) {
                    Ok(driver) => {
                        let next = driver.next();
                        self.driver = Some(driver);
                        // 恢复后的校验计数从 0 重新累计（`seq` 由引擎迁移次数决定，不跨进程继承）；
                        // `commit_seq` 延续快照中的已提交步数；`seed` 必须随恢复带入。
                        self.invariant_seq = 0;
                        self.commit_seq = snap.commit_seq;
                        self.seed = seed;
                        self.book = RecordBook::new();
                        json!({
                            "t": "restored", "id": id,
                            "digest": restored_digest,
                            "commit_seq": snap.commit_seq,
                            "round_index": snap.round_index,
                            "next": next_json(&next),
                        })
                    }
                    Err(error) => json!({"t":"error","id":id,"code":"INTERNAL_ERROR",
                        "detail":format!("from_state: {error:?}"),"fatal":true}),
                }
            }
            Request::Fingerprint { id } => {
                let Some(driver) = self.driver.as_ref() else {
                    return json!({"t":"error","id":id,"code":"INTERNAL_ERROR","detail":"no engine","fatal":true});
                };
                json!({
                    "t": "fingerprint", "id": id,
                    "digest": snapshot::digest(driver.state()),
                    "invariant_seq": self.invariant_seq,
                })
            }
            Request::Replay { id, path, step } => {
                let text = match std::fs::read_to_string(&path) {
                    Ok(text) => text,
                    Err(error) => {
                        return json!({"t":"error","id":id,"code":"REPLAY_MISMATCH",
                            "detail":format!("read {path}: {error}"),"fatal":false});
                    }
                };
                let record = match decode_jsonl(&text) {
                    Ok(record) => record,
                    Err(error) => {
                        return json!({"t":"error","id":id,"code":"REPLAY_MISMATCH",
                            "detail":format!("decode record: {error}"),"fatal":false});
                    }
                };
                let mut engine = match Engine::new(record.config.clone()) {
                    Ok(engine) => engine,
                    Err(error) => {
                        return json!({"t":"error","id":id,"code":"INTERNAL_ERROR",
                            "detail":format!("replay engine: {error:?}"),"fatal":true});
                    }
                };
                let mut pending: Option<GameMessage> = None;
                let mut processed = 0u32;
                let mut prev_chain: Option<String> = None;
                let mut result: Option<(String, String)> = None;
                for event in &record.events {
                    match event {
                        GameEvent::MessageReceived { message, .. } => pending = Some(message.clone()),
                        GameEvent::MessageProcessed { message_id, status, changes, next } => {
                            let Some(message) = pending.take() else {
                                return json!({"t":"error","id":id,"code":"REPLAY_MISMATCH",
                                    "detail":"processed line without received line","fatal":false});
                            };
                            let actual = engine.submit(message);
                            if &actual.status != status
                                || actual.changes.as_slice() != changes.as_slice()
                                || &actual.next != next
                            {
                                return json!({"t":"error","id":id,"code":"REPLAY_MISMATCH",
                                    "detail":format!("replay diverged at message {}", processed + 1),
                                    "fatal":false});
                            }
                            processed += 1;
                            // 与落盘时同一套链原语（`append_processed` + `chain_step`）。
                            let payload = serde_json::to_value(event).unwrap_or(Value::Null);
                            let line = riichi_bridge::record_out::append_processed(
                                message_id.raw() as u32, payload);
                            let entry = riichi_bridge::record_out::chain_step(prev_chain.as_deref(), &line);
                            prev_chain = Some(entry.digest.clone());
                            if processed == step {
                                result = Some((snapshot::digest(engine.state()), entry.digest));
                                break;
                            }
                        }
                    }
                }
                match result {
                    Some((state_digest, chain_digest)) => {
                        // IF-B11：第 n 步视图（22 字段，默认座位 0 / 东家）。
                        let mode = record.config.mode;
                        let view_seat = Seat::from_index_in(0, mode).unwrap_or(Seat::EAST);
                        match riichi_bridge::project::player_view(engine.state(), view_seat) {
                            Ok(view) => json!({
                                "t": "replay", "id": id, "step": step,
                                "processed": processed, "digest": state_digest,
                                "chain_digest": chain_digest,
                                "view": view,
                            }),
                            Err(error) => json!({
                                "t": "error", "id": id, "code": error.code(),
                                "detail": error.detail(), "fatal": error.fatal(),
                            }),
                        }
                    }
                    None => json!({"t":"error","id":id,"code":"REPLAY_MISMATCH",
                        "detail":format!("step {step} exceeds processed {processed}"),"fatal":false}),
                }
            }
            Request::Ping { id } => json!({
                "t": "pong", "id": id,
                "invariant_seq": self.invariant_seq,
                "commit_seq": self.commit_seq,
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
    let next = next_json(outcome.next());
    json!({
        "t": "step",
        "id": id,
        "status": status,
        "reject": reject,
        "invariant": invariant,
        "next": next,
    })
}

/// 在 step 回执上追加 `digest`（状态指纹）、`records`（引擎 RecordLine 原文）与 `chain`（replay_chain 环节）。
fn with_record(
    id: u32,
    outcome: SubmitOutcome,
    digest: String,
    records: Vec<String>,
    chain: Value,
) -> Value {
    let mut response = describe_outcome(id, outcome);
    if let Value::Object(map) = &mut response {
        map.insert("digest".to_string(), Value::String(digest));
        map.insert("records".to_string(), json!(records));
        map.insert("chain".to_string(), chain);
    }
    response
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
