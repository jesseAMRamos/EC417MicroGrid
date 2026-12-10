import re, time
from pathlib import Path
import numpy as np
import pandas as pd
import typhoon.api.hil as hil
from typhoon.api.schematic_editor import SchematicAPI
from typhoon.api.schematic_editor.const import ITEM_COMPONENT

root = Path(__file__).parent
model_file = root / "model.tse"

SIM_TIME     = 1.0       # s of capture
CAPTURE_RATE = 10_000    # samples/s (model step is 100 us)
CHUNK        = 30        # signals per capture run (VHIL limits capture size)
RMS_WINDOW   = 0.1      # s at the end used for steady-state RMS
V_BASE_GEN   = 16.5e3    # buses 30-38 sit on the generator side
V_BASE_HV    = 345e3

# 1. Load and find all 3-phase meters
mdl = SchematicAPI()
mdl.load(str(model_file))

meters = sorted(
    mdl.get_name(c)
    for c in mdl.get_items(item_type=ITEM_COMPONENT)
    if "Three-phase Meter" in mdl.get_component_type_name(c)
)
print(f"{len(meters)} meters found:", meters)

signals = [f"{m}.{ph}" for m in meters for ph in ("VAn", "VBn", "VCn")]

# 2. Compile
if not mdl.compile():
    raise SystemExit("Compile failed, check the Typhoon console")
cpd = mdl.get_compiled_model_file(str(model_file))

# 3. Load into VHIL (offline) and capture in chunks
hil.load_model(file=cpd, offlineMode=True, vhil_device=True)

frames = []
for i in range(0, len(signals), CHUNK):
    batch = signals[i:i + CHUNK]
    hil.start_simulation()
    hil.start_capture(duration=SIM_TIME, rate=CAPTURE_RATE, signals=batch)
    df = hil.get_capture_results(wait_capture=True)   # pandas DataFrame
    hil.stop_simulation()
    frames.append(df)
    print(f"captured {i + len(batch)}/{len(signals)}")

# runs are deterministic, so concatenating columns is consistent
data = pd.concat(frames, axis=1)
data = data.loc[:, ~data.columns.duplicated()]
data.to_csv(root / "bus_voltages_raw.csv")

# 4. Steady-state RMS per bus, in volts and per unit
def bus_base(name):
    m = re.search(r"(\d+)", name)
    n = int(m.group(1)) if m else 0
    return (V_BASE_GEN if 30 <= n <= 38 else V_BASE_HV) / np.sqrt(3)  # L-N rms

t = data.index.to_numpy(dtype=float)
win = t >= (t[-1] - RMS_WINDOW)

rows = []
for m in meters:
    row = {"bus": m}
    for ph in ("VAn", "VBn", "VCn"):
        v = data[f"{m}.{ph}"].to_numpy()[win]
        row[f"{ph}_rms"] = np.sqrt(np.mean(v**2))
    base = bus_base(m)
    for ph in ("VAn", "VBn", "VCn"):
        row[f"{ph}_pu"] = row[f"{ph}_rms"] / base
    rows.append(row)

summary = pd.DataFrame(rows).set_index("bus")
print(summary.round(4).to_string())
summary.to_csv(root / "bus_voltages_summary.csv")