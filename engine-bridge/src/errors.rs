//! 桥接错误码与 `detail` 文案（design-p2 §2.2 F-012 / IF-R17）。
//!
//! 错误码取值来自 design-p2 §3.7 总表；`ILLEGAL_ACTION` 的产生层唯一是本 crate
//! （`actparse` 无法映射 → `reason:"unmappable"`；引擎 `Rejected(IllegalChoice)`
//! → `reason:"illegal_choice"`），见 D-P2-04。

use serde::Serialize;

/// `ILLEGAL_ACTION` 的 `reason` 取值（§3.7.1）。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum IllegalReason {
    /// 上行串无法映射为任何引擎 `Choice`（不调用引擎、无 `invariant{}`、不推 `seq`）。
    Unmappable,
    /// 引擎判定不在合法集（`Rejected(IllegalChoice)`）。
    IllegalChoice,
}

impl IllegalReason {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Unmappable => "unmappable",
            Self::IllegalChoice => "illegal_choice",
        }
    }
}

/// 桥接错误：每个变体只映射一个 §3.7 错误码。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BridgeError {
    IllegalAction { reason: IllegalReason },
    StaleWindow { expected: u64, received: u64 },
    WallInvalid { detail: String },
    ProtocolError { detail: String },
    InternalError { detail: String },
}

impl BridgeError {
    /// §3.7 错误码字符串（不复制常量表：码值在此唯一给出）。
    pub const fn code(&self) -> &'static str {
        match self {
            Self::IllegalAction { .. } => "ILLEGAL_ACTION",
            Self::StaleWindow { .. } => "STALE_WINDOW",
            Self::WallInvalid { .. } => "WALL_INVALID",
            Self::ProtocolError { .. } => "PROTOCOL_ERROR",
            Self::InternalError { .. } => "INTERNAL_ERROR",
        }
    }

    /// 是否终止会话（`fatal=true` → 会话转 `Failed`）。
    pub const fn fatal(&self) -> bool {
        matches!(self, Self::WallInvalid { .. } | Self::InternalError { .. })
    }

    pub fn detail(&self) -> String {
        match self {
            Self::IllegalAction { reason } => format!("reason={}", reason.as_str()),
            Self::StaleWindow { expected, received } => {
                format!("expected window {expected}, received {received}")
            }
            Self::WallInvalid { detail } | Self::ProtocolError { detail } | Self::InternalError { detail } => {
                detail.clone()
            }
        }
    }

    /// `ILLEGAL_ACTION` 额外的 `reason` 字段（其余码为 `None`）。
    pub fn reason(&self) -> Option<&'static str> {
        match self {
            Self::IllegalAction { reason } => Some(reason.as_str()),
            _ => None,
        }
    }
}

impl std::fmt::Display for BridgeError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(&format!("{}: {}", self.code(), self.detail()))
    }
}

impl std::error::Error for BridgeError {}
