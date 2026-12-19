#!/usr/bin/env bash
set -euo pipefail

[[ "$(uname -s)" == Linux && "$(uname -m)" == x86_64 ]]
root="$(mktemp -d "$RUNNER_TEMP/universal-health.XXXXXXXX")"
mkdir "$root/bin" "$root/npm"
fetch() {
    curl --fail --silent --show-error --location --retry 2 --connect-timeout 15 \
        --max-time 120 --proto '=https' --proto-redir '=https' "$1" -o "$2"
}
install_binary() {
    local url="$1" digest="$2" member="$3" name="$4"
    printf "Installing checksum-pinned %s\n" "$name"
    fetch "$url" "$root/archive.tar.gz"
    printf '%s  %s\n' "$digest" "$root/archive.tar.gz" | sha256sum --check --status
    # Resolve exactly one regular binary member after checksum verification.
    tar -tzf "$root/archive.tar.gz" > "$root/members"
    mapfile -t candidates < <(grep -E "(^|/)$name$" "$root/members")
    [[ ${#candidates[@]} -eq 1 ]]
    [[ "${candidates[0]}" == "$member" || "${candidates[0]##*/}" == "$name" ]]
    tar -xzOf "$root/archive.tar.gz" -- "${candidates[0]}" > "$root/bin/$name"
    chmod 0755 "$root/bin/$name"
}
install_binary \
    https://github.com/kjanat/actionlint/releases/download/v1.17.1/actionlint_1.17.1_linux_amd64.tar.gz \
    6bfe0f49f0e108b9b23732baf7de63bfa4d89174fa40f9cb98feb9676df3318f actionlint actionlint
install_binary \
    https://github.com/koalaman/shellcheck/releases/download/v0.11.0/shellcheck-v0.11.0.linux.x86_64.tar.gz \
    b7af85e41cc99489dcc21d66c6d5f3685138f06d34651e6d34b42ec6d54fe6f6 shellcheck-v0.11.0/shellcheck shellcheck
install_binary \
    https://github.com/crate-ci/typos/releases/download/v1.36.2/typos-v1.36.2-x86_64-unknown-linux-musl.tar.gz \
    d255f509aca7d43a50854cdc5ea94480b13918459992e3b5f2d0d8c4eadddb49 typos typos
install_binary \
    https://github.com/lycheeverse/lychee/releases/download/lychee-v0.21.0/lychee-x86_64-unknown-linux-gnu.tar.gz \
    a06547250f10021dcafc6ed5bb20fca75835b65711745b63cfdda34c29ff6a73 lychee lychee

# Use the lock from the already adopted markdownlint action; integrity is
# checked by npm ci and lifecycle scripts are disabled.
upstream=https://raw.githubusercontent.com/DavidAnson/markdownlint-cli2-action/21c1be1b93ad9ed58fa840aacc3f279cde2a72ff
fetch "$upstream/package.json" "$root/npm/package.json"
fetch "$upstream/package-lock.json" "$root/npm/package-lock.json"
[[ "$(git hash-object "$root/npm/package.json")" == 32d1520b4ad781fd02de1f2736556c2d5478c5cb ]]
[[ "$(git hash-object "$root/npm/package-lock.json")" == 724261d54dbcf4ccd5f4c61b1266002d1590224a ]]
(cd "$root/npm" && npm ci --omit=dev --ignore-scripts --no-audit --no-fund)

python -I -m venv "$root/venv"
"$root/venv/bin/python" -I -c 'import sys; sys.exit(sys.version_info[:3] != (3, 15, 1))'
"$root/venv/bin/python" -m pip install --disable-pip-version-check --only-binary=:all: \
    --require-hashes -r "$GITHUB_ACTION_PATH/yamllint.lock"
printf '%s\n' "$root/bin" "$root/npm/node_modules/.bin" "$root/venv/bin" >> "$GITHUB_PATH"
