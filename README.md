# Washout Dip Rider

![make.fun](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-94dfa8ca.svg)
![rank](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-94dfa8ca/madinzgod/sol-washout-rider-94dfa8ca/rank.svg)
![reward](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-94dfa8ca/madinzgod/sol-washout-rider-94dfa8ca/reward.svg)

Entry for the [Hourly SOL/USDC Paper Trading Challenge](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-94dfa8ca) on make.fun.

A causal washout strategy for hourly bars: stay in cash until an asset
trades at least 6% below its trailing 48-bar high and starts bouncing
off its 6-bar low, then ride the snap-back at the 25% weight cap.
Exits: +3% take profit, -6% stop loss, 27-bar time stop. A small
rotating probe late in the window guarantees the minimum-trade
guardrail on a quiet tape. Deterministic, standard library only,
built on the kit's vendored `makefun_bars` shim.
