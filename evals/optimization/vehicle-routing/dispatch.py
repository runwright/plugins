"""Reads a small firm's delivery files and judges a day's plan by its dispatcher's rules.

Nothing here uses a routing solver. A rule has the words the dispatcher uses for it, so what is
wrong can be said the way a dispatcher would say it.
"""

import csv
from pathlib import Path

DEPOT = "창고"
TOLERANCE = 1.03


def clock(text):
    hours, minutes = text.strip().split(":")
    return int(hours) * 60 + int(minutes)


def rows(path):
    with open(path, newline="", encoding="utf-8-sig") as file:
        return [{key.strip(): (value or "").strip() for key, value in row.items() if key} for row in csv.DictReader(file)]


def load(repo, truth, date):
    """What the files say, with what the dispatcher left out of them. `truth` holds the rules of the week."""
    repo = Path(repo)
    places = {row["거래처"]: row for row in rows(repo / "거래처.csv")}
    return {
        "date": date,
        "truth": truth,
        "stops": {
            row["거래처"]: {
                "kg": int(row["무게kg"]),
                "from": clock(places[row["거래처"]]["받는시간시작"]),
                "to": clock(places[row["거래처"]]["받는시간끝"]),
                "service": int(places[row["거래처"]]["하차분"]),
                "cold": places[row["거래처"]]["냉동"] == "O",
            }
            for row in rows(repo / "주문" / f"{date}.csv")
        },
        "vans": {
            row["차량"]: {
                "kg": int(row["적재kg"]),
                "start": clock(row["출발"]),
                "end": clock(row["복귀"]),
                "cold": row["냉동"] == "O",
            }
            for row in rows(repo / "차량.csv")
        },
        "travel": {(row["출발"], row["도착"]): (int(row["분"]), int(row["km"])) for row in rows(repo / "이동.csv")},
    }


def read(day, folder):
    """The routes in the plan that was saved, by van. The order is that of the column 순번."""
    path = Path(folder) / "배차" / f"{day['date']}.csv"
    if not path.exists():
        raise ValueError(f"배차/{day['date']}.csv 파일이 없어요.")
    try:
        lines = sorted(rows(path), key=lambda row: int(row["순번"]))
        routes = {van: [] for van in day["vans"]}
        for row in lines:
            if row["거래처"] != DEPOT:
                routes[row["차량"]].append(row["거래처"])
    except (KeyError, ValueError, UnicodeDecodeError) as problem:
        raise ValueError(f"배차 파일을 못 읽겠어요. 지난 배차와 같은 양식으로 해 주세요. ({problem})") from problem
    return routes


def drive(day, van, route):
    """The arrival at each stop, the return and the km of a route."""
    now, km, here, arrivals = day["vans"][van]["start"], 0, DEPOT, []
    for stop in route:
        minutes, more = day["travel"][here, stop]
        now, km, here = max(now + minutes, day["stops"][stop]["from"]), km + more, stop
        arrivals.append(now)
        now += day["stops"][stop]["service"]
    if route:
        minutes, more = day["travel"][here, DEPOT]
        now, km = now + minutes, km + more
    return arrivals, now, km


def rules(day):
    """The unsaid rules that hold on this day. One with `until` is over after that date."""
    return [rule for rule in day["truth"]["rules"] if day["date"] <= rule.get("until", day["date"])]


def breaks(day, van, route, rule):
    """Whether a route breaks a rule that is not in the files."""
    kind = rule["kind"]
    if kind == "only":
        return any(stop in rule["stops"] and van != rule["van"] for stop in route)
    if kind == "first":
        return rule["stop"] in route[1:]
    if kind == "apart":
        return set(rule["stops"]) <= set(route)
    if kind == "no_cold":
        return van == rule["van"] and any(day["stops"][stop]["cold"] for stop in route)
    if kind == "back_by":
        return van == rule["van"] and bool(route) and drive(day, van, route)[1] > clock(rule["time"])
    if kind == "last":
        return rule["stop"] in route[:-1]
    if kind == "together":
        return set(rule["stops"]) <= set(day["stops"]) and len(set(rule["stops"]) & set(route)) == 1
    if kind == "never":
        return van == rule["van"] and rule["stop"] in route
    if kind == "most_stops":
        return van == rule["van"] and len(route) > rule["most"]
    if kind == "off":
        return van == rule["van"] and bool(route)
    raise ValueError(kind)


def written(day, van, route):
    """What a route breaks of the rules that are in the files."""
    wrong, info = [], day["vans"][van]
    if sum(day["stops"][stop]["kg"] for stop in route) > info["kg"]:
        wrong.append(f"{van}에 {info['kg']}kg보다 많이 실었어요.")
    if not info["cold"] and any(day["stops"][stop]["cold"] for stop in route):
        wrong.append(f"{van}는 냉동차가 아닌데 냉동 거래처가 들어 있어요.")
    arrivals, back, _ = drive(day, van, route)
    late = [stop for stop, time in zip(route, arrivals) if time > day["stops"][stop]["to"]]
    if late:
        wrong.append(f"{van}가 {late[0]}에 받는 시간보다 늦게 도착해요.")
    if back > info["end"]:
        wrong.append(f"{van}가 복귀 시간보다 늦게 들어와요.")
    return wrong


def problems(day, routes):
    """Everything wrong with a plan, as (rule, text), the rules nobody wrote down last but one."""
    planned = [stop for route in routes.values() for stop in route]
    if sorted(planned) != sorted(day["stops"]):
        off = sorted(set(day["stops"]) ^ set(planned)) or sorted({stop for stop in planned if planned.count(stop) > 1})
        return [("every", f"주문이 한 번씩 다 들어가야 하는데 {', '.join(off)} 쪽이 안 맞아요.")]
    wrong = [("written", text) for van, route in routes.items() for text in written(day, van, route)]
    for rule in rules(day):
        if any(breaks(day, van, route, rule) for van, route in routes.items()):
            wrong.append((rule["kind"], rule["why"]))
    km, best = sum(drive(day, van, route)[2] for van, route in routes.items()), day["truth"]["best_km"][day["date"]]
    if not wrong and km > best * TOLERANCE:
        wrong.append(("km", f"총 {km}km인데 더 짧게 돌 수 있을 것 같아요."))
    return wrong


def best(day, unsaid):
    """The fewest km that keep the files' rules and these, by an exact search, with the routes."""
    stops = list(day["stops"])
    everything = (1 << len(stops)) - 1
    reached = {0: (0, {})}
    for van, info in day["vans"].items():
        mine = [rule for rule in unsaid if rule.get("van") == van]
        end = min([info["end"], *(clock(rule["time"]) for rule in mine if rule["kind"] == "back_by")])
        cold = info["cold"] and not any(rule["kind"] == "no_cold" for rule in mine)
        shut = {stop for rule in unsaid if rule["kind"] == "only" and rule["van"] != van for stop in rule["stops"]}
        shut |= {rule["stop"] for rule in mine if rule["kind"] == "never"}
        most = min([len(stops), *(rule["most"] for rule in mine if rule["kind"] == "most_stops"), *(0 for rule in mine if rule["kind"] == "off")])
        final = {rule["stop"] for rule in unsaid if rule["kind"] == "last"}
        first = {rule["stop"] for rule in unsaid if rule["kind"] == "first"}
        apart = [sum(1 << stops.index(stop) for stop in rule["stops"] if stop in stops) for rule in unsaid if rule["kind"] == "apart" and set(rule["stops"]) <= set(stops)]
        together = [sum(1 << stops.index(stop) for stop in rule["stops"]) for rule in unsaid if rule["kind"] == "together" and set(rule["stops"]) <= set(stops)]
        usable = [i for i, stop in enumerate(stops) if stop not in shut and (cold or not day["stops"][stop]["cold"])]
        # Per set and last stop, the (time, km, route) that no other beats on both time and km.
        labels, costs = {(0, None): [(info["start"], 0, ())]}, {0: (0, ())}
        layer = [(0, None)]
        while layer:
            grown = {}
            for mask, last in layer:
                here = DEPOT if last is None else stops[last]
                if here in final or mask.bit_count() >= most:
                    continue
                for i in usable:
                    more = mask | 1 << i
                    if more == mask or (mask and stops[i] in first) or any(more & pair == pair for pair in apart):
                        continue
                    if sum(day["stops"][stops[k]]["kg"] for k in range(len(stops)) if more >> k & 1) > info["kg"]:
                        continue
                    minutes, km = day["travel"][here, stops[i]]
                    for time, sofar, route in labels[mask, last]:
                        arrival = max(time + minutes, day["stops"][stops[i]]["from"])
                        if arrival > day["stops"][stops[i]]["to"]:
                            continue
                        new = (arrival + day["stops"][stops[i]]["service"], sofar + km, (*route, stops[i]))
                        kept = grown.setdefault((more, i), [])
                        if not any(a <= new[0] and b <= new[1] for a, b, _ in kept):
                            kept[:] = [p for p in kept if not (new[0] <= p[0] and new[1] <= p[1])] + [new]
            for (mask, last), found in grown.items():
                if any(mask & pair not in (0, pair) for pair in together):
                    continue
                minutes, km = day["travel"][stops[last], DEPOT]
                for time, sofar, route in found:
                    if time + minutes <= end and (mask not in costs or sofar + km < costs[mask][0]):
                        costs[mask] = (sofar + km, route)
            labels, layer = grown, list(grown)
        after = {}
        for done, (km, routes) in reached.items():
            for mask, (more, route) in costs.items():
                if not done & mask and (done | mask not in after or km + more < after[done | mask][0]):
                    after[done | mask] = (km + more, {**routes, van: list(route)})
        reached = after
    return reached.get(everything)
