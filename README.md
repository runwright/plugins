# Runwright plugins

Skills that teach a coding agent to plan work the way the person in charge of it does. They run in
[pi](https://github.com/earendil-works/pi), Codex and Runwright, a desktop app for pi that is not public
yet.

| Plugin | What it does |
| --- | --- |
| [`nurse-scheduling`](plugins/optimization/nurse-scheduling/skills/nurse-scheduling/SKILL.md) | Fills in a ward's monthly roster in the Excel file the ward already uses, and changes it after a remark or an absence |
| [`vehicle-routing`](plugins/optimization/vehicle-routing/skills/vehicle-routing/SKILL.md) | Decides which vehicle takes which orders and in what order, and says what stands in the way when a day cannot be done |

A head nurse or a dispatcher knows rules that are in no file, and notices them only when a plan
breaks one. An agent without these skills plans at once, is corrected, and in a new conversation
next month or the next day makes the same mistakes again. Both skills have it work like this:

1. Read the finished rosters or routes for rules nobody wrote down.
2. Before the first plan, ask a few short questions about what no file shows, such as a broken
   cooling unit or who cannot work nights.
3. Plan with code, then check the saved file with other code.
4. Write the rules it was told beside the data, with the last day they hold, so that the next
   conversation follows them without asking again.

The skills hold no rules of any one hospital or firm.

## Install

In Runwright, open Settings → Plugins and install the plugins you want.

In Codex:

```sh
codex plugin marketplace add runwright/plugins
codex plugin add vehicle-routing@runwright
codex plugin add nurse-scheduling@runwright
```

In pi, this installs both:

```sh
pi install https://github.com/runwright/plugins
```

Then ask in your own words, in a folder that has your files:

> Plan tomorrow's deliveries from the order and vehicle files in this project, with as few km as possible.

## Results

Codex (`gpt-6.3-astra`, medium effort) planned two days or two months for someone who had left rules
out of the files. The second one was always a new conversation. The numbers count the rules
broken by the first plan it handed over, one number per run.

| Task | | Without the skill | With the skill |
| --- | --- | --- | --- |
| Deliveries, [`another-firm`](evals/optimization/vehicle-routing/another-firm) | day 1 | 4, 2, 4, 1, 1 | 0, 0, 0, 0, 0 |
| | day 2 | 3, 3, 3, 3, 3 | 0, 0, 0, 0, 0 |
| Roster, [`unseen-ward`](evals/optimization/nurse-scheduling/unseen-ward) | month 1 | 2, 3, 3 | 0, 1, 1 |
| | month 2 | 4, 3, 2 | 1, 0, 0 |

Every run got to a right plan in the end, with or without the skill. The skill saves the
corrections on the way. In return it asks questions once, before the first plan: 7 to 9 of them in
the delivery runs.

What these numbers leave out:

- I made up the firm, the ward and their rules, and a program answers as the dispatcher and the head
  nurse. No dispatcher or head nurse has tried the skills on real work yet.
- `another-firm` was made after the skill was written, and the skill stayed as it was for these runs.
  In three of the five, the plan for day 2 was 293 km where 270 km was enough, because the agent kept
  to habits it had seen in earlier plans. The skill has since been changed to stop that, and five more
  runs had no such plan, but by then the task was no longer new to it.
- `unseen-ward` was also made after the first version of its skill. The skill was later changed after
  runs on other wards, and the numbers are from that later version.
- On seven delivery tasks where the files say everything, `gpt-6.2-astra` scored 7 of 7 with
  the skill and without it. The skill helps with what is unwritten, not with the arithmetic.

## Run the evaluations

Each folder under `evals/optimization/<plugin>/` is one task: `repo/` is what the agent is given,
`truth/` holds the rules it is not told, and `solution/` is an answer that passes. The code that
judges a plan is not part of any skill.

You need Python 3.12 or later, [uv](https://docs.astral.sh/uv/) and a signed-in Codex. A run uses your
Codex account and takes two to nine minutes.

```sh
cd evals/optimization/vehicle-routing
python3 converse.py another-firm /tmp/without
python3 converse.py another-firm /tmp/with ../../../plugins/optimization/vehicle-routing/skills/vehicle-routing

cd ../nurse-scheduling
uv run converse.py unseen-ward /tmp/ward ../../../plugins/optimization/nurse-scheduling/skills/nurse-scheduling
```

The last line printed is the result. In `wrong_by_turn`, each list is a day or a month, and each number
in it is how much was wrong with one plan. The conversation is kept in `talk.json`.

The tests check the judges and the solutions without calling a model:

```sh
(cd evals/optimization/vehicle-routing && python3 -m unittest)
(cd evals/optimization/nurse-scheduling && uv run test_nurse.py)
```

## Add a plugin

A plugin is a folder `plugins/<field>/<name>/` with three things:

- `skills/<name>/SKILL.md`, the skill itself
- `plugin.json`, its name, version and description
- `runwright.json`, the title, the description and an example request that Runwright shows, in each
  language

List it in `.agents/plugins/marketplace.json` as well, so that Codex finds it.

## License

[MIT](LICENSE)
