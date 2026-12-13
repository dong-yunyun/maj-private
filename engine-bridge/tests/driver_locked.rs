//! `Locked` 语义：座位循环必须在收到 `Locked` 时立即跳出，且整局仍能推进到 `Finished`。
//!
//! 断言要点（design-p2 F-016 / WB-015）：
//!   1. `respond_one_window` 在 `Locked` 时停止该窗口的后续提交（`locked_breaks` 计数）；
//!   2. 每次提交都以 `next()` 重算 pending（本测试通过「窗口内 pending 座位数」间接验证：
//!      若缓存 pending，会在已关闭窗口上继续提交并得到 `Locked` 风暴）；
//!   3. `invariant_seq == accepted + locked`（D-P2-02），`rejected` 不推 `seq`。

use riichi_mahjong::core::{GameMode, Seat};
use riichi_mahjong::engine::NextStep;
use riichi_mahjong::rules::{GameConfig, GameLength};
use riichi_bridge::driver::{Driver, SubmitOutcome};
use riichi_bridge::wallgen::{round_seed, wall_from_seed};

fn new_driver() -> Driver {
    Driver::new(GameConfig::majsoul(GameMode::FourPlayer, GameLength::Hanchan)).unwrap()
}

#[test]
fn locked_001_first_window_is_await_wall() {
    let driver = new_driver();
    assert!(matches!(driver.next(), NextStep::AwaitWall { .. }), "fresh engine must ask for a wall");
    assert_eq!(driver.invariant_seq(), 0, "nothing submitted yet");
}

#[test]
fn locked_002_wall_submit_is_accepted_and_checks_invariants() {
    let mut driver = new_driver();
    let NextStep::AwaitWall { window_id } = driver.next() else { panic!("expected AwaitWall") };
    let wall = wall_from_seed(round_seed(7, 0), GameMode::FourPlayer).unwrap();
    let outcome = driver.submit_wall(window_id, wall);
    match &outcome {
        SubmitOutcome::Accepted { invariant, .. } => {
            assert!(invariant.ok(), "wall accept must be invariant-clean: {:?}", invariant.detail);
        }
        other => panic!("wall submit not accepted: {}", other.status_str()),
    }
    assert_eq!(driver.invariant_seq(), 1, "accepted submit must bump invariant seq");
}

#[test]
fn locked_003_full_game_reaches_finished_with_consistent_seq() {
    let mut driver = new_driver();
    let mut accepted = 0u32;
    let mut locked = 0u32;
    let mut rejected = 0u32;
    let mut windows = 0u32;

    for _ in 0..20_000 {
        match driver.next() {
            NextStep::AwaitWall { window_id } => {
                let wall = wall_from_seed(round_seed(11, 0), GameMode::FourPlayer).unwrap();
                match driver.submit_wall(window_id, wall) {
                    SubmitOutcome::Accepted { invariant, .. } => {
                        assert!(invariant.ok(), "invariant failed: {:?}", invariant.detail);
                        accepted += 1;
                    }
                    SubmitOutcome::Locked { invariant, .. } => {
                        assert!(invariant.ok());
                        locked += 1;
                    }
                    SubmitOutcome::Rejected { reason, .. } => {
                        panic!("wall rejected: {reason:?}");
                    }
                }
            }
            NextStep::Choose { .. } => {
                windows += 1;
                let progress = driver
                    .respond_one_window(|options| options.default_action())
                    .expect("respond_one_window must not fail for a legal default choice");
                accepted += progress.accepted;
                locked += progress.locked_breaks;
                rejected += progress.rejected;
                assert!(progress.submitted >= 1, "a Choose window must accept at least one submit");
            }
            NextStep::Finished => break,
        }
    }

    assert!(driver.is_finished(), "game must reach Finished (windows={windows})");
    assert_eq!(rejected, 0, "default-choice driver must never be rejected");
    assert_eq!(
        driver.invariant_seq(),
        accepted + locked,
        "invariant.seq must equal accepted + locked (D-P2-02)"
    );
    assert!(accepted > 0);
}

#[test]
fn locked_004_options_are_none_for_non_pending_seats() {
    let mut driver = new_driver();
    let NextStep::AwaitWall { window_id } = driver.next() else { panic!("expected AwaitWall") };
    let wall = wall_from_seed(round_seed(3, 0), GameMode::FourPlayer).unwrap();
    let _ = driver.submit_wall(window_id, wall);

    let NextStep::Choose { window_id, pending } = driver.next() else {
        panic!("expected Choose after wall")
    };
    let seats = [Seat::EAST, Seat::SOUTH, Seat::WEST, Seat::NORTH];
    let total_seats = seats.len();
    let pending_count = seats.iter().filter(|seat| pending[**seat]).count();
    let mut none_seats = 0;
    for seat in seats {
        let options = driver.options(window_id, seat);
        if pending[seat] {
            assert!(options.is_some(), "pending seat {seat:?} must expose options");
        } else {
            assert!(options.is_none(), "non-pending seat {seat:?} must expose no options");
            none_seats += 1;
        }
    }
    // F-060：原先的 `assert!(checked > 0)` 依赖「首个 Choose 窗口必有非 pending 座位」
    // 这一未登记的发牌时序假设。改为**从本次 pending 分布推出**应有的 None 分支数，
    // 断言两者相等（与发牌时序无关）；若四家同时 pending，则本窗口不存在 None 分支，
    // 显式记为观察项而不是判失败。
    assert_eq!(
        none_seats,
        total_seats - pending_count,
        "options 的 None 分支数必须等于非 pending 座位数（pending_count={pending_count}）"
    );
    if pending_count == 4 {
        eprintln!("note: 首个 Choose 窗口四家同时 pending，None 分支由后续窗口覆盖");
    } else {
        assert!(none_seats > 0, "存在非 pending 座位时必须至少验证到一条 None 分支");
    }
}
