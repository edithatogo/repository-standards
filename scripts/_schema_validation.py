"""Compile repository-owned schemas with the qualified fastjsonschema subset.

This is structural validation, not provenance or authorization. Parsing and
semantic checks remain with callers. Newer-declared schemas must use only the
qualified common keywords; this is not a full Draft 2020-12 implementation.
"""

from copy import deepcopy


class SchemaError(ValueError):
    """Fixed schema-policy reason, without document values."""


class SchemaReferenceError(SchemaError):
    """A reference falls outside the caller's explicit local documents."""


ANNOTATIONS = frozenset({
    "$schema", "$id", "$comment", "title", "description", "default", "examples",
    "readOnly", "writeOnly", "deprecated",
})
MAPPINGS = frozenset({"properties", "patternProperties", "definitions", "$defs"})
SINGLES = frozenset({
    "additionalProperties", "additionalItems", "contains", "propertyNames",
    "not", "if", "then", "else",
})
GROUPS = frozenset({"allOf", "anyOf", "oneOf"})
KEYWORDS = ANNOTATIONS | MAPPINGS | SINGLES | GROUPS | frozenset({
    "$ref", "type", "enum", "const", "multipleOf", "maximum", "exclusiveMaximum",
    "minimum", "exclusiveMinimum", "maxLength", "minLength", "pattern", "format",
    "items", "maxItems", "minItems", "uniqueItems", "maxProperties", "minProperties",
    "required", "dependencies",
})
DRAFT7 = "https://json-schema.org/draft-07/schema"
COMMON_2020 = "https://json-schema.org/draft/2020-12/schema"


def _check_literal_data(value):
    # The pinned engine's resolver and exception expansion also walk literal
    # payloads. Refuse reference/identifier keys instead of changing their meaning.
    pending = [value]
    while pending:
        node = pending.pop()
        if isinstance(node, dict):
            if any(isinstance(node.get(key), str) for key in ("$ref", "$id", "id")):
                raise SchemaError("unsupported_reference_literal")
            pending.extend(node.values())
        elif isinstance(node, list):
            pending.extend(node)


def _check_schema(schema, references):
    pending = [(schema, DRAFT7, True)]
    while pending:
        node, inherited_dialect, root = pending.pop()
        if isinstance(node, bool):
            continue
        if not isinstance(node, dict):
            raise SchemaError("invalid_schema_node")
        dialect = node.get("$schema", inherited_dialect)
        if not isinstance(dialect, str):
            raise SchemaError("unsupported_schema_dialect")
        dialect = dialect.replace("http://", "https://", 1).rstrip("#")
        if dialect not in {DRAFT7, COMMON_2020}:
            raise SchemaError("unsupported_schema_dialect")
        if node.keys() - KEYWORDS:
            raise SchemaError("unsupported_schema_keyword")
        for keyword in node.keys() - MAPPINGS - SINGLES - GROUPS - {"$ref", "items", "dependencies"}:
            _check_literal_data(node[keyword])
        if not root and "$id" in node:
            raise SchemaError("nested_schema_identifier")
        if "$ref" in node:
            ref = node["$ref"]
            if not isinstance(ref, str) or (
                not ref.startswith("#") and ref.split("#", 1)[0] not in references
            ):
                raise SchemaReferenceError("remote_schema_reference")
            if dialect == COMMON_2020 and node.keys() - ANNOTATIONS - MAPPINGS - {"$ref"}:
                raise SchemaError("unsupported_ref_siblings")
        for keyword in MAPPINGS & node.keys():
            if not isinstance(node[keyword], dict):
                raise SchemaError("invalid_schema_mapping")
            pending.extend((child, dialect, False) for child in node[keyword].values())
        for keyword in SINGLES & node.keys():
            pending.append((node[keyword], dialect, False))
        for keyword in GROUPS & node.keys():
            if not isinstance(node[keyword], list):
                raise SchemaError("invalid_schema_group")
            pending.extend((child, dialect, False) for child in node[keyword])
        if "items" in node:
            items = node["items"]
            if isinstance(items, list):
                if dialect == COMMON_2020:
                    raise SchemaError("unsupported_tuple_items")
                pending.extend((child, dialect, False) for child in items)
            else:
                pending.append((items, dialect, False))
        if "dependencies" in node:
            if dialect == COMMON_2020 or not isinstance(node["dependencies"], dict):
                raise SchemaError("unsupported_schema_dependencies")
            for child in node["dependencies"].values():
                if isinstance(child, list):
                    _check_literal_data(child)
                else:
                    pending.append((child, dialect, False))


def compile_schema(schema, *, references=None):
    """Compile without defaults or network I/O; callers supply any referenced bytes.

    Draft-07 is the native dialect. The checked common subset of 2020-12 also
    permits `$defs` as a local JSON-pointer namespace and retains format checks.
    Existing caller caches own validator lifetime; no process-wide cache is added.
    """
    import fastjsonschema

    references = {} if references is None else references
    if not isinstance(references, dict) or any(
        not isinstance(uri, str) or not uri.startswith("https://") or "#" in uri
        for uri in references
    ):
        raise SchemaReferenceError("invalid_schema_reference_inventory")
    for document in (schema, *references.values()):
        _check_schema(document, references)
    documents = deepcopy(references)

    def resolve_local(uri):
        if uri not in documents:
            raise SchemaReferenceError("remote_schema_reference")
        return documents[uri]

    return fastjsonschema.compile(
        deepcopy(schema), use_default=False,
        handlers={"http": resolve_local, "https": resolve_local, "file": resolve_local},
    )
