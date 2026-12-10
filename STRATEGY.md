# STRATEGY.md — how this bot decides

## The game in one paragraph

The bot starts with 1 BTC of paper money and trades ETH, SOL and RAY against BTC on
15-minute candles. Every trade pays a 0.3% fee and fills at the next candle's open.
Score = final BTC × (1 − worst drawdown). So a trade has to earn more than the
drawdown it risks, and every round trip costs 0.6% in fees before any price move.

## Rules

1. **Enter only a confirmed uptrend.** Buy 30% of total holdings when, for that asset,
   the close is above its 48-candle (12-hour) simple moving average **and** the candle
   closed up (close > open). One position per asset, so at most 90% of holdings is ever
   invested.
2. **Exit only on a trailing stop.** Sell 100% when the close falls 3.5% below the
   highest close since entry. No exit on a single down candle, no exit on a moving-average
   cross — both whipsaw at this 15-minute noise level (a typical candle moves only
   20–45 bps).
3. **Nothing else.** No leverage, no shorting, no re-entry timer, no position in BTC
   itself (BTC is the cash). Unreadable lines are answered with a hold.

## Why this shape

Backtested on the kit's practice window (2026-12-01 to 2026-12-04, 288 steps) with an
exact-integer replica of the house replay engine:

| strategy | score | final BTC | worst drawdown | trades |
| --- | --- | --- | --- | --- |
| hold (no trades) | 1.000 | 1.000 | 0.00% | 0 |
| house momentum baseline (buy 20% on up candle, sell all on down candle) | 0.621 | 0.788 | 21.20% | 440 |
| buy 30% once, hold to the end | 1.057 | 1.081 | 2.24% | 3 |
| **this bot (SMA-48 entry, 3.5% trailing stop, 30%)** | **1.044** | **1.073** | **2.70%** | **5** |

The naive per-candle momentum bot loses badly: it buys every up candle and sells every
down candle, paying fees on 440 fills and selling into dips, for a 21% drawdown. Waiting
for a 12-hour trend and exiting only on a real slide keeps trades rare (5 in the practice
window) and drawdowns shallow, while capturing almost all of the buy-and-hold upside.

## Robustness (not just the practice window)

The final window (2026-12-11 to 2026-12-14) is a different 3 days, so the same strategy
was also run on three synthetic regimes built from the practice data: returns
sign-flipped (mirror downtrend), time-reversed (downtrend), and shuffled returns
(choppy, no trend).

| regime | this bot's score |
| --- | --- |
| practice window as-is (uptrend) | 1.044 |
| sign-flipped (downtrend) | 0.929 |
| time-reversed (downtrend) | 0.964 |
| shuffled (choppy) | 1.047 |

Worst regime 0.929, mean 0.996. For comparison, on the same regimes the house momentum
baseline scores 0.55–0.63 everywhere, and buy-and-hold scores 0.83 in the flipped
downtrend. The trailing stop is what keeps the downtrend score up: in a slide each
position is cut after a 3.5% fall instead of riding it down.

## Determinism

Pure integer arithmetic on the prices seen so far. No randomness, no clock, no network,
no floats, no dependence on dict order. The same candle stream always gives the same
decisions, so the two grading runs agree byte for byte.
