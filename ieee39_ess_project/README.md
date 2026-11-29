# IEEE 39-Bus Network Model for ESS Frequency Support

**Project:** Frequency Support of Renewable Grid Using Large-Scale Energy Storage Systems  
**Network:** IEEE 39-bus New England test system  
**Last updated:** November 29, 2026  
**Current milestone:** Steady-state network construction and power-flow convergence  
**Project status:** Network model implemented; source-case validation and dynamic/ESS modeling remain to be done.

---

## 1. Project overview

The goal of this project is to study how a large-scale battery energy storage system (ESS) can help support grid frequency when the power system experiences a disturbance.

The IEEE 39-bus New England test system is being used as the electrical network. The intended study will eventually:

1. Build the IEEE 39-bus network from the project case data.
2. Establish a steady-state operating point using a power-flow calculation.
3. Add an ESS connected to a selected bus.
4. Apply a disturbance, such as a sudden load increase or generator outage.
5. Compare system frequency response with and without ESS support.
6. Evaluate frequency nadir, settling time, battery power, energy use, and state of charge (SOC).
7. Explore renewable generation changes and how ESS control settings affect performance.

**Important distinction:** The work completed so far is a *steady-state power-flow network model*. It is not yet a time-domain dynamic simulation. A converged power flow tells us that the electrical network has a consistent operating point; it does not, by itself, simulate frequency changing over time after a disturbance.

## 2. Current project status and bookmark

As of November 29, 2026:

| Item | Status | Notes |
|---|---|---|
| Python 3.13 virtual environment | Verified | Windows project environment |
| Required Python packages installed | Verified | Exact installed versions have not yet been recorded |
| Case data transcribed into Excel | Implemented | Workbook is the model's input source |
| Source data totals/counts checked | Partially verified | Load and generation totals and component counts were checked |
| Nominal bus voltage values checked against RAW file | Verified | RAW records list 1.0000 kV for all 39 buses |
| Pandapower network built from Excel | Verified | Expected component counts were produced |
| Newton-Raphson power flow | Converged | See results below |
| Calculated voltages/angles compared with source case | Pending | This is the next task |
| ESS model and frequency controller | Pending | Not implemented |
| Time-domain disturbance simulation | Pending | Not implemented |
| Renewable variability cases | Pending | Planned extension |
| Final README and group handoff | In progress | Update this document as the project develops |

### Latest successful run

Command:

```powershell
python src\network_model.py
```

Output (November 29, 2026):

```text
IEEE 39-Bus Network
-------------------
Number of buses:        39
Number of lines:        34
Number of transformers: 12
Number of generators:   9
Number of external grids: 1
Number of loads:        19
Number of shunts:       70

Power Flow Results
------------------
Power flow converged: True
Total load:           6149.50 MW
Total generation:     6194.42 MW
Minimum bus voltage:  0.9575 pu
Maximum bus voltage:  1.0635 pu
```

The calculated active-power difference is:

\[
P_{\mathrm{generation}}-P_{\mathrm{load}}
=6194.42-6149.50=44.92\ \mathrm{MW}
\]

This is the network's calculated active-power loss for this operating point (subject to the accuracy of the model representation).

The bus-voltage range is within the 0.90–1.10 pu limits currently entered in the workbook. This is a useful sanity check, but it does **not** prove that every network parameter has been transcribed and modeled correctly. The next validation step is to compare all 39 calculated voltage magnitudes and angles against the original solved case.

### Bookmark: where to resume

**Resume here next time: validate the power-flow solution bus by bus.**

1. Read the source voltage magnitude and angle columns from `data/IEEE39_PDF_Source_Data.xlsx`, sheet `Bus Data`.
2. Compare them with `net.res_bus.vm_pu` and `net.res_bus.va_degree`.
3. Report the maximum absolute voltage-magnitude difference and maximum absolute angle difference, including the bus numbers where they occur.
4. Investigate any meaningful mismatch before starting dynamic simulation. Transformer tap representation and line charging are especially important items to review.
5. Once the steady-state case is validated, save a reproducible baseline result and move on to the ESS/dynamic model.

Do not describe the model as fully validated until this comparison and any necessary corrections are complete.

---

## 3. Project folder structure

The intended structure is:

```text
ieee39_ess_project/
│
├── data/
│   └── IEEE39_PDF_Source_Data.xlsx
│
├── src/
│   └── network_model.py
│
├── main.py                 # May be used as a project entry point;
│                           # the currently verified command runs network_model.py directly.
│
├── requirements.txt        # Recommended to create after recording package versions.
├── README.md
└── .venv/                  # Local virtual environment; do not share this folder.
```

### What each part does

- `data/`: Holds the case data used to build the network. The Excel workbook is the input to the Python model.
- `src/network_model.py`: Reads the workbook and creates the pandapower network. It also runs the power flow and prints a summary.
- `main.py`: Can later coordinate the full project (network construction, ESS setup, simulations, plots, and result export). The current verified workflow does not depend on it.
- `requirements.txt`: Lists Python package dependencies so teammates can recreate the environment.
- `.venv/`: A local Python environment containing this project's installed packages. Each teammate should create their own environment rather than copying this folder.

Run commands from the project root (the folder containing `data`, `src`, and this README).

---

## 4. Source data and modeling choices

### 4.1 Data source

The project workbook, `data/IEEE39_PDF_Source_Data.xlsx`, is a structured transcription of the IEEE 39-bus case information assembled in the project's case report from the original case files (including the RAW case data). The workbook is organized into these sheets:

1. `Case Summary`
2. `Bus Data`
3. `Load Data`
4. `Fixed Shunts`
5. `Generator Data`
6. `Line Data`
7. `Transformer Data`
8. `Notes`

The model reads the workbook rather than calling pandapower's built-in `case39()` network. This is deliberate: the project is intended to use the case data selected and checked by the team.

### 4.2 System-level data

- System base power: **100 MVA**
- Nominal frequency: **60 Hz**
- Number of buses: **39**
- Generators in source data: **10**, at buses 30–39
- Loads: **19 nonzero load records**
- Fixed shunts: **2**
- Transmission branches represented as impedance elements: **34**
- Transformers: **12**

The source records list 10 generator buses, even though the case title in one source header describes the system as having 9 generators. In the pandapower implementation, bus 31 is represented by the single external-grid/slack element, leaving 9 ordinary generator (`gen`) elements. This explains why the program reports 9 generators plus 1 external grid.

### 4.3 Slack bus treatment

Bus 31 is the slack (swing/reference) bus in the source case.

In pandapower, it is represented with `pp.create_ext_grid()` rather than `pp.create_gen()`. The external grid establishes the voltage magnitude and angle reference and supplies or absorbs the active/reactive power needed to balance the solved network.

Consequently, the slack-bus active power is calculated by the power-flow solver. It is not forced to remain exactly at the source table's rounded 571.3 MW value. The source RAW record gives a more precise scheduled value of approximately 571.285 MW, but the solved slack output can differ because it balances network losses and the rest of the operating point.

### 4.4 Nominal bus voltage values

The original RAW bus records list `BASKV = 1.0000` for all 39 buses. The workbook's `Voltage base (kV)` column was therefore populated with 1.0 for every bus.

This is unusual compared with the physical voltage levels often associated with the New England test system. It has been preserved because it is what the selected RAW file records. Do not silently replace these values with assumed transmission or generator-terminal voltage levels. If the team later obtains a different authoritative case version with different base voltages, reconcile the source files and document the change.

### 4.5 Lines and line charging

The source gives line resistance `R`, reactance `X`, and total shunt charging susceptance `B` in per unit on a 100 MVA base.

- The series `R` and `X` are entered as pandapower impedance elements.
- The total line charging is approximated as half at each end of the branch.
- Positive capacitive susceptance is represented using negative `q_mvar` in pandapower shunt elements (pandapower uses positive shunt reactive power for absorption and negative for injection).

This creates two line-charging shunt elements per line: 34 × 2 = 68. Together with the 2 fixed shunts from the workbook, the program reports 70 shunts.

The split-shunt representation is a modeling choice that should be checked against the original case's branch model and solved bus voltages.

### 4.6 Transformers and tap settings

The 12 transformer records are represented with `pp.create_transformer_from_parameters()`. The code converts per-unit resistance/reactance into the percentage parameters expected by that pandapower function, using the 100 MVA system base.

The current implementation approximates the source tap ratio as a fixed tap setting. In particular, the transformer between buses 31 and 6 has voltage-control/tap-control information in the source case, but the current code represents its listed operating tap as fixed. Automatic tap control is not yet modeled.

The tap ratio direction, tap side, and resulting voltage effect must be checked during the bus-by-bus validation. Do not assume that convergence alone confirms the tap convention is correct.

### 4.7 Generator representation

- The nine non-slack generator records become pandapower `gen` elements.
- Their active-power setpoints, voltage setpoints, and reactive-power limits are passed into the model.
- Bus 31 is the external grid/slack element.
- The current power-flow call does not explicitly enable reactive-power-limit enforcement. The `min_q_mvar` and `max_q_mvar` values are stored on the generator elements, but enforcement needs to be deliberately configured and checked if required by the study.

The source reactive-power values are operating-point data. The power-flow solver calculates reactive output for voltage-controlling generators; the calculated values should be compared with the source case during validation.

---

## 5. Dependencies

The project uses Python and the following packages:

| Package | Why it is used |
|---|---|
| `pandapower` | Creates the electrical network and solves AC power flow |
| `pandas` | Reads and handles the Excel tables |
| `numpy` | Numerical arrays and calculations; also a dependency used by the scientific Python stack |
| `matplotlib` | Planned plots of network and simulation results |
| `scipy` | Scientific/numerical routines; may be used by dependencies and future analysis |
| `openpyxl` | Allows pandas to read `.xlsx` workbooks |
| `numba` | Optional acceleration for supported pandapower calculations; not currently installed |

The project has been run successfully in a **Python 3.13** virtual environment on Windows. The exact package versions have not yet been captured. For reproducibility, record them from the working environment before pinning `requirements.txt`:

```powershell
python --version
python -m pip show pandapower numpy pandas matplotlib scipy openpyxl numba
python -m pip freeze
```

`numba` is optional. The current run printed a warning that numba could not be imported and that execution may be slower. This was not an error: the power flow still converged. It can be installed later if compatible with the team's environment and useful for performance.

---

## 6. Setting up the project on Windows

### 6.1 Install Python

Install Python 3.13. During setup, make sure the Python launcher is available. In PowerShell, check:

```powershell
py -3.13 --version
```

The project previously encountered a package-build problem under a newer Python 3.15 preview/development environment. Switching to Python 3.13 resolved the installation issue. Use Python 3.13 unless the team deliberately tests and adopts another supported version.

### 6.2 Open the project folder

In VS Code, open the folder:

```text
C:\Users\NicaL\OneDrive\ieee39_ess_project
```

Open a new PowerShell terminal and make sure the terminal is in the project root.

### 6.3 Create and activate a virtual environment

Run these commands once per teammate's computer:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

A successful activation normally adds `(.venv)` to the beginning of the PowerShell prompt.

If PowerShell blocks activation because of the execution policy, use the policy approved for your computer/account or activate the environment using the VS Code Python interpreter selector. Do not change a system-wide security policy without understanding the effect.

### 6.4 Install packages

```powershell
python -m pip install pandapower numpy pandas matplotlib scipy openpyxl
```

Check that Python is using the virtual environment:

```powershell
python --version
python -m pip --version
```

The paths printed by pip should point into the project's `.venv` directory.

### 6.5 Select the interpreter in VS Code

Use **Python: Select Interpreter** from the VS Code Command Palette and choose:

```text
.\.venv\Scripts\python.exe
```

This helps ensure that VS Code runs the same Python environment where the packages were installed.

---

## 7. How to run the current model

### 7.1 Confirm the files are in the expected locations

```text
ieee39_ess_project/
├── data/
│   └── IEEE39_PDF_Source_Data.xlsx
└── src/
    └── network_model.py
```

The workbook filename and sheet names must match the names expected by the code.

### 7.2 Activate the environment

From the project root:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 7.3 Run the network model

```powershell
python src\network_model.py
```

The script will:

1. Locate the project folder based on the location of `network_model.py`.
2. Read all sheets in the Excel workbook.
3. Create an empty pandapower network.
4. Add buses, loads, generators, the slack source, branches, transformers, and shunts.
5. Run an AC Newton-Raphson power flow.
6. Print component counts and, if the power flow converges, a short result summary.

### 7.4 Run from another working directory

The data path is built relative to the Python file using `Path(__file__).resolve()`. This is intended to make the workbook lookup independent of the terminal's current directory, provided the project folder structure and workbook filename remain unchanged.

The simplest and recommended method is still to run the command from the project root.

---

## 8. Explanation of the Python code

This section explains the main Python language features used in `src/network_model.py`.

### `from pathlib import Path`

Imports Python's path-handling class. It is used to build file paths in a way that works across operating systems.

### `Path(__file__).resolve()`

- `__file__` is the path of the current Python source file.
- `Path(...)` turns that path into a path object.
- `.resolve()` makes it an absolute, normalized path.

### `.parent`

Gets the containing folder. In this project, the parent of `src/network_model.py` is the `src` folder; the parent of that folder is the project root.

### `PROJECT_DIR / "data" / "IEEE39_PDF_Source_Data.xlsx"`

The `/` operator on a `Path` object joins path components. It is not ordinary numerical division in this context.

### `pd.read_excel(DATA_FILE, sheet_name=None)`

Reads the Excel workbook. `sheet_name=None` tells pandas to load every worksheet into a dictionary-like object, with sheet names as keys.

For example:

```python
buses = data["Bus Data"]
loads = data["Load Data"]
```

selects the corresponding worksheet tables.

### `.iterrows()`

```python
for _, row in buses.iterrows():
    ...
```

Loops through a pandas DataFrame one row at a time. Each `row` contains the values for one bus or component. The underscore `_` is used because the row index is not needed in that loop.

### `int(...)` and `float(...)`

Convert workbook values into numeric Python types. For example, bus numbers are converted to integers, while power and voltage values are converted to floating-point numbers.

### `bus_map = {}`

Creates an empty Python dictionary. The code stores a mapping between the bus number in the source case (such as 31) and the internal bus index assigned by pandapower.

This matters because pandapower uses its own element indices. The source bus number and pandapower's internal index should not be assumed to be identical in every model.

### `bus_map[bus_number]`

Looks up the pandapower bus index associated with a source-case bus number.

### `dataframe.loc[...]`

`.loc` selects rows by a condition or label. For example, the code uses it to find the generator row for bus 31 and the nominal voltage of a transformer terminal bus.

### `.iloc[0]`

Selects the first row by integer position. It is used after filtering to retrieve the matching record.

### `f"..."` (formatted strings)

An f-string inserts variable values into text:

```python
name = f"Generator at bus {bus_number}"
```

This creates readable element names.

### `len(...)`

Returns the number of rows/elements in a table. The summary uses it to report the number of buses, lines, transformers, and other elements.

### `.sum()`, `.min()`, and `.max()`

Pandas/NumPy numerical methods:

- `.sum()` adds values, such as total load.
- `.min()` finds the smallest value, such as minimum bus voltage.
- `.max()` finds the largest value, such as maximum bus voltage.

### `if not net.converged:`

Checks whether the power-flow solver reported convergence. If it did not converge, the summary prints a warning and stops before trying to report results that may not be valid.

### `return net`

Returns the network object from a function so another part of the program can use it.

### `if __name__ == "__main__":`

This is a standard Python pattern. It means “run this block only when this file is executed directly.” If another Python file imports `network_model.py`, the block does not automatically run.

---

## 9. Explanation of the pandapower functions

Pandapower is a Python package for modeling and analyzing electrical power systems. The functions below are the main ones used in this project.

### `pp.create_empty_network(...)`

Creates a blank electrical network container. It does not automatically add the IEEE 39-bus system.

The code specifies:
- `name`: a descriptive network name.
- `sn_mva=100.0`: the network's power base.
- `f_hz=60.0`: the nominal system frequency.

All buses and electrical components are added afterward.

### `pp.create_bus(...)`

Creates one bus (an electrical connection node).

The code provides:
- `vn_kv`: nominal voltage base in kV.
- `name`: readable bus label.
- `min_vm_pu` and `max_vm_pu`: minimum and maximum voltage magnitudes in per unit.

A bus is where generators, loads, branches, transformers, and shunts connect.

### `pp.create_load(...)`

Adds a constant-power load to a bus.

- `p_mw`: active power demand in MW.
- `q_mvar`: reactive power demand in Mvar.

Positive values represent consumption in the normal load convention.

### `pp.create_gen(...)`

Adds a voltage-controlled generator (a PV generator in the power-flow model).

- `p_mw`: active-power setpoint.
- `vm_pu`: target voltage magnitude.
- `min_q_mvar` / `max_q_mvar`: reactive-power limits stored for the generator.
- `bus`: the bus to which the generator is connected.

The power-flow solver calculates the reactive power needed to maintain the voltage target, subject to the options used for the calculation. In the current code, reactive-limit enforcement has not been explicitly enabled.

### `pp.create_ext_grid(...)`

Adds the external grid, which is used here as the slack/reference source at bus 31.

It establishes the reference voltage magnitude (and the angle reference, normally 0 degrees) and balances the active and reactive power mismatch in the power flow. This is why the slack-bus output is solved rather than held to the source schedule.

### `pp.create_impedance(...)`

Adds a branch represented directly by per-unit series impedance. It is appropriate for entering the source case's `R` and `X` values without first converting them into physical ohms.

The code supplies:
- `from_bus` and `to_bus`: branch endpoints.
- `rft_pu`, `xft_pu`: forward-direction resistance and reactance.
- `rtf_pu`, `xtf_pu`: reverse-direction resistance and reactance.
- `sn_mva`: the impedance element's power base.

The source case gives the same series R/X in both directions, so the code uses the same values for forward and reverse directions.

### `pp.create_shunt(...)`

Adds a shunt element connected between a bus and ground. It can represent fixed capacitive or inductive reactive power and conductance.

The project uses it for:
- The two fixed shunts in the source data.
- The two half-line-charging equivalents for every transmission line.

The sign of `q_mvar` matters. In pandapower's convention, positive shunt reactive power represents absorption, while negative shunt reactive power represents capacitive injection.

### `pp.create_transformer_from_parameters(...)`

Creates a transformer using electrical parameters rather than selecting a standard transformer type from a library.

The current code calculates:
- `vkr_percent` from the per-unit resistance.
- `vk_percent` from the magnitude of the per-unit impedance.
- Nominal high- and low-side voltages from the bus data.
- Tap-related parameters from the source tap ratio.

`pfe_kw=0.0` and `i0_percent=0.0` mean the current model neglects transformer iron/core losses and no-load current. These are simplifications and should be documented if more detailed transformer data become available.

### `pp.runpp(...)`

Runs an AC power-flow calculation (also called load flow).

The current options include:
- `algorithm="nr"`: use the Newton-Raphson numerical method.
- `max_iteration=30`: allow up to 30 solver iterations.
- `calculate_voltage_angles=True`: calculate bus voltage angles as well as magnitudes.

A successful run sets `net.converged` to `True` and populates result tables such as:
- `net.res_bus`: bus voltage magnitudes and angles.
- `net.res_gen`: generator active/reactive power results.
- `net.res_ext_grid`: external-grid active/reactive power.
- Other `net.res_*` tables for loads and network elements.

A converged result is a mathematical solution for the model as entered. It is not proof that the model exactly matches the source case.

---

## 10. Understanding the current power-flow results

### Per-unit voltage

Per unit (pu) expresses a quantity relative to a chosen base. For voltage:

\[
V_{\mathrm{pu}}=\frac{V_{\mathrm{actual}}}{V_{\mathrm{base}}}
\]

A voltage of 1.0 pu equals the chosen nominal/base voltage. A value of 0.9575 pu is 95.75% of the nominal voltage base.

### Active and reactive power

- **MW (megawatts):** active power, which does useful work and is associated with energy transfer.
- **Mvar (megavars):** reactive power, which supports electric and magnetic fields in AC equipment and affects voltage.
- **MVA:** apparent power, combining active and reactive power.
- **MVA base:** the reference power used for per-unit quantities.

### Why generation is greater than load

The generators must supply both the loads and network losses. In this run:

- Load = 6149.50 MW
- Generation = 6194.42 MW
- Difference = 44.92 MW

This difference is the calculated active-power loss in the network for the solved operating point.

### What convergence does and does not establish

Convergence establishes that the solver found a solution for the network as represented. It does not establish that:
- Every source value was transcribed correctly.
- Transformer tap direction and magnitude are correct.
- All shunt and line-charging signs are correct.
- Generator reactive-power limits are being enforced as intended.
- The result matches the original source case's solved voltages and angles.
- The model includes generator, load, inverter, or battery dynamics.

That is why the source-case comparison is the next milestone.

---

## 11. Planned next steps

### Stage A — Validate the steady-state network (next)

1. Add a bus-by-bus comparison between the workbook's source voltage magnitude/angle and `net.res_bus`.
2. Report maximum absolute errors and the bus numbers where they occur.
3. Investigate differences in:
   - Transformer tap ratio and tap-side convention.
   - The controlled transformer between buses 31 and 6.
   - Line charging and fixed-shunt sign conventions.
   - Generator voltage setpoints and reactive-power limits.
   - Any source rounding or differences between file versions.
4. Compare total generation, load, and losses with the reference solved case.
5. Record the final validated baseline settings.

### Stage B — Make the project reproducible

1. Capture exact dependency versions with `python -m pip freeze`.
2. Create `requirements.txt` from the tested environment.
3. Add a single top-level run script (`main.py`) that calls the network-building and simulation functions in a clear order.
4. Add result export (for example, CSV or Excel) and plots for the validated base case.
5. Ensure a teammate can clone/copy the project data and run it using only the README instructions.

### Stage C — Add ESS representation

Decide and document:
- ESS connection bus.
- Battery energy capacity (MWh).
- Maximum charge/discharge power (MW).
- Initial and minimum/maximum SOC.
- Charge/discharge efficiency.
- Inverter apparent-power limit (MVA).
- Whether the ESS is modeled as a simplified controlled power injection or with a more detailed inverter model.

A steady-state power-flow element can represent an ESS's charging or discharging power, but it does not automatically represent battery energy, SOC, or dynamic frequency response. Those need additional state and control equations.

### Stage D — Add dynamic frequency response

A time-domain model will need suitable dynamic representations, such as:
- Generator inertia and damping.
- Governor/turbine response where relevant.
- Load-frequency behavior if included.
- ESS active-power/frequency controller.
- Battery power and SOC constraints.
- Disturbance definition and simulation time step.

Possible disturbance cases:
- Sudden load increase.
- Generator trip/outage.
- Renewable generation increase/decrease.

Compare at least:
1. Base case without ESS response.
2. Same disturbance with ESS frequency support enabled.

Useful metrics:
- Frequency nadir (minimum frequency after disturbance).
- Rate of change of frequency (RoCoF), if modeled and measured reliably.
- Settling time.
- Peak ESS power.
- Energy delivered/absorbed.
- Minimum and final SOC.

**Modeling decision to make:** Pandapower is well suited to steady-state power flow and related analyses. It is not, by itself, a full generator-and-inverter electromagnetic or electromechanical time-domain simulator. The team must choose an appropriate dynamic simulation framework or implement and validate the required differential-equation model. Do not treat repeated static power flows as a substitute for a dynamic frequency simulation unless the method is explicitly justified.

### Stage E — Renewable generation scenarios

After the baseline ESS frequency model works:
- Add renewable generation at selected buses.
- Define output profiles or step changes.
- Test ESS performance under renewable variability and grid disturbances.
- Compare controller settings and the trade-off between frequency support and battery energy use.

---

## 12. Troubleshooting

### `FileNotFoundError` for the Excel workbook

Check:
- The workbook is named exactly `IEEE39_PDF_Source_Data.xlsx`.
- It is inside the project's `data` folder.
- The `data` folder is at the project root, alongside `src`.
- You are running the intended copy of `network_model.py`.

### `ModuleNotFoundError: No module named ...`

Activate the virtual environment and install the missing package:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install <package-name>
```

Use `python -m pip` rather than plain `pip` to help ensure packages are installed into the same interpreter that runs the script.

### Pandas reports a missing worksheet or column

The workbook sheet names and column headings must match the names used in `network_model.py`. Do not rename them without updating the code.

### Power flow does not converge

Do not immediately change arbitrary values. First check:
1. Workbook values and units.
2. Bus numbers and branch endpoints.
3. Transformer tap values and tap conventions.
4. Line and shunt signs.
5. Generator voltage setpoints and reactive limits.
6. Whether the network is connected and the intended slack bus exists.

Save the complete error message and traceback so the issue can be diagnosed.

### `numba` warning

The warning that numba cannot be imported is informational in the current run. It means some calculations may run more slowly. Since the power flow converged, numba is not currently a blocker.

### Python version / package build issues

Use the tested Python 3.13 environment. The earlier package installation issue occurred under Python 3.15, where a dependency attempted a source build and failed due to missing Visual Studio build tooling. Avoid switching Python versions mid-project without rebuilding the virtual environment and retesting all dependencies.

---

## 13. Good practices for the team

- Keep the source workbook unchanged as the reference input. If data are corrected, document the source and date of the correction.
- Do not use `pandapower.networks.case39()` as a replacement for the project workbook unless the team intentionally changes its source-data decision.
- Keep raw source values, model assumptions, and calculated results clearly separated.
- Use descriptive variable and element names.
- Save the exact commands and package versions that successfully reproduce each milestone.
- Record changes to transformer taps, shunts, generator limits, or bus bases.
- Do not call a result “validated” solely because the solver converged.
- Keep a known-good copy or version-control commit before major changes.
- Do not share the `.venv` folder; each teammate should recreate it from the dependency list.
- Update this README when the code, model assumptions, dependencies, or run commands change.

---

## 14. Quick-start checklist for a teammate

- [ ] Install Python 3.13.
- [ ] Open the project root folder.
- [ ] Create and activate `.venv`.
- [ ] Install the listed packages (or install from `requirements.txt` once it is created).
- [ ] Confirm the Excel workbook is in `data/`.
- [ ] Run `python src\network_model.py`.
- [ ] Confirm the component counts and power-flow convergence.
- [ ] Read the current bookmark in Section 2 before continuing development.

---

## 15. Current limitations to keep visible

1. The model has converged, but source-case voltage magnitude and angle validation is still pending.
2. The source RAW bus base voltage of 1.0 kV at every bus is unusual; it is preserved exactly as recorded and should be reconciled only against an authoritative alternate source.
3. The transformer tap settings are represented as fixed operating-point ratios; automatic tap control is not yet implemented.
4. Transformer core/no-load losses are set to zero in the current parameterization.
5. Generator reactive-power-limit enforcement has not been explicitly enabled in the current power-flow call.
6. Line charging is represented by equivalent shunts split equally between branch ends.
7. The current model is steady-state only. It does not yet simulate frequency dynamics, generator inertia/governors, inverter controls, battery SOC, or ESS energy limits.
8. Exact package versions have not yet been captured.

These are not all necessarily errors. They are assumptions, simplifications, or unfinished validation tasks that should be reviewed and either justified, improved, or clearly retained as project limitations.
