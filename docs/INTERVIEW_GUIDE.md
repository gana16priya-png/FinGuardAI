# Interview preparation — FinGuard AI
Use this to understand the prototype before claiming it on your resume. Describe your actual changes and tests, and disclose AI assistance if asked.

## 45-second explanation
FinGuard is a research workbench that evaluates synthetic transactions using a conventional ML classifier, a historical entity graph, and retrieval of fictional review policies. LangGraph runs bounded specialist stages to produce evidence for a human reviewer. An optional OpenAI-compatible adapter supports read-only function calling; a four-case live local-model pilot measured contract adherence and exact evidence correctness; prose errors led us to present deterministic notes. I can compare two classifiers and an ablation on a chronological held-out set, inspect false positives, and run retrieval and workflow benchmarks.

## Questions to be able to answer
1. **Why average precision/PR-AUC?** Fraud is imbalanced; ROC-AUC can appear strong while precision is poor. Average precision compares ranking quality against the positive prevalence. The no-skill baseline is approximately 0.082, selected model 0.260.
2. **Why low precision?** The F2 criterion favors recall, so threshold 0.06 flags many legitimate records. The prototype is not suitable for automated decisions. A review-budget or cost-sensitive threshold would be more useful.
3. **Data leakage?** Training, validation, test are chronological; threshold and selected model come from validation, not test. Graph sees only training history. No fraud label, transaction ID or timestamp is used as a feature. Synthetic data does not establish real temporal generalization.
4. **Why LangGraph?** Each specialist stage reads/writes typed state. A fixed bounded workflow is reproducible and debuggable; it is not autonomous multi-agent planning. Optional LLM function calls are capped and allowlisted.
5. **Why FAISS?** Normalized TF-IDF vectors permit exact inner-product similarity search. The corpus is tiny so this is educational, not a performance necessity.
6. **Graph retrieval vs GraphRAG?** NetworkX records customer-device and customer-merchant edges. Shared-device context enriches policy queries; this is graph-enhanced RAG-style retrieval, not a trained graph ML model or full GraphRAG.
7. **Responsible AI?** No real PII, no payment tools, strict input types and ranges, tool allowlisting, finite loop, citations must refer to returned documents, failure fallback, clear human review warning. Citation validation cannot guarantee truth or safety.
8. **What did you evaluate?** Model ranking, threshold precision/recall, ablation, retrieval hit@3/MRR, workflow completion, citation membership, offline latency and API/tool contracts.
9. **What is not evaluated?** Live local LLM generation, exact evidence-field match and latency were measured in a four-case pilot; broad factuality, fairness, cloud provider cost/latency and external deployment were not evaluated. Query set is curated and tiny.
10. **What would you build next?** A harder retrieval dataset, semantic embeddings, precision-at-review-budget analysis, live LLM adversarial tests and deployment observability.

## Suggested hands-on changes to make this your own
- Add a precision-recall curve and threshold slider evaluated only on validation, then examine the test set once.
- Add 20 original policy paraphrases and distractors, measure retrieval before and after a TF-IDF or embedding change.
- Implement a new risk feature with defensible historical provenance; compare ablations.
- Reproduce the live adapter test with the documented local model; expand to a harder independent 50-case set, report quality, p95 latency, token consumption and errors. Explain why passing structural checks does not imply factual prose.
- Create a short recorded demo, explain the limitations honestly, and document what you personally implemented.

## What did the real LLM pilot teach you?
The 0.5B model called all three tools but did not return valid JSON. The larger model plus a schema constraint passed four structured cases (12 exact facts), but natural-language output contained unsupported or contradictory claims. The app therefore shows deterministic summaries, while only validated model-derived facts and policy IDs are admitted. The local pilot p95 was 19.96 seconds, compared with about 7 ms offline. External API fees were $0, not total compute cost. The four-case sample is a pilot, not a general model-quality benchmark.

## What if fraud investigators can review only 5% of transactions?
The validation-selected F2 rule flags 924/1600 (57.75%), with 116 true positives and 808 false positives. That review load would be too large under a tight operational budget. Rank the held-out predictions and review the highest-risk 80 instead: 27 true positives, 53 false positives, 20.61% recall and 33.75% precision. This is a batch capacity evaluation, not a real-world deployment threshold. Reproduce with `python -m finguard.evaluate_capacity`.
