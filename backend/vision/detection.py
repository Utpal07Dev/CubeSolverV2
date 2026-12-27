"""Find candidate stickers and arrange their sampling boxes in a 3×3 grid."""

from __future__ import annotations

from typing import List, Tuple

import cv2
import numpy as np


def _candidate_boxes(bgr: np.ndarray) -> List[Tuple[int, int, int, int]]:
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.bilateralFilter(gray, 9, 75, 75)

    edges = cv2.Canny(gray, 30, 90)
    thr = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 21, 6
    )
    combined = cv2.bitwise_or(edges, thr)
    combined = cv2.dilate(combined, np.ones((3, 3), np.uint8), iterations=2)
    combined = cv2.morphologyEx(combined, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))

    contours, _ = cv2.findContours(combined, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

    img_area = float(bgr.shape[0] * bgr.shape[1])
    boxes: List[Tuple[int, int, int, int]] = []
    for c in contours:
        area = cv2.contourArea(c)
        if area < img_area * 0.004 or area > img_area * 0.20:
            continue
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.06 * peri, True)
        if len(approx) < 4 or len(approx) > 6:
            continue
        x, y, w, h = cv2.boundingRect(approx)
        if w == 0 or h == 0:
            continue
        aspect = w / float(h)
        if aspect < 0.65 or aspect > 1.55:
            continue
        if area / float(w * h) < 0.55:
            continue
        boxes.append((x, y, w, h))
    return boxes


def _dedupe(boxes: List[Tuple[int, int, int, int]]) -> List[Tuple[int, int, int, int]]:
    boxes = sorted(boxes, key=lambda b: b[2] * b[3], reverse=True)
    kept: List[Tuple[int, int, int, int]] = []
    for b in boxes:
        bx, by, bw, bh = b
        bcx, bcy = bx + bw / 2, by + bh / 2
        dup = False
        for k in kept:
            kx, ky, kw, kh = k
            kcx, kcy = kx + kw / 2, ky + kh / 2
            if abs(bcx - kcx) < max(bw, kw) * 0.5 and abs(bcy - kcy) < max(bh, kh) * 0.5:
                dup = True
                break
        if not dup:
            kept.append(b)
    return kept


def _pick_nine(boxes: List[Tuple[int, int, int, int]]) -> List[Tuple[int, int, int, int]]:
    if len(boxes) <= 9:
        return boxes
    areas = np.array([b[2] * b[3] for b in boxes], dtype=np.float32)
    median = float(np.median(areas))
    ranked = sorted(boxes, key=lambda b: abs(b[2] * b[3] - median))
    return ranked[:9]


def _grid_fallback(bgr: np.ndarray, boxes: List[Tuple[int, int, int, int]]):
    h, w = bgr.shape[:2]
    if boxes:
        x0 = min(b[0] for b in boxes)
        y0 = min(b[1] for b in boxes)
        x1 = max(b[0] + b[2] for b in boxes)
        y1 = max(b[1] + b[3] for b in boxes)
    else:
        m = int(min(w, h) * 0.08)
        x0, y0, x1, y1 = m, m, w - m, h - m
    cw, ch = (x1 - x0) / 3.0, (y1 - y0) / 3.0
    out = []
    for r in range(3):
        for c in range(3):
            out.append(
                (
                    int(x0 + c * cw + cw * 0.06),
                    int(y0 + r * ch + ch * 0.06),
                    int(cw * 0.88),
                    int(ch * 0.88),
                )
            )
    return out


def sort_3x3(boxes: List[Tuple[int, int, int, int]]):
    by_y = sorted(boxes, key=lambda b: b[1] + b[3] / 2)
    rows = [by_y[0:3], by_y[3:6], by_y[6:9]]
    ordered = []
    for row in rows:
        ordered.extend(sorted(row, key=lambda b: b[0] + b[2] / 2))
    return ordered


def normalize_to_pitch(bgr: np.ndarray, ordered: List[Tuple[int, int, int, int]]):
    h_img, w_img = bgr.shape[:2]
    cxs = [b[0] + b[2] / 2 for b in ordered]
    cys = [b[1] + b[3] / 2 for b in ordered]
    dx = [abs(cxs[r * 3 + c + 1] - cxs[r * 3 + c]) for r in range(3) for c in range(2)]
    dy = [abs(cys[(r + 1) * 3 + c] - cys[r * 3 + c]) for r in range(2) for c in range(3)]
    pitch_x = float(np.median(dx)) if dx else 0.0
    pitch_y = float(np.median(dy)) if dy else 0.0

    out = []
    for i, (x, y, w, h) in enumerate(ordered):
        want_w = max(w, int(round(pitch_x * 0.96)))
        want_h = max(h, int(round(pitch_y * 0.96)))
        nx = int(max(0, min(cxs[i] - want_w / 2, w_img - 2)))
        ny = int(max(0, min(cys[i] - want_h / 2, h_img - 2)))
        nw = max(2, min(want_w, w_img - nx))
        nh = max(2, min(want_h, h_img - ny))
        out.append((nx, ny, nw, nh))
    return out
