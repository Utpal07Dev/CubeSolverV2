"""Regression checks against the public HTTP interface."""

import unittest
from operator import itemgetter
from unittest.mock import patch

import cv2
import numpy as np
from fastapi.testclient import TestClient

from main import app

SCRAMBLE = "UUUUUUUUUFFFRRRRRRLLLFFFFFFDDDDDDDDDBBBLLLLLLRRRBBBBBB"
SOLVED = "".join(face * 9 for face in "URFDLB")
FIELDS = ("up", "right", "front", "down", "left", "back")
BGR = (
    (255, 255, 255), (0, 0, 255), (0, 255, 0),
    (0, 255, 255), (0, 128, 255), (255, 0, 0),
)


def solid_face(color):
    """Encode a uniform image so the detector must estimate its grid."""
    image = np.full((90, 90, 3), color, dtype=np.uint8)
    return ("face.png", cv2.imencode(".png", image)[1].tobytes(), "image/png")


class BackendTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_home_and_health(self):
        for url in ("/", "/static/app.js", "/static/styles.css"):
            self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get("/static/main.py").status_code, 404)
        self.assertEqual(self.client.get("/api/health").json(), {"status": "ok", "solver": True})

    def test_scan(self):
        response = self.client.post("/api/scan-face", files={"file": solid_face(BGR[1])})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["method"], "grid-fallback")
        self.assertEqual(data["colors"], ["red"] * 9)
        self.assertEqual(len(data["boxes"]), 9)
        self.assertTrue(data["annotated_image"].startswith("data:image/jpeg;base64,"))

    def test_bad_inputs(self):
        self.assertEqual(self.client.post("/api/solve").status_code, 422)
        bad = self.client.post("/api/scan-face", files={"file": ("bad.jpg", b"invalid")})
        self.assertEqual(bad.status_code, 400)
        url = "/api/solve-facelets"
        self.assertEqual(self.client.post(url, json={"facelets": "U"}).status_code, 400)
        self.assertEqual(self.client.post(url, json={"facelets": "U" * 54}).status_code, 422)
        duplicates = {field: solid_face(BGR[0]) for field in FIELDS}
        self.assertEqual(self.client.post("/api/solve", files=duplicates).status_code, 422)

    def test_one_turn(self):
        payload = {"facelets": " " + SCRAMBLE.lower() + " "}
        result = self.client.post("/api/solve-facelets", json=payload)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json(), {
            "facelets": SCRAMBLE, "solution": "U", "moves": ["U"], "moveCount": 1,
        })

    def test_batch(self):
        files = {key: solid_face(color) for key, color in zip(FIELDS, BGR)}
        result = self.client.post("/api/solve", files=files)
        self.assertEqual(result.status_code, 200)
        data = result.json()
        self.assertEqual(data["facelets"], SOLVED)
        self.assertEqual(data["moves"], data["solution"].split())
        self.assertEqual(data["moveCount"], len(data["moves"]))
        self.assertEqual(data["detection"], dict.fromkeys("URFDLB", "grid-fallback"))

    def test_missing_solver(self):
        files = {key: solid_face(color) for key, color in zip(FIELDS, BGR)}
        with patch("backend.cube.solver.kociemba", None):
            self.assertFalse(self.client.get("/api/health").json()["solver"])
            result = self.client.post("/api/solve", files=files)
            self.assertEqual(result.status_code, 200)
            self.assertIsNone(result.json()["solution"])
            self.assertEqual(result.json()["error"], "kociemba not installed")
            payload = {"facelets": SCRAMBLE}
            self.assertEqual(self.client.post("/api/solve-facelets", json=payload).status_code, 500)

    def test_contour_grid(self):
        image = np.zeros((180, 180, 3), dtype=np.uint8)
        for y in (8, 68, 128):
            for x in (8, 68, 128):
                cv2.rectangle(image, (x, y), (x + 43, y + 43), BGR[2], -1)
        png = cv2.imencode(".png", image)[1].tobytes()
        result = self.client.post("/api/scan-face", files={"file": ("grid.png", png)})
        self.assertEqual(result.status_code, 200)
        data = result.json()
        self.assertEqual(data["method"], "contours")
        self.assertEqual(data["colors"], ["green"] * 9)
        self.assertEqual(data["boxes"], sorted(data["boxes"], key=itemgetter(1, 0)))
