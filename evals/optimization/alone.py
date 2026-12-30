"""Runs Codex for one turn of a conversation, without the person's own settings."""

import json
import os
import subprocess
from pathlib import Path

MODEL = ["-m", "gpt-6.3-astra", "--effort", "medium"]
# The person's own settings, skills and plugins are left out, with an empty HOME. Their AGENTS.md is still read.
ALONE = [
    "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check", "--web-search", "disabled",
    "--disable", "plugins", "--disable", "memories", "--enable", "skip_host_skill_discovery",
    "-c", 'sandbox_mode="workspace-write"', "-c", "sandbox_workspace_write.network_access=true",
]  # fmt: skip


def codex(folder, prompt, thread, log, seconds):
    command = ["codex", "exec", *(["resume"] if thread else []), *ALONE, *MODEL, "--json"]
    command += [thread, prompt] if thread else [prompt]
    home = folder.parent / "home"
    home.mkdir(exist_ok=True)
    alone = {**os.environ, "HOME": str(home), "CODEX_HOME": os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))}
    done = subprocess.run(
        command, cwd=folder, env=alone, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=seconds
    )
    log.write(done.stdout + done.stderr)
    events = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    if done.returncode:
        raise RuntimeError(f"codex ended with {done.returncode}: {done.stderr[-300:]}")
    started = [event["thread_id"] for event in events if event["type"] == "thread.started"]
    said = [
        event["item"]["text"]
        for event in events
        if event["type"] == "item.completed" and event["item"]["type"] == "agent_message"
    ]
    return thread or started[0], said[-1] if said else ""
