//! 窗口原语驱动（design-p2 §2.2 F-005 / IF-R01~R03 / §3.2）。
//!
//! 三条硬语义：
//!   1. `AwaitWall` / `Choose` / `Finished` 三态全部处理；
//!   2. `Locked` **立即 break 出座位循环**并回外层 `next()`（不再向该窗口提交）；
//!   3. **每次提交后一律以 `next()` 重算 pending，绝不缓存**。

use riichi_mahjong::core::{Action, Response, Seat, Wall};
use riichi_mahjong::engine::{
    Choice, ChoiceOptions, Engine, GameChange, GameMessage, GameState, NextStep, RejectReason,
    StepResult, SubmitStatus, WindowId,
};
use riichi_mahjong::rules::{GameConfig, RulesError};

use crate::errors::BridgeError;
use crate::invariants::{check_step, InvariantReport, SeqCounter};

/// 一次提交的结果（§3.7 状态语义）。
#[derive(Debug)]
pub enum SubmitOutcome {
    /// 引擎接受；`invariant` 已全量校验并推进 `seq`。
    Accepted { invariant: InvariantReport, next: NextStep, changes: Vec<GameChange> },
    /// 窗口被其他座位的选择结算关闭；同样全量校验并推进 `seq`（D-P2-01）。
    Locked { invariant: InvariantReport, next: NextStep, changes: Vec<GameChange> },
    /// 引擎拒绝；**不产 `invariant{}`、不推 `seq`**（D-P2-09）。
    Rejected { reason: RejectReason, next: NextStep, changes: Vec<GameChange> },
}

impl SubmitOutcome {
    pub const fn status_str(&self) -> &'static str {
        match self {
            Self::Accepted { .. } => "accepted",
            Self::Locked { .. } => "locked",
            Self::Rejected { .. } => "rejected",
        }
    }

    /// `events.jsonl`（引擎 `RecordLine`）的 `message_processed.status` 用到的原值。
    pub fn submit_status(&self) -> SubmitStatus {
        match self {
            Self::Accepted { .. } => SubmitStatus::Accepted,
            Self::Locked { .. } => SubmitStatus::Locked,
            Self::Rejected { reason, .. } => SubmitStatus::Rejected(*reason),
        }
    }

    pub fn changes(&self) -> &[GameChange] {
        match self {
            Self::Accepted { changes, .. }
            | Self::Locked { changes, .. }
            | Self::Rejected { changes, .. } => changes,
        }
    }

    pub fn invariant(&self) -> Option<&InvariantReport> {
        match self {
            Self::Accepted { invariant, .. } | Self::Locked { invariant, .. } => Some(invariant),
            Self::Rejected { .. } => None,
        }
    }

    /// 该次提交后的引擎 `next`（回执里 `next{kind,window_id,pending}` 的来源）。
    pub fn next(&self) -> &NextStep {
        match self {
            Self::Accepted { next, .. } | Self::Locked { next, .. } | Self::Rejected { next, .. } => next,
        }
    }
}

/// 一个窗口的推进统计。
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct WindowProgress {
    pub submitted: u32,
    pub locked_breaks: u32,
    pub accepted: u32,
    pub rejected: u32,
}

/// 窗口原语：`next` / `options` / `submit`。
pub struct Driver {
    engine: Engine,
    seq: SeqCounter,
    /// 自上次 `take_reports()` 以来每次 accepted/locked 的校验报告（供压测与 `[invariant]` 日志）。
    reports: Vec<InvariantReport>,
}

impl Driver {
    pub fn new(config: GameConfig) -> Result<Self, RulesError> {
        Ok(Self { engine: Engine::new(config)?, seq: SeqCounter::new(), reports: Vec::new() })
    }

    pub fn from_state(state: GameState) -> Result<Self, BridgeError> {
        let engine = Engine::from_state(state)
            .map_err(|error| BridgeError::InternalError { detail: format!("from_state: {error:?}") })?;
        Ok(Self { engine, seq: SeqCounter::new(), reports: Vec::new() })
    }

    /// 取出自上次调用以来的全部校验报告（调用方负责记录/上报）。
    pub fn take_reports(&mut self) -> Vec<InvariantReport> {
        std::mem::take(&mut self.reports)
    }

    /// IF-R01。
    pub fn next(&self) -> NextStep {
        self.engine.next()
    }

    /// IF-R02：`None` 表示该座位不在 pending。
    pub fn options(&self, window_id: WindowId, seat: Seat) -> Option<ChoiceOptions<'_>> {
        self.engine.options(window_id, seat)
    }

    pub fn state(&self) -> &GameState {
        self.engine.state()
    }

    pub fn invariant_seq(&self) -> u32 {
        self.seq.current()
    }

    pub fn is_finished(&self) -> bool {
        matches!(self.engine.next(), NextStep::Finished)
    }

    /// 提交牌山（`AwaitWall`）。
    pub fn submit_wall(&mut self, window_id: WindowId, wall: Wall) -> SubmitOutcome {
        self.submit(GameMessage::Wall { window_id, wall })
    }

    /// IF-R03：提交并做每步全量校验（仅 `accepted`/`locked` 校验并推 `seq`）。
    pub fn submit(&mut self, message: GameMessage) -> SubmitOutcome {
        let result = self.engine.submit(message);
        let next = result.next.clone();
        let changes = result.changes;
        match result.status {
            SubmitStatus::Accepted => {
                let invariant = check_step(self.engine.state(), &mut self.seq);
                self.reports.push(invariant.clone());
                SubmitOutcome::Accepted { invariant, next, changes }
            }
            SubmitStatus::Locked => {
                // D-P2-01：`Locked` 也全量校验并推进 `seq`。
                let invariant = check_step(self.engine.state(), &mut self.seq);
                self.reports.push(invariant.clone());
                SubmitOutcome::Locked { invariant, next, changes }
            }
            SubmitStatus::Rejected(reason) => {
                // D-P2-09：`rejected` 不校验、不推 `seq`。
                SubmitOutcome::Rejected { reason, next, changes }
            }
        }
    }

    /// 处理**当前一个窗口**：每轮都重新取 `next()` 重算 pending，绝不缓存。
    ///
    /// `Locked` → 立即终止本窗口的座位循环；`Rejected` → 只记录并终止本窗口
    /// （重试/降级由会话层 W4 决定，见 §7）。
    pub fn respond_one_window<F>(&mut self, mut pick: F) -> Result<WindowProgress, BridgeError>
    where
        F: FnMut(&OwnedChoiceOptions) -> Option<Choice>,
    {
        let NextStep::Choose { window_id, .. } = self.engine.next() else {
            return Ok(WindowProgress::default());
        };

        let mut progress = WindowProgress::default();
        loop {
            // 每一轮都重新读取 next()：pending 不缓存。
            let (current_window, pending) = match self.engine.next() {
                NextStep::Choose { window_id, pending } => (window_id, pending),
                _ => break,
            };
            if current_window != window_id {
                break;
            }
            let Some(seat) = pending.iter().find(|(_, is_pending)| **is_pending).map(|(seat, _)| seat)
            else {
                break;
            };

            let owned = self.owned_options(window_id, seat)?;
            let Some(choice) = pick(&owned) else {
                return Err(BridgeError::InternalError {
                    detail: format!("no legal choice available for {seat:?}"),
                });
            };

            match self.submit(GameMessage::Choose { window_id, seat, choice }) {
                SubmitOutcome::Accepted { .. } => {
                    progress.submitted += 1;
                    progress.accepted += 1;
                }
                SubmitOutcome::Locked { .. } => {
                    // 立即 break 出座位循环，回外层 next()。
                    progress.submitted += 1;
                    progress.locked_breaks += 1;
                    break;
                }
                SubmitOutcome::Rejected { reason, .. } => {
                    // 该窗口的拒绝计数由调用方（会话层 W4）处理；此处直接上报，不再攒 progress。
                    let detail = format!("engine rejected choice: {reason:?}");
                    return Err(BridgeError::InternalError { detail });
                }
            }
        }
        Ok(progress)
    }

    fn owned_options(
        &self,
        window_id: WindowId,
        seat: Seat,
    ) -> Result<OwnedChoiceOptions, BridgeError> {
        match self.engine.options(window_id, seat) {
            Some(ChoiceOptions::Actions(actions)) => Ok(OwnedChoiceOptions::Actions(actions.to_vec())),
            Some(ChoiceOptions::Responses(responses)) => {
                Ok(OwnedChoiceOptions::Responses(responses.to_vec()))
            }
            None => Err(BridgeError::InternalError { detail: format!("no options for {seat:?}") }),
        }
    }
}

/// 从引擎借用中脱出的选择集快照。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum OwnedChoiceOptions {
    Actions(Vec<Action>),
    Responses(Vec<Response>),
}

impl OwnedChoiceOptions {
    pub fn len(&self) -> usize {
        match self {
            Self::Actions(actions) => actions.len(),
            Self::Responses(responses) => responses.len(),
        }
    }

    pub fn is_empty(&self) -> bool {
        self.len() == 0
    }

    /// 默认降级策略：优先 `Tsumo`/`Ron`，其次首个打牌/`Pass`，最后取首项（W4 的 `choices[0]`）。
    pub fn default_action(&self) -> Option<Choice> {
        match self {
            Self::Actions(actions) => actions
                .iter()
                .find(|action| matches!(action, Action::Tsumo))
                .or_else(|| actions.iter().find(|action| matches!(action, Action::Discard(_))))
                .or_else(|| actions.first())
                .map(|action| Choice::Action(action.clone())),
            Self::Responses(responses) => responses
                .iter()
                .find(|response| matches!(response, Response::Ron))
                .or_else(|| responses.iter().find(|response| matches!(response, Response::Pass)))
                .or_else(|| responses.first())
                .map(|response| Choice::Response(response.clone())),
        }
    }
}
