"""Empirical hazard -> Weibull fit (median-rank log-log regression, no scipy needed),
plus the defect-vs-misuse Bayes split described in the design notes:
a Weibull skewed toward t->0 models a manufacturing defect, a constant-rate
Poisson process models misuse/accidental damage."""
import math


def life_table(joint_counts, max_age=20):
    """From the (age_bucket, outcome) joint counts: per-age hazard and the
    Kaplan-Meier-style survival curve S(age) = product_{a<=age}(1 - hazard(a))."""
    hazard, curve = {}, {}
    survival = 1.0
    for age in range(max_age + 1):
        fail = joint_counts.get((age, "fail"), 0)
        passed = joint_counts.get((age, "pass"), 0)
        total = fail + passed
        h = fail / total if total else 0.0
        hazard[age] = h
        survival *= (1 - h)
        curve[age] = survival
    return hazard, curve


def fit_weibull(curve):
    """ln(-ln(S(t))) = k*ln(t) - k*ln(lambda); fit k, lambda by least squares."""
    xs, ys = [], []
    for age, s in curve.items():
        if age <= 0 or not (0 < s < 1):
            continue
        xs.append(math.log(age))
        ys.append(math.log(-math.log(s)))
    if len(xs) < 2:
        return 1.0, 15.0
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    k = sxy / sxx if sxx else 1.0
    b = my - k * mx
    lam = math.exp(-b / k) if k else 15.0
    return max(k, 0.05), max(lam, 0.5)


def weibull_hazard(t, k, lam):
    t = max(t, 0.01)
    return (k / lam) * (t / lam) ** (k - 1)


def defect_vs_misuse(age_years, misuse_rate, k_defect=0.6, lam_defect=1.5):
    """P(defect | failure at age_years) via two competing hazards: an early-life
    Weibull (k_defect < 1) for manufacturing defects, and a flat-rate Poisson
    process (misuse_rate) for accidental damage/misuse."""
    h_defect = weibull_hazard(age_years, k_defect, lam_defect)
    return h_defect / (h_defect + misuse_rate)
