# Smart OPD Queue System

A smart queue for the outpatient department (OPD) of a government hospital in Pakistan.

In a busy OPD, patients stand in separate lines for the parchi counter, the doctor, the lab and the pharmacy. Everyone is served in strict arrival order, so a serious case can wait behind a routine follow up, one doctor's room overflows while another sits empty, and nobody knows how long they will wait.

This system gives every patient a token, lets a triage nurse set the urgency, and lets the doctor press **Call next**. A scheduling engine, built on a binary heap written from scratch, decides who goes in. The waiting hall screen updates the instant a patient is called.

The nurse decides how urgent a patient is. The software only orders the queue.

This repository holds the queue engine and the backend. The simulator, the planning algorithms and the screens plug into it (see [Working with the other modules](#working-with-the-other-modules)).

## Zaynab Shahid: queue engine and backend

Zaynab Shahid owns `engine/` and `backend/`: the data structure that holds waiting patients, the rules that decide who goes next, and the server that connects every other module to the screens.

**Algorithms**
- A binary min heap written from scratch, with insert, extract min, peek, heapify and removal by id, and unit tests for each.
- Five scheduling strategies behind one `Scheduler` interface: FCFS, SJF, priority, priority with aging, and Smith's rule.
- The aging rule, kept at O(log n) per operation by turning the time dependent priority into a fixed heap key (derivation below).
- A benchmark of the heap against an unsorted list and a sorted array from 100 to 100,000 patients, plotted against O(log n), O(n) and O(1).

**System**
- Every endpoint in the API table, backed by SQLite for patients, doctors, tokens and follow up bookings.
- The live queue held in memory through the `Scheduler` interface, one queue per department, rebuilt from the database after a restart.
- A WebSocket feed so the waiting hall screen updates the moment a doctor presses Call next.
- Estimated waiting time for every patient, worked out with a heap over the doctors' free times.
- Hooks for the other modules: `/simulate`, `/bottleneck` and `/followups` use `simulator/` and `planning/` as soon as they exist, and fall back to the mocks until then.
- One command start up and 188 automated tests.

**Report and presentation**
- The report section for the queue engine and backend: the introduction to the project, the system architecture, the binary heap with its complexity analysis, the benchmark graph, the five scheduling strategies with a worked example, the exchange argument proofs for shortest job first and Smith's rule, the starvation problem and the aging bound, and a closing chapter that leads into the simulator. It is 14 pages including the cover page left blank for the group cover.
- An interactive presentation for the same part, with a title slide for the whole project and eight slides: a clickable architecture diagram, a live heap visualiser, an interactive benchmark, a strategy playground, the exchange argument you can click through, a starvation and aging simulation, and a full demo of the token desk, triage, doctor panel and hall screen. The demo runs on a copy of the engine in the browser and can also connect to the real backend.

**Definition of done**

| Requirement | Status |
|---|---|
| Heap passes unit tests for insert, extract, peek and heapify | Done |
| `make_scheduler` works for all five strategies, with tests for each | Done |
| Every endpoint in the table works | Done. `/simulate`, `/bottleneck` and `/followups` return the other members' results once their modules are merged, mock results before that |
| Hall screen receives a live WebSocket update when a doctor calls the next patient | Done |
| Project starts with one command | Done, see below |
| Benchmark graph, proofs and architecture diagram in the report | Benchmark graph is generated. The report is written separately |

## Laiba Riaz: bottleneck finder, follow up planner and OPD screens

Laiba Riaz owns `planning/` and `frontend/pages/opd/`: the algorithms that look at the hospital as a whole, and the screens used by staff and patients.

**Algorithms** (`planning/`, no outside libraries)
- **Edmonds Karp max flow** written from scratch (`maxflow.py`): a residual graph with paired forward and reverse edges, BFS for the shortest augmenting path, O(V·E²).
- **Bottleneck finder** (`bottleneck.py`): the hospital stages carry capacities in patients per hour, so every stage is split into `X:in → X:out` with the stage capacity on that edge. The min cut (stages reachable from Entry in the residual graph) names the bottleneck. With the default doctors the OPD serves at most 31 patients per hour and the consult rooms are the bottleneck. If the rooms are made three times as fast, the bottleneck moves to Triage at 70.
- **Activity selection** (greedy, earliest finish first) books the most follow ups. **Weighted interval scheduling** (DP, `OPT(j) = max(OPT(j-1), w_j + OPT(p(j)))` with binary search for `p(j)`) books the most important ones. Both run in O(n log n). Requests with no fixed time are fitted into the gaps that are left: shortest first for greedy, 0/1 knapsack per gap for DP.
- On the example day in `planning/examples.py` greedy books 7 follow ups with total weight 11, and DP books 4 with total weight 14.
- 148 tests, including checks against brute force on random inputs: max flow against every possible s–t cut, and greedy and DP against every subset of intervals.

```
python -m planning          # prints the bottleneck and a greedy vs DP comparison
```

**OPD screens** (React, `frontend/pages/opd/`)

| Screen | What it does |
|---|---|
| Token desk | Issue a token, look up where a token is |
| Triage | Nurse sets level 1 to 5 with one click, and can change it until the patient is called |
| Doctor | Choose your room once, then press **Call next**. Shows the department queue with estimated waits |
| Hall screen | Full screen TV in Urdu and English. A big "Token → Room" banner flashes on every call, with an optional chime and spoken announcement. Live over `/ws/display`, reconnects by itself |
| Bottleneck | The hospital graph drawn with flow on every corridor and the min cut in red. Sliders and presets change stage capacities so you can watch the bottleneck move |
| Follow ups | Edit the doctor's free slots and requests, run greedy, DP or both, and see the chosen slots on a timeline. Plans are saved through `POST /followups` |

Staff screens refresh themselves whenever anything happens in the OPD, because they listen to the same WebSocket feed as the hall screen.

### Run the screens

Node 18 or newer. With the backend running (`python -m backend`), in a second terminal:

```
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173. The hall screen is at http://127.0.0.1:5173/#/opd/hall. To use a backend somewhere else, set `VITE_API_URL`, for example `VITE_API_URL=http://192.168.1.10:8000 npm run dev`.

**Adding screens.** `frontend/main.jsx` loads every `frontend/pages/<area>/routes.jsx` automatically. To add the admin pages, create `frontend/pages/admin/routes.jsx` in the same shape as the OPD one. No shared file needs to change. Shared pieces are in `frontend/components/`: `Layout`, `Card`, `Button`, `Field`, `Notice`, `PriorityBadge`, the `api` client and the `useLiveResource` and `useDisplayFeed` hooks.

## Run it

Python 3.10 or newer.

```
pip install -r requirements.txt
python -m backend
```

The server starts on http://127.0.0.1:8000. Interactive API documentation is at http://127.0.0.1:8000/docs.

Options: `--port`, `--host`, `--strategy` (one of the five below) and `--db`. The same can be set with the environment variables `OPD_PORT`, `OPD_HOST`, `OPD_STRATEGY`, `OPD_AGING_MINUTES` and `OPD_DB`. Data is kept in `data/opd.sqlite3`, created on first start.

Run the tests and the benchmark:

```
python -m pytest
python -m engine.benchmark
```

## Try it

With the server running, open http://127.0.0.1:8000/docs. Every endpoint can be run from that page with the **Try it out** button.

To watch the hall screen feed, open a second terminal and run

```
python -m websockets ws://127.0.0.1:8000/ws/display
```

It prints a snapshot straight away and then a message for every change. The walkthrough below assumes a fresh database. Data is kept between runs, so to start again from nothing, stop the server and delete the `data` folder.

A short walkthrough in `/docs`:

1. `POST /tokens` with `{"name": "Bilal", "department": "medicine"}`, then again with `"Noor"` and `"Hamza"`. Tokens 1, 2 and 3 are issued.
2. `POST /triage/{patient_id}` with `{"priority": 5}` for Bilal (id 1), `{"priority": 1}` for Noor (id 2) and `{"priority": 3}` for Hamza (id 3).
3. `GET /queue` shows them in call order: Noor, Hamza, Bilal, each with an estimated wait.
4. `POST /doctors/1/next` three times. Noor is called first, then Hamza, then Bilal, and each call appears in the second terminal.
5. `GET /bottleneck`, `POST /simulate` and `POST /followups` show the other modules' answers. `GET /health` says whether each is real or mock.

To see how the strategies differ, stop the server and start it again with `python -m backend --strategy fcfs` (or `sjf`, `priority`, `smith`) and repeat the steps with the same patients.

## Layout

```
engine/            heap, scheduling strategies, benchmark
  heap.py          binary min heap, written from scratch
  schedulers.py    the five strategies and make_scheduler
  benchmark.py     heap vs unsorted list vs sorted array
  benchmarks/      benchmark.png and results.csv
  tests/
backend/           FastAPI application, SQLite storage, WebSockets
  routers/         one file per group of endpoints
  tests/
planning/          max flow bottleneck finder and follow up planner
  maxflow.py       Edmonds Karp, written from scratch
  bottleneck.py    find_bottleneck: stage splitting and the min cut
  followups.py     plan_followups: activity selection and weighted interval DP
  examples.py      example hospital and follow up day
  tests/
frontend/          React screens (Vite)
  components/      shared layout, UI pieces, API client, live feed hooks
  pages/opd/       token desk, triage, doctor, hall screen, bottleneck, follow ups
shared/            data classes and mock stand ins used by every module
```

## The engine

### Binary heap

`engine/heap.py` is a binary min heap stored in a flat list. It never imports `heapq`.

| Operation | Cost |
|---|---|
| insert | O(log n) |
| extract min | O(log n) |
| peek | O(1) |
| heapify (build from n items) | O(n) |
| remove by id | O(log n) |

Items with equal keys come out in the order they went in. The heap can also keep an index from item id to position, which is what lets the nurse change a waiting patient's level without rebuilding the queue.

### Scheduling strategies

All five follow the same interface and differ only in the key they sort by:

```python
from engine import make_scheduler

scheduler = make_scheduler("priority_aging")   # fcfs | sjf | priority | priority_aging | smith
scheduler.add(patient)
scheduler.next_patient(now)    # a Patient, or None when the queue is empty
scheduler.size()
```

| Strategy | Who goes next | Aim |
|---|---|---|
| `fcfs` | earliest arrival | arrival order |
| `sjf` | shortest expected consult | lowest average wait |
| `priority` | most urgent level, ties by arrival | urgent cases first |
| `priority_aging` | urgent level, improved by time waited | urgent first, nobody starves |
| `smith` | smallest consult time divided by weight | lowest weighted wait |

**Aging.** A patient's effective priority is `priority - minutes waited / 30`, so a follow up (level 5) who has waited two hours ranks like a critical case. This looks like it needs the heap to be re-keyed every minute, but it does not. Writing `waited = now - arrival`,

```
priority - (now - arrival) / 30  =  (priority + arrival / 30) - now / 30
```

and the last term is the same for every patient. Ordering by effective priority at any moment is therefore the same as ordering by the fixed key `priority + arrival / 30`, which is computed once when the patient is added. Insert and extract stay O(log n) and no work is done as time passes. A patient of level `p` can only be overtaken by someone who arrives less than `(p - 1) * 30` minutes after them, so a follow up waits behind new arrivals for at most two hours.

**Smith's rule** weights each triage level (16, 8, 4, 2, 1 from critical to follow up) and sorts by consult time divided by weight. Written this way it never divides by the consult time.

The tests check SJF and Smith's rule against every possible ordering of small queues, and check the aging key against the time dependent formula at several moments.

### Benchmark

![Heap against an unsorted list and a sorted array](engine/benchmarks/benchmark.png)

Per operation cost at 100 and at 100,000 items, in microseconds (full data in `engine/benchmarks/results.csv`):

| | insert (100) | insert (100,000) | extract (100) | extract (100,000) |
|---|---|---|---|---|
| Binary heap | 1.2 | 1.6 | 2.2 | 9.7 |
| Unsorted list | 0.08 | 0.24 | 2.0 | 1379 |
| Sorted array | 0.33 | 18.4 | 0.15 | 0.19 |

The unsorted list and the sorted array are each fast at one operation and slow at the other. The heap is the only one that stays fast at both. At 100 patients the three are close, and by 100,000 extracting from an unsorted list is about 140 times slower than from the heap.

## The backend

One FastAPI application with SQLite storage. The live queue is held in memory, one scheduler per department, and every change is saved first, so the queue is rebuilt after a restart. Only a token number, a name and a department are stored for each patient, with no medical history.

| Endpoint | What it does |
|---|---|
| `POST /tokens` | Issue a token. Body: `name`, `department`, optional `est_consult_mins` |
| `GET /tokens/{token}` | Where a token is now: position and estimated wait |
| `POST /triage/{id}` | Nurse sets `priority` (1 critical to 5 follow up). Can be changed until the patient is called |
| `GET /doctors` | Doctors, rooms and current patient |
| `POST /doctors/{id}/next` | Doctor calls the next patient and the previous one is marked done |
| `GET /queue` | Full queue state: every department in call order, who is waiting for triage, doctors, totals |
| `WS /ws/display` | Live feed for the waiting hall screen |
| `POST /simulate` | Runs the simulator for one strategy or all five |
| `GET /bottleneck` | Max flow and min cut of the hospital graph |
| `POST /followups` | Plans follow up slots and saves the bookings |
| `GET /followups` | Bookings saved today |
| `GET /health` | Status, and which modules are real or mock |

The `id` in `/triage/{id}` is the patient id returned when the token is issued. The token number is what is shown to the patient.

Departments are `medicine`, `eye`, `children` and `gynaecology`, served by five doctors in rooms 1 to 5 (two in medicine). Doctors in the same department draw from one shared queue, so whichever is free first takes the next patient.

**Estimated wait.** For every waiting patient the backend assigns the queue, in call order, to the doctor who becomes free soonest, using a heap of doctor free times. It is an estimate: a more urgent arrival can still move ahead.

**Hall screen.** `/ws/display` sends a full `snapshot` as soon as a screen connects, so a late or reconnecting screen is correct immediately. After that it sends a message for every `token_issued`, `triaged`, `called` and `room_idle` event, each carrying the complete new state. For example:

```json
{
  "type": "called",
  "event": {"token": 142, "room": 3, "doctor": "Dr. Sana Malik", "department": "eye"},
  "state": {
    "rooms": [{"room": 3, "department": "eye", "doctor": "Dr. Sana Malik", "status": "busy", "token": 142}],
    "next_up": {"eye": [{"token": 143, "est_wait_mins": 8.0}]},
    "recent_calls": [{"token": 142, "room": 3}],
    "awaiting_triage": 4
  }
}
```

The hall screen channel carries token numbers only, never names.

## Working with the other modules

`/simulate`, `/bottleneck` and `/followups` call functions owned by the other modules. When `simulator/` or `planning/` exists and defines them, they are used automatically. Until then the stand ins in `shared/mocks.py` answer, so the API always responds. `GET /health` shows which is in use.

| Function | Module | Called with |
|---|---|---|
| `run_simulation(strategy, num_doctors, num_patients, seed)` | `simulator` | returns a metrics dict |
| `find_bottleneck(stages, edges)` | `planning` | `stages`: `[{"name", "capacity"}]` in patients per hour, `edges`: `[[from, to]]`. Returns `{"max_flow", "cut_edges"}` |
| `plan_followups(requests, free_slots, method)` | `planning` | `method` is `greedy` or `dp`. Returns a list of bookings |

The hospital graph passed to `find_bottleneck` is built from the real doctors: each consult room handles `60 / average consult minutes` patients per hour. `GET /bottleneck` also accepts `parchi`, `triage`, `lab` and `pharmacy` as query parameters to try a different capacity.

Schedulers from the engine are used everywhere with `from engine import make_scheduler`. Code that wants to start earlier can use `from shared.mocks import make_scheduler` and switch with that one line.
