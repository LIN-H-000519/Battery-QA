from __future__ import annotations

import csv
from io import StringIO
from typing import Any, Optional

import numpy as np


class PredictionInputError(ValueError):
    pass


def _normalize_header(name: str) -> str:
    return name.strip().lower().replace(" ", "").replace("_", "")


def _find_column(headers: list[str], candidates: set[str]) -> Optional[str]:
    normalized = {_normalize_header(header): header for header in headers}
    for candidate in candidates:
        if candidate in normalized:
            return normalized[candidate]
    return None


def parse_soh_csv(content: bytes) -> tuple[list[float], list[float]]:
    text = content.decode("utf-8-sig")
    reader = csv.DictReader(StringIO(text))
    if not reader.fieldnames:
        raise PredictionInputError("CSV must include headers for cycle and SOH.")

    cycle_col = _find_column(reader.fieldnames, {"cycle", "cycles", "cyclenumber", "循环圈数"})
    soh_col = _find_column(reader.fieldnames, {"soh", "stateofhealth", "health"})
    if not cycle_col or not soh_col:
        raise PredictionInputError("CSV must include cycle and SOH columns.")

    cycles: list[float] = []
    soh_values: list[float] = []
    for row in reader:
        try:
            cycle = float(row[cycle_col])
            soh = float(row[soh_col])
        except (TypeError, ValueError):
            continue
        cycles.append(cycle)
        soh_values.append(soh)

    if len(cycles) < 2:
        raise PredictionInputError("CSV must include at least two valid cycle/SOH rows.")

    order = np.argsort(np.array(cycles))
    sorted_cycles = np.array(cycles, dtype=float)[order]
    sorted_soh = np.array(soh_values, dtype=float)[order]
    return sorted_cycles.tolist(), sorted_soh.tolist()


def predict_soh(content: bytes, filename: str) -> dict[str, Any]:
    cycles, soh_values = parse_soh_csv(content)
    x = np.array(cycles, dtype=float)
    y = np.array(soh_values, dtype=float)

    degree = 2 if len(x) >= 4 else 1
    coefficients = np.polyfit(x, y, degree)
    polynomial = np.poly1d(coefficients)

    step = max(1.0, float(np.median(np.diff(x))))
    horizon = max(5 * step, 0.4 * max(abs(float(x[-1])), 1.0))
    future_end = float(x[-1] + horizon)
    future_cycles = np.linspace(float(x[0]), future_end, num=120)
    predicted = np.clip(polynomial(future_cycles), 0, 110)

    key_cycles = sorted(set([float(x[-1]), float(x[-1] + 2 * step), float(future_end)]))
    key_predictions = [
        {"cycle": round(cycle, 2), "soh": round(float(np.clip(polynomial(cycle), 0, 110)), 4)}
        for cycle in key_cycles
    ]

    return {
        "file_name": filename,
        "method": "quadratic_polyfit" if degree == 2 else "linear_polyfit",
        "observed_points": [
            {"cycle": round(float(cycle), 2), "soh": round(float(soh), 4)}
            for cycle, soh in zip(x, y)
        ],
        "predicted_points": [
            {"cycle": round(float(cycle), 2), "soh": round(float(soh), 4)}
            for cycle, soh in zip(future_cycles, predicted)
        ],
        "key_predictions": key_predictions,
    }
