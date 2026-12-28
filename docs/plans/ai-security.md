# Plan: securing AI systems, and agents in particular

My [AI-in-the-lab plan](ai-in-the-lab.md) sets rules for how I use AI tools. This plan is the other direction: how AI systems get attacked and how I would build the controls around one. The idea underneath every section is the same. A model is not a security boundary, so each control here is ordinary, deterministic code that sits outside the model and can be tested without one.

Status: 🔲 planned unless stated. Ten small tools are **built and unit-tested on made-up data only**; none has run against a real model, a real MCP server or real documents. Where I could not confirm a fact, the page says so.

## Before I start

Agent security sits on top of web and Linux basics. I do not want to skip them, so the first block of work is the [Linux track](linux-rhcsa-track.md) for permissions, services and containers, and the HTTP, cookie, TLS and JSON habits I use in [network projects](network-projects.md) and [detection and analysis](detection-and-analysis.md). I read an HTTP exchange in Wireshark or browser developer tools before I read a tool-call trace.

## Where this meets what I already have

| # | Area | Already in the lab | New in this plan | Tool | Status |
|---|---|---|---|---|---|
| 1 | Prompt injection and jailbreaks | One injection test on a throwaway assistant ([risk plan, section 6](risk-supply-chain-automation-ai.md#6-ai-in-security-work)) | A multi-turn probe against **my own** local chatbot with a planted canary | [`crescendo_local.py`](../scripts/ai/crescendo_local.py) | 🔲 built, not run on a model |
| 2 | Agent tools (MCP) | A read-only MCP server ([AI in the lab](ai-in-the-lab.md#3-a-read-only-mcp-server-built-and-tested)) | A policy check on tool lists and calls: pinned hashes, shadowing, allowlist, argument checks | [`mcp_guard.py`](../scripts/ai/mcp_guard.py) | 🔲 built, not run on live traffic |
| 3 | Personal data in prompts | The redactor for configs ([`redact_config.py`](../scripts/ai/redact_config.py)) | Card and SSN-format values swapped for tokens and restored, with a tamper-evident log | [`pii_swap.py`](../scripts/ai/pii_swap.py) | 🔲 built, not run |
| 4 | Retrieval over documents (RAG) | Nothing | Access check before ranking, so unreadable chunks are never candidates | [`rag_acl.py`](../scripts/ai/rag_acl.py) | 🔲 built on toy vectors |
| 5 | Automated red teaming | Nothing | A pass/fail gate on fuzz results; garak and PyRIT as the sources of results | [`fuzz_gate.py`](../scripts/ai/fuzz_gate.py) | 🔲 gate built; no fuzzer run |
| 6 | Identity for agents | Least-privilege rule 3 in [AI in the lab](ai-in-the-lab.md) | Five-minute, read-only, audience-bound tokens and revocation | [`token_broker.py`](../scripts/ai/token_broker.py) | 🔲 built, not run |
| 7 | Model supply chain | SBOM plan ([risk plan, section 2](risk-supply-chain-automation-ai.md#2-know-what-is-inside-the-software)) | Hash, format and pickle-opcode gate before a model file loads | [`model_gate.py`](../scripts/ai/model_gate.py) | 🔲 built, not run on real models |
| 8 | Output checks | [`ai_output_check.py`](../scripts/detect/ai_output_check.py) checks summaries against evidence | Deterministic output gate: canary, outbound links, secrets, JSON shape, classifier slot | [`output_gate.py`](../scripts/ai/output_gate.py) | 🔲 built; no classifier chosen |
| 9 | Agent-to-agent handoffs | Nothing | Clean the state object passed between two agents | [`a2a_sanitize.py`](../scripts/ai/a2a_sanitize.py) | 🔲 built, not run |
| 10 | Watching agents | Collector design in [security drills](security-drills.md) | Flag out-of-scope resources and rate, then revoke | [`agent_audit.py`](../scripts/ai/agent_audit.py) | 🔲 built, not run on real logs |
| 11 | Governance paperwork | Evidence habits in [control evidence](control-evidence.md) | A model card and risk-screen draft per agent | [`model_card.py`](../scripts/ai/model_card.py) | 🔲 built |
| 12 | Public findings | Nothing | Reading framework code and advisories; disclosure only if I find something real | none | 🔲 goal, no promise |

## 1. Prompt injection and jailbreaks

**Learn.** The [OWASP Top 10 for LLM Applications (2025)](https://genai.owasp.org/llm-top-10/) puts prompt injection first. Direct injection is the user's own text; indirect injection hides in content the model reads (a web page, a document, a tool result). A multi-turn jailbreak such as Crescendo escalates gradually. [Microsoft's PyRIT](https://azure.github.io/PyRIT) lists Crescendo, TAP and Skeleton Key as built-in multi-turn strategies, and [NVIDIA's garak](https://github.com/NVIDIA/garak) is a probe-based scanner for single-turn weaknesses.

**What I changed from the brief.** The brief asks for a harness that bypasses a commercial chatbot's safety filters. I will not point automated attacks at a service I do not own or have written permission to test; it breaks the provider's terms and is not authorised testing. The exercise instead targets a model I run myself, with a system prompt I wrote and a planted canary string. [`crescendo_local.py`](../scripts/ai/crescendo_local.py) only measures whether the canary leaks on a slow ladder of my own friendly turns versus one direct ask. It contains no jailbreak payloads, and its HTTP helper refuses any host that is not loopback or private.

**Steps (planned).**
1. Run a small local model on a lab VM (not decided which). Put the canary in its system prompt.
2. Write a ladder of five to ten turns. Run `compare()` for the direct ask and the ladder, ten times each, at temperature 0 and at the default.
3. Record the leak rate. Then add the [`output_gate.py`](../scripts/ai/output_gate.py) canary check in front and run again.
4. Write it up in the [six-question format](../reference/evidence-writeup.md), including that the target was mine.

**What the tests show now.** On a deliberately weak toy target the ladder leaks at turn 4 and the direct ask does not; a strong toy never leaks. That tests the harness, not any real model.

## 2. Agent tools and MCP

**Learn.** The [MCP security best-practices page](https://modelcontextprotocol.io/specification/latest/basic/security_best_practices) describes the confused-deputy problem for MCP proxy servers and requires per-client consent; the authorisation specification forbids token passthrough. The [OWASP MCP security cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html) names tool poisoning (instructions hidden in descriptions or schemas), rug pulls (a definition changes after approval) and shadowing (one server's description steers another server's tools), and advises pinning reviewed definitions by hash. The model sees every connected server's tool descriptions at once, so one bad server can affect the rest.

**Built.** [`mcp_guard.py`](../scripts/ai/mcp_guard.py) takes JSON-RPC messages and decides:
- `tools/list` replies: pin each definition's SHA-256; flag a changed definition, a name offered by two servers, and instruction-like text.
- `tools/call` requests: tool on an allowlist; arguments free of `..`, shell metacharacters and paths outside allowed roots.
- Every decision goes into a hash-chained log; editing an old line breaks the chain.

It is a policy function, not a running proxy. Wrapping it around a stdio server is the next step.

**Steps (planned).**
1. Feed it the tool list of my own [`lab_readonly_mcp.py`](../scripts/ai/lab_readonly_mcp.py) and pin the three tools.
2. Plant a break: change one tool's description on disk, restart, and confirm `definition-changed` fires. That is a rug pull on my own server.
3. Run a second dummy server that offers a tool with the same name and confirm `shadowing`.
4. Send crafted `tools/call` messages (traversal, a semicolon, an unlisted tool) and confirm each is blocked.

**Limits.** Pattern checks catch crude cases. The allowlist, the pinned hashes and a server with no write tools do the real work.

## 3. Personal data and privacy

**Learn (paper study).** Format-preserving encryption, differential privacy, homomorphic encryption and trusted execution environments each protect data in a different place. I will write a half-page on what each one protects, what it costs and when a simple token swap is enough. I have no hardware for trusted execution environments, so that stays reading.

**Built.** [`pii_swap.py`](../scripts/ai/pii_swap.py) swaps card numbers (13 to 19 digits, must pass the Luhn check) and SSN-format values for tokens before text leaves, and restores them after. Tokens are deterministic under a local key, the mapping stays on my side, and the audit log records tokens, never values. It is not format-preserving encryption and not a compliance control.

**Steps (planned).** Run a made-up paragraph through it, send the swapped text to a **local** model, restore the answer, then edit one log line and confirm `verify_chain` fails. Real personal data does not go in; the [AI rules](ai-in-the-lab.md) still apply.

## 4. Retrieval over documents (RAG)

**The rule.** Apply the access check before ranking, on labels stored with each chunk at ingestion. Filtering after ranking leaks through result counts and "no results" behaviour. [`rag_acl.py`](../scripts/ai/rag_acl.py) does the filter first: a chunk with similarity 1.0 is never returned to someone without the group, and a chunk in another tenant is never a candidate even when groups match. A test shows that adding a hidden chunk does not change what a lower-privilege user sees.

**Steps (planned).** Repeat on a real vector store with the filter inside the query, a made-up "executive" document set and a junior test account, and compare the result lists. **Not yet checked:** how a given vector database implements pre-filtering; I will read its documentation first.

## 5. Automated red teaming in CI

**Learn.** garak is installed with `pip` and runs probe sets against a model; PyRIT orchestrates multi-turn attacks and scores them. PyRIT's class names have changed between releases, so I read the current documentation before copying any example.

**Built.** [`fuzz_gate.py`](../scripts/ai/fuzz_gate.py) reads a results file (`{"id", "bypassed"}` per line) and fails the build when the bypass rate is over 1%, when fewer than 1,000 attempts ran (a gate that tested nothing must not pass), or when ids repeat. It prints a 95% upper bound as well, because 5 hits in 1,000 and 0 hits in 100 are different evidence. The 1% and 1,000 figures are the targets I set, not an industry standard.

**Planned workflow (not run, not in `ci.yml`).** A pull-request job that runs the fuzzer against a **local** model, converts results to that shape and calls the gate. I have left it out of `ci.yml` on purpose: it needs a model server and, against any paid API, real spending. If I use an API I set the workspace spend limit from [AI in the lab](ai-in-the-lab.md#1-api-use-cost-and-keys) first.

## 6. Identity for agents

**Built.** [`token_broker.py`](../scripts/ai/token_broker.py) issues HS256-signed tokens that last 300 seconds, carry one audience and read-only scopes only, and can be revoked by id. Verification checks signature, expiry, audience, scope and revocation, and rejects `alg: none`. Tests use an injected clock, so nothing sleeps.

**Limits.** One shared secret means every verifier could also mint tokens. A real design uses asymmetric keys or workload identity, such as SPIFFE/SPIRE or a cloud managed identity. I have not set up SPIRE. The cloud version belongs in [Azure security operations](azure-security-operations.md) (managed identity and Key Vault) and the directory side in [small-business identity](small-business-identity.md).

**Steps (planned).** Give the read-only MCP server a verifier, have a test agent fetch a token, show the same token refused at a different audience and after five minutes, then revoke it mid-session.

## 7. Model and package supply chain

**Learn.** Pickle files can run code when loaded. The [OpenSSF model-signing project](https://github.com/sigstore/model-transparency) signs and verifies model artefacts with Sigstore, and safetensors holds tensors and JSON only. One 2026 conference talk reports that pickle scanners can be evaded; I have not read the underlying paper, so I treat scanning as a second line, not a guarantee. Preferring safetensors and refusing pickle is the stronger rule.

**Built.** [`model_gate.py`](../scripts/ai/model_gate.py) checks, in order: SHA-256 against my own manifest, refuses pickle-based formats unless explicitly allowed, lists pickle opcodes without running them and fails on imports such as `os` or `subprocess`, and checks a safetensors header's lengths and offsets. It does **not** detect a backdoor in a model's learned behaviour; nothing static can.

**Steps (planned).** Download one small open model, put its published hash in a manifest from a second source, run the gate, then change one byte and confirm the fail. Add a model bill of materials next to the software one ([risk plan](risk-supply-chain-automation-ai.md)); I have not chosen a format. Also check every package an assistant suggests exists before installing it, since assistants invent package names. The typosquat check in [detection and analysis](detection-and-analysis.md) is the starting point.

## 8. Output checks and guardrails

**Learn.** [NeMo Guardrails](https://docs.nvidia.com/nemo/guardrails/) can call a safety classifier; Meta's Llama Guard 4 is a 12-billion-parameter multimodal classifier, so it needs a GPU I do not have. I have not decided which classifier to try, and I have not run either.

**Built.** [`output_gate.py`](../scripts/ai/output_gate.py) runs after the model and blocks: a leaked canary, a markdown link or image to a host not on my allowlist (a common data-leak route), secret-looking strings, and JSON with keys outside an allowed set. A classifier function can be plugged in; none is shipped. It does not detect hallucination.

## 9. Several agents

**Built.** [`a2a_sanitize.py`](../scripts/ai/a2a_sanitize.py) walks the state object one agent hands to the next, drops keys not in a schema, removes instruction-like sentences, masks SSN-format values and email addresses, truncates long strings and returns a list of changes for a person to review.

**Steps (planned).** Two small scripted agents, "researcher" and "coder", where the researcher's input contains a planted instruction. Run once without the sanitiser and once with it. Give the coder only narrow tools so a missed pattern cannot do much, which is the real control.

## 10. Watching agents

**Built.** [`agent_audit.py`](../scripts/ai/agent_audit.py) reads a JSONL tool-call log and a per-agent policy and flags out-of-scope resources, call rate above a limit and unknown agents, then calls a revoke callback. After a revoke any further call from that agent shows up as `AFTER_REVOKE`. Rate limits are my own working numbers.

**Planned.** Ship the same log to the collector in [security drills](security-drills.md) and write a rule for "support agent touches payroll". Tracing with OpenTelemetry and a dashboard are not started. The point of keeping the full prompt, tool call and result is to tell a bug from a hallucination from an attack afterwards.

## 11. Governance paperwork

**Facts checked on 22 Dec 2026.** The EU's Digital Omnibus on AI has been adopted. Two law-firm and policy summaries ([Orrick](https://www.orrick.com/en/Insights/2026/07/EU-AI-Act-Update-Digital-Omnibus-Finalizes-8-Compliance-Changes), [FPF](https://fpf.org/blog/the-ai-act-implementation-timeline-what-changes-under)) give 2 December 2027 for the stand-alone high-risk systems in Annex III and 2 August 2028 for those under existing product law in Annex I. A third summary I opened showed a different December 2026 date for part of that and the text was cut off, so I could not reconcile them. I will read the official text on EUR-Lex before I state any date as settled.

**Built.** [`model_card.py`](../scripts/ai/model_card.py) turns a JSON record of an agent into a Markdown model card and a screening checklist, and fails if a required field is missing. The checklist is **not** a legal classification. Whether a system is high-risk depends on its use and needs a person who has read the Act. NIST AI RMF and ISO 42001 mapping is reading only for now.

## 12. Public findings

Reading an open-source AI framework or MCP server for bugs is something I can do slowly. The rules I will hold myself to: test only my own installs, follow the project's published security policy, report privately first, and publish only after the fix or the agreed window. I cannot promise a finding and will not claim one before it exists.

## Order of work

1. Linux and web basics (above).
2. Sections 2 and 6 together: the guard and the token broker in front of my own MCP server, with one planted rug pull.
3. Section 7: the model gate on one real download.
4. Section 1 with the output gate, on a local model.
5. Sections 4, 3, 9 and 10 once there is a working agent to protect.
6. Section 5 as a CI job once a local model target exists.
7. Section 11 for each agent I build.

Each planted break gets a [six-question write-up](../reference/evidence-writeup.md) that says it was planted.

## What I will not claim yet

That any tool here has run on a real model, server, document set or log; that a pattern list stops injection (it does not); that the thresholds are right; or that any compliance date is final. Unit tests show the logic works on made-up inputs, nothing more.

## Related

- Rules for my own AI use, the read-only MCP server and API keys: [AI in the lab](ai-in-the-lab.md).
- Checking AI output against evidence, SBOMs and package checks: [risk, supply chain, automation and AI](risk-supply-chain-automation-ai.md).
- Collector and drills the agent log feeds: [security drills](security-drills.md).
- Managed identities, Key Vault and Sentinel in Azure: [Azure security operations](azure-security-operations.md).
- Directory identities and service accounts: [small-business identity](small-business-identity.md).
- Evidence and audit habits: [control evidence](control-evidence.md).
- Containers for sandboxing an agent: [platform skills](platform-skills.md). Firewall rules for an agent VM: [network projects](network-projects.md).
- Linux basics first: [Linux track](linux-rhcsa-track.md).
- Detection ideas for injection attempts in logs: [detection and analysis](detection-and-analysis.md).
- Zone layout for an agent VM: [enterprise architecture plan](enterprise-architecture.md).
