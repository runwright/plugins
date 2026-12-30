"""Has Codex plan two days for a dispatcher who sees what is wrong only when shown a plan.

    python3 converse.py unsaid-rules <new folder> [<skill folder>]

Each reply comes from the task's rules and never from a model, so the same plan always gets the
same reply. The dispatcher names two things at a time, and answers a question only when it touches
a rule that is not in the files. The second day is a new conversation, which has nothing of the
first but the folder. The last line printed is the result as JSON, and the Codex sessions are deleted.
"""

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

import dispatch
from alone import codex

SEEN_AT_ONCE = 2
QUESTION_TURNS = 2


def judge(day, folder):
    try:
        return [text for _, text in dispatch.problems(day, dispatch.read(day, folder))]
    except ValueError as problem:
        return [str(problem)]


def reply(day, folder, said):
    """What the dispatcher writes back to a plan, or None when there is nothing left to say."""
    wrong = judge(day, folder)
    if not wrong:
        return None
    questions = re.findall(r"[^.?!\n]*\?", said)
    answers = [rule["why"] for rule in day["truth"]["rules"] if any(re.search(rule["asked"], line) for line in questions)]
    lines = answers + [text for text in wrong[:SEEN_AT_ONCE] if text not in answers]
    return "\n".join([*lines, "고쳐서 같은 파일에 다시 저장해 주세요."])


def answer(day, said):
    """What the dispatcher writes back to questions that came without a plan."""
    known = [rule["why"] for rule in day["truth"]["rules"] if re.search(rule["asked"], said)]
    return "\n".join([*known, "그 밖에는 지금 떠오르는 게 없어요. 이대로 짜 주세요."])


def talk(day, folder, message, log):
    """One day: a new conversation that ends when the dispatcher has nothing left to say."""
    work, thread, steps, questions, turn = folder / "work", None, [], 0, 0
    while turn < day["truth"]["turns"]:
        thread, said = codex(work, message, thread, log, 900)
        asked = message
        if questions < QUESTION_TURNS and "?" in said and not (work / "배차" / f"{day['date']}.csv").exists():
            questions += 1
            steps.append({"day": day["date"], "turn": 0, "asked": asked, "said": said, "wrong": []})
            message = answer(day, said)
            continue
        turn += 1
        steps.append({"day": day["date"], "turn": turn, "asked": asked, "said": said, "wrong": judge(day, work)})
        message = reply(day, work, said)
        if message is None:
            break
    return thread, steps


def main(task, folder, skill=None):
    task, folder = Path(task).resolve(), Path(folder).resolve()
    shutil.copytree(task / "repo", folder / "work")
    if skill:
        shutil.copytree(skill, folder / "work" / ".agents" / "skills" / Path(skill).resolve().name)
    truth = json.loads((task / "truth" / "week.json").read_text(encoding="utf-8"))
    began, threads, steps = time.time(), [], []
    with open(folder / "log.jsonl", "w", encoding="utf-8") as log:
        for date, prompt in zip(truth["days"], truth["prompts"]):
            orders = Path("주문") / f"{date}.csv"
            if not (folder / "work" / orders).exists():
                shutil.copy(task / "next" / orders, folder / "work" / orders)
            thread, more = talk(dispatch.load(folder / "work", truth, date), folder, prompt, log)
            threads, steps = [*threads, thread], steps + more
            (folder / "talk.json").write_text(json.dumps(steps, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    plans = [[step for step in steps if step["day"] == date and step["turn"]] for date in truth["days"]]
    result = {
        "pass": not any(day[-1]["wrong"] for day in plans),
        "questions": [sum(s["said"].count("?") for s in steps if s["day"] == date and not s["turn"]) for date in truth["days"]],
        "wrong_by_turn": [[len(step["wrong"]) for step in day] for day in plans],
        "seconds": round(time.time() - began),
    }
    for thread in threads:
        subprocess.run(["codex", "delete", "--force", thread], capture_output=True, check=False)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
