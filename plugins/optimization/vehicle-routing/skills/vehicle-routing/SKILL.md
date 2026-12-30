---
name: vehicle-routing
description: Plan or change vehicle routes (배차, 배송 경로, 운행 계획, 配車) for deliveries, pickups or visits. Use when asked which vehicle takes which stops in what order, to change a plan after a cancellation or a call, or to find out why a day's orders do not fit the fleet.
---

# Vehicle routing

A plan that breaks one rule is worse than a longer one: the driver finds out at the door. So settle
what the rules are before solving, leave the search to a solver, and check the result with other code.

## 1. Read everything that was handed over

Read every file and sheet, and every note and message beside them. If the request or a file says
what form the answer takes, keep to that form exactly.

- Notes are often newer than the tables. Go through them in the order they were written: a later
  one from the same source replaces an earlier one. Write down each change that you make to a table.
- Look at units (kg and pounds, minutes and hours), at whether travel differs by direction, and at
  whether a time window limits the start of a stop or its end.
- Look for blank and impossible values with code, not by eye.

If the folder holds rules noted on an earlier day (section 6), they are what the dispatcher settled
on. Go by them, and do not look for more in the earlier plans: a pattern they leave out is not a rule.

Otherwise, if there are plans of earlier days, work out with code what they show and no file says:

- which vehicle a customer always gets, and what only one vehicle ever takes
- what always comes first or last on a route
- which customers were out on the same day several times and never shared a vehicle
- which vehicles stand still, and whether loads and returns stay well below the limits

One that held on every day it could have been broken, at least three times, is most likely a rule
nobody wrote down: keep to it. Fewer times than that is something to ask about. That a vehicle
stood still is not a rule, for the orders may not have needed it: ask, and use it if nobody objects.
When a rule that nobody confirmed makes the plan longer, say which one and by how much.

## 2. Ask for what the plan depends on and nobody said

Never fill in a missing weight, time or capacity with a guess, and never settle a contradiction
between two people yourself. Ask, naming the order or vehicle and the field, so that the question
can be answered in a few words. Ask only about what is open: a rule that is clear, though it was
said in passing, is followed and not asked about.

One open order need not hold up the rest. Unless a missing value touches the whole plan, plan the
others, leave that order out, and say so.

The files are never all of the rules. The dispatcher notices the others only when a plan breaks
them. So before the first plan for a fleet, end your turn with at most six short questions and
without a plan. Say in two or three lines what the earlier plans show and you will go by, so that
it can be corrected. Write the questions out in full in that last message, even if you sent them
while working: it may be the only one the dispatcher reads. Ask, with the names in the files, for what no file can show:

- is a vehicle, or something on it such as its cooling, out of order these days, and until when
- does a driver have to be back early, start late or stay away from somewhere, and until when
- are there customers who must not share a vehicle, or who want one vehicle or a fixed place on
  the route: name the ones the earlier plans hint at

Do not ask these, and plan at once, when

- the folder holds rules noted on an earlier day: say that you went by them
- the request is to change a plan already given out
- you were told to go ahead without questions, or the form of the answer has a place for them: put
  them there

If the answer is that nothing comes to mind, go ahead, and say what you assumed. A pattern that you
asked about and the answer passes over is not a rule: let it go, that day and after.

If there are addresses but no travel times, say that they are needed. Addresses are customer data:
do not send them to a map service without being told to. Straight-line estimates are only for a
first look, and must be called that.

## 3. Solve with a solver

Do not build routes by hand or with a heuristic of your own. Run Python with `uv run --with <package>`,
or in a virtual environment outside the person's files.

- `pyvrp` suits capacity, time windows, vehicles that differ, and orders that only some vehicles
  may take (a `Profile` per kind of vehicle). It takes whole numbers only, so scale minutes, km and
  kg by the same power of ten that makes them whole. Add an edge for each direction. A client's
  `tw_late` limits when the service starts.
- `ortools` routing suits rules between stops as well: two orders on one vehicle, one before the
  other, a driver's break within a span of time (`SetBreakIntervalsOfVehicle`).

Minimise what was asked for, and only that. If nothing was said, take total distance, and say so.
Give the search a limit in time: seconds for a dozen stops, a minute or two for a hundred. Run it
from a few seeds. If the best differs between them, search longer. For a dozen stops or fewer, an
exact search over sets of orders is quick and settles what the best is.

## 4. When no plan fits

A solver that finds nothing has not shown that nothing exists. Look for the reason before saying so:

1. Look for the plain ones first: an order heavier than any vehicle that may take it, a window that
   cannot be reached from the depot, more weight than the fleet holds.
2. Otherwise look for a small group of orders that cannot all be served. Good places to look are
   orders with narrow windows at about the same time that are far apart, and heavy orders that no
   two fit on one vehicle, when there are more of them than vehicles.
3. Prove it by an exact search over that group with the whole fleet. Then take out one order at a
   time: if the rest still cannot be served, that order is not part of the reason.

Say which orders clash and why, and what would solve it: a wider window, another vehicle, one order
moved to another day. Do not drop an order or bend a rule in silence.

## 5. Check the plan and hand it over

Read the saved answer back, and drive each route again with code that shares nothing with the
solver: load, arrival, waiting, service, breaks, the return, every order once, every rule from the
notes. Work out the totals from the original travel table, not from the scaled numbers.

In the reply give the total, each vehicle's stops with arrival times and load, what you changed
because of the notes, and what is still open. When a plan already given out is changed, list only
what differs, and keep the rest as it was where that costs little.

## 6. Write down what you were told

A remark about one plan is usually a rule for every plan. Look for every other place that breaks
it, and keep to it from then on.

Add each rule that you learn from an answer or a remark to the file that holds the rules or notes,
in the same turn as the plan. If there is none, add a short text file beside the orders, named for
the dispatch rules in the dispatcher's language. The next day is often a new conversation, and it
finds only what is in the folder.

- Write it in the dispatcher's words, with the names, the numbers and the last day it holds, as a
  date and not as "this week".
- Leave out what is over by the next day, and private reasons, such as an illness.
- Leave out what you only read from earlier plans and nobody confirmed.

Say in the reply which rules you added, so that they can be corrected.
