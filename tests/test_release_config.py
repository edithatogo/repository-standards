"""Validation tests for native GitHub Release Notes configuration (.github/release.yml)."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import unittest

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover - bare stdlib verification fallback
    yaml = None

ROOT = Path(__file__).resolve().parents[1]
RELEASE_CONFIG_PATH = ROOT / ".github" / "release.yml"
ALLOWED_EXCLUDE_KEYS = frozenset({"labels", "authors"})
ALLOWED_CATEGORY_KEYS = frozenset({"title", "labels", "exclude"})


def _unquote_yaml_scalar(raw: str) -> str:
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def _parse_release_yaml_stdlib(text: str) -> dict[str, Any]:
    """Minimal deterministic parser for the .github/release.yml subset (bare stdlib fallback)."""
    lines: list[tuple[int, str]] = []
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if "	" in raw_line[:indent]:
            raise ValueError("Tabs are not valid YAML indentation")
        lines.append((indent, stripped))

    if not lines or lines[0] != (0, "changelog:"):
        raise ValueError("Expected top-level 'changelog:' mapping")

    changelog: dict[str, Any] = {}
    idx = 1
    while idx < len(lines):
        indent, content = lines[idx]
        if indent == 0:
            raise ValueError(f"Unexpected top-level entry: {content!r}")
        if indent == 2 and content == "exclude:":
            exclude: dict[str, list[str]] = {}
            idx += 1
            while idx < len(lines) and lines[idx][0] > 2:
                sub_indent, sub_content = lines[idx]
                if sub_indent == 4 and sub_content.endswith(":"):
                    key = sub_content[:-1].strip()
                    items: list[str] = []
                    idx += 1
                    while idx < len(lines) and lines[idx][0] > 4:
                        item_indent, item_content = lines[idx]
                        if not item_content.startswith("- "):
                            raise ValueError(f"Expected list item under exclude.{key}: {item_content!r}")
                        items.append(_unquote_yaml_scalar(item_content[2:]))
                        idx += 1
                    exclude[key] = items
                else:
                    raise ValueError(f"Unexpected entry in exclude block: {sub_content!r}")
            changelog["exclude"] = exclude
        elif indent == 2 and content == "categories:":
            categories: list[dict[str, Any]] = []
            idx += 1
            while idx < len(lines) and lines[idx][0] > 2:
                cat_indent, cat_content = lines[idx]
                if cat_indent == 4 and cat_content.startswith("- "):
                    cat: dict[str, Any] = {}
                    first_kv = cat_content[2:].strip()
                    if ":" not in first_kv:
                        raise ValueError(f"Expected key: value in category entry: {cat_content!r}")
                    k, v = first_kv.split(":", 1)
                    cat[k.strip()] = _unquote_yaml_scalar(v)
                    idx += 1
                    while idx < len(lines) and lines[idx][0] >= 6:
                        field_indent, field_content = lines[idx]
                        if field_indent == 6 and field_content.endswith(":"):
                            field_key = field_content[:-1].strip()
                            field_items: list[str] = []
                            idx += 1
                            while idx < len(lines) and lines[idx][0] > 6:
                                _, item_content = lines[idx]
                                if not item_content.startswith("- "):
                                    raise ValueError(f"Expected list item under {field_key}: {item_content!r}")
                                field_items.append(_unquote_yaml_scalar(item_content[2:]))
                                idx += 1
                            cat[field_key] = field_items
                        elif field_indent == 6 and ":" in field_content:
                            fk, fv = field_content.split(":", 1)
                            cat[fk.strip()] = _unquote_yaml_scalar(fv)
                            idx += 1
                        else:
                            raise ValueError(f"Unexpected category line: {field_content!r}")
                    categories.append(cat)
                else:
                    raise ValueError(f"Unexpected entry in categories block: {cat_content!r}")
            changelog["categories"] = categories
        else:
            raise ValueError(f"Unexpected changelog key: {content!r}")
    return {"changelog": changelog}


def load_release_config(text: str) -> Any:
    """Parse release.yml using PyYAML when installed, falling back to stdlib parser."""
    if yaml is not None:
        return yaml.safe_load(text)
    return _parse_release_yaml_stdlib(text)


def validate_release_config(config: Any) -> list[str]:
    """Return a list of schema/hygiene validation errors for a parsed release.yml dict."""
    errors: list[str] = []
    if not isinstance(config, dict):
        return ["release.yml root must be a YAML mapping"]

    changelog = config.get("changelog")
    if not isinstance(changelog, dict):
        return ["release.yml must contain a top-level 'changelog' mapping"]

    exclude = changelog.get("exclude")
    if exclude is not None:
        if not isinstance(exclude, dict):
            errors.append("changelog.exclude must be a mapping when present")
        else:
            for key, values in exclude.items():
                if key not in ALLOWED_EXCLUDE_KEYS:
                    errors.append(f"changelog.exclude contains unsupported key: {key!r}")
                    continue
                if not isinstance(values, list) or not values:
                    errors.append(f"changelog.exclude.{key} must be a non-empty list of strings")
                    continue
                if not all(isinstance(item, str) and item.strip() for item in values):
                    errors.append(f"changelog.exclude.{key} must contain only non-empty strings")

    categories = changelog.get("categories")
    if not isinstance(categories, list) or not categories:
        errors.append("changelog.categories must be a non-empty list")
        return errors

    seen_titles: set[str] = set()
    seen_labels: dict[str, str] = {}
    catchall_indices: list[int] = []

    for idx, entry in enumerate(categories):
        if not isinstance(entry, dict):
            errors.append(f"changelog.categories[{idx}] must be a mapping")
            continue
        unknown = set(entry.keys()) - ALLOWED_CATEGORY_KEYS
        if unknown:
            errors.append(f"changelog.categories[{idx}] has unsupported keys: {sorted(unknown)}")
        title = entry.get("title")
        if not isinstance(title, str) or not title.strip():
            errors.append(f"changelog.categories[{idx}].title must be a non-empty string")
        else:
            norm_title = title.strip().lower()
            if norm_title in seen_titles:
                errors.append(f"duplicate category title: {title!r}")
            seen_titles.add(norm_title)

        labels = entry.get("labels")
        if not isinstance(labels, list) or not labels:
            errors.append(f"changelog.categories[{idx}].labels must be a non-empty list")
            continue
        for label in labels:
            if not isinstance(label, str) or not label.strip():
                errors.append(f"changelog.categories[{idx}] contains an empty or non-string label")
                continue
            cleaned = label.strip()
            if cleaned == "*":
                catchall_indices.append(idx)
                if len(labels) != 1:
                    errors.append(
                        f"catch-all category {title!r} must use '*' as its sole label"
                    )
            else:
                norm_label = cleaned.lower()
                if norm_label in seen_labels:
                    errors.append(
                        f"duplicate label {cleaned!r} across categories "
                        f"{seen_labels[norm_label]!r} and {title!r}"
                    )
                else:
                    seen_labels[norm_label] = str(title)

    if not catchall_indices:
        errors.append("changelog.categories must include a catch-all '*' category")
    elif len(catchall_indices) > 1:
        errors.append("changelog.categories must contain at most one catch-all '*' category")
    elif catchall_indices[0] != len(categories) - 1:
        errors.append("catch-all '*' category must be the final entry in changelog.categories")

    return errors


class ReleaseConfigTests(unittest.TestCase):
    def test_release_yml_exists_and_validates_cleanly(self) -> None:
        self.assertTrue(
            RELEASE_CONFIG_PATH.is_file(),
            f"Missing native GitHub release notes config: {RELEASE_CONFIG_PATH}",
        )
        raw = RELEASE_CONFIG_PATH.read_text(encoding="utf-8")
        parsed = load_release_config(raw)
        errors = validate_release_config(parsed)
        self.assertEqual(errors, [], f"Invalid .github/release.yml: {errors}")

        # Verify stdlib fallback parser agrees with PyYAML when PyYAML is present.
        stdlib_parsed = _parse_release_yaml_stdlib(raw)
        self.assertEqual(stdlib_parsed, parsed)

    def test_release_yml_covers_repository_taxonomy_and_catchall(self) -> None:
        raw = RELEASE_CONFIG_PATH.read_text(encoding="utf-8")
        parsed = load_release_config(raw)
        categories = parsed["changelog"]["categories"]
        all_labels = {
            label
            for cat in categories
            for label in cat["labels"]
        }
        for required_label in (
            "scorecard",
            "conformance",
            "tooling",
            "frontier",
            "dependencies",
            "documentation",
            "*",
        ):
            self.assertIn(required_label, all_labels)
        self.assertEqual(categories[-1]["labels"], ["*"])

        exclude = parsed["changelog"].get("exclude", {})
        self.assertIn("ignore-for-release", exclude.get("labels", []))
        self.assertTrue(exclude.get("authors"), "expected automated bot exclusions")

    def test_validator_rejects_malformed_configs(self) -> None:
        self.assertTrue(validate_release_config({}))
        self.assertTrue(validate_release_config({"changelog": {"categories": []}}))
        # Missing catch-all '*'
        no_catchall = {
            "changelog": {
                "categories": [
                    {"title": "Security", "labels": ["security"]},
                ]
            }
        }
        self.assertTrue(any("*" in e for e in validate_release_config(no_catchall)))
        # Catch-all '*' not last
        early_catchall = {
            "changelog": {
                "categories": [
                    {"title": "Other", "labels": ["*"]},
                    {"title": "Security", "labels": ["security"]},
                ]
            }
        }
        self.assertTrue(any("final entry" in e for e in validate_release_config(early_catchall)))
        # Duplicate label across categories
        dup_label = {
            "changelog": {
                "categories": [
                    {"title": "Security", "labels": ["security"]},
                    {"title": "Governance", "labels": ["security"]},
                    {"title": "Other", "labels": ["*"]},
                ]
            }
        }
        self.assertTrue(any("duplicate label" in e for e in validate_release_config(dup_label)))
        # Empty title and labels
        empty_fields = {
            "changelog": {
                "categories": [
                    {"title": "   ", "labels": []},
                    {"title": "Other", "labels": ["*"]},
                ]
            }
        }
        errs = validate_release_config(empty_fields)
        self.assertTrue(any("title" in e for e in errs))
        self.assertTrue(any("labels" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
