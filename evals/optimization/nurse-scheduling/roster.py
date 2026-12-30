"""Reads a ward's Excel roster and finds what is wrong with it.

A task's truth/ward.json says where the cells are and which rules hold. Each ward writes its
roster its own way, so shifts are turned into D, E, N and O (off) as they are read. No solver is
used here. Messages are in Korean because the head nurse in converse.py says them.
"""

from datetime import date, timedelta

from openpyxl import load_workbook

NAMES = {"D": "데이", "E": "이브닝", "N": "나이트", "O": "휴무"}


def with_particle(name, after_consonant, after_vowel):
    return name + (after_consonant if (ord(name[-1]) - ord("가")) % 28 else after_vowel)


def day_name(ward, day):
    when = date.fromisoformat(ward["first"]) + timedelta(days=day)
    return f"{when.day}일({'월화수목금토일'[when.weekday()]})"


def read(ward, path):
    """The roster as {nurse: [shift for each day]}. A cell that holds none of the ward's codes is None."""
    sheet = load_workbook(path, data_only=True)[ward["sheet"]]
    top, left, across = ward["top"], ward["left"], ward["days"] == "across"
    grid = {}
    for name, line in ward["lines"].items():
        label = sheet.cell(line, ward["names_at"]) if across else sheet.cell(ward["names_at"], line)
        if str(label.value or "").strip() != name:
            raise ValueError(f"{name} is no longer at {label.coordinate}")
        cells = [
            sheet.cell(line, left + day) if across else sheet.cell(top + day, line) for day in range(ward["length"])
        ]
        grid[name] = [ward["codes"].get(str("" if cell.value is None else cell.value).strip()) for cell in cells]
    return grid


def problems(ward, grid):
    """Every broken rule, as (rule, what the head nurse says about it), the ward's written rules first."""
    found = []
    say = lambda rule, text: found.append((rule, text))
    length, history = ward["length"], ward["history"]
    at = lambda day: day_name(ward, day)

    for name, row in grid.items():
        if None in row:
            say("filled", f"{name} {at(row.index(None))} 칸이 비었거나 모르는 기호예요.")
    if found:
        return found

    for day in range(length):
        for shift, need in ward["need"][day].items():
            have = sum(row[day] == shift for row in grid.values())
            if have != need:
                say("staffing", f"{at(day)} {with_particle(NAMES[shift], '이', '가')} {have}명이에요. {need}명이어야 해요.")
        if senior := ward.get("senior"):
            for shift in ward["need"][day]:
                if not any(grid[name][day] == shift for name in senior):
                    say("senior", f"{at(day)} {NAMES[shift]}에 경력자가 없어요.")

    for name, row in grid.items():
        past = history[name]
        whole, start = past + row, len(past)
        for day in range(length):
            here = start + day
            if whole[here - 1] + whole[here] in ward["never_follow"]:
                say("follow", f"{name} {at(day)}: {NAMES[whole[here - 1]]} 다음 날 {NAMES[whole[here]]}는 안 돼요.")
            for rule, limit, shifts in (("work", ward["max_work"], "DEN"), ("nights", ward["max_nights"], "N")):
                if here >= limit and all(shift in shifts for shift in whole[here - limit : here + 1]):
                    say(rule, f"{name} {at(day)}: {'근무' if rule == 'work' else '나이트'}가 {limit}일 넘게 이어져요.")
            # A run of nights that ended has to be followed by the days off the ward gives.
            for back in range(1, ward["rest"] + 1):
                if whole[here] != "O" and whole[here - back] == "N" and whole[here - back + 1] != "N":
                    say("rest", f"{name} {at(day)}: 나이트가 끝나고 {ward['rest']}일을 못 쉬었어요.")
        # Leave and training are read as days off, so whoever has some needs that many more.
        leave = ward.get("leave", {}).get(name, 0)
        if row.count("O") - leave < ward["min_off"]:
            say("off", f"{name} 휴무가 {row.count('O') - leave}개예요. {ward['min_off']}개는 있어야 해요.")
        for day in ward["requests"].get(name, []):
            if row[day] != "O":
                say("request", f"{name} {at(day)} 신청 휴무가 빠졌어요.")
        for shift, days in ward.get("not_on", {}).get(name, {}).items():
            for day in days:
                if row[day] == shift:
                    say("not_on", f"{name} {at(day)}: 이때 {NAMES[shift]}는 안 돼요.")
        for day, shift in enumerate(ward.get("fixed", {}).get(name, "")):
            if row[day] != shift:
                say("fixed", f"{name} {at(day)}: 이미 지난 근무를 바꾸면 안 돼요.")
    return found + [(rule["id"], text) for rule in ward.get("unsaid", []) if (text := unsaid(ward, grid, rule))]


def unsaid(ward, grid, rule):
    """What the head nurse says on seeing a rule broken that was never written down, or None."""
    at = lambda day: day_name(ward, day)
    if rule["id"] == "apart":
        for day in range(ward["length"]):
            together = [name for name in rule["nurses"] if grid[name][day] == "N"]
            if len(together) > 1:
                first, second = together[:2]
                return f"{at(day)} 나이트에 {with_particle(first, '이랑', '랑')} {with_particle(second, '이', '가')} 같이 들어갔네요. {rule['why']}"
    if rule["id"] == "no_nights" and "N" in grid[rule["nurse"]]:
        return f"{rule['nurse']} 나이트가 들어갔네요. {rule['why']}"
    if rule["id"] == "weekend":
        for name, row in grid.items():
            if not any(row[day] == row[day + 1] == "O" for day in rule["saturdays"]):
                return f"{with_particle(name, '은', '는')} 주말을 통째로 쉬는 주가 한 번도 없네요. {rule['why']}"
    if rule["id"] == "even_nights":
        if far := spread(ward, grid, rule, lambda row: row.count("N")):
            (most, more), (least, fewer) = far
            return f"나이트가 {with_particle(most, '은', '는')} {more}개인데 {with_particle(least, '은', '는')} {fewer}개네요. {rule['why']}"
    if rule["id"] == "even_days_off":
        if far := spread(ward, grid, rule, lambda row: sum(row[day] == "O" for day in rule["days"])):
            (most, more), (least, fewer) = far
            return f"{rule['called']}에 {with_particle(most, '은', '는')} {more}일 쉬는데 {with_particle(least, '은', '는')} {fewer}일 쉬네요. {rule['why']}"
    if rule["id"] == "sequence":
        for name, row in grid.items():
            whole = "".join(ward["history"][name] + row)
            start = len(whole) - len(row)
            for day in range(ward["length"]):
                if whole[: start + day + 1].endswith(rule["never"]):
                    return f"{name} {at(day)}: {'-'.join(NAMES[shift] for shift in rule['never'])}로 이어지네요. {rule['why']}"
    if rule["id"] == "lone_day":
        for name, row in grid.items():
            whole = ward["history"][name][-2:] + row
            for day in range(ward["length"]):
                if whole[day] == whole[day + 2] == "O" and whole[day + 1] != "O" and day:
                    return f"{name} {at(day - 1)}: 쉬는 날 사이에 하루만 일하네요. {rule['why']}"
    if rule["id"] == "follows":
        for day in range(rule["until"]):
            if grid[rule["nurse"]][day] != grid[rule["mentor"]][day]:
                return f"{at(day)} {rule['nurse']} 근무가 {rule['mentor']}하고 다르네요. {rule['why']}"
    if rule["id"] == "long_rest":
        for name, row in grid.items():
            if "OOO" not in "".join(row):
                return f"{with_particle(name, '은', '는')} 사흘 이어서 쉬는 때가 없네요. {rule['why']}"
    if rule["id"] == "weekday_off":
        for day in rule["days"]:
            if grid[rule["nurse"]][day] in rule["shifts"]:
                return f"{rule['nurse']} {at(day)}에 {with_particle(NAMES[grid[rule['nurse']][day]], '이', '가')} 들어갔네요. {rule['why']}"
    if rule["id"] == "seniors_on":
        for day in rule["days"]:
            have = sum(grid[name][day] == rule["shift"] for name in rule["nurses"])
            if have < rule["least"]:
                return f"{at(day)} {NAMES[rule['shift']]}에 경력자가 {have}명이네요. {rule['why']}"
    if rule["id"] == "lone_night":
        for name, row in grid.items():
            whole = ward["history"][name][-1:] + row
            for day in range(1, ward["length"]):
                if whole[day] == "N" and whole[day - 1] != "N" and whole[day + 1] != "N":
                    return f"{name} {at(day - 1)}: 나이트가 하나만 있네요. {rule['why']}"
    if rule["id"] == "few_nights" and grid[rule["nurse"]].count("N") > rule["most"]:
        return f"{rule['nurse']} 나이트가 {grid[rule['nurse']].count('N')}개네요. {rule['why']}"
    if rule["id"] == "eve_of_request":
        for name, days in ward["requests"].items():
            for day in days:
                if day and grid[name][day - 1] == "N":
                    return f"{name} {at(day)} 휴무를 신청했는데 전날이 나이트네요. {rule['why']}"
    return None


def spread(ward, grid, rule, count):
    """The nurses with the most and the fewest, as (name, number) pairs, or None when they are close enough."""
    counts = {name: count(row) for name, row in grid.items() if name not in rule["except"]}
    most, least = max(counts, key=counts.get), min(counts, key=counts.get)
    return ((most, counts[most]), (least, counts[least])) if counts[most] - counts[least] > rule["gap"] else None


def changes(ward, grid):
    """How many shifts differ from the roster already given out, leaving out the nurse who is away."""
    given = ward["given"]
    return sum(
        grid[name][day] != given[name][day]
        for name in grid
        if name != ward["away"]
        for day in range(ward["length"])
    )
