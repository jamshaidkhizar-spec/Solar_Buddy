# app.py
import streamlit as st
import pandas as pd
import math
import matplotlib.pyplot as plt
from io import StringIO

# -----------------------
# Page setup + style
# -----------------------
st.set_page_config(page_title="Solar Buddy 🌞", layout="wide")

# small Gen-Z-ish CSS
st.markdown(
    """
    <style>
    .big-title { font-size:34px; font-weight:700; }
    .sub { color:#6b7280; }
    .card { background: linear-gradient(90deg, #fff, #f8fafc); padding:14px; border-radius:12px; box-shadow: 0 4px 18px rgba(0,0,0,0.06); }
    </style>
    """,
    unsafe_allow_html=True,
)

# -----------------------
# Helper functions
# -----------------------
def energy_wh(watt, hours):
    return watt * hours

def panels_needed(total_wh, panel_watt, sun_hours, efficiency):
    per_panel_wh = panel_watt * sun_hours * efficiency
    if per_panel_wh <= 0:
        return math.inf, per_panel_wh
    n = math.ceil(total_wh / per_panel_wh)
    return int(n), per_panel_wh

def format_kwh(wh):
    return wh / 1000.0

def co2_saved_kg(kwh_per_year, co2_factor=0.92):
    return kwh_per_year * co2_factor

def parse_csv_text(text):
    """Parse pasted CSV/text lines: name,watt,hours"""
    rows = []
    if not text:
        return rows
    for ln in text.strip().splitlines():
        ln = ln.strip()
        if not ln:
            continue
        parts = [p.strip() for p in ln.split(",")]
        if len(parts) >= 3:
            name = parts[0]
            try:
                watt = float(parts[1])
            except:
                watt = 0.0
            try:
                hours = float(parts[2])
            except:
                hours = 0.0
            rows.append({"name": name, "watt": watt, "hours": hours})
    return rows

# -----------------------
# Session state defaults
# -----------------------
if "rows" not in st.session_state:
    st.session_state.rows = []  # list of dicts: name,watt,hours

if "calculated" not in st.session_state:
    st.session_state.calculated = False

if "calc_df" not in st.session_state:
    st.session_state.calc_df = pd.DataFrame(columns=["name","watt","hours","energy_wh"])

# -----------------------
# Sidebar: adjustable assumptions
# -----------------------
st.sidebar.title("⚙️ Settings")
panel_watt = st.sidebar.number_input("Panel power (W)", min_value=50, value=350, step=10)
sun_hours = st.sidebar.number_input("Avg sunlight hours/day", min_value=0.0, value=5.0, step=0.5, format="%.1f")
efficiency_pct = st.sidebar.slider("System efficiency (%)", min_value=10, max_value=100, value=80, step=1)
efficiency = efficiency_pct / 100.0
panel_cost = st.sidebar.number_input("Cost per panel (currency)", min_value=0.0, value=200.0, step=1.0)
latitude = st.sidebar.number_input("Latitude (°) for tilt", value=25.0, min_value=-90.0, max_value=90.0, step=0.1)

# -----------------------
# App header
# -----------------------
st.markdown('<div class="big-title">Solar Buddy 🌞</div>', unsafe_allow_html=True)
st.markdown('<div class="sub">Enter appliances (empty start). Click Calculate to see results — inputs hidden while results show (no trembling).</div>', unsafe_allow_html=True)
st.markdown("")

# -----------------------
# INPUT MODE (only shown when not calculated)
# -----------------------
if not st.session_state.calculated:
    st.markdown("## 📝 Add appliances")
    left, right = st.columns([2,1])
    with left:
        st.write("**Paste CSV (name,watt,hours)** — one appliance per line")
        csv_text = st.text_area("Paste CSV here", placeholder="Fan,75,8\nRefrigerator,150,24\nLED Bulb,10,5", height=140)
        if st.button("📥 Import CSV"):
            new_rows = parse_csv_text(csv_text)
            if new_rows:
                st.session_state.rows.extend(new_rows)
                st.success(f"Imported {len(new_rows)} rows")
            else:
                st.warning("No valid rows found in pasted text.")
    with right:
        st.write("**Add single appliance**")
        with st.form("add_one", clear_on_submit=True):
            n_name = st.text_input("Name", value="")
            n_watt = st.number_input("Watt (W)", min_value=0.0, value=0.0)
            n_hours = st.number_input("Hours/day", min_value=0.0, value=0.0)
            submitted = st.form_submit_button("➕ Add")
            if submitted:
                if n_name.strip() == "":
                    n_name = f"Appliance {len(st.session_state.rows)+1}"
                st.session_state.rows.append({"name": n_name, "watt": float(n_watt), "hours": float(n_hours)})
                st.success("Added")

    st.markdown("#### Current appliances")
    if st.session_state.rows:
        df = pd.DataFrame(st.session_state.rows)
        st.dataframe(df.reset_index(drop=True))
        colA, colB, colC = st.columns([1,1,1])
        if colA.button("🧹 Clear all"):
            st.session_state.rows = []
            st.rerun()
        if colB.button("↩️ Remove last"):
            if st.session_state.rows:
                st.session_state.rows.pop()
                st.rerun()
        if colC.button("🚀 Calculate"):
            if len(st.session_state.rows) == 0:
                st.warning("Add at least one appliance before calculating.")
            else:
                df_calc = pd.DataFrame(st.session_state.rows)
                df_calc["energy_wh"] = df_calc.apply(lambda r: energy_wh(r["watt"], r["hours"]), axis=1)
                st.session_state.calc_df = df_calc.copy()
                st.session_state.calculated = True
                st.rerun()
    else:
        st.info("No appliances yet. Use the form or paste CSV to add appliances.")
    st.markdown("---")
    st.write("Tip: when results are shown you can click **Edit inputs** to modify your appliances again.")

# -----------------------
# RESULTS MODE (shown when calculated)
# -----------------------
else:
    calc_df = st.session_state.calc_df.copy()
    total_daily_wh = calc_df["energy_wh"].sum()
    total_daily_kwh = format_kwh(total_daily_wh)
    panels, per_panel_wh = panels_needed(total_daily_wh, panel_watt, sun_hours, efficiency)
    total_production_wh = panels * per_panel_wh
    total_production_kwh = format_kwh(total_production_wh)
    tilt = float(latitude)
    total_cost = panels * panel_cost
    annual_production_kwh = total_production_kwh * 365
    annual_co2_saved_kg = co2_saved_kg(annual_production_kwh)

    hcol1, hcol2 = st.columns([4,1])
    with hcol1:
        st.markdown("## ✅ Results")
        st.markdown("Below are the calculated results based on the appliances you entered (inputs are locked while viewing results).")
    with hcol2:
        if st.button("✏️ Edit inputs"):
            st.session_state.calculated = False
            st.rerun()

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("⚡ Daily consumption", f"{total_daily_kwh:.2f} kWh")
    k2.metric("🔆 Panels required", f"{panels}")
    k3.metric("☀️ Daily production", f"{total_production_kwh:.2f} kWh")
    k4.metric("📐 Tilt angle", f"{tilt:.1f}°")

    st.markdown("### 🧾 Appliance breakdown (snapshot)")
    st.dataframe(calc_df[["name","watt","hours","energy_wh"]].reset_index(drop=True))

    st.markdown("### 🎨 Visuals")
    colA, colB = st.columns(2)
    with colA:
        st.caption("Energy share (daily Wh)")
        fig1, ax1 = plt.subplots(figsize=(5,5))
        if total_daily_wh > 0:
            ax1.pie(calc_df["energy_wh"], labels=calc_df["name"], autopct=lambda p: f"{p:.0f}%")
            ax1.set_title("Consumption split")
            st.pyplot(fig1)
        else:
            st.info("No consumption to plot.")
    with colB:
        st.caption("Production vs Consumption (kWh/day)")
        fig2, ax2 = plt.subplots(figsize=(5,4))
        ax2.bar(["Consumption", "Production"], [total_daily_kwh, total_production_kwh])
        ax2.set_ylabel("kWh/day")
        st.pyplot(fig2)

    st.markdown("### 📊 Detailed results")
    st.write(
        f"- **Total daily consumption:** {total_daily_wh:.0f} Wh ({total_daily_kwh:.2f} kWh)\n"
        f"- **Energy per panel (daily, after efficiency):** {per_panel_wh:.0f} Wh ({format_kwh(per_panel_wh):.2f} kWh)\n"
        f"- **Panels required (rounded up):** {panels}\n"
        f"- **Estimated daily production (all panels):** {total_production_wh:.0f} Wh ({total_production_kwh:.2f} kWh)\n"
        f"- **Estimated system cost:** {total_cost:.2f}\n"
        f"- **Estimated annual production:** {annual_production_kwh:.0f} kWh/year\n"
        f"- **Estimated annual CO₂ avoided:** {annual_co2_saved_kg:.0f} kg CO₂/year\n"
    )

    csv_buf = StringIO()
    out_df = calc_df.copy()
    out_df.to_csv(csv_buf, index=False)
    csv_buf.seek(0)
    st.download_button("⬇️ Download appliance snapshot CSV", data=csv_buf.getvalue(), file_name="solar_snapshot.csv", mime="text/csv")

    foot1, foot2 = st.columns([1,1])
    if foot1.button("🔁 Recalculate (with same inputs)"):
        st.session_state.calc_df = calc_df.copy()
        st.rerun()
    if foot2.button("🧹 Reset all (clear inputs & results)"):
        st.session_state.rows = []
        st.session_state.calc_df = pd.DataFrame(columns=["name","watt","hours","energy_wh"])
        st.session_state.calculated = False
        st.rerun()
