---
pre-agent-steps:
  - name: Start local llama-server (MTP)
    id: local-llm
    uses: ./.github/actions/setup-local-llm
    with:
      model_repo: unsloth/Qwen3.5-9B-MTP-GGUF
      model_file: Qwen3.5-9B-Q4_K_M.gguf
      model_alias: qwen3.5-9b-mtp
post-steps:
  - name: Stop local llama-server process
    if: always()
    shell: bash
    run: |
      set -euo pipefail
      PID_FILE="${RUNNER_TEMP}/llama-server.pid"
      if [[ -f "$PID_FILE" ]]; then
        PID="$(cat "$PID_FILE")"
        if [[ "$PID" =~ ^[0-9]+$ ]] && kill -0 "$PID" 2>/dev/null; then
          kill "$PID" || true
        fi
        rm -f "$PID_FILE"
      fi
  - name: Retain bounded local review receipt
    if: always()
    uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
    with:
      name: local-eval-receipt-${{ github.run_id }}-${{ github.run_attempt }}
      path: ${{ runner.temp }}/agent-eval-gate-summary.json
      if-no-files-found: warn
      retention-days: 14
engine:
  id: local-llama-eval
  display-name: Local llama-server PR Eval
  description: Deterministic + local loopback llama-server PR evaluator (zero cloud LLM APIs)
  experimental: true
  mcp: false
  behaviors:
    network:
      defaults:
        - 127.0.0.1
    execution:
      command-name: python3
      step-name: Run local llama-server PR evaluation
      write-timestamp: true
      args:
        - -I
        - .github/scripts/local_llama_eval.py
---
