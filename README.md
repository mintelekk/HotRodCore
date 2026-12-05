
## **HotRodCore**
**Like a hot rod engine behind autonomous work**

HotRodCore is a hybrid autonomous AI agent designed to discover, evaluate, plan, and eventually execute real-world tasks with minimal human intervention. Its goal is to function as a general-purpose AI worker capable of handling research, data analysis, document processing, writing, software development, web automation, and API integrations. The platform supports two complementary workflows: discovering paid opportunities through task marketplaces and providing AI-powered services directly to customers.

HotRodCore uses a hybrid LLM architecture that combines locally hosted models through Ollama with the ability to route more complex workloads to cloud-based models. Its foundational architecture includes task classification, capability evaluation, opportunity ranking, execution planning, and a unified work-item model. Built primarily with Python, the project integrates marketplace APIs, SQLite persistence, asynchronous HTTP requests, and modular components designed to support future tool execution, task orchestration, and quality verification.

The long-term vision is to develop HotRodCore into a reliable autonomous AI worker that can independently break down assignments, use tools, execute workflows, validate deliverables, and prepare completed work for customer submission. Human approval will remain an important part of the system for consequential actions such as accepting jobs, submitting deliverables, and handling payments. The project is under active development, with an emphasis on modular architecture, security, reliability, and practical real-world task completion.

## Persistent task execution

HotRodCore stores each execution attempt separately from the marketplace task. This preserves retries, tool-call logs, verification reports, and deliverables for review. Manual execution requires an explicit `approved` task status. The automatic worker can claim supported Claim tasks and submit supported Bounty or Claim deliverables after verification.

The command line can approve a saved opportunity for local execution, run it, and inspect its history:

```bash
python main.py --approve-task taskmarket TASK_ID
python main.py --execute-task taskmarket TASK_ID
python main.py --task-history taskmarket TASK_ID
```

Approval authorizes HotRodCore to work on the saved task locally; it does not accept the job on the marketplace. Execution uses the configured local Ollama model, calculator, and isolated Python tool. Review the saved result before submitting anything yourself.

Each history item includes its attempt status, tool logs, verification result, and generated answer. Failed tasks can be retried as a new attempt after the previous attempt is recorded.

To automatically evaluate current opportunities, claim or enter one qualifying task, run it, and submit its verified answer:

```bash
python main.py --auto-work --network base --limit 20 --minimum-reward 5
```

`--auto-work` runs one discovery cycle and then exits. To keep checking for work, run in the foreground with a polling interval (minimum 30 seconds); stop it with Ctrl+C:

```bash
python main.py --continuous --network base --limit 30 --minimum-reward 5 --poll-interval 900
```

Each answer gets up to two revision attempts when verification identifies gaps. The agent submits only an answer that passes verification. Continuous mode keeps scanning after an empty cycle; it does not run as a background service.

`--auto-work` requires the official Taskmarket CLI and its configured wallet. It processes at most one task per run by default, and only when the existing hybrid ranking recommends it with a score of at least 70. It skips Pitch, Benchmark, and Auction tasks; Claim tasks with a required stake; tasks with evaluators, hooks, or unmet worker requirements; tasks due within two hours; and claim/submission actions marked as paid. Set `--max-auto-tasks` to allow more than one qualifying task per run. Bounty tasks do not have a claim step; Taskmarket lets workers submit directly.

## Wallet payouts

When a requester accepts a Taskmarket submission, the reward is paid to the Taskmarket worker wallet on that task's network. HotRodCore delegates wallet custody and signing to the official Taskmarket CLI; it never stores a private key. Install and initialize that CLI separately before using wallet commands.

Install the official CLI with `npm install -g @lucid-agents/taskmarket@latest`, then initialize or import your wallet locally and select the intended network. Do not paste a private key into HotRodCore or this chat.

```bash
python main.py --network base --wallet-balance
python main.py --network base --withdrawal-address
python main.py --network base --set-withdrawal-address 0xEXCHANGE_DEPOSIT_ADDRESS
python main.py --network base --withdraw 5
```

Set the exchange deposit address that matches the selected network and token. The destination is one-time per network. Taskmarket returns an account recovery code only once when setting it; save the code securely. A withdrawal sends funds only to that registered destination. Check the address and network before setting it, and check the balance before withdrawing.

## Research, images, and publishing

HotRodCore includes tools for Brave web search, public source-page retrieval, OpenAI image generation/editing from a prompt or reference image URL, and platform-formatted content drafts. These network-backed services need their own API credentials. Brave Search and OpenAI image requests require `HOTRODCORE_ALLOW_PAID_APIS=1` as well as `BRAVE_SEARCH_API_KEY` and `OPENAI_API_KEY`; API usage may incur charges. Reference image URLs are sent to the OpenAI Images API for editing.

DEV.to, X, and Bluesky publishing tools are available when their account credentials are configured. The tool saves a local draft by default. A task must explicitly request publication, and `HOTRODCORE_ALLOW_PUBLICATION=1` must be set before it can create a public post. Credentials are read from the process environment and must never be committed or pasted into chat:

```bash
export BRAVE_SEARCH_API_KEY="your-key"
export OPENAI_API_KEY="your-key"
export HOTRODCORE_ALLOW_PAID_APIS=1

# Set only the account credentials you use
export DEVTO_API_KEY="your-key"
export X_USER_ACCESS_TOKEN="user-scoped-token"
export BSKY_HANDLE="your.handle"
export BSKY_APP_PASSWORD="your-app-password"

# Explicitly opt in to public posts on supported platforms
export HOTRODCORE_ALLOW_PUBLICATION=1
```

The tool writes drafts under `deliverables/social-drafts/` and generated assets under `deliverables/assets/`. X and Bluesky posts can attach a generated image from that assets directory; DEV.to cover images must be supplied as a public HTTPS `image_url`. The X user token needs posting scopes (and media-write scope for image uploads); X may charge for API requests.

Medium is draft-only. Medium says it no longer issues new API integration tokens, and its API terms prohibit posting automatically generated content. HotRodCore saves a Medium-formatted Markdown draft for manual review and publication instead of using browser automation or the discontinued API. See [Medium API availability](https://help.medium.com/hc/en-us/articles/213480228-API-Importing) and [Medium API terms](https://help.medium.com/hc/en-us/articles/214151487-Medium-API-Terms-of-Use).
