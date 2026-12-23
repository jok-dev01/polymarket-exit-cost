# Jokubas Petkevičius, 2026. See LICENSE.
# Data: https://github.com/marketlenstrade/polymarket-historical-data (CC BY 4.0)
# Run: python sell_slowly.py path/to/polymarket-historical-data
# 6 equal pieces, one every 5 min, vs everything at once. Price moves are taken out (each sale vs the mid of its own moment).
# The recorded book does not see these sales, so two extremes: bids never come back / bids are back before the next piece.
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from exit_cost import GROUPS, MAX_SPREAD, STEP, levels, ms, sell

SIZES = [1_000, 5_000, 10_000]
PIECES = 6                                 # one piece every 5 minutes
SLOW = [g for g in GROUPS if "Bitcoin" not in g]   # 5-minute markets are too short for this


def slowly(books, mids, contracts, refill):
    """Cash from equal pieces. What a piece cannot sell is added to the next one."""
    cash, left, taken = 0.0, 0.0, {}
    for book, mid in zip(books, mids):
        want = left + contracts / PIECES
        left = want
        for price, size in book:
            gone = 0.0 if refill else taken.get(price, 0.0)
            n = min(max(size - gone, 0.0), left)
            cash += n * (price - mid + mids[0])   # without the price move since the start
            left -= n
            taken[price] = taken.get(price, 0.0) + n
            if left <= 1e-9:
                break
    return cash


def market(job):
    folder, row = job
    h = pd.read_parquet(Path(folder) / row["folder"] / row["file"], columns=["event_type", "t", "price", "size", "bids", "asks"])
    tr = h[h.event_type == "trade"]
    volume = float((tr.price * tr["size"]).sum())
    snap = h[h.event_type == "snapshot"].sort_values("t", kind="stable")
    out = []
    if len(snap):
        t = snap.t.values
        start, end = max(ms(row["open_time"]), t[0]), min(ms(row["close_time"]), t[-1])
        grid = np.arange(start, end + 1, STEP)
        side = {}
        for k, g in enumerate(grid):
            i = np.searchsorted(t, g)
            if i < len(t) and t[i] - g <= STEP / 2:
                b, a = levels(snap.bids.values[i], True), levels(snap.asks.values[i], False)
                if b and a and b[0][0] < a[0][0]:
                    side[k] = (b, [(round(1 - p, 6), q) for p, q in a])
        for k in range(len(grid) - PIECES + 1):
            if any(k + j not in side for j in range(PIECES)):
                continue
            b, n = side[k]
            bid, ask = b[0][0], 1 - n[0][0]
            mid = (bid + ask) / 2
            if not 0.10 <= mid <= 0.90 or ask - bid > MAX_SPREAD + 1e-9:
                continue
            later = [(side[k + j][0][0][0] + 1 - side[k + j][1][0][0]) / 2 for j in range(PIECES)]
            for s, value in ((0, mid), (1, 1 - mid)):
                mids = [m if s == 0 else 1 - m for m in later]
                books = [side[k + j][s] for j in range(PIECES)]
                r = []
                for size in SIZES:
                    c = size / value
                    r += [sell(books[0], c)[0] / size, slowly(books, mids, c, False) / size, slowly(books, mids, c, True) / size]
                out.append(r + [abs(later[-1] - mid)])
    return row["group"], row["event"].replace(" - More Markets", ""), volume, out


def main(root):
    jobs = []
    for label in SLOW:
        folder, kind, _ = GROUPS[label]
        mk = pd.read_csv(Path(root) / folder / "markets.csv").assign(group=label, folder=folder)
        jobs += [(root, r) for r in (mk[mk.subtype == kind] if kind else mk).to_dict("records")]
    with ProcessPoolExecutor() as ex:
        res = list(ex.map(market, jobs, chunksize=8))
    cols = [f"{w}_{s}" for s in SIZES for w in ("at_once", "slow_no_refill", "slow_refill")]
    d = pd.DataFrame([(g, e, v, len(o), *(np.mean(o, axis=0) * 100)) for g, e, v, o in res if o],
                     columns=["group", "event", "volume", "moments", *cols, "price_move_cents"])
    d = d.sort_values("volume", ascending=False).drop_duplicates(["group", "event"])
    d.round(2).sort_values(["group", "event"]).to_csv("sell_slowly_by_event.csv", index=False)
    q = d.groupby("group")
    m = q[[*cols, "price_move_cents"]].median().round(1)
    m.insert(0, "events", q.size())
    for s in SIZES:
        m[f"worst_case_better_{s}"] = (d[f"slow_no_refill_{s}"] > d[f"at_once_{s}"]).groupby(d.group).sum()
    m = m.reindex(SLOW).dropna().sort_values("at_once_5000", ascending=False)
    m.to_csv("sell_slowly.csv")
    print(m.to_string())
    chart(m)


def chart(m, size=5_000):
    m = m.sort_values(f"at_once_{size}")
    bg, ink, blue, grey = "#fcfcfb", "#52514e", "#2a78d6", "#8d8b84"
    once, slow = m[f"at_once_{size}"].values * size / 100, m[f"slow_no_refill_{size}"].values * size / 100
    f, a = plt.subplots(figsize=(8, 8.4), dpi=160)
    f.patch.set_facecolor(bg); a.set_facecolor(bg)
    y = np.arange(len(m))
    a.barh(y + .2, once, height=.36, color=grey)
    a.barh(y - .2, slow, height=.36, color=blue)
    for i in y:
        a.text(once[i] + 40, i + .2, f"${once[i]:,.0f}", va="center", fontsize=11, color=ink)
        a.text(slow[i] + 40, i - .2, f"${slow[i]:,.0f}", va="center", fontsize=11, color="#1b1b1a", fontweight="bold")
    a.set_yticks(y); a.set_yticklabels([f"{n}\n{e} events" for n, e in zip(m.index, m.events)], fontsize=10.5)
    a.set_xlim(0, size * 1.13); a.set_xticks([]); a.tick_params(length=0, pad=8)
    for sp in a.spines.values():
        sp.set_visible(False)
    f.subplots_adjust(left=.325, right=.97, top=.855, bottom=.115)
    f.text(.045, .95, f"Selling ${size:,} on Polymarket", fontsize=20.5, fontweight="bold")
    f.text(.045, .908, "\u25A0", fontsize=14, color=grey); f.text(.075, .908, "all at once", fontsize=13, color=ink)
    f.text(.24, .908, "\u25A0", fontsize=14, color=blue); f.text(.27, .908, "6 pieces over 25 minutes", fontsize=13, color=ink)
    f.text(.045, .022, "Middle event of each type, June to 13 December 2026, before NEX, before fees. Assumes the bids you take never come back.\n"
           "Price moves during the 25 minutes are taken out, so this is the selling cost only. Unsold contracts = $0.\n"
           "Data: Marketlens (CC BY 4.0). Chart: @_Aletheion", fontsize=8.6, color=ink, linespacing=1.5)
    f.savefig("sell_slowly.png", facecolor=bg)


if __name__ == "__main__":
    main(sys.argv[1])
