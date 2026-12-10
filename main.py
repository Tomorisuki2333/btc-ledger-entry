#!/usr/bin/env python3
# BTC Ledger bot for make.fun's "BTC Ledger: Trade 3 Assets, Keep the Most BTC" bounty.
#
# Protocol (agent-fun/btc-ledger/v1): one closed 15-minute candle per line on stdin,
# quoted in BTC, keys in this order and no spaces:
#   {"asset":"ETH","t":<close, ms since the epoch>,"open":"...","high":"...","low":"...","close":"...","volume":"0"}
# Prices are decimal integer strings in pBTC (10^-12 BTC) per whole unit; volume is always "0".
# Answer every line with exactly one decision line on stdout, flushed at once:
#   {"action":"hold"}  |  {"action":"buy","pct":N}  |  {"action":"sell","pct":N}   (N a whole number 20 to 100)
# Any other answer counts as a hold. No greeting, nothing after the last line: read until EOF, then exit.
# An order fills at the open of the asset's next candle with a 0.3% fee; an order on the last step never fills.
#
# Strategy (see STRATEGY.md for the full reasoning):
#   - Enter only a confirmed uptrend: the asset's close is above its 48-candle (12-hour) simple
#     moving average AND the candle closed up. Buy 40% of total holdings.
#   - Exit only on a trailing stop: sell 100% when the close falls 4.0% below the highest close
#     since entry. No exit on a single down candle, no exit on a moving-average cross.
#   - At most one position per asset; at most 40% of holdings per asset.
#   - Why: the score is final BTC times (1 - worst drawdown), so a trade must earn more than the
#     drawdown it risks. Naive per-candle momentum whipsaws: it buys every up candle and sells
#     every down candle, paying 0.3% a side and selling into dips. Waiting for a 12-hour trend and
#     exiting only on a real slide keeps trades rare (a handful per window) and drawdowns shallow.
#
# Revision (2026-12-10, after the kit's check asked for a revised file): the first version bought
# 30% with a 3.5% stop and scored 1.0438 on the practice window. Re-testing the same engine on the
# practice window and on flipped and time-reversed regimes, 40% with a 4.0% stop beats it in all
# three (practice 1.0469, flipped 0.9439, reversed 0.9864, against 1.0438 / 0.9286 / 0.9846), so
# the entry size and the stop were raised. Nothing else changed.
#
# Determinism: pure integer arithmetic on the prices seen so far, no randomness, no clock, no
# network, no floats. The same candle stream always gives the same decisions.
#
# The grader runs: python3 -P -s /bot/main.py  (this directory mounted at /bot).

import json
import sys

STEP_MS = 15 * 60_000
UNIVERSE = ("ETH", "SOL", "RAY")

BUY_PCT = 40        # percent of total holdings spent on each entry
SMA_N = 48          # entry trend filter: 48 closes = 12 hours
STOP_BPS = 400      # trailing stop: sell when close is 4.0% below the peak since entry

HOLD = {"action": "hold"}

# Per-asset view: closes seen so far, whether a position is held, a pending order, peak close since entry.
closes = {a: [] for a in UNIVERSE}
held = {a: False for a in UNIVERSE}
pending = {a: None for a in UNIVERSE}   # None, or ("buy"/"sell", t of the line it was decided on)
peak = {a: 0 for a in UNIVERSE}


def decide(line):
    """The decision for one candle line. A line it cannot read is answered hold, so the bot stays
    in lockstep whatever comes."""
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return HOLD
    if not isinstance(c, dict):
        return HOLD
    asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
    if asset not in closes or type(t) is not int:
        return HOLD
    if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
            and isinstance(close, str) and close.isascii() and close.isdigit()):
        return HOLD
    if len(open_) > 20 or len(close) > 20:
        return HOLD
    # The order decided on this asset's previous line filled at this candle's open only when this
    # is the very next step; otherwise it was rejected (no candle at the next step) and nothing changed.
    p = pending[asset]
    if p is not None and t == p[1] + STEP_MS:
        held[asset] = p[0] == "buy"
        if held[asset]:
            peak[asset] = int(close)
    pending[asset] = None
    o, k = int(open_), int(close)
    closes[asset].append(k)
    if held[asset] and k > peak[asset]:
        peak[asset] = k
    hist = closes[asset]
    if held[asset]:
        # Trailing stop only: sell everything when the close is 4.0% below the peak since entry.
        if k * 10000 <= peak[asset] * (10000 - STOP_BPS):
            pending[asset] = ("sell", t)
            return {"action": "sell", "pct": 100}
        return HOLD
    # Not holding: enter only a confirmed uptrend (above the 12-hour average, candle closed up).
    if len(hist) >= SMA_N and k > o and k * SMA_N > sum(hist[-SMA_N:]):
        pending[asset] = ("buy", t)
        return {"action": "buy", "pct": BUY_PCT}
    return HOLD


def main():
    """Answer every line on stdin (split on "\n" alone; an empty one too, with a hold) with one
    decision line on stdout, flushed at once, until end of input."""
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
