"""
run_demo.py -- run the 4 scenarios on one bus, print the numbers, save graphs to results/.

    python run_demo.py            (bus 39)
    python run_demo.py 3          (bus 3)
"""
import sys
from dataclasses import replace

from ess_controller import make_params_for_bus
from simulation import (BUS_LOADS, step_load, ramp_load, noisy_load, long_overload_load,
                        run_simulation, get_metrics, plot_results)

bus = int(sys.argv[1]) if len(sys.argv) > 1 else 39
L0 = BUS_LOADS[bus]

p_pi = make_params_for_bus(L0)        # P + I controller (recommended)
p_p = replace(p_pi, ki=0.0)           # your original P-only law, for comparison

print(f"Bus {bus}: load {L0} MW | P_ref {p_pi.P_ref:.1f} MW | battery {p_pi.P_rated:.1f} MW, {p_pi.E0:.2f} MWh")

scenarios = [("1_step", step_load, 0.5), ("2_ramp", ramp_load, 0.5),
             ("3_noisy", noisy_load, 0.5), ("4_long_overload", long_overload_load, 0.8)]

for name, make_load, start_soc in scenarios:
    t, load = make_load(L0, p_pi.Ts)
    runs = {"P only": run_simulation(load, p_p, start_soc),
            "P+I": run_simulation(load, p_pi, start_soc)}

    print(f"\nScenario {name}")
    for label, log in runs.items():
        m = get_metrics(log, p_pi)
        print(f"  {label:7s} peak P_net {m['peak_net']:8.1f} MW | "
              f"energy above P_ref {m['energy_above_ref_without_ess']:6.2f} -> "
              f"{m['energy_above_ref_with_ess']:6.2f} MWh | "
              f"time above P_ref {m['time_above_ref']:6.1f} s | "
              f"battery {100*m['soc_min']:.0f}-{100*m['soc_max']:.0f}% | flips {m['flips']}")

    plot_results(f"Bus {bus} - {name}", runs, p_pi, f"results/bus{bus}_{name}.png")
    print(f"  graph saved: results/bus{bus}_{name}.png")
