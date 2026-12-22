"""
DICOM & Image utilities for Lead Apron Equivalence Checker
"""
import numpy as np
import pydicom
import cv2
from pathlib import Path
import io
import json
import streamlit as st


def load_dicom(uploaded_file) -> dict:
    """Load a DICOM file and return pixel array + metadata."""
    try:
        dicom_bytes = uploaded_file.read()
        ds = pydicom.dcmread(io.BytesIO(dicom_bytes))

        pixel_array = ds.pixel_array.astype(np.float64)

        # Apply rescale slope/intercept if present (Hounsfield units for CT)
        slope     = float(getattr(ds, "RescaleSlope",     1))
        intercept = float(getattr(ds, "RescaleIntercept", 0))
        pixel_array = pixel_array * slope + intercept

        # Collect metadata
        meta = {
            "modality":       getattr(ds, "Modality",          "Unknown"),
            "kVp":            getattr(ds, "KVP",                None),
            "mAs":            getattr(ds, "ExposureInuAs",      None),
            "institution":    getattr(ds, "InstitutionName",    ""),
            "manufacturer":   getattr(ds, "Manufacturer",       ""),
            "model":          getattr(ds, "ManufacturerModelName", ""),
            "study_date":     getattr(ds, "StudyDate",          ""),
            "pixel_spacing":  getattr(ds, "PixelSpacing",       [1, 1]),
            "rows":           int(ds.Rows),
            "cols":           int(ds.Columns),
            "bits_allocated": int(getattr(ds, "BitsAllocated", 16)),
            "window_center":  getattr(ds, "WindowCenter",       None),
            "window_width":   getattr(ds, "WindowWidth",        None),
        }
        # Normalize mAs
        if meta["mAs"] is None:
            meta["mAs"] = getattr(ds, "Exposure", None)

        return {"pixels": pixel_array, "meta": meta, "ds": ds}

    except Exception as e:
        raise ValueError(f"ไม่สามารถอ่านไฟล์ DICOM ได้: {e}")


def normalize_for_display(pixel_array: np.ndarray,
                           window_center=None,
                           window_width=None) -> np.ndarray:
    """Convert pixel array to 8-bit display image (windowing support)."""
    arr = pixel_array.copy().astype(np.float64)

    if window_center is not None and window_width is not None:
        wc = float(window_center) if not hasattr(window_center, '__iter__') \
             else float(list(window_center)[0])
        ww = float(window_width)  if not hasattr(window_width,  '__iter__') \
             else float(list(window_width)[0])
        low  = wc - ww / 2
        high = wc + ww / 2
        arr = np.clip(arr, low, high)
        arr = (arr - low) / (high - low) * 255
    else:
        p_low, p_high = np.percentile(arr, [1, 99])
        arr = np.clip(arr, p_low, p_high)
        arr = (arr - p_low) / max(p_high - p_low, 1e-6) * 255

    return arr.astype(np.uint8)


def extract_roi(pixel_array: np.ndarray, roi: dict) -> np.ndarray:
    """
    Extract ROI from pixel array.
    roi = {"x": int, "y": int, "width": int, "height": int}
    """
    x, y = int(roi["x"]), int(roi["y"])
    w, h = int(roi["width"]), int(roi["height"])
    h_img, w_img = pixel_array.shape[:2]

    x = max(0, min(x, w_img - 1))
    y = max(0, min(y, h_img - 1))
    w = max(1, min(w, w_img - x))
    h = max(1, min(h, h_img - y))

    return pixel_array[y:y+h, x:x+w]


def compute_roi_stats(roi_pixels: np.ndarray) -> dict:
    """Compute statistical metrics for a ROI."""
    flat = roi_pixels.flatten()
    mean  = float(np.mean(flat))
    std   = float(np.std(flat))
    cv    = (std / abs(mean) * 100) if mean != 0 else 0.0
    return {
        "mean":   mean,
        "std":    std,
        "cv_pct": cv,
        "min":    float(np.min(flat)),
        "max":    float(np.max(flat)),
        "median": float(np.median(flat)),
        "count":  int(flat.size),
    }


def compute_histogram(roi_pixels: np.ndarray, bins: int = 64) -> tuple:
    """Return histogram (counts, bin_edges) for a ROI."""
    flat = roi_pixels.flatten()
    counts, edges = np.histogram(flat, bins=bins)
    return counts.tolist(), edges.tolist()


def histogram_correlation(hist1: list, hist2: list) -> float:
    """Compute Bhattacharyya-style histogram correlation (0..1, 1 = identical)."""
    h1 = np.array(hist1, dtype=np.float64)
    h2 = np.array(hist2, dtype=np.float64)

    # Resize to same length if needed
    target = max(len(h1), len(h2))
    if len(h1) != target:
        h1 = np.interp(np.linspace(0, 1, target), np.linspace(0, 1, len(h1)), h1)
    if len(h2) != target:
        h2 = np.interp(np.linspace(0, 1, target), np.linspace(0, 1, len(h2)), h2)

    # Normalize
    s1, s2 = h1.sum(), h2.sum()
    if s1 > 0: h1 /= s1
    if s2 > 0: h2 /= s2

    corr = float(np.sum(np.sqrt(h1 * h2)))
    return min(max(corr, 0.0), 1.0)


def generate_heatmap(roi_pixels: np.ndarray,
                     block_size: int = 16) -> np.ndarray:
    """
    Divide ROI into blocks and compute local mean.
    Returns 2D array of local means (normalized 0-1 relative to ROI mean).
    """
    h, w  = roi_pixels.shape[:2]
    rows  = max(1, h // block_size)
    cols  = max(1, w // block_size)
    hmap  = np.zeros((rows, cols), dtype=np.float64)
    roi_mean = np.mean(roi_pixels)

    for r in range(rows):
        for c in range(cols):
            y1, y2 = r * block_size, min((r+1) * block_size, h)
            x1, x2 = c * block_size, min((c+1) * block_size, w)
            block_mean = np.mean(roi_pixels[y1:y2, x1:x2])
            hmap[r, c] = block_mean / roi_mean if roi_mean != 0 else 1.0

    return hmap


def match_lead_equivalence(sample_mean: float,
                            sample_std: float,
                            reference_db: list,
                            modality_filter: str = None) -> dict:
    """
    Find best matching lead thickness from reference database.
    reference_db: list of {thickness_mmPb, mean, std, modality, histogram, ...}
    Returns: {matched_thickness, confidence, nearest_refs}
    """
    if not reference_db:
        return {"error": "ไม่มีข้อมูล Reference DB"}

    # Filter by modality
    refs = reference_db
    if modality_filter:
        filtered = [r for r in refs if r.get("modality") == modality_filter]
        if filtered:
            refs = filtered

    # Sort by thickness
    refs = sorted(refs, key=lambda r: r["thickness_mmPb"])

    # Compute distance: weighted by mean difference + std difference
    best_match = None
    best_dist  = float("inf")
    candidates = []

    for ref in refs:
        ref_mean = ref["mean"]
        ref_std  = ref.get("std", 1)
        dist     = abs(sample_mean - ref_mean)
        candidates.append({**ref, "distance": dist})
        if dist < best_dist:
            best_dist  = dist
            best_match = ref

    # Interpolate between two nearest
    candidates_sorted = sorted(candidates, key=lambda x: x["distance"])
    top2 = candidates_sorted[:2]

    interpolated_thickness = None
    if len(top2) == 2 and top2[0]["distance"] + top2[1]["distance"] > 0:
        w0 = top2[1]["distance"]
        w1 = top2[0]["distance"]
        total = w0 + w1
        interp = (top2[0]["thickness_mmPb"] * w0 + top2[1]["thickness_mmPb"] * w1) / total
        interpolated_thickness = round(interp, 3)

    # Confidence: based on how close the match is relative to the range
    mean_range = max(refs, key=lambda r: r["mean"])["mean"] - \
                 min(refs, key=lambda r: r["mean"])["mean"]
    confidence = max(0.0, 1.0 - best_dist / max(mean_range, 1.0))

    return {
        "matched_thickness": best_match["thickness_mmPb"],
        "interpolated_thickness": interpolated_thickness or best_match["thickness_mmPb"],
        "confidence": confidence,
        "best_match_mean": best_match["mean"],
        "sample_mean": sample_mean,
        "nearest_refs": top2,
    }


def assess_uniformity(cv_pct: float, heatmap: np.ndarray) -> dict:
    """
    Assess uniformity of the apron.
    Returns status: PASS / WARNING / FAIL
    """
    hmap_cv = float(np.std(heatmap) / np.mean(heatmap) * 100) if np.mean(heatmap) > 0 else 0.0
    hmap_min = float(np.min(heatmap))

    if cv_pct < 5 and hmap_cv < 10 and hmap_min > 0.85:
        status = "PASS"
        msg    = "วัสดุมีความสม่ำเสมอดี"
    elif cv_pct < 10 and hmap_cv < 20 and hmap_min > 0.70:
        status = "WARNING"
        msg    = "พบความไม่สม่ำเสมอเล็กน้อย ควรตรวจสอบบริเวณที่มีสีต่างจากพื้นที่โดยรวบ"
    else:
        status = "FAIL"
        msg    = "พบความไม่สม่ำเสมออย่างมีนัยสำคัญ — อาจมีรอยแตกหรือช่องว่างในวัสดุ"

    return {
        "status":    status,
        "message":   msg,
        "cv_pct":    cv_pct,
        "hmap_cv":   hmap_cv,
        "hmap_min":  hmap_min,
        "thin_zones": int(np.sum(heatmap < 0.80)),
    }
