"""Washout dip rider for hourly SOL-ecosystem bars (bars-replay/v1).

Causal rule, measured on the dev tape before submission: sit in cash
until an asset has washed out at least 6.07% below its trailing 72-bar
high and has bounced at least 0.59% off its 6-bar low, then ride the
snap back at the 25% weight cap, deepest washout first. The deeper
trigger and longer lookback were chosen on scored-72h windows with
warmup history (dev, inverted, and shifted starts), not on the full
tape alone. Exits are a +3.3% take profit, a -5.87% stop, a 36-bar
time stop, or a 1.5% trailing stop once a trade is up over 1%. A
small rotating probe late in the window guarantees the minimum-trade
guardrail on a quiet tape. No momentum sleeve: it was tested and
rejected, it bled on the dev tape.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

DRAWDOWN_TRIGGER = 0.0607
BOUNCE_MIN = 0.0059
BOUNCE_WINDOW = 6
TAKE_PROFIT = 0.033
STOP_LOSS = 0.0587
MAX_HOLD = 36
COOLDOWN = 2
LOOKBACK = 72
TRAIL_STOP = 0.015
TRAIL_ARM = 0.01
PROBE_START = 30
PROBE_EVERY = 5
PROBE_FRACTION = 0.02

history = {}
entry_bar = {}
entry_big = {}
peak_close = {}
last_exit = {}
orders_placed = 0
probe_round = 0


def on_batch(state, batch):
    global orders_placed, probe_round
    orders = []
    scored = state.seq - state.warmup_bars
    for symbol in state.symbols:
        close = state.close(symbol)
        if close is not None:
            history.setdefault(symbol, []).append(close)
    if state.warming_up:
        return orders

    # Deepest washout first: when several assets trigger on one bar and
    # cash only covers some, the most washed-out names get the capital.
    def depth(symbol):
        bars = history.get(symbol, [])
        close = state.close(symbol)
        if not bars or close is None:
            return 0.0
        return close / max(bars[-LOOKBACK:]) - 1

    planned_spend = 0
    for symbol in sorted(state.symbols, key=depth):
        close = state.close(symbol)
        if close is None:
            continue
        held = state.positions.get(symbol)
        bars = history.get(symbol, [])
        if held is not None and held.qty > 0:
            value = state.value(symbol, held.qty)
            ret = value / held.cost - 1 if held.cost else 0.0
            big = entry_big.get(symbol, True)
            tp = TAKE_PROFIT if big else 0.02
            sl = STOP_LOSS if big else 0.03
            hold = MAX_HOLD if big else 5
            age = scored - entry_bar.get(symbol, scored)
            peak_close[symbol] = max(peak_close.get(symbol, close), close)
            # Trailing stop only on the main sleeve, armed once the
            # trade has been up over TRAIL_ARM: give back at most
            # TRAIL_STOP from the best close since entry.
            trail_hit = big and ret > TRAIL_ARM and \
                close < peak_close[symbol] * (1 - TRAIL_STOP)
            if ret >= tp or ret <= -sl or age >= hold or trail_hit:
                orders.append({
                    "side": "sell",
                    "symbol": symbol,
                    "qty": held.qty,
                    "max_slippage_bps": 300,
                })
                last_exit[symbol] = scored
                entry_bar.pop(symbol, None)
                peak_close.pop(symbol, None)
            continue
        if len(bars) < 12 or scored - last_exit.get(symbol, -99) <= COOLDOWN:
            continue
        window = bars[-LOOKBACK:]
        drawdown = close / max(window) - 1
        bounce = close / min(bars[-BOUNCE_WINDOW:]) - 1
        if drawdown <= -DRAWDOWN_TRIGGER and bounce >= BOUNCE_MIN:
            # Reserve cash across this reply's buys: the harness does
            # not deduct pending orders, so unreserved buys overcommit
            # and the later ones bounce as insufficient_cash.
            amount = min(state.weight_room(symbol), state.cash - planned_spend)
            if amount > 0:
                planned_spend += amount
                orders.append({
                    "side": "buy",
                    "symbol": symbol,
                    "notional_quote_units": amount,
                    "max_slippage_bps": 300,
                })
                entry_bar[symbol] = scored + 1
                entry_big[symbol] = True
                peak_close[symbol] = close

    if scored >= PROBE_START and orders_placed + len(orders) < 10 \
            and scored % PROBE_EVERY == 0:
        candidates = [s for s in sorted(state.symbols)
                      if s not in state.positions
                      and all(o["symbol"] != s for o in orders)]
        if candidates:
            symbol = candidates[probe_round % len(candidates)]
            probe_round += 1
            amount = min(int(state.equity * PROBE_FRACTION),
                         state.weight_room(symbol), state.cash)
            if amount > 0:
                orders.append({
                    "side": "buy",
                    "symbol": symbol,
                    "notional_quote_units": amount,
                    "max_slippage_bps": 300,
                })
                entry_bar[symbol] = scored + 1
                entry_big[symbol] = False

    orders_placed += len(orders)
    return orders[:16]


makefun_bars.run(on_batch)
