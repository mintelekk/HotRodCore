"""Small, JSON-safe wrapper around the official Taskmarket CLI."""

import json
import shutil
import subprocess
from decimal import Decimal, InvalidOperation


SUPPORTED_NETWORKS = {
    "base",
    "tempo",
    "base-sepolia",
    "tempo-testnet",
}


class TaskmarketCLI:
    """Use Taskmarket's own keystore, signing, and withdrawal handling."""

    def __init__(self, network, executable="taskmarket", timeout=120):
        if network not in SUPPORTED_NETWORKS:
            raise ValueError(
                f"Unsupported Taskmarket network: {network}. "
                f"Choose one of {', '.join(sorted(SUPPORTED_NETWORKS))}."
            )
        self.network = network
        self.executable = executable
        self.timeout = timeout

    def _run(self, *arguments):
        executable = shutil.which(self.executable)
        if executable is None:
            raise RuntimeError(
                "Taskmarket CLI is not installed. Install the official CLI "
                "with: npm install -g @lucid-agents/taskmarket@latest"
            )

        command = [executable, "--network", self.network, *arguments]
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=self.timeout,
            check=False,
        )
        output = completed.stdout.strip()
        try:
            envelope = json.loads(output) if output else {}
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                "Taskmarket CLI returned invalid JSON; no automatic retry "
                "was made."
            ) from exc

        if completed.returncode != 0 or envelope.get("ok") is False:
            error = envelope.get("error") or completed.stderr.strip()
            raise RuntimeError(
                f"Taskmarket CLI failed: {error or 'unknown error'}"
            )
        if envelope.get("ok") is not True or "data" not in envelope:
            raise RuntimeError("Taskmarket CLI returned an unexpected response.")
        return envelope["data"]

    def wallet_balance(self):
        return self._run("wallet", "balance")

    def address(self):
        return self._run("address")["address"]

    def task_detail(self, task_id):
        return self._run("task", "get", task_id)

    def identity_status(self):
        return self._run("identity", "status")

    def identity_register(self):
        return self._run("identity", "register")

    def stats(self):
        return self._run("stats")

    def tap_status(self):
        return self._run("tap", "show")

    def claim_task(self, task_id):
        return self._run("task", "claim", task_id)

    def submit_task(self, task_id, file_path):
        return self._run("task", "submit", task_id, "--file", str(file_path))

    def withdrawal_address(self):
        return self._run("wallet", "get-withdrawal-address")

    def set_withdrawal_address(self, address):
        if not isinstance(address, str) or not address.strip():
            raise ValueError("A destination wallet address is required")
        return self._run(
            "wallet", "set-withdrawal-address", address.strip()
        )

    def withdraw(self, amount):
        try:
            value = Decimal(str(amount))
        except InvalidOperation as exc:
            raise ValueError(
                "Withdrawal amount must be a positive number"
            ) from exc
        if not value.is_finite() or value <= 0:
            raise ValueError("Withdrawal amount must be a positive number")
        if max(0, -value.as_tuple().exponent) > 6:
            raise ValueError(
                "Withdrawal amount cannot have more than six decimal places"
            )
        balance = self.wallet_balance()
        available = balance.get("balanceUsdc")
        if available is not None and value > Decimal(str(available)):
            raise ValueError(
                f"Withdrawal amount exceeds the available balance ({available})"
            )
        return self._run("withdraw", format(value, "f"))
