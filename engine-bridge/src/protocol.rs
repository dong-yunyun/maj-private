//! 请求/响应帧（design-p2 §2.2 F-004 / IF-B01~IF-B14 / §3.1）。
//!
//! 传输约束：UTF-8、一行一个 JSON、无缩进；单行 ≤4096 字节（超限 → `PROTOCOL_ERROR`）。
//! 一律 `deny_unknown_fields`，未知字段即 `PROTOCOL_ERROR`。

use serde::{Deserialize, Serialize};

use crate::errors::BridgeError;

/// 单行长度上限（§3.1）。
pub const MAX_LINE_BYTES: usize = 4096;

/// 已实现的上行帧子集（批次 1：`new`/`wall`/`submit`/`view`/`options`/`ping`/`bye`）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "t", rename_all = "snake_case", deny_unknown_fields)]
pub enum Request {
    New {
        id: u32,
        seed: u64,
        preset: String,
        mode: String,
        players: Vec<String>,
    },
    Wall {
        id: u32,
        window_id: u32,
        round_index: u16,
        source: String,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        sequence: Option<String>,
    },
    Submit {
        id: u32,
        window_id: u32,
        seat: u8,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        choice_index: Option<u32>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        choice_text: Option<String>,
    },
    View {
        id: u32,
        seat: u8,
        kind: String,
    },
    Options {
        id: u32,
        seat: u8,
    },
    /// IF-B08：导出引擎快照（响应携带 `snapshot{commit_seq,round_index,digest,state}`）。
    Snapshot {
        id: u32,
        commit_seq: u32,
        round_index: u16,
    },
    /// IF-B09：从快照文件恢复（单行 ≤4096，故用 `path` 而非内联 `state`）。
    Restore {
        id: u32,
        path: String,
        seed: u64,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        expect_digest: Option<String>,
    },
    /// IF-B10：当前状态指纹（hex64）。
    Fingerprint {
        id: u32,
    },
    /// IF-B11：从 `events.jsonl`（引擎 `RecordLine`）重放到第 `step` 步并返回该步指纹。
    Replay {
        id: u32,
        path: String,
        step: u32,
    },
    Ping {
        id: u32,
    },
    Bye {
        id: u32,
    },
}

impl Request {
    pub const fn id(&self) -> u32 {
        match self {
            Self::New { id, .. }
            | Self::Wall { id, .. }
            | Self::Submit { id, .. }
            | Self::View { id, .. }
            | Self::Options { id, .. }
            | Self::Snapshot { id, .. }
            | Self::Restore { id, .. }
            | Self::Fingerprint { id }
            | Self::Replay { id, .. }
            | Self::Ping { id }
            | Self::Bye { id } => *id,
        }
    }
}

/// 解析一行：先查长度，再查 JSON 与字段白名单。
pub fn parse_line(line: &str) -> Result<Request, BridgeError> {
    let trimmed = line.trim_end_matches(['\r', '\n']);
    if trimmed.len() > MAX_LINE_BYTES {
        return Err(BridgeError::ProtocolError {
            detail: format!("line {} bytes exceeds {MAX_LINE_BYTES}", trimmed.len()),
        });
    }
    if trimmed.trim().is_empty() {
        return Err(BridgeError::ProtocolError { detail: "empty line".to_string() });
    }
    serde_json::from_str::<Request>(trimmed)
        .map_err(|error| BridgeError::ProtocolError { detail: format!("parse: {error}") })
}

/// 序列化为单行 JSON（无缩进）。
pub fn encode_line<T: Serialize>(value: &T) -> Result<String, BridgeError> {
    serde_json::to_string(value)
        .map_err(|error| BridgeError::InternalError { detail: format!("encode: {error}") })
}
