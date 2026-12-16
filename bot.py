"""UT Bot scanner: WS30 + T100, M15, closed candles only.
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
            with urll
