"""Resolve the reviewed producer contract, never a consumer-supplied catalog."""
from datetime import date
from functools import cache
from graphlib import TopologicalSorter
import hashlib
import json
from pathlib import Path
import re

from _github_api import strict_json_loads

ROOT = Path(__file__).resolve().parents[1]


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(data):
    return hashlib.sha256(data if isinstance(data, bytes) else canonical(data)).hexdigest()


def load(path):
    return strict_json_loads((ROOT / path).read_bytes())


@cache
def validator(name):
    import fastjsonschema

    return fastjsonschema.compile(load(f"schemas/maintenance-{name}-v1.schema.json"), use_default=False)


def validate(name, data):
    try:
        validator(name)(data)
    except (ValueError, TypeError, RecursionError) as exc:
        # Do not include untrusted values or parser output in a public log.
        raise ValueError(f"invalid_{name}") from exc
    return data


@cache
def managed_path(strategy):
    files = load("managed-files/manifest.json")["files"]
    path, = (f["path"] for f in files if f["strategy"] == strategy)
    return path


def order(catalog):
    modules = validate("capabilities", catalog)["modules"]
    graph = {}
    for name, spec in sorted(modules.items()):
        graph[name] = sorted(spec["dependencies"])
        if set(spec["dependencies"] + spec["conflicts"]) - modules.keys():
            raise ValueError("unknown_module")
        if (spec["strategy"] == "managed_caller") != bool(spec["events"]):
            raise ValueError("invalid_event_binding")
        if "id-token" in spec["permissions"] and (name != "coverage" or spec["events"] != ["push"]):
            raise ValueError("unexpected_oidc")
    if any(set(p) - modules.keys() for p in [catalog["mandatory"], *catalog["profiles"].values()]):
        raise ValueError("unknown_profile_module")
    return tuple(TopologicalSorter(graph).static_order())


CATALOG = load("profiles/maintenance-capabilities.json")


def resolve(*, selected=None, profile=None, parameters=None, required=(), disabled=(),
            exceptions=None, today=None, catalog=CATALOG, legacy=False):
    """Profiles are suggestions for *new* declarations, not defaults on upgrade.

    Only the producer supplies required, disabled and time-bounded exceptions.
    An exception suppresses a suggestion, never a mandatory control or dependency.
    """
    ordered = order(catalog)
    modules = catalog["modules"]
    exceptions = {} if exceptions is None else exceptions
    today = today or date.today()
    if selected is None:
        if profile not in catalog["profiles"]:
            raise ValueError("unknown_profile")
        selected = [name for name in catalog["profiles"][profile]
                    if name not in disabled and not (
                        name in exceptions and date.fromisoformat(exceptions[name]) >= today)]
        origin = "suggested"
    else:
        origin = "requested"
    must = set(required) | (set() if legacy else set(catalog["mandatory"]))
    if (must | set(selected) | set(disabled) | set(exceptions)) - modules.keys():
        raise ValueError("unknown_module")
    if len(selected) != len(set(selected)):
        raise ValueError("duplicate_module")
    reasons = dict.fromkeys(selected, origin)
    reasons.update(dict.fromkeys(must, "required"))
    for name in reversed(ordered):
        if name in reasons:
            for dep in modules[name]["dependencies"]:
                reasons.setdefault(dep, "dependency:" + name)
    if set(disabled).intersection(reasons):
        raise ValueError("disabled_module")
    if ("rust-v1" in reasons) != legacy or legacy and len(reasons) != 1:
        raise ValueError("legacy_binding_only")
    params = {} if parameters is None else parameters
    if not isinstance(params, dict) or params.keys() - reasons.keys():
        raise ValueError("unused_parameters")
    result = {}
    for name in ordered:
        if name not in reasons:
            continue
        spec = modules[name]
        if set(spec["conflicts"]).intersection(reasons):
            raise ValueError("conflicting_modules")
        values = params.get(name, {})
        if not isinstance(values, dict) or values.keys() != spec["inputs"].keys():
            raise ValueError("parameter_mismatch")
        for key, kind in spec["inputs"].items():
            value = values[key]
            if (not isinstance(value, str) or len(value) > 160 or not re.fullmatch(
                    r"(?:[A-Za-z0-9][A-Za-z0-9_-]*/)*[A-Za-z0-9][A-Za-z0-9_-]*\." + kind, value)):
                raise ValueError("invalid_document_root")
            if kind == "tex" and "/" in value:
                raise ValueError("latex_requires_top_level_root")
        result[name] = {**spec, "reason": reasons[name], "parameters": values}
    return result
