"""Shared schema compilation contracts; semantic validators remain independently tested."""

import ast
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import fastjsonschema

from _schema_validation import SchemaError, SchemaReferenceError, compile_schema

ROOT = Path(__file__).resolve().parents[1]
DRAFT7 = "http://json-schema.org/draft-07/schema#"
COMMON_2020 = "https://json-schema.org/draft/2020-12/schema"


class SchemaValidationTests(unittest.TestCase):
    def test_validation_never_inserts_defaults_or_changes_schema(self):
        schema = {"type": "object", "properties": {
            "value": {"type": "integer", "default": 3},
            "nested": {"type": "object", "properties": {"flag": {"default": True}}},
        }}
        original_schema = deepcopy(schema)
        document = {"nested": {}}
        validator = compile_schema(schema)
        self.assertEqual(validator(document), {"nested": {}})
        self.assertEqual(document, {"nested": {}})
        self.assertEqual(schema, original_schema)

    def test_local_fragments_and_supplied_documents_need_no_transport(self):
        uri = "https://schemas.example.invalid/count.json"
        references = {uri: {"$id": uri, "$defs": {"count": {"type": "integer", "minimum": 1}}}}
        schema = {"$schema": COMMON_2020, "type": "object", "properties": {
            "count": {"$ref": uri + "#/$defs/count"},
            "name": {"$ref": "#/$defs/name"},
        }, "$defs": {"name": {"type": "string", "minLength": 1}}}
        original = deepcopy(references)
        with patch("urllib.request.urlopen", side_effect=AssertionError("transport forbidden")):
            validator = compile_schema(schema, references=references)
            validator({"count": 2, "name": "fixture"})
            with self.assertRaises(fastjsonschema.JsonSchemaValueException):
                validator({"count": 0})
        self.assertEqual(references, original)

    def test_unlisted_references_fail_without_transport(self):
        for reference in ("https://schemas.example.invalid/missing.json", "other.json", "file:///missing.json"):
            with self.subTest(reference=reference), patch(
                "urllib.request.urlopen", side_effect=AssertionError("transport forbidden")
            ), self.assertRaisesRegex(SchemaReferenceError, "^remote_schema_reference$"):
                compile_schema({"$ref": reference})

    def test_referenced_documents_obey_the_same_policy(self):
        uri = "https://schemas.example.invalid/first.json"
        with self.assertRaises(SchemaReferenceError):
            compile_schema({"$ref": uri}, references={uri: {"$ref": "https://schemas.example.invalid/second.json"}})
        with self.assertRaisesRegex(SchemaError, "unsupported_schema_keyword"):
            compile_schema({"$ref": uri}, references={uri: {"unevaluatedProperties": False}})

    def test_newer_keywords_are_rejected_in_schema_positions(self):
        for keyword, value in (
            ("dependentRequired", {"line": ["path"]}), ("unevaluatedProperties", False),
            ("prefixItems", [{"type": "string"}]), ("minContains", 0),
            ("maxContains", 1), ("$dynamicRef", "#node"),
        ):
            with self.subTest(keyword=keyword), self.assertRaisesRegex(SchemaError, "unsupported_schema_keyword"):
                compile_schema({"$schema": COMMON_2020, "properties": {"value": {keyword: value}}})

    def test_property_names_and_literals_are_data(self):
        value = {"dependentRequired": "literal"}
        schema = {"type": "object", "properties": {
            "dependentRequired": {"const": "literal"}, "$ref": {"type": "string"},
        }, "const": value, "examples": [value], "default": value}
        compile_schema(schema)(value)
        for key in ("$ref", "$id", "id"):
            compile_schema({"properties": {key: {"type": "string"}}})({key: "literal"})

    def test_reference_literals_are_an_explicit_engine_boundary(self):
        for keyword in ("const", "enum", "default", "examples", "title", "required", "type"):
            for key in ("$ref", "$id", "id"):
                literal = {"nested": [{key: "https://example.invalid/literal"}]}
                value = [literal] if keyword in {"enum", "examples", "required"} else literal
                with self.subTest(keyword=keyword, key=key), patch(
                    "urllib.request.urlopen", side_effect=AssertionError("transport forbidden")
                ), self.assertRaisesRegex(SchemaError, "^unsupported_reference_literal$"):
                    compile_schema({keyword: value})
        for value in ("#/definitions/value", "https://example.invalid/literal"):
            with self.subTest(dependency=value), self.assertRaisesRegex(SchemaError, "^unsupported_reference_literal$"):
                compile_schema({"dependencies": {"value": [{"$ref": value}]}})

    def test_common_newer_dialect_ref_siblings_are_explicitly_bounded(self):
        schema = {"$schema": COMMON_2020, "$ref": "#/$defs/name", "$defs": {
            "name": {"type": "string"}}, "description": "Annotation remains allowed"}
        compile_schema(schema)("fixture")
        with self.assertRaisesRegex(SchemaError, "unsupported_ref_siblings"):
            compile_schema(dict(schema, minLength=10))
        # Draft-07 explicitly ignores assertion siblings, unlike Draft 2020-12.
        compile_schema(dict(schema, **{"$schema": DRAFT7, "minLength": 10}))("ok")

    def test_unsupported_dialects_scope_changes_and_tuple_semantics_fail(self):
        for schema in (
            {"$schema": "https://json-schema.org/draft/2019-09/schema"},
            {"properties": {"value": {"$id": "https://example.invalid/nested"}}},
            {"$schema": COMMON_2020, "items": [{"type": "string"}]},
            {"$schema": COMMON_2020, "dependencies": {"x": ["y"]}},
        ):
            with self.subTest(schema=schema), self.assertRaises(SchemaError):
                compile_schema(schema)

    def test_repository_schema_inventory_has_one_explicit_semantic_boundary(self):
        directory = ROOT / "schemas"
        references = {
            "https://github.com/edithatogo/repository-standards/schemas/" + name:
                json.loads((directory / name).read_text())
            for name in ("release-supply-chain-v1.schema.json", "native-archive-intake-v1.schema.json")
        }
        for path in sorted(directory.glob("*.schema.json")):
            with self.subTest(schema=path.name):
                schema = json.loads(path.read_text())
                if path.name == "work-package-v1.schema.json":
                    # Existing work_packages.py enforces this newer cardinality contract.
                    with self.assertRaisesRegex(SchemaError, "unsupported_schema_keyword"):
                        compile_schema(schema)
                else:
                    compile_schema(schema, references=references)

    def test_production_compilation_uses_the_shared_boundary(self):
        direct = []
        for path in (ROOT / "scripts").glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and isinstance(node.func.value, ast.Name)
                        and node.func.value.id == "fastjsonschema" and node.func.attr == "compile"):
                    direct.append(path.name)
        self.assertEqual(direct, ["_schema_validation.py"])


if __name__ == "__main__":
    unittest.main()
