"""Audit synthetic patch values against documented knob settings."""

from decimal import Decimal


def label(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be nonempty text")
    return value.strip()


def amount(value, name):
    if type(value) not in (int, float, Decimal):
        raise ValueError(f"{name} must be a number")
    exact = Decimal(str(value))
    if not exact.is_finite() or exact.copy_abs() > 1_000_000:
        raise ValueError(f"{name} must be finite and within ±1000000")
    if exact and exact.as_tuple().exponent < -8:
        raise ValueError(f"{name} may use up to eight decimal places")
    return exact if exact else Decimal(0)


def audit(document):
    if not isinstance(document, dict) or not isinstance(document.get("parameters"), dict):
        raise ValueError("use an object with parameters and patches")
    specs = {}
    for key, raw in document["parameters"].items():
        key = label(key, "parameter")
        if key in specs or not isinstance(raw, dict):
            raise ValueError(f"duplicate or invalid parameter {key}")
        low = amount(raw.get("min"), f"{key} min")
        high = amount(raw.get("max"), f"{key} max")
        default = amount(raw.get("default"), f"{key} default")
        step = amount(raw["step"], f"{key} step") if "step" in raw else None
        if low >= high or not low <= default <= high or step is not None and (step <= 0 or (default - low) % step):
            raise ValueError(f"{key} requires increasing bounds and a valid default")
        specs[key] = {"low": low, "high": high, "default": default, "step": step}
    if not specs or not isinstance(document.get("patches"), list):
        raise ValueError("declare at least one parameter and provide a patches array")

    seen = set()
    results = []
    valid_values = {name: [] for name in specs}
    for patch in document["patches"]:
        if not isinstance(patch, dict) or not isinstance(patch.get("settings"), dict):
            raise ValueError("each patch requires a name and settings object")
        name = label(patch.get("name"), "patch name")
        if name in seen:
            raise ValueError(f"duplicate patch {name}")
        seen.add(name)
        settings = {}
        issues = []
        for key, value in patch["settings"].items():
            key = label(key, "knob name")
            if key in settings:
                raise ValueError(f"{name} contains duplicate knob {key}")
            settings[key] = amount(value, f"{name} {key}")
            if key not in specs:
                issues.append({"parameter": key, "kind": "unknown", "value": float(settings[key])})
        changed = {}
        defaulted = []
        for key, spec in specs.items():
            if key not in settings:
                defaulted.append(key)
            current = settings.get(key, spec["default"])
            if not spec["low"] <= current <= spec["high"]:
                issues.append({"parameter": key, "kind": "range", "value": float(current)})
                continue
            if spec["step"] is not None and (current - spec["low"]) % spec["step"]:
                issues.append({"parameter": key, "kind": "step", "value": float(current)})
                continue
            if current != spec["default"]:
                changed[key] = float(current - spec["default"])
            valid_values[key].append(current)
        results.append({"name": name, "change_from_default": changed, "defaulted": defaulted, "issues": issues})

    index = {}
    for name, values in valid_values.items():
        spec = specs[name]
        spread = max(values) - min(values) if values else None
        index[name] = {
            "min_used": float(min(values)) if values else None,
            "max_used": float(max(values)) if values else None,
            "span_pct": None if spread is None else round(float(100 * spread / (spec["high"] - spec["low"])), 2),
            "varies": spread is not None and spread != 0,
        }
    return {"patches": results, "parameters": index}


def show(result):
    lines = ["Patch comparison against declared defaults", ""]
    for patch in result["patches"]:
        changes = ", ".join(f"{key} {delta:+g}" for key, delta in patch["change_from_default"].items())
        lines.append(f"{patch['name']}: {changes or 'no valid changes'}")
        for issue in patch["issues"]:
            lines.append(f"  {issue['kind']}: {issue['parameter']} = {issue['value']:g}")
    lines.extend(["", "Valid range used across patches"])
    for name, entry in result["parameters"].items():
        if entry["span_pct"] is None:
            lines.append(f"  {name}: no valid settings")
        else:
            lines.append(f"  {name}: {entry['min_used']:g}–{entry['max_used']:g} "
                         f"({entry['span_pct']:g}% of full range)")
    return "\n".join(lines)


def cli():
    import argparse
    from decimal import DecimalException
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="path to a JSON input file")
    parser.add_argument("--json", action="store_true", help="write the report as JSON")
    args = parser.parse_args()

    def unique_object(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError(f"duplicate JSON key {key}")
            out[key] = value
        return out

    def invalid_number(token):
        raise ValueError(f"invalid JSON number {token}")

    try:
        data = json.loads(args.input.read_text(encoding="utf-8"), parse_float=Decimal,
                          parse_constant=invalid_number, object_pairs_hook=unique_object)
        result = audit(data)
    except (OSError, ValueError, DecimalException, OverflowError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, allow_nan=False) if args.json else show(result))


if __name__ == "__main__":
    cli()
