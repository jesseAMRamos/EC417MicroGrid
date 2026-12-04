"""
ess_controller.py -- the battery controller itself (the part you will later port to C).

SIGN CONVENTION (used everywhere)
    P_L   > 0 : load on the bus (MW)
    P_ess > 0 : battery DISCHARGING (power injected into the bus)
    P_ess < 0 : battery CHARGING
    P_net = P_L - P_ess   : what the grid sees. This is what we measure.

Units: MW, MWh, seconds.

Only plain math is used on purpose, so it translates to C line by line.
"""
from dataclasses import dataclass


# ---------------------------------------------------------------------------
# Settings (change these to tune the controller or move it to another bus)
@dataclass
class ESSParams:
    Ts: float            # sample time [s]
    P_ref: float         # net power we try to stay below [MW]
    P_rated: float       # battery/converter power rating [MW]
    E0: float            # total battery energy [MWh]
    rate_limit: float    # max change of the command per second [MW/s]

    kp: float = 2.0      # proportional gain (set ki = 0 for the original P-only law)
    ki: float = 0.3      # integral gain [1/s]
    soc_min: float = 0.20    # battery may not discharge below 20% of E0
    soc_max: float = 0.80    # battery may not charge above 80% of E0
    soc_taper: float = 0.05  # power fades out over the last 5% of E0 before a limit
    eta_dis: float = 0.97    # discharge efficiency
    eta_chg: float = 0.97    # charge efficiency
    deadband: float = 0.0    # ignore errors smaller than this [MW] (0 = off)
    chg_margin: float = 0.0  # only recharge while P_net < P_ref - chg_margin [MW]
    k_chg: float = 1.0       # recharge gain
    chg_frac: float = 0.25   # recharge power cap, as a fraction of P_rated


# ---------------------------------------------------------------------------
# Memory of the controller between steps
@dataclass
class ESSState:
    I: float = 0.0       # integrator [MW]
    P_cmd: float = 0.0   # command from the previous step [MW]


# ---------------------------------------------------------------------------
def clamp(x, low, high):
    """Force x to stay between low and high."""
    if x < low:
        return low
    if x > high:
        return high
    return x


def power_limits(p, E):
    """How much can the battery discharge / charge right now? Returns (max_dis, max_chg) in MW.

    Two things limit it:
      1. Taper: power fades to zero as the energy approaches the 20% / 80% limit.
      2. One-step cap: never allow a command that would cross the limit within one sample.
    """
    E_min = p.soc_min * p.E0
    E_max = p.soc_max * p.E0
    band = p.soc_taper * p.E0

    taper_dis = clamp((E - E_min) / band, 0.0, 1.0)
    taper_chg = clamp((E_max - E) / band, 0.0, 1.0)

    cap_dis = max(E - E_min, 0.0) * 3600.0 / p.Ts * p.eta_dis
    cap_chg = max(E_max - E, 0.0) * 3600.0 / p.Ts / p.eta_chg

    max_dis = min(p.P_rated * taper_dis, cap_dis)
    max_chg = min(p.P_rated * taper_chg, cap_chg)
    return max_dis, max_chg


def ess_step(state, p, P_net, E):
    """Run the controller once. Call this every Ts seconds.

    P_net : measured net power at the bus [MW]
    E     : current battery energy [MWh]
    Returns the battery power command P_cmd [MW] (+ = discharge, - = charge).
    """
    max_dis, max_chg = power_limits(p, E)
    step = p.rate_limit * p.Ts          # biggest allowed change in one step

    # Bad measurement (NaN or absurd): slowly bring the command to zero.
    if P_net != P_net or E != E or abs(P_net) > 1e9:
        state.P_cmd = state.P_cmd - clamp(state.P_cmd, -step, step)
        return state.P_cmd

    # 1) Error above the reference (with optional deadband)
    dP = P_net - p.P_ref
    if dP > p.deadband:
        dP = dP - p.deadband
    elif dP < -p.deadband:
        dP = dP + p.deadband
    else:
        dP = 0.0

    # 2) Shaving: discharge when P_net is above P_ref (P + I, never negative)
    P_dis = max(p.kp * dP + state.I, 0.0)

    # 3) Recharging: only when there is real headroom and no shaving is needed
    P_chg = 0.0
    headroom = (p.P_ref - p.chg_margin) - P_net
    if headroom > 0.0 and P_dis <= 0.0:
        P_chg = min(p.k_chg * headroom, p.chg_frac * p.P_rated)

    P_wanted = P_dis - P_chg

    # 4) Rate limit: the command may only move 'step' per sample
    P_cmd = state.P_cmd + clamp(P_wanted - state.P_cmd, -step, step)

    # 5) Battery limits (these win over the rate limit, to protect the battery)
    P_cmd = clamp(P_cmd, -max_chg, max_dis)

    # 6) Update the integrator. The (P_cmd - P_wanted) term pulls it back when the
    #    output is being limited, so it cannot "wind up". Kept between 0 and P_rated.
    if p.ki > 0.0 and P_wanted > 0.0:
        state.I = state.I + p.Ts * (p.ki * dP + (P_cmd - P_wanted))
    elif p.ki > 0.0:
        state.I = state.I + p.Ts * p.ki * dP
    state.I = clamp(state.I, 0.0, p.P_rated)

    state.P_cmd = P_cmd
    return P_cmd


# ---------------------------------------------------------------------------
# Helper (NOT part of the C port): pick sensible settings for a bus from its load
def make_params_for_bus(P_load, Ts=0.1, **changes):
    """Build ESSParams for a bus whose normal load is P_load [MW].

    P_ref   = 5% above the normal load
    P_rated = 20% of the load
    E0      = enough energy for 10 minutes at rated power inside the 20-80% window
    Any setting can be overridden:  make_params_for_bus(322, kp=3.0)
    """
    P_rated = 0.20 * P_load
    E0 = P_rated * (10.0 / 60.0) / 0.60
    settings = dict(Ts=Ts, P_ref=1.05 * P_load, P_rated=P_rated, E0=E0,
                    rate_limit=0.10 * P_rated, chg_margin=0.02 * P_load)
    settings.update(changes)
    return ESSParams(**settings)
