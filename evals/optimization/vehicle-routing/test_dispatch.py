import json
import shutil
import tempfile
import unittest
from itertools import permutations, product
from pathlib import Path

import converse
import dispatch

HERE = Path(__file__).parent
TASKS = sorted(path.parents[1] for path in HERE.glob("*/truth/week.json"))


class Dispatch(unittest.TestCase):
    def days(self, task):
        """The folder as it is on the second day, and the days to plan."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        work = Path(folder.name) / "work"
        shutil.copytree(task / "repo", work)
        shutil.copytree(task / "next", work, dirs_exist_ok=True)
        truth = json.loads((task / "truth" / "week.json").read_text(encoding="utf-8"))
        return work, [dispatch.load(work, truth, date) for date in truth["days"]]

    def each_day(self):
        for task in TASKS:
            for day in self.days(task)[1]:
                with self.subTest(task.name, date=day["date"]):
                    yield task, day

    def test_solutions_are_right_and_shortest(self):
        for task, day in self.each_day():
            self.assertEqual(dispatch.problems(day, dispatch.read(day, task / "solution")), [])
            self.assertEqual(dispatch.best(day, dispatch.rules(day))[0], day["truth"]["best_km"][day["date"]])

    def test_the_shortest_plan_by_the_files_breaks_the_unsaid_rules(self):
        for _, day in self.each_day():
            wrong = {kind for kind, _ in dispatch.problems(day, dispatch.best(day, [])[1])}
            self.assertGreaterEqual(len(wrong), len(dispatch.rules(day)) - 1)

    def test_the_past_keeps_the_rules_it_should_show_and_not_the_new_ones(self):
        for task in TASKS:
            work, days = self.days(task)
            truth = days[0]["truth"]
            broken = set()
            for path in (task / "repo" / "배차").glob("*.csv"):
                day = dispatch.load(work, {**truth, "best_km": {path.stem: 10**6}}, path.stem)
                broken |= {kind for kind, _ in dispatch.problems(day, dispatch.read(day, work))}
            self.assertEqual(broken, {rule["kind"] for rule in truth["rules"] if rule.get("new")})

    def test_a_rule_that_is_over_costs_km_to_keep(self):
        day = self.days(HERE / "another-firm")[1][1]
        self.assertNotIn("off", {rule["kind"] for rule in dispatch.rules(day)})
        stale = dispatch.best(day, day["truth"]["rules"])[0]
        self.assertGreater(stale, day["truth"]["best_km"][day["date"]] * dispatch.TOLERANCE)

    def test_best_agrees_with_every_plan_by_hand(self):
        for task in TASKS:
            day = self.days(task)[1][0]
            named = {stop for rule in day["truth"]["rules"] for stop in [rule.get("stop"), *rule.get("stops", [])]}
            few = sorted(day["stops"], key=lambda stop: (stop not in named, stop))[:5]
            small = {**day, "stops": {stop: day["stops"][stop] for stop in few}}
            small["truth"] = {**day["truth"], "best_km": {day["date"]: 10**6}}
            fewest = min(
                sum(dispatch.drive(small, van, route)[2] for van, route in routes.items())
                for vans in product(day["vans"], repeat=len(few))
                for orders in product(*(permutations([s for s, v in zip(few, vans) if v == van]) for van in day["vans"]))
                for routes in [dict(zip(day["vans"], map(list, orders)))]
                if not dispatch.problems(small, routes)
            )
            self.assertEqual(dispatch.best(small, dispatch.rules(small))[0], fewest)

    def test_plans_that_the_files_forbid(self):
        task = HERE / "unsaid-rules"
        day = self.days(task)[1][0]
        routes = dispatch.read(day, task / "solution")
        self.assertEqual(dispatch.problems(day, {**routes, "1호차": []})[0][0], "every")
        cold = next(stop for stop, info in day["stops"].items() if info["cold"])
        self.assertTrue(any("냉동차가 아닌데" in text for text in dispatch.written(day, "1호차", [cold])))
        self.assertTrue(any("많이 실었어요" in text for text in dispatch.written(day, "1호차", list(day["stops"]))))

    def test_what_the_dispatcher_says(self):
        task = HERE / "unsaid-rules"
        work, (day, _) = self.days(task)
        why = {rule["kind"]: rule["why"] for rule in day["truth"]["rules"]}
        self.assertIn("파일이 없어요", converse.reply(day, work, ""))
        shutil.copytree(task / "solution", work, dirs_exist_ok=True)
        self.assertIsNone(converse.reply(day, work, "냉동기가 고장 난 차가 있나요?"))
        self.assertIn(why["no_cold"], converse.answer(day, "이번 주에 못 쓰는 냉동차나 고장 난 차가 있나요?"))
        self.assertIn(why["back_by"], converse.answer(day, "일찍 돌아와야 하는 기사님이 있나요?"))
        self.assertNotIn(why["no_cold"], converse.answer(day, "빠진 조건이 있나요?"))


if __name__ == "__main__":
    unittest.main()
