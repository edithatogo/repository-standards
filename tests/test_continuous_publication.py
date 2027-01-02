#!/usr/bin/env python3
"""Tests for the continuous publication projection, DAG planner, qualifier, reconciler, and estate classifier."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import fastjsonschema

from _schema_validation import compile_schema

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import continuous_publication as cp  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures" / "continuous-publication"
PROFILE_PATH = ROOT / "profiles" / "continuous-publication.json"


def _load_valid_projection() -> dict:
    return json.loads((FIXTURES / "projection-valid.json").read_text(encoding="utf-8"))


class ContinuousPublicationSchemaTests(unittest.TestCase):
    def test_profile_and_schemas_parse_and_compile(self) -> None:
        profile = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(profile["schema_version"], 1)
        self.assertEqual(profile["profile_id"], "continuous-publication-v1")
        self.assertEqual(profile["status"], "central_received_pending_consumer_rollout")
        self.assertFalse(profile["authority"]["write_authorized"])
        self.assertFalse(profile["authority"]["release_authorized"])
        self.assertFalse(profile["authority"]["scientific_acceptance_inferred"])
        self.assertFalse(profile["editorial_assistance"]["default_enabled"])
        self.assertEqual(profile["editorial_assistance"]["mode"], "shadow_only")
        self.assertEqual(profile["renderers"]["typst"]["native_html_status"], "optional_unqualified")

        proj_schema = json.loads(cp.PROJECTION_SCHEMA_PATH.read_text(encoding="utf-8"))
        receipt_schema = json.loads(cp.RECEIPT_SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertEqual(proj_schema["additionalProperties"], False)
        self.assertEqual(receipt_schema["additionalProperties"], False)
        proj_val = compile_schema(proj_schema)
        rec_val = compile_schema(receipt_schema)

        # Direct schema rejects all-zero digests and whitespace-only strings.
        zero_proj = _load_valid_projection()
        zero_proj["sources"][0]["commit_sha"] = "0" * 40
        with self.assertRaises(fastjsonschema.JsonSchemaValueException):
            proj_val(zero_proj)

        ws_proj = _load_valid_projection()
        ws_proj["outputs"][0]["owner"] = "   "
        with self.assertRaises(fastjsonschema.JsonSchemaValueException):
            proj_val(ws_proj)

        # Direct receipt schema enforces cross-field state invariants.
        valid_receipt = cp.qualify_inert_fixtures(FIXTURES)
        bad_state = copy.deepcopy(valid_receipt)
        bad_state["validation_checks"]["citations"] = "fail"
        with self.assertRaises(fastjsonschema.JsonSchemaValueException):
            rec_val(bad_state)

        bad_release = copy.deepcopy(valid_receipt)
        bad_release["state"] = "released"
        bad_release["release_authorized"] = False
        with self.assertRaises(fastjsonschema.JsonSchemaValueException):
            rec_val(bad_release)

        bad_failed_auth = copy.deepcopy(valid_receipt)
        bad_failed_auth["state"] = "failed"
        bad_failed_auth["release_authorized"] = True
        with self.assertRaises(fastjsonschema.JsonSchemaValueException):
            rec_val(bad_failed_auth)

    def test_valid_projection_is_eligible(self) -> None:
        res = cp.validate_projection(_load_valid_projection())
        self.assertTrue(res["eligible"])
        self.assertEqual(res["state"], "eligible")
        self.assertEqual(res["hold_reasons"], [])

    def test_rejects_extra_property_and_duplicate_ids(self) -> None:
        bad = _load_valid_projection()
        bad["unexpected"] = True
        with self.assertRaises(cp.PublicationError):
            cp.validate_projection(bad)

        dup = _load_valid_projection()
        dup["sources"].append(copy.deepcopy(dup["sources"][0]))
        with self.assertRaisesRegex(cp.PublicationError, "duplicate source_id"):
            cp.validate_projection(dup)

    def test_holds_restricted_withdrawn_unaccepted_and_stale_sources(self) -> None:
        for field, value, expected in [
            ("rights_status", "restricted", "source_rights_not_public:src-metrics:restricted"),
            ("rights_status", "unknown", "source_rights_not_public:src-metrics:unknown"),
            ("rights_status", "withdrawn", "source_withdrawn:src-metrics"),
            ("approval_status", "observed", "source_not_accepted:src-metrics:observed"),
            ("stale", True, "source_stale:src-metrics"),
        ]:
            proj = _load_valid_projection()
            proj["sources"][0][field] = value
            res = cp.validate_projection(proj)
            self.assertFalse(res["eligible"])
            self.assertEqual(res["state"], "held")
            self.assertIn(expected, res["hold_reasons"])

    def test_private_archive_allows_restricted_but_not_withdrawn(self) -> None:
        proj = _load_valid_projection()
        proj["audience"] = "private_archive"
        proj["sources"][0]["rights_status"] = "restricted"
        proj["sources"][0]["approval_status"] = "observed"
        res = cp.validate_projection(proj)
        self.assertTrue(res["eligible"])

        proj["sources"][0]["rights_status"] = "withdrawn"
        res2 = cp.validate_projection(proj)
        self.assertFalse(res2["eligible"])
        self.assertIn("source_withdrawn:src-metrics", res2["hold_reasons"])

    def test_rejects_missing_refs_renderer_mismatch_and_ambiguous_owners(self) -> None:
        missing_src = _load_valid_projection()
        missing_src["outputs"][0]["depends_on_sources"].append("no-such-src")
        with self.assertRaisesRegex(cp.PublicationError, "missing_source_ref"):
            cp.validate_projection(missing_src)

        missing_tmpl = _load_valid_projection()
        missing_tmpl["outputs"][0]["template_id"] = "no-such-tmpl"
        with self.assertRaisesRegex(cp.PublicationError, "missing_template_ref"):
            cp.validate_projection(missing_tmpl)

        mismatch = _load_valid_projection()
        mismatch["outputs"][0]["renderer"] = "latex"
        with self.assertRaisesRegex(cp.PublicationError, "renderer_template_mismatch"):
            cp.validate_projection(mismatch)

        tbd_owner = _load_valid_projection()
        tbd_owner["outputs"][0]["owner"] = "tbd."
        with self.assertRaisesRegex(cp.PublicationError, "ambiguous_owner"):
            cp.validate_projection(tbd_owner)

        overlap = _load_valid_projection()
        dup_out = copy.deepcopy(overlap["outputs"][0])
        dup_out["output_id"] = "out-typst-dup"
        dup_out["owner"] = "other-team"
        dup_out["format"] = "PDF"
        overlap["outputs"].append(dup_out)
        with self.assertRaisesRegex(cp.PublicationError, "ambiguous_overlapping_owners"):
            cp.validate_projection(overlap)


class ContinuousPublicationPlannerTests(unittest.TestCase):
    def test_detects_self_two_node_and_three_node_cycles(self) -> None:
        self_cycle = _load_valid_projection()
        self_cycle["outputs"][0]["depends_on_outputs"] = ["out-typst-brief"]
        with self.assertRaisesRegex(cp.PublicationError, "dependency_cycle"):
            cp.plan_publication_build(self_cycle)

        two_cycle = _load_valid_projection()
        two_cycle["outputs"][0]["depends_on_outputs"] = ["out-astro-page"]
        two_cycle["outputs"][1]["depends_on_outputs"] = ["out-typst-brief"]
        with self.assertRaisesRegex(cp.PublicationError, "dependency_cycle"):
            cp.plan_publication_build(two_cycle)

        three_cycle = _load_valid_projection()
        third = {
            "output_id": "out-latex-supp",
            "owner": "supp-docs",
            "renderer": "latex",
            "template_id": "tmpl-latex",
            "depends_on_sources": ["src-metrics"],
            "depends_on_outputs": ["out-astro-page"],
            "format": "tex",
        }
        three_cycle["templates"].append(
            {
                "template_id": "tmpl-latex",
                "renderer": "latex",
                "version": "2026",
                "digest_sha256": "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
            }
        )
        three_cycle["outputs"].append(third)
        three_cycle["outputs"][0]["depends_on_outputs"] = ["out-latex-supp"]
        with self.assertRaisesRegex(cp.PublicationError, "dependency_cycle"):
            cp.plan_publication_build(three_cycle)

    def test_unreferenced_held_source_still_holds_plan(self) -> None:
        proj = _load_valid_projection()
        proj["sources"].append(
            {
                "source_id": "src-unreferenced-restricted",
                "kind": "evidence_manifest",
                "repository": "edithatogo/repository-standards",
                "commit_sha": "3333333333333333333333333333333333333333",
                "artifact_sha256": "f" * 64,
                "dataset_revision": "rev-1",
                "transformation_receipt": "rcpt-1",
                "rights_status": "restricted",
                "approval_status": "accepted",
                "limitations": ["Unreferenced restricted source."],
            }
        )
        plan = cp.plan_publication_build(proj)
        self.assertEqual(plan["state"], "held")
        self.assertFalse(plan["noop_replay"])
        self.assertIn("source_rights_not_public:src-unreferenced-restricted:restricted", plan["hold_reasons"])

    def test_noop_replay_and_selective_invalidation_and_cache_hardening(self) -> None:
        proj = _load_valid_projection()
        proj["templates"].append(
            {
                "template_id": "tmpl-latex",
                "renderer": "latex",
                "version": "2026",
                "digest_sha256": "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
            }
        )
        proj["outputs"].append(
            {
                "output_id": "out-latex-fig",
                "owner": "fig-docs",
                "renderer": "latex",
                "template_id": "tmpl-latex",
                "depends_on_sources": ["src-figure"],
                "depends_on_outputs": [],
                "format": "tex",
            }
        )

        initial = cp.plan_publication_build(proj)
        self.assertEqual(initial["state"], "planned")
        self.assertEqual(sorted(initial["rebuild_ids"]), ["out-astro-page", "out-latex-fig", "out-typst-brief"])
        self.assertFalse(initial["noop_replay"])
        self.assertTrue(initial["build_order"].index("out-typst-brief") < initial["build_order"].index("out-astro-page"))

        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp)
            cache_index = {}
            for oid, fp in initial["fingerprints"].items():
                artifact = cache_dir / f"{oid}.bin"
                content = f"artifact:{oid}:{fp}".encode("utf-8")
                artifact.write_bytes(content)
                cache_index[oid] = {
                    "fingerprint_sha256": fp,
                    "artifact_sha256": cp.sha256_bytes(content),
                    "artifact_path": artifact.name,
                    "state": "validated",
                }

            # Without cache_root, bytes are unverified and cannot claim noop_replay.
            unverified = cp.plan_publication_build(proj, cache_index)
            self.assertFalse(unverified["cache_bytes_verified"])
            self.assertFalse(unverified["noop_replay"])
            self.assertEqual(unverified["reasons"]["out-latex-fig"], "cache_bytes_unverified")

            # Failed cache entry state forces rebuild.
            failed_idx = copy.deepcopy(cache_index)
            failed_idx["out-latex-fig"]["state"] = "failed"
            failed_res = cp.plan_publication_build(proj, failed_idx, cache_root=cache_dir)
            self.assertEqual(failed_res["rebuild_ids"], ["out-latex-fig"])
            self.assertEqual(failed_res["reasons"]["out-latex-fig"], "cache_entry_not_validated")

            replay1 = cp.plan_publication_build(proj, cache_index, cache_root=cache_dir)
            replay2 = cp.plan_publication_build(proj, cache_index, cache_root=cache_dir)
            self.assertTrue(replay1["noop_replay"])
            self.assertEqual(replay1["rebuild_ids"], [])
            self.assertEqual(replay1["plan_sha256"], replay2["plan_sha256"])

            # Mutating src-metrics limitations invalidates dependent outputs only.
            changed = copy.deepcopy(proj)
            changed["sources"][0]["limitations"] = ["Updated limitation."]
            selective = cp.plan_publication_build(changed, cache_index, cache_root=cache_dir)
            self.assertEqual(sorted(selective["rebuild_ids"]), ["out-astro-page", "out-typst-brief"])
            self.assertEqual(selective["reused_ids"], ["out-latex-fig"])

            # Tampering cached bytes forces rebuild with explicit reason.
            (cache_dir / "out-latex-fig.bin").write_bytes(b"corrupted-bytes")
            tampered = cp.plan_publication_build(proj, cache_index, cache_root=cache_dir)
            self.assertEqual(tampered["rebuild_ids"], ["out-latex-fig"])
            self.assertEqual(tampered["reasons"]["out-latex-fig"], "cache_artifact_tampered")

            # Symlink inside cache directory is refused fail-closed.
            outside = Path(tmp) / "outside_dir"
            outside.mkdir()
            secret = outside / "target.bin"
            secret.write_bytes(b"outside")
            link = cache_dir / "escape.bin"
            os.symlink(secret, link)
            bad_cache = copy.deepcopy(cache_index)
            bad_cache["out-latex-fig"]["artifact_path"] = "escape.bin"
            with self.assertRaisesRegex(cp.PublicationError, "symlink refused"):
                cp.plan_publication_build(proj, bad_cache, cache_root=cache_dir)


class ContinuousPublicationFixtureAndShadowTests(unittest.TestCase):
    def _copy_fixtures(self, target: Path) -> Path:
        dst = target / "fixtures"
        shutil.copytree(FIXTURES, dst)
        return dst

    def test_inert_fixtures_pass_and_emit_valid_receipt(self) -> None:
        receipt = cp.qualify_inert_fixtures(FIXTURES)
        self.assertEqual(receipt["state"], "validated")
        self.assertFalse(receipt["release_authorized"])
        self.assertFalse(receipt["scientific_acceptance_inferred"])
        for gate, status in receipt["validation_checks"].items():
            self.assertEqual(status, "pass", f"expected {gate} pass")

    def test_fixture_negative_controls_and_review_regressions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1. Rendered numeric drift (marker stays 42, rendered table changed to 9999).
            d1 = self._copy_fixtures(root / "c1")
            p1 = d1 / "typst-brief.typ"
            p1.write_text(p1.read_text(encoding="utf-8").replace("[sample_count], [42]", "[sample_count], [9999]"), encoding="utf-8")
            r1 = cp.qualify_inert_fixtures(d1)
            self.assertEqual(r1["state"], "failed")
            self.assertEqual(r1["validation_checks"]["numeric_parity"], "fail")

            # 2. Missing citation.
            d2 = self._copy_fixtures(root / "c2")
            p2 = d2 / "typst-brief.typ"
            p2.write_text(p2.read_text(encoding="utf-8").replace("@fictional2026b", "omitted"), encoding="utf-8")
            r2 = cp.qualify_inert_fixtures(d2)
            self.assertEqual(r2["state"], "failed")
            self.assertEqual(r2["validation_checks"]["citations"], "fail")

            # 3. Commented-out Typst alt text cannot satisfy accessibility.
            d3 = self._copy_fixtures(root / "c3")
            p3 = d3 / "typst-brief.typ"
            p3.write_text(p3.read_text(encoding="utf-8").replace('alt: "', '// alt: "'), encoding="utf-8")
            r3 = cp.qualify_inert_fixtures(d3)
            self.assertEqual(r3["state"], "failed")
            self.assertEqual(r3["validation_checks"]["accessibility"], "fail")

            # 4. Unsafe image traversal path rejected.
            d4 = self._copy_fixtures(root / "c4")
            p4 = d4 / "astro-page.md"
            p4.write_text(p4.read_text(encoding="utf-8").replace("(figures/fig1.meta.json)", "(../../etc/passwd)"), encoding="utf-8")
            r4 = cp.qualify_inert_fixtures(d4)
            self.assertEqual(r4["state"], "failed")
            self.assertEqual(r4["validation_checks"]["layout"], "fail")

            # 5. Restricted figure metadata holds public receipt.
            d5 = self._copy_fixtures(root / "c5")
            fig5 = json.loads((d5 / "figures" / "fig1.meta.json").read_text(encoding="utf-8"))
            fig5["rights_status"] = "restricted"
            (d5 / "figures" / "fig1.meta.json").write_text(json.dumps(fig5), encoding="utf-8")
            r5 = cp.qualify_inert_fixtures(d5)
            self.assertEqual(r5["state"], "held")
            self.assertEqual(r5["validation_checks"]["audience_rights"], "fail")

            # 6. Bool metric in table JSON rejected.
            d6 = self._copy_fixtures(root / "c6")
            tbl6 = json.loads((d6 / "tables" / "metrics.json").read_text(encoding="utf-8"))
            tbl6["metrics"]["sample_count"] = True
            (d6 / "tables" / "metrics.json").write_text(json.dumps(tbl6), encoding="utf-8")
            with self.assertRaises(cp.PublicationError):
                cp.qualify_inert_fixtures(d6)

            # 7. Scientific notation in metric comment rejected rather than truncated.
            d7 = self._copy_fixtures(root / "c7")
            p7 = d7 / "typst-brief.typ"
            p7.write_text(p7.read_text(encoding="utf-8").replace("mean_score=0.75", "mean_score=1e-5"), encoding="utf-8")
            with self.assertRaisesRegex(cp.PublicationError, "truncated"):
                cp.qualify_inert_fixtures(d7)

            # 8. Table change changes receipt input fingerprint.
            d8 = self._copy_fixtures(root / "c8")
            base_receipt = cp.qualify_inert_fixtures(d8)
            tbl8 = json.loads((d8 / "tables" / "metrics.json").read_text(encoding="utf-8"))
            tbl8["columns"] = ["metric_name", "value"]
            (d8 / "tables" / "metrics.json").write_text(json.dumps(tbl8), encoding="utf-8")
            changed_receipt = cp.qualify_inert_fixtures(d8)
            self.assertNotEqual(base_receipt["input_fingerprint_sha256"], changed_receipt["input_fingerprint_sha256"])

            # 9. Invalid recorded_at calendar date rejected.
            with self.assertRaises(cp.PublicationError):
                cp.qualify_inert_fixtures(FIXTURES, recorded_at="2026-99-99T99:99:99Z")

            # 10. Body-only lang declaration cannot pass accessibility.
            d10 = self._copy_fixtures(root / "c10")
            p10 = d10 / "astro-page.md"
            p10.write_text(
                p10.read_text(encoding="utf-8").replace("lang: en\n", "") + "\nlang: en\n",
                encoding="utf-8",
            )
            r10 = cp.qualify_inert_fixtures(d10)
            self.assertEqual(r10["validation_checks"]["accessibility"], "fail")

            # 11. Markdown pipe-table contradiction fails numeric parity.
            d11 = self._copy_fixtures(root / "c11")
            p11 = d11 / "astro-page.md"
            p11.write_text(
                p11.read_text(encoding="utf-8") + "\n| metric | value |\n| --- | --- |\n| mean_score | 0.99 |\n",
                encoding="utf-8",
            )
            r11 = cp.qualify_inert_fixtures(d11)
            self.assertEqual(r11["state"], "failed")
            self.assertEqual(r11["validation_checks"]["numeric_parity"], "fail")

            # 12. Figure commit_sha and source_data_sha256 mixed from two different sources fails provenance.
            d12 = self._copy_fixtures(root / "c12")
            fig12 = json.loads((d12 / "figures" / "fig1.meta.json").read_text(encoding="utf-8"))
            fig12["source_commit_sha"] = "1" * 40  # src-metrics commit paired with src-figure digest
            (d12 / "figures" / "fig1.meta.json").write_text(json.dumps(fig12), encoding="utf-8")
            r12 = cp.qualify_inert_fixtures(d12)
            self.assertEqual(r12["state"], "failed")
            self.assertEqual(r12["validation_checks"]["figure_provenance"], "fail")

    def test_shadow_editorial_checks_reject_drift_swaps_and_bad_types(self) -> None:
        base = {
            "text": "Synthetic summary: sample_count is 42 and mean_score is 0.75 [@fictional2026a].",
            "citations": ["fictional2026a"],
        }
        good_draft = {
            "text": "Plain-language note: 42 synthetic items yielded mean_score 0.75 [@fictional2026a].",
            "citations": ["fictional2026a"],
            "evidence_refs": ["src-metrics"],
        }
        res_ok = cp.compare_editorial_shadow(base, good_draft)
        self.assertEqual(res_ok["status"], "advisory_ok")
        self.assertFalse(res_ok["approval_granted"])

        swapped = dict(good_draft, text="Plain-language note: 0.75 synthetic items yielded mean_score 42 [@fictional2026a].")
        self.assertEqual(cp.compare_editorial_shadow(base, swapped)["status"], "rejected")

        with self.assertRaises(cp.pvp.PolicyValidationError):
            cp.compare_editorial_shadow(base, dict(good_draft, approval_granted=1))

        with self.assertRaises(cp.PublicationError):
            cp.compare_editorial_shadow(base, dict(good_draft, citations="fictional2026a"))

        with self.assertRaises(cp.PublicationError):
            cp.compare_editorial_shadow(base, dict(good_draft, evidence_refs="   "))

        unsupported = dict(good_draft, text="This proves 42 synthetic items yielded mean_score 0.75 [@fictional2026a].")
        res_w = cp.compare_editorial_shadow(base, unsupported)
        self.assertEqual(res_w["status"], "withheld")
        self.assertIn("unsupported_claim:proves", res_w["unsupported_claims_withheld"])

    def test_source_edits_update_input_fingerprint_and_receipt_id(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d_base = self._copy_fixtures(root / "base")
            r_base = cp.qualify_inert_fixtures(d_base)

            d_typ = self._copy_fixtures(root / "typ")
            typ_path = d_typ / "typst-brief.typ"
            typ_path.write_text(typ_path.read_text(encoding="utf-8") + "\nAdditional neutral note.\n", encoding="utf-8")
            r_typ = cp.qualify_inert_fixtures(d_typ)
            self.assertEqual(r_typ["state"], "validated")
            self.assertNotEqual(r_base["input_fingerprint_sha256"], r_typ["input_fingerprint_sha256"])
            self.assertNotEqual(r_base["receipt_id"], r_typ["receipt_id"])

            d_astro = self._copy_fixtures(root / "astro")
            astro_path = d_astro / "astro-page.md"
            astro_path.write_text(astro_path.read_text(encoding="utf-8") + "\nAdditional neutral note.\n", encoding="utf-8")
            r_astro = cp.qualify_inert_fixtures(d_astro)
            self.assertEqual(r_astro["state"], "validated")
            self.assertNotEqual(r_base["input_fingerprint_sha256"], r_astro["input_fingerprint_sha256"])
            self.assertNotEqual(r_base["receipt_id"], r_astro["receipt_id"])

    def test_html_comments_stripped_and_numeric_tokens_not_truncated(self) -> None:
        # Unit checks on complete numeric tokens including thousands separators and scientific notation.
        self.assertFalse(cp._rendered_body_contains_metric("sample_count 42,000", "sample_count", 42.0))
        self.assertTrue(cp._rendered_body_contains_metric("sample_count 42,000", "sample_count", 42000.0))
        self.assertTrue(cp._rendered_body_contains_metric("sample_count 1,000", "sample_count", 1000.0))
        self.assertFalse(cp._rendered_body_contains_metric("sample_count 42,00", "sample_count", 42.0))
        self.assertTrue(cp._rendered_body_contains_metric("mean_score 1e-5", "mean_score", 1e-5))
        self.assertFalse(cp._rendered_body_contains_metric("mean_score 1e-5", "mean_score", 1.0))
        self.assertFalse(cp._rendered_body_contains_metric("mean_score 1e999", "mean_score", 1.0))
        self.assertTrue(cp._rendered_body_contains_metric("mean_score 0.75.", "mean_score", 0.75))
        self.assertFalse(cp._rendered_body_contains_metric("mean_score 0.99.", "mean_score", 0.75))
        self.assertFalse(cp._rendered_body_contains_metric("mean_score 0.75.2", "mean_score", 0.75))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # Thousands separator mismatch (42,000 must not truncate to 42).
            d_num = self._copy_fixtures(root / "num")
            p_num = d_num / "astro-page.md"
            p_num.write_text(p_num.read_text(encoding="utf-8").replace("sample_count 42", "sample_count 42,000"), encoding="utf-8")
            r_num = cp.qualify_inert_fixtures(d_num)
            self.assertEqual(r_num["state"], "failed")
            self.assertEqual(r_num["validation_checks"]["numeric_parity"], "fail")

            # Citation inside HTML comment cannot satisfy citations check.
            d_cit = self._copy_fixtures(root / "cit")
            p_cit = d_cit / "astro-page.md"
            p_cit.write_text(p_cit.read_text(encoding="utf-8").replace("[@fictional2026b]", "<!-- [@fictional2026b] -->"), encoding="utf-8")
            r_cit = cp.qualify_inert_fixtures(d_cit)
            self.assertEqual(r_cit["validation_checks"]["citations"], "fail")

            # H1 heading inside HTML comment cannot satisfy heading hierarchy.
            d_hd = self._copy_fixtures(root / "hd")
            p_hd = d_hd / "astro-page.md"
            p_hd.write_text(
                p_hd.read_text(encoding="utf-8").replace("# Fictional Publication Page", "<!-- # Fictional Publication Page -->"),
                encoding="utf-8",
            )
            r_hd = cp.qualify_inert_fixtures(d_hd)
            self.assertEqual(r_hd["validation_checks"]["layout"], "fail")

            # Image inside HTML comment cannot satisfy accessibility.
            d_img = self._copy_fixtures(root / "img")
            p_img = d_img / "astro-page.md"
            img_line = "![Bar summary of synthetic sample_count 42 and mean_score 0.75](figures/fig1.meta.json)"
            p_img.write_text(p_img.read_text(encoding="utf-8").replace(img_line, f"<!-- {img_line} -->"), encoding="utf-8")
            r_img = cp.qualify_inert_fixtures(d_img)
            self.assertEqual(r_img["validation_checks"]["accessibility"], "fail")

            # Figure token inside HTML comment cannot satisfy figure provenance.
            d_fig = self._copy_fixtures(root / "fig")
            p_fig = d_fig / "astro-page.md"
            p_fig.write_text(p_fig.read_text(encoding="utf-8").replace("fig-synthetic-01", "<!-- fig-synthetic-01 -->"), encoding="utf-8")
            r_fig = cp.qualify_inert_fixtures(d_fig)
            self.assertEqual(r_fig["validation_checks"]["figure_provenance"], "fail")

            # Unsafe link inside HTML comment is ignored (while metric comments still parse).
            d_lnk = self._copy_fixtures(root / "lnk")
            p_lnk = d_lnk / "astro-page.md"
            p_lnk.write_text(p_lnk.read_text(encoding="utf-8") + "\n<!-- [bad](../../etc/passwd) -->\n", encoding="utf-8")
            r_lnk = cp.qualify_inert_fixtures(d_lnk)
            self.assertEqual(r_lnk["state"], "validated")
            self.assertEqual(r_lnk["validation_checks"]["layout"], "pass")

    def test_shadow_editorial_detects_reassigned_metric_pairs(self) -> None:
        cases = [
            (
                "sample_count is 42 and mean_score is 0.75.",
                "mean_score is 42 and sample_count is 0.75.",
            ),
            (
                "alpha = 10 and beta = 20.",
                "beta = 10 and alpha = 20.",
            ),
            (
                "alpha: 10 and beta: 20.",
                "beta: 10 and alpha: 20.",
            ),
            (
                "alpha was 10 and beta was 20.",
                "beta was 10 and alpha was 20.",
            ),
            (
                "alpha 10 and beta 20.",
                "beta 10 and alpha 20.",
            ),
            (
                "sample_count is 1,000 and p_value is 1e-5.",
                "p_value is 1,000 and sample_count is 1e-5.",
            ),
            (
                "sample_count is 42 and mean_score is 0.75.",
                "mean_score is 42 and 0.75 items were observed.",
            ),
            (
                "alpha 1, beta 2, alpha 1.",
                "alpha 1, alpha 2, beta 1.",
            ),
        ]
        for base_text, draft_text in cases:
            with self.subTest(base_text=base_text, draft_text=draft_text):
                res = cp.compare_editorial_shadow(
                    {"text": base_text, "citations": []},
                    {"text": draft_text, "citations": [], "evidence_refs": ["src-metrics"]},
                )
                self.assertEqual(res["status"], "rejected")
                self.assertTrue(res["numeric_drift_detected"])

        ok_res = cp.compare_editorial_shadow(
            {"text": "sample_count = 42 and mean_score = 0.75.", "citations": []},
            {"text": "sample_count is 42 and mean_score is 0.75.", "citations": [], "evidence_refs": ["src-metrics"]},
        )
        self.assertEqual(ok_res["status"], "advisory_ok")
        self.assertFalse(ok_res["numeric_drift_detected"])

    def test_strip_typst_comments_preserves_urls_and_delimiters_in_strings(self) -> None:
        sample = (
            'caption: "See https://example.com and /* literal */", '
            'note: "Escaped \\"https://escaped.example\\" \\\\" // trailing comment\n'
            '/* outer /* nested */ comment */ alt: "Chart"\n'
        )
        cleaned = cp._strip_typst_comments(sample)
        self.assertIn('"See https://example.com and /* literal */"', cleaned)
        self.assertIn('"Escaped \\"https://escaped.example\\" \\\\"', cleaned)
        self.assertNotIn("trailing comment", cleaned)
        self.assertNotIn("outer", cleaned)
        self.assertNotIn("nested", cleaned)
        self.assertIn('alt: "Chart"', cleaned)

        with tempfile.TemporaryDirectory() as tmp:
            d = self._copy_fixtures(Path(tmp) / "url")
            p = d / "typst-brief.typ"
            orig = p.read_text(encoding="utf-8")
            updated = orig.replace(
                '  caption: [Synthetic aggregate summary table.],\n  alt: "Two-row summary table showing sample_count 42 and mean_score 0.75 from synthetic fixture data.",',
                '  caption: "See https://example.com", alt: "Two-row summary table showing sample_count 42 and mean_score 0.75 from synthetic fixture data.",',
            )
            self.assertNotEqual(orig, updated)
            p.write_text(updated, encoding="utf-8")
            receipt = cp.qualify_inert_fixtures(d)
            self.assertEqual(receipt["state"], "validated")
            self.assertEqual(receipt["validation_checks"]["accessibility"], "pass")


class ContinuousPublicationReconcilerAndEstateTests(unittest.TestCase):
    def test_reconcile_dedup_lock_retry_terminal_failure_and_strict_prior(self) -> None:
        fp = "a" * 64
        rev1 = "1" * 40
        ok_ev = {
            "scope": "repo-docs",
            "event_id": "ev-1",
            "input_fingerprint_sha256": fp,
            "writer_id": "writer-a",
            "outcome": "success",
            "revision_sha": rev1,
            "timestamp": "2026-12-26T01:00:00Z",
        }
        s1 = cp.reconcile_publication_state(ok_ev)
        self.assertEqual(s1["action"], "accepted_validated")
        self.assertEqual(s1["last_verified_revision"], rev1)

        self.assertEqual(cp.reconcile_publication_state(ok_ev, s1)["action"], "deduplicated_noop")

        locked = dict(s1, active_writer="writer-a")
        self.assertEqual(
            cp.reconcile_publication_state(dict(ok_ev, event_id="ev-2", writer_id="writer-b"), locked)["action"],
            "writer_lock_conflict",
        )

        # Reject invalid prior_state booleans/negatives/non-SHA closed_failed_keys and invalid calendar dates.
        bad_prior = copy.deepcopy(s1)
        bad_prior["attempts_by_key"] = {fp: True}
        with self.assertRaises(cp.pvp.PolicyValidationError):
            cp.reconcile_publication_state(dict(ok_ev, event_id="ev-3"), bad_prior)

        bad_serving = copy.deepcopy(s1)
        bad_serving["serving_stale_last_verified"] = "false"
        with self.assertRaises(cp.pvp.PolicyValidationError):
            cp.reconcile_publication_state(dict(ok_ev, event_id="ev-3b"), bad_serving)

        bad_closed = copy.deepcopy(s1)
        bad_closed["closed_failed_keys"] = ["not-a-sha"]
        with self.assertRaises(cp.PublicationError):
            cp.reconcile_publication_state(dict(ok_ev, event_id="ev-3c"), bad_closed)

        with self.assertRaises(cp.PublicationError):
            cp.reconcile_publication_state(dict(ok_ev, event_id="ev-4", timestamp="2026-02-31T00:00:00Z"))

        # Terminal failure blocks subsequent silent success on same input_key.
        fp2 = "b" * 64
        s_f1 = cp.reconcile_publication_state(
            dict(ok_ev, event_id="ev-f1", input_fingerprint_sha256=fp2, outcome="transient_failure"),
            s1,
            max_retries=2,
        )
        self.assertEqual(s_f1["action"], "retry_scheduled_bounded")
        s_f2 = cp.reconcile_publication_state(
            dict(ok_ev, event_id="ev-f2", input_fingerprint_sha256=fp2, outcome="transient_failure"),
            s_f1,
            max_retries=2,
        )
        self.assertEqual(s_f2["action"], "failed_retry_exhausted")
        self.assertFalse(s_f2["retry_allowed"])
        s_after = cp.reconcile_publication_state(
            dict(ok_ev, event_id="ev-late-ok", input_fingerprint_sha256=fp2, outcome="success"),
            s_f2,
        )
        self.assertEqual(s_after["action"], "rejected_after_terminal_failure")

    def test_classify_estate_redacts_private_and_checks_visibility_strictly(self) -> None:
        report = cp.classify_estate_applicability(
            [
                {"name": "repository-standards", "description": "Standards", "language": "Python", "topics": [], "has_pages": False, "visibility": "public"},
                {"name": "unimelb-thesis-template-typst", "description": "Thesis template", "language": "Typst", "topics": [], "has_pages": False, "visibility": "public"},
                {"name": "osf-cli-go", "description": "OSF CLI for research", "language": "Go", "topics": [], "has_pages": False, "visibility": "public"},
                {"name": "my-web-docs", "description": "Developer docs site", "language": "Astro", "topics": ["docs"], "has_pages": True, "visibility": "public"},
                {"name": "my-hybrid", "description": "Research benchmark docs", "language": "Python", "topics": ["research", "docs"], "has_pages": True, "visibility": "public"},
                {"name": "blank-repo", "description": "", "language": "", "topics": [], "has_pages": False, "visibility": "public"},
                {"name": "super-secret-private-repo", "visibility": "private"},
                {"name": "mystery-no-visibility", "description": "docs site", "language": "Astro"},
                {"name": "archived-old", "description": "Old docs", "archived": True, "visibility": "public"},
            ],
            generated_at="2026-12-26T10:00:00Z",
        )
        rendered = json.dumps(report)
        self.assertNotIn("super-secret-private-repo", rendered)
        self.assertNotIn("mystery-no-visibility", rendered)
        self.assertEqual(report["redacted_non_public_count"], 2)
        self.assertEqual(report["counts"]["software_docs"], 2)
        self.assertEqual(report["counts"]["research_publication"], 1)
        self.assertEqual(report["counts"]["hybrid"], 1)
        self.assertEqual(report["counts"]["not_applicable"], 1)
        self.assertEqual(report["counts"]["held_or_unknown"], 4)
        self.assertFalse(report["receipts_evaluated"])
        self.assertTrue(report["portfolio_acceptance_open"])

        # Duplicate case-folded names rejected.
        with self.assertRaisesRegex(cp.PublicationError, "duplicate repository entry"):
            cp.classify_estate_applicability([{"name": "Foo", "visibility": "public"}, {"name": "foo", "visibility": "public"}])

    def test_cli_strict_jsonl_rejects_duplicate_private_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            inv = Path(tmp) / "inv.jsonl"
            inv.write_text('{"name":"dup-secret","private":true,"private":false}\n', encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS / "continuous_publication.py"), "classify-estate", str(inv)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 2)

    def test_cli_qualify_exit_zero(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "continuous_publication.py"), "qualify-fixtures", str(FIXTURES)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["state"], "validated")

    def test_reconcile_blocks_tampered_exhaustion_validates_state_and_caps_seen_events(self) -> None:
        fp = "c" * 64
        rev = "2" * 40
        base_ev = {
            "scope": "repo-docs",
            "event_id": "ev-tamper-1",
            "input_fingerprint_sha256": fp,
            "writer_id": "writer-a",
            "outcome": "transient_failure",
            "revision_sha": rev,
            "timestamp": "2026-12-26T02:00:00Z",
        }

        # Key in closed_failed_keys must never schedule retries even if attempts_by_key was tampered to 0.
        tampered_closed = {
            "scope": "repo-docs",
            "active_writer": None,
            "seen_event_ids": ["ev-old"],
            "attempts_by_key": {fp: 0},
            "failed_receipts": [],
            "closed_failed_keys": [fp],
            "last_verified_revision": rev,
            "last_verified_fingerprint": "d" * 64,
            "current_state": "failed",
            "serving_stale_last_verified": True,
        }
        res_closed = cp.reconcile_publication_state(base_ev, tampered_closed, max_retries=3)
        self.assertEqual(res_closed["action"], "rejected_after_terminal_failure")
        self.assertFalse(res_closed["retry_allowed"])
        self.assertEqual(res_closed["attempts_by_key"][fp], 0)
        self.assertEqual(res_closed["failed_receipts"], [])

        # prev_attempts >= max_retries must never schedule retries even if closed_failed_keys was wiped.
        tampered_attempts = {
            "scope": "repo-docs",
            "active_writer": None,
            "seen_event_ids": ["ev-old"],
            "attempts_by_key": {fp: 2},
            "failed_receipts": [],
            "closed_failed_keys": [],
            "last_verified_revision": rev,
            "last_verified_fingerprint": "d" * 64,
            "current_state": "failed",
            "serving_stale_last_verified": True,
        }
        res_exhausted = cp.reconcile_publication_state(base_ev, tampered_attempts, max_retries=2)
        self.assertEqual(res_exhausted["action"], "failed_retry_exhausted")
        self.assertFalse(res_exhausted["retry_allowed"])
        self.assertIn(fp, res_exhausted["closed_failed_keys"])
        self.assertEqual(res_exhausted["attempts_by_key"][fp], 2)
        self.assertEqual(res_exhausted["failed_receipts"], [])

        # Invalid current_state rejected against LIFECYCLE_STATES.
        for bad_state in ("bogus_state", 123, None):
            bad_prior = dict(tampered_closed, current_state=bad_state)
            with self.assertRaisesRegex(cp.PublicationError, "current_state invalid"):
                cp.reconcile_publication_state(base_ev, bad_prior)

        # seen_event_ids above MAX_SEEN_EVENTS rejected; at cap, dedup works but new events fail closed.
        over_cap = dict(tampered_attempts, attempts_by_key={}, seen_event_ids=[f"e-{i}" for i in range(cp.MAX_SEEN_EVENTS + 1)])
        with self.assertRaisesRegex(cp.PublicationError, "seen_event_ids exceeds bound"):
            cp.reconcile_publication_state(base_ev, over_cap)

        at_cap = dict(tampered_attempts, attempts_by_key={}, seen_event_ids=[f"e-{i}" for i in range(cp.MAX_SEEN_EVENTS)])
        dup_at_cap = cp.reconcile_publication_state(dict(base_ev, event_id="e-0"), at_cap)
        self.assertEqual(dup_at_cap["action"], "deduplicated_noop")
        with self.assertRaisesRegex(cp.PublicationError, "seen_event_ids ceiling reached"):
            cp.reconcile_publication_state(dict(base_ev, event_id="e-new"), at_cap)

    def test_cli_classify_estate_rejects_output_matching_input(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inv = root / "inv.jsonl"
            original = '{"name":"demo-docs","visibility":"public","topics":["docs"]}\n'
            inv.write_text(original, encoding="utf-8")

            # Identical path.
            proc_same = subprocess.run(
                [sys.executable, str(SCRIPTS / "continuous_publication.py"), "classify-estate", str(inv), "--output", str(inv)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_same.returncode, 2)
            self.assertEqual(inv.read_text(encoding="utf-8"), original)

            # Symlink pointing to input inventory.
            sym = root / "inv-link.jsonl"
            os.symlink(inv, sym)
            proc_sym = subprocess.run(
                [sys.executable, str(SCRIPTS / "continuous_publication.py"), "classify-estate", str(inv), "--output", str(sym)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_sym.returncode, 2)
            self.assertEqual(inv.read_text(encoding="utf-8"), original)

            # Hard link pointing to input inventory.
            hard = root / "inv-hard.jsonl"
            os.link(inv, hard)
            proc_hard = subprocess.run(
                [sys.executable, str(SCRIPTS / "continuous_publication.py"), "classify-estate", str(inv), "--output", str(hard)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_hard.returncode, 2)
            self.assertEqual(inv.read_text(encoding="utf-8"), original)

            # Distinct output path still succeeds.
            out = root / "report.json"
            proc_ok = subprocess.run(
                [sys.executable, str(SCRIPTS / "continuous_publication.py"), "classify-estate", str(inv), "--output", str(out)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_ok.returncode, 0, proc_ok.stderr)
            report = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(report["counts"]["software_docs"], 1)


if __name__ == "__main__":
    unittest.main()
