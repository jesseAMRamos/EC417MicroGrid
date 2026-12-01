import math
from pathlib import Path
import pandas as pd
from typhoon.api.schematic_editor import SchematicAPI

mdl = SchematicAPI()

root = Path(__file__).parent
model_file = root / "Frequency support of renewable grid using large scale ESS..tse"  # check exact name
params_file = root / "IEEE39_PDF_Source_Data.xlsx"

PowerBase = 100e6
VoltageBase = 16500
Zbase = VoltageBase**2 / PowerBase
W = 2 * math.pi * 60.0
LineLength = 40.0  # km, default value

print(model_file, model_file.exists())
print([p.name for p in root.glob("*.tse")]) 
mdl.load(str(model_file))

lines = pd.read_excel(params_file, sheet_name="Line Data")
print(lines.columns.tolist())   # use this to fill in the column names below

set_prop, prop = mdl.set_property_value, mdl.prop

def diag(v):
    return [[v, 0.0, 0.0], [0.0, v, 0.0], [0.0, 0.0, v]]

def config_TL(fromB, toB, R, X, length, B=0.0):
    tl = mdl.get_item(f"TL_{fromB}_{toB}")
    if tl is None:
        #print(f"TL_{fromB}_{toB} not found, skipping")
        return 1
    #print(f"Configuring TL_{fromB}_{toB} with R={R}, X={X}, B={B}, length={length}")
    set_prop(prop(tl, "model"), "PI")
    set_prop(prop(tl, "num_of_phases"), "3")
    set_prop(prop(tl, "model_def"), "RLC")
    set_prop(prop(tl, "unit_sys"), "metric")
    set_prop(prop(tl, "Length_metric"), length)
    Rf = R*Zbase/(length)
    Xf = X*Zbase/(length*W)
    
    set_prop(prop(tl, "R_metric"), diag(Rf))
    # Works under assuption of constant frequency
    if Xf <= 0:
        set_prop(prop(tl, "C_metric"), diag(Xf))
        set_prop(prop(tl, "L_metric"), diag(0))
    else:
        set_prop(prop(tl, "L_metric"), diag(Xf))
        set_prop(prop(tl, "C_metric"), diag(0))
    return 1
#config_TL(6, 11, 1, 1, 40)     # test; replace with a loop over `lines` once columns are confirmed
count = 0
for _, row in lines.iterrows():
    fromB = int(row["From bus"])
    toB = int(row["To bus"])
    R = float(row["R (pu)"])
    X = float(row["X (pu)"])
    B = float(row["B (pu)"]) if "B (pu)" in row and pd.notna(row["B (pu)"]) else 0.0
    length = LineLength
    
    print(f"Configuring TL_{fromB}_{toB} with R={R}, X={X}, B={B}, length={length}")
    try:
        count += config_TL(fromB, toB, R, X, length, B)
    except Exception as e:
        print(f"Error occurred while configuring TL_{fromB}_{toB}: {e}")
mdl.save()
print("saved")
print(f"Total Transmission Lines configured: {count}")
