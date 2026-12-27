"""Clean Zippto data and answer the 12 questions. Run: python zippto_analysis.py [data_folder]"""
import sys, json, sqlite3
import pandas as pd

D = sys.argv[1] if len(sys.argv) > 1 else "."
load = lambda f: pd.read_csv(f"{D}/{f}")
raw = load("orders.csv")
cost = json.load(open(f"{D}/cost_sheet.json"))

# ---------- Cleaning (raw file is never overwritten) ----------
o = raw.copy()
utc = o.created_at.str.endswith("Z")
ts = pd.to_datetime(o.created_at.str.replace("T", " ").str.rstrip("Z"), format="%Y-%m-%d %H:%M:%S")
o["created_at_ist"] = ts + pd.to_timedelta(utc * 330, unit="min")
cities = {"bombay":"Mumbai","mumbai":"Mumbai","bangalore":"Bengaluru","blr":"Bengaluru","bengaluru":"Bengaluru",
          "gurgaon":"Gurugram","gurugram":"Gurugram","hyd":"Hyderabad","hyderabad":"Hyderabad"}
o["city"] = o.city.str.strip().str.lower().map(cities)
assert o.city.notna().all()
# duplicates must agree on every business field before we drop them
check = [c for c in o.columns if c not in ("order_id", "created_at", "source_system")]
assert (o.groupby("order_id")[check].nunique(dropna=False) <= 1).all().all()
n0 = len(o); o = o.drop_duplicates("order_id"); n1 = len(o)
o = o[~o.is_test]; n2 = len(o)
print(f"raw={n0} duplicates_removed={n0-n1} after_dedupe={n1} test_removed={n1-n2} clean={n2} utc_raw={utc.sum()}")
print(o.status.value_counts().to_dict())
o.to_csv("orders_clean.csv", index=False)

# ---------- SQL ----------
db = sqlite3.connect(":memory:")
t = o.copy(); t["created_at_ist"] = t.created_at_ist.dt.strftime("%Y-%m-%d %H:%M:%S")
t.to_sql("orders", db, index=False)
for name in ["stores", "experiment_assignment", "cost_rider_by_hour"]:
    load(name + ".csv").to_sql(name, db, index=False)

nights = (o.created_at_ist[o.status != "REFUNDED"].max().normalize() - pd.Timestamp("2026-09-28")).days + 1
store_cost = nights * int(load("stores.csv").night_enabled.sum()) * cost["night_store_cost_per_store_per_night_inr"]
print("nights", nights, "night store cost", store_cost)

# Tables with indexes (plain views make the refund join very slow in SQLite)
# d = delivered, s = delivered since launch, r = refunds keyed by original order, m = margin per order
db.executescript(f"""
CREATE TABLE d AS SELECT *, CAST(strftime('%H',created_at_ist) AS INT) AS hr,
  CASE WHEN CAST(strftime('%H',created_at_ist) AS INT)<4 THEN 'night' ELSE 'day' END AS period
  FROM orders WHERE status='DELIVERED';
CREATE TABLE s AS SELECT * FROM d WHERE created_at_ist>='2026-09-28 00:00:00';
CREATE INDEX i_s ON s(customer_id);
CREATE TABLE r AS SELECT REPLACE(order_id,'-R','') AS order_id, -gmv AS refund FROM orders WHERE status='REFUNDED';
CREATE INDEX i_r ON r(order_id);
CREATE INDEX i_e ON experiment_assignment(customer_id);
CREATE VIEW m AS SELECT s.*, {cost['gross_margin_on_goods']}*(gmv-discount)+delivery_fee
  -c.rider_cost_per_order-{cost['packaging_cost_per_order']} AS cm_pre_store
  FROM s JOIN cost_rider_by_hour c ON c.hour=s.hr;
""")

Q = {
1:"SELECT COUNT(*) AS delivered_orders FROM d",
2:"""SELECT s.city, ROUND(SUM(s.gmv),2) gmv, ROUND(SUM(COALESCE(r.refund,0)),2) refunds,
 ROUND(SUM(s.gmv-COALESCE(r.refund,0)),2) net_gmv FROM s LEFT JOIN r USING(order_id) GROUP BY s.city ORDER BY net_gmv DESC""",
3:"SELECT SUM(period='night') night_orders, COUNT(*) total, ROUND(100.0*AVG(period='night'),2) pct FROM s",
4:"SELECT period, COUNT(*) orders, ROUND(AVG(gmv),2) aov FROM s GROUP BY period",
5:"SELECT period, ROUND(100.0*AVG(delivered_minutes<=promised_minutes),2) on_time_pct FROM s GROUP BY period",
6:f"""SELECT period, COUNT(*) orders, ROUND(AVG(cm_pre_store),2) cm_before_store,
 ROUND((SUM(cm_pre_store)-CASE period WHEN 'night' THEN {store_cost} ELSE 0 END)/COUNT(*),2) cm_per_order FROM m GROUP BY period""",
7:f"""WITH c AS (SELECT city, COUNT(*)*{nights*cost['night_store_cost_per_store_per_night_inr']} store_cost
 FROM stores WHERE night_enabled GROUP BY city)
 SELECT m.city, COUNT(*) night_orders, ROUND((SUM(cm_pre_store)-c.store_cost)/COUNT(*),2) cm_per_night_order
 FROM m JOIN c USING(city) WHERE period='night' GROUP BY m.city ORDER BY cm_per_night_order""",
8:"""SELECT COUNT(*) night_customers, SUM(n>=2) repeaters, ROUND(100.0*AVG(n>=2),2) repeat_pct
 FROM (SELECT customer_id, COUNT(*) n FROM s WHERE period='night' GROUP BY customer_id)""",
9:"""SELECT period, ROUND(SUM(COALESCE(r.refund,0)),2) refunded, ROUND(SUM(s.gmv),2) gmv,
 ROUND(100.0*SUM(COALESCE(r.refund,0))/SUM(s.gmv),3) refund_rate_pct FROM s LEFT JOIN r USING(order_id) GROUP BY period""",
12:"""WITH u AS (SELECT e.customer_id, e.experiment_group g, COUNT(s.order_id) n FROM experiment_assignment e
 LEFT JOIN s ON s.customer_id=e.customer_id AND s.period='night' GROUP BY 1,2)
 SELECT g, COUNT(*) users, SUM(n) night_orders, ROUND(AVG(n),4) per_user FROM u GROUP BY g""",
}
for k, q in Q.items():
    print(f"\nQ{k}"); print(pd.read_sql(q, db).to_string(index=False))
res = pd.read_sql(Q[12], db).set_index("g")
per = res.night_orders / res.users
print("lift %", round(100*(per["free_delivery"]/per["control"]-1), 2))

# ---------- Independent pandas cross-check and sensitivity ----------
p = o[(o.status=="DELIVERED")].copy()
print("\nCHECK delivered", len(p))
p = p[p.created_at_ist >= "2026-09-28"]
p["night"] = p.created_at_ist.dt.hour < 4
rf = o[o.status=="REFUNDED"]
ref = pd.Series(-rf.gmv.values, index=rf.order_id.str[:-2])
assert ref.index.is_unique and ref.index.isin(o.order_id[o.status=="DELIVERED"]).all()
p["refund"] = p.order_id.map(ref).fillna(0)
rate = load("cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
p["cm"] = .22*(p.gmv-p.discount)+p.delivery_fee-p.created_at_ist.dt.hour.map(rate)-7
g = p.groupby("night")
cm = g.cm.sum(); cm[True] -= store_cost
print((p.gmv-p.refund).groupby(p.city).sum().round(2))
print("night share", p.night.mean()*100, "\nAOV", g.gmv.mean(), "\nCM", cm/g.size())
print("on time", g.apply(lambda x:(x.delivered_minutes<=x.promised_minutes).mean()*100))
vc = p[p.night].customer_id.value_counts(); print("repeat", (vc>=2).mean()*100)
print("SENS cm if refunds cost 22% margin", (cm-.22*g.refund.sum())/g.size(), "\nSENS cm if full refund deducted", (cm-g.refund.sum())/g.size())
st = load("stores.csv"); non = set(st.store_id[~st.night_enabled])
print("delivered night orders at non-night stores", (p.night & p.store_id.isin(non)).sum())
print("pre-launch delivered night", ((o.status=="DELIVERED")&(o.created_at_ist<"2026-09-28")&(o.created_at_ist.dt.hour<4)).sum())
