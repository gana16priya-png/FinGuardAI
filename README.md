# FinGuard AI
**A transparent, synthetic financial-risk investigation workbench** — independent AI-assisted portfolio research prototype, not a PayPal product.

FinGuard brings together a transaction-risk classifier, historical entity graph, vector retrieval of fictional policies, a bounded LangGraph workflow, and an optional LLM tool-calling adapter. The analyst workspace lets a human search cases, inspect evidence and explore model performance without automatically blocking or approving payments.

## Dashboard preview

![Investigation dashboard](docs/investigation.png)

![Evaluation dashboard](docs/evaluation.png)

### Interactive workspace

- Search and filter sampled transactions by identifier, cross-border status or high value; edit a case to simulate new inputs.
- Inspect the validation-selected risk threshold, contextual signals and bounded deterministic review note.
- Explore the historical entity graph by selecting customer, merchant or device nodes; expand ranked policy evidence and export the investigation as JSON.
- Compare held-out model metrics and confusion matrices, and switch between the F2 threshold and a fixed top-5% review budget.

## Architecture

```mermaid
flowchart LR
    A[Validated synthetic transaction] --> B[ML risk scoring]
    B --> C[NetworkX historical entity graph]
    C --> D[FAISS TF-IDF policy retrieval]
    D --> E[Evidence synthesis]
    E --> F[Human-review dashboard]
    E -. optional .-> G[LLM read-only function calls]
    G -. validated note or fallback .-> E
    H[(SQLite synthetic history)] --> C
    I[Offline evaluation harness] -. evaluates .-> B
    I -. evaluates .-> D
    I -. evaluates .-> E
```

The LangGraph state machine chains four specialist nodes (risk, graph, retrieval, review). Graph evidence enriches retrieval queries, but this is graph-enhanced retrieval, not full semantic knowledge-graph-based GraphRAG. FAISS indexes sparse-derived TF-IDF vectors; no transformer embeddings are used. In optional mode the LLM can call three precomputed evidence tools only. There is no arbitrary execution, autonomous payment action or real financial connection.

## Measured benchmark

Data is generated using seed 42 from a deliberately stochastic nonlinear toy process. Chronological split: 4,800 training, 1,600 validation, 1,600 holdout; 131 positives in holdout (8.19%). IDs and fraud labels are excluded from model features. The graph is built exclusively from training-window observed edges. We choose the model with highest validation PR-AUC (average precision), and choose an F2 threshold using validation data only.

| Model | Holdout average precision | ROC-AUC | Recall | Precision |
|---|---:|---:|---:|---:|
| Logistic regression (selected) | 0.260 | 0.771 | 88.5% | 12.6% |
| Gradient boosting | 0.270 | 0.766 | 86.3% | 12.3% |
| Ablation: no behavioral signals | 0.170 | 0.653 | 60.3% | 12.1% |

The selected threshold is 0.06. Selected-model confusion matrix: 116 true positives, 15 false negatives, 808 false positives, 661 true negatives. The low precision and large review load are clear limitations. Do not present these as real-world fraud performance. Holdout gradient boosting has higher PR-AUC, but it was not selected because validation performance was lower.

| Offline workflow evaluation | Measured result |
|---|---:|
| Retrieval hit@3 on 18 hand-authored queries | 18/18 |
| Retrieval MRR@3 | 1.00 |
| End-to-end offline cases completed | 100/100 |
| Output citation membership | 100/100 |
| p50 / p95 runtime (this execution environment) | 4.13 / 7.05 ms |
| Automated backend/contract tests | 12 passed |
| External LLM spend | $0 offline (no calls) |

The policy queries are small and authored to match the corpus, so the retrieval result is not evidence of generalization. Citation membership is not factual accuracy. Latency is not a service-level guarantee and excludes a live LLM, network and browser rendering. The offline results exclude real LLM inference. The separate small local-model pilot tests structured evidence correctness and contract adherence; it is not a comprehensive factuality, fairness or safety benchmark.

## Review-capacity evaluation

Run `python -m finguard.evaluate_capacity` to reproduce the selected logistic regression's alert-budget experiment on the same 1,600 held-out synthetic transactions (131 positive labels, 8.2% prevalence).

| Review policy | Alerts | True positives | False positives | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Validation-selected F2 threshold | 924 (57.75%) | 116 | 808 | 12.55% | 88.55% |
| Top 5% by predicted risk | 80 (5%) | 27 | 53 | 33.75% | 20.61% |

The F2 threshold was tuned using validation labels only; the top-5% batch is ranked by predicted score, not test labels. The exact top 80 is a fixed review-budget experiment, not a production probability threshold. Precision improves to about 4.12 times test prevalence, at the cost of missing 104 simulated fraud cases. A real system would choose alert capacity and cost trade-offs with risk teams, then validate on future/representative data. The recorded results are in `artifacts/review_capacity.json`.

## Real local-model evaluation

Four fixed held-out cases were evaluated twice with actual local llama.cpp inference. Qwen2.5-0.5B called all three tools but failed the JSON output contract in all four cases. With Qwen2.5-1.5B and JSON-schema constrained output, all four passed the strict structured contract; 12/12 exact facts matched the evidence. p50 was 14.40 s, p95 19.96 s, with 4,895 input tokens and 729 output tokens and zero external API fees (local compute excluded). The configurations differed in both model and schema constraint, so this is not an isolated ablation.

Manual review identified inaccurate generated narratives despite correct structured fields. We therefore discard model-generated prose in the dashboard and present bounded, deterministic evidence synthesis with validated fact and citation fields. This finding matters more than claiming a perfect score on four cases. See [full pilot report](docs/LIVE_LLM_REPORT.md) and the raw JSON logs for reproducibility.

## Run locally (Windows, Python 3.12 recommended)

1. Extract this repository into a folder and open PowerShell **in that folder**.
2. Run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m finguard.model
.\.venv\Scripts\python.exe -m finguard.evaluate
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m uvicorn finguard.api:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** in your browser. API documentation: **http://127.0.0.1:8000/docs**. Do not expose this unauthenticated demo publicly. Press Ctrl+C to stop. Linux/macOS: use `python3.12 -m venv .venv`, then replace each `.\.venv\Scripts\python.exe` with `./.venv/bin/python`. The supplied requirements pin the tested package versions. Wheel availability can vary by platform.

### Demo walkthrough

1. Open Investigations. The default example is a constructed shared-device transaction; it is not a held-out dataset example.
2. Search or filter the case explorer and select a held-out case to run it. Expand **Edit or simulate transaction** to change the fields and run a custom case.
3. Review the model score, threshold and observed signals. Select a graph node, expand policy evidence, inspect stage timings or export a JSON investigation.
4. Open Model performance to compare holdout metrics and the confusion matrix by model, and toggle the review capacity experiment. The displayed precision is low; this is important for financial-risk applications.
5. Open the API documentation to test validated JSON requests.

### Optional live LLM integration

Offline mode works without keys and does **not** run an LLM. For a trusted OpenAI-compatible chat-completions endpoint whose model supports function calling and JSON schema structured outputs, set the following environment variables in PowerShell, then restart Uvicorn:

```powershell
$env:FINGUARD_LLM_URL="http://localhost:11434/v1"
$env:FINGUARD_LLM_MODEL="YOUR_TOOL_CALLING_MODEL"
$env:FINGUARD_LLM_KEY="local"
```

The URL above is an example for a separately running local compatible service, not a bundled model. Select a supported model you have installed; for a remote provider use its own base URL and securely set the key as an environment variable. Never commit secrets. Only synthetic data is intended for this demo; the optional mode sends risk, graph and policy evidence to the configured endpoint. The real local-model pilot is documented below. The mocked HTTP contract tests verify tool call handling, invalid tool rejection, citation validation, structured evidence facts and action-language rejection. No commercial endpoint is required for the local pilot. The runtime falls back to offline evidence if the endpoint fails, returns invalid output or exceeds the tool loop budget. The dashboard always displays a deterministic review note, not unverified LLM prose. After the three evidence tools run, the final turn requests JSON-schema output and checks exact risk score, review flag, shared-account count and citation membership. The simple output guard is not a comprehensive safety or factuality detector.

To return to offline mode:
```powershell
Remove-Item Env:FINGUARD_LLM_URL -ErrorAction SilentlyContinue
Remove-Item Env:FINGUARD_LLM_MODEL -ErrorAction SilentlyContinue
Remove-Item Env:FINGUARD_LLM_KEY -ErrorAction SilentlyContinue
```

## Reproduce and inspect

- `python -m finguard.model` recreates the dataset, SQLite history, model and model metrics.
- `python -m finguard.evaluate` records retrieval test cases, case completeness and latency to `artifacts/evaluation.json`.
- `python -m unittest discover -v` checks training feature exclusions, history cutoff, retrieval, workflow, HTTP validation, fallback and mock LLM contract.
- `artifacts/model_metrics.json`: full comparison, thresholds and confusion matrices.
- `artifacts/evaluation.json`: benchmark queries, expected/retrieved policy IDs, ranks and offline timing.
- `python -m finguard.evaluate_live --cases 4 --local`: runs a real locally hosted model when configured; see [instructions](docs/LIVE_LLM_REPORT.md).
- `artifacts/live_llm_pilot.json` and `artifacts/live_llm_evaluation.json`: recorded actual inference outputs, exact-match facts, token totals, failure modes and timing.
- `artifacts/test_log.txt`: recorded 12-test run.
- `artifacts/browser_test_log.txt`: recorded desktop/mobile smoke run (browser supplied separately).
- `scripts/smoke_browser.py`: optional Playwright smoke check; install Playwright and its Chromium browser first.
- Generated database and serialized model are intentionally excluded from the publication-ready archive and ignored by Git. Rebuild them from source locally instead of trusting externally modified joblib files.

## Repository structure

```text
finguard/       data generation, ML, LangGraph workflow, graph and retrieval, API, LLM adapter
web/            responsive HTML/CSS/JS dashboard (no frontend build step)
tests/          unit, API and mocked LLM contract tests
artifacts/      measured JSON results and test logs (model and database generated locally)
docs/           interview notes and design choices
requirements.txt
Dockerfile
```

## Limitations & next steps

- Synthetic labels and hand-written fictional policies cannot represent real payments or legal/regulatory requirements.
- High false-positive rate; consider review-budget thresholds, precision at K, calibration, temporal drift, out-of-distribution tests and cost-sensitive business evaluation.
- No unstructured real-world corpus or learned embeddings; benchmark semantic retrieval on harder paraphrases and distractors.
- Expand the live model pilot to a larger, independent case set, adversarial prompt injection tests, human factuality grading, multiple model comparisons and provider cost benchmarks if authorized.
- Prototype has no auth, production audit store or real-time streaming. Runs locally and produces advisory evidence only.
- This was AI-assisted scaffolding. Run, inspect, modify and understand it before presenting it as your own contribution. No affiliation with PayPal.

## Repository and provenance

This repository contains the independent FinGuard AI research prototype, prepared with AI assistance. All included transaction data and policy examples are synthetic; generated SQLite databases, serialized model binaries, downloaded LLM weights and credentials are excluded. The reproducible source and recorded evaluation artifacts are included above.

No license has been selected. The package dependencies and optional external models retain their respective licenses. Review [publication checklist](docs/PUBLICATION_CHECKLIST.md) for reproduction and provenance checks. The GitHub Actions configuration runs offline tests; see the Actions tab for actual run status.
