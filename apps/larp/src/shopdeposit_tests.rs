//! Storefront collection and BuckMe receipts across sessions.
use super::*;
use crate::shopmoney::Outcome;

fn coffee_shop() -> State {
    let mut s = State::default();
    s.owned[0] = true;
    s.last[0] = DAY;
    s
}

fn collect(s: &mut State, at: i64, received: u32) {
    let amount = takings(s, 0, at);
    let outcome = Outcome {
        ask: Ask::Income(amount),
        state: Some(if received == 0 { 6 } else { 5 }),
        code: 0,
        before: 100,
        after: 100 + i64::from(received),
    };
    finish(s, What::Collect { i: 0, amount, at }, &outcome, at);
}

#[test]
fn default_batch_matches_every_account_and_allows_early_collection() {
    let mut s = coffee_shop();
    assert!(auto_deposit());
    collect(&mut s, DAY + DAY / 2, 450);
    assert_eq!(takings(&s, 0, DAY + DAY / 2), 0);
    assert_eq!(deposit_batch(&s, 2 * DAY, true)[0].due, 0);
    s.owned.fill(true);
    s.last.fill(DAY);
    let now = 2 * DAY + DAY / 2;
    let batch = deposit_batch(&s, now, auto_deposit());
    assert_eq!(batch, std::array::from_fn(|i| balance(&s, i, now)));
    assert!(batch.iter().all(|t| t.due > 0));
    let full_days = batch.iter().map(|t| t.due).sum();
    settle(&batch, full_days, &mut s.last, &mut s.unpaid);
    assert_eq!(takings(&s, 0, now), 450);
    assert!(deposit_batch(&s, now, true).iter().all(|t| t.due == 0));
}

#[test]
fn sleep_in_manual_mode_leaves_every_storefront_at_the_door_but_pays_dividends() {
    let mut s = State::default();
    s.owned[..N].fill(true);
    s.last.fill(DAY);
    let wake = 2 * DAY + 6 * 3600;
    assert_eq!(
        deposit_batch(&s, wake, false),
        [Takings::default(); ACCOUNTS]
    );
    assert_eq!(takings(&s, 0, wake), 1_125);
    s.owned[COMPANY] = true;
    let batch = deposit_batch(&s, wake, false);
    assert_eq!(batch[COMPANY].due, dividend());
    assert!(batch[..N].iter().all(|t| t.due == 0));
    settle(&batch, dividend(), &mut s.last, &mut s.unpaid);
    assert_eq!(s.last[..N], [DAY; N]);
    assert_eq!(takings(&s, 0, wake), 1_125);
    assert_eq!(deposit_batch(&s, wake, false)[COMPANY].due, 0);
    assert_eq!(deposit_batch(&s, 3 * DAY, false)[COMPANY].due, dividend());
}

#[test]
fn refused_and_partial_door_collections_leave_only_the_unpaid_balance() {
    let mut s = coffee_shop();
    let now = 2 * DAY;
    assert_eq!(deposit_batch(&s, now, false)[0].due, 0);
    collect(&mut s, now, 0);
    assert_eq!(takings(&s, 0, now), 900);
    collect(&mut s, now, 350);
    let saved = account_lines(&s);
    restore_accounts(&mut s, &saved);
    assert_eq!(takings(&s, 0, now), 550);
    assert_eq!(deposit_batch(&s, now, false)[0].due, 0);
    collect(&mut s, now, 550);
    assert_eq!(takings(&s, 0, now), 0);
    assert_eq!(deposit_batch(&s, now, true)[0].due, 0);
    assert_eq!(takings(&s, 0, now + DAY / 2), 450);
}

#[test]
fn manual_safe_stops_at_capacity_and_does_not_replay_overflow() {
    let mut s = coffee_shop();
    let now = 10 * DAY;
    assert_eq!(deposit_batch(&s, now, false)[0].due, 0);
    assert_eq!(takings(&s, 0, now), 1_800);
    collect(&mut s, now, 1_800);
    assert_eq!(takings(&s, 0, now + DAY), 900);
    let ini = crate::shopconfig::parse("[businesses]\nauto_deposit = 0\ntakings_wait_days = 7");
    let days = ini.values[crate::shopconfig::K::TAKINGS_WAIT_DAYS as usize] as i64;
    let upgraded = upgrades::per_day_with(900, 3);
    assert_eq!(accrued(DAY, 0, now, upgraded, days).waiting, 7 * 1_350);
}

#[test]
fn legacy_save_keeps_its_clock_when_switching_to_manual_then_back() {
    let mut s = State::default();
    restore_accounts(&mut s, &[format!("b {:08x} 1 {DAY}", BUSINESSES[0].key)]);
    let now = 2 * DAY + DAY / 2;
    assert_eq!(deposit_batch(&s, now, false)[0].due, 0);
    assert_eq!(takings(&s, 0, now), 1_350);
    let saved = account_lines(&s);
    restore_accounts(&mut s, &saved);
    let batch = deposit_batch(&s, now, true);
    assert_eq!(batch[0].due, 900);
    settle(&batch, 900, &mut s.last, &mut s.unpaid);
    assert_eq!(takings(&s, 0, now), 450);
    assert_eq!(deposit_batch(&s, now, true)[0].due, 0);
}

#[test]
fn a_saved_automatic_request_survives_manual_mode_and_settles_only_once() {
    let mut s = coffee_shop();
    let at = 2 * DAY;
    let receipt = daily::Receipt::parse(&[
        "80000000000000000000000000000001",
        "80000000000000000000000000000002",
        "1",
        "1000",
        "900",
    ])
    .unwrap();
    s.daily = Some(Payday {
        receipt,
        batch: deposit_batch(&s, at, true),
        at,
    });
    let pending = account_lines(&s);
    restore_accounts(&mut s, &pending);
    assert_eq!(deposit_batch(&s, at, false)[0].due, 0);
    finish_daily(&mut s, daily::Result::Waiting, 100);
    assert_eq!(account_lines(&s), pending);
    finish_daily(&mut s, daily::Result::Uncertain, 200);
    let held = account_lines(&s);
    restore_accounts(&mut s, &held);
    assert!(s.daily.as_ref().unwrap().receipt.held);
    finish_daily(&mut s, daily::Result::Credited(900), 5300);
    assert_eq!(takings(&s, 0, at), 0);
    restore_accounts(&mut s, &pending);
    finish_daily(&mut s, daily::Result::Refused, 100);
    assert_eq!(takings(&s, 0, at), 900);
    assert!(s.daily.is_none());
    restore_accounts(&mut s, &pending);
    finish_daily(&mut s, daily::Result::Credited(400), 100);
    finish_daily(&mut s, daily::Result::Credited(400), 200);
    assert_eq!(takings(&s, 0, at), 500);
    assert_eq!(deposit_batch(&s, at, false)[0].due, 0);
    collect(&mut s, at, 500);
    assert_eq!(takings(&s, 0, at), 0);
}
