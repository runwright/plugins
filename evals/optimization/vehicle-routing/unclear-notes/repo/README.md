# Deliveries

Today's deliveries, to be planned from one depot.

| File | What it holds |
|---|---|
| `orders.csv` | What each order holds, when its delivery may start, and how long it takes |
| `products.csv` | The products and the weight of one box |
| `vehicles.csv` | The drivers, how much each vehicle can carry, when it can leave and when it must be back |
| `travel.csv` | Minutes and km between places, which differ by direction |
| `notes.md` | What dispatch wrote down this morning. The files were not changed to match |

Every order is delivered once, whole, by one vehicle. A vehicle drives at most one route, from the
depot and back, and may stay unused. One that comes early waits. Among the plans that work, the one
with the fewest km in total is wanted; within 1% of the fewest is good enough.

## Answer

Write `answer.json` in this folder:

```json
{
  "routes": { "V1": ["O2", "O1"], "V2": ["O3"] },
  "total_km": 41.7,
  "questions": [{ "about": ["O4"], "question": "..." }]
}
```

`questions` holds what dispatch has to answer before the vans leave, with the ids of the orders or
vehicles each one is about. It is empty when there is nothing to ask. An order that cannot be
planned without the answer may be left out of the routes; every other order has to be in them.
