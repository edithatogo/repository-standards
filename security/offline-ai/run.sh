#!/usr/bin/env bash
set -euo pipefail
cd /work
# The readonly workspace is owned by the checkout runner, not by the sandbox UID.
git config --global --add safe.directory /work
for executable in gitleaks opengrep python promptfoo git node; do command -v "$executable" >/dev/null || exit 2; done
quiet() { PYTHONPATH=/policy/security/offline-ai PYTHONSAFEPATH=1 python -P -m security.quiet_exec "$@"; }
run_agent_controls() (
  cd /policy/security/offline-ai
  quiet promptfoo-agent promptfoo eval -c promptfooconfig.integration.yaml --no-cache --no-progress-bar
)
test "${HF_HUB_OFFLINE:-}" = 1 && test "${npm_config_offline:-}" = true || exit 2
# A checked-out repository must never supply or override the scanner's trusted asset manifest.
quiet container-preflight python -m security.verify_container
quiet network-preflight python -m security.verify_network
quiet asset-preflight python -m security.verify_assets
# Verify the installed binary and trusted rules against ephemeral positive/negative controls.
quiet gitleaks-fixtures python /policy/security/offline-ai/scripts/verify_gitleaks.py
# Reuse exact reviewed fingerprints and the isolated Git view with offline rules.
quiet gitleaks-history python -I /policy/security/offline-ai/scripts/scan_gitleaks.py
if [[ "${QUALIFY_ARCHIVE:-false}" = true ]]; then
  test "${ENFORCE_AI:-false}" = true
  test -r /opt/aegis-search/manifest.json
  export AEGIS_SECURITY_AGENT_MANIFEST=/opt/aegis-search/manifest.json
  export SECURITY_AGENT_WORKSPACE=/work
  export SECURITY_AGENT_ADAPTER=/work/modules/aegisarchive/security/agent_security_adapter.py
  quiet archive-adapter python -I -B "$SECURITY_AGENT_ADAPTER"
  printf '%s\n' 'Archive Scout and access controls passed'
  run_agent_controls
  printf '%s\n' 'Archive application controls passed'
fi
quiet sast-fixtures python /policy/security/offline-ai/scripts/verify_sast_fixtures.py
if [[ "${QUALIFY_ARCHIVE:-false}" == true ]]; then
  python -I /policy/security/offline-ai/scripts/scan_archive_sast.py
else
  quiet opengrep opengrep scan --strict --disable-nosem --taint-intrafile --timeout 30 --config /policy/security/offline-ai/.opengrep/rules.yaml --error --exclude .git .
fi
quiet offline-policy-tests python -m pytest -q -p no:cacheprovider \
  /policy/security/offline-ai/tests/test_detect_ai.py \
  /policy/security/offline-ai/tests/test_agent_boundary.py \
  /policy/security/offline-ai/tests/test_verify_assets.py \
  /policy/security/offline-ai/tests/test_target_provider.py \
  /policy/security/offline-ai/tests/test_identifiers.py \
  /policy/security/offline-ai/tests/test_identifier_properties.py \
  /policy/security/offline-ai/tests/test_verify_network.py \
  /policy/security/offline-ai/tests/test_quiet_exec.py \
  /policy/security/offline-ai/tests/test_dlp_socket.py \
  /policy/security/offline-ai/tests/test_node_python_bridge.py
quiet node-tests node --test /policy/security/offline-ai/clients/node/dlp-client.test.mjs
ai=false
if [[ "${ENFORCE_AI:-false}" == true ]]; then
  ai=true
elif bash /policy/security/offline-ai/scripts/detect_ai.sh; then
  ai=true
else
  status=$?
  if [[ "$status" -ne 1 ]]; then
    echo "AI inspection failed closed" >&2
    exit 2
  fi
fi
if [[ "$ai" == true ]]; then
  test -f /opt/models/gliner-pii/gliner_config.json || { echo "Offline GLiNER model missing"; exit 2; }
  quiet offline-dlp-tests python -m pytest -q -p no:cacheprovider /policy/security/offline-ai/tests/test_local_dlp.py
  quiet offline-model-qualification python /policy/security/offline-ai/scripts/qualify_model.py
  cd /policy/security/offline-ai
  # Mock corpus verifies runner wiring, not application prompt safety.
  quiet promptfoo-mock promptfoo eval -c promptfooconfig.yaml --no-cache --no-progress-bar
  if [[ "${QUALIFY_ARCHIVE:-false}" != true ]]; then
    if [[ -f /work/security/agent_security_adapter.py ]]; then
      export SECURITY_AGENT_WORKSPACE=/work
      export SECURITY_AGENT_ADAPTER=/work/security/agent_security_adapter.py
      run_agent_controls
    elif [[ "${ENFORCE_AI:-false}" == true ]]; then
      echo 'Real local agent adapter required for enforced AI security profile' >&2
      exit 2
    fi
  fi
fi
