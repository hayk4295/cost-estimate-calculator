#!/usr/bin/env python3
"""Compare one-month cloud cost scenarios against locally supplied rates."""
import argparse
import json
from decimal import Decimal, ROUND_HALF_UP, localcontext
from pathlib import Path
import re
import sys

NUMBER = re.compile(r"[0-9]{1,12}(?:\.[0-9]{1,12})?")
TITLE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,59}")
CENT = Decimal("0.01")
UNITS = (
    ("instance_hours", "compute_per_instance_hour", Decimal(1)),
    ("gb_months", "storage_per_gb_month", Decimal(1)),
    ("requests", "requests_per_1000", Decimal(1000)),
)


def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate field: {key!r}")
        result[key] = value
    return result


def fields(value, required, label):
    if not isinstance(value, dict) or set(value) != set(required):
        raise ValueError(f"{label}: expected exactly {', '.join(required)}")
    return value


def number(raw, label, *, integer=False):
    if not isinstance(raw, str) or not NUMBER.fullmatch(raw) or (integer and "." in raw):
        kind = "whole number" if integer else "decimal"
        raise ValueError(f"{label}: expected a nonnegative {kind} string (up to 12 digits on each side)")
    return Decimal(raw)


def money(value):
    return str(value.quantize(CENT, rounding=ROUND_HALF_UP))


def calc(data):
    fields(data, ("currency", "budget", "rates", "scenarios"), "input")
    currency = data["currency"]
    if not isinstance(currency, str) or not re.fullmatch("[A-Z]{3}", currency):
        raise ValueError("currency: expected a three-letter uppercase label")
    budget = data["budget"]
    if budget is not None:
        budget = number(budget, "budget")
        if budget.as_tuple().exponent < -2:
            raise ValueError("budget: use at most two fractional digits")
    rates = fields(data["rates"], [rate for _, rate, _ in UNITS], "rates")
    scenarios = data["scenarios"]
    if not isinstance(scenarios, list) or not 1 <= len(scenarios) <= 100:
        raise ValueError("scenarios: expected a list of 1–100 entries")
    parsed_rates = {rate: number(rates[rate], rate) for _, rate, _ in UNITS}
    output = []
    names = set()
    with localcontext() as ctx:
        ctx.prec = 64  # Input bounds guarantee exact arithmetic through the final rounding.
        for row in scenarios:
            fields(row, ("name", *(quantity for quantity, _, _ in UNITS)), "scenario")
            name = row["name"]
            if not isinstance(name, str) or not TITLE.fullmatch(name) or name != name.strip():
                raise ValueError("scenario name: use 1–60 letters, digits, spaces, underscores, or hyphens")
            if name.casefold() in names:
                raise ValueError(f"duplicate scenario name: {name}")
            names.add(name.casefold())
            charges = {}
            for quantity, rate, divisor in UNITS:
                usage = number(row[quantity], f"{name}.{quantity}", integer=quantity == "requests")
                charges[quantity] = usage * parsed_rates[rate] / divisor
            total = sum(charges.values(), Decimal(0))
            rounded = Decimal(money(total))
            if not output:
                baseline = rounded
            output.append({
                "name": name,
                "charges_exact": {k: format(v, "f") for k, v in charges.items()},
                "total": money(rounded),
                "delta_vs_first": money(rounded - baseline),
                "over_budget": None if budget is None else rounded > budget,
            })
        return {
            "currency": currency, "budget": None if budget is None else money(budget),
            "baseline": output[0]["name"], "scenarios": output,
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="one UTF-8 rate-and-usage JSON file")
    args = parser.parse_args(argv)
    try:
        with args.input.open(encoding="utf-8") as source:
            raw = source.read(262145)
        if len(raw) > 262144:
            raise ValueError("input exceeds 262144 characters")
        data = json.loads(raw, object_pairs_hook=reject_duplicate_keys)
        report = calc(data)
    except (ValueError, OSError, RecursionError) as exc:
        print(f"estimate: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
