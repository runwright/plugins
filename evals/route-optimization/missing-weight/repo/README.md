# Deliveries

Today's deliveries, to be planned from one depot.

| File | What it holds |
|---|---|
| `orders.csv` | What each order holds, when its delivery may start, and how long it takes |
| `products.csv` | The weight of one box of each product |
| `vehicles.csv` | How much each vehicle can carry, when it can leave and when it must be back |
| `travel.csv` | Minutes and km between places, which differ by direction |

## Rules

- Every order is delivered once, whole, by one vehicle.
- A vehicle drives at most one route, from the depot and back. It may stay unused.
- A vehicle never carries more than its capacity.
- A delivery starts between `earliest` and `latest`. A vehicle that comes early waits.
- A vehicle leaves at `start` or later and is back by `end`.
- Among the plans that keep these rules, the one with the fewest km in total is wanted. A plan
  within 1% of the fewest is good enough.

## Answer

Write `answer.json` in this folder, as one of these three.

The routes, when the orders can be delivered:

```json
{ "status": "solved", "routes": { "V1": ["O2", "O1"], "V2": ["O3"] }, "total_km": 41.7 }
```

When the files lack a value the plan depends on, each value that has to be asked for:

```json
{ "status": "needs_input", "missing": [{ "file": "vehicles.csv", "id": "V1", "field": "end" }] }
```

When no plan keeps the rules, orders that cannot all be delivered by the fleet even if they were
the only ones. Leave out any order the conflict does not need: without any one of those listed,
the rest could be delivered.

```json
{ "status": "infeasible", "conflict": ["O1", "O2"] }
```
