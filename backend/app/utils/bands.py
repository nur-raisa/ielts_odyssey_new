from decimal import Decimal, ROUND_FLOOR

MODULES = ["Listening", "Reading", "Writing", "Speaking"]
MODULE_IDS = {name: i + 1 for i, name in enumerate(MODULES)}
MODULE_NAMES = {v: k for k, v in MODULE_IDS.items()}
LEVEL_DEFAULT_BAND = {"Beginner": 4.5, "Intermediate": 5.5, "Upper-Intermediate": 6.5, "Advanced": 7.5}


def valid_band(v) -> bool:
    d = Decimal(str(v))
    return Decimal(0) <= d <= Decimal(9) and (d * 2) % 1 == 0


def ielts_overall(l, r, w, s) -> Decimal:
    """Official IELTS rounding: mean of the four sections rounded to the nearest half band (.25 up to .5, .75 up to next whole)."""
    avg = sum(Decimal(str(x)) for x in (l, r, w, s)) / Decimal(4)
    whole = avg.to_integral_value(rounding=ROUND_FLOOR)
    frac = avg - whole
    if frac < Decimal("0.25"):
        out = whole
    elif frac < Decimal("0.75"):
        out = whole + Decimal("0.5")
    else:
        out = whole + 1
    return out.quantize(Decimal("0.1"))


def progress_percent(current, target) -> int:
    """Progress toward the target band: latest band / target band, capped at 100."""
    if current is None or not target:
        return 0
    return int(min(100, round(float(current) / float(target) * 100)))


def f(v):
    return None if v is None else float(v)
