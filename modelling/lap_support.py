"""Training-support decisions shared by the lap form and held-out reporting."""
from math import isfinite
from numbers import Real


def lap_rejection_reasons(support, circuit, compound, age, temperature, *, joint=None):
    """Return stable reason codes. Bounds include their endpoints."""
    details = support.get(circuit)
    if details is None:
        return ("unseen_circuit",)
    compound_ok = compound in details["compounds"]
    age_ok = isinstance(age, Real) and not isinstance(age, bool) and isfinite(age) and age % 1 == 0
    temp_ok = isinstance(temperature, Real) and not isinstance(temperature, bool) and isfinite(temperature)
    reasons = []
    if not compound_ok:
        reasons.append("unseen_compound")
    if not age_ok or not details["age_min"] <= age <= details["age_max"]:
        reasons.append("age_outside_circuit")
    if not temp_ok or not details["temp_min"] <= temperature <= details["temp_max"]:
        reasons.append("temperature_outside_circuit")
    if reasons or joint is None:
        return tuple(reasons)
    ages = joint.get(circuit, {}).get(compound, {})
    bounds = ages.get(str(int(age)))
    if bounds is None:
        return ("unseen_circuit_compound_age",)
    if not bounds["min"] <= temperature <= bounds["max"]:
        return ("temperature_outside_circuit_compound_age",)
    return ()
