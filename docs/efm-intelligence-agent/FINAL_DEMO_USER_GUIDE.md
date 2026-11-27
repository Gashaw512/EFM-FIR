# EFM Intelligence Management Demonstration Guide

Use the local-only setup in [Final Demo Setup Guide](FINAL_DEMO_SETUP_GUIDE.md). Sign in at `http://127.0.0.1:5173/login` with `demo.supervisor` for the principal walkthrough. To demonstrate checker separation, use a second browser profile for `demo.manager`.

The Assistant keeps a short-lived conversation in the current browser session so supported follow-up questions can use recent context. Select **New conversation** to clear it. Context is process-local, user-scoped and expires after 30 minutes without activity; it is not restored after refresh or backend restart. Follow-up interpretation requires the local model. When AI is unavailable, restate the question fully.

## 15-minute walkthrough

1. **Minutes 1–2 — Workspace:** Point out the synthetic environment banner and local model status. Explain EFM-FIR holds confirmed incident records; the imported synthetic monitoring report remains monitoring information and is not reclassified as fraud.
2. **Minutes 3–5 — Ask a question:** Ask “Which fraud categories have the highest occurrence?” With AI preflight ready, the local model interprets the request and writes an explanation. The backend validates a fixed query plan and calculates exact counts in Python. Review verified counts and synthetic incident references separately from the AI explanation. If status shows deterministic fallback, do not call the wording AI-generated.
3. **Minutes 6–8 — Historical patterns:** Ask “Compare the first quarter with the second quarter for digital channel fraud.” Actual quarter boundaries should be read from the question/result. The Qwen model must return two date intervals and the approved category; Python calculates both. The model does not choose or invent results. If it fails to return a valid plan, the result states deterministic fallback.
4. **Minutes 9–10 — Financial summary:** Select Financial exposure in Management reports. Currency totals are rendered exactly as returned by Python and remain separate. Explain no currency conversion is applied.
5. **Minutes 11–12 — Coordination:** Create a request against a `SYN-EFM-*` incident, submit and respond. Sign in as the manager in the second browser to review or request clarification. The request creator cannot review, return or close their own request. This state is in-memory and demonstration-only.
6. **Minutes 13–14 — Reports:** Generate an executive or coordination report, inspect source/date window and export Excel. Coordination request status is separate from incident status.
7. **Minute 15 — Value and next steps:** Show the KPI framework. Targets are proposed, not measured outcomes. Explain that durable coordination, approved access scope and model evaluation remain gates before a bank pilot.

## Useful questions

- “How many confirmed fraud incidents were registered during the last six months?”
- “Which regions have the highest incident concentration?”
- “What are the most common confirmed fraud schemes?”
- “Compare the current quarter with the previous quarter.”
- “Compare the first quarter with the second quarter for digital channel fraud.”
- “Which departments have the most outstanding coordination requests?”
- “Generate an executive summary of the available incident data.”

The valid analytical dimensions and date values are constrained to the synthetic fixture. User prompts cannot change this allow-list. A rejected plan falls back visibly to deterministic interpretation.

## Expected known synthetic figures

For the full static incident fixture: 22 synthetic confirmed incidents; category counts Digital channel fraud 8, Card fraud 7, Payment fraud 7; financial loss totals ETB 1,324,000.00, EUR 125.00, USD 1,090.00. The full fixture spans 18 January through 24 November 2026. Quarter answers depend on the interval actually parsed and shown. These are code-defined demo values, not Bank results.

The report-import sample has three synthetic monitoring rows: ETB 485,000.00 + ETB 73,000.00 and USD 840.00; currency totals stay separate. Monitoring amounts are not confirmed loss.

## If the model is unavailable

Run `.\check-demo.ps1`. It reports Ollama install, API, exact model, and loopback listener checks. Either run the explicitly documented local Ollama installation/model pull, then `.\setup-demo.ps1 -EnableAI`, or leave AI disabled and label the assistant as deterministic. Do not improvise that deterministic mode is an AI answer.
