"""
simulation.py -- everything needed to TEST the controller (not part of the C port).

  1. BUS_LOADS and load scenarios     (the test inputs)
  2. run_simulation()                 (controller + battery + infinite bus, step by step)
  3. get_metrics()                    (numbers that describe how well it did)
  4. plot_results()                   (graphs)
"""
import numpy as np
import matplotlib
matplotlib.use("Agg")                 # draw to files, no window needed
import matplotlib.pyplot as plt

from ess_controller import ESSState, ess_step, power_limits

# Normal load (MW) of a few IEEE 39-bus load buses, typed from memory (MATPOWER case39).
# CHECK THESE against the model you use in Typhoon.
BUS_LOADS = {3: 322.0, 8: 522.0, 12: 7.5, 20: 628.0, 39: 1104.0}


# ---------------------------------------------------------------------------
# 1) Load scenarios. Each returns (time, load). Loads are multiples of the normal load L0.
def step_load(L0, Ts):
    """Normal load, jumps to 120% at 60 s, back to normal at 360 s."""
    t = np.arange(int(600 / Ts)) * Ts
    load = np.where((t >= 60) & (t < 360), 1.2 * L0, L0)
    return t, load


def ramp_load(L0, Ts):
    """Slow ramp up to 125%, hold, ramp back."""
    t = np.arange(int(900 / Ts)) * Ts
    load = L0 * np.interp(t, [0, 100, 300, 400, 600, 900], [1, 1, 1.25, 1.25, 1, 1])
    return t, load


def noisy_load(L0, Ts):
    """Slow swings plus random noise (same noise every run, so results repeat)."""
    rng = np.random.default_rng(1)
    t = np.arange(int(1200 / Ts)) * Ts
    noise = np.zeros(len(t))
    x = 0.0
    alpha = Ts / (5.0 + Ts)
    for k in range(len(t)):
        x = x + alpha * (rng.normal(0, 0.03) - x) + 0.02 * np.sqrt(alpha) * rng.normal()
        noise[k] = x
    swings = 0.08 * np.sin(2 * np.pi * t / 300) + 0.06 * np.sin(2 * np.pi * t / 70)
    return t, L0 * (1 + swings + noise)


def long_overload_load(L0, Ts):
    """130% load until 900 s (battery runs empty), then 90% load (battery recharges)."""
    t = np.arange(int(4500 / Ts)) * Ts
    load = L0 * np.interp(t, [0, 30, 31, 900, 901, 4500], [1, 1, 1.3, 1.3, 0.9, 0.9])
    return t, load


# ---------------------------------------------------------------------------
# 2) Simulation. The grid is an infinite bus, so P_net = P_L - P_ess.
def run_simulation(load, p, start_soc=0.5, converter_tau=0.1):
    """Run the controller against a load array. Returns a dict of arrays (one value per step).

    converter_tau : the converter follows the command with a first-order lag [s]
    start_soc     : starting battery energy as a fraction of E0
    """
    n = len(load)
    log = {name: np.zeros(n) for name in
           ["P_L", "P_net", "P_ess", "P_cmd", "E", "max_dis", "max_chg"]}

    state = ESSState()
    E = start_soc * p.E0
    E_start = E
    P_ess = 0.0                                   # actual battery power right now
    lag = p.Ts / (converter_tau + p.Ts)

    for k in range(n):
        P_net = load[k] - P_ess                   # what the controller measures
        P_cmd = ess_step(state, p, P_net, E)
        max_dis, max_chg = power_limits(p, E)

        log["P_L"][k], log["P_net"][k] = load[k], P_net
        log["P_ess"][k], log["P_cmd"][k], log["E"][k] = P_ess, P_cmd, E
        log["max_dis"][k], log["max_chg"][k] = max_dis, max_chg

        # Battery energy: discharging drains more than it delivers, charging stores less
        if P_ess > 0:
            E = E - P_ess / p.eta_dis * p.Ts / 3600
        else:
            E = E - P_ess * p.eta_chg * p.Ts / 3600
        # Converter slowly follows the command
        P_ess = P_ess + lag * (P_cmd - P_ess)

    log["t"] = np.arange(n) * p.Ts
    log["E_start"], log["E_end"] = E_start, E
    return log


# ---------------------------------------------------------------------------
# 3) Numbers
def get_metrics(log, p):
    """Summarise a run. Energies in MWh, times in s, rates in MW/s."""
    above_load = np.maximum(log["P_L"] - p.P_ref, 0)      # excess WITHOUT the battery
    above_net = np.maximum(log["P_net"] - p.P_ref, 0)     # excess WITH the battery
    P = log["P_ess"]

    # How many times did the battery flip between charge and discharge? (chatter check)
    moving = P[np.abs(P) > 1e-3 * p.P_rated]
    flips = int(np.sum(np.diff(np.sign(moving)) != 0))

    # Battery energy change we EXPECT from the power history (checks the bookkeeping)
    drained = np.sum(np.maximum(P, 0) / p.eta_dis) * p.Ts / 3600
    stored = np.sum(np.maximum(-P, 0) * p.eta_chg) * p.Ts / 3600
    expected_change = stored - drained

    return {
        "peak_load": log["P_L"].max(),
        "peak_net": log["P_net"].max(),
        "energy_above_ref_without_ess": above_load.sum() * p.Ts / 3600,
        "energy_above_ref_with_ess": above_net.sum() * p.Ts / 3600,
        "time_above_ref": np.sum(above_net > 0.01 * p.P_ref) * p.Ts,
        "max_rate": np.max(np.abs(np.diff(P))) / p.Ts,
        "soc_min": log["E"].min() / p.E0,
        "soc_max": log["E"].max() / p.E0,
        "flips": flips,
        "energy_error": (log["E_end"] - log["E_start"]) - expected_change,
    }


# ---------------------------------------------------------------------------
# 4) Graphs
def plot_results(title, runs, p, filename):
    """runs is a dict like {"P only": log1, "P+I": log2}. Saves one PNG with 4 graphs."""
    first = next(iter(runs.values()))
    t = first["t"]
    fig, ax = plt.subplots(4, 1, figsize=(11, 10), sharex=True)

    # Graph 1: what the grid sees
    ax[0].plot(t, first["P_L"], color="gray", label="load P_L")
    for name, log in runs.items():
        ax[0].plot(t, log["P_net"], label="P_net (" + name + ")")
    ax[0].axhline(p.P_ref, color="black", linestyle="--", label="P_ref")
    ax[0].set_ylabel("MW")
    ax[0].set_title(title)
    ax[0].legend(ncol=4, fontsize=8)

    # Graph 2: what the battery does
    for name, log in runs.items():
        ax[1].plot(t, log["P_ess"], label="P_ess (" + name + ")")
    ax[1].plot(t, first["max_dis"], "k:", label="discharge limit")
    ax[1].plot(t, -first["max_chg"], "k:", label="charge limit")
    ax[1].set_ylabel("MW (+ = discharge)")
    ax[1].legend(ncol=4, fontsize=8)

    # Graph 3: battery energy
    for name, log in runs.items():
        ax[2].plot(t, 100 * log["E"] / p.E0, label=name)
    ax[2].axhline(100 * p.soc_min, color="red", linestyle="--")
    ax[2].axhline(100 * p.soc_max, color="red", linestyle="--")
    ax[2].set_ylabel("E / E0 [%]")
    ax[2].legend(fontsize=8)

    # Graph 4: how fast the battery power changes
    for name, log in runs.items():
        ax[3].plot(t[1:], np.diff(log["P_ess"]) / p.Ts, label=name)
    ax[3].axhline(p.rate_limit, color="red", linestyle="--")
    ax[3].axhline(-p.rate_limit, color="red", linestyle="--")
    ax[3].set_ylabel("MW/s")
    ax[3].set_xlabel("time [s]")
    ax[3].legend(fontsize=8)

    for a in ax:
        a.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(filename, dpi=110)
    plt.close(fig)
