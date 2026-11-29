"""Build the IEEE 39-bus network from the project Excel source data."""

from pathlib import Path

import pandas as pd
import pandapower as pp


# Find the project folder and source workbook.
PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = PROJECT_DIR / "data" / "IEEE39_PDF_Source_Data.xlsx"

SYSTEM_MVA_BASE = 100.0
SYSTEM_FREQUENCY = 60.0


def build_network():
    """Read the Excel data and build the IEEE 39-bus network."""

    # Read the Excel workbook.
    data = pd.read_excel(DATA_FILE, sheet_name=None)

    buses = data["Bus Data"]
    loads = data["Load Data"]
    generators = data["Generator Data"]
    lines = data["Line Data"]
    transformers = data["Transformer Data"]
    shunts = data["Fixed Shunts"]

    # Create an empty pandapower network.
    net = pp.create_empty_network(
        name="IEEE 39-Bus System",
        sn_mva=SYSTEM_MVA_BASE,
        f_hz=SYSTEM_FREQUENCY
    )

    # Map the original bus numbers to pandapower bus indexes.
    bus_map = {}

    # 1. Create the 39 buses.
    for _, row in buses.iterrows():
        bus_number = int(row["Bus"])

        bus_index = pp.create_bus(
            net,
            vn_kv=float(row["Voltage base (kV)"]),
            name=f"Bus {bus_number}",
            min_vm_pu=float(row["Voltage min (pu)"]),
            max_vm_pu=float(row["Voltage max (pu)"])
        )

        bus_map[bus_number] = bus_index

    # 2. Create the loads.
    for _, row in loads.iterrows():
        pp.create_load(
            net,
            bus=bus_map[int(row["Bus"])],
            p_mw=float(row["P load (MW)"]),
            q_mvar=float(row["Q load (Mvar)"]),
            name=f"Load at bus {int(row['Bus'])}"
        )

    # 3. Create the generators.
    # Bus 31 is the slack bus, so it is represented by ext_grid below.
    for _, row in generators.iterrows():
        bus_number = int(row["Bus"])

        if bus_number == 31:
            continue

        pp.create_gen(
            net,
            bus=bus_map[bus_number],
            p_mw=float(row["P generation (MW)"]),
            vm_pu=float(row["Voltage setpoint (pu)"]),
            min_q_mvar=float(row["Q min (Mvar)"]),
            max_q_mvar=float(row["Q max (Mvar)"]),
            name=f"Generator at bus {bus_number}"
        )

    # 4. Create the slack generator at bus 31.
    slack_row = generators.loc[generators["Bus"] == 31].iloc[0]

    pp.create_ext_grid(
        net,
        bus=bus_map[31],
        vm_pu=float(slack_row["Voltage setpoint (pu)"]),
        name="Slack generator at bus 31"
    )

    # 5. Create the transmission lines as per-unit impedances.
    for _, row in lines.iterrows():
        from_bus = int(row["From bus"])
        to_bus = int(row["To bus"])

        pp.create_impedance(
            net,
            from_bus=bus_map[from_bus],
            to_bus=bus_map[to_bus],
            rft_pu=float(row["R (pu)"]),
            xft_pu=float(row["X (pu)"]),
            rtf_pu=float(row["R (pu)"]),
            xtf_pu=float(row["X (pu)"]),
            sn_mva=SYSTEM_MVA_BASE,
            name=f"Line {from_bus}-{to_bus}"
        )

        # B is total line-charging susceptance.
        # Represent half of the capacitive charging at each end.
        half_charging_mvar = (
            float(row["B (pu)"]) * SYSTEM_MVA_BASE / 2
        )

        for bus_number in [from_bus, to_bus]:
            pp.create_shunt(
                net,
                bus=bus_map[bus_number],
                p_mw=0.0,
                q_mvar=-half_charging_mvar,
                name=f"Line charging on {from_bus}-{to_bus}"
            )

    # 6. Create the transformers.
    for _, row in transformers.iterrows():
        from_bus = int(row["From bus"])
        to_bus = int(row["To bus"])

        resistance = float(row["R (pu)"])
        reactance = float(row["X (pu)"])
        tap = float(row["Tap (pu)"])

        # Convert per-unit impedance to transformer percentages.
        vkr_percent = resistance * 100
        vk_percent = (resistance**2 + reactance**2) ** 0.5 * 100

        # Represent the fixed tap ratio on the from-bus side.
        if tap == 1.0:
            tap_parameters = {}
        else:
            tap_parameters = {
                "tap_side": "hv",
                "tap_neutral": 0,
                "tap_pos": 1 if tap > 1 else -1,
                "tap_step_percent": abs(tap - 1.0) * 100
            }

        pp.create_transformer_from_parameters(
            net,
            hv_bus=bus_map[from_bus],
            lv_bus=bus_map[to_bus],
            sn_mva=SYSTEM_MVA_BASE,
            vn_hv_kv=float(buses.loc[
                buses["Bus"] == from_bus, "Voltage base (kV)"
            ].iloc[0]),
            vn_lv_kv=float(buses.loc[
                buses["Bus"] == to_bus, "Voltage base (kV)"
            ].iloc[0]),
            vkr_percent=vkr_percent,
            vk_percent=vk_percent,
            pfe_kw=0.0,
            i0_percent=0.0,
            name=f"Transformer {from_bus}-{to_bus}",
            **tap_parameters
        )

    # 7. Create the two fixed shunts.
    for _, row in shunts.iterrows():
        bus_number = int(row["Bus"])

        pp.create_shunt(
            net,
            bus=bus_map[bus_number],
            p_mw=float(row["G (MW)"]),
            q_mvar=-float(row["B (Mvar)"]),
            name=f"Fixed shunt at bus {bus_number}"
        )

    return net


def run_power_flow(net):
    """Run an AC power-flow calculation."""
    pp.runpp(
        net,
        algorithm="nr",
        max_iteration=30,
        calculate_voltage_angles=True
    )
    return net


def summarize(net):
    """Print network counts and power-flow results."""

    print("\nIEEE 39-Bus Network")
    print("-------------------")
    print(f"Number of buses:        {len(net.bus)}")
    print(f"Number of lines:        {len(net.impedance)}")
    print(f"Number of transformers: {len(net.trafo)}")
    print(f"Number of generators:   {len(net.gen)}")
    print(f"Number of external grids: {len(net.ext_grid)}")
    print(f"Number of loads:        {len(net.load)}")
    print(f"Number of shunts:       {len(net.shunt)}")

    if not net.converged:
        print("\nPower flow did not converge.")
        return

    total_load = net.load.p_mw.sum()
    total_generation = (
        net.res_gen.p_mw.sum() + net.res_ext_grid.p_mw.sum()
    )

    print("\nPower Flow Results")
    print("------------------")
    print(f"Power flow converged: {net.converged}")
    print(f"Total load:           {total_load:.2f} MW")
    print(f"Total generation:     {total_generation:.2f} MW")
    print(f"Minimum bus voltage:  {net.res_bus.vm_pu.min():.4f} pu")
    print(f"Maximum bus voltage:  {net.res_bus.vm_pu.max():.4f} pu")


if __name__ == "__main__":
    network = build_network()
    run_power_flow(network)
    summarize(network)