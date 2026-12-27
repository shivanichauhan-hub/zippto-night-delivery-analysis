import pandas as pd, altair as alt, streamlit as st

st.set_page_config(page_title="Zippto Night Owl Dashboard", layout="wide")
s, n, u = (pd.read_csv(f) for f in ["dash_summary.csv", "dash_night_customers.csv", "dash_users.csv"])
st.markdown("""<style>
.stApp, [data-testid="stHeader"] {background:#0A1250}
.block-container {max-width:100%; padding:2.5rem 1.5rem}
h1, h3, p, label, [data-testid="stCaptionContainer"] {color:#FFFFFF !important}
h1 {color:#FFD166 !important}
h3 {font-size:1.1rem !important}
[data-testid="stMetric"], [data-testid="stVerticalBlockBorderWrapper"]:has(h3), .st-key-c1, .st-key-c2, .st-key-c3, .st-key-c4 {
  background:#2D3566; border:1px solid #6F86C9 !important; border-radius:10px}
[data-testid="stMetric"] {padding:8px 10px}
[data-testid="stMetricValue"] {color:#E3BC12; font-size:1.6rem; background:#0A1250; text-align:center}
[data-baseweb="select"] > div, [data-baseweb="popover"] ul {background:#2D3566 !important; color:#FFFFFF !important}
[data-baseweb="select"] span, [data-baseweb="select"] input, [data-baseweb="popover"] li {color:#FFFFFF !important}
[data-testid="stMetricValue"] * {color:#E3BC12 !important}
[data-testid="stMultiSelect"] div {background-color:#2D3566 !important; color:#FFFFFF}
table.x {width:100%; border-collapse:collapse; color:#FFFFFF}
table.x th, table.x td {padding:8px; text-align:right; border:0; border-bottom:1px solid #6F86C9}
</style>""", unsafe_allow_html=True)
st.title("🌙 Zippto Night Owl Dashboard")
st.caption("Delivered orders, 28 Sep to 22 Nov 2026 (IST). Margin is after rider, packaging and night store cost.")

picks = {}
for col, box, label in zip(["city", "hour_band", "week", "experiment_group"], st.columns(4),
                           ["City", "Hour band", "Week", "Experiment group"]):
    picks[col] = box.multiselect(label, sorted(s[col].unique()), placeholder="All")
def filt(d, skip=()):
    for col, v in picks.items():
        if v and col in d.columns and col not in skip:
            d = d[d[col].isin(v)]
    return d
f = filt(s)
if f.empty:
    st.info("No orders match these filters.")
    st.stop()

visits = filt(n, skip=("hour_band",)).groupby("customer").orders.sum()
repeat = f"{(visits >= 2).mean():.2%}" if len(visits) else "–"
o = f.orders.sum()
cards = [("Total orders", f"{o:,}"), ("Total GMV", f"₹{f.gmv.sum()/1e7:.2f} Cr"),
         ("Average order value", f"₹{f.gmv.sum()/o:,.2f}"), ("Margin per order", f"₹{f.contribution.sum()/o:,.2f}"),
         ("On-time delivery", f"{f.on_time.sum()/o:.2%}"), ("Night repeat rate", repeat)]
for box, (name, value) in zip(st.columns(6), cards):
    box.metric(name, value, border=True)

def per_order(keys):
    g = f.groupby(keys)[["contribution", "orders"]].sum().reset_index()
    g["margin"] = (g.contribution / g.orders).round(2)
    return g
period = alt.Color("period:N", scale=alt.Scale(domain=["Day", "Night"], range=["#118DFF", "#C4A40F"]), title=None)
def show(box, chart):
    box.altair_chart(chart.properties(height=260, background="transparent").configure_view(strokeWidth=0)
        .configure_axis(labelColor="#FFFFFF", titleColor="#FFFFFF", gridColor="#48538A", labelAngle=0)
        .configure_legend(labelColor="#FFFFFF", orient="top"), width="stretch", theme=None)

a, b = st.columns(2)
a, b = a.container(border=True, key="c1"), b.container(border=True, key="c2")
a.subheader("1. Night vs Day: margin per order")
show(a, alt.Chart(per_order(["period"])).mark_bar().encode(
    x=alt.X("period:N", title=None), y=alt.Y("margin:Q", title="₹ per order"), color=period,
    tooltip=["period", "margin"]))
b.subheader("2. City profitability: margin per order")
show(b, alt.Chart(per_order(["city", "period"])).mark_bar().encode(
    y=alt.Y("city:N", title=None), yOffset="period:N", x=alt.X("margin:Q", title="₹ per order"), color=period,
    tooltip=["city", "period", "margin"]))

users = filt(u).groupby("experiment_group").users.sum()
c, d = st.columns(2)
c, d = c.container(border=True, key="c3"), d.container(border=True, key="c4")
c.subheader("3. Weekly night orders: free vs control")
w = f[f.period == "Night"].groupby(["week", "experiment_group"]).orders.sum().reset_index()
if w.empty:
    c.info("No night orders in this selection.")
else:
    w["per_user"] = w.orders / w.experiment_group.map(users)
    show(c, alt.Chart(w).mark_line(point=True).encode(
        x=alt.X("week:O", title="Week since launch"), y=alt.Y("per_user:Q", title="Night orders per user", scale=alt.Scale(zero=False)),
        color=alt.Color("experiment_group:N", title=None, scale=alt.Scale(domain=["control", "free_delivery"], range=["#118DFF", "#E3BC12"])), tooltip=["week", "experiment_group", alt.Tooltip("per_user:Q", format=".4f")]))
d.subheader("4. Experiment outcomes")
g = f.groupby("experiment_group")[["orders", "gmv", "contribution"]].sum()
night = f[f.period == "Night"].groupby("experiment_group").orders.sum().reindex(g.index).fillna(0)
t = pd.DataFrame({"Night orders per user": (night / users.reindex(g.index)).map("{:.4f}".format),
    "Average order value": (g.gmv / g.orders).map("₹{:,.2f}".format), "Margin per order": (g.contribution / g.orders).map("₹{:,.2f}".format)})
t.index.name = None
d.markdown(t.to_html(classes="x", border=0), unsafe_allow_html=True)
d.caption("Margin here includes allocated store cost. The experiment conclusion in the report uses contribution per user before store cost.")

st.subheader("Drill down: city → hour band → week")
def table(d, key):
    g = d.groupby(key)[["orders", "gmv", "contribution", "on_time"]].sum()
    return pd.DataFrame({"Orders": g.orders, "GMV (₹)": g.gmv.round(0), "AOV (₹)": (g.gmv / g.orders).round(2),
                         "Margin per order (₹)": (g.contribution / g.orders).round(2), "On-time %": (100 * g.on_time / g.orders).round(2)})
x, y = st.columns(2)
city = x.selectbox("1. Choose a city", ["All cities"] + sorted(f.city.unique()))
if city == "All cities":
    st.dataframe(table(f, "city"), width="stretch")
else:
    level = f[f.city == city]
    band = y.selectbox("2. Choose an hour band", ["All hour bands"] + sorted(level.hour_band.unique()))
    if band == "All hour bands":
        st.dataframe(table(level, "hour_band"), width="stretch")
    else:
        st.dataframe(table(level[level.hour_band == band], "week"), width="stretch")
