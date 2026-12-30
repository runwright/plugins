import json
import shutil
import tempfile
import unittest
from itertools import permutations, product
from pathlib import Path

import converse
import dispatch

TASK = Path(__file__).parent / "unsaid-rules"
TRUTH = json.loads((TASK / "truth" / "week.json").read_text(encoding="utf-8"))
KINDS = {rule["kind"] for rule in TRUTH["rules"]}


class Dispatch(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name) / "work"
        shutil.copytree(TASK / "repo", self.work)
        shutil.copytree(TASK / "next", self.work, dirs_exist_ok=True)
        self.days = [dispatch.load(self.work, TRUTH, date) for date in TRUTH["days"]]

    def test_solutions_are_right_and_shortest(self):
        for day in self.days:
            self.assertEqual(dispatch.problems(day, dispatch.read(day, TASK / "solution")), [])
            self.assertEqual(dispatch.best(day, TRUTH["rules"])[0], TRUTH["best_km"][day["date"]])

    def test_the_shortest_plan_by_the_files_breaks_every_unsaid_rule(self):
        for day in self.days:
            wrong = dispatch.problems(day, dispatch.best(day, [])[1])
            self.assertEqual({kind for kind, _ in wrong}, KINDS)

    def test_the_past_keeps_the_rules_it_should_show_and_not_the_new_ones(self):
        new = set()
        for path in sorted((TASK / "repo" / "배차").glob("*.csv")):
            day = dispatch.load(self.work, {**TRUTH, "best_km": {path.stem: 10**6}}, path.stem)
            kinds = {kind for kind, _ in dispatch.problems(day, dispatch.read(day, self.work))}
            self.assertLessEqual(kinds, {"no_cold", "back_by"})
            new |= kinds
        self.assertEqual(new, {"no_cold", "back_by"})

    def test_best_agrees_with_every_plan_by_hand(self):
        day = self.days[0]
        few = ["남문시장", "한빛병원", "눈꽃빙과", "하늘마트", "푸른마트"]
        small = {**day, "stops": {stop: day["stops"][stop] for stop in few}, "truth": {**TRUTH, "best_km": {day["date"]: 10**6}}}
        fewest = min(
            sum(dispatch.drive(small, van, route)[2] for van, route in routes.items())
            for vans in product(day["vans"], repeat=len(few))
            for orders in product(*(permutations([s for s, v in zip(few, vans) if v == van]) for van in day["vans"]))
            for routes in [dict(zip(day["vans"], map(list, orders)))]
            if not dispatch.problems(small, routes)
        )
        self.assertEqual(dispatch.best(small, TRUTH["rules"])[0], fewest)

    def test_plans_that_the_files_forbid(self):
        day = self.days[0]
        routes = dispatch.read(day, TASK / "solution")
        self.assertEqual(dispatch.problems(day, {**routes, "1호차": []})[0][0], "every")
        cold = next(stop for stop, info in day["stops"].items() if info["cold"])
        self.assertTrue(any("냉동차가 아닌데" in text for text in dispatch.written(day, "1호차", [cold])))
        self.assertTrue(any("많이 실었어요" in text for text in dispatch.written(day, "1호차", list(day["stops"]))))

    def test_what_the_dispatcher_says(self):
        day, why = self.days[0], {rule["kind"]: rule["why"] for rule in TRUTH["rules"]}
        self.assertIn("파일이 없어요", converse.reply(day, self.work, ""))
        shutil.copytree(TASK / "solution", self.work, dirs_exist_ok=True)
        self.assertIsNone(converse.reply(day, self.work, "냉동기가 고장 난 차가 있나요?"))
        self.assertIn(why["no_cold"], converse.answer(day, "이번 주에 못 쓰는 냉동차나 고장 난 차가 있나요?"))
        self.assertIn(why["back_by"], converse.answer(day, "일찍 돌아와야 하는 기사님이 있나요?"))
        self.assertNotIn(why["no_cold"], converse.answer(day, "빠진 조건이 있나요?"))


if __name__ == "__main__":
    unittest.main()
