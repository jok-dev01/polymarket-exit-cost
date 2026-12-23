# Jokubas Petkevičius, 2026. See LICENSE.
# Data: https://github.com/marketlenstrade/polymarket-historical-data (CC BY 4.0)
# Run: python exit_cost.py path/to/polymarket-historical-data
import json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

SIZES = [1_000, 5_000, 10_000]            # position value in dollars at the mid price
STEP = 5 * 60 * 1000                      # look at the book every 5 minutes
STEP_SHORT = 60 * 1000                    # every minute in 5-minute markets
MAX_SPREAD = 0.10                         # above this Polymarket does not show the mid as the price
# label: (folder, market type, series)
GROUPS = {
    "World Cup, who wins": ("world-cup-final-2026-07-19", "moneyline", None),
    "UFC, who wins": ("ufc-330-2026-08-16", "moneyline", None),
    "NBA, who wins": ("nba-2026-12-12", "moneyline", None),
    "NBA, point spread": ("nba-2026-12-12", "spread", None),
    "NBA, total points": ("nba-2026-12-12", "total", None),
    "Baseball, who wins": ("mlb-2026-07-05", "moneyline", None),
    "Baseball, run spread": ("mlb-2026-07-05", "spread", None),
    "Baseball, total runs": ("mlb-2026-07-05", "total", None),
    "Bitcoin 5-min, December": ("bitcoin-5m-2026-12-12", None, "btc-up-or-down-5m"),
    "Bitcoin 5-min, June": ("bitcoin-5m-15m-hourly-2026-06-15", None, "btc-up-or-down-5m"),
    "Counter-Strike, who wins": ("counter-strike-2026-09-10", "moneyline", None),
    "Weather, New York (July)": ("nyc-weather-2026-07-16", None, None),
    "Weather, world cities (Dec)": ("weather-12-cities-2026-12-13", None, None),
}
CHART = ["World Cup, who wins", "UFC, who wins", "NBA, who wins", "Bitcoin 5-min, December", "Baseball, who wins",
         "Bitcoin 5-min, June", "Counter-Strike, who wins", "Weather, New York (July)", "Weather, world cities (Dec)"]


def ms(s):
    return int(pd.Timestamp(s).timestamp() * 1000)


def levels(text, best_high):
    rows = json.loads(text) if isinstance(text, str) and len(text) > 2 else []
    return sorted(((float(r["price"]), float(r["size"])) for r in rows), reverse=best_high)


def sell(bids, contracts):
    """Cash from selling into the bids, best price first, and the contracts nobody wants to buy."""
    cash = 0.0
    for price, size in bids:
        n = min(size, contracts)
        cash += n * price
        contracts -= n
        if contracts <= 1e-9:
            break
    return cash, max(contracts, 0.0)


def market(job):
    folder, row = job
    h = pd.read_parquet(Path(folder) / row["folder"] / row["file"], columns=["event_type", "t", "price", "size", "bids", "asks"])
    trades = h[h.event_type == "trade"]
    volume = float((trades.price * trades["size"]).sum())
    snap = h[h.event_type == "snapshot"].sort_values("t", kind="stable")
    out = []
    if len(snap):
        t, bids, asks = snap.t.values, snap.bids.values, snap.asks.values
        start, end = max(ms(row["open_time"]), t[0]), min(ms(row["close_time"]), t[-1])
        step = STEP_SHORT if "5m" in row["series"] else STEP
        for g in np.arange(start, end + 1, step):
            i = np.searchsorted(t, g)
            if i == len(t) or t[i] - g > step / 2:
                continue
            b, a = levels(bids[i], True), levels(asks[i], False)
            if not b or not a or b[0][0] >= a[0][0]:
                continue
            mid = (b[0][0] + a[0][0]) / 2
            if not 0.10 <= mid <= 0.90 or a[0][0] - b[0][0] > MAX_SPREAD + 1e-9:
                continue
            # Selling the second outcome is the same as buying the first one at 1 - price.
            for value, book in ((mid, b), (1 - mid, [(1 - p, q) for p, q in a])):
                r = [sell(book, s / value) for s in SIZES]
                out.append([c / s for (c, _), s in zip(r, SIZES)] + [r[0][1] * value / SIZES[0]])
    return row["group"], row["market_id"], row["event"].replace(" - More Markets", ""), volume, out


def main(root):
    jobs = []
    for label, (folder, kind, series) in GROUPS.items():
        mk = pd.read_csv(Path(root) / folder / "markets.csv").assign(group=label, folder=folder)
        if kind:
            mk = mk[mk.subtype == kind]
        if series:
            mk = mk[mk.series == series]
        jobs += [(root, r) for r in mk.to_dict("records")]
    with ProcessPoolExecutor() as ex:
        res = list(ex.map(market, jobs, chunksize=8))
    d = pd.DataFrame([(g, m, e, v, len(o), *np.mean(o, axis=0)) for g, m, e, v, o in res if o],
                     columns=["group", "market_id", "event", "volume", "moments", *SIZES, "unsold"])
    # One market per event: the most traded one. So every event counts once.
    d = d.sort_values("volume", ascending=False).drop_duplicates(["group", "event"])
    d[[*SIZES, "unsold"]] = (d[[*SIZES, "unsold"]] * 100).round(1)
    q = d.groupby("group")
    table = q[SIZES].median().round(1)
    table.columns = [f"${s:,}" for s in SIZES]
    table.insert(0, "events", q.size())
    table["$1,000 middle half"] = q[1000].quantile(.25).round(0).astype(int).astype(str) + " to " + q[1000].quantile(.75).round(0).astype(int).astype(str)
    table["not sold, $1,000"] = q.unsold.median().round(0)
    table = table.loc[list(GROUPS)].sort_values("$1,000", ascending=False)
    print("Cents back per $1 of position, middle event\n\n" + table.to_string())
    d.sort_values(["group", "event"]).rename(columns={s: f"back_per_100_at_{s}" for s in SIZES} | {"unsold": "percent_not_sold_at_1000"}).drop(columns="market_id").to_csv("results_by_event.csv", index=False)
    table.to_csv("results.csv")
    chart(table.loc[CHART])


def chart(t):
    t = t.sort_values("$1,000")
    bg, ink = "#fcfcfb", "#52514e"
    f, a = plt.subplots(figsize=(8, 7.6), dpi=160)
    f.patch.set_facecolor(bg); a.set_facecolor(bg)
    y, v = np.arange(len(t)), t["$1,000"].values * 10
    a.barh(y, [1000] * len(t), height=.62, color="#e9e8e3")
    a.barh(y, v, height=.62, color="#2a78d6")
    for i, x in enumerate(v):
        a.text(x - 14, i, f"${x:,.0f}", ha="right", va="center", color="white", fontsize=16, fontweight="bold")
    a.set_yticks(y); a.set_yticklabels([f"{n}\n{e:,} events" for n, e in zip(t.index, t.events)], fontsize=11.5)
    a.set_xlim(0, 1000); a.set_xticks([]); a.tick_params(length=0, pad=8)
    for s in a.spines.values():
        s.set_visible(False)
    f.subplots_adjust(left=.335, right=.96, top=.865, bottom=.115)
    f.text(.045, .945, "You have $1,000 on Polymarket. Sell it now.", fontsize=20.5, fontweight="bold")
    f.text(.045, .902, "Cash you get back, middle event of each type", fontsize=14, color=ink)
    f.text(.045, .028, "June to 13 December 2026, before NEX. Most traded market per event, sold at once into the order book, before fees.\n"
           "Spread up to 10¢, prices 10–90¢, unsold contracts = $0. Data: Marketlens (CC BY 4.0). Chart: @_Aletheion", fontsize=8.9, color=ink, linespacing=1.5)
    f.savefig("exit_cost.png", facecolor=bg)


if __name__ == "__main__":
    main(sys.argv[1])
