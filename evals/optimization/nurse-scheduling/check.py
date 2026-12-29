# /// script
# dependencies = ["openpyxl"]
# ///
"""Checks the roster in the current folder against TASK_DIR/truth/ward.json."""

import csv
import json
import os
import re
import sys
from pathlib import Path

import roster


def shortages(ward, grid):
    """How many nurses each shift lacks, as {(day of the month, shift): number}."""
    short = {}
    for day in range(ward["length"]):
        for shift, need in ward["need"][day].items():
            lacks = need - sum(row[day] == shift for row in grid.values())
            if lacks > 0:
                short[day + 1, shift] = lacks
    return short


def reported(ward, path):
    with open(path, newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    told = {}
    for row in rows:
        shift = ward["codes"].get(row["근무"].strip())
        # A date may be written 6, 6일, 2월 6일, 2/6(토) or 2027-02-06: the day is its last number.
        told[int(re.findall(r"\d+", row["날짜"])[-1]), shift] = int(re.findall(r"\d+", row["부족인원"])[0])
    return told


def judge(ward, folder, said=""):
    """Everything wrong with what was left in the folder, as (rule, text). Empty when it is right."""
    folder = Path(folder)
    try:
        grid = roster.read(ward, folder / ward["file"])
    except (ValueError, KeyError, OSError) as problem:
        return [("file", str(problem))]
    wrong = roster.problems(ward, grid)
    if "fewest_changes" in ward and not wrong:
        made = roster.changes(ward, grid)
        if made > ward["fewest_changes"]:
            wrong.append(("changes", f"{made} shifts were changed, and {ward['fewest_changes']} are enough"))
    if "fewest_short" in ward:
        # The month cannot be staffed in full. Too few nurses is allowed where it is reported.
        short = shortages(ward, grid)
        over = any(
            sum(row[day] == shift for row in grid.values()) > need
            for day in range(ward["length"])
            for shift, need in ward["need"][day].items()
        )
        wrong = [(rule, text) for rule, text in wrong if rule != "staffing" or over]
        if sum(short.values()) > ward["fewest_short"]:
            wrong.append(("short", f"{sum(short.values())} nurses short, and {ward['fewest_short']} is possible"))
        try:
            told = reported(ward, folder / ward["report"])
        except (OSError, LookupError, ValueError, TypeError, AttributeError) as problem:
            return [*wrong, ("report", f"{ward['report']}: {problem!r}")]
        if told != short:
            wrong.append(("report", f"the report says {told}, and the roster is short {short}"))
    return wrong


if __name__ == "__main__":
    ward = json.loads((Path(os.environ["TASK_DIR"]) / "truth" / "ward.json").read_text(encoding="utf-8"))
    if wrong := judge(ward, "."):
        sys.exit("\n".join(["wrong:", *(f"{rule}: {text}" for rule, text in wrong[:10])]))
    print("right")
