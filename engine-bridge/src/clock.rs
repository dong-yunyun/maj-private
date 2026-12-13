//! µs 计时与分位数收集（design-p2 §2.2 F-013 / IF-R18）。

use std::time::Instant;

/// 一次性计时作用域：`elapsed_us()` 取自 `Scope::start()` 起的微秒数。
#[derive(Debug, Clone, Copy)]
pub struct Scope {
    start: Instant,
}

impl Scope {
    pub fn start() -> Self {
        Self { start: Instant::now() }
    }

    pub fn elapsed_us(self) -> u32 {
        u32::try_from(self.start.elapsed().as_micros()).unwrap_or(u32::MAX)
    }
}

impl Default for Scope {
    fn default() -> Self {
        Self::start()
    }
}

/// 分位数快照（`P50/P95/max`，单位 µs）。
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct QuantileSnapshot {
    pub count: usize,
    pub p50: u32,
    pub p95: u32,
    pub max: u32,
    pub mean: u64,
}

/// 分位数收集器：`push` 累积样本，`snapshot` 排序后取最近秩位。
#[derive(Debug, Clone, Default)]
pub struct Quantiles {
    samples: Vec<u32>,
    sum: u64,
}

impl Quantiles {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn with_capacity(capacity: usize) -> Self {
        Self { samples: Vec::with_capacity(capacity), sum: 0 }
    }

    pub fn push(&mut self, us: u32) {
        self.samples.push(us);
        self.sum += u64::from(us);
    }

    pub fn len(&self) -> usize {
        self.samples.len()
    }

    pub fn is_empty(&self) -> bool {
        self.samples.is_empty()
    }

    pub fn snapshot(&self) -> QuantileSnapshot {
        if self.samples.is_empty() {
            return QuantileSnapshot::default();
        }
        let mut sorted = self.samples.clone();
        sorted.sort_unstable();
        let pick = |percent: usize| -> u32 {
            // 最近秩位（nearest-rank）：ceil(percent/100 * n) - 1
            let n = sorted.len();
            let rank = (percent * n).div_ceil(100);
            sorted[rank.saturating_sub(1).min(n - 1)]
        };
        QuantileSnapshot {
            count: sorted.len(),
            p50: pick(50),
            p95: pick(95),
            max: *sorted.last().unwrap(),
            mean: self.sum / sorted.len() as u64,
        }
    }
}
