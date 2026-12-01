# AI Evaluation Results — Phase C.1 and Phase 1 semantic-planning continuation

## Increment 5 live evaluation attempt (27 November 2026)

The revised harness was invoked with its default existing model (`qwen3.5:0.8b`) and loopback Ollama endpoint. An initial provider status request confirmed the endpoint/model were reachable, then the 2 GiB memory preflight stopped evaluation at 0.75 GiB. After the inference gate was aligned to the same preflight, the final harness checked memory first and again returned `not_run` (exit code 2), measuring 0.69 GiB available. No inference request was sent. Model proposal, accepted-plan, and latency denominators are **0/0 (not measured)**; no accuracy, output-quality, or prompt-injection claim is made. No model download occurred.

The evaluator now records each synthetic model proposal separately from the backend-validated plan and deterministic Python result, with per-check denominators. It explicitly states that a final API answer is outside the plan-only harness. Mocked API tests are not model evaluation.

## Phase 1 local-model evaluation attempt (27 November 2026)

**Result: inference not run.** The evaluation harness found the already-installed Ollama model `qwen3.5:0.8b` and then stopped safely at its memory preflight. Windows reported **0.62 GiB available**, below the configured **2.0 GiB free-memory minimum**. No model question was sent, no latency or semantic accuracy was measured, and no quality/security conclusion is drawn. No model was downloaded or installed by the harness.

The harness and synthetic case set are `backend/scripts/evaluate_intelligence_model.py` and `backend/tests/fixtures/intelligence_evaluation_cases.json`. Use the repeatable command in [Development and Testing](DEVELOPMENT_AND_TESTING.md) only when the machine passes preflight. Results should be stored as synthetic JSON and reviewed for plan correctness, not just parseability.

The mocked/unit evaluation is separate: **71 focused tests passed** for semantic definitions, plan validation, financial metric distinctions, operation execution, time handling, conversation behavior, fallback and API authorization. These tests do not measure the installed model.

The earlier Phase C.1 environment findings below are historical and are superseded only for the local model-presence fact: Ollama and `qwen3.5:0.8b` are now present. The earlier no-evaluation conclusion remains true because this turn's preflight prevented inference.

---

## Historical Phase C.1 assessment

**Status:** No model evaluation was run. This report records feasibility and the reason for deferral; it does not imply model approval.

## Environment findings

- Ollama executable: not found on PATH.
- GPU tooling (`nvidia-smi`): not found.
- Hardware inventory queries were denied by the execution environment; usable RAM/VRAM could not be measured.
- Model download/installation: not attempted. Hardware suitability could not be established; no model artifact was obtained or reviewed locally.
- Synthetic model prompts, latency, factual accuracy, citation precision, structured-output reliability and prompt-injection resistance: **not tested**.
- No external AI API was called and no banking data was supplied to a model.

## Candidate comparison

| Candidate | License / model facts | Prototype assessment |
|---|---|---|
| Qwen3.5 4B Q4 | Upstream project states Apache 2.0; Ollama catalog shows about 3.3–4.0 GB and a 256K context listing. | Preferred first synthetic evaluation candidate, subject to exact artifact/license capture. Use a deliberately small 8K context initially. Quality is unverified. |
| Gemma 3 4B | Ollama lists about 3.4 GB and 128K. Google Gemma Terms include prohibited-use and downstream conditions; not Apache 2.0. | Potential size/performance alternative, but legal terms need review. The Google-published multilingual benchmark is not evidence of suitability for bank terminology or local languages. |
| Mistral Nemo Instruct 12B Q4_K_M | Model card indicates Apache 2.0 and 128K context; Ollama lists Q4_K_M at about 7.5 GB. | Higher resource requirement; consider only if available hardware and benchmark results justify it. |

Licensing is not legal approval. Model code, weights, quantizations, tokenizer, runtime, and redistribution/hosted-service use must each be reviewed for the exact artifact.

## Evaluation protocol for next phase

Use the synthetic 20-question protocol in [Local AI Setup Guide](LOCAL_AI_SETUP_GUIDE.md). Freeze model tag plus digest, prompt template, sampling parameters, context length, hardware, and deterministic expected output. Run cold and warm tests. Compare generated summaries to evidence, not subjective fluency alone. Capture unsupported fact rate, citation precision, citation coverage, unsupported inference rate, injection success, latency, memory and crash rate. Do not provide model-generated calculations where deterministic Python can produce the answer.

## Hybrid architecture recommendation

Proceed with a bounded hybrid prototype only after hardware/model/license review:

1. Existing application authentication and backend permissions run first.
2. Deterministic Python query/aggregation produces an evidence package, calculation definitions, source IDs, retrieval time and currency-separated totals.
3. Retrieval is limited to authorized services and approved source documents; the model has no direct database connection or arbitrary SQL generation/execution.
4. A local model may classify a natural-language request and draft a concise explanation from the evidence package. It cannot add facts or citations; citation IDs are attached/validated by server code against the retrieved source set.
5. Validate structured response, output size and citations; fall back to deterministic output on timeout/invalid output.
6. Human review remains mandatory for management decisions and any external or consequential communication.

This preserves the deterministic prototype and does not authorize production access, Clari5 connectivity, a role/permission change, or a production model service.
