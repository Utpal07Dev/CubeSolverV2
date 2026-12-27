"""HTTP contracts for the single-image, batch and facelet workflows."""

from __future__ import annotations

from typing import Dict, List

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from backend.cube import solver
from backend.cube.validation import build_facelets
from backend.vision.pipeline import read_face

router = APIRouter(prefix="/api")


async def read_upload(upload: UploadFile, preview: bool = False) -> Dict:
    content = await upload.read()
    try:
        return read_face(content, include_debug_img=preview)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/health")
def health():
    return {"status": "ok", "solver": solver.kociemba is not None}


@router.post("/scan-face")
async def scan_face(file: UploadFile = File(...)):
    """Single-face detection endpoint for interactive live scanning."""
    return await read_upload(file, preview=True)


@router.post("/solve")
async def solve(
    up: UploadFile = File(...),
    right: UploadFile = File(...),
    front: UploadFile = File(...),
    down: UploadFile = File(...),
    left: UploadFile = File(...),
    back: UploadFile = File(...),
):
    uploads = {
        "U": up,
        "R": right,
        "F": front,
        "D": down,
        "L": left,
        "B": back,
    }
    faces: Dict[str, List[str]] = {}
    debug: Dict[str, str] = {}
    for key, upload in uploads.items():
        result = await read_upload(upload)
        faces[key] = result["colors"]
        debug[key] = result["method"]

    try:
        facelets = build_facelets(faces)
        answer = solver.solve_cube(facelets)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if answer is None:
        return JSONResponse(
            {
                "faces": faces,
                "facelets": facelets,
                "detection": debug,
                "solution": None,
                "error": "kociemba not installed",
            },
            status_code=200,
        )
    return {"faces": faces, "detection": debug, **answer}


@router.post("/solve-facelets")
async def solve_facelets(payload: Dict[str, str]):
    facelets = (payload.get("facelets") or "").strip().upper()
    if len(facelets) != 54:
        raise HTTPException(status_code=400, detail="facelets must be 54 characters")
    try:
        answer = solver.solve_cube(facelets)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if answer is None:
        raise HTTPException(status_code=500, detail="kociemba library not installed on server")
    return answer
