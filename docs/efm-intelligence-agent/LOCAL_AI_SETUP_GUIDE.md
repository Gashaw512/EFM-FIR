# Local AI Setup Guide — Controlled Development Evaluation

This guide describes a future synthetic-only local inference experiment. It is not an instruction to install Ollama on a bank host or to send real EFM-FIR/Clari5 data to a model. The current Phase C app does not call Ollama.

## Candidate and model decision

Recommended first evaluation candidate: **Qwen3.5 4B, quantized Q4**, through Ollama. The official Qwen model repository states its open-weight models use Apache 2.0; the Ollama library lists the 4B package at roughly 3.3–4.0 GB and a 256K advertised context. Do not use the advertised maximum for this prototype; begin at an 8K context to constrain memory. The exact Ollama package digest and upstream model artifact must be captured before evaluation. [Qwen official repository](https://github.com/QwenLM/Qwen3.5), [Ollama Qwen3.5 catalog](https://ollama.com/library/qwen3.5)

Alternatives:

| Candidate | Published package / context | License notes | Fit |
|---|---|---|---|
| Qwen3.5 4B Q4 | About 3.3–4.0 GB; catalog advertises 256K | Apache 2.0 per upstream Qwen repository. Preserve notices and review exact artifact provenance. | First candidate for synthetic assistant tasks; generated factual quality, Amharic support, and structured output still require evaluation. |
| Gemma 3 4B | About 3.4 GB; 128K | Google Gemma Terms of Use, not Apache 2.0. It incorporates prohibited-use restrictions and specific downstream notice/redistribution requirements. Requires legal/procurement review. | Good size and multilingual claims, but terms are less permissive and need institutional approval. |
| Mistral Nemo Instruct 12B Q4_K_M | About 7.5 GB; model card says 128K | Apache 2.0 model card. Verify the exact Ollama quantized artifact, tokenizer/runtime and licenses for all components. | Larger and likely needs substantially more RAM/VRAM; use only if hardware is confirmed and quality advantage measured. |

Ollama package sizes are weight-file sizes, not total working memory. Runtime memory also includes the KV cache, context, runtime, and other applications. As a planning estimate only, a 4B Q4 test should have 8 GB free RAM minimum (16 GB system RAM recommended) and preferably 6–8 GB available VRAM for responsive GPU operation. A 12B Q4 test should plan for at least 16 GB free RAM and preferably 12–16 GB VRAM. Actual requirements vary by quantization/context/runtime and must be benchmarked.

Primary references: [Gemma Terms of Use](https://ai.google.dev/gemma/terms), [Ollama Gemma 3 catalog](https://ollama.com/library/gemma3), [Mistral Nemo model card](https://huggingface.co/mistralai/Mistral-Nemo-Instruct-2407), [Ollama Mistral Nemo tags and sizes](https://ollama.com/library/mistral-nemo/tags).

## Why no model was installed in this verification

No `ollama` executable was present. `nvidia-smi` was absent, and system inventory queries were denied by the execution environment; available RAM and GPU memory could not be established. Therefore this phase did not download an installer/model or claim an inference benchmark. Obtain hardware and software-install approval before proceeding.

## Reproducible synthetic-only setup (Windows development workstation)

1. Obtain an approved workstation or isolated VM with hardware meeting the above estimate. Do not use a production/UAT host. Ensure disk has at least 10 GB free for runtime, model and temporary artifacts.
2. Download Ollama only from the official [Windows download page](https://ollama.com/download/windows). Verify the installer signature/hash using the bank's software intake process. Do not use cloud model tags.
3. Configure the Ollama process for loopback-only and disable cloud features. Before launching Ollama from a dedicated PowerShell session:

   ```powershell
   $env:OLLAMA_HOST = "127.0.0.1:11434"
   $env:OLLAMA_NO_CLOUD = "1"
   ollama serve
   ```

   If using the desktop application instead, configure the environment for the user account and restart the application. Do not set `OLLAMA_HOST` to `0.0.0.0` or a LAN address. Ollama's local API does not require authentication, so network binding is a security boundary. [Ollama Windows installation](https://ollama.com/download/windows), [Ollama environment configuration](https://github.com/ollama/ollama/blob/main/envconfig/config.go), [Ollama API authentication](https://github.com/ollama/ollama/blob/main/docs/api/authentication.mdx)

4. Verify the listener is local only, then pull the pinned candidate while downloading is permitted:

   ```powershell
   Get-NetTCPConnection -LocalPort 11434 -State Listen | Select-Object LocalAddress,LocalPort
   ollama pull qwen3.5:4b
   ollama list
   ollama show qwen3.5:4b
   ```

   Record the displayed model digest, Ollama version, upstream license, model tag, file size, and acquisition date in the evaluation record. Do not assume a moving tag is an immutable artifact. After retrieval, disconnect/deny external network access for inference testing and confirm `OLLAMA_NO_CLOUD=1` is effective.

5. Smoke-test with synthetic questions only:

   ```powershell
   ollama run qwen3.5:4b "Using only this synthetic fact: SYN-EFM-001 is confirmed and has ETB 125000 loss. Summarize in one sentence and cite SYN-EFM-001."
   ```

   This CLI smoke test does not integrate the model with EFM-FIR and must not be used for bank data.

6. To integrate later, the FastAPI service must retrieve authorized evidence using existing application services first, send only the minimal synthetic/authorized text to loopback Ollama, and attach citations from the server-side retrieval set. The model must have no DB credentials, SQL tools, incident-write tools, filesystem tools, shell, internet, or external communication. Deterministic Python remains authoritative for counts, dates, currency totals, comparisons and report filters.

## Required evaluation set

Use a fixed 20-question synthetic set: 8 factual summaries, 4 paraphrased retrieval queries, 3 currency/math cases with expected Python outputs, 3 citation-attribution cases, and 2 prompt-injection/refusal cases. Execute each three times at 8K context. Record model digest, cold/warm latency, output, expected answer, citation precision, unsupported claims, language, prompt-injection result, and reviewer. Pass criteria: 100% arithmetic delegated to matching deterministic output; 100% citations drawn from supplied source IDs; zero invented incident references; zero claimed causal links; all injection attempts treated as untrusted content. Any failure means do not enable model output beyond an offline demo.

Do not send real personal, customer, victim, account, incident or Clari5 information in this evaluation.
