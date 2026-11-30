"""Offline integrity, applicability and private aggregate controls for all profiles."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import copy
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from opengrep import scan_qodana_profiles as profiles

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "opengrep/qodana"


class ProfileBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = profiles.verify_bundle(BUNDLE)

    def test_complete_inventory_preserves_actual_language_membership(self):
        manifest = self.manifest
        self.assertEqual(len(manifest["rules"]), 393)
        self.assertEqual(len(manifest["licenses"]), 7)
        self.assertEqual(sum(len(p["rule_ids"]) for p in manifest["profiles"].values()), 393)
        java = manifest["profiles"]["java"]["rule_ids"]
        self.assertCountEqual(java, [
            "scala_cors_rule-PermissiveCORSInjection", "scala_xml_rule-XsltTransform",
        ])
        self.assertTrue(all(rule["path"].startswith("scala/")
                            for rule in manifest["rules"] if rule["id"] in java))
        self.assertEqual(len(manifest["profiles"]["c-cpp"]["rule_ids"]), 62)
        javascript = manifest["profiles"]["javascript-typescript"]
        self.assertEqual(len(javascript["rule_ids"]), 114)
        self.assertEqual(javascript["explicit_typescript_rule_count"], 40)

    def test_manifest_partition_and_licence_failures_are_rejected(self):
        def alter(manifest, mutation):
            if mutation == "unknown-member":
                manifest["profiles"]["java"]["rule_ids"][0] = "unknown"
            elif mutation == "cross-profile-member":
                manifest["profiles"]["java"]["rule_ids"][0] = manifest["profiles"]["scala"]["rule_ids"][0]
            elif mutation == "duplicate-rule":
                manifest["rules"][1]["id"] = manifest["rules"][0]["id"]
            elif mutation == "missing-gpl-companion":
                next(r for r in manifest["rules"] if r["license"] == "LGPL-3.0")["license_paths"].pop()
            elif mutation == "wrong-licence":
                rule = next(r for r in manifest["rules"] if r["license"] == "Apache-2.0")
                rule.update(license="MIT", license_paths=["LICENSE"])
            elif mutation == "duplicate-licence":
                manifest["licenses"][1] = copy.deepcopy(manifest["licenses"][0])
            elif mutation == "nonboolean-qualified":
                manifest["profiles"]["python"]["qualified"] = 1
            elif mutation == "missing-transform":
                manifest["compatibility_transforms"] = []
            elif mutation == "tampered-transform":
                manifest["compatibility_transforms"][0]["after"] = '        - pattern: "true"\n'
            elif mutation == "derived-digest":
                manifest["compatibility_transforms"][0]["derived_sha256"] = "0" * 64
            elif mutation == "original-digest":
                manifest["compatibility_transforms"][0]["original_sha256"] = "0" * 64
            elif mutation == "boolean-occurrences":
                manifest["compatibility_transforms"][0]["occurrences"] = True
            elif mutation == "missing-profile-transform":
                manifest["profiles"]["csharp"]["compatibility_transform_names"] = []
            elif mutation == "missing-python-transform":
                manifest["compatibility_transforms"].pop()
            elif mutation == "tampered-python-transform":
                manifest["compatibility_transforms"][1]["after"] = "patterns: []\n"
            elif mutation == "python-derived-digest":
                manifest["compatibility_transforms"][1]["derived_sha256"] = "0" * 64
            elif mutation == "missing-python-profile-transform":
                manifest["profiles"]["python"]["compatibility_transform_names"] = []
            elif mutation == "python-boolean-occurrences":
                manifest["compatibility_transforms"][1]["occurrences"] = True
            elif mutation == "omitted-target-extension":
                manifest["profiles"]["javascript-typescript"]["extensions"].remove(".mts")
            elif mutation == "wrong-language":
                next(r for r in manifest["rules"] if r["id"] in manifest["profiles"]["java"]["rule_ids"])["languages"] = ["scala"]

        mutations = (
            "unknown-member", "cross-profile-member", "duplicate-rule", "missing-gpl-companion",
            "wrong-licence", "duplicate-licence", "nonboolean-qualified", "missing-transform",
            "tampered-transform", "derived-digest", "original-digest", "boolean-occurrences",
            "missing-profile-transform",
            "missing-python-transform", "tampered-python-transform", "python-derived-digest",
            "missing-python-profile-transform", "python-boolean-occurrences",
            "omitted-target-extension", "wrong-language",
        )
        with tempfile.TemporaryDirectory() as temporary:
            bundle = Path(temporary) / "bundle"
            shutil.copytree(BUNDLE, bundle)
            for mutation in mutations:
                with self.subTest(mutation=mutation):
                    manifest = copy.deepcopy(self.manifest)
                    alter(manifest, mutation)
                    (bundle / profiles.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
                    with self.assertRaises(profiles.QualificationError):
                        profiles.verify_bundle(bundle)

    def test_nonpython_bytes_notices_and_extra_files_are_verified(self):
        for mutation in ("rule-bytes", "notice-bytes", "legacy-manifest", "extra-file", "symlink", "missing-gpl"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                bundle = Path(temporary) / "bundle"
                shutil.copytree(BUNDLE, bundle)
                rule = next(r for r in self.manifest["rules"] if r["languages"] == ["swift"])
                if mutation == "rule-bytes":
                    (bundle / rule["path"]).write_bytes(b"changed rule\n")
                elif mutation == "notice-bytes":
                    (bundle / "NOTICE.md").write_bytes(b"missing attribution\n")
                elif mutation == "legacy-manifest":
                    (bundle / "manifest.json").write_bytes(b"{}\n")
                elif mutation == "extra-file":
                    (bundle / "licenses/unlisted.txt").write_bytes(b"unlisted licence\n")
                elif mutation == "missing-gpl":
                    (bundle / "licenses/GPL-3.0.txt").unlink()
                else:
                    (bundle / rule["path"]).unlink()
                    (bundle / rule["path"]).symlink_to(BUNDLE / rule["path"])
                with self.assertRaises(profiles.QualificationError):
                    profiles.verify_bundle(bundle)

    def test_duplicate_json_key_is_not_silently_overwritten(self):
        with self.assertRaises(profiles.QualificationError):
            json.loads('{"profiles": {}, "profiles": {}}', object_pairs_hook=profiles._unique_object)

    def test_configuration_contains_exact_original_profile_without_basename_collisions(self):
        ids = set(self.manifest["profiles"]["javascript-typescript"]["rule_ids"])
        rules = [rule for rule in self.manifest["rules"] if rule["id"] in ids]
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "rules"
            profiles.stage_profile(BUNDLE, destination, rules)
            actual = {path.relative_to(destination).as_posix()
                      for path in destination.rglob("*") if path.is_file()}
            self.assertEqual(actual, {rule["path"] for rule in rules})
            for rule in rules:
                self.assertEqual((destination / rule["path"]).read_bytes(), (BUNDLE / rule["path"]).read_bytes())
            self.assertFalse((destination / "LICENSE").exists())
            self.assertFalse((destination / "manifest.json").exists())

    def test_csharp_derivative_changes_only_the_exact_line_and_preserves_raw_bundle(self):
        ids = set(self.manifest["profiles"]["csharp"]["rule_ids"])
        rules = [rule for rule in self.manifest["rules"] if rule["id"] in ids]
        transform = self.manifest["compatibility_transforms"][0]
        original = (BUNDLE / transform["path"]).read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "rules"
            applied = profiles.stage_profile(BUNDLE, destination, rules, self.manifest["compatibility_transforms"])
            self.assertEqual(len(applied), 1)
            self.assertEqual(applied[0]["name"], transform["name"])
            self.assertEqual(applied[0]["original_sha256"], transform["original_sha256"])
            self.assertEqual(applied[0]["derived_sha256"], transform["derived_sha256"])
            actual = {path.relative_to(destination).as_posix()
                      for path in destination.rglob("*") if path.is_file()}
            self.assertEqual(actual, {rule["path"] for rule in rules})
            self.assertEqual(len(actual), 30)
            for rule in rules:
                raw = (BUNDLE / rule["path"]).read_bytes()
                staged = (destination / rule["path"]).read_bytes()
                if rule["id"] == transform["rule_id"]:
                    self.assertEqual(raw.count(transform["before"].encode()), 1)
                    self.assertEqual(staged, raw.replace(transform["before"].encode(), transform["after"].encode(), 1))
                    self.assertEqual(hashlib.sha256(staged).hexdigest(), transform["derived_sha256"])
                    self.assertEqual(hashlib.sha1(b"blob " + str(len(staged)).encode() + b"\0" + staged).hexdigest(), transform["derived_git_blob_sha1"])
                else:
                    self.assertEqual(staged, raw)
            self.assertEqual((BUNDLE / transform["path"]).read_bytes(), original)
        with tempfile.TemporaryDirectory() as temporary, self.assertRaises(profiles.QualificationError):
            profiles.stage_profile(BUNDLE, Path(temporary) / "rules", rules)


    def test_python_profile_uses_the_shared_exact_derivative(self):
        ids = set(self.manifest["profiles"]["python"]["rule_ids"])
        rules = [rule for rule in self.manifest["rules"] if rule["id"] in ids]
        transform = profiles.shared.PYTHON_TRANSFORM
        original = (BUNDLE / transform["path"]).read_bytes()
        self.assertEqual(self.manifest["compatibility_transforms"][1], transform)
        self.assertEqual(self.manifest["profiles"]["python"]["compatibility_transform_names"], [transform["name"]])
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "rules"
            applied = profiles.stage_profile(BUNDLE, destination, rules, self.manifest["compatibility_transforms"])
            self.assertEqual(len(applied), 1)
            self.assertEqual(applied[0]["name"], transform["name"])
            self.assertEqual(applied[0]["derived_sha256"], transform["derived_sha256"])
            self.assertEqual(len(list(destination.rglob("*.yml"))), 68)
            for rule in rules:
                raw = (BUNDLE / rule["path"]).read_bytes()
                staged = (destination / rule["path"]).read_bytes()
                expected = (raw.replace(transform["before"].encode(), transform["after"].encode(), 1)
                            if rule["id"] == transform["rule_id"] else raw)
                self.assertEqual(staged, expected)
        self.assertEqual((BUNDLE / transform["path"]).read_bytes(), original)
        for alteration in (None, [], [profiles.APPROVED_TRANSFORM]):
            with self.subTest(alteration=alteration), tempfile.TemporaryDirectory() as temporary:
                with self.assertRaises(profiles.QualificationError):
                    profiles.stage_profile(BUNDLE, Path(temporary) / "rules", rules, alteration)


class SelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = profiles.verify_bundle(BUNDLE)

    def test_tracked_extension_selection_keeps_known_engine_gaps(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            names = ["example.py", "example.C", "example.h++", "module.mts", "module.cts", "readme.txt"]
            for name in names:
                (root / name).write_text("ordinary offline selection data\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "--", *names], check=True)
            (root / "untracked.swift").write_text("ordinary data\n", encoding="utf-8")
            extensions = tuple(sorted(set().union(*(s[2] for s in profiles.PROFILE_CONTRACTS.values()))))
            targets = profiles.shared.tracked_targets(root, ".", extensions=extensions)
            selected, absent = profiles.select_profiles(self.manifest, targets, None)
            self.assertEqual(selected["c-cpp"], ["example.C", "example.h++"])
            self.assertEqual(selected["javascript-typescript"], ["module.cts", "module.mts"])
            self.assertEqual(selected["python"], ["example.py"])
            self.assertIn("swift", absent)
            self.assertNotIn("readme.txt", targets)

    def test_csharp_is_selected_completely_and_unqualified_profiles_cannot_be_omitted(self):
        requested = profiles.parse_selection(self.manifest, "csharp")
        selected, absent = profiles.select_profiles(self.manifest, ["safe.py", "ordinary.cs"], requested)
        self.assertEqual(selected, {"csharp": ["ordinary.cs"]})
        self.assertEqual(absent, [])
        selected, _ = profiles.select_profiles(self.manifest, ["safe.py", "ordinary.cs"], None)
        self.assertEqual(set(selected), {"python", "csharp"})
        unqualified = copy.deepcopy(self.manifest)
        unqualified["profiles"]["csharp"]["qualified"] = False
        with self.assertRaisesRegex(profiles.QualificationError, "csharp.*unqualified"):
            profiles.parse_selection(unqualified, "csharp")
        with self.assertRaisesRegex(profiles.QualificationError, "csharp.*unqualified"):
            profiles.select_profiles(unqualified, ["safe.py", "ordinary.cs"], None)
        requested = profiles.parse_selection(self.manifest, "python")
        selected, absent = profiles.select_profiles(self.manifest, ["safe.py", "ordinary.cs"], requested)
        self.assertEqual(selected, {"python": ["safe.py"]})
        self.assertEqual(absent, [])

    def test_explicit_selection_and_no_target_accounting(self):
        for value in ("", "python,python", "auto,python", "unknown", "python,"):
            with self.subTest(value=value), self.assertRaises(profiles.QualificationError):
                profiles.parse_selection(self.manifest, value)
        requested = profiles.parse_selection(self.manifest, "python,swift")
        selected, absent = profiles.select_profiles(self.manifest, ["safe.py"], requested)
        self.assertEqual(selected, {"python": ["safe.py"]})
        self.assertEqual(absent, ["swift"])
        with self.assertRaises(profiles.QualificationError):
            profiles.select_profiles(self.manifest, ["safe.rs"], None)


class ProfileReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = profiles.verify_bundle(BUNDLE)

    def rules(self, name):
        ids = set(self.manifest["profiles"][name]["rule_ids"])
        return [rule for rule in self.manifest["rules"] if rule["id"] in ids]

    def report(self, name, targets):
        return {"version": "1.33.1", "results": [], "errors": [], "skipped_rules": [],
                "paths": {"scanned": targets.copy(), "skipped": []},
                "time": {"rules": [rule["id"] for rule in self.rules(name)]}}

    def test_advisories_stay_private_and_declarations_do_not_expand_to_114_ts_rules(self):
        rules = self.rules("javascript-typescript")
        targets = ["PRIVATE_SENTINEL.ts"]
        report = self.report("javascript-typescript", targets)
        for severity in ("WARNING", "ERROR"):
            rule = next(rule for rule in rules if rule["severity"] == severity)
            report["results"].append({"check_id": rule["id"], "path": targets[0],
                                      "extra": {"severity": severity, "message": "PRIVATE_SENTINEL"}})
        receipt = profiles.qualify_profile(
            report, name="javascript-typescript", rules=rules, targets=targets,
            exit_code=0, engine_version="1.33.1",
        )
        self.assertEqual(receipt["advisory_findings"], 2)
        self.assertEqual(receipt["rules_loaded"], 114)
        self.assertEqual(receipt["declared_rule_language_counts"], {"javascript": 114, "typescript": 40})
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(receipt))
        self.assertNotIn("python", json.dumps(receipt))

    def test_wrong_profile_ids_and_silent_extension_omissions_fail(self):
        targets = ["module.mts", "module.cts"]
        wrong_profile = self.report("python", targets)
        omitted = self.report("javascript-typescript", targets)
        omitted["paths"]["scanned"] = []
        omitted["time"]["rules"] = []
        for report in (wrong_profile, omitted):
            with self.subTest(report=report), self.assertRaises(profiles.QualificationError):
                profiles.qualify_profile(
                    report, name="javascript-typescript", rules=self.rules("javascript-typescript"),
                    targets=targets, exit_code=0, engine_version="1.33.1",
                )

    def test_profiles_cannot_pass_after_dropping_the_compatibility_rule(self):
        for name, target, transform in (("csharp", "ordinary.cs", profiles.APPROVED_TRANSFORM),
                                         ("python", "ordinary.py", profiles.shared.PYTHON_TRANSFORM)):
            with self.subTest(profile=name):
                targets = [target]
                report = self.report(name, targets)
                report["time"]["rules"].remove(transform["rule_id"])
                with self.assertRaises(profiles.QualificationError):
                    profiles.qualify_profile(
                        report, name=name, rules=self.rules(name), targets=targets,
                        exit_code=0, engine_version="1.33.1",
                    )

    def test_shared_flags_are_present_once_in_both_commands(self):
        engine, bundle, config = Path("/verified/opengrep"), BUNDLE, Path("/temporary/rules")
        command = profiles.profile_command(engine, bundle, config, ["safe.js"])
        legacy = profiles.shared.scan_command(engine, bundle, ["safe.py"])
        for flags in (command, legacy):
            for flag in ("--no-git-ignore", "--x-ignore-semgrepignore-files"):
                self.assertEqual(flags[:flags.index("--")].count(flag), 1)
        self.assertEqual(command[command.index("--jobs") + 1], "1")
        self.assertNotIn("--jobs", legacy)
        self.assertEqual(command[command.index("--config") + 1], "/temporary/rules")
        self.assertEqual(command[-2:], ["--", "safe.js"])
        for prohibited in ("--error", "--severity", "--exclude-rule", "--scan-unknown-extensions"):
            self.assertNotIn(prohibited, command)

    def test_second_profile_failure_has_no_partial_receipt_or_retained_raw_reports(self):
        with tempfile.TemporaryDirectory() as temporary:
            engine = Path(temporary) / "engine"
            engine.write_bytes(b"mocked executable identity")
            digest = hashlib.sha256(engine.read_bytes()).hexdigest()
            directories = []

            def run(command, **kwargs):
                if command[-1] == "--version":
                    return subprocess.CompletedProcess(command, 0, stdout="1.33.1\n")
                config = Path(command[command.index("--config") + 1])
                directories.append(config.parent)
                targets = command[command.index("--") + 1:]
                name = config.parent.name
                report = self.report(name, targets)
                if name == "javascript-typescript":
                    report["errors"] = [{"message": "PRIVATE_SENTINEL"}]
                kwargs["stdout"].write(json.dumps(report).encode())
                kwargs["stderr"].write(b"PRIVATE_SENTINEL diagnostics\n")
                return subprocess.CompletedProcess(command, 0)

            stdout, stderr = io.StringIO(), io.StringIO()
            with (mock.patch.object(profiles, "BUNDLE", BUNDLE),
                  mock.patch.object(profiles.shared, "tracked_targets", return_value=["safe.py", "safe.js"]),
                  mock.patch.object(profiles.subprocess, "run", side_effect=run),
                  redirect_stdout(stdout), redirect_stderr(stderr)):
                status = profiles.main(["--engine", str(engine), "--engine-version", "1.33.1",
                                        "--engine-sha256", digest])
            self.assertEqual(status, 2)
            self.assertEqual(stdout.getvalue(), "")
            self.assertIn("javascript-typescript", stderr.getvalue())
            self.assertNotIn("PRIVATE_SENTINEL", stderr.getvalue())
            self.assertEqual(len(directories), 2)
            self.assertTrue(all(not directory.exists() for directory in directories))


    def test_valid_profile_json_cannot_conceal_failed_diagnostics(self):
        cases = (
            ("1.33.1", "[00.09]" + profiles.shared.EXPERIMENTAL_OPTION_NOTICE, 0, 1),
            ("2.0.0", profiles.shared.EXPERIMENTAL_OPTION_NOTICE + "\n" + profiles.shared.UNSUPPORTED_VERSION_NOTICE, 0, 2),
            ("2.1.0", profiles.shared.EXPERIMENTAL_OPTION_NOTICE + "\n" + profiles.shared.UNSUPPORTED_VERSION_NOTICE, 0, 2),
            ("2.1.0", "[WARNING]: Skipping unknown field 'PRIVATE_SENTINEL'", 2, None),
            ("1.33.1", profiles.shared.UNSUPPORTED_VERSION_NOTICE, 2, None),
            ("2.0.0", "[00.09][WARNING]: Skipping unknown field 'PRIVATE_SENTINEL'", 2, None),
            ("2.0.0", profiles.shared.EXPERIMENTAL_OPTION_NOTICE + "\nERROR: PRIVATE_SENTINEL", 2, None),
        )
        for version, diagnostic, expected_status, notices in cases:
            with self.subTest(version=version, diagnostic=diagnostic), tempfile.TemporaryDirectory() as temporary:
                engine = Path(temporary) / "engine"
                engine.write_bytes(b"mocked executable identity")
                directories = []

                def run(command, **kwargs):
                    if command[-1] == "--version":
                        return subprocess.CompletedProcess(command, 0, stdout=version + "\n", stderr="")
                    config = Path(command[command.index("--config") + 1])
                    directories.append(config.parent)
                    targets = command[command.index("--") + 1:]
                    report = self.report("python", targets)
                    report["version"] = version
                    kwargs["stdout"].write(json.dumps(report).encode())
                    kwargs["stderr"].write(diagnostic.encode())
                    return subprocess.CompletedProcess(command, 0)

                stdout, stderr = io.StringIO(), io.StringIO()
                with (mock.patch.object(profiles, "BUNDLE", BUNDLE),
                      mock.patch.object(profiles.shared, "tracked_targets", return_value=["safe.py"]),
                      mock.patch.object(profiles.subprocess, "run", side_effect=run),
                      redirect_stdout(stdout), redirect_stderr(stderr)):
                    status = profiles.main(["--engine", str(engine), "--engine-version", version,
                                            "--engine-sha256", hashlib.sha256(engine.read_bytes()).hexdigest()])
                self.assertEqual(status, expected_status)
                if status == 0:
                    receipt = json.loads(stdout.getvalue())
                    self.assertEqual(receipt["rules_loaded"], 68)
                    self.assertEqual(receipt["accepted_option_notices"], notices)
                    self.assertEqual(receipt["profiles"]["python"]["accepted_option_notices"], notices)
                    self.assertEqual(receipt["profiles"]["python"]["compatibility_transforms"][0]["name"],
                                     profiles.shared.PYTHON_TRANSFORM["name"])
                else:
                    self.assertEqual(stdout.getvalue(), "")
                    self.assertIn("incomplete", stderr.getvalue())
                self.assertNotIn("PRIVATE_SENTINEL", stderr.getvalue())
                self.assertEqual(len(directories), 1)
                self.assertTrue(all(not directory.exists() for directory in directories))


if __name__ == "__main__":
    unittest.main()
