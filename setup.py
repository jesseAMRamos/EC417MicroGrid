import math
from pathlib import Path
import pandas as pd
from typhoon.api.schematic_editor import SchematicAPI

PN_UNIT_SCALE = 1e5  # MW to W
GEN_RATING_MARGIN = 1.1  # 10% margin on generator rating

mdl = SchematicAPI()

root = Path(__file__).parent
model_file = root / "39bus12-8(1238am).tse"  # check exact name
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
gens = pd.read_excel(params_file, sheet_name="Generator Data")
loads = pd.read_excel(params_file, sheet_name="Load Data")
print(lines.columns.tolist())   # use this to fill in the column names below
print(gens.columns.tolist())    # use this to fill in the column names below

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

    correction_factor = 437.2  # Placeholder for any correction factor needed
    Rf = R * Zbase / length * correction_factor            # ohm/kmm
    Lf = X * Zbase / (length * W) *correction_factor         # H/km
    Cf = B / Zbase / (length * W/correction_factor)         # F/km

    set_prop(prop(tl, "R_metric"), diag(Rf))
    set_prop(prop(tl, "C_metric"), diag(Cf))
    set_prop(prop(tl, "L_metric"), diag(Lf))
    
    return 1
#config_TL(6, 11, 1, 1, 40)     # test; replace with a loop over `lines` once columns are confirmed


def add_const(name, value, position=(0, 0)):
    c = mdl.create_component("core/Constant", name=name, position=position)
    mdl.set_property_value(mdl.prop(c, "value"), value)
    return c


def gen_config(busNum: int, Pn: float, Pref: float, pf_ref: float, Vpu=1):
    generator = mdl.get_item(f"Gen_{busNum}")
    #print("Generator properties:", mdl.get_property_values(generator))
    #print("Configuring generator for bus", busNum, "with Pn:", Pn, "MW, Pref:", Pref, "pu, pf_ref:", pf_ref, "Vpu:", Vpu)
    pos = mdl.get_position(generator)
    set_prop(prop(generator, "Vn"), 16500)# from per unit input
    set_prop(prop(generator, "Sb"), Pn)# from per unit input
    set_prop(prop(generator, "Ts"), 0.0001)
    try: 
        #generator = mdl.create_component("core/Diesel Genset", name=f"gen #{busNum}", position=(pos[0]-500, pos[1]+300))
        #meter = mdl.get_item(f"Bus {busNum}")
        #posMeter = mdl.get_position(meter)
        pass
        #gnd = mdl.create_component("core/Ground", name=f"GND #{busNum}", position=(posMeter[0]-300, posMeter[1]+500))
        #print("Generator terminals:", [mdl.get_name(t) for t in mdl.get_items(generator, item_type=ITEM_TERMINAL)])
        #print("Meter terminals:", [mdl.get_name(t) for t in mdl.get_items(meter, item_type=ITEM_TERMINAL)])
    except Exception as e:
        print("failed to create meter",repr(e))
    #try:
    SIGNALS = ["Gen_On", "Vref", "wref", "Pref", "pf_ref",
    "Gen_OP_mode", "Gen_Control_mode", "Load_share_on", "Load_share"]
    values = {
        "Gen_On": 1,
        "Vref": 1,
        "wref": 1,
        "Pref": Pref,
        "pf_ref": pf_ref,
        "Gen_OP_mode": 2,
        "Gen_Control_mode": 0,   # placeholder: check what values this expects
        "Load_share_on": 0,
        "Load_share": 0,
    }
    gen_input = mdl.get_item(f"GenConfig #{busNum}")
    try:
        gen_input = mdl.create_component("core/Bus Join", name=f"GenConfig #{busNum}",
                                        position=(pos[0] - 150, pos[1] + 300))
    except Exception as e:
        gen_input = mdl.get_item(f"GenConfig #{busNum}")
    set_prop(prop(gen_input, "inputs"), len(SIGNALS))
    for i, sig in enumerate(SIGNALS):
        term_name = "in" if i == 0 else f"in{i}"
        c = None
        try:
            c = add_const(f"{sig} #{busNum} Generator", values[sig],(pos[0] - 200, pos[1] + 300 + 60 * i))
        except Exception as e:
            c = mdl.get_item(f"{sig} #{busNum} Generator")    
        mdl.create_connection(mdl.term(c, "out"), mdl.term(gen_input, term_name))
        print(f"Connected {sig} constant to GenConfig #{busNum} at terminal {term_name}")
    mdl.create_connection(mdl.term(gen_input, "out"), mdl.term(generator, "Inputs"))
    #except Exception as e:
    #    print("Faild to set generator config / parts exists already",repr(e))
    try: 
        #mdl.create_connection(mdl.term(generator, "A"), mdl.term(meter, "A-"))
        #mdl.create_connection(mdl.term(generator, "B"), mdl.term(meter,"B-"))
        #mdl.create_connection(mdl.term(generator, "C"), mdl.term(meter,"C-"))
        #mdl.create_connection(mdl.term(meter,"GND"),mdl.term(gnd,"node"))
        pass
    except Exception as e:
        print("failed to create generator connections",repr(e))
    return True

def load_config(busNum: int, Pload: float, Qload: float, Vn = 345000):
    load = mdl.get_item(f"CL_{busNum}")

    S = math.hypot(Pload, Qload)
    pf = abs(Pload) / S if S > 0 else 1.0
    pf = round(pf, 3)
    
    set_prop(prop(load, "Vn_3ph"), Vn)  # from per unit input
    set_prop(prop(load, "Sn_3ph"), Pload)  #in MW
    set_prop(prop(load, 'pf_mode_3ph'), "Lag")  
    set_prop(prop(load, "pf_3ph"), pf)
    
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
        pass
    except Exception as e:
        print(f"Error occurred while configuring TL_{fromB}_{toB}: {e}")

n_gen, missing_gen = 0, []
for _, g in gens.iterrows():
    busNum = int(g["Bus"])
    P_mw = float(g["P generation (MW)"])
    Q_mvar = float(g["Q generation (Mvar)"])
    Vpu = float(g["Voltage setpoint (pu)"])
 
    S = math.hypot(P_mw, Q_mvar)
    pf = abs(P_mw) / S if S > 0 else 1.0        # magnitude only; sign convention not applied
    #Pn_mw = P_mw * GEN_RATING_MARGIN
    Pref_pu = P_mw / S if S > 0 else 0.0
 
    #print(f"Gen bus {busNum}: P={P_mw} MW, Q={Q_mvar} Mvar, pf={pf:.3f}, "
    #     f"Pn={P_mw:.1f} MW, Pref={Pref_pu:.3f} pu, V={Vpu} pu")
    try:
        if gen_config(busNum, P_mw, Pref_pu, pf, Vpu):
            n_gen += 1
            print(f"Generator configured for bus {busNum}: P={P_mw} MW, Q={Q_mvar} Mvar, pf={pf:.3f}, ")
        else:
            missing_gen.append(busNum)
    except Exception as e:
        #pass
        print(f"Error configuring generator for bus {busNum}:", repr(e))
for _, l in loads.iterrows():
    busNum = int(l["Bus"])
    Pload_mw = float(l["P load (MW)"])*1e6
    Qload_mvar = float(l["Q load (Mvar)"])*1e6
    
    print(f"Load bus {busNum}: P={Pload_mw} W, Q={Qload_mvar} Var")
    try:
        load_config(busNum, Pload_mw, Qload_mvar)
    except Exception as e:
        print(f"Error configuring load for bus {busNum}:", repr(e))

mdl.save()
print("saved")
print(f"Total Transmission Lines configured: {count}")
