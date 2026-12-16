# u"""UT Bot scanner: WS30 + T100, M15, closed candles only.
Sends push alerts (entry ref, SL, TP1, TP2) to your phone via ntfy.
Alerts only: this bot never places trades. Standard library only."""
import json
import os
import time
import urllib.parse
import urllib.request

# name shown in alert -> Yahoo Finance ticker (index futures track the IFX index CFDs)
SYMBOLS = {"WS30": "YM=F", "T100": "NQ=F"}
INTERVAL = "15m"
BAR_SECONDS = 900
KEY = 1.0          # UT Bot key value (lower = more signals)
ATR_PERIOD = 10    # UT Bot ATR period
RISK_ATR = 14      # ATR period for SL/TP
SL_MULT = 1.5
TP1_MULT = 2.0
TP2_MULT = 3.0
MAX_AGE = 3 * BAR_SECONDS   # skip signals older than this (missed runs)
STATE_FILE = "state.json"


def http(url, data=None, headers=None, tries=3):
    h = {"User-Agent": "Mozilla/5.0"}
    h.update(headers or {})
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=h)
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2)
    raise last


def fetch_bars(ticker):
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           + urllib.parse.quote(ticker, safe="")
           + f"?interval={INTERVAL}&range=5d")
    res = json.loads(http(url))["chart"]["result"][0]
    ts = res["timestamp"]
    q = res["indicators"]["quote"][0]
    bars = []
    for i, t in enumerate(ts):
        o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        if None in (o, h, l, c):
            continue
        bars.append((t, o, h, l, c))
    now = time.time()
    return [b for b in bars if b[0] + BAR_SECONDS <= now]   # closed candles only


def atr_series(bars, n):
    tr = []
    for i, b in enumerate(bars):
        _, _, h, l, _ = b
        if i == 0:
            tr.append(h - l)
        else:
            pc = bars[i - 1][4]
            tr.append(max(h - l, abs(h - pc), abs(l - pc)))
    out = [None] * len(bars)
    if len(bars) < n:
        return out
    out[n - 1] = sum(tr[:n]) / n
    for i in range(n, len(bars)):
        out[i] = (out[i - 1] * (n - 1) + tr[i]) / n
    return out


def last_signal(bars):
    """Return (index, direction) of the most recent UT Bot signal, or None."""
    atr = atr_series(bars, ATR_PERIOD)
    prev = 0.0
    found = None
    for i in range(1, len(bars)):
        if atr[i] is None:
            continue
        loss = KEY * atr[i]
        src, src1 = bars[i][4], bars[i - 1][4]
        if src > prev and src1 > prev:
            stop = max(prev, src - loss)
        elif src < prev and src1 < prev:
            stop = min(prev, src + loss)
        elif src > prev:
            stop = src - loss
        else:
            stop = src + loss
        if src > stop and src1 <= prev:
            found = (i, 1)
        elif src < stop and src1 >= prev:
            found = (i, -1)
        prev = stop
    return found


def push(title, body):
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    print(title, "|", body.replace("\n", " | "))
    if not topic:
        print("NTFY_TOPIC not set - nothing sent")
        return
    http("https://ntfy.sh/" + topic, data=body.encode("utf-8"),
         headers={"Title": title, "Priority": "high", "Tags": "chart_with_upwards_trend"})


def build_message(name, bars, idx, d):
    entry = bars[idx][4]
    ra = atr_series(bars, RISK_ATR)[idx]
    sl_d, tp1_d, tp2_d = SL_MULT * ra, TP1_MULT * ra, TP2_MULT * ra
    sl, tp1, tp2 = entry - d * sl_d, entry + d * tp1_d, entry + d * tp2_d
    side = "BUY" if d > 0 else "SELL"
    title = f"{name} {side} (M15)"
    body = (f"Ref price {entry:.1f}\n"
            f"SL  {sl:.1f}  ({sl_d:.0f} pts)\n"
            f"TP1 {tp1:.1f}  ({tp1_d:.0f} pts)\n"
            f"TP2 {tp2:.1f}  ({tp2_d:.0f} pts)\n"
            f"Use the point distances from your IFX fill price.")
    return title, body


def main():
    try:
        with open(STATE_FILE) as f:
            state = json.load(f)
    except Exception:  # noqa: BLE001
        state = {}

    now = time.time()
    started = []
    for name, ticker in SYMBOLS.items():
        try:
            bars = fetch_bars(ticker)
        except Exception as e:  # noqa: BLE001
            print(f"{name}: data error: {e}")
            continue
        if len(bars) < 60:
            print(f"{name}: not enough bars")
            continue
        sig = last_signal(bars)
        if sig is None:
            continue
        idx, d = sig
        ts = bars[idx][0]
        if name not in state:
            state[name] = ts            # first run: remember, do not alert on old signals
            started.append(name)
        elif ts > state[name]:
            state[name] = ts
            if now - (ts + BAR_SECONDS) <= MAX_AGE:
                push(*build_message(name, bars, idx, d))
            else:
                print(f"{name}: signal too old, skipped")

    if started:
        push("UT Bot started", "Watching: " + ", ".join(started) + " on M15")

    with open(STATE_FILE, "w") as f:
        json.dump(state, f)


if __name__ == "__main__":
    main()
tbot
