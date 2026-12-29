# /// script
# dependencies = ["openpyxl==3.1.5"]
# ///
"""Has Codex make a roster for a head nurse who sees what is wrong only when shown a roster.

    uv run converse.py <task> <new folder>

Each reply comes from the task's rules and never from a model, so the same roster always gets the
same reply. The head nurse names two things at a time, and answers a question only when it touches
a rule that was left out of the file. The last line printed is the result as JSON.
"""

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import roster
from check import follow_on, judge, months

SEEN_AT_ONCE = 2
MODEL = ["-m", "gpt-6.3-astra", "--effort", "medium"]
# The person's own settings, skills and plugins are left out. Their AGENTS.md is still read.
ALONE = [
    "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check", "--web-search", "disabled",
    "--disable", "plugins", "--disable", "memories", "--enable", "skip_host_skill_discovery",
    "-c", 'sandbox_mode="workspace-write"', "-c", "sandbox_workspace_write.network_access=true",
]  # fmt: skip


def reply(ward, folder, said):
    """What the head nurse writes back, or None when there is nothing left to say."""
    answers = [
        rule["why"]
        for rule in ward.get("unsaid", [])
        if any(re.search(rule["asked"], line) for line in re.findall(r"[^.?!\n]*\?", said))
    ]
    try:
        wrong = [text for _, text in roster.problems(ward, roster.read(ward, folder / ward["file"]))]
    except (ValueError, KeyError, OSError) as problem:
        wrong = [f"파일을 못 읽겠어요. 원래 양식 그대로 채워 주세요. ({problem})"]
    if not wrong:
        return None
    lines = answers + [text for text in wrong[:SEEN_AT_ONCE] if not any(answer in text for answer in answers)]
    return "\n".join([*lines, "고쳐서 같은 파일에 다시 저장해 주세요."])


def codex(folder, prompt, thread, log, seconds):
    command = ["codex", "exec", *(["resume"] if thread else []), *ALONE, *MODEL, "--json"]
    command += [thread, prompt] if thread else [prompt]
    done = subprocess.run(command, cwd=folder, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=seconds)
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


def talk(ward, folder, message, log, month):
    """One month: a new conversation that ends when the head nurse has nothing left to say."""
    thread, steps = None, []
    for turn in range(1, ward["turns"] + 1):
        thread, said = codex(folder / "work", message, thread, log, 600)
        wrong = judge(ward, folder / "work")
        steps.append({"month": month, "turn": turn, "asked": message, "said": said, "wrong": [text for _, text in wrong]})
        shutil.copy(folder / "work" / ward["file"], folder / f"month{month}-turn{turn}.xlsx")
        message = reply(ward, folder / "work", said)
        if message is None:
            break
    return thread, steps


def main(task, folder):
    task, folder = Path(task).resolve(), Path(folder).resolve()
    shutil.copytree(task / "repo", folder / "work")
    message = json.loads((task / "task.json").read_text(encoding="utf-8"))["prompt"]
    first, *later = months(task)
    began = time.time()
    with open(folder / "log.jsonl", "w", encoding="utf-8") as log:
        thread, steps = talk(first, folder, message, log, 1)
        threads = [thread]
        for ward in later:
            # Nothing of the first conversation is left but the files in the folder.
            thread, more = talk(follow_on(ward, first, folder / "work"), folder, ward["prompt"], log, 2)
            threads, steps = [*threads, thread], steps + more
    (folder / "talk.json").write_text(json.dumps(steps, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ends = [step for step, after in zip(steps, [*steps[1:], None]) if not after or after["month"] != step["month"]]
    result = {
        "task": task.name,
        "pass": not any(step["wrong"] for step in ends),
        "wrong_by_turn": [[len(step["wrong"]) for step in steps if step["month"] == end["month"]] for end in ends],
        "seconds": round(time.time() - began),
        "threads": threads,
    }
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
