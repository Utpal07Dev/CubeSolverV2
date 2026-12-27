"""Classify individual pixels and combine weighted votes for a sticker."""

from __future__ import annotations

from typing import Dict, Tuple

import cv2
import numpy as np


def classify_pixel(h: float, s: float, v: float, b: float, g: float, r: float) -> str:
    """Classify a single pixel. OpenCV hue is 0..179."""
    if v < 55:
        return "white"
    if s < 55 and v < 110:
        return "white"
    if s < 45 and v >= 110:
        return "white"

    if h <= 8 or h >= 172:
        return "red"
    if 9 <= h <= 19:
        return "orange"
    if 20 <= h <= 48:
        if (g - r) > 22 or h >= 42:
            return "green"
        return "yellow"
    if 49 <= h <= 92:
        return "green"
    if 93 <= h <= 140:
        return "blue"
    return "red"


def rim_color(bgr: np.ndarray, box: Tuple[int, int, int, int]) -> str:
    """Sample the plastic rim (outer annulus) of one facelet and vote."""
    x, y, w, h = box
    patch = bgr[y : y + h, x : x + w]
    if patch.size == 0:
        return "white"

    patch = cv2.GaussianBlur(patch, (3, 3), 0)
    hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)
    ph, pw = patch.shape[:2]

    yy, xx = np.mgrid[0:ph, 0:pw]
    cy, cx = (ph - 1) / 2.0, (pw - 1) / 2.0
    nx = np.abs(xx - cx) / max(cx, 1e-6)
    ny = np.abs(yy - cy) / max(cy, 1e-6)
    cheb = np.maximum(nx, ny)
    mask = (cheb >= 0.55) & (cheb <= 0.93)
    if not mask.any():
        mask = np.ones((ph, pw), dtype=bool)

    votes: Dict[str, float] = {}
    hs = hsv[..., 0][mask].astype(np.float32)
    ss = hsv[..., 1][mask].astype(np.float32)
    vs = hsv[..., 2][mask].astype(np.float32)
    bs = patch[..., 0][mask].astype(np.float32)
    gs = patch[..., 1][mask].astype(np.float32)
    rs = patch[..., 2][mask].astype(np.float32)

    for i in range(hs.shape[0]):
        name = classify_pixel(hs[i], ss[i], vs[i], bs[i], gs[i], rs[i])
        weight = 0.35 if vs[i] < 55 else 1.0
        votes[name] = votes.get(name, 0.0) + weight

    if not votes:
        return "white"
    return max(votes.items(), key=lambda kv: kv[1])[0]
