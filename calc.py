"""Pure calculation helpers (no Kivy imports).

Recovered from the original build and kept numerically identical, with extra
guards (non-finite input, divide-by-zero) and a few extra outputs
(loss at SL, net at TP1/TP2, SL-vs-liquidation warning).
"""
import math
from typing import Optional

DEFAULT_SL_PCT = 0.7   # stop-loss distance, % of entry   (was hard-coded 0.7 %)
DEFAULT_TP1_R = 2.0    # take-profit 1, multiples of risk (was hard-coded 2R)
DEFAULT_TP2_R = 4.0    # take-profit 2, multiples of risk (was hard-coded 4R)


def safe_float(text) -> Optional[float]:
    try:
        value = str(text).replace(",", "").replace("%", "").strip()
        if not value:
            return None
        x = float(value)
        return x if math.isfinite(x) else None
    except Exception:
        return None


# ---------- formatting ----------
def fmt_num(x, decimals=2):
    return "-" if x is None else f"{x:,.{decimals}f}"


def _signed_dollars(x, decimals):
    if round(x, decimals) == 0:
        x = 0.0
    return f"-${abs(x):,.{decimals}f}" if x < 0 else f"${x:,.{decimals}f}"


def fmt_money(x, decimals=2):
    return "-" if x is None else _signed_dollars(x, decimals)


def fmt_money0(x):
    return "-" if x is None else _signed_dollars(x, 0)


def fmt_pkr0(x):
    return "-" if x is None else f"{x:,.0f}"


def fmt_pct_ratio(x):
    return "-" if x is None else f"{x * 100:,.2f}%"


def fmt_price(x):
    return "-" if x is None else _signed_dollars(x, 4)


def fmt_lev(x):
    if x is None:
        return "-"
    return f"{int(round(x))}" if abs(x - round(x)) < 1e-9 else f"{x:,.2f}"


# ---------- liquidation factor helpers ----------
# "factor" = distance from entry to liquidation as a fraction of entry (0.02 = 2 %)
def normalize_liq_pct_input(x):
    """Accepts 0.05 (fraction) or 5 (percent). Returns percent, or None."""
    if x is None:
        return None
    x = abs(x)
    if x <= 0:
        return None
    return x * 100.0 if x <= 1 else x


def liq_factor_from_pct_input(x):
    pct = normalize_liq_pct_input(x)
    return None if pct is None else pct / 100.0


def pct_from_liq_factor(f):
    return None if f is None or f <= 0 else f * 100.0


def lev_from_liq_pct_input(x):
    factor = liq_factor_from_pct_input(x)
    return None if factor is None or factor <= 0 else 1.0 / factor


def liq_factor_from_price(is_long, entry, liq_price):
    if entry is None or liq_price is None or entry <= 0 or liq_price <= 0:
        return None
    factor = (entry - liq_price) / entry if is_long else (liq_price - entry) / entry
    return None if factor <= 0 else factor


def liq_price_from_factor(is_long, entry, factor):
    if entry is None or factor is None or entry <= 0 or factor <= 0:
        return None
    return entry * (1 - factor) if is_long else entry * (1 + factor)


def derive_side_liq_factor(is_long, entry, pct_input, price_input, prefer="pct"):
    from_pct = liq_factor_from_pct_input(pct_input)
    from_px = liq_factor_from_price(is_long, entry, price_input)
    first, second = (from_px, from_pct) if prefer == "price" else (from_pct, from_px)
    return first if first is not None else second


def pick_liq_source(last_source, long_entry, short_entry,
                    long_pct, long_price, short_pct, short_price):
    """First usable liquidation target wins (most recently edited field first).
    Returns (factor, side, mode) or (None, None, None)."""
    source_map = {
        "long_pct": (liq_factor_from_pct_input(long_pct), "long", "pct"),
        "long_price": (liq_factor_from_price(True, long_entry, long_price), "long", "price"),
        "short_pct": (liq_factor_from_pct_input(short_pct), "short", "pct"),
        "short_price": (liq_factor_from_price(False, short_entry, short_price), "short", "price"),
    }
    for key in (last_source, "long_pct", "long_price", "short_pct", "short_price"):
        factor, side, mode = source_map.get(key, (None, None, None))
        if factor is not None:
            return factor, side, mode
    return None, None, None


# ---------- trade maths ----------
def calc_rr_levels(is_long, entry, sl_pct=DEFAULT_SL_PCT, tp1_r=DEFAULT_TP1_R, tp2_r=DEFAULT_TP2_R):
    risk_pct = sl_pct / 100.0
    if is_long:
        sl = entry * (1 - risk_pct)
        risk = entry - sl
        return sl, entry + tp1_r * risk, entry + tp2_r * risk
    sl = entry * (1 + risk_pct)
    risk = sl - entry
    return sl, entry - tp1_r * risk, entry - tp2_r * risk


def calc_liq(is_long, entry, leverage):
    if leverage is None or leverage <= 0:
        return None
    return entry * (1 - 1 / leverage) if is_long else entry * (1 + 1 / leverage)


def calc_target_price(is_long, entry, qty, target_net, fee_pct_profit):
    """Price at which net profit (after profit-fee) equals target_net."""
    if (entry is None or qty is None or qty <= 0 or target_net is None
            or fee_pct_profit is None):
        return None
    gross_required = (target_net / (1 - fee_pct_profit)
                      if target_net > 0 and fee_pct_profit < 1 else target_net)
    move = gross_required / qty
    return entry + move if is_long else entry - move


def net_after_fee(gross, fee_pct_profit):
    fees = gross * fee_pct_profit if gross > 0 else 0.0
    return gross - fees, fees


EMPTY_RESULT_KEYS = ("qty", "sl", "tp1", "tp2", "liq", "fees", "net", "roi", "pkr",
                     "target_price_usd", "target_price_roi", "target_leverage_liq",
                     "loss_sl", "net_tp1", "net_tp2", "warning")


def calculate_trade(is_long, entry, mark, pp, bal_usd, lev, fx, fee_pct_profit,
                    target_usd, target_roi_pct, target_liq_pct_input,
                    sl_pct=DEFAULT_SL_PCT, tp1_r=DEFAULT_TP1_R, tp2_r=DEFAULT_TP2_R):
    result = {k: None for k in EMPTY_RESULT_KEYS}
    if None in (entry, pp, bal_usd, lev, fx, fee_pct_profit):
        return result
    if entry <= 0 or pp <= 0 or bal_usd <= 0 or lev <= 0 or fx <= 0:
        return result

    qty = pp / entry
    sl, tp1, tp2 = calc_rr_levels(is_long, entry, sl_pct, tp1_r, tp2_r)
    liq = calc_liq(is_long, entry, lev)

    fees = net = roi = pkr = None
    if mark is not None and mark > 0:
        gross = (mark - entry) * qty if is_long else (entry - mark) * qty
        net, fees = net_after_fee(gross, fee_pct_profit)
        roi = net / bal_usd
        pkr = net * fx

    target_net_from_roi = bal_usd * (target_roi_pct / 100.0) if target_roi_pct is not None else None

    warning = None
    if liq is not None and ((is_long and liq >= sl) or (not is_long and liq <= sl)):
        warning = "stop-loss is beyond liquidation"

    result.update({
        "qty": qty, "sl": sl, "tp1": tp1, "tp2": tp2, "liq": liq,
        "fees": fees, "net": net, "roi": roi, "pkr": pkr,
        "target_price_usd": calc_target_price(is_long, entry, qty, target_usd, fee_pct_profit),
        "target_price_roi": calc_target_price(is_long, entry, qty, target_net_from_roi, fee_pct_profit),
        "target_leverage_liq": lev_from_liq_pct_input(target_liq_pct_input),
        "loss_sl": -qty * abs(entry - sl),
        "net_tp1": net_after_fee(qty * abs(tp1 - entry), fee_pct_profit)[0],
        "net_tp2": net_after_fee(qty * abs(tp2 - entry), fee_pct_profit)[0],
        "warning": warning,
    })
    return result


def grand_totals(results, bal_usd, fx):
    nets = [r["net"] for r in results if r["net"] is not None]
    net = sum(nets) if nets else None
    net_pkr = net * fx if net is not None and fx is not None else None
    net_roi = net / bal_usd if net is not None and bal_usd not in (None, 0) else None
    status = "PROFIT" if net is not None and net > 0 else "LOSS" if net is not None and net < 0 else "NO TRADE"
    return net, net_pkr, net_roi, status
