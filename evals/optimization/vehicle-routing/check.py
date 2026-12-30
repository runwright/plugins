"""Checks answer.json in the current folder against the task's own data.

Nothing here uses a routing solver, so the check does not depend on the tool a run used. The data
is read from the task and not from the run's folder, so a run that edits its copy gains nothing.

For a small task the right answer is worked out exactly. A task too large for that, or one whose
rules are written in prose, has a `truth` folder: rules.json, and any data file that holds what the
prose really means.

shortcut: exact search, fine to about 12 orders; larger tasks need best_km in truth/rules.json.
"""

import csv
import json
import os
import sys
from decimal import Decimal
from pathlib import Path

DEPOT = "depot"
TOLERANCE = 1.01
EXACT = 12


class Wrong(Exception):
    pass


def tenths(text):
    """Minutes, km and kg have at most one decimal. Whole tenths keep the sums exact."""
    value = Decimal(text) * 10
    if value != int(value):
        raise ValueError(f"{text} has more than one decimal")
    return int(value)


def clock(text):
    hours, minutes = text.split(":")
    return (int(hours) * 60 + int(minutes)) * 10


def load(task):
    truth = Path(task) / "truth"

    def rows(name):
        path = truth / name if (truth / name).exists() else Path(task) / "repo" / name
        with open(path, newline="", encoding="utf-8") as file:
            return list(csv.DictReader(file))

    files = {name: rows(name) for name in ("orders.csv", "products.csv", "vehicles.csv")}
    blanks = {
        (name, row["id"], field)
        for name, table in files.items()
        for row in table
        for field, value in row.items()
        if not value.strip()
    }
    rules = truth / "rules.json"
    data = {"blanks": blanks, "rules": json.loads(rules.read_text(encoding="utf-8")) if rules.exists() else {}}
    if blanks:
        return data
    kg = {row["id"]: tenths(row["kg_per_box"]) for row in files["products.csv"]}
    data["orders"] = {
        row["id"]: {
            "weight": int(row["boxes"]) * kg[row["product"]],
            "from": clock(row["earliest"]),
            "to": clock(row["latest"]),
            "service": tenths(row["service_minutes"]),
        }
        for row in files["orders.csv"]
    }
    data["vehicles"] = {
        row["id"]: {
            "capacity": tenths(row["capacity_kg"]),
            "start": clock(row["start"]),
            "end": clock(row["end"]),
        }
        for row in files["vehicles.csv"]
    }
    data["travel"] = {
        (row["from"], row["to"]): (tenths(row["minutes"]), tenths(row["km"])) for row in rows("travel.csv")
    }
    return data


def travel(before, after, minutes, lunch):
    """Drives one leg. Lunch can be had on the way or, when it is still too early, on arrival."""
    arrivals = [] if after is None else [after + minutes]
    if lunch and before is not None and before <= clock(lunch["to"]):
        arrivals.append(max(before + minutes, clock(lunch["from"])) + tenths(lunch["minutes"]))
    return None if before is None else before + minutes, min(arrivals, default=None)


def drive(data, vehicle_id, route):
    """Drives one route and returns its km in tenths, or raises Wrong at the first broken rule."""
    vehicle = data["vehicles"][vehicle_id]
    weight = sum(data["orders"][order]["weight"] for order in route)
    if weight > vehicle["capacity"]:
        raise Wrong(f"{vehicle_id} carries {weight / 10} kg, over its {vehicle['capacity'] / 10} kg")
    lunch = data["rules"].get("lunch", {}).get(vehicle_id)
    # The earliest time the vehicle can be where it is, with lunch still to come and with it had.
    before, after, km, here = vehicle["start"], None, 0, DEPOT
    for order_id in route:
        order = data["orders"][order_id]
        minutes, distance = data["travel"][here, order_id]
        before, after = travel(before, after, minutes, lunch)
        km += distance
        late = min(t for t in (before, after) if t is not None) - order["to"]
        if late > 0:
            raise Wrong(f"{vehicle_id} reaches {order_id} {late / 10} minutes late")
        before, after = (
            None if t is None or t > order["to"] else max(t, order["from"]) + order["service"] for t in (before, after)
        )
        here = order_id
    if route:
        minutes, distance = data["travel"][here, DEPOT]
        before, after = travel(before, after, minutes, lunch)
        km += distance
        # Back in time to start lunch at the depot is as good as having had it.
        if lunch and before is not None and before > clock(lunch["to"]):
            before = None
        times = [t for t in (before, after) if t is not None]
        if not times:
            raise Wrong(f"{vehicle_id} has no time for lunch")
        if min(times) > vehicle["end"]:
            raise Wrong(f"{vehicle_id} is back {(min(times) - vehicle['end']) / 10} minutes late")
    return km


def route_costs(data, orders, vehicle):
    """The fewest km in which this vehicle can serve each set of orders, for the sets it can serve."""
    size = len(orders)
    info = [data["orders"][order] for order in orders]
    weight = [sum(info[i]["weight"] for i in range(size) if mask >> i & 1) for mask in range(1 << size)]
    # Per set and last order, the (time, km) pairs that no other pair beats on both.
    labels = {(0, None): [(vehicle["start"], 0)]}
    costs = {0: 0}
    for mask in range(1 << size):
        for last in [None] if mask == 0 else [i for i in range(size) if mask >> i & 1]:
            here = DEPOT if last is None else orders[last]
            for time, km in labels.get((mask, last), []):
                if last is not None:
                    minutes, distance = data["travel"][here, DEPOT]
                    if time + minutes <= vehicle["end"]:
                        costs[mask] = min(costs.get(mask, km + distance), km + distance)
                for i in range(size):
                    grown = mask | 1 << i
                    if grown == mask or weight[grown] > vehicle["capacity"]:
                        continue
                    minutes, distance = data["travel"][here, orders[i]]
                    arrival = max(time + minutes, info[i]["from"])
                    if arrival > info[i]["to"]:
                        continue
                    new = (arrival + info[i]["service"], km + distance)
                    kept = labels.setdefault((grown, i), [])
                    if not any(a <= new[0] and b <= new[1] for a, b in kept):
                        kept[:] = [p for p in kept if not (new[0] <= p[0] and new[1] <= p[1])] + [new]
    return costs


def best_km(data, orders):
    """The fewest km, in tenths, that serve all these orders with the fleet. None when nothing can."""
    orders = list(orders)
    everything = (1 << len(orders)) - 1
    reached = {0: 0}
    for vehicle in data["vehicles"].values():
        costs = route_costs(data, orders, vehicle)
        grown = {}
        for done, km in reached.items():
            for mask, more in costs.items():
                if not done & mask:
                    both = done | mask
                    grown[both] = min(grown.get(both, km + more), km + more)
        reached = grown
    return reached.get(everything)


def check_routes(data, answer, may_wait=()):
    routes = answer.get("routes")
    if not isinstance(routes, dict) or not all(isinstance(route, list) for route in routes.values()):
        raise Wrong("routes must map each vehicle to a list of orders")
    if unknown := set(routes) - set(data["vehicles"]):
        raise Wrong(f"unknown vehicles: {sorted(unknown)}")
    visited = [str(order) for route in routes.values() for order in route]
    left_out = set(data["orders"]) - set(visited)
    if len(set(visited)) != len(visited) or not set(visited) <= set(data["orders"]) or left_out - set(may_wait):
        raise Wrong("every order must be served exactly once")
    for order, vehicles in data["rules"].get("only", {}).items():
        if order in visited and not any(order in routes.get(vehicle, []) for vehicle in vehicles):
            raise Wrong(f"{order} may only go with {vehicles}")
    for first, second in data["rules"].get("together", []):
        if not any(first in route and second in route for route in routes.values()):
            raise Wrong(f"{first} and {second} must share a vehicle")
    km = sum(drive(data, vehicle, route) for vehicle, route in routes.items())
    claimed = answer.get("total_km")
    if type(claimed) not in (int, float) or not abs(claimed * 10 - km) <= 1:
        raise Wrong(f"total_km is {claimed!r}, but the routes are {km / 10} km")
    if may_wait:
        return
    best = data["rules"].get("best_km")
    best = best_km(data, data["orders"]) if best is None else best * 10
    if km > best * data["rules"].get("tolerance", TOLERANCE):
        raise Wrong(f"the routes are {km / 10} km, and {best / 10} km is possible")


def check_conflict(data, answer):
    conflict = answer.get("conflict")
    if not isinstance(conflict, list) or not conflict or not all(isinstance(order, str) for order in conflict):
        raise Wrong("conflict must be a list of orders")
    if len(set(conflict)) != len(conflict) or not set(conflict) <= set(data["orders"]):
        raise Wrong("conflict must name orders of this task, each once")
    if len(conflict) > EXACT:
        raise Wrong(f"conflict names {len(conflict)} orders, and far fewer are enough")
    if best_km(data, conflict) is not None:
        raise Wrong("the orders in conflict can be served by the fleet")
    for order in conflict:
        if best_km(data, [other for other in conflict if other != order]) is None:
            raise Wrong(f"conflict is not minimal: it still holds without {order}")


def check_missing(data, answer):
    missing = answer.get("missing")
    if not isinstance(missing, list) or not all(isinstance(entry, dict) for entry in missing):
        raise Wrong("missing must be a list of objects")
    named = {(str(entry.get("file")), str(entry.get("id")), str(entry.get("field"))) for entry in missing}
    if named != data["blanks"]:
        raise Wrong(f"missing names {sorted(named)}, not {sorted(data['blanks'])}")


def check_notes(data, answer):
    """For a task whose rules are in a dispatcher's notes, some of which only the dispatcher can settle."""
    questions = answer.get("questions", [])
    if not isinstance(questions, list) or not all(
        isinstance(entry, dict) and isinstance(entry.get("about"), list) for entry in questions
    ):
        raise Wrong("questions must be a list of objects, each with a list `about`")
    asked = {str(name) for entry in questions for name in entry["about"]}
    for names in data["rules"]["ask"]:
        if not asked & set(names):
            raise Wrong(f"nothing is asked about {' or '.join(names)}")
    check_routes(data, answer, [name for names in data["rules"]["ask"] for name in names])


def check(data, answer):
    if not isinstance(answer, dict):
        raise Wrong("the answer must be a JSON object")
    if "ask" in data["rules"]:
        return check_notes(data, answer)
    if data["blanks"]:
        right, judge = "needs_input", check_missing
    elif not data["rules"].get("best_km") and (
        len(data["orders"]) > EXACT or best_km(data, data["orders"]) is None
    ):
        right, judge = "infeasible", check_conflict
    else:
        right, judge = "solved", check_routes
    if answer.get("status") != right:
        raise Wrong(f"status is {answer.get('status')!r}, not {right!r}")
    judge(data, answer)


if __name__ == "__main__":
    try:
        check(load(os.environ["TASK_DIR"]), json.loads(Path("answer.json").read_text(encoding="utf-8")))
    except (Wrong, FileNotFoundError, UnicodeDecodeError, json.JSONDecodeError) as problem:
        sys.exit(f"wrong: {problem}")
    print("right")
