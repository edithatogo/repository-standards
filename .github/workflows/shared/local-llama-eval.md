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
      env:
        LOCAL_LLM_ENDPOINT: http://127.0.0.1:8080/v1
        LOCAL_LLM_MODEL: qwen3.5-9b-mtp
      args:
        - -I
        - -c
        - |
          import json
          import os
          import re
          import shutil
          import subprocess
          import sys
          import urllib.error
          import urllib.request
          from pathlib import Path

          base_ref = os.environ.get("GITHUB_BASE_REF", "main")
          endpoint = os.environ.get("LOCAL_LLM_ENDPOINT", "http://127.0.0.1:8080/v1").rstrip("/")
          model = os.environ.get("LOCAL_LLM_MODEL", "qwen3.5-9b-mtp")

          def git(*args):
              res = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
              return res.stdout if res.returncode == 0 else ""

          def get_diff():
              files = [l.strip() for l in git("diff", "--name-only", f"origin/{base_ref}...HEAD").splitlines() if l.strip()]
              if files:
                  return files, git("diff", "--unified=3", f"origin/{base_ref}...HEAD")
              subprocess.run(
                  ["git", "fetch", "--no-tags", "--depth=50", "origin", base_ref],
                  capture_output=True, text=True, check=False,
              )
              files = [l.strip() for l in git("diff", "--name-only", "FETCH_HEAD...HEAD").splitlines() if l.strip()]
              if files:
                  return files, git("diff", "--unified=3", "FETCH_HEAD...HEAD")
              files = [l.strip() for l in git("diff", "--name-only", "HEAD~1...HEAD").splitlines() if l.strip()]
              return files, git("diff", "--unified=3", "HEAD~1...HEAD")

          changed_files, diff_text = get_diff()

          # Deterministic hygiene checks
          secret_patterns = [
              ("AWS Access Key", re.compile(r"AKIA[0-9A-Z]{16}")),
              ("GitHub Token", re.compile(r"gh[pousr]_[A-Za-z0-9_]{36,}")),
              ("Private Key Header", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
              ("Generic API Key Assignment", re.compile(r"(?i)(?:openai|anthropic|gemini)_api_key\s*[:=]\s*['\"]?[A-Za-z0-9_-]{16,}")),
          ]
          added_lines = [line[1:] for line in diff_text.splitlines() if line.startswith("+") and not line.startswith("+++")]
          secret_hits = []
          for label, pat in secret_patterns:
              if any(pat.search(line) for line in added_lines):
                  secret_hits.append(label)

          test_files = [f for f in changed_files if ("test" in f.lower() or f.lower().endswith("_test.go") or f.lower().endswith(".spec.ts"))]
          code_files = [f for f in changed_files if f.endswith((".py", ".js", ".ts", ".go", ".rs", ".sh")) and f not in test_files]

          # Bounded local LLM review via loopback llama-server
          bounded_diff = diff_text[:12000]
          llm_status = "PASS"
          llm_findings = "No material defects flagged by local llama-server."
          if bounded_diff.strip():
              prompt = (
                  "You are a read-only PR evaluation gate. Evaluate the following unified diff strictly for "
                  "(1) diff correctness, (2) test coverage, and (3) secret/lint hygiene. "
                  "Respond in JSON with keys: correctness_status (PASS|WARN|FAIL), correctness_note, "
                  "coverage_status (PASS|WARN|FAIL), coverage_note, hygiene_status (PASS|WARN|FAIL), hygiene_note.\n\n"
                  f"Changed files: {', '.join(changed_files[:40])}\n\nDiff:\n{bounded_diff}"
              )
              payload = json.dumps({
                  "model": model,
                  "messages": [{"role": "user", "content": prompt}],
                  "temperature": 0.0,
                  "max_tokens": 512,
              }).encode("utf-8")
              req = urllib.request.Request(
                  f"{endpoint}/chat/completions",
                  data=payload,
                  headers={"Content-Type": "application/json"},
                  method="POST",
              )
              try:
                  with urllib.request.urlopen(req, timeout=120) as resp:
                      body = json.loads(resp.read().decode("utf-8"))
                      content = body["choices"][0]["message"]["content"].strip()
                      m = re.search(r"\{.*\}", content, re.DOTALL)
                      parsed = json.loads(m.group(0)) if m else {}
                      llm_status = parsed.get("correctness_status", "PASS")
                      llm_findings = parsed.get("correctness_note", content[:300].replace("\n", " "))
              except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, IndexError) as exc:
                  llm_status = "WARN"
                  llm_findings = f"Local llama-server review unavailable or unparseable: {type(exc).__name__}"

          cov_status = "PASS" if (not code_files or test_files) else "WARN"
          cov_note = (
              f"{len(test_files)} test file(s) changed alongside {len(code_files)} source file(s)."
              if code_files else f"No source code files changed ({len(changed_files)} total file(s))."
          )
          hyg_status = "FAIL" if secret_hits else "PASS"
          hyg_note = f"Potential secret pattern(s) detected: {', '.join(secret_hits)}" if secret_hits else "No hardcoded secret patterns detected in added lines."

          overall = "FAIL" if "FAIL" in (llm_status, cov_status, hyg_status) else ("WARN" if "WARN" in (llm_status, cov_status, hyg_status) else "PASS")
          table = "\n".join([
              "## Agentic Eval Gate Summary (Local `llama-server`)",
              "",
              f"**Overall verdict:** `{overall}` | **Model:** `{model}` (loopback `127.0.0.1:8080`, zero cloud APIs)",
              "",
              "| Dimension | Status | Findings |",
              "| --- | --- | --- |",
              f"| Diff Correctness | `{llm_status}` | {llm_findings} |",
              f"| Test Coverage | `{cov_status}` | {cov_note} |",
              f"| Secret & Lint Hygiene | `{hyg_status}` | {hyg_note} |",
              "",
              f"_Files inspected: {len(changed_files)} (diff truncated to 12,000 chars for local evaluation)_",
          ])

          print(table)
          summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
          if summary_path:
              with open(summary_path, "a", encoding="utf-8") as fh:
                  fh.write(table + "\n")

          report_path = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "agent-eval-gate-summary.md"
          report_path.write_text(table + "\n", encoding="utf-8")

          # Emit PR comment via gh-aw safe outputs
          emitted = False
          safeoutputs_bin = shutil.which("safeoutputs")
          if safeoutputs_bin:
              res = subprocess.run(
                  [safeoutputs_bin, "add_comment", "--body", "."],
                  input=table + "\n",
                  text=True,
                  capture_output=True,
                  check=False,
              )
              if res.returncode == 0:
                  emitted = True
          if not emitted:
              outputs_file = os.environ.get("GH_AW_SAFE_OUTPUTS")
              if outputs_file:
                  out_path = Path(outputs_file)
                  out_path.parent.mkdir(parents=True, exist_ok=True)
                  with out_path.open("a", encoding="utf-8") as fh:
                      fh.write(json.dumps({"type": "add_comment", "body": table}) + "\n")

          if overall == "FAIL":
              sys.exit(1)
---
