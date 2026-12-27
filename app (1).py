import pandas as pd, altair as alt, streamlit as st

st.set_page_config(page_title="Zippto Night Owl Dashboard", layout="wide")
s, n, u = (pd.read_csv(f) for f in ["dash_summary.csv", "dash_night_customers.csv", "dash_users.csv"])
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
for row in (cards[:3], cards[3:]):
    for box, (name, value) in zip(st.columns(3), row):
        box.metric(name, value, border=True)

def per_order(keys):
    g = f.groupby(keys)[["contribution", "orders"]].sum().reset_index()
    g["margin"] = (g.contribution / g.orders).round(2)
    return g
period = alt.Color("period:N", scale=alt.Scale(domain=["Day", "Night"], range=["#3B82F6", "#F2A900"]), title=None)
a, b = st.columns(2)
a.subheader("Night vs day: margin per order")
a.altair_chart(alt.Chart(per_order(["period"])).mark_bar().encode(
    x=alt.X("period:N", title=None), y=alt.Y("margin:Q", title="₹ per order"), color=period,
    tooltip=["period", "margin"]), width="stretch")
b.subheader("City profitability: margin per order")
b.altair_chart(alt.Chart(per_order(["city", "period"])).mark_bar().encode(
    y=alt.Y("city:N", title=None), yOffset="period:N", x=alt.X("margin:Q", title="₹ per order"), color=period,
    tooltip=["city", "period", "margin"]), width="stretch")

users = filt(u).groupby("experiment_group").users.sum()
c, d = st.columns(2)
c.subheader("Weekly night orders per assigned user")
w = f[f.period == "Night"].groupby(["week", "experiment_group"]).orders.sum().reset_index()
if w.empty:
    c.info("No night orders in this selection.")
else:
    w["per_user"] = w.orders / w.experiment_group.map(users)
    c.altair_chart(alt.Chart(w).mark_line(point=True).encode(
        x=alt.X("week:O", title="Week since launch"), y=alt.Y("per_user:Q", title="Night orders per user", scale=alt.Scale(zero=False)),
        color=alt.Color("experiment_group:N", title=None), tooltip=["week", "experiment_group", alt.Tooltip("per_user:Q", format=".4f")]),
        width="stretch")
d.subheader("Experiment outcomes")
g = f.groupby("experiment_group")[["orders", "gmv", "contribution"]].sum()
night = f[f.period == "Night"].groupby("experiment_group").orders.sum().reindex(g.index).fillna(0)
d.dataframe(pd.DataFrame({"Night orders per user": (night / users.reindex(g.index)).round(4),
    "Average order value (₹)": (g.gmv / g.orders).round(2), "Margin per order (₹)": (g.contribution / g.orders).round(2)}),
    width="stretch")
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
