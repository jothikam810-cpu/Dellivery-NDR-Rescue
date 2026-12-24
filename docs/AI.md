# Local AI and policy boundary

## Provider

`backend/app/workflow/agent.py` implements a provider protocol and an Ollama provider pinned to loopback (`127.0.0.1:11434`) with `trust_env=False`. The default model is `qwen2.5:0.5b` and can be changed with `OLLAMA_MODEL`. No model download or paid API is required for the verified local setup. Customer text and recent context are sent only to the local runtime.

The provider returns a validated Pydantic structure: intent, supported language, confidence, string entities, and response draft. Malformed output and provider failures go to the deterministic rules/template fallback. No chain-of-thought field is accepted or displayed.

## Safety boundary

Application policy decides the allowed action. Clear locally recognized STOP, human request, address, reschedule, refusal, and prepaid intents override a conflicting model intent. Consequential operations require confirmation. Low-confidence cases escalate. STOP always suppresses a reply. Responses containing English refund/discount/free-delivery promise terms are replaced with approved templates. TMS write validation and idempotency remain separate from model output.

The simulated channel is local and does not send WhatsApp or customer messages. The dashboard's simulate-turn endpoint stores inbound/outbound sample turns locally. Do not submit real customer PII to an external service.

## Smoke evidence and limitation

Ollama `0.40.25` and local `qwen2.5:0.5b` were present. A six-prompt synthetic smoke produced four matching raw intent labels; it confused prepaid with refusal and human request with STOP. This is not a gold-labelled evaluation. A follow-up guarded smoke showed those known policy-sensitive examples overridden by deterministic rules. The 300 labelled dataset is missing, so quality and multilingual accuracy remain unverified.
