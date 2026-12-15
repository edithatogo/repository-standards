//! Separate full-recompute challenger. The original negative experiment is frozen.
//! This checks graph source attribution, never textual entailment or source truth.

use lemmalog::{Ann, Engine};
use std::collections::{BTreeMap, BTreeSet, VecDeque};

const RULES: &str = r#"
edge_rule: reach(X,Y) :- edge(X,Y).
path_rule: reach(X,Z) :- reach(X,Y), edge(Y,Z).
consumer_rule: consumer(X,Y) :- reach(X,Y).
"#;

type Receipt = BTreeMap<(String, String), BTreeSet<String>>;

#[derive(Clone, Debug)]
struct Edge<'a> {
    from: &'a str,
    to: &'a str,
    source: &'a str,
}

fn edge<'a>(from: &'a str, to: &'a str, source: &'a str) -> Edge<'a> {
    Edge { from, to, source }
}

fn nodes(edges: &[Edge<'_>]) -> BTreeSet<String> {
    edges
        .iter()
        .flat_map(|e| [e.from.to_owned(), e.to.to_owned()])
        .collect()
}

/// Ordinary graph traversal, independent of the Datalog evaluator and its
/// annotations. Only positive-length paths count as reachability.
fn reachable(edges: &[Edge<'_>]) -> BTreeSet<(String, String)> {
    let mut pairs = BTreeSet::new();
    for start in nodes(edges) {
        let mut visited = BTreeSet::new();
        let mut queue: VecDeque<_> = edges
            .iter()
            .filter(|e| e.from == start)
            .map(|e| e.to.to_owned())
            .collect();
        while let Some(next) = queue.pop_front() {
            if !visited.insert(next.clone()) {
                continue;
            }
            pairs.insert((start.clone(), next.clone()));
            queue.extend(
                edges
                    .iter()
                    .filter(|e| e.from == next)
                    .map(|e| e.to.to_owned()),
            );
        }
    }
    pairs
}

/// An edge contributes to a reachable pair exactly when it lies on a directed
/// walk connecting that pair. This finite set includes alternative paths and
/// cyclic paths, without enumerating the potentially infinite walks.
fn oracle(edges: &[Edge<'_>]) -> Receipt {
    let paths = reachable(edges);
    paths
        .iter()
        .map(|(start, end)| {
            let sources = edges
                .iter()
                .filter(|e| {
                    (start == e.from || paths.contains(&(start.clone(), e.from.to_owned())))
                        && (e.to == end || paths.contains(&(e.to.to_owned(), end.clone())))
                })
                .map(|e| e.source.to_owned())
                .collect();
            ((start.clone(), end.clone()), sources)
        })
        .collect()
}

fn engine(edges: &[Edge<'_>]) -> Engine {
    let mut e = Engine::new();
    e.install_program(RULES).unwrap();
    for node in nodes(edges) {
        e.sym(&node);
    }
    for fact in edges {
        let from = e.sym(fact.from);
        let to = e.sym(fact.to);
        e.declare("edge", &[from, to], Ann::base(1.0, [fact.source]));
    }
    e.invalidate_derived();
    e.run();
    e
}

fn observed(e: &mut Engine, edges: &[Edge<'_>]) -> Receipt {
    let mut result = Receipt::new();
    let ids = nodes(edges);
    for from in &ids {
        for to in &ids {
            let a = e.sym(from);
            let b = e.sym(to);
            if let Some(fact) = e.fact("consumer", &[a, b]) {
                result.insert((from.clone(), to.clone()), fact.ann.prov);
            }
        }
    }
    result
}

fn compare(edges: &[Edge<'_>]) {
    let mut e = engine(edges);
    let actual = observed(&mut e, edges);
    let expected = oracle(edges);
    // The suggested mitigation is also exercised after a completed run. Both
    // snapshots must have the same complete receipt, not merely equal presence.
    e.invalidate_derived();
    e.run();
    let repeated = observed(&mut e, edges);
    assert_eq!(
        actual.keys().collect::<Vec<_>>(),
        expected.keys().collect::<Vec<_>>()
    );
    assert_eq!(
        repeated.keys().collect::<Vec<_>>(),
        expected.keys().collect::<Vec<_>>()
    );
    assert_eq!(actual, repeated, "repeat full invalidation must be stable");
    assert_eq!(
        actual, expected,
        "fresh rebuild must preserve every contributing source"
    );
}

#[test]
fn independent_oracle_has_explicit_chain_and_disconnected_expectations() {
    let edges = [
        edge("a", "b", "ab@1"),
        edge("b", "c", "bc@1"),
        edge("x", "y", "xy@1"),
    ];
    let expected: Receipt = BTreeMap::from([
        (("a".into(), "b".into()), BTreeSet::from(["ab@1".into()])),
        (
            ("a".into(), "c".into()),
            BTreeSet::from(["ab@1".into(), "bc@1".into()]),
        ),
        (("b".into(), "c".into()), BTreeSet::from(["bc@1".into()])),
        (("x".into(), "y".into()), BTreeSet::from(["xy@1".into()])),
    ]);
    assert_eq!(oracle(&edges), expected);
    compare(&edges);
}

#[test]
fn fresh_recursive_rebuild_keeps_unequal_length_alternative_sources() {
    let edges = [
        edge("a", "d", "ad@1"),
        edge("d", "e", "de@1"),
        edge("a", "z", "az@1"),
        edge("z", "y", "zy@1"),
        edge("y", "d", "yd@1"),
    ];
    assert_eq!(
        oracle(&edges)[&("a".into(), "e".into())],
        BTreeSet::from(["ad@1", "de@1", "az@1", "zy@1", "yd@1"].map(str::to_owned))
    );
    compare(&edges);
}

#[test]
fn equivalent_topologically_named_graph_has_same_receipt_requirement() {
    compare(&[
        edge("a", "d", "ad@1"),
        edge("d", "e", "de@1"),
        edge("a", "b", "az@1"),
        edge("b", "c", "zy@1"),
        edge("c", "d", "yd@1"),
    ]);
}

#[test]
fn fresh_recursive_rebuild_keeps_cycle_source_receipts() {
    let edges = [
        edge("a", "b", "ab@1"),
        edge("b", "c", "bc@1"),
        edge("c", "a", "ca@1"),
        edge("c", "d", "cd@1"),
    ];
    assert_eq!(
        oracle(&edges)[&("b".into(), "d".into())],
        BTreeSet::from(["ab@1", "bc@1", "ca@1", "cd@1"].map(str::to_owned))
    );
    compare(&edges);
}
