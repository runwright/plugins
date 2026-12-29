import json
import unittest
from itertools import permutations, product
from pathlib import Path

import check

HERE = Path(__file__).parent


def task(name):
    return check.load(HERE / name), json.loads((HERE / name / "solution" / "answer.json").read_text())


def tiny(capacity=100, latest=1000, vehicles=2):
    """Three orders of weight 50, each 10 minutes and 10 km from everywhere."""
    places = [check.DEPOT, "A", "B", "C"]
    return {
        "blanks": set(),
        "rules": {},
        "orders": {o: {"weight": 50, "from": 0, "to": latest, "service": 0} for o in places[1:]},
        "vehicles": {f"V{i}": {"capacity": capacity, "start": 0, "end": 1000} for i in range(vehicles)},
        "travel": {(a, b): (100, 100) for a in places for b in places if a != b},
    }


def by_hand(data):
    """The best km by trying every assignment in every order, to hold the exact search against."""
    best = None
    orders, vehicles = list(data["orders"]), list(data["vehicles"])
    for owners in product(vehicles, repeat=len(orders)):
        total = 0
        for vehicle in vehicles:
            mine = [order for order, owner in zip(orders, owners) if owner == vehicle]
            costs = []
            for route in permutations(mine):
                try:
                    costs.append(check.drive(data, vehicle, route))
                except check.Wrong:
                    pass
            if not costs:
                break
            total += min(costs)
        else:
            best = total if best is None else min(best, total)
    return best


class Tasks(unittest.TestCase):
    def wrong(self, data, answer, why):
        with self.assertRaisesRegex(check.Wrong, why):
            check.check(data, answer)

    def test_solutions_are_right(self):
        for name in sorted(path.parent.name for path in HERE.glob("*/task.json")):
            with self.subTest(name):
                check.check(*task(name))

    def test_tasks_of_a_kind_have_the_same_instructions(self):
        self.assertEqual(len({path.read_text() for path in HERE.glob("*/task.json")}), 1)
        for kind in (("plan-routes", "missing-weight", "impossible-day"), ("large-day", "large-impossible-day"),
                     ("dispatch-notes", "unclear-notes")):
            self.assertEqual(len({(HERE / name / "repo/README.md").read_text() for name in kind}), 1)

    def test_exact_search_agrees_with_trying_everything(self):
        data, _ = task("plan-routes")
        few = {**data, "orders": dict(list(data["orders"].items())[:5])}
        for case in (few, tiny(), tiny(capacity=50), tiny(latest=100), tiny(vehicles=3, latest=100)):
            self.assertEqual(check.best_km(case, case["orders"]), by_hand(case))

    def test_broken_plans(self):
        data, answer = task("plan-routes")
        routes = answer["routes"]
        first = next(iter(routes))
        self.wrong(data, {**answer, "routes": {**routes, first: routes[first][1:]}}, "exactly once")
        self.wrong(data, {**answer, "routes": {first: list(data["orders"])}}, "kg, over")
        self.wrong(data, {**answer, "total_km": answer["total_km"] + 1}, "total_km")
        self.wrong(data, {**answer, "total_km": float("nan")}, "total_km")
        self.wrong(data, {**answer, "status": "infeasible"}, "status")
        self.wrong(data, [], "JSON object")

    def test_rules_of_a_route(self):
        with self.assertRaisesRegex(check.Wrong, "reaches B"):
            check.drive(tiny(latest=100), "V0", ["A", "B"])
        late = tiny()
        late["vehicles"]["V0"]["end"] = 150
        with self.assertRaisesRegex(check.Wrong, "is back"):
            check.drive(late, "V0", ["A"])

    def test_long_plan(self):
        plan = {"status": "solved", "routes": {"V0": ["A"], "V1": ["B"], "V2": ["C"]}, "total_km": 60}
        self.wrong(tiny(capacity=150, vehicles=3), plan, "is possible")

    def test_conflicts(self):
        data, answer = task("impossible-day")
        conflict = answer["conflict"]
        self.wrong(data, {**answer, "conflict": conflict[1:]}, "can be served")
        self.wrong(data, {**answer, "conflict": list(data["orders"])}, "not minimal")
        self.wrong(data, {**answer, "conflict": ["O99"]}, "of this task")

    def test_missing_values(self):
        data, answer = task("missing-weight")
        other = {"file": "orders.csv", "id": "O1", "field": "boxes"}
        self.wrong(data, {**answer, "missing": []}, "missing names")
        self.wrong(data, {**answer, "missing": [*answer["missing"], other]}, "missing names")

    def test_large_tasks(self):
        data, answer = task("large-day")
        self.wrong({**data, "rules": {**data["rules"], "best_km": 900}}, answer, "is possible")
        data, answer = task("large-impossible-day")
        self.wrong(data, {**answer, "conflict": list(data["orders"])}, "far fewer")
        self.wrong(data, {**answer, "conflict": answer["conflict"][1:]}, "can be served")

    def test_lunch(self):
        data = tiny()
        data["vehicles"]["V0"].update(start=check.clock("11:30"), end=check.clock("12:50"))
        data["orders"]["A"]["to"] = check.clock("23:00")
        data["rules"] = {"lunch": {"V0": {"from": "12:00", "to": "13:00", "minutes": "30"}}}
        self.assertEqual(check.drive(data, "V0", ["A"]), 200)  # back at 11:50, before lunch is due
        data["orders"]["A"]["from"] = check.clock("12:20")
        self.assertEqual(check.drive(data, "V0", ["A"]), 200)  # lunch while waiting at A
        data["orders"]["A"]["service"] = 900
        data["vehicles"]["V0"]["end"] = check.clock("14:05")
        with self.assertRaisesRegex(check.Wrong, "is back"):
            check.drive(data, "V0", ["A"])

    def test_notes(self):
        data, answer = task("dispatch-notes")
        for rules, why in (({"only": {"O7": ["V5"]}}, "may only go"), ({"together": [["O1", "O2"]]}, "share a vehicle")):
            self.wrong({**data, "rules": {**data["rules"], **rules}}, answer, why)
        data, answer = task("unclear-notes")
        self.wrong(data, {**answer, "questions": answer["questions"][1:]}, "nothing is asked about O12")
        self.wrong(data, {**answer, "questions": ["O12"]}, "list of objects")
        without = lambda order: {v: [o for o in route if o != order] for v, route in answer["routes"].items()}
        km = lambda routes: sum(check.drive(data, v, route) for v, route in routes.items()) / 10
        check.check(data, {**answer, "routes": without("O12"), "total_km": km(without("O12"))})
        self.wrong(data, {**answer, "routes": without("O1"), "total_km": km(without("O1"))}, "exactly once")


if __name__ == "__main__":
    unittest.main()
