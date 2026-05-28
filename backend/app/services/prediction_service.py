from __future__ import annotations

import csv
from io import StringIO
from typing import Any, Optional

import numpy as np
from scipy.optimize import curve_fit
from scipy.signal import savgol_filter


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
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise PredictionInputError("CSV must be UTF-8 encoded.") from exc

    reader = csv.DictReader(StringIO(text))
    if not reader.fieldnames:
        raise PredictionInputError("CSV must include headers for cycle and SOH.")

    cycle_col = _find_column(reader.fieldnames, {"cycle", "cycles", "cyclenumber", "cycleindex", "循环圈数"})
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
        if not np.isfinite(cycle) or not np.isfinite(soh):
            continue
        if cycle < 0:
            continue
        cycles.append(cycle)
        soh_values.append(soh)

    if len(cycles) < 2:
        raise PredictionInputError("CSV must include at least two valid cycle/SOH rows.")

    order = np.argsort(np.array(cycles))
    sorted_cycles = np.array(cycles, dtype=float)[order]
    sorted_soh = np.array(soh_values, dtype=float)[order]
    if np.max(sorted_soh) <= 1.5:
        sorted_soh = sorted_soh * 100
    if np.any(sorted_soh < 0) or np.any(sorted_soh > 120):
        raise PredictionInputError("SOH values should be percentages between 0 and 120, or ratios between 0 and 1.")
    return sorted_cycles.tolist(), sorted_soh.tolist()


def _hampel_filter(values: np.ndarray, window: int = 3, n_sigmas: float = 3.0) -> tuple[np.ndarray, np.ndarray]:
    filtered = values.copy()
    outlier_mask = np.zeros(len(values), dtype=bool)
    for index, value in enumerate(values):
        left = max(0, index - window)
        right = min(len(values), index + window + 1)
        local = values[left:right]
        median = np.median(local)
        mad = np.median(np.abs(local - median))
        if mad == 0:
            continue
        threshold = n_sigmas * 1.4826 * mad
        if abs(value - median) > threshold:
            filtered[index] = median
            outlier_mask[index] = True
    return filtered, outlier_mask


def _smooth_soh(values: np.ndarray) -> tuple[np.ndarray, int]:
    if len(values) < 7:
        return values.copy(), 0
    window = min(11, len(values) if len(values) % 2 == 1 else len(values) - 1)
    if window < 5:
        return values.copy(), 0
    return savgol_filter(values, window_length=window, polyorder=2, mode="interp"), window


def _semi_empirical_model(cycles: np.ndarray, s0: float, a: float, tau: float, b: float, c: float) -> np.ndarray:
    return s0 + a * (1.0 - np.exp(-cycles / tau)) - b * np.sqrt(np.maximum(cycles, 0)) - c * cycles


def _fit_semi_empirical(cycles: np.ndarray, soh_ratio: np.ndarray) -> tuple[np.ndarray, bool]:
    initial = np.array(
        [
            float(np.clip(soh_ratio[0], 0.5, 1.2)),
            float(np.clip(np.max(soh_ratio) - soh_ratio[0], 0.0, 0.08)),
            5.0,
            1e-8,
            max(float((soh_ratio[0] - soh_ratio[-1]) / max(cycles[-1] - cycles[0], 1.0)), 1e-8),
        ]
    )
    bounds = (
        np.array([0.0, 0.0, 0.5, 0.0, 0.0]),
        np.array([1.3, 0.2, max(80.0, cycles[-1] * 2.0), 0.05, 0.01]),
    )
    try:
        params, _ = curve_fit(
            _semi_empirical_model,
            cycles,
            soh_ratio,
            p0=initial,
            bounds=bounds,
            maxfev=200000,
        )
        return params, True
    except Exception:
        coef = np.polyfit(cycles, soh_ratio, 1)
        return np.array([float(coef[1]), 0.0, 5.0, 0.0, max(-float(coef[0]), 0.0)]), False


def _r2_score(actual: np.ndarray, predicted: np.ndarray) -> float | None:
    ss_res = float(np.sum((actual - predicted) ** 2))
    ss_tot = float(np.sum((actual - np.mean(actual)) ** 2))
    if ss_tot == 0:
        return None
    return 1.0 - ss_res / ss_tot


def predict_soh(content: bytes, filename: str) -> dict[str, Any]:
    cycles, soh_values = parse_soh_csv(content)
    x = np.array(cycles, dtype=float)
    y_percent = np.array(soh_values, dtype=float)
    y_ratio = y_percent / 100.0
    filtered_ratio, outlier_mask = _hampel_filter(y_ratio)
    smoothed_ratio, smoothing_window = _smooth_soh(filtered_ratio)
    params, fitted_with_semiphysical_model = _fit_semi_empirical(x, smoothed_ratio)
    fitted_ratio = _semi_empirical_model(x, *params)
    fitted_percent = fitted_ratio * 100.0
    mae = float(np.mean(np.abs(fitted_percent - y_percent)))
    rmse = float(np.sqrt(np.mean((fitted_percent - y_percent) ** 2)))
    r2 = _r2_score(y_percent, fitted_percent)

    step = max(1.0, float(np.median(np.diff(x))))
    future_end = max(float(x[-1] + 5 * step), 1000.0 if x[-1] <= 1000 else float(x[-1] + 0.25 * x[-1]))
    future_cycles = np.linspace(float(x[0]), future_end, num=120)
    predicted = np.clip(_semi_empirical_model(future_cycles, *params) * 100.0, 0, 120)

    default_targets = [100.0, 500.0, 1000.0]
    key_cycles = sorted({float(x[-1]), float(x[-1] + 2 * step), float(future_end), *default_targets})
    key_cycles = [cycle for cycle in key_cycles if cycle >= float(x[0]) and cycle <= future_end]
    key_predictions = [
        {"cycle": round(cycle, 2), "soh": round(float(np.clip(_semi_empirical_model(np.array([cycle]), *params)[0] * 100.0, 0, 120)), 4)}
        for cycle in key_cycles
    ]
    eol_cycle = None
    below_eol = future_cycles[predicted <= 80]
    if below_eol.size:
        eol_cycle = round(float(below_eol[0]), 2)

    return {
        "file_name": filename,
        "method": "semi_empirical_smoothed" if fitted_with_semiphysical_model else "linear_degradation_fallback",
        "model_note": (
            "Task 1 semi-empirical SOH model with Hampel filtering and Savitzky-Golay smoothing; "
            "long-horizon extrapolation remains an engineering estimate."
        ),
        "metrics": {
            "mae": round(mae, 4),
            "rmse": round(rmse, 4),
            "r2": round(r2, 4) if r2 is not None else None,
            "eol_cycle_at_80_soh": eol_cycle,
            "hampel_outliers": int(np.sum(outlier_mask)),
            "smoothing_window": smoothing_window,
        },
        "model_parameters": {
            "s0": round(float(params[0]), 8),
            "a": round(float(params[1]), 8),
            "tau": round(float(params[2]), 8),
            "b": round(float(params[3]), 10),
            "c": round(float(params[4]), 10),
        },
        "observed_points": [
            {"cycle": round(float(cycle), 2), "soh": round(float(soh), 4)}
            for cycle, soh in zip(x, y_percent)
        ],
        "smoothed_points": [
            {"cycle": round(float(cycle), 2), "soh": round(float(soh * 100.0), 4)}
            for cycle, soh in zip(x, smoothed_ratio)
        ],
        "predicted_points": [
            {"cycle": round(float(cycle), 2), "soh": round(float(soh), 4)}
            for cycle, soh in zip(future_cycles, predicted)
        ],
        "key_predictions": key_predictions,
    }
