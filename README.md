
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
