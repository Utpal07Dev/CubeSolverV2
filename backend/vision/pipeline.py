"""Decode one face, classify its stickers and optionally draw the preview."""

from __future__ import annotations

import base64
from typing import Dict, List, Tuple

import cv2
import numpy as np

from backend.config import COLOR_BGR, WORK_WIDTH
from backend.vision.colors import rim_color
from backend.vision.detection import (
    _candidate_boxes,
    _dedupe,
    _grid_fallback,
    _pick_nine,
    normalize_to_pitch,
    sort_3x3,
)


def annotate_detection(bgr: np.ndarray, boxes: List[Tuple[int, int, int, int]], colors: List[str]) -> str:
    """Produce a base64 JPEG overlaying sampled boxes and classified colors."""
    annotated = bgr.copy()
    for i, (box, color) in enumerate(zip(boxes, colors)):
        x, y, w, h = box
        bgr_col = COLOR_BGR.get(color, (0, 255, 0))
        cv2.rectangle(annotated, (x, y), (x + w, y + h), bgr_col, 2)
        cv2.putText(
            annotated,
            f"{i+1}:{color[0].upper()}",
            (x + 4, y + 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 0, 0),
            3,
            cv2.LINE_AA,
        )
        cv2.putText(
            annotated,
            f"{i+1}:{color[0].upper()}",
            (x + 4, y + 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )
    _, buffer = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return "data:image/jpeg;base64," + base64.b64encode(buffer).decode("utf-8")


def read_face(data: bytes, include_debug_img: bool = False) -> Dict:
    arr = np.frombuffer(data, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Could not decode image")

    if img.shape[1] > WORK_WIDTH:
        scale = WORK_WIDTH / float(img.shape[1])
        img = cv2.resize(img, (WORK_WIDTH, int(img.shape[0] * scale)))

    boxes = _dedupe(_candidate_boxes(img))
    boxes = _pick_nine(boxes)
    method = "contours"
    if len(boxes) != 9:
        boxes = _grid_fallback(img, boxes)
        method = "grid-fallback"

    ordered = normalize_to_pitch(img, sort_3x3(boxes))
    colors = [rim_color(img, b) for b in ordered]

    res = {"colors": colors, "method": method, "boxes": ordered}
    if include_debug_img:
        res["annotated_image"] = annotate_detection(img, ordered, colors)
    return res
