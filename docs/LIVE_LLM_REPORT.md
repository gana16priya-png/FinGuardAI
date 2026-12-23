# Real local LLM pilot — 23 December 2026

**Purpose:** test the actual OpenAI-compatible function-calling adapter against local quantized open-weight models, not a mock HTTP server. All inputs were synthetic. Four most-recent held-out transaction records were chosen in fixed order (TX-08000 through TX-07997), independently of their model responses.

## Results

| Metric | Qwen2.5-0.5B initial pilot | Qwen2.5-1.5B structured pilot |
|---|---:|---:|
| Real inference cases | 4 | 4 |
| Cases with all three tool calls | 4 | 4 |
| Strict structured contract success | 0/4 | 4/4 |
| Correct exact evidence fields (score, review flag, shared accounts) | 0/12 | 12/12 |
| Fallback count | 4 | 0 |
| Median latency | 17.35 s | 14.40 s |
| p95 latency | 22.37 s | 19.96 s |
| Prompt tokens across cases | 4,711 | 4,895 |
| Completion tokens across cases | 1,199 | 729 |
| External API fees | $0 (local) | $0 (local) |

The initial 0.5B pilot called the tools but emitted narrative rather than JSON; all four outputs were rejected. The second pilot used a larger model **and** JSON-schema constrained generation after tools were collected. Consequently, this is a comparison of two configurations, not an isolated model-size ablation. Actual case durations include HTTP/tool-loop overhead but not startup/model download. External API fees are zero, not total compute cost; local hardware and electricity are excluded.

### Crucial finding: structured accuracy is not narrative factuality

Manual inspection of the second pilot (one reviewer, qualitative, not blinded) found misleading prose even though the three exact evidence fields and citations passed validation. For example:
- TX-08000 asserted six device signals that were not in the observed signals.
- TX-07998 said the case was acceptable even though its review flag was true.
- TX-07997 implied coordinated shared-device activity despite zero other shared accounts.

**Mitigation:** preserve the deterministic analyst note in the app. The LLM tool loop produces structured facts and citation IDs that must match the observed evidence. Unverified generated prose is retained only in this synthetic benchmark log for analysis; it is not displayed as a review recommendation. No financial transactions are authorized or denied.

This pilot is too small to establish generalization, comprehensive safety, hallucination rates or production readiness. The exact field accuracy is not classification accuracy, and citation membership is not citation entailment.

## Exact reproducibility

Test environment: Linux x86_64, local CPU inference, six inference threads, context 4096, one server slot. Server: llama.cpp build b13638 (commit cbe12fcef). No paid endpoint.

- Runtime release: https://github.com/ggml-org/llama.cpp/releases/tag/b13638
- Initial model: https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF (Q4_K_M SHA256 `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`)
- Second model: https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF (Q4_K_M SHA256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`)

Download compatible llama.cpp binaries and model weights separately after reviewing their terms; no external runtime/model weights are included in this project. Adjust paths for your platform.

```bash
llama-server -m qwen2.5-1.5b-instruct-q4_k_m.gguf --alias qwen2.5-1.5b-instruct-q4_k_m --host 127.0.0.1 --port 8790 -t 6 -c 4096 -np 1 --jinja
```

From the FinGuard root in a second terminal (PowerShell):

```powershell
$env:FINGUARD_LLM_URL="http://127.0.0.1:8790/v1"
$env:FINGUARD_LLM_MODEL="qwen2.5-1.5b-instruct-q4_k_m"
$env:FINGUARD_LLM_KEY="local"
.\.venv\Scripts\python.exe -m finguard.evaluate_live --cases 4 --local
```

For Linux/macOS use `export FINGUARD_LLM_URL=http://127.0.0.1:8790/v1` and `export FINGUARD_LLM_MODEL=qwen2.5-1.5b-instruct-q4_k_m`, then `./.venv/bin/python -m finguard.evaluate_live --cases 4 --local`. Local timings vary by hardware and contention. For a larger run use `--cases 50 --local`, recording output under a new file with `--output artifacts/live_llm_50.json` so original benchmark evidence is not overwritten.

Raw measurements and generated responses: `artifacts/live_llm_pilot.json` and `artifacts/live_llm_evaluation.json`. The first JSON preserves a pre-schema configuration; the current adapter implements the second configuration. The current benchmark automatically validates exact fields; the separate manual prose observations were appended to the recorded run after inspection.
