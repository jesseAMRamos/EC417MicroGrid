"""
test_ess.py -- automatic checks. Run with:   pytest -v
Each test is a plain function; if an `assert` is false, the test fails.
"""
from dataclasses import replace

from ess_controller import ESSState, ess_step, power_limits, make_params_for_bus
from simulation import (BUS_LOADS, step_load, ramp_load, noisy_load, long_overload_load,
                        run_simulation, get_metrics)

L0 = BUS_LOADS[39]
P_PI = make_params_for_bus(L0)       # P + I controller
P_P = replace(P_PI, ki=0.0)          # P-only controller


# ----- tests of the controller by itself ------------------------------------
def test_no_discharge_at_20_percent_and_no_charge_at_80_percent():
    p = make_params_for_bus(100)
    assert power_limits(p, 0.2 * p.E0)[0] == 0      # empty: cannot discharge
    assert power_limits(p, 0.8 * p.E0)[1] == 0      # full: cannot charge


def test_discharges_above_ref_and_charges_well_below_ref():
    p = make_params_for_bus(100)
    state = ESSState()
    for i in range(200):
        out = ess_step(state, p, p.P_ref + 10, 0.5 * p.E0)
    assert out > 0                                   # above P_ref -> discharge
    state = ESSState()
    for i in range(200):
        out = ess_step(state, p, p.P_ref - 20, 0.5 * p.E0)
    assert out < 0                                   # well below P_ref -> charge


def test_command_cannot_jump_faster_than_rate_limit():
    p = make_params_for_bus(100)
    out = ess_step(ESSState(), p, p.P_ref + 1000, 0.5 * p.E0)
    assert abs(out) <= p.rate_limit * p.Ts + 1e-9


def test_bad_measurement_brings_command_to_zero():
    p = make_params_for_bus(100)
    state = ESSState()
    state.P_cmd = 10.0
    for i in range(1000):
        out = ess_step(state, p, float("nan"), 0.5 * p.E0)
    assert out == 0


# ----- tests of the controller + battery + bus ------------------------------
def test_step_p_only_has_the_error_the_math_predicts():
    t, load = step_load(L0, P_P.Ts)
    log = run_simulation(load, P_P)
    late = (t > 330) & (t < 360)                     # settled, just before the load drops
    error = log["P_net"][late].mean() - P_P.P_ref
    excess = 1.2 * L0 - P_P.P_ref
    predicted = excess / (1 + P_P.kp)                # steady-state error of a P-only loop
    assert abs(error - predicted) < 0.01 * excess


def test_step_p_plus_i_removes_the_error():
    t, load = step_load(L0, P_PI.Ts)
    log = run_simulation(load, P_PI)
    late = (t > 330) & (t < 360)
    error = log["P_net"][late].mean() - P_PI.P_ref
    assert abs(error) < 0.02 * (1.2 * L0 - P_PI.P_ref)


def test_discharging_lowers_P_net_and_lowers_battery_energy():
    t, load = step_load(L0, P_PI.Ts)
    log = run_simulation(load, P_PI)
    k = int(65 / P_PI.Ts)                            # 5 s after the load step
    assert log["P_ess"][k] > 0
    assert log["P_net"][k] < log["P_L"][k]
    assert log["E"][int(300 / P_PI.Ts)] < log["E"][0]


def test_ramp_rate_limit_and_battery_energy_bookkeeping():
    t, load = ramp_load(L0, P_PI.Ts)
    m = get_metrics(run_simulation(load, P_PI), P_PI)
    assert m["max_rate"] <= 1.01 * P_PI.rate_limit
    assert abs(m["energy_error"]) < 1e-6 * P_PI.E0


def test_noisy_load_keeps_battery_inside_20_to_80_percent():
    t, load = noisy_load(L0, P_PI.Ts)
    m = get_metrics(run_simulation(load, P_PI), P_PI)
    assert m["soc_min"] >= 0.20 - 1e-3 and m["soc_max"] <= 0.80 + 1e-3
    assert m["peak_net"] < m["peak_load"]            # peak got lower


def test_long_overload_battery_limits_and_recharge():
    t, load = long_overload_load(L0, P_PI.Ts)
    for p in (P_P, P_PI):
        log = run_simulation(load, p, start_soc=0.8)
        m = get_metrics(log, p)
        assert m["soc_min"] >= 0.20 - 1e-3           # never below 20%
        assert m["soc_max"] <= 0.80 + 1e-3           # never above 80%
        assert abs(log["P_ess"]).max() <= 1.001 * p.P_rated
        assert m["flips"] <= 4                       # no chattering at the limits
        charging = log["P_ess"] < -1e-3 * p.P_rated
        assert (log["P_net"][charging] - p.P_ref).max() < 0.01 * p.P_ref   # recharge stays below P_ref


def test_empty_battery_passes_the_load_through():
    t, load = long_overload_load(L0, P_PI.Ts)
    log = run_simulation(load, P_PI, start_soc=0.8)
    k = int(880 / P_PI.Ts)                           # battery is empty by now
    assert abs(log["P_net"][k] - 1.3 * L0) < 0.05 * L0


def test_same_controller_works_on_every_bus():
    for bus, load_mw in BUS_LOADS.items():
        p = make_params_for_bus(load_mw)
        t, load = step_load(load_mw, p.Ts)
        log = run_simulation(load, p)
        late = (t > 330) & (t < 360)
        error = log["P_net"][late].mean() - p.P_ref
        assert abs(error) < 0.02 * (1.2 * load_mw - p.P_ref), "bus " + str(bus)
        assert get_metrics(log, p)["soc_min"] >= 0.20 - 1e-3, "bus " + str(bus)
