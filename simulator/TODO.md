# Member 2 work plan: simulator and admin pages

Owner: Rameen Arshad

Work goes one phase at a time. A phase is finished only when its checks pass.

Folders I may touch: `simulator/`, `frontend/pages/admin/`, my own section in `README.md`, and `requirements.txt` only if a new package is really needed.
Folders I must not touch: `engine/`, `backend/`, `planning/`, `shared/`, `frontend/components/`, `frontend/pages/opd/`, `pytest.ini`.

## Before starting

- [x] `pip install -r requirements.txt` (pytest, httpx and matplotlib are not installed yet)
- [x] `python -m pytest` passes on the untouched repo, as a baseline
- [x] Note: `pytest.ini` lists only `engine backend shared planning`, so my tests must be run as `python -m pytest simulator` until `simulator` is added to that list. Rameen approved adding that one word, done

Verified: requirements installed, baseline 336 passed, `simulator` added to `testpaths`.

## Shared design decisions

- OPD day: doors open at minute 0 (8:00) and close at minute 360 (14:00). No new consult starts after closing. A consult that has already started is allowed to finish.
- Every random number comes from one `random.Random(seed)` object, never from the global `random` module. The same seed always gives the same day and the same result.
- The engine is always used through `from engine import make_scheduler`. All five strategies come from `engine.STRATEGIES`.
- The event queue and the doctor queue reuse `engine.MinHeap`. No new heap is written.
- matplotlib is imported only inside the drawing functions, so `import simulator` (which the backend does at start up) stays light.

---

## Phase 1: arrival generator

- [x] `generate_day(num_patients, seed)` returns a list of `shared.models.Patient`, sorted by arrival time, ids and tokens 1, 2, 3 ...
- [x] Heavy morning rush: arrival times drawn from a piecewise rate (low at 8:00, peak around 8:30 to 10:30, falling off until the last token at 12:00)
- [x] Priority mix for levels 1 to 5 (for example 5%, 10%, 30%, 30%, 25%), kept in one table at the top of the file
- [x] Random consult time per patient that depends on the level (more urgent cases take longer), always positive and capped
- [x] A few level 1 patients are marked as emergencies, so the simulator can schedule them as emergency events
- [x] Departments taken from the same names the backend uses (medicine, eye, children, gynaecology)
- [x] Bad input (`num_patients < 1`, not an int, bool) raises `ValueError`

Files: `simulator/__init__.py`, `simulator/arrivals.py`, `simulator/tests/__init__.py`, `simulator/tests/test_arrivals.py`

Verify: `python -m pytest simulator/tests/test_arrivals.py`
- same seed gives an identical list, a different seed gives a different list
- exactly `num_patients` patients, all arrivals inside opening hours, sorted
- more arrivals in the rush window than in any later window of the same length
- every level 1 to 5 appears on a large day, and the share of each is close to the table
- every patient is accepted by `make_scheduler("fcfs").add` (valid priority and consult time)

Verified: 23 tests in `test_arrivals.py` pass, full suite 359 passed, only `simulator/` and the one word in `pytest.ini` changed.

## Phase 2: event simulator core using the real engine

- [x] Event types: `ARRIVAL`, `EMERGENCY`, `CONSULT_END`
- [x] Event queue on `engine.MinHeap` with key `(time, event order, sequence)`, so at the same minute a consult end is handled before an arrival and runs are repeatable
- [x] `simulate_day(strategy, num_doctors, patients)`: the main loop pops the earliest event, moves the clock, updates the scheduler and the doctors
- [x] Waiting patients are held in the real engine queue from `make_scheduler(strategy)`. When a doctor is free, `next_patient(now)` decides who goes in
- [x] Every patient's arrival, consult start and consult end is recorded for the metrics
- [x] Patients still waiting at closing are recorded as left unseen

Files: `simulator/events.py`, `simulator/simulation.py`, `simulator/tests/test_events.py`, `simulator/tests/test_simulation.py`

Verify: `python -m pytest simulator/tests/test_events.py simulator/tests/test_simulation.py`
- events come out in time order, ties in the agreed order
- a small hand made day (3 patients, 1 doctor) gives the exact start and end times worked out by hand
- a doctor never sees two patients at once, and no consult starts before the patient arrives or after closing
- every patient is either served or left unseen, never both and never lost
- with `priority`, a critical patient arriving into a long queue is seen before routine patients who came earlier
- the queue really is the engine's (the test checks the scheduler class comes from `engine.schedulers`)

Verified: 23 tests in `test_events.py` and `test_simulation.py` pass (hand worked days, full day invariants for all 5 strategies, real engine used), full suite 382 passed, only `simulator/` and `pytest.ini` changed.

## Phase 3: metrics and run_simulation

- [x] `run_simulation(strategy, num_doctors, num_patients, seed)` builds the day with `generate_day`, runs `simulate_day` and returns exactly these keys, the same as `shared.mocks.run_simulation`:
  `strategy`, `avg_wait`, `max_wait`, `critical_wait`, `left_unseen`, `doctor_utilization`, `patients_served`
- [x] Meaning: waits in minutes from arrival to consult start over served patients. `critical_wait` is the average wait of level 1 patients. `doctor_utilization` is busy minutes divided by `num_doctors * 360`, between 0 and 1. Minutes rounded to 2 decimals, utilization to 3
- [x] Empty cases handled (for example no level 1 patient on a tiny day gives `critical_wait` 0.0, not a crash)
- [x] `ValueError` for an unknown strategy, `num_doctors < 1`, `num_patients < 1`, or a non int seed
- [x] Fast enough for the backend's limits: `strategy="all"` with 50 doctors and 5000 patients answers in a few seconds
- [x] `simulator/__init__.py` exports `run_simulation`, so the backend switches from the mock to the real module on its own

Files: `simulator/simulation.py`, `simulator/__init__.py`, `simulator/tests/test_simulation.py`, `simulator/tests/test_integration.py`

Verify:
- `python -m pytest simulator`
- key set equals the mock's key set, for all 5 strategies
- same arguments twice give an equal dict. A different seed changes the result
- `patients_served + left_unseen == num_patients`
- `priority` gives a lower `critical_wait` than `fcfs` on the same busy day. `sjf` gives a lower `avg_wait` than `fcfs`
- every bad input raises `ValueError`
- `backend.integrations.load_integrations().sources["run_simulation"] == "real"` (test only reads the backend, does not change it)
- by hand: `python -m backend`, then open http://127.0.0.1:8000/health and see `"run_simulation": "real"`. `POST /simulate` with `{}` in `/docs` returns real numbers for all five strategies
- `python -m pytest backend` still passes

Verified: 73 simulator tests pass, full suite 409 passed. Backend started for real: GET /health shows `"run_simulation": "real"`, POST /simulate with `all` gave sensible numbers for all 5 strategies (for example critical wait 124 min under fcfs, 2.4 under priority), 0 doctors gave 422. Largest allowed input (5 strategies, 50 doctors, 5000 patients) takes 0.6 s.

## Phase 4: doctor assignment (greedy, LPT, brute force)

- [x] `assign_doctor(patient, doctors, now, method="greedy")`, same signature as the mock, returns one of the `Doctor` objects and updates its `free_at`
- [x] Greedy list scheduling: doctors in an `engine.MinHeap` keyed by `free_at`, the doctor free soonest takes the patient. O(log m) per patient
- [x] `plan_assignment(patients, doctors, now, method)` for a batch: `greedy` keeps the given order, `lpt` sorts longest consult first then runs greedy, `brute_force` tries every one of m^n assignments and keeps the smallest makespan
- [x] For one patient, `lpt` and `brute_force` give the same answer as greedy (a batch of one), which is stated in the docstring
- [x] Brute force refuses inputs that are too big (for example more than 10 patients) with `ValueError`
- [x] `ValueError` for an unknown method or an empty doctor list
- [x] Ties broken by doctor id so results are repeatable

Files: `simulator/assignment.py`, `simulator/__init__.py`, `simulator/tests/test_assignment.py`

Verify: `python -m pytest simulator/tests/test_assignment.py`
- greedy picks the doctor with the smallest `free_at` and moves it forward by the consult time
- a known small case where LPT beats greedy, and a case where brute force beats both
- brute force matches a separate check over `itertools.product` on random small inputs
- every patient is assigned exactly once and makespans add up correctly

Verified: 19 tests in `test_assignment.py` pass (LPT beats greedy on 1,1,2; brute force beats LPT on 3,3,2,2,2; brute force matches a separate itertools check on 60 random cases; same signature as the mock), full suite 428 passed, only `simulator/` and `pytest.ini` changed.

## Phase 5: approximation experiment and charts

- [x] Approximation experiment: many random small cases (for example 500 cases, 2 to 4 doctors, 4 to 9 patients, fixed seed). For each case the ratio of greedy and LPT makespan to the brute force optimum
- [x] Check every greedy ratio is at most `2 - 1/m` (so within 2x) and every LPT ratio at most `4/3 - 1/(3m)` (so within 4/3x). Record worst and average ratio
- [x] Strategy sweep: `run_simulation` for all 5 strategies over a range of patient counts (for example 50 to 400) with the same seed
- [x] Charts saved to `simulator/results/`, the same way `engine/benchmarks/` does it (Agg backend, same colours and style):
  - `wait_vs_patients.png`: average wait against number of patients, one line per strategy
  - `strategy_comparison.png`: bar charts of avg wait, max wait, critical wait, left unseen and utilization for the 5 strategies
  - `approximation.png`: ratio per case for greedy and LPT with the 2x and 4/3x bound lines
  - CSV files with the numbers behind each chart, and `approximation.json` with the summary
- [x] Command line like the engine benchmark: `python -m simulator.experiment` and `--quick`
- [x] `python -m simulator` prints a short comparison of the five strategies, like `python -m planning`
- [x] Copy of `approximation.json` written to `frontend/pages/admin/` for the admin charts page (no backend endpoint serves it)

Files: `simulator/experiment.py`, `simulator/__main__.py`, `simulator/results/`, `simulator/tests/test_experiment.py`, `frontend/pages/admin/approximation.json`

Verify:
- `python -m pytest simulator/tests/test_experiment.py` (a `--quick` run into `tmp_path` writes every PNG and CSV, PNGs bigger than 10 KB, no ratio breaks its bound, every ratio is at least 1)
- `python -m simulator.experiment` then open the PNGs in `simulator/results/` and check them by eye
- `python -m simulator`

Verified: 8 tests in `test_experiment.py` pass, full suite 436 passed. Full run on 500 cases: greedy worst 1.533, average 1.101 (bound 2 - 1/m); LPT worst 1.125, average 1.009 (bound 4/3 - 1/(3m)); no case breaks its bound. All 3 PNGs, 3 CSVs and approximation.json are in `simulator/results/`, the CSV numbers match the summary and `run_simulation`, and the frontend copy is identical. Charts checked by eye.

## Phase 6: admin pages

- [x] `frontend/pages/admin/routes.jsx` in the same shape as `pages/opd/routes.jsx`: `name: "admin"`, `title: "Admin"`, `order: 2`, a `routes` list with path, title, element and description. `main.jsx` picks it up with no change
- [x] Live queue page (`/admin/live`): `useLiveResource("/queue")` with `LiveDot`. Cards for totals, queue length per department as an SVG bar chart, and doctor load (status, current token, free at) per doctor
- [x] Simulation page (`/admin/simulate`): strategy dropdown (the 5 strategies plus "all"), doctors, patients and seed in `Field` inputs with the backend's limits, a "Run simulation" `Button` that calls `api.post("/simulate", ...)`, results in a table plus SVG bar charts, errors shown in `Notice`
- [x] Charts page (`/admin/charts`): wait against number of patients for all 5 strategies, made by calling `POST /simulate` for several patient counts, drawn as an SVG line chart. Approximation results from `approximation.json` as an SVG chart with the bound lines, plus worst and average ratio
- [x] Small shared SVG chart pieces in `frontend/pages/admin/svgCharts.jsx` (bar chart, line chart, ratio chart), plain SVG like `Bottleneck.jsx`, no chart library. Not named `charts.jsx`, because Windows ignores case and that name clashes with `Charts.jsx`
- [x] Styles only in `frontend/pages/admin/admin.css`, using the variables from `theme.css`
- [x] Shows a clear message when the backend is not running, like the OPD screens do

Files: `frontend/pages/admin/routes.jsx`, `LiveQueue.jsx`, `Simulation.jsx`, `Charts.jsx`, `svgCharts.jsx`, `admin.css`

Verify:
- `cd frontend && npm install && npm run build` finishes with no errors
- `python -m backend` and `npm run dev`, then open http://127.0.0.1:5173: the Admin group appears in the top bar and on the home page
- issue a token and triage it in the OPD screens: the live page updates by itself
- run a simulation for one strategy and for "all": numbers match `POST /simulate` in `/docs`
- a bad input (for example 0 doctors) shows the error and does not crash the page

Verified: `npm run build` passes with no errors. With the real backend and `npm run dev` open in headless Edge: the Admin group shows in the top bar; the live page showed real queue data and went from 8 to 9 waiting by itself when a patient was triaged; Run simulation gave the same numbers as POST /simulate for "all" and for one strategy; a patient count over 5000 showed the backend's error in a Notice. The only console messages are the React Router v7 notices from the shared `main.jsx`, which the OPD pages show too. Same components and theme classes as `pages/opd`, plain SVG, no new packages. Full suite 436 passed.

## Phase 7: README section and full test run

- [x] Add `## Rameen Arshad: simulator and admin pages` in `README.md`, in the same format as the other two sections: what is owned, Algorithms, Admin pages table, how to run, and a Definition of done table with Requirement and Status columns
- [x] Include the charts from `simulator/results/` and the approximation results (worst and average ratio)
- [x] Nothing else in the README changed
- [x] Final checks:
  - `python -m pytest` (whole repo as configured)
  - `python -m pytest simulator` (my tests)
  - `cd frontend && npm run build`
  - search my files for banned words and long dashes before handing over

Files: `README.md` (my section only), `simulator/TODO.md` (tick boxes)

Verify: every command above passes, and `git status` shows changes only in the allowed places.

Verified: README section added between Member 1 and Member 3 (69 lines added, nothing removed, line endings kept). `python -m pytest` 436 passed, 0 failed; `python -m pytest simulator` 100 passed; `npm run build` passes; no banned words or long dashes in my files; `git status` shows only `simulator/`, `frontend/pages/admin/`, `README.md` and the one word in `pytest.ini`.

---

## Definition of done

- [x] Simulator runs a full OPD day and gives the same result for the same seed
- [x] run_simulation returns all metrics for all 5 strategies using the real engine
- [x] assign_doctor works with greedy, LPT and brute force
- [x] Approximation experiment complete and results recorded
- [x] Admin pages show live queue data and simulation charts from the real backend
- [x] All tests pass and the README section is written

All done. No tests from Members 1 or 3 failed at any point, and there are no open questions.
