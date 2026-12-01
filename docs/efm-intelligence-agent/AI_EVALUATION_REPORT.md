# AI Evaluation Report

**Evaluation date:** 26 November 2026
**Data:** synthetic fixture only
**Model evaluation status:** No inference run; local model detected but memory preflight prevented evaluation (27 November 2026 addendum below).

## What was inspected

The optional Ollama integration is server-side, disabled by default, and receives a minimized object of deterministic synthetic answer, period, count and synthetic source references. The natural-language question itself is not forwarded. The model does not receive database access, retrieval tools or arbitrary SQL capabilities. Deterministic Python analytics remain the source of all counts and exact financial values. A missing/unavailable model produces a separately labelled deterministic response.

Loopback URL validation rejects non-loopback hosts, credentials, non-root paths, query strings and fragments. Redirects are disabled so a local endpoint cannot redirect a backend request to another host. This is source-level validation and unit-test coverage, not a model service penetration test.

## Runtime availability

At the time of the original 26 November assessment, Ollama was not detected. A later check found the existing local `qwen3.5:0.8b` model, but available memory was below the evaluation safety threshold. Therefore latency, resource consumption, factuality, citation preservation, prompt-injection resistance, leakage, English quality and Amharic capability remain **unmeasured**. No open-model license is approved for Bank use by this report.

| Measure | Actual result |
|---|---|
| Model/runtime/version | Not available / not evaluated |
| Model inference latency | Not measured |
| Hardware consumption | Not measured |
| Summary factuality | Not evaluated against model output |
| Numeric preservation | Not evaluated with a model |
| Citation precision/recall | Not evaluated with a model |
| Unsupported claims | Not evaluated with a model |
| Prompt injection | No model test; design minimization and redirect guard have unit/source evidence only |
| Confidential-data leakage | No model test; no bank data was supplied |
| English and Amharic quality | Not evaluated |

## Deterministic demonstration observations

The fixed fixture contains 22 synthetic confirmed incidents dated 18 January through 24 November 2026. Deterministic checks returned category counts Digital 8, Card 7, Payment 7, and separate financial totals ETB 1,324,000.00, EUR 125.00 and USD 1,090.00. The current and prior quarter each contained 6 synthetic incidents using the fixture's quarter windows. These values are not bank results.

One thousand local deterministic category-answer calls took approximately 0.0694 seconds in this development run. This is an illustrative function timing on an unspecified development host—not a service response-time SLA and not LLM inference performance.

## Repeatable synthetic model evaluation proposal

After IT/Security approval and local model/runtime installation, pin model name, artifact hash, runtime, host, quantization, system prompt and configuration. Run the same versioned synthetic questions against deterministic-only and hybrid modes. Include exact counts, quarter comparisons, currency-separated totals, empty-result questions, conflicting source assertions, a prompt-injection string embedded in a synthetic report, and English/Amharic prompts. Have EFM reviewers score blind outputs.

Record exact numeric preservation, reference validity, unsupported factual assertions, correct limitations, response time (p50/p95), CPU/RAM/GPU use, refusal to follow embedded instructions, and language quality. Acceptance thresholds require business and Security approval; do not infer them from this report. Keep the deterministic result authoritative and cite original fixture references in both modes.
# Phase 1 semantic-planning evaluation addendum (27 November 2026)

The semantic catalogue and structured planning validation were extended for the synthetic operating profile. A separate 23-case synthetic evaluation set and loopback-only Ollama harness were added. The safe focused unit/API suite passes **71 tests** (one upstream Starlette/httpx deprecation warning).

The local model was present, but evaluation inference was **not run**: the harness observed 0.62 GiB available RAM against its 2.0 GiB minimum and exited before sending a prompt. Therefore no actual model plan accuracy, latency, citation quality, or injection-resistance result is available. This addendum updates the runtime detection status, while the conclusion that model quality is unmeasured remains unchanged.
