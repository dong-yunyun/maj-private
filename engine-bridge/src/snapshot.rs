//! 快照捕获/校验/恢复（design-p2 §2.2 F-009 / IF-R11~R13 / §3.8 `snapshot.json`）。
//!
//! 状态摘要复用 `record_out::digest_of`（单一实现，不复制第二套 SHA-256）。

use std::time::{SystemTime, UNIX_EPOCH};

use riichi_mahjong::engine::{GameState, SnapshotError};
use serde::{Deserialize, Serialize};

/// 状态摘要（hex64）：对规范 JSON 取 SHA-256。
pub fn digest(state: &GameState) -> String {
    crate::record_out::digest_of(state)
}

/// `snapshot.json` 的载荷（§3.8）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Snapshot {
    pub commit_seq: u32,
    pub round_index: u16,
    pub digest: String,
    pub state: GameState,
    pub captured_at: u64,
}

/// IF-R11：捕获当前状态。
pub fn capture(state: &GameState, commit_seq: u32, round_index: u16) -> Snapshot {
    Snapshot {
        commit_seq,
        round_index,
        digest: digest(state),
        state: state.clone(),
        captured_at: now_epoch_seconds(),
    }
}

/// IF-R12：恢复；摘要不符即拒绝（`INTERNAL_ERROR`）。
pub fn restore(snapshot: &Snapshot, expect_digest: Option<&str>) -> Result<GameState, SnapshotError> {
    let actual = digest(&snapshot.state);
    if let Some(expected) = expect_digest {
        if actual != expected {
            return Err(SnapshotError::InvalidField("snapshot digest mismatch"));
        }
    }
    if actual != snapshot.digest {
        return Err(SnapshotError::InvalidField("snapshot self digest mismatch"));
    }
    snapshot.state.validate_snapshot_fields()?;
    Ok(snapshot.state.clone())
}

fn now_epoch_seconds() -> u64 {
    SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0)
}
