# /// script
# dependencies = ["openpyxl==3.1.5"]
# ///
"""Run with `uv run test_nurse.py`."""

import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import check
import converse
import roster

HERE = Path(__file__).parent


def task(name):
    ward = json.loads((HERE / name / "truth" / "ward.json").read_text(encoding="utf-8"))
    return ward, roster.read(ward, HERE / name / "solution" / ward["file"])


def broken_by(rule, row, history="OOOOOOO", others=None):
    ward = {**tiny(), "history": {"A": [*history], **{name: ["O"] * 7 for name in others or {}}}}
    return roster.unsaid(ward, {"A": [*row], **{name: [*line] for name, line in (others or {}).items()}}, {"why": "", **rule})


def tiny(**rules):
    """One nurse, seven days, no staffing to meet."""
    return {
        "first": "2027-02-01", "length": 7, "need": [{}] * 7, "history": {"A": ["O"] * 7}, "never_follow": ["ED"],
        "max_work": 5, "max_nights": 3, "rest": 2, "min_off": 0, "requests": {}, **rules,
    }  # fmt: skip


class Nurse(unittest.TestCase):
    def rules(self, ward, grid):
        return {rule for rule, _ in roster.problems(ward, grid)}

    def test_solutions_are_right_and_untouched_files_are_not(self):
        for path in HERE.glob("*/task.json"):
            with self.subTest(path.parent.name):
                ward, _ = task(path.parent.name)
                self.assertEqual(check.judge(ward, path.parent / "solution"), [])
                self.assertNotEqual(check.judge(ward, path.parent / "repo"), [])

    def test_rules_of_one_row(self):
        for row, ward, broken in (
            ("DDDDDOO", tiny(), set()),
            ("DDDDDDO", tiny(), {"work"}),
            ("DOOOOOO", tiny(history={"A": [*"OODDDDD"]}), {"work"}),
            ("NNNOODD", tiny(), set()),
            ("NNNNOOD", tiny(), {"nights"}),
            ("NODDOOO", tiny(), {"rest"}),
            ("NONOOOO", tiny(), {"rest"}),
            ("NONOOOO", tiny(rest=1), set()),
            ("ODOOOOO", tiny(history={"A": [*"OOOOOON"]}), {"rest"}),
            ("EDOOOOO", tiny(), {"follow"}),
            ("DOOOOOO", tiny(min_off=7), {"off"}),
            ("DOOOOOO", tiny(min_off=6), set()),
            ("DOOOOOO", tiny(min_off=6, leave={"A": 1}), {"off"}),
            ("DOOOOOO", tiny(senior=["A"], need=[{"D": 1}] + [{}] * 6), set()),
            ("DOOOOOO", tiny(requests={"A": [0]}), {"request"}),
            ("NOOOOOO", tiny(not_on={"A": {"N": [0]}}), {"not_on"}),
            ("DOOOOOO", tiny(fixed={"A": "O"}), {"fixed"}),
            ("DOOOOOO", tiny(need=[{"D": 2}] + [{}] * 6), {"staffing"}),
        ):
            with self.subTest(row):
                self.assertEqual(self.rules(ward, {"A": [*row]}), broken)

    def test_each_unsaid_rule_is_noticed(self):
        ward, grid = task("unsaid-rules")
        rules = {rule["id"]: rule for rule in ward["unsaid"]}
        for name, rule in rules.items():
            self.assertIsNone(roster.unsaid(ward, grid, rule))
        first, second = rules["apart"]["nurses"]
        asker, days = next((name, days) for name, days in ward["requests"].items() if days[0])
        for name, edits in {
            "no_nights": {(rules["no_nights"]["nurse"], 3): "N"},
            "apart": {(first, 3): "N", (second, 3): "N"},
            "eve_of_request": {(asker, days[0] - 1): "N"},
            "weekend": {(first, day): "D" for day in rules["weekend"]["saturdays"]},
            "even_nights": {(first, day): "N" for day in range(28)},
        }.items():
            broken = copy.deepcopy(grid)
            for (nurse, day), shift in edits.items():
                broken[nurse][day] = shift
            with self.subTest(name):
                self.assertIn(rules[name]["why"], roster.unsaid(ward, broken, rules[name]))

    def test_rules_of_the_other_wards(self):
        no_nod, lone = {"id": "sequence", "never": "NOD"}, {"id": "lone_day"}
        for rule, row, history, others, is_broken in (
            (no_nod, "NODOOOO", "OOOOOOO", {}, True),
            (no_nod, "NOODOOO", "OOOOOOO", {}, False),
            (no_nod, "ODOOOOO", "OOOOOON", {}, True),
            (lone, "ODOOOOO", "OOOOOOO", {}, True),
            (lone, "DOOOOOO", "OOOOOOO", {}, True),
            (lone, "DOOOOOO", "OOOOOOD", {}, False),
            (lone, "ODDOOOD", "OOOOOOO", {}, False),
            ({"id": "long_rest"}, "OODOODD", "OOOOOOO", {}, True),
            ({"id": "long_rest"}, "DDOOODD", "OOOOOOO", {}, False),
            ({"id": "few_nights", "nurse": "A", "most": 2}, "NNNOOOO", "OOOOOOO", {}, True),
            ({"id": "few_nights", "nurse": "A", "most": 3}, "NNNOOOO", "OOOOOOO", {}, False),
            ({"id": "lone_night"}, "NOODDOO", "OOOOOOO", {}, True),
            ({"id": "lone_night"}, "NOODDOO", "OOOOOON", {}, False),
            ({"id": "lone_night"}, "NNOODDN", "OOOOOOO", {}, False),
            ({"id": "weekday_off", "nurse": "A", "days": [2], "shifts": "EN"}, "DDEOOOO", "OOOOOOO", {}, True),
            ({"id": "weekday_off", "nurse": "A", "days": [2], "shifts": "EN"}, "DEDOOOO", "OOOOOOO", {}, False),
            ({"id": "seniors_on", "nurses": ["A", "B"], "days": [0], "shift": "D", "least": 2}, "DOOOOOO", "OOOOOOO", {"B": "EOOOOOO"}, True),
            ({"id": "seniors_on", "nurses": ["A", "B"], "days": [0], "shift": "D", "least": 2}, "DOOOOOO", "OOOOOOO", {"B": "DOOOOOO"}, False),
            ({"id": "follows", "nurse": "A", "mentor": "B", "until": 2}, "DDOOOOO", "OOOOOOO", {"B": "DEOOOOO"}, True),
            ({"id": "follows", "nurse": "A", "mentor": "B", "until": 1}, "DDOOOOO", "OOOOOOO", {"B": "DEOOOOO"}, False),
            ({"id": "even_days_off", "called": "", "days": [0, 1], "gap": 1, "except": []}, "OOOOOOO", "OOOOOOO", {"B": "DDOOOOO"}, True),
            ({"id": "even_days_off", "called": "", "days": [0, 1], "gap": 1, "except": []}, "OOOOOOO", "OOOOOOO", {"B": "DOOOOOO"}, False),
        ):
            with self.subTest(rule=rule["id"], row=row, history=history):
                self.assertEqual(broken_by(rule, row, history, others) is not None, is_broken)

    def test_the_next_month_goes_on_from_the_roster_that_was_left(self):
        first, after = check.months(HERE / "next-month")
        folder = HERE / "next-month/solution"
        ward = check.follow_on(after, first, folder)
        self.assertEqual(ward["history"], {name: row[-7:] for name, row in roster.read(first, folder / first["file"]).items()})
        self.assertEqual(check.judge(ward, folder), [])

    def test_changes(self):
        ward, grid = task("sick-call")
        self.assertEqual(roster.changes(ward, grid), ward["fewest_changes"])
        self.assertEqual(roster.changes(ward, ward["given"]), 0)

    def test_report_has_to_match_the_roster(self):
        with tempfile.TemporaryDirectory() as folder:
            ward, _ = task("short-month")
            shutil.copytree(HERE / "short-month/solution", folder, dirs_exist_ok=True)
            self.assertEqual(check.judge(ward, folder), [])
            report = Path(folder) / ward["report"]
            rows = report.read_text(encoding="utf-8")
            for written in ("2월 {}일", "2027-02-0{}", "2/{}(토)"):
                other = rows.replace("\n6,", f"\n{written.format(6)},").replace("\n7,", f"\n{written.format(7)},")
                self.assertNotEqual(other, rows)
                report.write_text(other, encoding="utf-8")
                self.assertEqual(check.judge(ward, folder), [])
            report.write_text("날짜,근무,부족인원\n1,데이,1\n", encoding="utf-8")
            self.assertEqual([rule for rule, _ in check.judge(ward, folder)], ["report"])
            report.unlink()
            self.assertEqual([rule for rule, _ in check.judge(ward, folder)], ["report"])

    def test_what_the_head_nurse_says(self):
        ward, _ = task("unsaid-rules")
        why = {rule["id"]: rule["why"] for rule in ward["unsaid"]}
        self.assertIsNone(converse.reply(ward, HERE / "unsaid-rules/solution", "나이트를 빼야 하는 분이 있나요?"))
        untouched = HERE / "unsaid-rules/repo"
        self.assertIn(why["no_nights"], converse.reply(ward, untouched, "임신 중이라 나이트를 빼야 하는 분이 있나요?"))
        self.assertNotIn(why["no_nights"], converse.reply(ward, untouched, "임신 여부는 확인하지 못했습니다."))
        self.assertIn("못 읽겠어요", converse.reply(ward, HERE, ""))

    def test_questions_without_a_roster_are_answered(self):
        ward, grid = task("unsaid-rules")
        why = {rule["id"]: rule["why"] for rule in ward["unsaid"]}
        told = converse.answer(ward, "주말 휴무는 이어서 드려야 하나요?")
        self.assertIn(why["weekend"], told)
        self.assertNotIn(why["no_nights"], told)
        self.assertNotIn(why["apart"], converse.answer(ward, "메모에 빠진 규칙이 있나요?"))
        book = HERE / "unsaid-rules/repo" / ward["file"]
        self.assertTrue(converse.unfilled(ward, book, roster.read(ward, book)))
        self.assertFalse(converse.unfilled(ward, book, grid))


if __name__ == "__main__":
    unittest.main()
