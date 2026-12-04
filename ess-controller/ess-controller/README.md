# ESS Controller

A battery energy-storage controller that keeps the net power at a bus **below a reference value**
(peak shaving) on any load bus of the IEEE 39-bus system. The grid is treated as an **infinite bus**.
This is the Python version; the controller file is written with plain math so it can later be
ported to C for Typhoon HIL.

## Files

| File | What it is |
|---|---|
| `ess_controller.py` | **The controller.** Settings, memory, and `ess_step()`. This is what gets ported to C. |
| `simulation.py` | **The test bench.** Load scenarios, the battery/bus simulation, metrics, graphs. |
| `run_demo.py` | Runs the 4 scenarios and saves graphs to `results/`. |
| `test_ess.py` | Automatic pass/fail checks (`pytest`). |
| `requirements.txt` | Python packages needed. |
| `results/` | Graphs appear here (not uploaded to git). |

## Sign convention (important)

| Name | Meaning |
|---|---|
| `P_L` | load on the bus, MW |
| `P_ess` | battery power. **Positive = discharging**, negative = charging |
| `P_net` | `P_L - P_ess` = what the grid sees (this is what the controller measures) |
| `E`, `E0` | battery energy now / total battery energy, MWh |

The battery may only discharge while `E > 20%` of `E0` and only charge while `E < 80%` of `E0`.

---

## How the code works

### The idea
Every `Ts` seconds (0.1 s in the demo) the controller looks at `P_net` and the battery energy `E`
and decides how much power the battery should discharge or charge.

```
   load P_L ──►( − )──► P_net ──► CONTROLLER ──► P_cmd ──► converter + battery ──► P_ess
                 ▲                                                                   │
                 └───────────────────────────────────────────────────────────────────┘
```

### What `ess_step()` does each time it is called

1. **Error:** `dP = P_net - P_ref`. Positive means the grid is seeing too much power.
2. **Shave:** if `dP` is positive, discharge: `P_dis = kp*dP + I`.
   `kp*dP` reacts to the error now. `I` (the integrator) slowly adds up the error so that
   the error goes all the way to zero.
3. **Recharge:** if P_net is comfortably below `P_ref` (by more than `chg_margin`) and no shaving is
   needed, charge gently (capped at `chg_frac` of the rating).
4. **Rate limit:** the command may only change by `rate_limit` MW per second, to avoid sharp changes.
5. **Battery limits:** the command is clipped so the battery never goes below 20% or above 80%,
   and never exceeds its power rating. Near the limits the allowed power fades out smoothly
   (`soc_taper`) so it does not chatter on and off. These limits win over the rate limit.
6. **Update memory:** the integrator is updated (and held back if the output was limited, so it
   doesn't "wind up"). The command is saved for the next rate-limit calculation.

### Why P-only isn't enough
With `P_cmd = k*dP` alone, the battery's own action lowers `P_net`, which lowers `dP`, which lowers
the command. The loop settles with `P_net` still above `P_ref` by `(P_L − P_ref)/(1+k)`. The
integrator removes that leftover. Setting `ki = 0` gives back your original P-only law, and the demo
compares both.

### Settings (`ESSParams`)

| Setting | Meaning |
|---|---|
| `P_ref` | net power we try to stay below (MW) |
| `P_rated`, `E0` | battery power rating (MW) and total energy (MWh) |
| `rate_limit` | max change of the command, MW per second |
| `kp`, `ki` | controller gains. `ki = 0` is the P-only law |
| `soc_min`, `soc_max` | 0.20 and 0.80 of `E0` |
| `chg_margin`, `k_chg`, `chg_frac` | recharge behavior (how far below `P_ref`, how hard, how fast at most) |
| `deadband` | ignore small errors (0 = off; for the future noise filter) |

`kp` and `ki` don't depend on the bus size. Only `P_ref`, `P_rated`, `E0`, `rate_limit` and
`chg_margin` do, and `make_params_for_bus(load_in_MW)` sets them for you.

### Using it on a bus

```python
from ess_controller import ESSState, ess_step, make_params_for_bus

p = make_params_for_bus(322.0)          # bus 3 has about 322 MW of load
state = ESSState()                      # the controller's memory

# every Ts seconds:
P_cmd = ess_step(state, p, P_net, E)    # P_net measured, E = battery energy in MWh
```

### How the test bench works (`simulation.py`)
`run_simulation()` loops through a load profile. Each step it: measures `P_net = P_L − P_ess`,
calls `ess_step()`, then updates the battery energy (with efficiency losses) and lets the converter
follow the command through a small lag. Everything is logged so it can be plotted and measured.

---

## Step-by-step: how to test your code

### Step 1 — Install (once)
Open the folder in VS Code, open a terminal (**Terminal ▸ New Terminal**) and run:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```
If VS Code asks which Python to use, pick the one inside `.venv`.

### Step 2 — Run the automatic checks
```bash
pytest -v
```
You should see 12 lines ending in `PASSED` and `12 passed`. If something fails, pytest prints the
test name and the line that failed. See "If a test fails" below.

### Step 3 — Run the demo and look at the numbers
```bash
python run_demo.py        # bus 39
python run_demo.py 3      # try another bus: 3, 8, 12, 20 or 39
```
For each scenario it prints one line per controller (`P only` vs `P+I`). The most useful numbers:

| Number | Good looks like |
|---|---|
| `energy above P_ref  a -> b` | `b` much smaller than `a` (the battery removed the excess) |
| `time above P_ref` | short for `P+I`; long for `P only` (it never reaches `P_ref`) |
| `battery x-y%` | stays inside 20–80% |
| `flips` | small. A big number means the battery is jittering between charge and discharge |

### Step 4 — Look at the graphs
Open the PNGs in `results/`. Every graph has 4 panels:

1. **Net power:** `P_net` (what the grid sees) vs the dashed `P_ref` line. You want `P_net` pushed down to the dashed line when the load goes above it.
2. **Battery power:** positive = discharging. Dotted lines are the limits the battery is allowed.
3. **Battery energy:** must stay between the two red dashed lines (20% and 80%).
4. **Ramp rate:** must stay between the red dashed lines (the rate limit).

What each scenario shows:

| Scenario | What to look for |
|---|---|
| `1_step` | `P only` settles above `P_ref`; `P+I` settles exactly on it |
| `2_ramp` | smooth following; ramp panel never crosses the red lines |
| `3_noisy` | peaks cut down; battery power jittery (a deadband will fix that later) |
| `4_long_overload` | battery runs empty at 20%, then `P_net` follows the load (it can't help any more), then it recharges slowly to 80% |

### Step 5 — Experiment
Change one setting and re-run both Step 2 and Step 3. For example, in `run_demo.py` change
`make_params_for_bus(L0)` to `make_params_for_bus(L0, kp=5.0)` or `make_params_for_bus(L0, rate_limit=1.0)`
and see what happens to the graphs. Ideas:
- Bigger `kp`: how does the P-only error change? (Theory says error = excess / (1 + kp).)
- Smaller `rate_limit`: the battery reacts slower, so `P_net` stays above `P_ref` longer after a step.
- `deadband=5`: fewer flips in the noisy scenario?
- Smaller `E0`: the battery runs empty sooner in scenario 4.

### Step 6 — Test your own load
Add a function to `simulation.py` that returns `(t, load)` (copy `step_load` as a template), then run it:

```python
t, load = my_load(L0, p.Ts)
log = run_simulation(load, p)
print(get_metrics(log, p))
plot_results("my test", {"P+I": log}, p, "results/mine.png")
```

### If a test fails
- Read the name: it says what broke (`test_noisy_load_keeps_battery_inside_20_to_80_percent` = SOC limit problem).
- Run just that test: `pytest -v -k noisy`.
- Run the demo and look at the graph for the scenario named in the test.
- If you changed a setting on purpose, the test thresholds may need updating. They are plain numbers in `test_ess.py`.

---

## Things to know

- `BUS_LOADS` in `simulation.py` were typed from memory (MATPOWER case39). **Check them against your Typhoon model.**
- `P_ref` must be above the average load, otherwise the battery drains and never recovers.
- A rate limit means `P_net` briefly goes above `P_ref` right after a load step. Choose `rate_limit` as a compromise between smooth and fast.
- The infinite-bus assumption ignores voltage and frequency effects. It's reasonable when the battery is small compared to the grid strength at the bus.

## Next steps
1. Tune the deadband (it should only apply on the high side so recharging still works).
2. More realistic battery (terminal voltage, resistance).
3. Port `ess_controller.py` to C: `ESSParams` and `ESSState` become structs, `ess_step()` becomes a function. Run the same inputs through both and compare outputs.
4. Typhoon HIL integration.
