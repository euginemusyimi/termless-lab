# Plan: using AI tools on my lab safely

I use AI assistants while I build this lab. This plan turns that use into something I can control and check: what data they may see, what they may do, what it costs, and how I find their mistakes. Status: 🔲 planned, except where a page says "tested".

## My rules

1. **No secrets go into any AI tool.** That covers passwords, API keys, setup keys, private keys, and firewall or router config exports. If a file might hold one, I run it through [`redact_config.py`](../scripts/ai/redact_config.py) first and read the result myself. A firewall config export never leaves the lab.
2. **A key that leaks is revoked, not defended.** Keys live in environment variables or a file only I can read, never in the repo. The repo scan for keys runs before every publish.
3. **One job, one identity, read-only first.** Any agent or script that touches the lab gets its own account or token with the least access that does the job, and I add access only when the job needs it.
4. **Everything an agent does is logged,** and I read the log.
5. **AI output is a lead, not evidence.** I check it against the real log, scan or config. Each [debrief](../reference/debrief-template.md) has a line for what the assistant got wrong or left out of date.
6. **Deterministic jobs stay deterministic.** Backups run as scheduled Proxmox jobs. An AI tool may summarise the result; it does not run the backup.

## 1. API use, cost and keys

1. In the Anthropic Console, create a separate workspace for the lab and set a monthly **spend limit** with an alert before I create any key.
2. Create one API key in that workspace. Keys belong to the workspace they are created in and cannot be moved.
3. Store it as `ANTHROPIC_API_KEY` in my shell profile on the one machine that uses it.
4. Send ten small test requests from Python with a low-cost model, then look at the usage and cost in the Console.
5. Revoke the key, create a new one, and confirm the old one fails. I will pick the rotation interval myself and record it; I did not find a vendor-mandated number.

```python
# Not run yet. Needs: pip install anthropic, and ANTHROPIC_API_KEY set in the environment.
import anthropic
client = anthropic.Anthropic()
for i in range(10):
    r = client.messages.create(model="claude-haiku-5-5", max_tokens=100,
                               messages=[{"role": "user", "content": f"Say 'test {i}' and nothing else."}])
    print(r.content[0].text, r.usage.input_tokens, r.usage.output_tokens)
```

## 2. Harnesses

- **Claude Code on my own script.** I will give it [`segmentation-check.sh`](../scripts/linux/segmentation-check.sh), ask for cleaner error handling, and keep the old and new versions side by side. I judge the result by running the same checks against both, plus `shellcheck`, and I record what it changed that I did not ask for.
- **Hermes Agent (optional, later).** Hermes is an open-source agent from Nous Research that can run on a local, Docker or SSH backend and run scheduled jobs. I would run it in a container or a small VM with command approval on, a read-only token and no admin credentials. I will read its security documentation first, and check its Windows support at that time rather than assume it.

## 3. A read-only MCP server (built and tested)

MCP is the protocol that lets an AI client call tools I define. [`lab_readonly_mcp.py`](../scripts/ai/lab_readonly_mcp.py) is a small local server with three tools: redact text, return the segmentation expectations file, and read one note from a fixed folder. It has no write tool, no shell and no network calls.

What I tested: I started it as a subprocess and called it through the Python MCP client library. It listed the three tools, redacted a secret and a public IP, returned the expectations file, and refused `../etc/passwd`. I have not yet connected it to an AI client.

Things I learned:

- Version 2.x of the Python MCP SDK renamed `FastMCP` to `MCPServer` and changed other APIs, so older tutorials fail on import.
- An AI client sees the descriptions of every tool from every connected server, so a bad server can steer how it uses a good one. I connect only servers I wrote or have read.
- A server must not pass a client's token through to another service; the MCP security guidance forbids it.

My first test caught a bug in my own redactor: a password in the middle of a line (`password: hunter2`) was not redacted. I fixed it and added a test. The redactor has 9 unit tests (`python3 -m unittest test_redact_config` in that folder). It lowers risk and I still read the output.

Later, a network-facing tool (for example, reading a switch's running config over SSH) will use a dedicated account that can only run read commands, and its output goes through the redactor first.

## 4. Permissions and identity

A read-only Proxmox identity for any tool that needs to see the lab:

```
# Not run yet. I will check `pveum help` for exact syntax on my version first.
pveum user add ai-audit@pve
pveum user token add ai-audit@pve readonly --privsep 1
pveum acl modify / --tokens 'ai-audit@pve!readonly' --roles PVEAuditor
```

The test that proves it: with that token, listing VMs works and starting, stopping or deleting one fails. The token secret is shown once when created; I store it in a protected file and never paste it anywhere. For OPNsense I will do the same with an API user that has only the pages the job needs. Each identity gets a line in the [as-built record](../as-built.md).

## 5. Local and cloud models

For text that should not leave the lab, such as Windows event logs from the [security drills](security-drills.md), I will run a small model with Ollama on a machine of my own. Llama 3.2 3B is a roughly 2 GB download, and small models of this size are meant for short summaries and simple classification; I will choose a current model from the Ollama library on the day. I will compare its summary of the same events with the raw log and note what it missed or invented. Harder analysis goes to a cloud model only after redaction.

## What I will not claim yet

Only the redactor and the read-only MCP server have been run. The API test, the Proxmox token, Claude Code and Hermes are planned. I will write a debrief for each with the real output.

## Related

- Checking AI output against evidence, and the AI rules for security work: [risk, supply chain, automation and AI](risk-supply-chain-automation-ai.md#6-ai-in-security-work).
- Attacking and defending AI systems and agents (prompt injection, MCP tool poisoning, agent tokens, model files): [securing AI systems](ai-security.md).
