"""Map detected colors to the solver's center-relative facelet string."""

from __future__ import annotations

from typing import Dict, List

from backend.config import FACE_ORDER


def build_facelets(faces: Dict[str, List[str]]) -> str:
    centers = {face: faces[face][4] for face in FACE_ORDER}
    if len(set(centers.values())) != 6:
        raise ValueError(f"Centers are not 6 unique colours: {centers}. Fix center facelets manually.")
    color_to_face = {color: face for face, color in centers.items()}
    out = []
    for face in FACE_ORDER:
        for color in faces[face]:
            if color not in color_to_face:
                raise ValueError(f"Unknown colour: {color}")
            out.append(color_to_face[color])
    s = "".join(out)
    for face in FACE_ORDER:
        if s.count(face) != 9:
            raise ValueError(f"Face {face} appears {s.count(face)} times (must be 9). Adjust colors.")
    return s
