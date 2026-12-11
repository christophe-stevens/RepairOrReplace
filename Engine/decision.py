"""3-way HEOR-style net-cost comparison: Repair current car vs. Replace with
like-for-like used. Future failure risk is the Weibull-hazard-weighted,
discounted expected repair cost over the chosen horizon."""
import random
from dataclasses import dataclass, replace

from weibull import weibull_hazard


@dataclass
class Inputs:
    age_years: float
    mileage: float
    diag_cost: float
    repair_quote: float
    used_price: float
    horizon_years: int
    k: float
    lam: float
    avg_future_repair_cost: float
    discount_rate: float = 0.05
    replacement_age_years: float = 3.0


def expected_future_risk(start_age, horizon, k, lam, avg_cost, discount_rate):
    """Sum over the horizon of P(first failure in year t | survived to t) *
    avg_cost, discounted. A light renewal-process approximation, not a full
    repeated-failure simulation."""
    total, survive = 0.0, 1.0
    for yr in range(1, horizon + 1):
        h = min(weibull_hazard(start_age + yr, k, lam), 0.9)
        p_fail_this_year = survive * h
        survive *= (1 - h)
        total += p_fail_this_year * avg_cost / ((1 + discount_rate) ** yr)
    return total


def net_cost_repair(i: Inputs):
    future = expected_future_risk(i.age_years, i.horizon_years, i.k, i.lam,
                                   i.avg_future_repair_cost, i.discount_rate)
    return i.diag_cost + i.repair_quote + future


def net_cost_replace_used(i: Inputs):
    future = expected_future_risk(i.replacement_age_years, i.horizon_years, i.k, i.lam,
                                   i.avg_future_repair_cost, i.discount_rate)
    return i.used_price + future


def breakeven_repair_cost(i: Inputs):
    """Max repair_quote at which repair still beats buying used, holding
    everything else fixed."""
    cost_used = net_cost_replace_used(i)
    future_repair = expected_future_risk(i.age_years, i.horizon_years, i.k, i.lam,
                                          i.avg_future_repair_cost, i.discount_rate)
    return cost_used - i.diag_cost - future_repair


def monte_carlo_compare(i: Inputs, n=3000, repair_cost_variance=0.3, used_price_variance=0.15):
    """Expected-regret check: how often does 'repair' actually come out cheaper
    once repair quote and used-car price are allowed to jitter?"""
    repair_wins, diffs = 0, []
    for _ in range(n):
        trial = replace(
            i,
            repair_quote=i.repair_quote * random.uniform(1 - repair_cost_variance, 1 + repair_cost_variance),
            used_price=i.used_price * random.uniform(1 - used_price_variance, 1 + used_price_variance),
        )
        cr, cu = net_cost_repair(trial), net_cost_replace_used(trial)
        diffs.append(cu - cr)
        if cr < cu:
            repair_wins += 1
    return repair_wins / n, sum(diffs) / len(diffs)
