//! Fixed synthetic evidence expectations, independent of the evaluator.
//! Presence/absence is Boolean. Confidence is fixed at one and is not calibrated.
//! Assertions below are requirements: known failures must remain visible.

use lemmalog::{Ann, Engine, Value};
use std::collections::BTreeSet;

const RULES: &str = r#"
claim_rule: claim(C) :- support(S,C).
consumer_rule: consumer(C) :- claim(C).
denial_rule: denied(C) :- refute(S,C).
conflict_rule: conflict(C) :- claim(C), denied(C).
absence_rule: absence_marker(C) :- candidate(C), !claim(C).
eligible_rule: eligible(C) :- claim(C), !blocked(C).
"#;

fn engine() -> Engine {
    let mut engine = Engine::new();
    engine.install_program(RULES).unwrap();
    engine
}

fn values(engine: &mut Engine, arguments: &[&str]) -> Vec<Value> {
    arguments.iter().map(|value| engine.sym(value)).collect()
}

fn add(engine: &mut Engine, predicate: &str, arguments: &[&str], source: &str) -> bool {
    let arguments = values(engine, arguments);
    engine.declare(predicate, &arguments, Ann::base(1.0, [source]))
}

fn remove(engine: &mut Engine, predicate: &str, arguments: &[&str]) -> bool {
    let arguments = values(engine, arguments);
    engine.retract(predicate, &arguments)
}

fn present(engine: &mut Engine, predicate: &str, arguments: &[&str]) -> bool {
    let arguments = values(engine, arguments);
    engine.fact(predicate, &arguments).is_some()
}

fn sources(engine: &mut Engine, predicate: &str, arguments: &[&str]) -> BTreeSet<String> {
    let arguments = values(engine, arguments);
    engine.fact(predicate, &arguments).unwrap().ann.prov.clone()
}

fn expected(values: &[&str]) -> BTreeSet<String> {
    values.iter().map(|value| (*value).to_owned()).collect()
}

fn print_proof(engine: &mut Engine) {
    let claim = engine.sym("c");
    println!("{}", engine.why("consumer", &[claim]));
}

#[test]
fn boolean_retraction_preserves_second_support_and_removes_last() {
    let mut e = engine();
    add(&mut e, "support", &["assertion-a", "c"], "source-a@1");
    add(&mut e, "support", &["assertion-b", "c"], "source-b@1");
    e.run();
    assert!(present(&mut e, "consumer", &["c"]));
    assert!(remove(&mut e, "support", &["assertion-a", "c"]));
    e.run();
    assert!(present(&mut e, "consumer", &["c"]));
    assert!(remove(&mut e, "support", &["assertion-b", "c"]));
    e.run();
    assert!(!present(&mut e, "consumer", &["c"]));
    assert!(!present(&mut e, "claim", &["c"]));
}

#[test]
fn remaining_support_receipt_must_exclude_retracted_source() {
    let mut e = engine();
    add(&mut e, "support", &["assertion-a", "c"], "source-a@1");
    add(&mut e, "support", &["assertion-b", "c"], "source-b@1");
    add(&mut e, "support", &["unrelated", "other"], "source-other@1");
    e.run();
    assert!(present(&mut e, "consumer", &["c"]));
    assert!(remove(&mut e, "support", &["assertion-a", "c"]));
    e.run();
    assert!(present(&mut e, "consumer", &["c"]));
    print_proof(&mut e);
    assert_eq!(
        sources(&mut e, "consumer", &["c"]),
        expected(&["source-b@1"])
    );
    assert!(remove(&mut e, "support", &["assertion-b", "c"]));
    e.run();
    assert!(!present(&mut e, "consumer", &["c"]));
    assert!(present(&mut e, "consumer", &["other"]));
}

#[test]
fn missing_evidence_is_distinct_from_explicit_refutation() {
    let mut e = engine();
    add(&mut e, "candidate", &["missing"], "scope@1");
    add(&mut e, "candidate", &["negative"], "scope@1");
    add(&mut e, "refute", &["assertion-n", "negative"], "source-n@1");
    e.run();
    assert!(!present(&mut e, "denied", &["missing"]));
    assert!(present(&mut e, "denied", &["negative"]));
    // Default negation detects absence in both cases; it is not explicit denial.
    assert!(present(&mut e, "absence_marker", &["missing"]));
    assert!(present(&mut e, "absence_marker", &["negative"]));
}

#[test]
fn conflicting_sources_preserve_both_claim_and_refutation() {
    let mut e = engine();
    add(&mut e, "support", &["assertion-a", "c"], "source-a@1");
    add(&mut e, "refute", &["assertion-b", "c"], "source-b@1");
    e.run();
    assert!(present(&mut e, "claim", &["c"]));
    assert!(present(&mut e, "denied", &["c"]));
    assert!(present(&mut e, "conflict", &["c"]));
    assert_eq!(
        sources(&mut e, "conflict", &["c"]),
        expected(&["source-a@1", "source-b@1"])
    );
    assert!(!present(&mut e, "claim", &["unrelated"]));
}

#[test]
fn explicit_retract_then_replacement_updates_source_revision() {
    let mut e = engine();
    add(&mut e, "support", &["assertion-a", "c"], "source-a@1");
    e.run();
    assert!(remove(&mut e, "support", &["assertion-a", "c"]));
    assert!(add(&mut e, "support", &["assertion-a", "c"], "source-a@2"));
    e.run();
    print_proof(&mut e);
    assert_eq!(
        sources(&mut e, "consumer", &["c"]),
        expected(&["source-a@2"])
    );
}

#[test]
fn late_independent_support_must_propagate_to_descendant_receipt() {
    let mut e = engine();
    add(&mut e, "support", &["assertion-a", "c"], "source-a@1");
    e.run();
    assert!(add(&mut e, "support", &["assertion-b", "c"], "source-b@1"));
    e.run();
    assert!(present(&mut e, "consumer", &["c"]));
    print_proof(&mut e);
    assert_eq!(
        sources(&mut e, "claim", &["c"]),
        expected(&["source-a@1", "source-b@1"])
    );
    assert_eq!(
        sources(&mut e, "consumer", &["c"]),
        expected(&["source-a@1", "source-b@1"])
    );
}

#[test]
fn new_annotation_source_on_existing_fact_must_reach_claim_receipt() {
    let mut e = engine();
    add(&mut e, "support", &["same-assertion", "c"], "source-a@1");
    e.run();
    assert!(!add(
        &mut e,
        "support",
        &["same-assertion", "c"],
        "source-b@1"
    ));
    e.run();
    print_proof(&mut e);
    assert_eq!(
        sources(&mut e, "support", &["same-assertion", "c"]),
        expected(&["source-a@1", "source-b@1"])
    );
    assert_eq!(
        sources(&mut e, "consumer", &["c"]),
        expected(&["source-a@1", "source-b@1"])
    );
}

#[test]
fn explicit_full_invalidation_refreshes_new_source_annotations() {
    let mut e = engine();
    add(&mut e, "support", &["same-assertion", "c"], "source-a@1");
    e.run();
    add(&mut e, "support", &["same-assertion", "c"], "source-b@1");
    e.invalidate_derived();
    e.run();
    assert_eq!(
        sources(&mut e, "consumer", &["c"]),
        expected(&["source-a@1", "source-b@1"])
    );
    add(&mut e, "support", &["new-assertion", "c"], "source-c@1");
    e.invalidate_derived();
    e.run();
    assert_eq!(
        sources(&mut e, "consumer", &["c"]),
        expected(&["source-a@1", "source-b@1", "source-c@1"])
    );
}

#[test]
fn full_invalidation_removes_stale_sources_after_retraction_and_revision() {
    let mut e = engine();
    add(&mut e, "support", &["assertion-a", "c"], "source-a@1");
    add(&mut e, "support", &["assertion-b", "c"], "source-b@1");
    e.run();
    remove(&mut e, "support", &["assertion-a", "c"]);
    e.invalidate_derived();
    e.run();
    assert_eq!(
        sources(&mut e, "consumer", &["c"]),
        expected(&["source-b@1"])
    );
    remove(&mut e, "support", &["assertion-b", "c"]);
    add(&mut e, "support", &["assertion-b", "c"], "source-b@2");
    e.invalidate_derived();
    e.run();
    assert_eq!(
        sources(&mut e, "consumer", &["c"]),
        expected(&["source-b@2"])
    );
}

#[test]
fn growing_negated_premise_invalidates_then_retraction_restores() {
    let mut e = engine();
    add(&mut e, "support", &["assertion-a", "c"], "source-a@1");
    e.run();
    assert!(present(&mut e, "eligible", &["c"]));
    add(&mut e, "blocked", &["c"], "source-b@1");
    e.run();
    assert!(!present(&mut e, "eligible", &["c"]));
    assert!(remove(&mut e, "blocked", &["c"]));
    e.run();
    assert!(present(&mut e, "eligible", &["c"]));
}

#[test]
fn recursive_cycle_terminates_without_self_support_after_retraction() {
    let mut e = Engine::new();
    e.install_program("reach(X,Y) :- edge(X,Y). reach(X,Z) :- reach(X,Y), edge(Y,Z).")
        .unwrap();
    add(&mut e, "edge", &["a", "b"], "edge-ab@1");
    add(&mut e, "edge", &["b", "a"], "edge-ba@1");
    e.run();
    assert_eq!(e.relation_keys("reach").len(), 4);
    assert_eq!(e.run(), 0);
    assert!(remove(&mut e, "edge", &["a", "b"]));
    e.run();
    assert_eq!(e.relation_keys("reach").len(), 1);
    assert!(present(&mut e, "reach", &["b", "a"]));
}

#[test]
fn clock_advance_with_documented_invalidation_expires_a_view() {
    let mut e = Engine::new();
    e.install_program("current(C) :- evidence(C,Start,End), now(T), Start =< T, T < End.")
        .unwrap();
    let claim = e.sym("c");
    e.declare(
        "evidence",
        &[claim, Value::Int(0), Value::Int(10)],
        Ann::base(1.0, ["source-a@1"]),
    );
    e.set_now(5);
    e.run();
    assert!(present(&mut e, "current", &["c"]));
    e.set_now(10);
    // Moving the clock alone is documented not to seed a new delta.
    e.invalidate_derived();
    e.run();
    assert!(!present(&mut e, "current", &["c"]));
}
