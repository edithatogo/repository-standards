#!/usr/bin/env python3
"""Exhaustive unit tests and static AST regression lint for policy validation primitives."""

from __future__ import annotations

import ast
from decimal import Decimal
from enum import IntEnum
from pathlib import Path
import unittest

import policy_validation_primitives as pvp

REPO_ROOT = Path(__file__).resolve().parents[1]
LINT_TARGET_PATHS = (
    REPO_ROOT / "scripts" / "policy_validation_primitives.py",
    REPO_ROOT / "scripts" / "f02_enforcement_policy.py",
    REPO_ROOT / "scripts" / "release_supply_chain.py",
)


class _SampleIntEnum(IntEnum):
    ZERO = 0
    ONE = 1


class _TruthyObject:
    def __bool__(self) -> bool:
        return True


def _is_isinstance_call(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call) or len(node.args) < 2:
        return False
    func = node.func
    if isinstance(func, ast.Name) and func.id == "isinstance":
        return True
    if isinstance(func, ast.Attribute) and func.attr == "isinstance":
        return True
    return False


def _type_expr_contains(node: ast.AST, type_name: str) -> bool:
    if isinstance(node, ast.Name):
        return node.id == type_name
    if isinstance(node, ast.Attribute):
        return node.attr == type_name
    if isinstance(node, ast.Tuple):
        return any(_type_expr_contains(elt, type_name) for elt in node.elts)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return _type_expr_contains(node.left, type_name) or _type_expr_contains(node.right, type_name)
    return False


def _is_bool_check_on(node: ast.AST, target_dump: str, *, negated: bool) -> bool:
    """Return True if ``node`` explicitly excludes/checks ``bool`` on ``target_dump``."""
    if negated:
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return _is_bool_check_on(node.operand, target_dump, negated=False)
        if (
            isinstance(node, ast.Compare)
            and len(node.ops) == 1
            and len(node.comparators) == 1
            and isinstance(node.ops[0], ast.IsNot)
            and isinstance(node.left, ast.Call)
            and isinstance(node.left.func, ast.Name)
            and node.left.func.id == "type"
            and len(node.left.args) == 1
            and ast.dump(node.left.args[0]) == target_dump
            and isinstance(node.comparators[0], ast.Name)
            and node.comparators[0].id == "bool"
        ):
            return True
        return False

    if _is_isinstance_call(node):
        assert isinstance(node, ast.Call)
        return ast.dump(node.args[0]) == target_dump and _type_expr_contains(node.args[1], "bool")
    if (
        isinstance(node, ast.Compare)
        and len(node.ops) == 1
        and len(node.comparators) == 1
        and isinstance(node.ops[0], ast.Is)
        and isinstance(node.left, ast.Call)
        and isinstance(node.left.func, ast.Name)
        and node.left.func.id == "type"
        and len(node.left.args) == 1
        and ast.dump(node.left.args[0]) == target_dump
        and isinstance(node.comparators[0], ast.Name)
        and node.comparators[0].id == "bool"
    ):
        return True
    return False


def find_unguarded_isinstance_int(source: str) -> list[tuple[int, int]]:
    """Return ``(lineno, col_offset)`` for every unguarded ``isinstance(..., int)`` in ``source``."""
    tree = ast.parse(source)
    parents: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent

    violations: list[tuple[int, int]] = []
    for node in ast.walk(tree):
        if not _is_isinstance_call(node):
            continue
        assert isinstance(node, ast.Call)
        if not _type_expr_contains(node.args[1], "int"):
            continue
        target_dump = ast.dump(node.args[0])
        parent = parents.get(node)
        guarded = False
        if isinstance(parent, ast.BoolOp) and isinstance(parent.op, ast.And):
            guarded = any(
                sibling is not node and _is_bool_check_on(sibling, target_dump, negated=True)
                for sibling in parent.values
            )
        elif isinstance(parent, ast.UnaryOp) and isinstance(parent.op, ast.Not):
            grandparent = parents.get(parent)
            if isinstance(grandparent, ast.BoolOp) and isinstance(grandparent.op, ast.Or):
                guarded = any(
                    sibling is not parent and _is_bool_check_on(sibling, target_dump, negated=False)
                    for sibling in grandparent.values
                )
        if not guarded:
            violations.append((node.lineno, node.col_offset))
    return sorted(violations)


class RequireBoolTests(unittest.TestCase):
    def test_accepts_strict_booleans(self) -> None:
        self.assertIs(pvp.require_bool(True, "flag"), True)
        self.assertIs(pvp.require_bool(False, "flag"), False)

    def test_rejects_ints_strings_none_and_truthy_objects(self) -> None:
        bad_values = (
            0,
            1,
            -1,
            0.0,
            1.0,
            "true",
            "false",
            "True",
            "False",
            "1",
            "0",
            "",
            None,
            [],
            [True],
            {},
            {"flag": True},
            _SampleIntEnum.ONE,
            _TruthyObject(),
            b"1",
        )
        for bad in bad_values:
            with self.subTest(value=bad):
                with self.assertRaises(pvp.PolicyValidationError) as ctx:
                    pvp.require_bool(bad, "controls.active")
                self.assertIsInstance(ctx.exception, ValueError)
                self.assertIn("controls.active", str(ctx.exception))

    def test_rejects_invalid_field_name(self) -> None:
        for bad_name in ("", "   ", None, 123, True):
            with self.subTest(field_name=bad_name):
                with self.assertRaises(pvp.PolicyValidationError):
                    pvp.require_bool(True, bad_name)  # type: ignore[arg-type]


class RequireNonBoolIntTests(unittest.TestCase):
    def test_accepts_strict_ints_and_inclusive_bounds(self) -> None:
        self.assertEqual(pvp.require_nonbool_int(0, "count"), 0)
        self.assertEqual(pvp.require_nonbool_int(-42, "delta"), -42)
        self.assertEqual(pvp.require_nonbool_int(0, "bounded", minimum=0, maximum=0), 0)
        self.assertEqual(pvp.require_nonbool_int(1, "limit", minimum=1, maximum=100), 1)
        self.assertEqual(pvp.require_nonbool_int(100, "limit", minimum=1, maximum=100), 100)
        self.assertEqual(pvp.require_nonbool_int(10**18, "big", minimum=0), 10**18)

    def test_rejects_booleans_even_inside_bounds(self) -> None:
        for bad in (True, False):
            with self.subTest(value=bad):
                with self.assertRaises(pvp.PolicyValidationError):
                    pvp.require_nonbool_int(bad, "approvals", minimum=0, maximum=1)

    def test_rejects_non_ints_unicode_digits_and_int_subclasses(self) -> None:
        bad_values = (
            0.0,
            1.0,
            float("nan"),
            float("inf"),
            Decimal("1"),
            complex(1, 0),
            "0",
            "1",
            "42",
            "\u0660",  # Arabic-Indic digit zero
            "\u0661",  # Arabic-Indic digit one
            "\uff12",  # Fullwidth digit two
            "\u2460",  # Circled digit one
            b"1",
            None,
            [],
            {},
            _SampleIntEnum.ZERO,
            _SampleIntEnum.ONE,
        )
        for bad in bad_values:
            with self.subTest(value=bad):
                with self.assertRaises(pvp.PolicyValidationError):
                    pvp.require_nonbool_int(bad, "count", minimum=0, maximum=100)

    def test_rejects_out_of_bounds_values(self) -> None:
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.require_nonbool_int(-1, "count", minimum=0)
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.require_nonbool_int(101, "limit", minimum=1, maximum=100)

    def test_rejects_invalid_bound_arguments(self) -> None:
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.require_nonbool_int(1, "x", minimum=False)
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.require_nonbool_int(1, "x", maximum=True)
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.require_nonbool_int(1, "x", minimum=1.5)  # type: ignore[arg-type]
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.require_nonbool_int(5, "x", minimum=10, maximum=2)


class RequireNonEmptyStrTests(unittest.TestCase):
    def test_accepts_nonempty_strings(self) -> None:
        self.assertEqual(pvp.require_nonempty_str("main", "branch"), "main")
        self.assertEqual(pvp.require_nonempty_str("  main  ", "branch"), "  main  ")
        self.assertEqual(pvp.require_nonempty_str("  main  ", "branch", strip=True), "main")
        self.assertEqual(pvp.require_nonempty_str("abc", "name", max_length=3), "abc")
        self.assertEqual(pvp.require_nonempty_str("  abc  ", "name", max_length=3, strip=True), "abc")

    def test_rejects_empty_whitespace_only_and_non_strings(self) -> None:
        bad_values = (
            "",
            " ",
            "\t\n\r",
            "\u00a0",  # NBSP
            "\u2000\u3000",  # En quad + ideographic space
            None,
            True,
            False,
            0,
            123,
            b"main",
            ["main"],
            {"branch": "main"},
        )
        for bad in bad_values:
            with self.subTest(value=bad):
                with self.assertRaises(pvp.PolicyValidationError):
                    pvp.require_nonempty_str(bad, "branch")

    def test_enforces_max_length_and_strict_options(self) -> None:
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.require_nonempty_str("abcd", "name", max_length=3)
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.require_nonempty_str("  a  ", "name", max_length=3, strip=False)
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.require_nonempty_str("a", "name", max_length=True)
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.require_nonempty_str("a", "name", max_length=0)
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.require_nonempty_str("a", "name", strip=1)  # type: ignore[arg-type]


class RequireHexSha40Tests(unittest.TestCase):
    def test_accepts_valid_lowercase_ascii_sha40(self) -> None:
        valid = "0123456789abcdef" * 2 + "01234567"
        self.assertEqual(pvp.require_hex_sha40(valid, "head_sha"), valid)
        self.assertEqual(pvp.require_hex_sha40("0" * 40, "head_sha"), "0" * 40)
        self.assertEqual(
            pvp.require_hex_sha40("0" * 39 + "1", "head_sha", reject_all_zero=True),
            "0" * 39 + "1",
        )

    def test_rejects_uppercase_unicode_whitespace_newline_and_wrong_length(self) -> None:
        bad_shas = (
            "A" * 40,
            "a" * 39 + "F",
            "a" * 39,
            "a" * 41,
            "a" * 64,
            "g" * 40,
            "0x" + "a" * 38,
            " " + "a" * 40,
            "a" * 40 + " ",
            "a" * 40 + "\n",
            "a" * 40 + "\r\n",
            "a" * 20 + "\n" + "a" * 19,
            "\u0660" * 40,  # Arabic-Indic zero
            "\uff10" * 40,  # Fullwidth zero
            "\u0430" * 40,  # Cyrillic small letter a
            "",
            None,
            12345,
            True,
            b"a" * 40,
        )
        for bad in bad_shas:
            with self.subTest(sha=bad):
                with self.assertRaises(pvp.PolicyValidationError):
                    pvp.require_hex_sha40(bad, "head_sha")

    def test_reject_all_zero_option(self) -> None:
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.require_hex_sha40("0" * 40, "source_sha", reject_all_zero=True)
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.require_hex_sha40("a" * 40, "source_sha", reject_all_zero=1)  # type: ignore[arg-type]


class RequireImmutableRefTests(unittest.TestCase):
    def test_accepts_valid_immutable_refs(self) -> None:
        valid_refs = (
            "python:3.15.2@sha256:" + "1" * 64,
            "ghcr.io/owner/toolchain@sha256:" + "1" * 64,
            "ghcr.io/owner/toolchain:1.2.3@sha256:" + "1" * 64,
            "localhost:5000/owner/toolchain:2.0@sha512:" + "a" * 128,
            "https://github.com/owner/toolchain@" + "a" * 40,
            "git+https://github.com/owner/toolchain.git@" + "b" * 64,
            "https://releases.example.org/toolchains/python-3.15.2.tar.gz@sha256:" + "c" * 64,
            "owner/toolchain@" + "a" * 40,
            "owner/toolchain/subpath@" + "a" * 40,
        )
        for ref in valid_refs:
            with self.subTest(ref=ref):
                self.assertEqual(pvp.require_immutable_ref(ref, "toolchain.immutable_ref"), ref)

    def test_rejects_mutable_tags_branches_injections_and_whitespace(self) -> None:
        sha40 = "a" * 40
        sha256 = "1" * 64
        bad_refs = (
            # Mutable tags and branches
            "latest",
            "main",
            "stable",
            "canary",
            "refs/heads/main",
            "refs/tags/v1.2.3",
            "refs/pull/42/head",
            "python:latest",
            "python:3.15.2",
            "ghcr.io/owner/toolchain:canary",
            "ghcr.io/owner/toolchain:1.2.3",
            f"python:latest@sha256:{sha256}",
            f"ghcr.io/owner/toolchain:main@sha256:{sha256}",
            f"refs/heads/main@sha256:{sha256}",
            f"refs/tags/v1.0.0@{sha40}",
            "https://github.com/owner/toolchain",
            "https://github.com/owner/toolchain@main",
            "https://github.com/owner/toolchain@v1.2.3",
            "owner/toolchain@main",
            # All-zero or uppercase or malformed digests/SHAs
            "ghcr.io/owner/toolchain@sha256:" + "0" * 64,
            "ghcr.io/owner/toolchain@sha512:" + "0" * 128,
            "https://github.com/owner/toolchain@" + "0" * 40,
            "owner/toolchain@" + "0" * 40,
            "owner/toolchain@" + "A" * 40,
            "ghcr.io/owner/toolchain@sha256:" + "A" * 64,
            "owner/toolchain@" + "a" * 39,
            "owner/toolchain@" + "\u0661" * 40,
            # Query / fragment / path traversal / scheme / userinfo / port injection
            f"https://github.com/owner/toolchain?ref=main@{sha40}",
            f"https://github.com/owner/toolchain#frag@{sha40}",
            f"https://github.com/owner/toolchain@{sha40}?x=1",
            f"https://github.com/owner/toolchain@{sha40}#frag",
            f"ghcr.io/owner/toolchain?x=1@sha256:{sha256}",
            f"https://github.com/owner/../evil@{sha40}",
            f"https://github.com/owner/%2e%2e/evil@{sha40}",
            f"http://github.com/owner/toolchain@{sha40}",
            f"https://user@github.com/owner/toolchain@{sha40}",
            f"localhost:0/owner/toolchain@sha256:{sha256}",
            f"localhost:65536/owner/toolchain@sha256:{sha256}",
            f"localhost:080/owner/toolchain@sha256:{sha256}",
            f"ghcr.io/owner/toolchain\\evil@sha256:{sha256}",
            # Whitespace / newline / control characters / non-strings
            f" python:3.15.2@sha256:{sha256}",
            f"python:3.15.2@sha256:{sha256} ",
            f"python:3.15.2@sha256:{sha256}\n",
            f"python:3.15.2\t@sha256:{sha256}",
            f"python:3.15.2\x00@sha256:{sha256}",
            f"python:3.15.2\u00a0@sha256:{sha256}",
            "",
            None,
            123,
            True,
            b"owner/toolchain@" + b"a" * 40,
        )
        for ref in bad_refs:
            with self.subTest(ref=ref):
                with self.assertRaises(pvp.PolicyValidationError):
                    pvp.require_immutable_ref(ref, "toolchain.immutable_ref")

    def test_allowed_prefixes_enforces_positive_allowlist_with_boundaries(self) -> None:
        sha40 = "a" * 40
        sha256 = "1" * 64
        allowed = (
            "https://github.com/edithatogo/",
            "ghcr.io/edithatogo/toolchain",
            "python",
        )
        self.assertEqual(
            pvp.require_immutable_ref(
                f"https://github.com/edithatogo/repo@{sha40}",
                "ref",
                allowed_prefixes=allowed,
            ),
            f"https://github.com/edithatogo/repo@{sha40}",
        )
        self.assertEqual(
            pvp.require_immutable_ref(
                f"ghcr.io/edithatogo/toolchain:1.2.3@sha256:{sha256}",
                "ref",
                allowed_prefixes=allowed,
            ),
            f"ghcr.io/edithatogo/toolchain:1.2.3@sha256:{sha256}",
        )
        self.assertEqual(
            pvp.require_immutable_ref(
                f"python:3.15.2@sha256:{sha256}",
                "ref",
                allowed_prefixes=allowed,
            ),
            f"python:3.15.2@sha256:{sha256}",
        )

        # Prefix confusion and disallowed prefix attacks must fail closed.
        disallowed = (
            f"https://github.com/other/repo@{sha40}",
            f"ghcr.io/edithatogo/toolchain-evil@sha256:{sha256}",
            f"python3:3.15.2@sha256:{sha256}",
            f"ghcr.io.evil.com/edithatogo/toolchain@sha256:{sha256}",
            f"https://github.com.evil.com/edithatogo/repo@{sha40}",
            "https://github.com/edithatogo/repo@main",
        )
        for bad in disallowed:
            with self.subTest(ref=bad):
                with self.assertRaises(pvp.PolicyValidationError):
                    pvp.require_immutable_ref(bad, "ref", allowed_prefixes=allowed)

        # Host prefix without trailing slash must not allow arbitrary port substitution.
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.require_immutable_ref(
                f"ghcr.io:5000/edithatogo/toolchain@sha256:{sha256}",
                "ref",
                allowed_prefixes=("ghcr.io",),
            )
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.require_immutable_ref(
                f"https://github.com:8443/edithatogo/repo@{sha40}",
                "ref",
                allowed_prefixes=("https://github.com",),
            )

        # Empty or malformed allowed_prefixes must fail closed.
        for bad_prefixes in ((), [], "https://github.com/", ("",), ("ghcr.io/org ",), ("ghcr.io/org?x=1",)):
            with self.subTest(allowed_prefixes=bad_prefixes):
                with self.assertRaises(pvp.PolicyValidationError):
                    pvp.require_immutable_ref(
                        f"https://github.com/edithatogo/repo@{sha40}",
                        "ref",
                        allowed_prefixes=bad_prefixes,  # type: ignore[arg-type]
                    )


class AssertClosedGatePrerequisitesTests(unittest.TestCase):
    def test_accepts_explicitly_closed_gates(self) -> None:
        gates = {
            "g_bool": True,
            "g_pass": "pass",
            "g_verified": "verified",
            "extra_ignored": "open",
        }
        verified = pvp.assert_closed_gate_prerequisites(
            gates,
            required_gates=("g_bool", "g_pass", "g_verified"),
        )
        self.assertEqual(
            verified,
            {"g_bool": True, "g_pass": "pass", "g_verified": "verified"},
        )

    def test_rejects_missing_pending_unknown_false_none_and_int_coercion(self) -> None:
        with self.assertRaisesRegex(pvp.PolicyValidationError, "gate_prerequisite_missing:g2"):
            pvp.assert_closed_gate_prerequisites({"g1": True}, required_gates=("g1", "g2"))

        bad_states = (
            False,
            None,
            1,
            0,
            1.0,
            _SampleIntEnum.ONE,
            "pending",
            "unknown",
            "open",
            "fail",
            "held",
            "skipped",
            "PASS",
            "VERIFIED",
            " pass ",
            "",
            ["pass"],
            {"status": "pass"},
        )
        for bad in bad_states:
            with self.subTest(state=bad):
                with self.assertRaisesRegex(
                    pvp.PolicyValidationError, "gate_prerequisite_not_closed:g1"
                ):
                    pvp.assert_closed_gate_prerequisites({"g1": bad}, required_gates=("g1",))

    def test_strict_schema_modes_and_invalid_arguments_fail_closed(self) -> None:
        # Strict bool-only mode rejects string statuses.
        self.assertEqual(
            pvp.assert_closed_gate_prerequisites(
                {"g1": True}, required_gates=("g1",), closed_statuses=()
            ),
            {"g1": True},
        )
        for string_status in ("pass", "verified"):
            with self.assertRaises(pvp.PolicyValidationError):
                pvp.assert_closed_gate_prerequisites(
                    {"g1": string_status}, required_gates=("g1",), closed_statuses=()
                )

        # String-only mode rejects True.
        self.assertEqual(
            pvp.assert_closed_gate_prerequisites(
                {"g1": "verified"}, required_gates=("g1",), allow_bool=False
            ),
            {"g1": "verified"},
        )
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.assert_closed_gate_prerequisites(
                {"g1": True}, required_gates=("g1",), allow_bool=False
            )

        # Disallowing both bool and strings fails closed.
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.assert_closed_gate_prerequisites(
                {"g1": True}, required_gates=("g1",), allow_bool=False, closed_statuses=()
            )

        # Empty or malformed required_gates / non-mapping gates fail closed.
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.assert_closed_gate_prerequisites({"g1": True}, required_gates=())
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.assert_closed_gate_prerequisites({"g": True}, required_gates="g")
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.assert_closed_gate_prerequisites({"g1": True}, required_gates={"g1": True})
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.assert_closed_gate_prerequisites(["g1"], required_gates=("g1",))
        with self.assertRaises(pvp.PolicyValidationError):
            pvp.assert_closed_gate_prerequisites(None, required_gates=("g1",))


class ErrorRedactionTests(unittest.TestCase):
    def test_errors_never_echo_untrusted_input_values(self) -> None:
        sentinel = "UNTRUSTED_SENTINEL_9f8e7d6c"
        calls = (
            lambda: pvp.require_bool(sentinel, "flag"),
            lambda: pvp.require_nonbool_int(sentinel, "count"),
            lambda: pvp.require_nonempty_str(sentinel, "short", max_length=4),
            lambda: pvp.require_hex_sha40(sentinel, "head_sha"),
            lambda: pvp.require_immutable_ref(sentinel, "toolchain.immutable_ref"),
            lambda: pvp.assert_closed_gate_prerequisites({"g": sentinel}, required_gates=("g",)),
        )
        for idx, fn in enumerate(calls):
            with self.subTest(call=idx):
                with self.assertRaises(pvp.PolicyValidationError) as ctx:
                    fn()
                self.assertNotIn(sentinel, str(ctx.exception))


class AstRegressionLintTests(unittest.TestCase):
    def test_ast_linter_catches_unguarded_isinstance_int_patterns(self) -> None:
        vulnerable_snippets = (
            "def f(x): return isinstance(x, int)\n",
            "def f(x): return isinstance(x, (int, float))\n",
            "def f(x): return isinstance(x, int | float)\n",
            "def f(x): return not isinstance(x, int)\n",
            "def f(x, y): return isinstance(x, int) and not isinstance(y, bool)\n",
            "import builtins\ndef f(x): return builtins.isinstance(x, int)\n",
            "import builtins\ndef f(x): return isinstance(x, builtins.int)\n",
        )
        for snippet in vulnerable_snippets:
            with self.subTest(snippet=snippet):
                self.assertTrue(
                    find_unguarded_isinstance_int(snippet),
                    f"AST linter failed to flag: {snippet}",
                )

    def test_ast_linter_accepts_guarded_and_primitive_patterns(self) -> None:
        safe_snippets = (
            "def f(x): return isinstance(x, int) and not isinstance(x, bool)\n",
            "def f(x): return not isinstance(x, bool) and isinstance(x, int)\n",
            "def f(x): return isinstance(x, int) and type(x) is not bool\n",
            "def f(x): return not isinstance(x, int) or isinstance(x, bool)\n",
            "def f(x): return type(x) is int\n",
            "def f(x): return require_nonbool_int(x, 'x')\n",
        )
        for snippet in safe_snippets:
            with self.subTest(snippet=snippet):
                self.assertEqual(find_unguarded_isinstance_int(snippet), [])

    def test_policy_modules_have_no_unguarded_isinstance_int(self) -> None:
        for path in LINT_TARGET_PATHS:
            with self.subTest(path=str(path.relative_to(REPO_ROOT))):
                source = path.read_text(encoding="utf-8")
                violations = find_unguarded_isinstance_int(source)
                self.assertEqual(
                    violations,
                    [],
                    f"Unguarded isinstance(..., int) found in {path}: {violations}",
                )

    def test_f02_and_f05_import_shared_policy_validation_primitives(self) -> None:
        for rel in ("scripts/f02_enforcement_policy.py", "scripts/release_supply_chain.py"):
            with self.subTest(path=rel):
                tree = ast.parse((REPO_ROOT / rel).read_text(encoding="utf-8"))
                imported_modules = {
                    node.module
                    for node in ast.walk(tree)
                    if isinstance(node, ast.ImportFrom) and node.module is not None
                } | {
                    alias.name
                    for node in ast.walk(tree)
                    if isinstance(node, ast.Import)
                    for alias in node.names
                }
                self.assertIn("policy_validation_primitives", imported_modules)


if __name__ == "__main__":
    unittest.main()
