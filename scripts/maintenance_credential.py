"""Separate F03 App identities. No user tokens, implicit scopes or key files."""
from contextlib import contextmanager
from datetime import UTC, datetime

from estate_audit_credential import AppAPI, AppScope, CredentialError, read_permissions, sign_jwt, valid_token, verify_token
import maintenance_capabilities as mc
from maintenance_inventory import OWNER, OWNER_ID
from maintenance_profile import sha

CENTRAL = "edithatogo/repository-standards"
WORKFLOW = CENTRAL + "/.github/workflows/estate-merge-conflicts.yml@refs/heads/main"
SCOPES = {
    "state": {"metadata": "read", "contents": "write"},
    "writer": {"metadata": "read", "contents": "write", "pull_requests": "write", "workflows": "write"},
    "close": {"metadata": "read", "issues": "write"},
}


def require(value):
    if not value:
        raise CredentialError("maintenance_scope_unverified")


def trusted(env, get, checkout):
    require(env["GITHUB_REPOSITORY"] == CENTRAL and env["GITHUB_REPOSITORY_ID"] == "1318044577"
            and env["GITHUB_ACTIONS"] == "true" and env["RUNNER_ENVIRONMENT"] == "github-hosted"
            and env["GITHUB_REF"] == "refs/heads/main" and env["GITHUB_WORKFLOW_REF"] == WORKFLOW
            and env["GITHUB_EVENT_NAME"] in ("schedule", "workflow_dispatch")
            and env["GITHUB_RUN_ATTEMPT"] == "1" and env["GITHUB_SHA"] == env["GITHUB_WORKFLOW_SHA"] == sha(checkout))
    meta = get("/repos/" + CENTRAL)
    ref = get("/repos/" + CENTRAL + "/git/ref/heads/main")
    require(meta["id"] == 1318044577 and meta["full_name"] == CENTRAL and meta["private"] is False
            and meta["default_branch"] == "main" and meta["owner"]["id"] == OWNER_ID
            and ref["ref"] == "refs/heads/main" and ref["object"]["type"] == "commit" and ref["object"]["sha"] == checkout)


def scope_for(identities, role, repository_id, key):
    require(set(identities) == set(SCOPES) and role in SCOPES and type(repository_id) is int and repository_id > 0)
    for field in ("app_id", "installation_id"):
        values = [app[field] for app in identities.values()]
        require(all(type(v) is int and v > 0 for v in values) and len(set(values)) == len(values))
    spec = identities[role]
    require(repository_id in spec["repository_ids"] and len(identities["state"]["repository_ids"]) == 1
            and not set(identities["state"]["repository_ids"]).intersection(
                identities["writer"]["repository_ids"] + identities["close"]["repository_ids"])
            and isinstance(key, str) and 0 < len(key) <= 16384)
    return AppScope(spec["app_id"], spec["installation_id"], OWNER, (repository_id,), key)


def permissions(role, proposal):
    requested = dict(SCOPES[role])
    if role == "writer":
        require(proposal and proposal.files and proposal.plan["change_class"] in
                {"adoption", "upgrade", "repair", "acceptance", "bootstrap"})
        workflows = [p for p in proposal.files if p.lower().startswith(".github/workflows/")]
        if workflows:
            require(workflows == [mc.managed_path("managed_caller")]
                    and proposal.plan["change_class"] in {"adoption", "upgrade"})
        else:
            requested.pop("workflows")
        require({r["path"]: r["after"] for r in proposal.plan["paths"]} ==
                {path: mc.digest(content) for path, content in proposal.files.items()})
    else:
        require(proposal is None)
    return requested


@contextmanager
def installation(role, scope, *, admit, proposal=None, api=None, signer=sign_jwt, clock=lambda: datetime.now(UTC)):
    """Use only inside the trusted coordinator after independent fresh reconstruction."""
    api = api or AppAPI()
    require(scope.owner == OWNER and len(scope.repository_ids) == 1 and scope.installation_selection == "selected")
    if proposal is not None:
        require(proposal.plan["repository_id"] == scope.repository_ids[0])
    requested = permissions(role, proposal)
    require(admit(role, scope.repository_ids[0], proposal) is True)
    jwt = signer(scope, clock())
    app = api.request("GET", "/app", jwt, 200)
    path = f"/app/installations/{scope.installation_id}"
    installed = api.request("GET", path, jwt, 200)
    require(type(app["id"]) is int and app["id"] == scope.app_id == installed["app_id"]
            and type(installed["id"]) is int and installed["id"] == scope.installation_id
            and installed["repository_selection"] == "selected" and installed["suspended_at"] is None)
    for identity, owner in [(app, "owner"), (installed, "account")]:
        require(identity[owner]["login"] == OWNER and identity[owner]["id"] == OWNER_ID
                and read_permissions(identity["permissions"], SCOPES[role]))
    reply = api.request("POST", path + "/access_tokens", jwt, 201,
                        payload={"repository_ids": list(scope.repository_ids), "permissions": requested})
    require(isinstance(reply, dict) and valid_token(reply.get("token")))
    token = reply["token"]
    try:
        verify_token(reply, scope, clock(), requested)
        row = reply["repositories"][0]
        require(row["owner"]["id"] == OWNER_ID and row["private"] is (role == "state"))
        if proposal is not None:
            require(row["full_name"] == proposal.plan["repository"])
        yield token
    finally:
        api.request("DELETE", "/installation/token", token, 204)
