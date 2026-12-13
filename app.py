import re

import pandas as pd
import streamlit as st

st.set_page_config(page_title="3-Bucket Retirement Planner", page_icon="🪣", layout="wide")

NAMES = ["Bucket 1 — Conservative Hybrid", "Bucket 2 — Aggressive Hybrid", "Bucket 3 — Equity"]
SHORT = ["Bucket 1 · Conservative", "Bucket 2 · Aggressive", "Bucket 3 · Equity"]
CAP_MONTHS = 1200  # results are capped at 100 years

ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
        "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen",
        "Eighteen", "Nineteen"]
TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]


def inr(n: float) -> str:
    n = int(round(n))
    s = str(abs(n))
    if len(s) > 3:
        s = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", s[:-3]) + "," + s[-3:]
    return "₹" + ("-" if n < 0 else "") + s


def _two(x: int) -> str:
    return ONES[x] if x < 20 else TENS[x // 10] + (" " + ONES[x % 10] if x % 10 else "")


def words(n: float) -> str:
    n = int(n)
    if n <= 0:
        return ""
    parts = []
    cr, lakh = n // 10**7, n % 10**7 // 10**5
    th, h, r = n % 10**5 // 1000, n % 1000 // 100, n % 100
    if cr:
        parts.append(words(cr).replace(" Rupees", "") + " Crore")
    if lakh:
        parts.append(_two(lakh) + " Lakh")
    if th:
        parts.append(_two(th) + " Thousand")
    if h:
        parts.append(ONES[h] + " Hundred")
    if r:
        parts.append(_two(r))
    return " ".join(parts) + " Rupees"


def simulate(buckets, corpus, expense, inflation, gig, gig_years):
    """Monthly simulation in today's rupees. Buckets are spent in order, the rest keep growing."""
    rates = [((1 + b["ret"]) / (1 + inflation)) ** (1 / 12) - 1 for b in buckets]
    bal = [corpus * b["alloc"] for b in buckets]
    months = [0.0] * len(buckets)
    history = []
    t = 0
    while t < CAP_MONTHS:
        history.append(sum(bal))
        side = gig if t < gig_years * 12 else 0
        need0 = max(0.0, expense - side)
        need = need0
        if need0 == 0:
            active = next((i for i, x in enumerate(bal) if x > 1e-6), None)
            if active is None:
                break
            months[active] += 1
        else:
            for i in range(len(bal)):
                if need <= 1e-9:
                    break
                take = min(bal[i], need)
                bal[i] -= take
                need -= take
                months[i] += take / need0
            if need > 1e-6:
                break
        bal = [b * (1 + r) for b, r in zip(bal, rates)]
        t += 1
    return [m / 12 for m in months], t >= CAP_MONTHS, history


def fmt_years(y: float, capped: bool) -> str:
    return "100+ years" if capped else f"{y:.1f} years"


st.markdown(
    """
    <style>
    .hero{background:linear-gradient(135deg,#d9267a,#ec4a94);color:#fff;border-radius:16px;padding:22px;margin-bottom:16px}
    .hero .big{font-size:52px;font-weight:800;line-height:1.1}
    .hero .row{display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:12px}
    .hero .conv{text-align:right}.hero .conv b{font-size:24px;display:block}
    .bar{display:flex;gap:6px;margin:16px 0 10px}
    .seg{border:2px solid rgba(255,255,255,.85);border-radius:10px;padding:8px 6px;text-align:center;background:rgba(255,255,255,.18);min-width:70px}
    .seg:nth-child(2){background:rgba(40,30,50,.55)}
    .seg:nth-child(3){background:rgba(255,255,255,.55);color:#2a2230}
    .chips{display:flex;gap:8px;flex-wrap:wrap}
    .chip{flex:1;min-width:200px;border:1px solid rgba(255,255,255,.7);border-radius:999px;padding:6px 12px;font-size:13px;display:flex;justify-content:space-between}
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("3-bucket retirement planner")
st.caption("Spend from the safest bucket first while the other two keep growing. All figures are inflation-adjusted.")

left, right = st.columns([1, 2], gap="large")

with left:
    with st.container(border=True):
        st.subheader("Client profile")
        c1, c2 = st.columns(2)
        age = c1.number_input("Current age", 18, 100, 55)
        ret_age = c2.number_input("Retirement age", 18, 100, 55)
        corpus = st.number_input("Investable corpus at retirement (₹)", 0, value=25_000_000, step=500_000)
        st.caption(words(corpus))
        expense = st.number_input("First month expenses, post retirement (₹)", 0, value=100_000, step=5_000)
        st.caption(words(expense))
        inflation = st.number_input("Inflation rate (%)", 0.0, 20.0, 6.0, step=0.1) / 100
        g1, g2 = st.columns(2)
        gig = g1.number_input("Side income / month (₹)", 0, value=0, step=5_000)
        gig_years = g2.number_input("For how many years", 0, 60, 0)
        st.caption("Side income is in today's rupees and reduces what you draw from the buckets.")
        plan_age = st.number_input("Plan to age", 40, 110, 90)

    with st.container(border=True):
        st.subheader("Bucket returns & allocation")
        defaults = [(6.0, 33.3333), (9.0, 33.3333), (12.0, 33.3334)]
        buckets = []
        for i, (r0, a0) in enumerate(defaults):
            st.markdown(f"**{NAMES[i]}**")
            b1, b2 = st.columns(2)
            r = b1.number_input("Returns p.a. (%)", -10.0, 40.0, r0, step=0.1, key=f"r{i}")
            a = b2.number_input("Allocation (%)", 0.0, 100.0, a0, step=0.1, key=f"a{i}")
            buckets.append({"ret": r / 100, "alloc": a / 100})
        total_alloc = sum(b["alloc"] for b in buckets)
        if abs(total_alloc - 1) > 0.001:
            st.warning(f"Allocations add up to {total_alloc * 100:.2f}%. They should total 100%.")

years, capped, history = simulate(buckets, corpus, expense, inflation, gig, gig_years)
total_years = sum(years)
conv_years, conv_capped, _ = simulate([{"ret": buckets[0]["ret"], "alloc": 1.0}],
                                      corpus, expense, inflation, gig, gig_years)

with right:
    segs = "".join(
        f'<div class="seg" style="flex:{max(y, 1.5)} 1 0"><small>B{i + 1}</small><br><b>{y:.1f}y</b></div>'
        for i, y in enumerate(years)
    )
    chips = "".join(
        f'<div class="chip"><span>{SHORT[i]}</span><b>{inr(corpus * b["alloc"])}</b></div>'
        for i, b in enumerate(buckets)
    )
    st.markdown(
        f"""
        <div class="hero">
          <small>With the 3-bucket strategy</small>
          <div class="row">
            <div><div class="big">{fmt_years(total_years, capped)}</div>
            <small>is how long the corpus is expected to last (incl. side income)</small></div>
            <div class="conv"><small>Conventional single-asset strategy</small><b>{fmt_years(conv_years[0], conv_capped)}</b></div>
          </div>
          <div class="bar">{segs}</div>
          <div class="chips">{chips}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        st.subheader("Per-bucket details")
        rows = []
        for i, b in enumerate(buckets):
            real = (1 + b["ret"]) / (1 + inflation) - 1
            rows.append({
                "Scheme": NAMES[i],
                "Returns p.a.": f"{b['ret'] * 100:.2f}%",
                "Allocation": f"{b['alloc'] * 100:.2f}%",
                "Allocation amt": inr(corpus * b["alloc"]),
                "Returns p.m.": f"{((1 + b['ret']) ** (1 / 12) - 1) * 100:.4f}%",
                "Real return p.a.": f"{real * 100:.4f}%",
                "Real return p.m.": f"{((1 + real) ** (1 / 12) - 1) * 100:.4f}%",
                "Years lasting": f"{years[i]:.1f}y",
            })
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

    goal = max(0, plan_age - ret_age)
    with st.container(border=True):
        st.subheader(f"Goal vs. reality (target {goal} years)")
        if goal == 0:
            st.info("Set a plan-to age above your retirement age to see a goal.")
        else:
            st.progress(min(1.0, total_years / goal))
            diff = total_years - goal
            if diff >= 0:
                spare = "100+" if capped else f"{diff:.1f}"
                st.success(f"On track: the corpus covers your goal with {spare} years to spare.")
            else:
                st.error(f"Shortfall: the corpus runs out {-diff:.1f} years before your goal.")
        st.caption("Conventional strategy: the whole corpus sits in Bucket 1's asset and is drawn down monthly.")

    with st.container(border=True):
        st.subheader("Total corpus over time (today's rupees)")
        if history:
            df = pd.DataFrame({
                "Age": [ret_age + m / 12 for m in range(0, len(history), 12)],
                "Corpus (₹)": history[::12],
            }).set_index("Age")
            st.line_chart(df)

st.divider()
st.subheader("About the author")
st.write("**Saurabh** is Manager, Data & AI Programs at Scaler, where he also teaches as an educator.")
st.write(
    "Earlier he worked in analytics and data science at Meesho (Senior Manager, Business Analytics & AI), "
    "LinkedIn (Analytics & Insights Program Manager), Airbnb (Analytics and Insights Analyst) "
    "and Mu Sigma (Data Science Manager)."
)
st.write("Education: EPGDIB from IIFT, MBA from PUMBA, and B.Tech in Instrumentation and Control from COEP.")
st.caption("Illustrative planning tool only, not financial advice. Results depend on the return and inflation assumptions you enter.")
