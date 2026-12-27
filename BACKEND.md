# CubeSolver backend

Run from the repository root with an activated Python virtual environment. The entry point remains `main:app`.

```sh
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
```

Open [the app](http://127.0.0.1:8000/) or [interactive API docs](http://127.0.0.1:8000/docs). See [local setup](./PROJECT_GUIDE.md#s15) for Windows solver build notes.

## Where to change behavior

| File | Responsibility |
| --- | --- |
| [main.py](./main.py) | Create the app, register CORS, mount static assets, serve the homepage and include the API router |
| [config.py](./backend/config.py) | Define URFDLB order, working width and preview colors |
| [routes.py](./backend/api/routes.py) | Read HTTP inputs, translate errors and preserve response formats |
| [pipeline.py](./backend/vision/pipeline.py) | Decode, resize, coordinate detection and optionally annotate a face |
| [detection.py](./backend/vision/detection.py) | Filter contours, remove duplicates, estimate missing geometry and order the grid |
| [colors.py](./backend/vision/colors.py) | Classify pixels and vote over the square rim of each sticker |
| [validation.py](./backend/cube/validation.py) | Map six scanned faces to letters using center colors and check totals |
| [solver.py](./backend/cube/solver.py) | Load Kociemba, solve a string and format the move list |

The vision and cube packages have no FastAPI imports. They accept bytes, arrays, dictionaries and strings. Keep HTTP status codes in the router. The application runs in one process per worker. No new runtime service, environment variable or database is required.

## Request paths

```mermaid
flowchart LR
    Scan["POST /api/scan-face"] --> Upload[read_upload]
    Batch["POST /api/solve"] -->|six files| Upload
    Upload --> Vision[read_face]
    Vision -->|one face| Preview[Colors, boxes and annotated image]
    Vision -->|six faces| Encode[build_facelets]
    Encode --> Solver[solve_cube]
    JSON["POST /api/solve-facelets"] --> Normalize[Strip, uppercase and check length]
    Normalize --> Solver
    Solver --> Moves[Solution and moves]
```

The [browser](./FRONTEND.md) reviews one face at a time and encodes its own 54 letters. The six-file route is for clients that want the server to do both jobs. Both solve routes use the same solver adapter. See [request and response examples](./PROJECT_GUIDE.md#s10).

| Condition | HTTP behavior |
| --- | --- |
| OpenCV returns no decoded image | 400 |
| Facelet string has the wrong length | 400 |
| Batch center or color total fails, or Kociemba rejects the state | 422 |
| Kociemba unavailable | Health reports `solver: false`. Batch returns 200 with detections and an error. JSON solve returns 500 |

The unavailable-solver difference preserves compatibility. Correct counts alone cannot establish that a cube is physically reachable. The JSON endpoint delegates deeper validation to Kociemba. Scanning and solving still perform synchronous CPU work inside the async handlers.

## Tests

```sh
python -m pip install -r requirements-dev.txt
python -B -m unittest discover -s tests -v
python -m pip check
```

[The suite](./tests/test_backend.py) uses Python's unittest and FastAPI's in-process TestClient. The tested Starlette version uses httpx2, declared only in [development requirements](./requirements-dev.txt). No running server or camera is needed. Successful solve tests need Kociemba installed.

Uniform PNGs exercise the fallback grid. Nine green squares exercise contour detection and row ordering. The remaining checks cover static files, health, bad requests, a one-turn solution, batch encoding and missing-solver behavior. Synthetic images do not measure recognition accuracy on real cubes.

## Deployment

Include `backend/`, `main.py`, `requirements.txt`, `index.html` and `static/`. Keep server code outside the public static directory. Existing Python scripts importing helpers from main must use their new module paths. The HTTP paths and start command are unchanged.
