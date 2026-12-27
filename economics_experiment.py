"""Unit economics and experiment analysis. Run after zippto_analysis.py (needs orders_clean.csv).
Usage: python economics_experiment.py [data_folder]"""
import sys, numpy as np, pandas as pd
from scipy import stats
D = sys.argv[1] if len(sys.argv) > 1 else "."
load = lambda f: pd.read_csv(f"{D}/{f}")
o = pd.read_csv("orders_clean.csv", parse_dates=["created_at_ist"])
st, e, cu = load("stores.csv"), load("experiment_assignment.csv"), load("customers.csv")
rate = load("cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
LAUNCH = pd.Timestamp("2026-09-28")
d = o[o.status == "DELIVERED"].copy()
d["hr"] = d.created_at_ist.dt.hour
d["night"] = d.hr < 4
d["net_rev"] = .22*(d.gmv-d.discount) + d.delivery_fee
d["rider"] = d.hr.map(rate)
d["cm0"] = d.net_rev - d.rider - 7
s = d[d.created_at_ist >= LAUNCH].copy()

# ---- store-night cost, including empty store-nights ----
s["date"] = s.created_at_ist.dt.normalize()
grid = pd.MultiIndex.from_product([st.store_id[st.night_enabled], pd.date_range(LAUNCH, periods=56)], names=["store_id","date"])
n = s[s.night].groupby(["store_id","date"]).size().reindex(grid, fill_value=0)
print("store-nights", len(n), "empty", (n==0).sum(), "orders/store-night", n.mean(), "cost", len(n)*2300)
s = s.join((2300/n[n>0]).rename("store_cost"), on=["store_id","date"])
s.loc[~s.night, "store_cost"] = 0
assert s.store_cost.notna().all()
s["cm"] = s.cm0 - s.store_cost
unalloc = (n==0).sum()*2300

def econ(g):
    t = g.agg(orders=("gmv","size"), gmv=("gmv","sum"), discount=("discount","sum"), net_rev=("net_rev","sum"),
              rider=("rider","sum"), store=("store_cost","sum"), cm=("cm","sum"))
    t["packaging"] = 7*t.orders
    t["cm_per_order"] = t.cm/t.orders
    return t.round(2)
s["band"] = pd.cut(s.hr, [-1,0,1,2,3,9,15,19,23], labels=["00-01","01-02","02-03","03-04","04-10","10-16","16-20","20-24"])
pd.set_option("display.width", 200)
for k in ["night", ["city","night"], "band"]:
    print("\n", econ(s.groupby(k, observed=True)).to_string())
print("unallocated empty store-night cost (add to night totals)", unalloc)
ns = s[s.night]
print("night cm0 total", ns.cm0.sum(), "store", len(n)*2300, "net", ns.cm0.sum()-len(n)*2300, "breakeven orders/store-night", 2300/ns.cm0.mean())

# ---- experiment ----
u = e.merge(cu, on="customer_id").set_index("customer_id")
pre = d[d.created_at_ist < LAUNCH].groupby("customer_id").agg(pre_orders=("gmv","size"), pre_gmv=("gmv","sum"))
u = u.join(pre)
a = dict(orders=("gmv","size"), gmv_sum=("gmv","sum"), cm_pre_store=("cm0","sum"), cm_alloc=("cm","sum"), fees=("delivery_fee","sum"))
u = u.join(s.groupby("customer_id").agg(**a)).join(s[s.night].groupby("customer_id").size().rename("night_orders"))
u = u.join(s[~s.night].groupby("customer_id").size().rename("day_orders")).fillna(0)
u["converted"] = (u.orders>0).astype(float); u["night_converted"] = (u.night_orders>0).astype(float)
T, C = u[u.experiment_group=="free_delivery"], u[u.experiment_group=="control"]

print("\nBALANCE sizes", len(T), len(C), "SRM p", stats.chisquare([len(T),len(C)]).pvalue)
ct = pd.crosstab(u.city, u.experiment_group); print("city p", stats.chi2_contingency(ct)[1]); print((ct/ct.sum()).round(4))
u["signup_num"] = (pd.to_datetime(u.signup_date)-LAUNCH).dt.days
T, C = u[u.experiment_group=="free_delivery"], u[u.experiment_group=="control"]
for c in ["signup_num","pre_orders","pre_gmv"]:
    print(c, T[c].mean(), C[c].mean(), "p", stats.ttest_ind(T[c],C[c],equal_var=False).pvalue)

def compare(name, x, y):
    mx, my = x.mean(), y.mean(); vx, vy = x.var()/len(x), y.var()/len(y)
    diff = mx-my; se = np.sqrt(vx+vy)
    r = mx/my; se_r = abs(r)*np.sqrt(vx/mx**2 + vy/my**2)
    return dict(metric=name, free=mx, control=my, diff=diff, lo=diff-1.96*se, hi=diff+1.96*se,
                lift=100*(r-1), lift_lo=100*(r-1-1.96*se_r), lift_hi=100*(r-1+1.96*se_r), p=stats.ttest_ind(x,y,equal_var=False).pvalue)
rows = [compare(c, T[c], C[c]) for c in ["converted","night_converted","orders","night_orders","day_orders","gmv_sum","cm_pre_store","cm_alloc","fees"]]

def ratio(name, num, den):  # per-order metric, delta method with customer as the unit
    out = []
    for g in (T, C):
        x, y = g[num], g[den]; R = x.sum()/y.sum()
        out.append((R, (x-R*y).var()/len(g)/y.mean()**2))
    (a1,v1),(a0,v0) = out; diff=a1-a0; se=np.sqrt(v1+v0)
    return dict(metric=name, free=a1, control=a0, diff=diff, lo=diff-1.96*se, hi=diff+1.96*se, lift=100*diff/abs(a0), p=2*stats.norm.sf(abs(diff/se)))
for part, sub in [("all", s), ("night", s[s.night])]:
    agg = sub.groupby("customer_id").agg(n=("gmv","size"), g=("gmv","sum"), m=("cm0","sum"), ma=("cm","sum"))
    for col in agg: u[f"{part}_{col}"] = agg[col].reindex(u.index).fillna(0)
    T, C = u[u.experiment_group=="free_delivery"], u[u.experiment_group=="control"]
    rows += [ratio(f"{part} AOV", f"{part}_g", f"{part}_n"), ratio(f"{part} CM/order pre-store", f"{part}_m", f"{part}_n"),
             ratio(f"{part} CM/order with store", f"{part}_ma", f"{part}_n")]
res = pd.DataFrame(rows); print(res.round(4).to_string(index=False)); res.to_csv("experiment_results.csv", index=False)

# ---- weekly ----
s["week"] = (s.created_at_ist-LAUNCH).dt.days//7 + 1
w = []
for wk in range(1,9):
    for label, sub in [("night", s[s.night & (s.week==wk)]), ("day", s[~s.night & (s.week==wk)])]:
        k = sub.groupby("customer_id").size().reindex(u.index).fillna(0)
        r = compare(label, k[u.experiment_group=="free_delivery"], k[u.experiment_group=="control"])
        w.append(dict(week=wk, period=label, **{x:r[x] for x in ["free","control","lift","lift_lo","lift_hi","p"]}))
w = pd.DataFrame(w); print(w.round(4).to_string(index=False)); w.to_csv("experiment_weekly.csv", index=False)
