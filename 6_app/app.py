import numpy as np
import pandas as pd
import streamlit as st

import charts
import store
from charts import ZONES

st.set_page_config(page_title="Drought and Water-Stress Zones for Crop Planning", layout="wide")
st.markdown("""<style>
.block-container {padding-top: 4rem; padding-bottom: 3rem; max-width: 1280px;}
h1 {font-size: 2rem !important; letter-spacing: -0.02em; padding-bottom: .2rem !important;}
h2 {font-size: 1.4rem !important; margin-top: .8rem !important;} h3 {font-size: 1.1rem !important;}
.lead {font-size: 1.06rem; color: #45525F; max-width: 60rem; margin-bottom: .8rem;}
.hero {background: #1F5FA8; color: #fff; border-radius: 16px; padding: 2.3rem 2.5rem 0; margin-bottom: 1.2rem; overflow: hidden;}
.bar {display: flex; margin: 1.9rem -2.5rem 0;} .bar i {flex: 1; height: 10px;}
.hero .title {font-size: 2.25rem; font-weight: 700; line-height: 1.18; letter-spacing: -.02em; max-width: 46rem;}
.hero p {font-size: 1.08rem; color: #fff; max-width: 48rem; margin: .8rem 0 1.4rem;}
.facts {display: flex; flex-wrap: wrap; gap: 2.4rem;} .facts b {display: block; font-size: 1.5rem;} .facts span {color: #fff; font-size: .9rem;}
.zone {border-top: 6px solid; padding: .8rem 1rem; background: #F3F6F9; border-radius: 10px; height: 100%; min-height: 11rem;}
.zone b {display: block; margin-bottom: .25rem;} .zone span {color: #45525F; font-size: .92rem;}
.step {display: inline-block; background: #1F5FA8; color: #fff; border-radius: 6px; padding: .1rem .6rem; font-size: .82rem; font-weight: 600;}
.task b {display: block; font-size: 1.08rem; margin: .55rem 0 .25rem;} .task span {color: #45525F;}
.task {min-height: 11rem;}
.result {border-left: 8px solid; border-radius: 10px; padding: 1rem 1.3rem; background: #F3F6F9; margin: .4rem 0 1rem;}
.result b {font-size: 1.15rem;} .result p {margin: .3rem 0 0; color: #33404C;}
[data-testid="stMetric"] {background: #F3F6F9; border-radius: 10px; padding: .8rem 1rem;}
a[data-testid="stPageLink-NavLink"] {background: #fff; border: 1.5px solid #1F5FA8; border-radius: 8px; padding: .5rem .8rem; justify-content: center; transition: background .15s;}
a[data-testid="stPageLink-NavLink"]:hover {background: #1F5FA8;}
a[data-testid="stPageLink-NavLink"]:hover p {color: #fff !important;}
a[data-testid="stPageLink-NavLink"] p {color: #1F5FA8 !important; font-weight: 600;}
@media (max-width: 700px) {.hero {padding: 1.4rem 1.4rem 0;} .bar {margin: 1.4rem -1.4rem 0;} .hero .title {font-size: 1.6rem;} .facts {gap: 1.2rem;} .task, .zone {min-height: 0;}}
</style>""", unsafe_allow_html=True)

s = store.load()
M = s.meta
NAMES = [ZONES[z][0] for z in range(1, 5)]
COLOURS = [ZONES[z][1] for z in range(1, 5)]
FULL = [f"Zone {z}: {n}" for z, n in enumerate(NAMES, 1)]
YEARS = sorted({int(y) for y in s.year}, reverse=True)
SOURCE = {
    "monthly": ("ERA5-Land monthly averaged data from 1950 to present", "10.24381/cds.68d2bb30"),
    "hourly": ("ERA5-Land hourly data from 1950 to present", "10.24381/cds.e2161bac"),
}[M["source_type"]]
PLANNING = {
    1: "Rain balance, soil water and temperature all point to stress. Check stored water and irrigation before committing "
       "to water-demanding crops, and discuss drought-tolerant or short-duration options.",
    2: "Conditions are a little drier than normal. Watch the next month closely and avoid relying on soil water alone.",
    3: "Soil water is above normal and the rain balance is favourable. Normal planning is reasonable.",
    4: "Much wetter and cooler than normal. Check drainage, waterlogging and delays to field work.",
}
PLACES = {
    "Aurangabad, Maharashtra": (19.88, 75.34), "Nagpur, Maharashtra": (21.15, 79.09), "Pune, Maharashtra": (18.52, 73.86),
    "Hyderabad, Telangana": (17.39, 78.49), "Warangal, Telangana": (17.97, 79.59), "Anantapur, Andhra Pradesh": (14.68, 77.60),
    "Vijayawada, Andhra Pradesh": (16.51, 80.65), "Bengaluru, Karnataka": (12.97, 77.59), "Vijayapura, Karnataka": (16.83, 75.71),
    "Thanjavur, Tamil Nadu": (10.79, 79.14), "Madurai, Tamil Nadu": (9.93, 78.12), "Palakkad, Kerala": (10.79, 76.65),
    "Rajkot, Gujarat": (22.30, 70.80), "Jodhpur, Rajasthan": (26.24, 73.02), "Jaipur, Rajasthan": (26.91, 75.79),
    "Ludhiana, Punjab": (30.90, 75.86), "Hisar, Haryana": (29.15, 75.72), "Jhansi, Uttar Pradesh": (25.45, 78.57),
    "Lucknow, Uttar Pradesh": (26.85, 80.95), "Bhopal, Madhya Pradesh": (23.26, 77.41), "Raipur, Chhattisgarh": (21.25, 81.63),
    "Patna, Bihar": (25.59, 85.14), "Cuttack, Odisha": (20.46, 85.88), "Bardhaman, West Bengal": (23.23, 87.86),
    "Guwahati, Assam": (26.14, 91.74),
}


def head(title, lead):
    st.title(title)
    st.markdown(f'<div class="lead">{lead}</div>', unsafe_allow_html=True)


def show(fig, key):
    st.plotly_chart(fig, width="stretch", key=key, config={"displaylogo": False, "displayModeBar": False})


def go_to(name, label):
    page = globals().get("PAGES", {}).get(name)
    if page:
        st.page_link(page, label=label, width="stretch")


def next_steps(*links):
    st.divider()
    st.markdown("**What to do next**")
    for col, (name, label) in zip(st.columns(3), links):
        with col, st.container(border=True):
            go_to(name, label)


def result(zone, title, text):
    st.markdown(f'<div class="result" style="border-color:{ZONES[zone][1]}"><b>{title}</b><p>{text}</p></div>', unsafe_allow_html=True)


def zone_cards():
    p = {r["zone"]: r for r in M["profiles"]}
    notes = {1: "Rain balance and soil water well below normal, temperature above normal",
             2: "Slightly below normal rain balance and soil water",
             3: "Above normal rain balance and soil water, slightly cool",
             4: "Far above normal soil water, cool"}
    for z, col in zip(range(1, 5), st.columns(4)):
        col.markdown(f'<div class="zone" style="border-color:{ZONES[z][1]}"><b>{FULL[z - 1]}</b><span>{notes[z]}. '
                     f'SPEI-3 centre {p[z]["spei3"]:+.1f}. {p[z]["share_percent"]:.0f}% of all records.</span></div>',
                     unsafe_allow_html=True)


TASKS = [
    ("map", "1", "See the situation", "Look at India for any month, view one indicator, or compare two months.", "Open the zone map"),
    ("plan", "2", "Plan a season", "Choose an area and a crop season to see how often it was stressed and what similar years were like.", "Open the season planner"),
    ("place", "3", "Check one place", "Follow one town or coordinate through 26 years and see the calculation.", "Open place history"),
    ("cases", "4", "Learn from examples", "Four real situations with the question, the evidence and discussion points.", "Open example use cases"),
]


def overview():
    bar = "".join(f'<i style="background:{c}"></i>' for c in COLOURS[:3])
    st.markdown(f"""<div class="hero"><div class="title">Drought and water-stress zones for crop planning in India</div>
<p>See where dry weather, dry soil and heat happen together, and use 26 years of climate history to discuss sowing, irrigation and crop choice.</p>
<div class="facts"><div><b>2000 to 2025</b><span>Period covered</span></div><div><b>{len(s.lat):,}</b><span>Locations of about 9 to 11 km</span></div>
<div><b>{M["rows_total"] / 1e6:.1f} million</b><span>Records grouped</span></div><div><b>{M["k"]}</b><span>Clear zones</span></div></div><div class="bar">{bar}</div></div>""", unsafe_allow_html=True)
    st.header("Start here")
    for col, (page, n, title, text, label) in zip(st.columns(4), TASKS):
        with col, st.container(border=True):
            st.markdown(f'<div class="task"><span class="step" style="color:#fff">Step {n}</span><b>{title}</b><span>{text}</span></div>', unsafe_allow_html=True)
            go_to(page, label)
    st.header("The four zones")
    zone_cards()
    left, right = st.columns([1, 1.05], gap="large")
    with left:
        st.header("What it is")
        st.write("An interactive decision-support prototype. For any month since March 2000 it places every assessed location in "
                 "India in one of four zones, from dry and hot stress to wet and cool.")
        st.header("Why it matters")
        st.write("Rainfall alone does not show crop water stress. Soil can stay dry after rain returns, or hold water after rain "
                 "stops, and heat increases water demand. Looking at the three together gives a fuller view of risk.")
        st.header("How it works")
        st.write("Rain, potential evaporation, temperature and soil water are converted into four indicators that say how unusual "
                 "each month is for that place. K-Means then groups similar conditions into zones.")
        go_to("method", "See every step and run it yourself")
    with right:
        t = len(s.months) - 1
        st.header(f"Latest month: {store.MONTH_NAMES[s.month[t] - 1]} {s.year[t]}")
        show(charts.india(s, s.raw["zone"][t], COLOURS, NAMES, 500), "latest")
    st.header("Who benefits")
    st.table(pd.DataFrame([
        ["Agricultural advisers and extension teams", "See which areas start a season under stress", "Focus advice and visits where risk is highest"],
        ["Crop and irrigation planners", "Compare a season with past drought years", "Discuss water allocation and crop choice earlier"],
        ["Farmer groups, through advisers", "View the history of dry periods near their area", "Support discussion about sowing time and crop type"],
        ["Drought and climate researchers", "Explore rain, soil and heat signals together", "Reuse a documented, repeatable method"],
    ], columns=["Who", "What they can do here", "Benefit"]).set_index("Who"))
    st.info("This tool describes conditions over grid squares, not single fields. It supports discussion and does not give "
            "crop recommendations for individual farms.")


def footer():
    st.divider()
    a, b = st.columns([4, 1.2])
    a.caption(f"Data: Copernicus Climate Change Service, [{SOURCE[0]}](https://doi.org/{SOURCE[1]}), licence "
              "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). India outline: Natural Earth, public domain.")
    with b:
        go_to("data", "Data and licence details")


def pick_month(key, year=2023, month=8, label="Month"):
    st.session_state.setdefault(f"{key}_y", year)
    a, b = st.columns([1, 4.2])
    y = a.selectbox("Year", YEARS, key=f"{key}_y")
    options = sorted(int(m) for m in s.month[s.year == y])
    if st.session_state.get(f"{key}_m", month) not in options:
        st.session_state[f"{key}_m"] = options[0]
    else:
        st.session_state.setdefault(f"{key}_m", month)
    m = b.segmented_control(label, options, format_func=lambda i: store.MONTH_NAMES[i - 1][:3], key=f"{key}_m", required=True)
    return y, m or options[0]


def layer_map(layer, t, key, height=600):
    if layer == "Zones":
        show(charts.india(s, s.raw["zone"][t], COLOURS, NAMES, height), key)
    else:
        f = next(k for k, v in store.LABELS.items() if v == layer)
        show(charts.anomaly_map(s, s.field(f, t), "Compared with normal", reverse=f == "t2m_z", height=height), key + f)


def title_of(y, m):
    return f"{store.MONTH_NAMES[m - 1]} {y}"


def zone_map():
    head("Zone map", "Choose a month to see the zones, look at one indicator on its own, or compare two months.")
    y, m = pick_month("map")
    t = s.index(y, m)
    a, b = st.columns([3.4, 1])
    layer = a.segmented_control("Show", ["Zones", *store.LABELS.values()], default="Zones", key="layer", required=True) or "Zones"
    compare = b.toggle("Compare with another month", key="compare")
    if layer != "Zones":
        st.caption("0 is normal for that place and month. " + ("Orange is hotter than normal and blue is cooler." if layer == "Temperature"
                   else "Orange is drier than normal and blue is wetter. Values below -1 indicate drought."))
    now, same = s.share([t]), s.share(s.when(np.unique(s.year), [m]))
    if compare:
        y2, m2 = pick_month("map2", 2022, 8, "Second month")
        t2 = s.index(y2, m2)
        then = s.share([t2])
        for side, col, when, i in zip("ab", st.columns(2, gap="medium"), (title_of(y, m), title_of(y2, m2)), (t, t2)):
            with col:
                st.subheader(when)
                layer_map(layer, i, f"cmp{side}", 520)
        z1, z2 = np.asarray(s.raw["zone"][t], int), np.asarray(s.raw["zone"][t2], int)
        c = st.columns(3)
        c[0].metric(f"Drier in {title_of(y, m)}", f"{100 * (z1 < z2).mean():.0f}%", help="Share of locations in a drier zone than in the second month")
        c[1].metric("Same zone in both", f"{100 * (z1 == z2).mean():.0f}%")
        c[2].metric(f"Wetter in {title_of(y, m)}", f"{100 * (z1 > z2).mean():.0f}%")
        st.table(pd.DataFrame({title_of(y, m): [f"{x:.0f}%" for x in now], title_of(y2, m2) + " ": [f"{x:.0f}%" for x in then]}, index=FULL))
    else:
        left, right = st.columns([1.6, 1], gap="large")
        with left:
            layer_map(layer, t, "zmap")
        with right:
            st.subheader(title_of(y, m))
            st.metric("India in Zone 1, dry and hot stress", f"{now[0]:.0f}%", f"{now[0] - same[0]:+.0f} points against the usual {store.MONTH_NAMES[m - 1]}",
                      delta_color="inverse")
            st.table(pd.DataFrame({"This month": [f"{x:.0f}%" for x in now],
                                   f"Usual {store.MONTH_NAMES[m - 1]}": [f"{x:.0f}%" for x in same]}, index=FULL))
            st.subheader("Planning points for discussion")
            for z in np.argsort(-now)[:2] + 1:
                st.markdown(f"**{FULL[z - 1]}** ({now[z - 1]:.0f}%). {PLANNING[z]}")
    st.caption("Blank areas inside the outline are not assessed: high mountains too cold for crops, ice and large lakes.")
    next_steps(("plan", "Plan a season for an area"), ("place", "Check one place in detail"), ("evidence", "Check how reliable the signals are"))


SEASONS = {
    "Kharif, monsoon crops (June to September)": ([(0, 6), (0, 7), (0, 8), (0, 9)], "rice, cotton, soybean, maize and millets"),
    "Rabi, winter crops (October to February)": ([(0, 10), (0, 11), (0, 12), (1, 1), (1, 2)], "wheat, gram and mustard"),
    "Zaid, summer crops (March to May)": ([(0, 3), (0, 4), (0, 5)], "vegetables, fodder and summer pulses"),
}


def planner():
    head("Season planner", "Choose an area and a crop season. The tool shows how often that season was stressed and which past years started in a similar way.")
    a, b, c = st.columns([1.5, 1, 1.8])
    where = a.selectbox("Area around", sorted(PLACES), sorted(PLACES).index("Nagpur, Maharashtra"))
    radius = b.select_slider("Distance (km)", [25, 50, 100, 150], 50)
    season = c.selectbox("Crop season", list(SEASONS))
    parts, crops = SEASONS[season]
    cells = s.around(*PLACES[where], radius)
    seasons = store.season_table(s, tuple(cells.tolist()), tuple(parts))
    years = list(seasons.index)
    y = st.select_slider("Season to review", years, 2014, key=f"season{parts[0][1]}")
    row, z1 = seasons.loc[y], seasons["zone1"]
    rank = int((z1 > row.zone1).sum()) + 1
    level = "High" if row.zone1 >= 50 else "Moderate" if row.zone1 >= 20 else "Low"
    result({"High": 1, "Moderate": 2, "Low": 3}[level], f"{level} stress in the {y} season",
           f"{row.zone1:.0f}% of the area and season was in Zone 1, against an average of {z1.mean():.0f}%. It ranks {rank} of {len(years)}, where 1 is the most stressed.")
    k = st.columns(4)
    k[0].metric("Seasons with high stress", f"{int((z1 >= 50).sum())} of {len(years)}", help="At least half of the area and season in Zone 1")
    k[1].metric("Rain balance", f"{row.spei3:+.1f}", help="Average SPEI-3 for the season. Below -1 is drought.")
    k[2].metric("Soil moisture, 7-28 cm", f"{row.sm2_z:+.1f}", help="Compared with normal")
    k[3].metric("Temperature", f"{row.t2m_z:+.1f}", help="Compared with normal")
    l, r = st.columns([1.35, 1], gap="large")
    with l:
        st.subheader("Every season since 2000")
        show(charts.yearly(seasons.rename(columns={"zone1": 1}), [y], "Area and season in Zone 1"), "plan1")
    with r:
        st.subheader("Month by month")
        mt = store.month_shares(s, tuple(cells.tolist()), tuple(parts), y)
        show(charts.stacked(mt, COLOURS, FULL), "plan2")
    st.header("Years that started in a similar way")
    first = store.MONTH_NAMES[parts[0][1] - 1]
    near = store.similar_years(s, tuple(cells.tolist()), tuple(parts), y)
    st.write(f"These five years had the most similar rain balance, soil water and temperature in {first}, at the start of the season.")
    st.table(pd.DataFrame({"Season": [str(i) for i in near], "Rest of season in Zone 1": [f"{seasons.rest[i]:.0f}%" for i in near],
                           "What happened": ["High stress" if seasons.rest[i] >= 50 else "Moderate stress" if seasons.rest[i] >= 20 else "Low stress" for i in near]}).set_index("Season"))
    st.write(f"In the {y} season itself, {row.rest:.0f}% of the remaining months was in Zone 1. The five similar years ranged from "
             f"{seasons.rest[near].min():.0f}% to {seasons.rest[near].max():.0f}%.")
    st.caption("This is a look at history, not a forecast. A similar start does not guarantee a similar season.")
    st.header("Points for the planning discussion")
    st.markdown(f"- Main crops usually considered in this season: {crops}.")
    st.markdown({"High": "- Confirm irrigation and stored water before agreeing the area under water-demanding crops.\n- Discuss short-duration and drought-tolerant options with local advisers.",
                 "Moderate": "- Plan for a dry spell in at least one month and agree who acts if it happens.\n- Stagger sowing dates where local practice allows it.",
                 "Low": "- Normal planning is reasonable. Check drainage if the area has been in Zone 4.\n- Keep a simple fallback, because a good season can still finish dry."}[level])
    st.download_button("Download the season table (CSV)", seasons.round(2).rename_axis("season").to_csv(), f"seasons_{where.split(',')[0]}_{radius}km.csv", "text/csv")
    next_steps(("place", "See month-by-month history for a place"), ("cases", "See worked examples"), ("map", "Return to the zone map"))


def evidence():
    head("Evidence", "How well do the indicators show drought and water stress? Three checks using the full record.")
    e = store.evidence()
    r2 = e["layer2"]
    c = st.columns(3)
    c[0].metric("Rain balance and soil moisture", f"{np.median(r2[0]):.2f}", help="Median correlation between SPEI-3 and soil moisture at 7-28 cm, same month")
    c[1].metric("Locations with a clear link", f"{100 * (r2[0] >= 0.5).mean():.0f}%", help="Correlation of 0.5 or higher")
    c[2].metric("Rain balance and temperature", f"{np.median(e['temperature'][0]):.2f}", help="Negative: dry periods tend to be hotter")
    st.header("1. Does dry weather reach the soil?")
    l, r = st.columns([1.15, 1], gap="large")
    with l:
        layer = st.segmented_control("Soil layer", ["0-7 cm", "7-28 cm"], default="7-28 cm", required=True) or "7-28 cm"
        v = e["layer1" if layer == "0-7 cm" else "layer2"]
        show(charts.strength_map(s, v[0]), "emap")
    with r:
        st.subheader("How long the effect lasts")
        show(charts.fading({"0-7 cm": (np.median(e["layer1"], 1), "#5BA4D9"), "7-28 cm": (np.median(e["layer2"], 1), "#1F5FA8")}), "elag")
        st.write("The link is strongest in the same month, because SPEI-3 already includes the two months before. It fades more slowly "
                 "in the deeper layer, which keeps a longer memory of dry weather. This is why both soil layers are used.")
    st.header("2. Do known drought years stand out?")
    late = store.national(s, (8, 9))
    show(charts.columns(late, [2002, 2009, 2014, 2015], "SPEI-3, August and September"), "eyears")
    st.write(f"The lowest value is in {late.idxmin()}. The highlighted years, 2002, 2009, 2014 and 2015, are widely reported monsoon drought years in India, and all four are below normal here.")
    st.header("3. Do the indicators add something to each other?")
    dry, soil = store.disagreement(s)
    a, b = st.columns(2)
    a.metric("Dry weather without dry soil", f"{dry:.0f}%", help="Of all location-months with SPEI-3 at or below -1, the share where soil moisture at 7-28 cm was above -1")
    b.metric("Dry soil without dry weather", f"{soil:.0f}%", help="Of all location-months with soil moisture at or below -1, the share where SPEI-3 was above -1")
    st.write("The two signals move together over time, but they often cross the drought threshold in different months. Using only one of them would miss part of the stress, so the zones combine both with temperature.")
    st.caption("Soil moisture here comes from the same climate model system as the rain and evaporation, so this shows consistency within the dataset, not agreement with field measurements.")
    next_steps(("method", "See how the zones are made"), ("data", "Read the data limits"), ("plan", "Plan a season"))


def place():
    head("Place history", "Follow one location through time, and see exactly how its zone is worked out.")
    a, b, c = st.columns([2, 1, 1])
    choice = a.selectbox("Place", [*sorted(PLACES), "Enter coordinates"], 0)
    custom = choice == "Enter coordinates"
    lat0, lon0 = PLACES.get(choice, (21.0, 78.0))
    lat = b.number_input("Latitude", 6.5, 37.5, lat0, 0.1, disabled=not custom, key=f"la{choice}")
    lon = c.number_input("Longitude", 68.0, 97.5, lon0, 0.1, disabled=not custom, key=f"lo{choice}")
    cell, km = s.nearest(lat, lon)
    if km > 20:
        st.warning(f"The nearest assessed location is {km:.0f} km away, so there is no result for this point. It may be in the sea, "
                   "outside India or in high mountains.")
        return
    st.caption(f"Grid square centred at {s.lat[cell]:.1f} N, {s.lon[cell]:.1f} E.")
    first, last = st.slider("Years", min(YEARS), max(YEARS), (2014, 2025))
    keep = (s.year >= first) & (s.year <= last)
    v = {f: s.series(f, cell) for f in store.FEATURES}
    zone = np.asarray(s.raw["zone"][:, cell])
    st.subheader("Rain balance and soil water compared with normal")
    show(charts.lines(s.time[keep], {"SPEI-3": (v["spei3"][keep], "#1F5FA8"),
                                     "Soil moisture, 7-28 cm": (v["sm2_z"][keep], "#B4500B")}, "Compared with normal"), "p1")
    st.subheader("Zone in each month")
    grid = pd.DataFrame({"y": s.year[keep], "m": s.month[keep], "z": zone[keep]}).pivot(index="y", columns="m", values="z")
    show(calendar(grid), "p2")
    out = pd.DataFrame({"month": s.months, "zone": zone, **{f: v[f].round(3) for f in store.FEATURES},
                        "rain_mm": s.series("rain_mm", cell), "potential_evaporation_mm": s.series("pet_mm", cell)})
    st.download_button("Download this history (CSV)", out[keep].to_csv(index=False), f"history_{s.lat[cell]:.1f}_{s.lon[cell]:.1f}.csv", "text/csv")

    st.header("Worked example for this place")
    y, m = pick_month("place", 2018, 11)
    t = s.index(y, m)
    if t < 2:
        st.info("Choose a month from May 2000 to see the three-month calculation.")
        return
    rain, pet = s.series("rain_mm", cell)[t - 2:t + 1], s.series("pet_mm", cell)[t - 2:t + 1]
    table = pd.DataFrame({"Month": s.months[t - 2:t + 1], "Rain (mm)": rain.astype(int), "Potential evaporation (mm)": pet.astype(int),
                          "Balance (mm)": (rain - pet).astype(int)})
    l, r = st.columns(2, gap="large")
    with l:
        st.markdown("**Step 1. Add up three months of rain minus evaporation**")
        st.dataframe(table, hide_index=True, width="stretch")
        st.write(f"Three-month balance: **{(rain - pet).sum():,.0f} mm**")
    with r:
        st.markdown("**Step 2. Compare with the same months in all years**")
        same = s.when(np.unique(s.year), [m])
        same = same[same >= 2]
        bal = np.array([(s.series("rain_mm", cell)[i - 2:i + 1] - s.series("pet_mm", cell)[i - 2:i + 1]).sum() for i in same])
        st.write(f"The average balance for this time of year is {bal.mean():,.0f} mm. This month ranks "
                 f"{int((bal < bal[list(same).index(t)]).sum()) + 1} of {len(bal)}, where 1 is the driest.")
        st.dataframe(pd.DataFrame({"Indicator": list(store.LABELS.values()), "Value": [round(float(v[f][t]), 2) for f in store.FEATURES]}),
                     hide_index=True, width="stretch")
    result(int(zone[t]), f"Step 3. Closest zone: {FULL[zone[t] - 1]}", PLANNING[int(zone[t])])
    next_steps(("plan", "Plan a season around this area"), ("map", "See the whole country"), ("cases", "See worked examples"))


def calendar(grid):
    import plotly.graph_objects as go
    txt = [[NAMES[int(z) - 1] if z == z else "" for z in row] for row in grid.values]
    fig = go.Figure(go.Heatmap(z=grid.values, x=[store.MONTH_NAMES[m - 1][:3] for m in grid.columns], y=[str(y) for y in grid.index],
                               customdata=txt, texttemplate="%{z}", textfont=dict(size=11), zmin=0.5, zmax=4.5,
                               colorscale=charts.steps(COLOURS), showscale=False, xgap=2, ygap=2, hoverongaps=False,
                               hovertemplate="%{x} %{y}: %{customdata}<extra></extra>"))
    for n, c in zip(FULL, COLOURS):
        fig.add_scatter(x=[None], y=[None], mode="markers", marker=dict(size=12, symbol="square", color=c), name=n)
    charts.style(fig, 90 + 26 * len(grid))
    fig.update_yaxes(autorange="reversed", showgrid=False, type="category")
    return fig


CASES = {
    "Reviewing a failed monsoon season": dict(
        box=(17.8, 20.3, 74.7, 78.2), area="Marathwada, Maharashtra", months=[6, 7, 8, 9], season="June to September",
        bad=[2009, 2014, 2015], good=2020, month=8, year=2015, user="District agriculture planner",
        question="How unusual were the 2014 and 2015 monsoon seasons, and what should be ready before the next one?",
        points=["Two poor seasons came one after the other, so one-year plans for water and seed are not enough.",
                "List the villages without assured irrigation first, because they depend most on monsoon rain.",
                "Agree in advance what change in zone triggers advice on short-duration crops."]),
    "Starting the winter crop on dry soil": dict(
        box=(19.5, 21.6, 76.5, 80.5), area="Vidarbha, Maharashtra", months=[10, 11], season="October and November",
        bad=[2018], good=2019, month=11, year=2018, user="Crop adviser preparing for the winter (rabi) season",
        question="The 2018 monsoon looked fairly normal. Was it safe to assume enough soil water for winter sowing?",
        points=["Monsoon season totals can hide a dry finish. Check October before advising on winter crops.",
                "Fields without irrigation are the priority, because stored soil water carries the crop.",
                "Compare gram and other lower-water options with wheat for fields that depend on stored water."]),
    "Spotting a fast dry spell": dict(
        box=None, area="All assessed areas of India", months=[8], season="August",
        bad=[2023], good=2022, month=8, year=2023, user="State drought monitoring team",
        question="How quickly did conditions change in August 2023, in the middle of the growing season?",
        points=["A single dry, hot month in the middle of the season can change the picture.",
                "Monthly checks are the minimum during the monsoon, and weekly field reports should support them.",
                "Conditions eased in September, so early advice should be reviewed rather than fixed."]),
    "Planning for a weak northeast monsoon": dict(
        box=(8.5, 12.5, 77.0, 80.0), area="Southern Tamil Nadu", months=[10, 11], season="October and November",
        bad=[2016], good=2021, month=11, year=2016, user="Irrigation and reservoir planner",
        question="This area receives much of its rain from October to December. How severe was the 2016 failure?",
        points=["The usual June to September view misses the main rainy season here.",
                "Reservoir release plans need to be reviewed as soon as October turns dry.",
                "Compare water needs of rice with lower-water crops before the main planting."]),
}


def cases():
    head("Example use cases", "Four real situations from the data. Each one starts with a planning question and shows the evidence.")
    name = st.radio("Choose a use case", list(CASES), horizontal=True)
    c = CASES[name]
    table = store.share_table(s, c["months"], c["box"])
    top = st.container(border=True)
    a, b = top.columns([1, 2.2])
    a.markdown(f"**Who**  \n{c['user']}")
    a.markdown(f"**Where and when**  \n{c['area']}, {c['season']}")
    b.markdown(f"**Question**  \n{c['question']}")
    b.markdown(f"**Answer from the data**  \n{answer(name, c, table)}")
    l, r = st.columns([1, 1.15], gap="large")
    with l:
        st.subheader(f"{store.MONTH_NAMES[c['month'] - 1]} {c['year']}")
        t = s.index(c["year"], c["month"])
        show(charts.india(s, s.raw["zone"][t], COLOURS, NAMES, 520, c["box"]), "cmap")
        if c["box"]:
            st.caption("The rectangle is the approximate area used for the figures, not an official boundary.")
    with r:
        st.subheader(f"Share of the area in Zone 1, {c['season']}")
        show(charts.yearly(table, c["bad"], "Share in dry and hot stress"), "cbar")
        st.subheader("Points for the planning discussion")
        for p in c["points"]:
            st.markdown(f"- {p}")
    with st.expander("View the yearly figures as a table"):
        st.dataframe(table.set_axis(FULL, axis=1).round(0).astype(int).rename_axis("Year"), width="stretch")
    st.caption("These are discussion points, not instructions. Local crop, soil and irrigation knowledge is needed before any decision.")
    next_steps(("plan", "Try this for your own area"), ("map", "Explore other months"), ("evidence", "Check the evidence"))


def answer(name, c, table):
    z, avg = table[1], table[1].mean()
    if name == "Reviewing a failed monsoon season":
        return (f"In 2015, {z[2015]:.0f}% of the area was in Zone 1 across the season, after {z[2014]:.0f}% in 2014. The average is {avg:.0f}%, "
                f"and 2015 ranks {int((z > z[2015]).sum()) + 1} of {len(z)} years. In 2020 the share was {z[2020]:.0f}%.")
    if name == "Starting the winter crop on dry soil":
        w = store.share_table(s, [6, 7, 8, 9], c["box"])[1]
        return (f"No. From June to September 2018 only {w[2018]:.0f}% of the area was in Zone 1, but in October and November it was "
                f"{z[2018]:.0f}%. In the same months of 2019 it was {z[2019]:.0f}%.")
    if name == "Spotting a fast dry spell":
        july, aug, sep = (s.share([s.index(2023, m)])[0] for m in (7, 8, 9))
        return (f"Zone 1 grew from {july:.0f}% of India in July to {aug:.0f}% in August, then fell to {sep:.0f}% in September. "
                f"The average for August is {avg:.0f}%.")
    return (f"In October and November 2016, {z[2016]:.0f}% of the area was in Zone 1, against an average of {avg:.0f}%. "
            f"In 2021 it was {z[2021]:.0f}%.")


def method():
    head("How it works", "Every step from raw climate data to zones, the checks behind them, and a live version you can run.")
    st.dataframe(pd.DataFrame([
        ["1", "Collect", "Rain, potential evaporation, 2 m temperature and soil water (0-7 cm and 7-28 cm) for India, 2000 to 2025", "One consistent source for all variables"],
        ["2", "Check and clean", "Test every month for gaps and impossible values, replace known faulty months, keep land inside India", "Wrong input gives wrong zones"],
        ["3", "Calculate SPEI-3", "Rain minus evaporation over three months, fitted to a log-logistic distribution for each place and calendar month", "Shows how dry a season is for that place"],
        ["4", "Calculate anomalies", "Compare soil water and temperature with the same calendar month in all years", "Adds soil dryness and heat"],
        ["5", "Group with K-Means", "Put the four indicators on one scale and group similar conditions", "Turns four numbers into one clear zone"],
        ["6", "Describe the zones", "Order the zones from driest to wettest and describe each one", "Makes the result usable for planning"],
    ], columns=["Step", "What", "How", "Why"]), hide_index=True, width="stretch")

    st.header("Run the zoning step")
    st.write("This runs the same steps on a sample of 20,000 records, live. Change the settings and compare the result with the published zones.")
    with st.form("live"):
        a, b, c = st.columns([1.4, 1.2, 1])
        yrs = a.slider("Years to use", min(YEARS), max(YEARS), (2000, 2025))
        season = b.selectbox("Season", ["All months", "Monsoon (June to September)", "Winter crop start (October and November)"])
        k = c.slider("Number of groups (K)", 2, 5, 4)
        use = st.multiselect("Indicators", list(store.LABELS), list(store.LABELS), format_func=store.LABELS.get)
        go = st.form_submit_button("Run", type="primary")
    if go:
        st.session_state.live_settings = (yrs, season, k, tuple(use))
    if "live_settings" in st.session_state:
        yrs, season, k, use = st.session_state.live_settings
        if len(use) < 2:
            st.warning("Choose at least two indicators.")
        else:
            months = {"A": list(range(1, 13)), "M": [6, 7, 8, 9], "W": [10, 11]}[season[0]]
            with st.spinner("Running"):
                r = store.live_run(s, *yrs, months, k, list(use))
            a, b, c = st.columns(3)
            a.metric("Months used", r["months"])
            b.metric("Records sampled", f"{r['rows']:,}")
            c.metric("Silhouette score", f"{r['score']:.2f}", help="From -1 to 1. Higher means clearer separation between groups.")
            cols = [store.LABELS[f] for f in use]
            l, m = st.columns(2, gap="large")
            with l:
                st.markdown("**Input: first five records**")
                st.dataframe(pd.DataFrame(r["raw"], columns=cols).round(2), hide_index=True, width="stretch")
                st.markdown("**After putting them on one scale**")
                st.dataframe(pd.DataFrame(r["scaled"], columns=cols).round(2), hide_index=True, width="stretch")
                st.markdown("**Result: centre of each group, driest first**")
                st.table(r["table"].set_index("Group").rename(columns={"Share of sample (%)": "Share %"}).map("{:.2f}".format))
            with m:
                times = s.when(range(yrs[0], yrs[1] + 1), months)
                t = st.select_slider("Month to map", [s.months[i] for i in times], s.months[times[-1]])
                pal = {2: [0, 3], 3: [0, 2, 3], 4: [0, 1, 2, 3]}.get(k)
                colours = [COLOURS[i] for i in pal] if pal else [*COLOURS[:2], "#C9CFD5", *COLOURS[2:]]
                show(charts.india(s, store.apply_run(s, r, s.months.index(t), use), colours, [f"Group {i}" for i in range(1, k + 1)], 480), "lmap")

    st.header("Why four zones")
    kt = pd.DataFrame(M["k_comparison"])
    st.write(f"{M['k_reason']} The scores are modest, which means drought conditions change gradually and the zones are useful "
             "divisions of a gradual scale rather than sharply separate types.")
    import plotly.graph_objects as go_
    for col, f, label in zip(st.columns(3), ["silhouette", "inertia", "stability_mean"],
                             ["Silhouette score (higher is better)", "Elbow curve: spread within zones", "Agreement between repeated starts"]):
        fig = go_.Figure(go_.Scatter(x=kt.k, y=kt[f], mode="lines+markers", line=dict(color="#1F5FA8", width=2),
                                     marker=dict(size=[14 if i == M["k"] else 8 for i in kt.k]), hovertemplate="K = %{x}: %{y:,.2f}<extra></extra>"))
        charts.style(fig, 260, None, "K")
        with col:
            st.markdown(f"**{label}**")
            show(fig, f)
    with st.expander("View these scores as a table"):
        st.dataframe(kt.round(3), hide_index=True, width="stretch")

    st.header("Checks on the results")
    mon = s.when(np.unique(s.year), [8, 9])
    dry = pd.Series({int(y): float((s.raw["spei3"][s.when([y], [8, 9])] / 1000).mean()) for y in np.unique(s.year)})
    a, b = check_methods(s)
    st.dataframe(pd.DataFrame([
        ["Known drought years stand out", f"The driest late-monsoon year is {dry.idxmin()}. India had a severe drought in 2002."],
        ["A second way to calculate evaporation", f"SPEI-3 based on temperature only has a correlation of {a:.2f} with the main version for all months, and {b:.2f} for the monsoon."],
        ["Known data fault corrected", "Rain and evaporation in the monthly product are too low from September 2022 to February 2024. They were replaced with the corrected fields named by ECMWF, and August 2023 then matched daily totals (180 mm)."],
        ["Hourly and monthly sources", "Values for July 2025 built from hourly data match the monthly product for all five variables."],
    ], columns=["Check", "Result"]), hide_index=True, width="stretch", row_height=60)


@st.cache_data
def check_methods(_s):
    a, b = _s.raw["spei3"][:, ::9].astype("f4"), _s.raw["spei3_temp"][:, ::9].astype("f4")
    k = np.isin(_s.month, [6, 7, 8, 9])
    return tuple(float(np.corrcoef(x.ravel(), y.ravel())[0, 1]) for x, y in ((a, b), (a[k], b[k])))


def data_page():
    head("Data and licence", "Where the data comes from, how it may be used, and what the results cannot show.")
    st.header("Datasets")
    st.dataframe(pd.DataFrame([
        ["Climate and soil", SOURCE[0], "Copernicus Climate Change Service, Climate Data Store", f"https://doi.org/{SOURCE[1]}", "CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"],
        ["India outline", "Natural Earth, 1:10m countries, India viewpoint", "Natural Earth", "https://www.naturalearthdata.com/", "Public domain", "https://www.naturalearthdata.com/about/terms-of-use/"],
    ], columns=["Use", "Dataset", "Provider", "Link", "Licence", "Licence text"]), hide_index=True, width="stretch",
        column_config={"Link": st.column_config.LinkColumn(display_text="Open dataset"), "Licence text": st.column_config.LinkColumn(display_text="Read licence")})
    st.subheader("Required credit")
    st.write("Contains modified Copernicus Climate Change Service information. Neither the European Commission nor ECMWF is "
             "responsible for any use that may be made of the Copernicus information or data it contains.")
    st.caption(f"Copernicus Climate Change Service. (2019). {SOURCE[0]} [Data set]. Climate Data Store. https://doi.org/{SOURCE[1]}")
    st.header("Variables used")
    st.dataframe(pd.DataFrame([
        ["Total precipitation", "Rain and snow", "SPEI-3"], ["Potential evaporation", "Water the air could take up", "SPEI-3"],
        ["2 m temperature", "Air temperature near the ground", "Temperature anomaly"],
        ["Volumetric soil water, layer 1", "Soil water at 0-7 cm", "Soil moisture anomaly"],
        ["Volumetric soil water, layer 2", "Soil water at 7-28 cm", "Soil moisture anomaly"],
    ], columns=["Variable", "Meaning", "Used for"]), hide_index=True, width="stretch")
    st.header("Limits to keep in mind")
    skipped = M["cells_in_boundary"] - len(s.lat)
    for x in ["The values come from a climate model combined with observations. They are not field measurements.",
              "Each value covers a square of about 9 to 11 km. It cannot describe a single field.",
              "Irrigation, groundwater, crop type and soil type are not included. An irrigated field may be safe in Zone 1.",
              "Zones compare a place with its own normal. Zone 3 in a desert is still dry in absolute terms.",
              "Soil water below 28 cm is not used, so deep-rooted crops may respond differently.",
              "Potential evaporation in this dataset is unrealistically high in some places before the monsoon. A temperature-based check gave similar monsoon results, but March to May results need more care.",
              f"{skipped:,} of {M['cells_in_boundary']:,} squares are not assessed because they are too cold for crops, or are ice or lakes."]:
        st.markdown(f"- {x}")


PAGES = {
    "home": st.Page(overview, title="Home", default=True), "map": st.Page(zone_map, title="Zone map", url_path="map"),
    "plan": st.Page(planner, title="Season planner", url_path="planner"), "place": st.Page(place, title="Place history", url_path="place"),
    "cases": st.Page(cases, title="Example use cases", url_path="use-cases"), "evidence": st.Page(evidence, title="Evidence", url_path="evidence"),
    "method": st.Page(method, title="How it works", url_path="method"), "data": st.Page(data_page, title="Data and licence", url_path="data"),
}
st.navigation(list(PAGES.values()), position="top").run()
footer()
