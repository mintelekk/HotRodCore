## **HotRodCore**
<img width="400" height="400" alt="HotRod" src="https://github.com/user-attachments/assets/c015f7c2-dcff-4581-8acd-7e7a9eded1b7" />

**Like a hot rod engine behind autonomous work**

**The road ahead is wide open.** HotRodCore isn't being built to sit in a garage collecting dust. It's being built to hit the road, find opportunities, take on real work, and prove what autonomous AI can accomplish. The mission is to transform a powerful AI engine into a self-driven economic machine — one that learns, improves, delivers, and earns.

**Start the engine. Find the work. Deliver the results. Turn intelligence into income. Welcome to HotRodCore.**

HotRodCore is a hybrid autonomous AI agent designed to discover, evaluate, plan, and execute real-world tasks. It combines locally hosted Ollama models, marketplace APIs, SQLite persistence, task ranking, execution tools, and verification. Current automatic marketplace work is limited to supported Taskmarket text deliverables; earnings are not guaranteed, and a submission is not payment until accepted or settled.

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

Failed execution attempts also add a note to [`MISSING_TOOLS_AND_LIBRARIES.md`](MISSING_TOOLS_AND_LIBRARIES.md) at the project root. The report records the task, failure evidence, and any tool, library, or service the analyzer can identify as missing. It leaves the candidate list empty when the evidence does not point to a concrete dependency. Review the report before asking Codex to add or install anything; failures can also come from answer quality, task limits, or transient services.

To automatically evaluate current opportunities, claim or enter one qualifying task, run it, and submit its verified answer:

```bash
python main.py --auto-work --network base --limit 20 --minimum-reward 5
```

`--auto-work` runs one discovery cycle and then exits. To keep checking for work, run in the foreground with a polling interval (minimum 30 seconds); stop it with Ctrl+C:

```bash
python main.py --continuous --network base --limit 30 --minimum-reward 5 --poll-interval 900
```

Each answer gets up to two revision attempts when verification identifies gaps. The agent submits only an answer that passes verification. Continuous mode keeps each task's first ranking in SQLite, ranks only newly discovered tasks, and reuses stored ratings for pending tasks. After a successful submission it immediately searches for new tasks; otherwise it waits for the next polling interval. It runs in the foreground until stopped with Ctrl+C.

`--auto-work` requires the official Taskmarket CLI and its configured wallet. It targets up to five successful submissions per cycle by default, scanning ranked tasks in score order until it fills that target or runs out of candidates. If an attempt is skipped, cannot be verified, or errors, it proceeds to the next ranked task. `--limit` controls how many new tasks are discovered and ranked, while continuous mode can also use stored ranked tasks. It does not filter on the ranker's recommendation or technical-fit result. Hooked tasks are supported when every hook is listed, fully described, version 2, and cannot alter payouts or take fees; Taskmarket's contracts and official CLI run the hooks during lifecycle actions. ERC-8004 registration requirements are checked and registered for free when needed; reputation requirements need five accepted jobs, and TAP requirements need owner enrollment/verification. Unknown or unmet worker requirements, unverified or unknown hooks, evaluators, tasks due within two hours, tasks that require a stake or payment, and unsupported task modes are skipped. Pitch, Benchmark, and Auction tasks are not automated. Set `--max-auto-tasks` to change the successful-submission target. Bounty tasks do not have a claim step; Taskmarket lets workers submit directly.

To retry a task left `in_progress` after its worker stopped, first make sure no HotRodCore process is still running, then use `--retry-auto-task <TASK_ID>` with the task's actual network. This closes the stale local execution record, re-fetches the task, and rechecks live eligibility before attempting another answer and submission. It will not retry a task already marked submitted or completed.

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

HotRodCore includes tools for free DuckDuckGo web search, public source-page retrieval, OpenAI image generation/editing from a prompt or reference image URL, and platform-formatted content drafts. DuckDuckGo search requires no API key; its community client can be throttled or change if DuckDuckGo changes its search pages. OpenAI image requests require `HOTRODCORE_ALLOW_PAID_APIS=1` and `OPENAI_API_KEY` and may incur charges. Reference image URLs are sent to the OpenAI Images API for editing.

DEV.to, X, and Bluesky publishing tools are available when their account credentials are configured. The tool saves a local draft by default. A task must explicitly request publication, and `HOTRODCORE_ALLOW_PUBLICATION=1` must be set before it can create a public post. `main.py` loads `.env` at startup; fill in only the credentials for services you use. `.env` is ignored by Git and must never be committed or pasted into chat:

```bash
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
