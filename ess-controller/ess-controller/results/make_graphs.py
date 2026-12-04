"""
make_graphs.py -- run this file to create the graphs. They are saved in THIS folder (results/).

    python results/make_graphs.py        (bus 39)
    python results/make_graphs.py 3      (bus 3)

In VS Code you can also open this file and press the Run (play) button.
"""
import os
import sys
from dataclasses import replace

# This file lives in results/, but ess_controller.py and simulation.py are one folder up.
# These two lines tell Python to look there.
RESULTS_FOLDER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(RESULTS_FOLDER))

from ess_controller import make_params_for_bus
from simulation import (BUS_LOADS, step_load, ramp_load, noisy_load, long_overload_load,
                        run_simulation, get_metrics, plot_results)

bus = int(sys.argv[1]) if len(sys.argv) > 1 else 39
L0 = BUS_LOADS[bus]

p_pi = make_params_for_bus(L0)        # P + I controller (recommended)
p_p = replace(p_pi, ki=0.0)           # your original P-only law, for comparison

print(f"Bus {bus}: load {L0} MW | P_ref {p_pi.P_ref:.1f} MW")

scenarios = [("1_step", step_load, 0.5), ("2_ramp", ramp_load, 0.5),
             ("3_noisy", noisy_load, 0.5), ("4_long_overload", long_overload_load, 0.8)]

for name, make_load, start_soc in scenarios:
    t, load = make_load(L0, p_pi.Ts)
    runs = {"P only": run_simulation(load, p_p, start_soc),
            "P+I": run_simulation(load, p_pi, start_soc)}

    filename = os.path.join(RESULTS_FOLDER, f"bus{bus}_{name}.png")
    plot_results(f"Bus {bus} - {name}", runs, p_pi, filename)
    print("saved", filename)