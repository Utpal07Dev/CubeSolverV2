# CubeSolverV2 · Project guide

A browser, a Python process and a 54-letter interface. Start with [the worked cube](#s12) to understand the contract, or [run locally](#s15) to experiment. This guide describes the checked-out files. Recommendations and test plans are labeled separately.

<a id="s1"></a>

[Contents](#s2)

## 1. Overview

Photograph each face of a 3×3 cube, correct the colored squares on screen and follow a list of turns. The hard part is converting noisy images into an exact physical state. One incorrect sticker can invalidate the entire answer.

**Shortest path** — Paint the selected face → map colors through the centers → send 54 letters → receive moves → step through them. A camera is optional. The application gives instructions and has no sensor confirming that a turn happened.

You need basic arrays, dictionaries, loops and coordinates. Think of a browser event as a delayed function call, HTTP as a message between processes and an image as a rectangular array. [Learning sequence](#s20).

<a id="s2"></a>

## 2. Contents

1. [Overview](#s1)
2. [Contents](#s2)
3. [Architecture](#s3)
4. [Technology and dependencies](#s4)
5. [Repository map](#s5)
6. [File walkthrough](#s6)
7. [Function index and reference](#s7)
8. [Source navigation](#s8)
9. [Frontend](#s9)
10. [HTTP and API reference](#s10)
11. [Computer vision and mathematics](#s11)
12. [Cube representation and search](#s12)
13. [End-to-end trace](#s13)
14. [Data model](#s14)
15. [Local development](#s15)
16. [Engineering review](#s16)
17. [Testing and debugging](#s17)
18. [Future architecture](#s18)
19. [Interview preparation](#s19)
20. [Learning roadmap and glossary](#s20)

**Files** · [BACKEND.md](./BACKEND.md) · [main.py](./main.py) · [index.html](./index.html) · [styles.css](./static/styles.css) · [app.js](./static/app.js) · [requirements.txt](./requirements.txt) · [README.md](./README.md) · [AGENTS.md](./AGENTS.md) · [.gitignore](./.gitignore) · [PROJECT_GUIDE.md](./PROJECT_GUIDE.md) · [FRONTEND.md](./FRONTEND.md) · [UPGRADE_PATH.md](./UPGRADE_PATH.md)

**Routes** · [Home](#home) · [Health](#health) · [Scan](#scan) · [Six photos](#photos) · [Facelet JSON](#letters) · [Generated docs](#generated)

**Algorithms** · [Detection](#detect) · [Grid recovery](#grid) · [Ring vote](#ring) · [Center mapping](#mapping) · [Two-phase search](#search)

**Python** · [read_upload](#fn-read_upload) · [solve_cube](#fn-solve_cube) · [classify_pixel](#fn-classify_pixel) · [rim_color](#fn-rim_color) · [voteKey](#fn-votekey) · [_candidate_boxes](#fn-_candidate_boxes) · [_dedupe](#fn-_dedupe) · [areaKey](#fn-areakey) · [_pick_nine](#fn-_pick_nine) · [distanceKey](#fn-distancekey) · [_grid_fallback](#fn-_grid_fallback) · [sort_3x3](#fn-sort_3x3) · [rowKey](#fn-rowkey) · [columnKey](#fn-columnkey) · [normalize_to_pitch](#fn-normalize_to_pitch) · [annotate_detection](#fn-annotate_detection) · [read_face](#fn-read_face) · [build_facelets](#fn-build_facelets) · [health](#fn-health) · [scan_face](#fn-scan_face) · [solve](#fn-solve) · [solve_facelets](#fn-solve_facelets) · [index](#fn-index)

**JavaScript** · [turn](#fn-turn) · [nonzero](#fn-nonzero) · [button](#fn-button) · [orient](#fn-orient) · [draw](#fn-draw) · [render](#fn-render) · [pause](#fn-pause) · [stopCamera](#fn-stopcamera) · [navigate](#fn-navigate) · [commit](#fn-commit) · [sendFaceScan](#fn-sendfacescan) · [snapshot](#fn-snapshot) · [buildFaceletString](#fn-buildfaceletstring) · [requestSolve](#fn-requestsolve) · [animateTurn](#fn-animateturn) · [advance](#fn-advance) · [handle](#fn-handle) · [orbit](#fn-orbit) · [showHealth](#fn-showhealth)

[Back to Contents](#s2)

<a id="s3"></a>

## 3. Architecture

### System boundary

```mermaid
flowchart LR
  User --> Browser
  Camera --> Browser
  File --> Browser
  Browser <-->|HTTP| Uvicorn
  Uvicorn <-->|ASGI| FastAPI
  FastAPI --> HTML[index.html]
  FastAPI --> Assets["/static"]
  HTML -. requests .-> Assets
  Assets --> CSS[styles.css]
  Assets --> JS[app.js]
  FastAPI --> Routes[API router]
  Routes --> Vision[Vision pipeline] --> CV[OpenCV and NumPy]
  Routes --> Validation[Facelet validation]
  Routes --> Solver[Solver adapter] --> K[Kociemba]
```

One deployable application serves its own page and API. This keeps relative URLs simple. UI code and Python exchange JSON and multipart forms with no shared types, so a renamed field can break them independently. The page owns editable state. Requests carry everything the server needs. There is no project database, user account or saved session.

### User workflow

```mermaid
flowchart TD
  Load --> Defaults[Solved defaults and sample preview]
  Defaults --> Edit
  Defaults --> Capture
  Capture --> Scan --> Review
  Review --> Capture
  Review --> Edit
  Edit --> Encode --> Solve --> Steps
  Solve -->|invalid| Edit
```

### Communication

```mermaid
flowchart LR
  Startup -->|GET /| HTML[index.html]
  HTML --> CSS[styles.css]
  HTML --> JS[app.js]
  JS -->|GET| Health
  Upload --> Scan
  Canvas --> Scan
  Scan -->|multipart file| Single[scan_face]
  Single -->|JSON| Preview -->|Confirm| Net
  Net -->|JSON on solve| Letters[solve_facelets]
  Other[Separate client] -->|six files| Batch[solve]
```

### Call graph

```mermaid
flowchart TD
  handle --> navigate --> render
  handle --> commit
  handle --> snapshot --> sendFaceScan
  handle --> sendFaceScan
  sendFaceScan -. HTTP .-> scan_face --> read_upload --> read_face
  sendFaceScan --> render
  handle --> requestSolve --> buildFaceletString
  requestSolve -. HTTP .-> solve_facelets --> solve_cube --> K[Kociemba]
  requestSolve --> turn
  requestSolve --> navigate
  handle --> advance --> animateTurn
  advance --> render --> draw
  solve --> read_upload
  solve --> build_facelets
  solve --> solve_cube
```

The graph follows major calls. The [catalog](#s7) includes event handlers, sort keys and deferred events. The vision stages form a pipeline. Each consumes the last stage's representation, which makes individual tests easy but lets an early bad crop propagate as a plausible color.

[Back to Contents](#s2)

<a id="s4"></a>

## 4. Technology and dependencies

Versions below are local observations from Python and pip. [requirements.txt](./requirements.txt) names six packages without version constraints. A fresh install can resolve differently. The app metadata version 1.0.0 is independent.

Technology | Category | Local version | Purpose and APIs | Used in | Why needed or removal impact | Alternative and cost
---|---|---|---|---|---|---
[Python](https://docs.python.org/3.11/) | runtime | 3.11.9 | interpreter and async functions | main.py | runs backend | another language requires porting
[FastAPI](https://fastapi.tiangolo.com/) | web | 0.168.5 | FastAPI, File, UploadFile, HTTPException, responses | routes | binds inputs and serializes output, import required | Flask needs different validation
[Uvicorn](https://www.uvicorn.org/) | server | 0.58.0 | loads main:app | start command | required for documented launch | Hypercorn changes server settings
[OpenCV](https://docs.opencv.org/4.x/) | vision | headless 5.1.0.95 | imdecode, Canny, findContours, cvtColor, imencode | read_face and helpers | cv2 import required even for JSON solve | desktop package adds GUI components
[NumPy](https://numpy.org/doc/stable/) | arrays | 2.4.6 | frombuffer, mgrid, median, masks | detector and vote | supplies OpenCV arrays | Python lists require conversion
[python-multipart](https://github.com/Kludex/python-multipart) | parsing | 0.0.37 | framework form parser | File routes | required to register upload handlers | raw bytes require protocol changes
[kociemba](https://github.com/muodov/kociemba) | solver | 1.2.1 | solve(string) | two solve routes | import failure disables solutions | own search needs tables and correctness tests
[HTML and CSS](https://developer.mozilla.org/en-US/docs/Web) | browser | browser supplied | controls, grid, styles | index.html and static/styles.css | visible interface | framework adds build complexity
[JavaScript](https://developer.mozilla.org/en-US/docs/Web/JavaScript) | browser | browser supplied | CSS 3D transforms, Web Animations, DOM, Set, Promise, fetch, FormData, MediaDevices, canvas | static/app.js | edits, capture and requests | server forms require page round trips

OpenCV link covers common 4.x concepts, not a claim about matching the installed build. The frontend uses native browser APIs. [Development requirements](./requirements-dev.txt) add httpx2 2.18.2 for Starlette 1.11.2 TestClient. Its installed dependencies include httpcore2 2.18.2 and truststore 0.10.5. The browser supplies the camera APIs. Uvicorn is the only explicit server dependency. No cloud SDK is required.

<details><summary>Indirect packages and tooling observed in .venv</summary>

- Framework and validation support includes Starlette 1.11.2, Pydantic 2.14.4, pydantic_core 2.50.5, annotated-types 0.7.0, annotated-doc 0.0.7, typing_extensions 4.16.0 and typing-inspection 0.4.5.
- Async, networking, CLI and instrumentation support includes anyio 4.16.0, idna 3.18, h11 0.16.0, click 8.5.1 and opentelemetry-api 1.46.2. Installation alone does not configure telemetry.
- Solver and native build support includes cffi 2.1.1, pycparser 3.12 and future 1.0.0. Local packaging tools include pip 24.0 and setuptools 65.5.0. GCC was used for this Windows build. Git, VS Code and Node for syntax checks are optional development tools.

</details>

[Back to Contents](#s2)

<a id="s5"></a>

## 5. Repository map

```text
CubeSolverV2/
├── main.py
├── backend/
│   ├── __init__.py
│   ├── config.py
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py
│   ├── cube/
│   │   ├── __init__.py
│   │   ├── solver.py
│   │   └── validation.py
│   └── vision/
│       ├── __init__.py
│       ├── colors.py
│       ├── detection.py
│       └── pipeline.py
├── tests/
│   └── test_backend.py
├── requirements-dev.txt
├── BACKEND.md
├── index.html
├── static/
│   ├── app.js
│   └── styles.css
├── requirements.txt
├── README.md
├── PROJECT_GUIDE.md
├── FRONTEND.md
├── UPGRADE_PATH.md
├── AGENTS.md
├── .gitignore
├── .venv/         local interpreter, packages and local build artifacts
├── __pycache__/   generated bytecode
└── .git/          local Git metadata
```

File | Consumes → produces | Consumer and timing
---|---|---
[main.py](./main.py) | app assembly → HTML, static mount and API registration | Uvicorn startup
[config.py](./backend/config.py) | constants → face order, resize limit and preview colors | vision and validation
[routes.py](./backend/api/routes.py) | uploads and JSON → HTTP responses | API router
[pipeline.py](./backend/vision/pipeline.py) | image bytes → sticker predictions and optional preview | upload helper
[detection.py](./backend/vision/detection.py) | BGR frame → ordered boxes | pipeline
[colors.py](./backend/vision/colors.py) | BGR patch → color vote | pipeline
[validation.py](./backend/cube/validation.py) | six faces → solver letters | batch route
[solver.py](./backend/cube/solver.py) | letters → moves or unavailable result | both solve routes
[test_backend.py](./tests/test_backend.py) | synthetic inputs → regression assertions | unittest
[requirements-dev.txt](./requirements-dev.txt) | runtime dependencies and HTTP test client | development installs
[BACKEND.md](./BACKEND.md) | module boundaries → contributor notes | backend work
[index.html](./index.html) | page structure → controls and asset references | browser parses on navigation
[styles.css](./static/styles.css) | theme and layout → responsive interface | browser stylesheet
[app.js](./static/app.js) | events and API results → cube state, rendering and requests | runs after HTML parsing
[requirements.txt](./requirements.txt) | package names → resolver inputs | pip before startup
[README.md](./README.md) | project description → introduction | human readers
[AGENTS.md](./AGENTS.md) | maintenance rules → verification obligations | coding sessions
[.gitignore](./.gitignore) | patterns → ignored untracked paths | Git
[PROJECT_GUIDE.md](./PROJECT_GUIDE.md) | current implementation → reference | contributors
[FRONTEND.md](./FRONTEND.md) | UI design and checks → contributor workflow | frontend work
[UPGRADE_PATH.md](./UPGRADE_PATH.md) | proposed upgrades → release checks | contributors

The repository includes a test suite and a configuration module. No Dockerfile, CI workflow or deployment manifest is present. One Python 3.10 cache file is already tracked. Ignore rules do not remove it.

[Back to Contents](#s2)

<a id="s6"></a>

## 6. File walkthrough

### [main.py](./main.py#L1-L21)

Uvicorn imports main:app. The module configures static assets and CORS, includes the [API router](./backend/api/routes.py) and serves the homepage. The package markers are empty. See [BACKEND.md](./BACKEND.md) for module boundaries and the test workflow. Deploy the backend directory alongside main.py, index.html and static/. The solver adapter catches import failure so scanning can still work.

In [config.py](./backend/config.py), FACE_ORDER defines the wire protocol, WORK_WIDTH caps resized width at 640 and COLOR_BGR chooses overlay ink. Changing overlay colors cannot calibrate detection. Review [all Python functions](#fn-classify_pixel) before altering box coordinates.

### [index.html](./index.html)

The [page head](./index.html#L3-L9) loads the stylesheet and defers the script until the browser has parsed the controls. The control IDs connect the markup to JavaScript.

### [static/styles.css](./static/styles.css)

The stylesheet groups theme variables, navigation, workspace layout, cube geometry, editing, playback and accessibility rules. The turning layer uses a transparent copy of the cube faces.

### [static/app.js](./static/app.js)

The script builds surface coordinates and an example scramble, registers delegated listeners, renders Scan and requests health. See [frontend development](./FRONTEND.md).

### [requirements.txt](./requirements.txt#L1-L6)

Each line is a runtime distribution name. Import names can differ, especially cv2. Installing both desktop and headless wheels risks sharing a namespace. Use the file as the installation source. See [local setup](#s15).

### [README.md](./README.md)

The README introduces the scan pipeline and verified move player, links the contributor guides and gives a local startup command. The Render link refers to the hosted demo. Local edits require separate deployment.

### [AGENTS.md](./AGENTS.md) and [.gitignore](./.gitignore)

The first keeps this guide synchronized with future diffs. The second excludes environments, caches, local settings including .env variants except .env.example, key files, logs and build products. Neither changes runtime behavior. Ignore patterns cannot protect material already tracked. This guide itself is static Markdown. Application functions live in main.py, backend/ and static/app.js.

[Back to Contents](#s2)

<a id="s7"></a>

## 7. Function index and reference

The two tables below cover application functions and regression tests. Python lambda labels are editorial. The test module groups regression methods in a unittest.TestCase subclass. A caller can register a later callback, initiate an HTTP request or supply a promise continuation. A rejection skips success handlers. Each entry's purpose describes the capability lost if removed. An unchanged direct caller would fail on a missing binding. Removing a registration instead leaves the corresponding interaction inactive.

Read each key line with the execution notes above it. Dependencies include the named bindings, APIs and linked calls. Errors without a local catch propagate to the enclosing handler, browser or framework. Examples are illustrative unless marked tested. Signatures show the declaration or the argument prefix through the arrow.

Costs use big-O for application work. P counts pixels, A counts sampled crop area including mask construction, B counts boxes, I and J count input and encoded output bytes, N counts stickers or input characters and M counts moves. A fixed face has nine entries. A single pass is linear, comparison sorting costs at most B log B, and comparing each surviving pair can take B(B−1)/2 checks. Fixed-size operations are marked 1. Space includes outputs. Browser layout, network time, opaque library internals and search costs are excluded unless named.


### Python backend and tests

Function | File | Source lines | Purpose | Called by | Details
---|---|---|---|---|---
[classify_pixel](#fn-classify_pixel) | [colors.py](./backend/vision/colors.py) | [11-32](./backend/vision/colors.py#L11-L32) | Name one pixel | [rim_color](#fn-rim_color) | [classify_pixel](#fn-classify_pixel)
[rim_color](#fn-rim_color) | [colors.py](./backend/vision/colors.py) | [35-70](./backend/vision/colors.py#L35-L70) | Identify one sticker | [read_face](#fn-read_face) | [rim_color](#fn-rim_color)
[voteKey](#fn-votekey) | [colors.py](./backend/vision/colors.py) | [70](./backend/vision/colors.py#L70-L70) | Rank vote totals | [rim_color](#fn-rim_color) | [voteKey](#fn-votekey)
[_candidate_boxes](#fn-_candidate_boxes) | [detection.py](./backend/vision/detection.py) | [11-44](./backend/vision/detection.py#L11-L44) | Locate sticker candidates | [read_face](#fn-read_face) | [_candidate_boxes](#fn-_candidate_boxes)
[_dedupe](#fn-_dedupe) | [detection.py](./backend/vision/detection.py) | [47-62](./backend/vision/detection.py#L47-L62) | Suppress overlapping detections | [read_face](#fn-read_face) | [_dedupe](#fn-_dedupe)
[areaKey](#fn-areakey) | [detection.py](./backend/vision/detection.py) | [48](./backend/vision/detection.py#L48-L48) | Prioritize larger rectangles | [_dedupe](#fn-_dedupe) | [areaKey](#fn-areakey)
[_pick_nine](#fn-_pick_nine) | [detection.py](./backend/vision/detection.py) | [65-71](./backend/vision/detection.py#L65-L71) | Trim outliers | [read_face](#fn-read_face) | [_pick_nine](#fn-_pick_nine)
[distanceKey](#fn-distancekey) | [detection.py](./backend/vision/detection.py) | [70](./backend/vision/detection.py#L70-L70) | Score size consistency | [_pick_nine](#fn-_pick_nine) | [distanceKey](#fn-distancekey)
[_grid_fallback](#fn-_grid_fallback) | [detection.py](./backend/vision/detection.py) | [74-96](./backend/vision/detection.py#L74-L96) | Supply nine approximate regions | [read_face](#fn-read_face) | [_grid_fallback](#fn-_grid_fallback)
[sort_3x3](#fn-sort_3x3) | [detection.py](./backend/vision/detection.py) | [99-105](./backend/vision/detection.py#L99-L105) | Recover reading order | [read_face](#fn-read_face) | [sort_3x3](#fn-sort_3x3)
[rowKey](#fn-rowkey) | [detection.py](./backend/vision/detection.py) | [100](./backend/vision/detection.py#L100-L100) | Measure vertical center | [sort_3x3](#fn-sort_3x3) | [rowKey](#fn-rowkey)
[columnKey](#fn-columnkey) | [detection.py](./backend/vision/detection.py) | [104](./backend/vision/detection.py#L104-L104) | Measure horizontal center | [sort_3x3](#fn-sort_3x3) | [columnKey](#fn-columnkey)
[normalize_to_pitch](#fn-normalize_to_pitch) | [detection.py](./backend/vision/detection.py) | [108-126](./backend/vision/detection.py#L108-L126) | Reach sticker rims | [read_face](#fn-read_face) | [normalize_to_pitch](#fn-normalize_to_pitch)
[annotate_detection](#fn-annotate_detection) | [pipeline.py](./backend/vision/pipeline.py) | [23-51](./backend/vision/pipeline.py#L23-L51) | Make a preview | [read_face](#fn-read_face) | [annotate_detection](#fn-annotate_detection)
[read_face](#fn-read_face) | [pipeline.py](./backend/vision/pipeline.py) | [54-77](./backend/vision/pipeline.py#L54-L77) | Orchestrate one scan | [read_upload](#fn-read_upload) | [read_face](#fn-read_face)
[build_facelets](#fn-build_facelets) | [validation.py](./backend/cube/validation.py) | [10-25](./backend/cube/validation.py#L10-L25) | Validate six image results | [solve](#fn-solve) | [build_facelets](#fn-build_facelets)
[health](#fn-health) | [routes.py](./backend/api/routes.py) | [26-27](./backend/api/routes.py#L26-L27) | Report solver import | HTTP router | [health](#fn-health)
[scan_face](#fn-scan_face) | [routes.py](./backend/api/routes.py) | [31-33](./backend/api/routes.py#L31-L33) | Handle one image | [sendFaceScan](#fn-sendfacescan) | [scan_face](#fn-scan_face)
[solve](#fn-solve) | [routes.py](./backend/api/routes.py) | [37-77](./backend/api/routes.py#L37-L77) | Solve six photos | HTTP router | [solve](#fn-solve)
[solve_facelets](#fn-solve_facelets) | [routes.py](./backend/api/routes.py) | [81-91](./backend/api/routes.py#L81-L91) | Solve the browser string | [requestSolve](#fn-requestsolve) | [solve_facelets](#fn-solve_facelets)
[index](#fn-index) | [main.py](./main.py) | [26-31](./main.py#L26-L31) | Serve the interface | HTTP router | [index](#fn-index)
[read_upload](#fn-read_upload) | [routes.py](./backend/api/routes.py) | [17-22](./backend/api/routes.py#L17-L22) | Read the upload and run the shared vision pipeline | [scan_face](#fn-scan_face), [solve](#fn-solve) | [read_upload](#fn-read_upload)
[solve_cube](#fn-solve_cube) | [solver.py](./backend/cube/solver.py) | [13-27](./backend/cube/solver.py#L13-L27) | Check the optional solver, invoke Kociemba and split its move text once | [solve](#fn-solve), [solve_facelets](#fn-solve_facelets) | [solve_cube](#fn-solve_cube)
[solid_face](#fn-solid_face) | [test_backend.py](./tests/test_backend.py) | [22-25](./tests/test_backend.py#L22-L25) | Fill a 90 × 90 array and encode a PNG for a multipart field | [test_scan](#fn-test_scan), [test_bad_inputs](#fn-test_bad_inputs), [test_batch](#fn-test_batch), [test_missing_solver](#fn-test_missing_solver) | [solid_face](#fn-solid_face)
[setUp](#fn-setup) | [test_backend.py](./tests/test_backend.py) | [29-31](./tests/test_backend.py#L29-L31) | Create a TestClient for the real app and register cleanup | [unittest runner](#s17) | [setUp](#fn-setup)
[test_home_and_health](#fn-test_home_and_health) | [test_backend.py](./tests/test_backend.py) | [33-37](./tests/test_backend.py#L33-L37) | Load the page and static assets, check that main.py stays private and verify health | [unittest runner](#s17) | [test_home_and_health](#fn-test_home_and_health)
[test_scan](#fn-test_scan) | [test_backend.py](./tests/test_backend.py) | [39-46](./tests/test_backend.py#L39-L46) | Post a red PNG and verify fallback labels, boxes and preview | [unittest runner](#s17) | [test_scan](#fn-test_scan)
[test_bad_inputs](#fn-test_bad_inputs) | [test_backend.py](./tests/test_backend.py) | [48-56](./tests/test_backend.py#L48-L56) | Reject missing uploads, invalid image data, bad strings and duplicate centers | [unittest runner](#s17) | [test_bad_inputs](#fn-test_bad_inputs)
[test_one_turn](#fn-test_one_turn) | [test_backend.py](./tests/test_backend.py) | [58-64](./tests/test_backend.py#L58-L64) | Submit a lowercase scramble with whitespace and compare all fields to the expected U solution | [unittest runner](#s17) | [test_one_turn](#fn-test_one_turn)
[test_batch](#fn-test_batch) | [test_backend.py](./tests/test_backend.py) | [66-74](./tests/test_backend.py#L66-L74) | Upload six solid faces and verify their encoding, detection methods and move count | [unittest runner](#s17) | [test_batch](#fn-test_batch)
[test_missing_solver](#fn-test_missing_solver) | [test_backend.py](./tests/test_backend.py) | [76-85](./tests/test_backend.py#L76-L85) | Temporarily disable the solver and check the health and two solve responses | [unittest runner](#s17) | [test_missing_solver](#fn-test_missing_solver)
[test_contour_grid](#fn-test_contour_grid) | [test_backend.py](./tests/test_backend.py) | [87-98](./tests/test_backend.py#L87-L98) | Draw nine green squares, scan the PNG and assert contour detection and row-major order | [unittest runner](#s17) | [test_contour_grid](#fn-test_contour_grid)

### static/app.js

Function | File | Source lines | Purpose | Called by | Details
---|---|---|---|---|---
[turn](#fn-turn) | [app.js](./static/app.js) | [60-84](./static/app.js#L60-L84) | Rotate positions and outward normals in the chosen layer. Match each pair to a destination index | [requestSolve](#fn-requestsolve) · [page script or browser event](#s9) | [turn](#fn-turn)
[nonzero](#fn-nonzero) | [app.js](./static/app.js) | [86-88](./static/app.js#L86-L88) | Test a normal component for findIndex | [turn](#fn-turn) | [nonzero](#fn-nonzero)
[button](#fn-button) | [app.js](./static/app.js) | [91-97](./static/app.js#L91-L97) | Create a native button and attach its action metadata | [draw](#fn-draw) · [render](#fn-render) | [button](#fn-button)
[orient](#fn-orient) | [app.js](./static/app.js) | [99-101](./static/app.js#L99-L101) | Combine pitch and yaw in degrees | [render](#fn-render) · [orbit](#fn-orbit) | [orient](#fn-orient)
[draw](#fn-draw) | [app.js](./static/app.js) | [103-131](./static/app.js#L103-L131) | Create nine colored tiles. Review uses buttons, other views use spans | [render](#fn-render) | [draw](#fn-draw)
[render](#fn-render) | [app.js](./static/app.js) | [133-253](./static/app.js#L133-L253) | Select the active panel, draw the preview or replay frame and restore dynamic button focus | [navigate](#fn-navigate) · [sendFaceScan](#fn-sendfacescan) · [advance](#fn-advance) · [handle](#fn-handle) · [page script or browser event](#s9) | [render](#fn-render)
[pause](#fn-pause) | [app.js](./static/app.js) | [256-259](./static/app.js#L256-L259) | Clear the current playback interval | [navigate](#fn-navigate) · [advance](#fn-advance) · [handle](#fn-handle) | [pause](#fn-pause)
[stopCamera](#fn-stopcamera) | [app.js](./static/app.js) | [261-264](./static/app.js#L261-L264) | Stop all current tracks and detach the video | [navigate](#fn-navigate) · [handle](#fn-handle) · [page script or browser event](#s9) | [stopCamera](#fn-stopcamera)
[navigate](#fn-navigate) | [app.js](./static/app.js) | [266-276](./static/app.js#L266-L276) | Invalidate pending work, clear the preview, pause playback and render the destination | [requestSolve](#fn-requestsolve) · [handle](#fn-handle) | [navigate](#fn-navigate)
[commit](#fn-commit) | [app.js](./static/app.js) | [278-287](./static/app.js#L278-L287) | Save prior state, copy and replace the active slice, then mark the face entered | [handle](#fn-handle) | [commit](#fn-commit)
[sendFaceScan](#fn-sendfacescan) | [app.js](./static/app.js) | [290-311](./static/app.js#L290-L311) | Post multipart data and accept a current response with nine supported labels and a preview | [snapshot](#fn-snapshot) · [handle](#fn-handle) | [sendFaceScan](#fn-sendfacescan)
[snapshot](#fn-snapshot) | [app.js](./static/app.js) | [313-315](./static/app.js#L313-L315) | Forward the encoded capture with its original revision | [handle](#fn-handle) | [snapshot](#fn-snapshot)
[buildFaceletString](#fn-buildfaceletstring) | [app.js](./static/app.js) | [317-324](./static/app.js#L317-L324) | Read centers at offsets 4, 13 and so on. Encode each sticker by its center index | [requestSolve](#fn-requestsolve) | [buildFaceletString](#fn-buildfaceletstring)
[requestSolve](#fn-requestsolve) | [app.js](./static/app.js) | [326-361](./static/app.js#L326-L361) | Encode, skip HTTP for a solved state, otherwise fetch moves. Replay and compare the final encoding to the goal | [handle](#fn-handle) | [requestSolve](#fn-requestsolve)
[animateTurn](#fn-animateturn) | [app.js](./static/app.js) | [365-388](./static/app.js#L365-L388) | Clone the destination faces and isolate moving stickers. Rotate the layer from its inverse angle to identity | [advance](#fn-advance) | [animateTurn](#fn-animateturn)
[advance](#fn-advance) | [app.js](./static/app.js) | [390-395](./static/app.js#L390-L395) | Increment the completed turn count, stop at the end and display the new frame | [handle](#fn-handle) | [advance](#fn-advance)
[handle](#fn-handle) | [app.js](./static/app.js) | [398-505](./static/app.js#L398-L505) | Route button IDs and data attributes to camera, editor, navigation and player actions | [page script or browser event](#s9) | [handle](#fn-handle)
[orbit](#fn-orbit) | [app.js](./static/app.js) | [507-520](./static/app.js#L507-L520) | Capture the pointer, compute drag offsets and restore transitions when capture ends | [page script or browser event](#s9) | [orbit](#fn-orbit)
[showHealth](#fn-showhealth) | [app.js](./static/app.js) | [523-532](./static/app.js#L523-L532) | Read solver availability once on load | [page script or browser event](#s9) | [showHealth](#fn-showhealth)


<a id="fn-classify_pixel"></a>

### classify_pixel()

**Source** [colors.py](./backend/vision/colors.py) [11-32](./backend/vision/colors.py#L11-L32) · [Vision](#s11)

```python
def classify_pixel(h: float, s: float, v: float, b: float, g: float, r: float) -> str:
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`h` | float | — | hue | 0–179
`s` | float | — | saturation | 0–255
`v` | float | — | value | 0–255
`b` | float | — | blue | 0–255
`g` | float | — | green | 0–255
`r` | float | — | red | 0–255

**Purpose and execution** Name one pixel. Check darkness and saturation first, then hue bands and green dominance.

**Key line** `if v < 55:`

**Example trace and return** 30,255,255,0,255,255 → g−r=0 → yellow string.

**Called by** [rim_color](#fn-rim_color) · **Calls or schedules** No other project function.

**Time / space** 1 / 1. **Effects** No intentional external mutation.

**Limits and errors** Very dark pixels become white. b is unused.

[Function index](#s7)

<a id="fn-rim_color"></a>

### rim_color()

**Source** [colors.py](./backend/vision/colors.py) [35-70](./backend/vision/colors.py#L35-L70) · [Vision](#s11)

```python
def rim_color(bgr: np.ndarray, box: Tuple[int, int, int, int]) -> str:
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`bgr` | ndarray | — | BGR input | H × W × 3 uint8
`box` | tuple | — | crop | integer x y w h

**Purpose and execution** Identify one sticker. Crop, blur and convert to HSV. Select ring samples with NumPy, classify and accumulate weighted votes.

**Key line** `mask = (cheb >= 0.55) & (cheb <= 0.93)`

**Example trace and return** 3 dark votes weigh 1.05 and beat 1 red vote → white string.

**Called by** [read_face](#fn-read_face) · **Calls or schedules** [classify_pixel](#fn-classify_pixel), [voteKey](#fn-votekey).

**Time / space** A / A. **Effects** No intentional external mutation.

**Limits and errors** Empty crop returns white. Equal scores favor first insertion.

[Function index](#s7)

<a id="fn-votekey"></a>

### voteKey() · callback label

**Source** [colors.py](./backend/vision/colors.py) [70](./backend/vision/colors.py#L70-L70) · [Vision](#s11)

```python
lambda kv: kv[1]
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`kv` | tuple | — | vote entry | color and weight

**Purpose and execution** Rank vote totals. Extract accumulated weight for max.

**Key line** `return max(votes.items(), key=lambda kv: kv[1])[0]`

**Example trace and return** ('red',4.5) → 4.5 float.

**Called by** [rim_color](#fn-rim_color) · **Calls or schedules** No other project function.

**Time / space** 1 / 1. **Effects** No intentional external mutation.

**Limits and errors** Missing second item raises IndexError.

[Function index](#s7)

<a id="fn-_candidate_boxes"></a>

### _candidate_boxes()

**Source** [detection.py](./backend/vision/detection.py) [11-44](./backend/vision/detection.py#L11-L44) · [Vision](#s11)

```python
def _candidate_boxes(bgr: np.ndarray) -> List[Tuple[int, int, int, int]]:
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`bgr` | ndarray | — | BGR input | H × W × 3 uint8

**Purpose and execution** Locate sticker candidates. Use OpenCV edge and intensity masks, join gaps, trace and filter polygons.

**Key line** `if area / float(w * h) < 0.55:`

**Example trace and return** 100×100 rectangle on 600² frame → area fraction .028 → eligible box in list.

**Called by** [read_face](#fn-read_face) · **Calls or schedules** No other project function.

**Time / space** P + contour work / P + contour storage. **Effects** No intentional external mutation.

**Limits and errors** Empty list is legal. Background squares can pass.

[Function index](#s7)

<a id="fn-_dedupe"></a>

### _dedupe()

**Source** [detection.py](./backend/vision/detection.py) [47-62](./backend/vision/detection.py#L47-L62) · [Vision](#s11)

```python
def _dedupe(boxes: List[Tuple[int, int, int, int]]) -> List[Tuple[int, int, int, int]]:
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`boxes` | list | — | candidate regions | box tuples

**Purpose and execution** Suppress overlapping detections. Sort large first and compare both center offsets to every retained box until a match.

**Key line** `if abs(bcx - kcx) < max(bw, kw) * 0.5 and abs(bcy - kcy) < max(bh, kh) * 0.5:`

**Example trace and return** Two concentric 30² and 20² boxes → list containing the larger.

**Called by** [read_face](#fn-read_face) · **Calls or schedules** [areaKey](#fn-areakey).

**Time / space** B² / B. **Effects** No intentional external mutation.

**Limits and errors** Strict inequality preserves threshold ties.

[Function index](#s7)

<a id="fn-areakey"></a>

### areaKey() · callback label

**Source** [detection.py](./backend/vision/detection.py) [48](./backend/vision/detection.py#L48-L48) · [Vision](#s11)

```python
lambda b: b[2] * b[3]
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`b` | tuple | — | region | x y w h

**Purpose and execution** Prioritize larger rectangles. Multiply width by height for descending sort.

**Key line** `boxes = sorted(boxes, key=lambda b: b[2] * b[3], reverse=True)`

**Example trace and return** (0,0,3,4) → 12 int.

**Called by** [_dedupe](#fn-_dedupe) · **Calls or schedules** No other project function.

**Time / space** 1 / 1. **Effects** No intentional external mutation.

**Limits and errors** No dimension validation.

[Function index](#s7)

<a id="fn-_pick_nine"></a>

### _pick_nine()

**Source** [detection.py](./backend/vision/detection.py) [65-71](./backend/vision/detection.py#L65-L71) · [Vision](#s11)

```python
def _pick_nine(boxes: List[Tuple[int, int, int, int]]) -> List[Tuple[int, int, int, int]]:
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`boxes` | list | — | candidate regions | box tuples

**Purpose and execution** Trim outliers. Compute NumPy median area and sort by absolute deviation.

**Key line** `ranked = sorted(boxes, key=lambda b: abs(b[2] * b[3] - median))`

**Example trace and return** Nine areas 100 plus one 900 → median 100 → list of nine.

**Called by** [read_face](#fn-read_face) · **Calls or schedules** [distanceKey](#fn-distancekey).

**Time / space** B log B plus median / B. **Effects** No intentional external mutation.

**Limits and errors** At most nine returns original list. Distractors can dominate.

[Function index](#s7)

<a id="fn-distancekey"></a>

### distanceKey() · callback label

**Source** [detection.py](./backend/vision/detection.py) [70](./backend/vision/detection.py#L70-L70) · [Vision](#s11)

```python
lambda b: abs(b[2] * b[3] - median)
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`b` | tuple | — | region | x y w h

**Purpose and execution** Score size consistency. Subtract captured median from area and take magnitude.

**Key line** `ranked = sorted(boxes, key=lambda b: abs(b[2] * b[3] - median))`

**Example trace and return** Area 90 vs 100 → 10.0 float.

**Called by** [_pick_nine](#fn-_pick_nine) · **Calls or schedules** No other project function.

**Time / space** 1 / 1. **Effects** No intentional external mutation.

**Limits and errors** Equal scores keep input order.

[Function index](#s7)

<a id="fn-_grid_fallback"></a>

### _grid_fallback()

**Source** [detection.py](./backend/vision/detection.py) [74-96](./backend/vision/detection.py#L74-L96) · [Vision](#s11)

```python
def _grid_fallback(bgr: np.ndarray, boxes: List[Tuple[int, int, int, int]]):
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`bgr` | ndarray | — | BGR input | H × W × 3 uint8
`boxes` | list | — | candidate regions | box tuples

**Purpose and execution** Supply nine approximate regions. Bound all boxes or inset the image, split thirds and inset cells.

**Key line** `int(cw * 0.88),`

**Example trace and return** 300² empty → margin 24 → pitch 84 → first box (29,29,73,73) in list.

**Called by** [read_face](#fn-read_face) · **Calls or schedules** No other project function.

**Time / space** B + 1 / 1. **Effects** No intentional external mutation.

**Limits and errors** One detection can shrink the whole grid.

[Function index](#s7)

<a id="fn-sort_3x3"></a>

### sort_3x3()

**Source** [detection.py](./backend/vision/detection.py) [99-105](./backend/vision/detection.py#L99-L105) · [Vision](#s11)

```python
def sort_3x3(boxes: List[Tuple[int, int, int, int]]):
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`boxes` | list | — | candidate regions | box tuples

**Purpose and execution** Recover reading order. Sort vertical centers, split triples and sort each horizontally.

**Key line** `rows = [by_y[0:3], by_y[3:6], by_y[6:9]]`

**Example trace and return** Single row x=40,0,20 → box list in 0,20,40 order.

**Called by** [read_face](#fn-read_face) · **Calls or schedules** [rowKey](#fn-rowkey), [columnKey](#fn-columnkey).

**Time / space** B log B / B. **Effects** No intentional external mutation.

**Limits and errors** Only first nine kept. Tilt can mix rows.

[Function index](#s7)

<a id="fn-rowkey"></a>

### rowKey() · callback label

**Source** [detection.py](./backend/vision/detection.py) [100](./backend/vision/detection.py#L100-L100) · [Vision](#s11)

```python
lambda b: b[1] + b[3] / 2
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`b` | tuple | — | region | x y w h

**Purpose and execution** Measure vertical center. Add half height to y.

**Key line** `by_y = sorted(boxes, key=lambda b: b[1] + b[3] / 2)`

**Example trace and return** (3,8,6,4) → 10.0 float.

**Called by** [sort_3x3](#fn-sort_3x3) · **Calls or schedules** No other project function.

**Time / space** 1 / 1. **Effects** No intentional external mutation.

**Limits and errors** Fractional centers retained.

[Function index](#s7)

<a id="fn-columnkey"></a>

### columnKey() · callback label

**Source** [detection.py](./backend/vision/detection.py) [104](./backend/vision/detection.py#L104-L104) · [Vision](#s11)

```python
lambda b: b[0] + b[2] / 2
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`b` | tuple | — | region | x y w h

**Purpose and execution** Measure horizontal center. Add half width to x.

**Key line** `ordered.extend(sorted(row, key=lambda b: b[0] + b[2] / 2))`

**Example trace and return** (3,8,6,4) → 6.0 float.

**Called by** [sort_3x3](#fn-sort_3x3) · **Calls or schedules** No other project function.

**Time / space** 1 / 1. **Effects** No intentional external mutation.

**Limits and errors** Ties retain prior order.

[Function index](#s7)

<a id="fn-normalize_to_pitch"></a>

### normalize_to_pitch()

**Source** [detection.py](./backend/vision/detection.py) [108-126](./backend/vision/detection.py#L108-L126) · [Vision](#s11)

```python
def normalize_to_pitch(bgr: np.ndarray, ordered: List[Tuple[int, int, int, int]]):
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`bgr` | ndarray | — | BGR input | H × W × 3 uint8
`ordered` | list | — | sorted regions | nine boxes

**Purpose and execution** Reach sticker rims. Compute six gaps per axis, take NumPy medians, expand around centers then clip.

**Key line** `want_w = max(w, int(round(pitch_x * 0.96)))`

**Example trace and return** Pitch 100 and width 60 → target 96 in adjusted box list.

**Called by** [read_face](#fn-read_face) · **Calls or schedules** No other project function.

**Time / space** 1 / 1. **Effects** No intentional external mutation.

**Limits and errors** Short list raises IndexError. Minimum size two may exceed tiny image.

[Function index](#s7)

<a id="fn-annotate_detection"></a>

### annotate_detection()

**Source** [pipeline.py](./backend/vision/pipeline.py) [23-51](./backend/vision/pipeline.py#L23-L51) · [Vision](#s11)

```python
def annotate_detection(bgr: np.ndarray, boxes: List[Tuple[int, int, int, int]], colors: List[str]) -> str:
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`bgr` | ndarray | — | BGR input | H × W × 3 uint8
`boxes` | list | — | candidate regions | box tuples
`colors` | list | — | labels | one string per box

**Purpose and execution** Make a preview. Copy image, draw COLOR_BGR borders and outlined labels, encode JPEG then base64.

**Key line** `return "data:image/jpeg;base64," + base64.b64encode(buffer).decode("utf-8")`

**Example trace and return** First red → 1:R → data URL string.

**Called by** [read_face](#fn-read_face) · **Calls or schedules** No other project function.

**Time / space** P + J plus codec / P + J. **Effects** No intentional external mutation.

**Limits and errors** zip truncates mismatches. Encoder success flag unchecked.

[Function index](#s7)

<a id="fn-read_face"></a>

### read_face()

**Source** [pipeline.py](./backend/vision/pipeline.py) [54-77](./backend/vision/pipeline.py#L54-L77) · [Vision](#s11)

```python
def read_face(data: bytes, include_debug_img: bool = False) -> Dict:
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`data` | bytes | — | encoded picture | decodable
`include_debug_img` | bool | False | include overlay | true or false

**Purpose and execution** Orchestrate one scan. Decode NumPy byte view with OpenCV, cap width at WORK_WIDTH, select boxes, normalize and vote. Optionally attach preview.

**Key line** `ordered = normalize_to_pitch(img, sort_3x3(boxes))`

**Example trace and return** 1280×960 → 640×480 → dict with colors, boxes, method and optional annotated_image.

**Called by** [read_upload](#fn-read_upload) · **Calls or schedules** [_candidate_boxes](#fn-_candidate_boxes), [_dedupe](#fn-_dedupe), [_pick_nine](#fn-_pick_nine), [_grid_fallback](#fn-_grid_fallback), [sort_3x3](#fn-sort_3x3), [normalize_to_pitch](#fn-normalize_to_pitch), [rim_color](#fn-rim_color), [annotate_detection](#fn-annotate_detection).

**Time / space** P + B² + A plus codecs and contours / P + B + A + J plus library buffers. **Effects** No intentional external mutation.

**Limits and errors** A failed decode raises ValueError, translated to 400 by read_upload. Empty buffers can raise OpenCV errors.

[Function index](#s7)

<a id="fn-build_facelets"></a>

### build_facelets()

**Source** [validation.py](./backend/cube/validation.py) [10-25](./backend/cube/validation.py#L10-L25) · [Server](#s10)

```python
def build_facelets(faces: Dict[str, List[str]]) -> str:
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`faces` | dict | — | detected cube | URFDLB arrays of nine

**Purpose and execution** Validate six image results. Read FACE_ORDER centers, invert map, translate and count letters.

**Key line** `color_to_face = {color: face for face, color in centers.items()}`

**Example trace and return** White U center and white U row → UUU prefix of 54-character string.

**Called by** [solve](#fn-solve) · **Calls or schedules** No other project function.

**Time / space** N / N. **Effects** No intentional external mutation.

**Limits and errors** Duplicate centers, unmapped colors or wrong totals raise ValueError, translated to 422 by the batch route. Missing keys fail earlier.

[Function index](#s7)

<a id="fn-health"></a>

### health()

**Source** [routes.py](./backend/api/routes.py) [26-27](./backend/api/routes.py#L26-L27) · [Server](#s10)

```python
def health():
```

**Parameters** None declared.

**Purpose and execution** Report solver import. Compare the adapter’s kociemba binding with None.

**Key line** `return {"status": "ok", "solver": solver.kociemba is not None}`

**Example trace and return** Imported → dict with status ok and solver true.

**Called by** HTTP router via [showHealth](#fn-showhealth) · **Calls or schedules** No other project function.

**Time / space** 1 / 1. **Effects** No intentional external mutation.

**Limits and errors** Import success cannot guarantee a valid solve.

[Function index](#s7)

<a id="fn-scan_face"></a>

### scan_face()

**Source** [routes.py](./backend/api/routes.py) [31-33](./backend/api/routes.py#L31-L33) · [Server](#s10)

```python
async def scan_face(file: UploadFile = File(...)):
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`file` | UploadFile | File(...) | file image | required multipart

**Purpose and execution** Handle one image. Await UploadFile bytes then enable debug rendering.

**Key line** `return await read_upload(file, preview=True)`

**Example trace and return** White grid → scan dict including nine whites.

**Called by** [sendFaceScan](#fn-sendfacescan) · **Calls or schedules** [read_upload](#fn-read_upload).

**Time / space** I plus read_face / I plus read_face. **Effects** Reads upload and returns preview.

**Limits and errors** Read errors propagate. Missing field yields framework 422.

[Function index](#s7)

<a id="fn-solve"></a>

### solve()

**Source** [routes.py](./backend/api/routes.py) [37-77](./backend/api/routes.py#L37-L77) · [Server](#s10)

```python
async def solve(
    up: UploadFile = File(...),
    right: UploadFile = File(...),
    front: UploadFile = File(...),
    down: UploadFile = File(...),
    left: UploadFile = File(...),
    back: UploadFile = File(...),
):
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`up` | UploadFile | File(...) | up image | required multipart
`right` | UploadFile | File(...) | right image | required multipart
`front` | UploadFile | File(...) | front image | required multipart
`down` | UploadFile | File(...) | down image | required multipart
`left` | UploadFile | File(...) | left image | required multipart
`back` | UploadFile | File(...) | back image | required multipart

**Purpose and execution** Solve six photos. Await each upload sequentially, store colors and methods, validate and delegate to solve_cube for search and formatting.

**Key line** `result = await read_upload(upload)`

**Example trace and return** Six valid faces → dict with maps, facelets, solution, moves and moveCount.

**Called by** HTTP router · **Calls or schedules** [read_upload](#fn-read_upload), [build_facelets](#fn-build_facelets), [solve_cube](#fn-solve_cube).

**Time / space** Six scans plus search and M / One scan at a time plus search and M. **Effects** Consumes uploads and calls external solver.

**Limits and errors** Missing solver returns JSONResponse 200 with error. Solver exceptions become 422.

[Function index](#s7)

<a id="fn-solve_facelets"></a>

### solve_facelets()

**Source** [routes.py](./backend/api/routes.py) [81-91](./backend/api/routes.py#L81-L91) · [Server](#s10)

```python
async def solve_facelets(payload: Dict[str, str]):
```

**Parameters**

Parameter | Type | Default | Meaning | Constraints
---|---|---|---|---
`payload` | dict | — | JSON body | string values

**Purpose and execution** Solve the browser string. Strip whitespace, uppercase, check length and call solve_cube for search and formatting.

**Key line** `facelets = (payload.get("facelets") or "").strip().upper()`

**Example trace and return** Worked scramble → dict with normalized facelets, solution U, moves [U], moveCount 1.

**Called by** [requestSolve](#fn-requestsolve) · **Calls or schedules** [solve_cube](#fn-solve_cube).

**Time / space** N + M plus search / N + M plus search. **Effects** Calls external solver.

**Limits and errors** 400 length, 500 unavailable, 422 solver exception.

[Function index](#s7)

<a id="fn-index"></a>

### index()

**Source** [main.py](./main.py) [26-31](./main.py#L26-L31) · [Server](#s10)

```python
def index():
```

**Parameters** None declared.

**Purpose and execution** Serve the interface. Resolve sibling path with os.path and check existence.

**Key line** `path = os.path.join(here, "index.html")`

**Example trace and return** Existing index.html → FastAPI FileResponse.

**Called by** HTTP router · **Calls or schedules** No other project function.

**Time / space** Path check plus file transfer / Framework dependent. **Effects** Reads filesystem metadata and serves file.

**Limits and errors** Missing file returns message dict with HTTP 200.

[Function index](#s7)

<a id="fn-read_upload"></a>

### read_upload()

**Source** [routes.py](./backend/api/routes.py) [17-22](./backend/api/routes.py#L17-L22)

```python
async def read_upload(upload: UploadFile, preview: bool = False) -> Dict:
```

**Parameters** upload is a FastAPI UploadFile. preview requests the annotated JPEG and defaults to False.

**Purpose and execution** Read the upload and run the shared vision pipeline.

**Key line** `content = await upload.read()`

**Example trace and return** Awaiting yields the detection dictionary.

**Called by** [scan_face](#fn-scan_face), [solve](#fn-solve) · **Calls or schedules** [read_face](#fn-read_face).

**Time / space** I plus read_face / I plus read_face. **Effects** Consumes the stream. Maps ValueError to HTTP 400.

[Function index](#s7)

<a id="fn-solve_cube"></a>

### solve_cube()

**Source** [solver.py](./backend/cube/solver.py) [13-27](./backend/cube/solver.py#L13-L27)

```python
def solve_cube(facelets: str) -> Optional[dict]:
```

**Parameters** facelets is the normalized URFDLB string.

**Purpose and execution** Check the optional solver, invoke Kociemba and split its move text once.

**Key line** `if kociemba is None:`

**Example trace and return** Dictionary with facelets, solution, moves and moveCount, or None when unavailable.

**Called by** [solve](#fn-solve), [solve_facelets](#fn-solve_facelets) · **Calls or schedules** No other project function.

**Time / space** Search plus M / search plus M. **Effects** Calls the solver. Converts search exceptions to ValueError for the routes to return 422.

[Function index](#s7)

<a id="fn-solid_face"></a>

### solid_face()

**Source** [test_backend.py](./tests/test_backend.py) [22-25](./tests/test_backend.py#L22-L25)

```python
def solid_face(color):
```

**Parameters** color is a BGR triple.

**Purpose and execution** Fill a 90 × 90 array and encode a PNG for a multipart field.

**Key line** `image = np.full((90, 90, 3), color, dtype=np.uint8)`

**Example trace and return** Filename, PNG bytes and MIME type.

**Called by** [test_scan](#fn-test_scan), [test_bad_inputs](#fn-test_bad_inputs), [test_batch](#fn-test_batch), [test_missing_solver](#fn-test_missing_solver) · **Calls or schedules** No other project function.

**Time / space** P / P plus encoded bytes. **Effects** Allocates an image and encoded buffer.

[Function index](#s7)

<a id="fn-setup"></a>

### setUp()

**Source** [test_backend.py](./tests/test_backend.py) [29-31](./tests/test_backend.py#L29-L31)

```python
def setUp(self):
```

**Parameters** self is the current test instance.

**Purpose and execution** Create a TestClient for the real app and register cleanup.

**Key line** `self.client = TestClient(app)`

**Example trace and return** None.

**Called by** [unittest runner](#s17) · **Calls or schedules** No other project function.

**Time / space** 1 / 1 excluding framework internals. **Effects** Attaches the client to the instance.

[Function index](#s7)

<a id="fn-test_home_and_health"></a>

### test_home_and_health()

**Source** [test_backend.py](./tests/test_backend.py) [33-37](./tests/test_backend.py#L33-L37)

```python
def test_home_and_health(self):
```

**Parameters** self is the current test instance.

**Purpose and execution** Load the page and static assets, check that main.py stays private and verify health.

**Key line** `for url in ("/", "/static/app.js", "/static/styles.css"):`

**Example trace and return** None on success, assertion failure on regression.

**Called by** [unittest runner](#s17) after [setUp](#fn-setup) · **Calls or schedules** [index](#fn-index), [health](#fn-health).

**Time / space** Fixed fixtures plus linked operations / same bound. **Effects** Makes in-process requests using the fixture client. Any patch is scoped to this test.

[Function index](#s7)

<a id="fn-test_scan"></a>

### test_scan()

**Source** [test_backend.py](./tests/test_backend.py) [39-46](./tests/test_backend.py#L39-L46)

```python
def test_scan(self):
```

**Parameters** self is the current test instance.

**Purpose and execution** Post a red PNG and verify fallback labels, boxes and preview.

**Key line** `response = self.client.post("/api/scan-face", files={"file": solid_face(BGR[1])})`

**Example trace and return** None on success, assertion failure on regression.

**Called by** [unittest runner](#s17) after [setUp](#fn-setup) · **Calls or schedules** [solid_face](#fn-solid_face), [scan_face](#fn-scan_face).

**Time / space** Fixed fixtures plus linked operations / same bound. **Effects** Makes in-process requests using the fixture client. Any patch is scoped to this test.

[Function index](#s7)

<a id="fn-test_bad_inputs"></a>

### test_bad_inputs()

**Source** [test_backend.py](./tests/test_backend.py) [48-56](./tests/test_backend.py#L48-L56)

```python
def test_bad_inputs(self):
```

**Parameters** self is the current test instance.

**Purpose and execution** Reject missing uploads, invalid image data, bad strings and duplicate centers.

**Key line** `self.assertEqual(self.client.post("/api/solve").status_code, 422)`

**Example trace and return** None on success, assertion failure on regression.

**Called by** [unittest runner](#s17) after [setUp](#fn-setup) · **Calls or schedules** [solid_face](#fn-solid_face), [solve](#fn-solve), [scan_face](#fn-scan_face), [solve_facelets](#fn-solve_facelets).

**Time / space** Fixed fixtures plus linked operations / same bound. **Effects** Makes in-process requests using the fixture client. Any patch is scoped to this test.

[Function index](#s7)

<a id="fn-test_one_turn"></a>

### test_one_turn()

**Source** [test_backend.py](./tests/test_backend.py) [58-64](./tests/test_backend.py#L58-L64)

```python
def test_one_turn(self):
```

**Parameters** self is the current test instance.

**Purpose and execution** Submit a lowercase scramble with whitespace and compare all fields to the expected U solution.

**Key line** `payload = {"facelets": " " + SCRAMBLE.lower() + " "}`

**Example trace and return** None on success, assertion failure on regression.

**Called by** [unittest runner](#s17) after [setUp](#fn-setup) · **Calls or schedules** [solve_facelets](#fn-solve_facelets).

**Time / space** Fixed fixtures plus linked operations / same bound. **Effects** Makes in-process requests using the fixture client. Any patch is scoped to this test.

[Function index](#s7)

<a id="fn-test_batch"></a>

### test_batch()

**Source** [test_backend.py](./tests/test_backend.py) [66-74](./tests/test_backend.py#L66-L74)

```python
def test_batch(self):
```

**Parameters** self is the current test instance.

**Purpose and execution** Upload six solid faces and verify their encoding, detection methods and move count.

**Key line** `files = {key: solid_face(color) for key, color in zip(FIELDS, BGR)}`

**Example trace and return** None on success, assertion failure on regression.

**Called by** [unittest runner](#s17) after [setUp](#fn-setup) · **Calls or schedules** [solid_face](#fn-solid_face), [solve](#fn-solve).

**Time / space** Fixed fixtures plus linked operations / same bound. **Effects** Makes in-process requests using the fixture client. Any patch is scoped to this test.

[Function index](#s7)

<a id="fn-test_missing_solver"></a>

### test_missing_solver()

**Source** [test_backend.py](./tests/test_backend.py) [76-85](./tests/test_backend.py#L76-L85)

```python
def test_missing_solver(self):
```

**Parameters** self is the current test instance.

**Purpose and execution** Temporarily disable the solver and check the health and two solve responses.

**Key line** `files = {key: solid_face(color) for key, color in zip(FIELDS, BGR)}`

**Example trace and return** None on success, assertion failure on regression.

**Called by** [unittest runner](#s17) after [setUp](#fn-setup) · **Calls or schedules** [solid_face](#fn-solid_face), [health](#fn-health), [solve](#fn-solve), [solve_facelets](#fn-solve_facelets).

**Time / space** Fixed fixtures plus linked operations / same bound. **Effects** Makes in-process requests using the fixture client. Any patch is scoped to this test.

[Function index](#s7)

<a id="fn-test_contour_grid"></a>

### test_contour_grid()

**Source** [test_backend.py](./tests/test_backend.py) [87-98](./tests/test_backend.py#L87-L98)

```python
def test_contour_grid(self):
```

**Parameters** self is the current test instance.

**Purpose and execution** Draw nine green squares, scan the PNG and assert contour detection and row-major order.

**Key line** `image = np.zeros((180, 180, 3), dtype=np.uint8)`

**Example trace and return** None on success, assertion failure on regression.

**Called by** [unittest runner](#s17) after [setUp](#fn-setup) · **Calls or schedules** [scan_face](#fn-scan_face).

**Time / space** Fixed fixtures plus linked operations / same bound. **Effects** Makes in-process requests using the fixture client. Any patch is scoped to this test.

[Function index](#s7)

<a id="fn-turn"></a>

### turn()

**Source** [app.js](./static/app.js) [60-84](./static/app.js#L60-L84) · [Browser](#s9)

```javascript
function turn(input, move) {
```

**Parameters** input is a 54-entry array and move is a standard turn.

**Purpose and execution** Rotate positions and outward normals in the chosen layer. Match each pair to a destination index.

**Key line** `if (!/^[URFDLB]['2]?$/.test(move)) throw Error("Unknown turn");`

**Return** New array, input unchanged. R followed by R′ restores all stickers.

**Called by** [requestSolve](#fn-requestsolve) · [page script or browser event](#s9) · **Calls or schedules** [nonzero](#fn-nonzero).

**Time / space** N² / N. **Effects** Pure. Rejects unknown notation.

<a id="fn-nonzero"></a>

### nonzero()

**Source** [app.js](./static/app.js) [86-88](./static/app.js#L86-L88) · [Browser](#s9)

```javascript
function nonzero(value) {
```

**Parameters** value is a numeric axis component.

**Purpose and execution** Test a normal component for findIndex.

**Key line** `return value !== 0;`

**Return** Boolean, true for −1 or 1.

**Called by** [turn](#fn-turn) · **Calls or schedules** No other project function.

**Time / space** 1 / 1. **Effects** Pure.

<a id="fn-button"></a>

### button()

**Source** [app.js](./static/app.js) [91-97](./static/app.js#L91-L97) · [Browser](#s9)

```javascript
function button(parent, label, key, value) {
```

**Parameters** parent DOM node, label text, key and value for dataset.

**Purpose and execution** Create a native button and attach its action metadata.

**Key line** `const item = document.createElement("button");`

**Return** The appended button.

**Called by** [draw](#fn-draw) · [render](#fn-render) · **Calls or schedules** No other project function.

**Time / space** 1 / 1. **Effects** Mutates parent.

<a id="fn-orient"></a>

### orient()

**Source** [app.js](./static/app.js) [99-101](./static/app.js#L99-L101) · [Browser](#s9)

```javascript
function orient() {
```

**Parameters** None.

**Purpose and execution** Combine pitch and yaw in degrees.

**Key line** `ui.cube.style.transform = "rotateX(" + pitch + "deg) rotateY(" + yaw + "deg)";`

**Return** undefined.

**Called by** [render](#fn-render) · [orbit](#fn-orbit) · **Calls or schedules** No other project function.

**Time / space** 1 / 1. **Effects** Changes the CSS transform only.

<a id="fn-draw"></a>

### draw()

**Source** [app.js](./static/app.js) [103-131](./static/app.js#L103-L131) · [Browser](#s9)

```javascript
function draw(container, data, f) {
```

**Parameters** container node, data array and face number f.

**Purpose and execution** Create nine colored tiles. Review uses buttons, other views use spans.

**Key line** `const panel = document.createElement("div");`

**Return** undefined.

**Called by** [render](#fn-render) · **Calls or schedules** [button](#fn-button).

**Time / space** 1 / 1. **Effects** Appends DOM nodes.

<a id="fn-render"></a>

### render()

**Source** [app.js](./static/app.js) [133-253](./static/app.js#L133-L253) · [Browser](#s9)

```javascript
function render() {
```

**Parameters** None.

**Purpose and execution** Select the active panel, draw the preview or replay frame and restore dynamic button focus.

**Key line** `const focus = document.activeElement;`

**Return** undefined.

**Called by** [navigate](#fn-navigate) · [sendFaceScan](#fn-sendfacescan) · [advance](#fn-advance) · [handle](#fn-handle) · [page script or browser event](#s9) · **Calls or schedules** [draw](#fn-draw) · [orient](#fn-orient) · [button](#fn-button).

**Time / space** N + M / N + M. **Effects** Rebuilds tiles and updates labels, counts and availability.

<a id="fn-pause"></a>

### pause()

**Source** [app.js](./static/app.js) [256-259](./static/app.js#L256-L259) · [Browser](#s9)

```javascript
function pause() {
```

**Parameters** None.

**Purpose and execution** Clear the current playback interval.

**Key line** `clearInterval(timer);`

**Return** undefined.

**Called by** [navigate](#fn-navigate) · [advance](#fn-advance) · [handle](#fn-handle) · **Calls or schedules** No other project function.

**Time / space** 1 / 1. **Effects** Resets timer.

<a id="fn-stopcamera"></a>

### stopCamera()

**Source** [app.js](./static/app.js) [261-264](./static/app.js#L261-L264) · [Browser](#s9)

```javascript
function stopCamera() {
```

**Parameters** None.

**Purpose and execution** Stop all current tracks and detach the video.

**Key line** `if (video.srcObject) for (const track of video.srcObject.getTracks()) track.stop();`

**Return** undefined.

**Called by** [navigate](#fn-navigate) · [handle](#fn-handle) · [page script or browser event](#s9) · **Calls or schedules** No other project function.

**Time / space** 1 / 1. **Effects** Releases the stream.

<a id="fn-navigate"></a>

### navigate()

**Source** [app.js](./static/app.js) [266-276](./static/app.js#L266-L276) · [Browser](#s9)

```javascript
function navigate(destination) {
```

**Parameters** destination is scan, review or solve.

**Purpose and execution** Invalidate pending work, clear the preview, pause playback and render the destination.

**Key line** `revision++;`

**Return** undefined.

**Called by** [requestSolve](#fn-requestsolve) · [handle](#fn-handle) · **Calls or schedules** [pause](#fn-pause) · [stopCamera](#fn-stopcamera) · [render](#fn-render).

**Time / space** N + M / N + M. **Effects** Stops camera outside Scan, updates page and revision.

<a id="fn-commit"></a>

### commit()

**Source** [app.js](./static/app.js) [278-287](./static/app.js#L278-L287) · [Browser](#s9)

```javascript
function commit(values) {
```

**Parameters** values contains nine colors.

**Purpose and execution** Save prior state, copy and replace the active slice, then mark the face entered.

**Key line** `historyStack.push({ state, face, seen });`

**Return** undefined.

**Called by** [handle](#fn-handle) · **Calls or schedules** No other project function.

**Time / space** N / N. **Effects** Updates undo history, clears frames and increments revision.

<a id="fn-sendfacescan"></a>

### sendFaceScan()

**Source** [app.js](./static/app.js) [290-311](./static/app.js#L290-L311) · [Browser](#s9)

```javascript
async function sendFaceScan(blob, token) {
```

**Parameters** blob is a File or JPEG Blob, token is the capture revision.

**Purpose and execution** Post multipart data and accept a current response with nine supported labels and a preview.

**Key line** `if (token !== revision) return;`

**Return** Promise resolving to undefined.

**Called by** [snapshot](#fn-snapshot) · [handle](#fn-handle) · **Calls or schedules** [scan_face](#fn-scan_face) · [render](#fn-render).

**Time / space** I + J + N / I + J + N. **Effects** Updates pending preview or status. Does not commit colors.

<a id="fn-snapshot"></a>

### snapshot()

**Source** [app.js](./static/app.js) [313-315](./static/app.js#L313-L315) · [Browser](#s9)

```javascript
function snapshot(blob) {
```

**Parameters** blob is a JPEG from canvas, this.token is bound before encoding.

**Purpose and execution** Forward the encoded capture with its original revision.

**Key line** `sendFaceScan(blob, this.token);`

**Return** undefined.

**Called by** [handle](#fn-handle) · **Calls or schedules** [sendFaceScan](#fn-sendfacescan).

**Time / space** 1 / 1 excluding scheduled work. **Effects** Starts asynchronous scanning.

<a id="fn-buildfaceletstring"></a>

### buildFaceletString()

**Source** [app.js](./static/app.js) [317-324](./static/app.js#L317-L324) · [Browser](#s9)

```javascript
function buildFaceletString(data) {
```

**Parameters** data is a 54-color array.

**Purpose and execution** Read centers at offsets 4, 13 and so on. Encode each sticker by its center index.

**Key line** `const centers = [];`

**Return** URFDLB string of length 54 for valid input.

**Called by** [requestSolve](#fn-requestsolve) · **Calls or schedules** [solve_cube](#fn-solve_cube).

**Time / space** N / N. **Effects** Pure. Throws on duplicate centers and assumes six supported colors.

<a id="fn-requestsolve"></a>

### requestSolve()

**Source** [app.js](./static/app.js) [326-361](./static/app.js#L326-L361) · [Browser](#s9)

```javascript
async function requestSolve() {
```

**Parameters** None.

**Purpose and execution** Encode, skip HTTP for a solved state, otherwise fetch moves. Replay and compare the final encoding to the goal.

**Key line** `const token = ++revision;`

**Return** Promise resolving to undefined.

**Called by** [handle](#fn-handle) · **Calls or schedules** [buildFaceletString](#fn-buildfaceletstring) · [solve_facelets](#fn-solve_facelets) · [turn](#fn-turn) · [navigate](#fn-navigate).

**Time / space** M × N² + N / (M + 1) × N. **Effects** Publishes verified snapshots or an error. Ignores obsolete results.

<a id="fn-animateturn"></a>

### animateTurn()

**Source** [app.js](./static/app.js) [365-388](./static/app.js#L365-L388) · [Browser](#s9)

```javascript
function animateTurn(move) {
```

**Parameters** move is the completed turn.

**Purpose and execution** Clone the destination faces and isolate moving stickers. Rotate the layer from its inverse angle to identity.

**Key line** `if (flat || matchMedia("(prefers-reduced-motion: reduce)").matches) return;`

**Return** undefined.

**Called by** [advance](#fn-advance) · **Calls or schedules** No other project function.

**Time / space** N / N. **Effects** Starts a 480 ms animation unless flat or reduced motion is active.

<a id="fn-advance"></a>

### advance()

**Source** [app.js](./static/app.js) [390-395](./static/app.js#L390-L395) · [Browser](#s9)

```javascript
function advance() {
```

**Parameters** None.

**Purpose and execution** Increment the completed turn count, stop at the end and display the new frame.

**Key line** `cursor = Math.min(cursor + 1, moves.length);`

**Return** undefined.

**Called by** [handle](#fn-handle) · **Calls or schedules** [pause](#fn-pause) · [render](#fn-render) · [animateTurn](#fn-animateturn).

**Time / space** N + M / N + M. **Effects** Updates playback and animates one turn.

<a id="fn-handle"></a>

### handle()

**Source** [app.js](./static/app.js) [398-505](./static/app.js#L398-L505) · [Browser](#s9)

```javascript
async function handle(event) {
```

**Parameters** event is a document click or change.

**Purpose and execution** Route button IDs and data attributes to camera, editor, navigation and player actions.

**Key line** `const target = event.target.closest("button,input");`

**Return** Promise resolving to undefined.

**Called by** [page script or browser event](#s9) · **Calls or schedules** [navigate](#fn-navigate) · [stopCamera](#fn-stopcamera) · [snapshot](#fn-snapshot) · [sendFaceScan](#fn-sendfacescan) · [commit](#fn-commit) · [requestSolve](#fn-requestsolve) · [pause](#fn-pause) · [advance](#fn-advance) · [render](#fn-render).

**Time / space** N + M + P / N + M + P for direct UI work including canvas, excluding asynchronous requests. **Effects** May change session state, acquire media, schedule a timer or start HTTP.

<a id="fn-orbit"></a>

### orbit()

**Source** [app.js](./static/app.js) [507-520](./static/app.js#L507-L520) · [Browser](#s9)

```javascript
function orbit(event) {
```

**Parameters** event is a pointer event.

**Purpose and execution** Capture the pointer, compute drag offsets and restore transitions when capture ends.

**Key line** `if (event.type === "pointerdown") {`

**Return** undefined.

**Called by** [page script or browser event](#s9) · **Calls or schedules** [orient](#fn-orient).

**Time / space** 1 / 1. **Effects** Changes view angles and pointer capture.

<a id="fn-showhealth"></a>

### showHealth()

**Source** [app.js](./static/app.js) [523-532](./static/app.js#L523-L532) · [Browser](#s9)

```javascript
async function showHealth() {
```

**Parameters** None.

**Purpose and execution** Read solver availability once on load.

**Key line** `try {`

**Return** Promise resolving to undefined.

**Called by** [page script or browser event](#s9) · **Calls or schedules** [health](#fn-health).

**Time / space** 1 / 1. **Effects** Updates the status badge including offline fallback.

[Back to Contents](#s2)

<a id="s8"></a>

## 8. Source navigation

Use the index's **Source lines** column to open implementations on GitHub. The **Details** column stays inside the guide. Line fragments are relative to the current checkout and may open only the file in some editors. Browser entries link to named declarations. The Python definition ranges exclude route decorators. During edits, recheck ranges after even an unrelated insertion above a function.

[Back to Contents](#s2)

<a id="s9"></a>

## 9. Frontend

See [FRONTEND.md](./FRONTEND.md) for the visual system, turn mathematics, design decisions and regression checks. Local CSS layers translucent panels over gradient arcs and falls back to more opaque surfaces when blur is unavailable. At 820 px and below, the stage stacks above the controls.

Action | Handler | Result
---|---|---
Startup | [showHealth](#fn-showhealth) | One-time solver badge
Camera or upload | [handle](#fn-handle) → [sendFaceScan](#fn-sendfacescan) | Preview requires confirmation
Confirm or edit | [commit](#fn-commit) | Save prior snapshot and invalidate playback
Solve | [requestSolve](#fn-requestsolve) | Validate replay before enabling Solve
Drag | [orbit](#fn-orbit) | Rotate the view independently
Next or timer | [advance](#fn-advance) | Render next frame and animate its last move

[Camera access](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia) requires permission and a secure context such as localhost or HTTPS. Upload and manual entry remain available. The guide overlay does not crop the image. Revision tokens discard superseded results without cancelling server work.

[Back to Contents](#s2)

[Back to Contents](#s2)

<a id="s10"></a>

## 10. HTTP and API reference

Uvicorn accepts HTTP and invokes the ASGI application, Python's asynchronous server interface. FastAPI decorators associate a method and path with a callable. GET retrieves a resource. Here POST submits a body for computation. File(...) declares a required multipart field. FastAPI supplies UploadFile instances. No custom Depends providers are defined. JSON deserialization turns text into Python data and response serialization turns dictionaries and tuples into JSON objects and arrays.

The [middleware](./main.py#L14-L20) wraps routes with permissive cross-origin resource sharing (CORS) settings including credentials and wildcards. A browser origin combines protocol, host and port. Relative requests from this page normally stay on one origin. [FastAPI CORS guidance](https://fastapi.tiangolo.com/tutorial/cors/) explains credential restrictions. CORS cannot authenticate a client.

The homepage and health GET handlers are synchronous. The POST handlers are asynchronous. Awaiting reads can yield control. Direct OpenCV and solver calls still occupy the handler's execution thread. HTTPException supplies a status and detail. Framework validation can return 422 with a list of problems before the function runs. Unhandled exceptions may produce a plain 500.

Examples use a running local server. Use curl.exe on Windows or curl on Linux. Python snippets share this standard-library prelude. Only multipart examples need local image files. Substitute your own file paths.

```python
from urllib.request import Request, urlopen
from pathlib import Path
import json, uuid
base = "http://127.0.0.1:8000"
state = "UUUUUUUUUFFFRRRRRRLLLFFFFFFDDDDDDDDDBBBLLLLLLRRRBBBBBB"

def upload_images(path, files):
    boundary = uuid.uuid4().hex
    parts = []
    for name, filename in files.items():
        header = (f'--{boundary}\r\nContent-Disposition: form-data; '
                  f'name="{name}"; filename="face.jpg"\r\n'
                  'Content-Type: image/jpeg\r\n\r\n')
        parts.append(header.encode() + Path(filename).read_bytes() + b"\r\n")
    body = b"".join(parts) + f"--{boundary}--\r\n".encode()
    req = Request(base + path, body, {"Content-Type": "multipart/form-data; boundary=" + boundary})
    with urlopen(req) as response:
        return json.load(response)
```

### GET /static/styles.css and /static/app.js

FastAPI [mounts StaticFiles](./main.py#L11-L12) at /static. It serves files from the static directory alongside main.py, independently of the working directory. Include this folder in deployments. Its contents are public. Keep configuration and private files outside it. These requests load CSS and JavaScript without extra API parameters.

<a id="home"></a>

### GET / · [index](#fn-index) · [source](./main.py#L25-L31)

Browser navigation, no parameters. FileResponse serves HTML beginning with `<!doctype html>`. If absent, 200 with `{"message":"Place index.html next to main.py"}`. A status-only check misses that failure.

```sh
curl.exe http://127.0.0.1:8000/
```
```python
print(urlopen(base + "/").read(100))
```

<a id="health"></a>

### GET /api/health · [health](#fn-health) · [source](./backend/api/routes.py#L25-L27)

Startup fetch, no body. Example 200 `{"status":"ok","solver":true}`. False means the module binding is absent. No solver self-test or custom error status.

```sh
curl.exe http://127.0.0.1:8000/api/health
```
```python
print(json.load(urlopen(base + "/api/health")))
```

<a id="scan"></a>

### POST /api/scan-face · [scan_face](#fn-scan_face) · [source](./backend/api/routes.py#L30-L33)

[sendFaceScan](#fn-sendfacescan) supplies one multipart/form-data field named file. Calls read_upload with preview enabled. Missing field gives 422. Decode returning None gives 400. No explicit content type or size guard. Example 200 below abbreviates only the JPEG payload. Boxes use resized coordinates.

```json
{
  "colors":["white","white","white","white","white","white","white","white","white"],
  "method":"contours",
  "boxes":[[4,4,192,192],[204,4,192,192],[404,4,192,192],
           [4,204,192,192],[204,204,192,192],[404,204,192,192],
           [4,404,192,192],[204,404,192,192],[404,404,192,192]],
  "annotated_image":"data:image/jpeg;base64,..."
}
```

```sh
curl.exe -F file=@up.jpg http://127.0.0.1:8000/api/scan-face
```
```python
print(upload_images("/api/scan-face", {"file": "up.jpg"})["colors"])
```

<a id="photos"></a>

### POST /api/solve · [solve](#fn-solve) · [source](./backend/api/routes.py#L36-L77)

Separate client path. No current UI caller. Six required multipart fields feed read_upload, build_facelets and solve_cube. Missing files, center or frequency errors and solver exceptions give 422. Decode errors can give 400. With solver absent after successful validation, HTTP 200 contains faces, detection, facelets, solution null and error "kociemba not installed", omitting move fields.

```sh
curl.exe -F up=@up.jpg -F right=@right.jpg -F front=@front.jpg -F down=@down.jpg -F left=@left.jpg -F back=@back.jpg http://127.0.0.1:8000/api/solve
```
```python
names = "up right front down left back".split()
print(upload_images("/api/solve", {n: n+".jpg" for n in names}))
```

Illustrative successful JSON for the worked state assuming perfect scans.

```json
{
  "faces":{
    "U":["white","white","white","white","white","white","white","white","white"],
    "R":["green","green","green","red","red","red","red","red","red"],
    "F":["orange","orange","orange","green","green","green","green","green","green"],
    "D":["yellow","yellow","yellow","yellow","yellow","yellow","yellow","yellow","yellow"],
    "L":["blue","blue","blue","orange","orange","orange","orange","orange","orange"],
    "B":["red","red","red","blue","blue","blue","blue","blue","blue"]
  },
  "detection":{"U":"contours","R":"contours","F":"contours","D":"contours","L":"contours","B":"contours"},
  "facelets":"UUUUUUUUUFFFRRRRRRLLLFFFFFFDDDDDDDDDBBBLLLLLLRRRBBBBBB",
  "solution":"U","moves":["U"],"moveCount":1
}
```

Each detection value can also be "grid-fallback". The batch path omits previews.

<a id="letters"></a>

### POST /api/solve-facelets · [solve_facelets](#fn-solve_facelets) · [source](./backend/api/routes.py#L80-L91)

[requestSolve](#fn-requestsolve) sends application/json with a string-to-string dictionary. The handler defaults a missing facelets field to empty, trims and uppercases, requires length 54 and delegates to kociemba.solve. No call to build_facelets here. Example below uses a JSON file named state.json containing the first block, avoiding shell escaping.

```json
{"facelets":"UUUUUUUUUFFFRRRRRRLLLFFFFFFDDDDDDDDDBBBLLLLLLRRRBBBBBB"}
```
```sh
curl.exe -H "Content-Type: application/json" --data-binary @state.json http://127.0.0.1:8000/api/solve-facelets
```
```python
request = Request(base+"/api/solve-facelets", json.dumps({"facelets":state}).encode(),
                  {"Content-Type":"application/json"})
print(json.load(urlopen(request)))
```
```json
{"facelets":"UUUUUUUUUFFFRRRRRRLLLFFFFFFDDDDDDDDDBBBLLLLLLRRRBBBBBB","solution":"U","moves":["U"],"moveCount":1}
```

Length failure gives 400 `{"detail":"facelets must be 54 characters"}`. Solver missing gives 500. An exception during search becomes 422. The wrapper splits whitespace into a string array and counts entries as an integer.

<a id="generated"></a>

### Framework routes

FastAPI also registers four GET paths. /openapi.json describes the API as JSON, /docs and /redoc serve documentation HTML, and /docs/oauth2-redirect serves the Swagger UI redirect helper. No application login flow is defined. These have no project handlers or required body. Example checks for all four below.

```sh
curl.exe -I http://127.0.0.1:8000/docs
curl.exe -I http://127.0.0.1:8000/redoc
curl.exe -I http://127.0.0.1:8000/docs/oauth2-redirect
curl.exe -I http://127.0.0.1:8000/openapi.json
```
```python
for path in ("/docs", "/redoc", "/docs/oauth2-redirect", "/openapi.json"):
    with urlopen(base+path) as response:
        print(response.status, response.headers["Content-Type"])
```

[Back to Contents](#s2)

<a id="s11"></a>

## 11. Computer vision and mathematics

```mermaid
flowchart TD
  Bytes --> Decode --> Resize --> Gray --> Bilateral
  Bilateral --> Edges
  Bilateral --> Threshold
  Edges --> Merge
  Threshold --> Merge
  Merge --> Morphology --> Contours --> Filter --> Dedupe --> Rank
  Rank --> Nine{Nine boxes?}
  Nine -->|no| Grid --> Sort
  Nine -->|yes| Sort
  Sort --> Pitch --> Ring --> Vote --> Colors
  Colors -->|single scan| Preview
```

<a id="detect"></a>

### From bytes to candidates

1. [Decode](./backend/vision/pipeline.py#L54-L62) treats compressed data as a one-dimensional uint8 view. imdecode builds an H×W×3 BGR array. Top left is (0,0), x grows right and y down. Array access reverses those axes. A red pixel is [0,0,255]. A 1280×960 frame scales by 640/1280 to shape (480,640,3), taking 921,600 bytes for that array. The original is decoded first.
2. [Preprocess](./backend/vision/detection.py#L11-L23) converts to one grayscale plane. Approximate luminance is 0.114B + 0.587G + 0.299R, so pure red becomes about 76. Bilateral filtering averages neighbors weighted by both spatial and intensity similarity. Diameter 9 and sigmas 75,75 reduce noise while limiting blending across strong edges.
3. Canny follows strong gradients and connected weaker edges using thresholds 30 and 90. Adaptive inverse thresholding tests each pixel against its 21×21 neighborhood mean minus 6. With mean 130 a value of 100 becomes foreground 255. Bitwise OR keeps either cue. Two 3×3 dilations spread foreground. A 5×5 closing dilates then erodes to bridge small gaps. Nearby stickers can merge.
4. findContours retrieves outlines without tree hierarchy and compresses straight runs. [Filter](./backend/vision/detection.py#L25-L44) accepts contour area between 0.4% and 20% of the image. A 600² frame admits 1,440–72,000 square pixels. Approximation tolerance is 6% of closed perimeter, e.g. 24 for perimeter 400. Require 4–6 vertices, width/height from 0.65 through 1.55 and area/(width × height) at least 0.55. A thin outline around clutter can still qualify.

<a id="grid"></a>

### Recover a grid

[Deduplication](./backend/vision/detection.py#L47-L71) favors larger boxes. Centers must be closer than half the larger dimension along **both** axes to suppress a candidate. With ten survivors, rank by absolute area deviation from the median and retain nine. This is a size heuristic without spatial consistency scoring.

[Fallback](./backend/vision/detection.py#L74-L96) uses the surviving extent or trims 8% of the shorter image side on each edge. Each third loses 6% on either side. On a blank 300² frame the first box is (29,29,73,73). The label grid-fallback means estimated positions, not confidence. [Ordering and pitch](./backend/vision/detection.py#L99-L126) group y-sorted triples and sort by x. Six neighboring distances per axis give median spacing. Expand toward 96% of that spacing, retaining larger boxes subject to clipping. There is no perspective rectification or automatic face rotation.

<a id="ring"></a>

### Measure the colored rim

[Crop and vote](./backend/vision/colors.py#L35-L70) uses image[y:y+h,x:x+w]. A 3×3 Gaussian blur smooths each channel. HSV separates hue, saturation and brightness. For 8-bit OpenCV HSV, hue is approximately degrees divided by two. Saturation is approximately 255(max−min)/max for nonblack pixels and V is the largest channel. Pure green becomes approximately (60,255,255). Thresholds are hand-coded, with no learned model or nearest-color distance.

For a patch with center (cx,cy) = ((w−1)/2,(h−1)/2), the normalized Chebyshev distance is

$$d=\max\left(\frac{|x-c_x|}{\max(c_x,10^{-6})},\frac{|y-c_y|}{\max(c_y,10^{-6})}\right).$$

Keep 0.55 ≤ d ≤ 0.93. In a 101² patch, (90,50) gives 0.8 and counts. The center and outermost edge do not. An empty mask falls back to all pixels. Six one-dimensional float32 arrays hold selected HSV and BGR values. Floating-point subtraction avoids unsigned wraparound.

[Branch order](./backend/vision/colors.py#L11-L32) | Classification
---|---
V < 55, or S < 55 with V < 110, or S < 45 with V ≥ 110 | white
H ≤ 8 or H ≥ 172 | red
9–19 | orange
20–48 | green if G−R > 22 or H ≥ 42, otherwise yellow
49–92 | green
93–140 | blue
Remaining hues | red

A pixel with V below 55 adds 0.35 to white. Other votes add 1. Highest weight wins. Shadows can bias white, glare reduces saturation and compression can move a borderline hue. A rotated or steeply tilted face can give the right colors in the wrong order. [Preview](./backend/vision/pipeline.py#L23-L51) copies the frame, outlines boxes, draws labels twice for contrast and compresses at JPEG quality 85. Base64 needs 4⌈bytes/3⌉ characters plus the URL prefix.

[Back to Contents](#s2)

<a id="s12"></a>

## 12. Cube representation and search

<a id="mapping"></a>

### From stickers to a valid state

There are six centers, twelve two-color edges and eight three-color corners. Counting visible stickers gives 6 + 12×2 + 8×3 = 54. Keep the physical reference fixed. Look straight at each face and read rows left to right. For side faces keep U above. When viewing U keep B along its top edge, and when viewing D keep F along its top edge. Check the [package face diagram](https://github.com/muodov/kociemba) when changing orientation.

A letter names Up, Right, Front, Down, Left or Back. As a move it means clockwise 90° looking directly at that face. A prime reverses direction. A 2 means 180°. [The player](#fn-render) explains all 18 combinations. R2 occupies one token in moveCount.

**Reproduce the tested one-turn example.** Start from the default net. Change only the top rows of R, F, L and B as shown. Each center at index 4 stays unchanged.

Face | Center | Top row color | Encoded rows
---|---|---|---
U | white | white | UUU UUU UUU
R | red | green | FFF RRR RRR
F | green | orange | LLL FFF FFF
D | yellow | yellow | DDD DDD DDD
L | orange | blue | BBB LLL LLL
B | blue | red | RRR BBB BBB

Read the centers as face → color. Reverse to color → face. Green belongs to F even when observed on R. Concatenate in URFDLB order without spaces. [The JSON example](#letters) returned U in the local solver. This turn sends the green top strip back to F, orange to L, blue to B and red to R.

The [editor](#fn-render) gates solving on nine of each color. The [encoder](#fn-buildfaceletstring) checks distinct centers. [Batch Python](./backend/cube/validation.py#L10-L25) checks centers, membership and totals. These conditions alone cannot detect a flipped edge. The JSON route checks length and delegates solving to the library. The browser verifies the returned sequence by simulation.

<a id="search"></a>

### What happens inside the solver

```mermaid
flowchart LR
  Colors --> Centers --> String54
  String54 --> Library
  subgraph Library
    Pieces --> Phase1[Orient pieces and place slice edges]
    Phase1 --> Phase2[Permute within restricted moves]
    Phase2 --> Solution
  end
  Library --> Split --> Chips
```

**Repository responsibility.** Prepare letters, invoke the package, convert exceptions to API errors and split its result. No search tables or custom solver code are implemented here.

**Mathematical background.** A permutation tells which piece occupies each slot. Orientation tells how it is twisted or flipped there. Legal moves compose and have inverses, so they form a group. Edge flips sum to zero modulo 2, corner twists to zero modulo 3 and edge and corner permutations have matching parity. A lone swap violates parity. For fixed centers these constraints leave $8!\,12!\,3^7\,2^{11}/2$ reachable states. The final twist and flip are determined by the others. Matching parity halves the permutation choices. See [cubie coordinates](https://kociemba.org/math/cubielevel.htm).

**External algorithm.** [Kociemba's two phases](https://kociemba.org/math/twophase.htm) first reach a subgroup where orientations are solved and the four middle-layer edges occupy their slice. Phase one can track 3⁷ twist choices, 2¹¹ flip choices and 495 choices of four slice locations among twelve. Phase two can use U and D turns and half turns of R, L, F and B to finish without leaving this subgroup. Different phase boundaries can yield different lengths.

[Pruning tables](https://kociemba.org/math/pruning.htm) bound remaining work by looking up reduced states. If a bound requires four more moves and a candidate has only three left, skip its descendants. This explains the search idea. No exact table layout, runtime or global optimality is guaranteed by the wrapper.

[Back to Contents](#s2)

<a id="s13"></a>

## 13. End-to-end trace

### Successful request sequence

```mermaid
sequenceDiagram
  actor User
  participant JS as Browser
  participant API as FastAPI
  User->>JS: Upload a face
  JS->>API: POST /api/scan-face
  API-->>JS: Colors and annotated image
  User->>JS: Confirm, review and correct
  JS->>JS: Check counts and encode by centers
  JS->>API: POST /api/solve-facelets
  API-->>JS: Moves
  JS->>JS: Replay and verify solved state
  User->>JS: Next
  JS-->>User: Updated frame and next instruction
```

In the [worked example](#mapping), the top rows produce a one-turn scramble. The returned U yields two frames, the initial state at cursor 0 and the solved state at cursor 1. A solved input bypasses the POST and has only frame 0.

### Failure paths

```mermaid
flowchart TD
  Input --> Permission{Camera granted?}
  Permission -->|no| Message --> Upload
  Permission -->|yes| Scan
  Upload --> Scan
  Scan -->|bad decode| Warning
  Scan -->|plausible colors| Review
  Review -->|duplicate centers| Warning
  Review -->|encoded| Request
  Request -->|network or HTTP error| Warning
  Request -->|accepted| Replay --> Steps
  Warning --> Review
```

Wrong detection may silently produce another valid cube. Review the annotated image and paint corrections. Unscanned faces keep defaults, so a missing scan does not prevent submission. Missing batch parts instead produce 422. Duplicate centers stop the browser before the solve request. A solver exception reaches the message area as an error. If the server disappears after load the health badge can stay green while requests fail. A fresh load with no server cannot display the page at all.

[Back to Contents](#s2)

<a id="s14"></a>

## 14. Data model

Boundary | Representation | Lifetime or invariant
---|---|---
Camera → canvas | MediaStream → raster → Blob | camera tracks until stop or page teardown
File → HTTP | File or Blob → FormData file part | one scan request
Upload → OpenCV | bytes → 1-D uint8 → H×W×3 | request local, full decode before resize
Geometry | Python list of (x,y,w,h) tuples → JSON arrays | nine sorted regions after recovery
Mask | Hpatch×Wpatch boolean matrix → selected float32 channels | temporary per crop
Voting | dict such as {"red":3.0,"white":0.7} | per sticker
Page | state array in URFDLB order, seen set and up to 100 undo entries | lost on reload
Mapping | JS center array or Python inverse dictionary | six unique symbols
Search | string of length 54 → whitespace-separated text | per solve
Presentation | moves, frames and cursor | frames[k] follows k turns. Edits invalidate playback

The server's app object, constants and imported solver binding live across requests. Face dictionaries are local variables. No application code explicitly saves photos to a database. Upload handling can use temporary storage. Avoid promising memory-only processing.

[Back to Contents](#s2)

<a id="s15"></a>

## 15. Local development

### Windows 11 and VS Code

Open the repository folder. Select **Python: Select Interpreter** and choose .venv/Scripts/python.exe. Python 3.11.9 worked locally. The other detected versions, 3.14 and 3.15, remain unverified. For a new checkout with a working 3.11 executable, create the environment once, activate it, install packages and check their metadata in order.

```powershell
python3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
```

If python3.11 is unavailable, use the installed 3.11 executable's path. If activation is blocked, use the environment executable directly for every Python command. **For the existing prepared checkout or a restart**, this one command is enough.

```powershell
.\.venv\Scripts\python.exe -B -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

-B avoids bytecode writes. --reload watches code in development. Leave it off for a single stable process. The loopback address keeps this server local. Visit [home](http://127.0.0.1:8000/), [health](http://127.0.0.1:8000/api/health) and [Swagger UI](http://127.0.0.1:8000/docs). Stop with Ctrl+C in its terminal. Run `deactivate` only if activated.

<details><summary>Windows source build of kociemba 1.2.1</summary>

The default build wanted Microsoft C++ tools. An existing MinGW-w64 GCC worked here. For a fresh environment where the same build fails and GCC is already available, check the executable, download just the matching package, extract it locally, select the compiler in its build configuration once and install that copy with the remaining requirements. These commands assume the source directory is new and the downloaded version is still appropriate. Do not append duplicate build sections or edit your application's files.

```powershell
Get-Command gcc
.\.venv\Scripts\python.exe -m pip download --no-deps -d .venv kociemba==1.2.1
tar -xf .venv/kociemba-1.2.1.tar.gz -C .venv
Add-Content .venv\kociemba-1.2.1\setup.cfg "`n[build]`ncompiler=mingw32" -Encoding ascii
.\.venv\Scripts\python.exe -m pip install -r requirements.txt .\.venv\kociemba-1.2.1
.\.venv\Scripts\python.exe -m pip check
```

This local adjustment is outside version control. Rebuilding on another system may require a different working C compiler and Python development headers.

</details>

### Linux or WSL · suggested, untested

Use a separate checkout or Linux environment directory. Windows virtual environments cannot be reused as Linux interpreters. With Python 3.11, venv support and native build prerequisites available, these perform the same creation, activation, installation, verification and start steps.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -B -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

On later runs activate and launch only. The backend reads no project-specific environment variables. Server configuration comes from the launch command here. The README identifies Render as hosting. Live configuration, build command, infrastructure and deployment status were not inspected.

[Back to Contents](#s2)

<a id="s16"></a>

## 16. Engineering review

### Findings from static review

Severity reflects potential impact, especially for a public deployment. These are recommendations. No production load or incident is inferred.

Finding | Source | Severity | Impact | Recommendation
---|---|---|---|---
Whole upload and full image decode | [read_face](./backend/vision/pipeline.py#L54-L62) | High | small compressed files may expand greatly before resizing | enforce request and image dimension budgets before full processing
CPU work inside async handlers | [solve](./backend/api/routes.py#L55-L62) | High | long computations delay unrelated requests on a worker | benchmark, bound concurrent work and test process isolation
Permissive CORS and no app authentication | [middleware](./main.py#L14-L20) | Medium | broad browser policy, public clients can consume resources | restrict origins as needed and set usage limits separately
Photos and previews cross network | [scan](#fn-sendfacescan) | High for remote use | background details can be exposed | require HTTPS, explain uploads, avoid image logging
Unconfirmed defaults | [render](#fn-render) | Medium | untouched faces can pass color totals | check all six faces before solving
Two encoders and inconsistent errors | [batch](./backend/api/routes.py#L59-L77), [JSON](./backend/api/routes.py#L81-L91) | Medium | unavailable solver reports 200 or 500, exception text exposed | unify result schema, return safe errors and test both routes
Session memory | [commit](#fn-commit) | Low | reload clears progress | finish before reloading
Fixed thresholds and per-pixel loop | [vote](./backend/vision/colors.py#L51-L70) | Medium | lighting sensitivity and CPU overhead | evaluate labeled captures, then vectorize against baseline
Camera lifetime | [stopCamera](#fn-stopcamera) | Medium | preview keeps the stream active | stop explicitly or leave Scan
Broad import catch | [startup](./backend/cube/solver.py#L7-L10) | Medium | missing package and broken native library look alike | log sanitized startup reason
Unpinned versions | [requirements](./requirements.txt) | Medium | future environments may diverge | record tested dependency set and verify fresh installs
Large modules | [API routes](./backend/api/routes.py), [frontend](./static/app.js) | Low | related edits span routes, processing and DOM | extract tested pure logic before splitting services

The pure helpers already give useful boundaries. The small codebase is readable in execution order. The main maintenance risk is duplicated assumptions across languages. Independent browser tabs have independent nets. Multiple users still share CPU, memory and the imported native library within a process. Native reentrancy was not established.

[Back to Contents](#s2)

<a id="s17"></a>

## 17. Testing and debugging

**Verified locally** — The earlier environment setup passed pip check, homepage byte comparison, health, synthetic single and six-image requests, a one-turn solve, a short-input rejection and JavaScript syntax checking. Guide preparation reproduced route registration, the one-turn handler result, a synthetic white face and the 300² fallback coordinate. For the repeatable suite, install [requirements-dev.txt](./requirements-dev.txt) in the activated environment with `python -m pip install -r requirements-dev.txt`. Run `python -B -m unittest discover -s tests -v` at the repository root. The suite exercises the in-process app, both detection paths, both solve routes and failure cases. It requires a working solver for successful cases. See [the test notes](./BACKEND.md#tests).

**Suggested tests** — Start with [API examples](#s10). Each test should have a specific expected outcome.

- Unit test hues 8 and 9 with full saturation and brightness. Expect red then orange. Test V=54 and V=55 with green hue. Inspect white then green.
- Give _dedupe concentric rectangles and _pick_nine nine equal areas plus an outlier. Verify larger box selection and outlier removal. Shuffle a grid and check row-major output.
- Test glare, low light, tilted faces, distractors and multiple devices. Record exact sticker accuracy, whole-face accuracy and fallback frequency separately.
- Send invalid nonempty image bytes and omit a multipart field. Check 400 when decode returns None and 422 for the missing field. Compare batch and JSON behavior for repeated centers.
- Replay returned moves in an independent simulator or on a physical cube. Multiple valid paths exist. Check final state rather than requiring a particular string for every scramble.
- Deny camera permission, edit a center, switch tabs while uploading and click through both step boundaries. Check DOM and Network panels. Verify whether the prior solution is cleared after editing.
- On an isolated local instance, measure small and large frames separately. Track median and 95th-percentile latency, CPU, peak memory and health response times while increasing concurrency gradually.

### Debugging

In VS Code select the environment interpreter, launch the uvicorn module with main:app under the Python debugger without reload, then send one request. Inspect array shapes before expanding pixel buffers. Use browser developer tools for breakpoints in [app.js](./static/app.js). Avoid printing image contents.

Symptom | Likely cause | File | Function | How to debug
---|---|---|---|---
Module import fails | wrong interpreter or working directory | [main.py](./main.py#L5-L10) | module setup | compare selected interpreter and pip check
Port busy | existing server | [main.py](./main.py#L11-L11) | app registration | check health or choose --port 8001
Solver missing | caught import exception | [solver.py](./backend/cube/solver.py#L7-L10) | health | try importing kociemba in the same environment
Missing styles or unresponsive controls | missing static assets | [static mount](./main.py#L11-L12) | StaticFiles | check the two /static requests and deploy both files
Blank net | missing node or script exception | [draw](#fn-draw) | render | inspect container and console
Wrong crop | background or incomplete grid | [pipeline.py](./backend/vision/pipeline.py#L64-L72) | read_face | inspect boxes, method, ordered
White dominates | glare or dark mask | [colors.py](./backend/vision/colors.py#L63-L70) | rim_color | inspect votes, vs and ss
Missing preview | superseded scan | [sendFaceScan](#fn-sendfacescan) | navigate | check revision and selected face
422 despite correct totals | orientation or impossible state | [routes.py](./backend/api/routes.py#L85-L88) | solve_facelets | inspect six nine-letter groups and center positions
Steps seem wrong | viewpoint or cursor | [render](#fn-render) | advance | reset view and inspect frames[cursor]

[Back to Contents](#s2)

<a id="s18"></a>

## 18. Future architecture

<a id="upgrade-path"></a>

See the [upgrade path](./UPGRADE_PATH.md) for the proposed stages and release checks covering capture, recognition, validation and guided playback.

### Proposed only

```mermaid
flowchart LR
  Git --> CI[Tests and image build] --> Registry
  Registry --> App[Azure Container Apps replica]
  Browser --> HTTPS[HTTPS ingress] --> App
  App --> Metrics[Latency and error metrics]
  App --> Worker[Optional bounded compute pool]
```

1. Extend synthetic regression coverage with labeled photos. Add request limits, clear errors and a reproducible dependency set. The backend now separates vision, facelet conversion and HTTP handling. The separate JavaScript and CSS files already share one origin. A separate frontend deployment adds CORS and version coordination.
2. If containerizing, use Docker to build native dependencies in a build stage and test a small runtime image. CI/CD should run unit and HTTP checks, verify the solver inside the image, then require a release decision and allow rollback.
3. For managed hosting evaluate Azure Container Apps with HTTPS ingress and measured replica limits. A VM offers OS control but requires patching, isolation and certificate management. Nginx can terminate TLS and cap uploads on a VM. Avoid an extra proxy where managed ingress already meets requirements.
4. Monitor latency by endpoint, decode failures, fallback rate, worker saturation and memory without recording photos. Independent requests make horizontal scaling plausible. Validate per-replica memory and native behavior before increasing concurrency.
5. Improve accuracy using labeled examples before introducing calibration or perspective correction. Consider vectorized voting and optional previews before adding queues. A database, Kubernetes and separate network services have little justification without persistence or load requirements.

[Back to Contents](#s2)

<a id="s19"></a>

## 19. Interview preparation

### Beginner

1. **What does the app return?** A list of face turns with instructions for each step.
2. **Can I solve without a camera?** Yes. Paint the selected face or upload files.
3. **Why 54 letters?** Six faces each contain nine visible stickers.
4. **Does Next turn the cube?** It turns the displayed model. The user performs the turn.

### Intermediate

5. **Why two face orders?** One arranges the net and another defines the solver protocol.
6. **Why keep colors in arrays?** Each tile maps directly to one row-major index.
7. **How does painting work?** A delegated click reads the tile index and edits a copy of the selected face.
8. **What prevents a late scan overwriting an edit?** Revisions reject obsolete previews and confirmation is explicit.

### Advanced

9. **Why can health be green during a bad solve?** It checks import availability only.
10. **Can a 200 response contain an error?** The six-file route uses that convention when the solver is missing.
11. **Why does limiting width fail to bound peak memory?** The original image is decoded before resize and height is independent.
12. **What would you optimize first?** Measure decode, voting, overlay and search separately before picking a bottleneck.

### Architecture

13. **Why is FastAPI a good fit?** Typed JSON and file parameters, automatic docs and serving HTML support the five handlers and the static mount. The author's original selection rationale is unknown.
14. **What happens on restart?** In-flight work can fail. A loaded tab retains edits until reload and can retry.
15. **Why no database?** Every solve request includes its complete input.
16. **What would you redesign first?** Centralize validation and add tests covering both solve paths.

### Computer vision

17. **How are stickers found?** Merge edge and threshold masks, filter contours and order candidate rectangles.
18. **Why bilateral filtering?** It reduces local variation while preserving strong contrast boundaries.
19. **How are colors detected?** Blur the crop, sample a square ring and vote with HSV and channel rules.
20. **Why can a blank image still produce nine results?** The fallback constructs a grid even with no candidates.

### Algorithms and mathematics

21. **What does the center determine?** The letter for every sticker of that color.
22. **Why is counting insufficient?** A single flipped edge preserves counts and violates orientation constraints.
23. **What is pitch?** Median neighboring center spacing along an axis.
24. **Does the shortest solution always win?** The wrapper accepts the library result without proving minimality.

### Backend engineering

25. **What is ASGI here?** The interface through which Uvicorn invokes the application.
26. **Why multipart?** It carries named binary parts without encoding them into JSON.
27. **Does async make search parallel?** The synchronous solver call still occupies the executing thread.
28. **How do 400 and 422 differ here?** A length check raises 400. Request validation and caught search failures can give 422.

### System design

29. **What happens with multiple users?** Separate nets send independent requests to shared compute resources.
30. **How would you scale?** Bound load per process, measure it and add replicas when justified.
31. **What would you log?** Request ID, timing, status and detection method with no image payload.
32. **When would a queue help?** When measured compute times exceed interactive request budgets and clients can tolerate job polling.

### 30-second explanation

I built a browser workflow for describing a physical cube. You can scan faces or paint them manually. Python detects the sticker colors, and the browser maps them to 54 face letters using the centers. FastAPI passes that state to Kociemba and returns move instructions. The most important design choice is letting the user correct detection mistakes before solving.

### Two-minute technical explanation

Start by showing the face selector and editor. Each face has nine strings and the center is always at index four. The browser creates this state immediately, so a user can test the solver even without a camera. A camera frame goes through canvas into a JPEG. A file upload takes a shorter route. Both enter one FastAPI endpoint as multipart data.

On the server, OpenCV decodes the frame. It combines edges and local thresholding to find sticker-shaped outlines. Size and shape filters remove obvious distractions. A grid fallback supplies missing geometry, so the preview matters. The user needs a chance to spot a convincing but wrong answer. Color classification uses the outer portion of each sticker, with dark samples contributing less weight.

Now point to the centers. The program does not need to assume that white always means Up. It can read the Up center and translate every matching sticker into U. The browser sends all 54 letters in a fixed order. The solver package handles the search. The response includes a move list and a count. The screen highlights one instruction at a time.

The next engineering priorities are request limits, more consistent validation and measured CPU behavior. A successful request tells us the server processed a state. Only replaying the moves against the intended physical cube confirms the whole workflow.

### Five-minute architecture walkthrough

Use this timed demonstration with the [trace](#s13) and [worked net](#mapping).

- **0–1 minute · Show the boundary.** Open the home page and Network panel. Explain how Uvicorn imports main:app and serves the sibling HTML through a route. Point out the health request. Show where the 54 stickers are initialized and explain why refreshing the page loses edits. Contrast that array with the server's request-local dictionaries.
- **1–2 minutes · Follow a frame.** Show the upload control and the scan request. Sketch a 600×600×3 array, then a grayscale plane. Draw one square, its bounding box and its center. Explain how duplicate outlines arise, why larger boxes get priority and when the grid estimate takes over. Use a 100-pixel pitch to derive a 96-pixel target width.
- **2–3 minutes · Explain the vote.** Draw the ring around a sticker. Work through the normalized distance of 0.8. Compare a yellow pixel with green using G−R. Explain how three very dark votes can exceed one fully weighted vote. Show the preview, then paint a correction and inspect the count label. Explain how revisions reject late results.
- **3–4 minutes · Encode and solve.** Enter the four changed rows from the worked example. Read off the centers, show the first two groups of nine letters and inspect the request JSON. Demonstrate that totals can remain correct after a physically impossible edit. Describe the two search phases and why the application delegates them. Return to the valid example and step through U.
- **4–5 minutes · Defend the design.** Compare the six-image route with the interactive route. Explain their different unavailable-solver responses. Identify the original decode and synchronous solver call as resource risks. Finish with a proposed experiment measuring response latency and peak memory for increasing image sizes, then explain which results would justify process isolation or replicas.

[Back to Contents](#s2)

<a id="s20"></a>

## 20. Learning roadmap and glossary

### Rebuild in stages

1. Open [routes.py at health](./backend/api/routes.py#L25-L27). Learn imports, decorators and JSON. Rebuild a one-route server and check its response.
2. Pair [index](#fn-index) with [render](#fn-render). Learn DOM events and closures. Render a static net, then add painting and counts.
3. Implement [buildFaceletString](#fn-buildfaceletstring) independently before reading [build_facelets](#fn-build_facelets). Compare both using the one-turn example. Add a JSON solve handler and a stepper.
4. Learn arrays and color spaces. Write classify_pixel and rim_color against small constant images. Test thresholds before adding camera noise.
5. Practice sort_3x3 and _dedupe on paper. Add contour detection, grid fallback and an overlay. Connect scan_face and sendFaceScan only after image fixtures work.
6. Add camera capture last, test denial and overlapping requests, then compare both solving APIs. Rehearse a clean install before planning a deployment.

### Glossary

Term | Meaning in this project
---|---
[ASGI](#s10) | interface between the Python server and application
[Blob](#fn-snapshot) | binary data such as an encoded snapshot
[Callback](#fn-handle) | function invoked later by another operation
[Closure](#fn-orbit) | function retaining access to surrounding variables
[Contour](#fn-_candidate_boxes) | boundary traced through an image mask
[CORS](#s10) | browser rules about reading another origin's response
[DOM](#s9) | browser's live tree of page elements
[Facelet](#mapping) | one visible sticker on a cube piece
[Heuristic](#search) | estimate used to guide or reduce search
[HSV](#ring) | hue, saturation and value channels
[Mask](#ring) | array identifying pixels to keep
[Multipart](#scan) | HTTP format containing named parts
[Permutation](#search) | assignment of pieces to slots
[Pitch](#grid) | estimated spacing between neighboring sticker centers
[ROI](#fn-rim_color) | region of interest cropped for analysis
[Serialization](#s10) | conversion to a transferable representation such as JSON
[Virtual environment](#s15) | local interpreter environment with separate packages

### Understanding checklist

- [ ] Start the app and explain the two GET handlers.
- [ ] Trace an upload from browser event to nine labels.
- [ ] Derive a crop and determine whether a pixel lies in the ring.
- [ ] Encode the one-turn example without looking at the result.
- [ ] Explain a physically impossible state with correct counts.
- [ ] Distinguish app code from the external solver and proposed infrastructure.
- [ ] Reproduce a bad request and identify which layer rejects it.
- [ ] Find an affected guide link after moving a function.

Return to [technology references](#s4), [API examples](#s10) or the [function catalog](#s7).

[Back to Contents](#s2)
