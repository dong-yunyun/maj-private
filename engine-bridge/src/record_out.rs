//! 记录行与 `replay_chain`（design-p2 §2.2 F-010 / IF-R14~R15 / §3.8 `settlement.json`）。
//!
//! 本文件同时是「可序列化载荷 → hex64 摘要」的**唯一实现**（`digest_of`/`hex`），
//! `snapshot.rs` 的状态摘要复用同一实现，避免第二套等价 SHA-256 逻辑。

use serde::{Deserialize, Serialize};
use serde_json::Value;
use sha2::{Digest, Sha256};

/// 字节串 → 小写 hex。`sha2 0.11` 的 `finalize()` 返回数组，不再实现 `LowerHex`。
pub fn hex(bytes: &[u8]) -> String {
    let mut out = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        out.push_str(&format!("{byte:02x}"));
    }
    out
}

/// 对任意可序列化载荷取 SHA-256（hex64）。
pub fn digest_of<T: Serialize>(value: &T) -> String {
    let bytes = serde_json::to_vec(value).unwrap_or_default();
    let mut hasher = Sha256::new();
    hasher.update(&bytes);
    hex(&hasher.finalize())
}

/// 一行引擎记录（`events.jsonl` 的元素）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RecordLine {
    pub n: u32,
    pub digest: String,
    pub payload: Value,
}

/// `replay_chain.steps[]` 的元素。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ChainEntry {
    pub n: u32,
    pub digest: String,
}

/// IF-R14：把一步结果追加为记录行（`n` 单调、`digest` 覆盖载荷）。
pub fn append_processed(n: u32, payload: Value) -> RecordLine {
    let digest = digest_of(&payload);
    RecordLine { n, digest, payload }
}

/// IF-R15：链式推进（前一环摘要 + 本行 → 本环摘要）。
pub fn chain_step(prev_digest: Option<&str>, line: &RecordLine) -> ChainEntry {
    let mut hasher = Sha256::new();
    if let Some(prev) = prev_digest {
        hasher.update(prev.as_bytes());
    }
    hasher.update(line.digest.as_bytes());
    hasher.update(line.n.to_le_bytes());
    ChainEntry { n: line.n, digest: hex(&hasher.finalize()) }
}
