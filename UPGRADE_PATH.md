# CubeSolverV2 upgrade path

**Proposed roadmap** · [Current implementation](./PROJECT_GUIDE.md) · [Deployment options](./PROJECT_GUIDE.md#s18)

```mermaid
flowchart LR
    A[Guided capture] --> B[Check quality and rectify face]
    B --> C[Sample nine stickers]
    C --> D[Calibrate across six faces]
    D --> E[Review and edit]
    E --> F{Legal cube?}
    F -->|No| E
    F -->|Yes| G[Kociemba]
    G --> H[Verify by replay]
    H -->|Solved| I[Guided playback]
```

Keep FastAPI, OpenCV, NumPy, Kociemba and the same-origin browser app for the first releases. The goal is a correct solve with few corrections. Measure how often a whole cube is right on the first try, since even one mistaken sticker can spoil a solve. The stages below describe future work. See [current frontend](./PROJECT_GUIDE.md#s9), [vision](./PROJECT_GUIDE.md#s11) and [solver](./PROJECT_GUIDE.md#s12) for today's behavior.

## Frontend design and interaction

**Implementation status** — The interface uses a light liquid-glass theme and includes Scan, Review, Solve, a draggable CSS 3D cube, a 2D net, undo, scan confirmation and verified move playback. See [FRONTEND.md](./FRONTEND.md) for the shipped behavior and checks. The original design targets below remain proposals where they differ, including the dark theme, confidence flags, photo crops and automatic capture.

Start the visual redesign in stage 1. The [interface](./index.html) now loads a separate [stylesheet](./static/styles.css) and [browser script](./static/app.js). Give each task its own screen so the camera, editable cube or moving cube can fill the available space. Keep progress visible across **Scan → Review → Solve**. Let users return to a completed step without losing their work.

### Visual direction

Keep the graphite background and bright cube colors. Use a subtle pool of light behind the cube, softly beveled stickers and dark seams so the turning layer is easy to follow. Keep the camera feed and sampled colors free of decorative filters. Reserve the existing green accent for the primary action. Mark selected stickers with a double outline and uncertain ones with a numbered flag.

Use a bold system typeface for the next instruction, a monospaced face for moves such as **R′** and **R2**, and a consistent 8 px spacing scale. Show a white swatch for a standard cube. Preserve the existing black-rim mapping as a clearly labeled option with a black sample and the word “White”.

### Screen layouts

| Screen | Main visual | Interaction |
|---|---|---|
| Scan | Live camera with four corner guides and a small cube showing which face points up | Tap a face thumbnail to revisit it. After capture, compare the detected grid with the photo and confirm or retake. Offer Upload and Enter manually before asking for camera access. |
| Review | Unfolded cube with a linked close-up of the selected face | Tap a flagged sticker to see its original crop and suggested colors. Choose a labeled swatch, undo a change or jump to the next flagged sticker. Show counts such as “Blue 8/9” as edits happen. |
| Solve | Large cube with a highlighted layer and a curved direction arrow | Preview the next turn, play it, then pause by default so the user can catch up. Offer autoplay, a tappable move strip, reset view and a 2D toggle. |

**Desktop playback sketch**

```text
 CubeSolver                 Scan ✓     Review ✓     Solve

 ┌──────────────────────────────┐    Move 3 of 18
 │                 Reset view   │
 │                              │    R′   Right face
 │       Interactive cube       │    Turn 90° counterclockwise
 │        + turn arrow          │    looking at the right face.
 │                              │
 │  Front F  ·  Up U     2D/3D  │    Back   Play turn   Next
 └──────────────────────────────┘
       R     U    [R′]    U′    F2    L    D′    …
```

**Phone layout** — Put the current instruction above the visual and pin the primary controls within thumb reach below it. Let the move strip scroll horizontally and keep the active move in view. In Review, use the full net for navigation and enlarge one 3×3 face for editing. Keep rotation and zoom gestures inside the cube viewport so the surrounding page still scrolls.

### Feedback and accessibility

- Show “Finding stickers…” during a scan. On failure, keep the photo and offer one specific fix. If camera access fails, keep upload and manual entry available.
- Animate a confirmed face shrinking into its progress tile. With reduced motion, update the tile immediately and show static before/after turn diagrams. Announce confirmations and errors to screen readers.
- Provide visible keyboard focus, labeled sticker positions, optional color letters and touch targets at least 44 × 44 CSS pixels for editing and playback. Provide buttons for every gesture.
- End playback with “All moves shown” and ask whether the physical cube matches. Offer replay or a return to Review if it differs.

### Frontend delivery and checks

1. **Stage 1** — Extract shared styles and screen components. Prototype all three screens with a fixed scramble and the existing 2D net. Test the flow before connecting the new scanner.
2. **Stages 3–4** — Connect the capture guides, review flags and correction history as the backend starts returning geometry and color evidence.
3. **Stage 5** — Add verified playback, then 3D. Keep the 2D player available if WebGL fails.

**Release check** — At 360 px, 768 px and 1440 px widths, finish a solve without page-level horizontal scrolling or controls covering the cube. Repeat with keyboard only, reduced motion and camera permission denied. Verify that switching views preserves the exact move and that returning to Review preserves corrections.

## 1. Establish a baseline and protect edits

- Build a small consented test set of complete six-face sessions. Include stickerless and stickered cubes, warm and cool lighting, glare, tilt, busy backgrounds and frames with no cube. Label orientation, sticker colors and expected state by hand. Split by physical cube and capture session so near-identical frames stay together. Keep photos out of production logs.
- Record sticker accuracy, exact faces, exact cubes before edits, rescan rate, corrections per cube and 95th percentile scan time on named hardware. Count rejected first attempts as misses in first-pass accuracy. Report red/orange and white/yellow mistakes separately.
- In [the browser](./static/app.js), bind each capture to its intended face and revision before any asynchronous work. Discard results superseded by edits, resets or newer captures. Invalidate old solutions on edits and ignore stale solve responses.
- **Release check** — Delay a U scan, switch to R and repaint U. Neither face should change when the old response arrives. Repeat with a reset and with two scans finishing out of order.

## 2. Give both solve routes one backend contract

**Implemented** — [main.py](./main.py) now assembles the app. [Backend modules](./BACKEND.md) separate HTTP handling, vision, batch validation and solving. [Regression tests](./tests/test_backend.py) cover both solve routes and both detector paths.

**Remaining work** — Pin a tested dependency set, limit upload bytes and decoded dimensions, make annotated previews optional and run CPU-heavy work outside the async event loop with bounded concurrency. Keep health checks responsive during concurrent scans.

Use one validator for both [solve routes](./PROJECT_GUIDE.md#s10). Check length, alphabet, nine of each letter and canonical centers. Decode the 12 edges and 8 corners, check each appears once, then check edge flips, corner twists and matching permutation parity. Return stable error codes with implicated positions where known. A parity failure alone cannot identify the wrong sticker. Distinguish invalid input from an unavailable solver and return zero turns for an already solved cube.

**Release check** — Test both routes with the same solved and scrambled states, a single flipped edge, a twisted corner and two swapped edges. Test corrupt and oversized images, missing solver and unexpected server errors. Preserve existing clients or version incompatible responses.

## 3. Guide capture and verify the grid

Build a mobile flow with six progress tiles, a framing overlay, a top-edge orientation cue, and a review screen with Rotate, Retake and Confirm. Let users paint manually throughout. Choose front and up at the start. For F, R, B and L keep U above the face. For U put B at the top of the image and for D put F at the top. Store faces by name and serialize in URFDLB order regardless of capture order.

1. Check blur, clipped highlights and face size. Give a specific retry hint such as “Tilt away from the lamp.”
2. Fit a face quadrilateral from the outline or sticker grid. Score spacing and alignment, then warp a reliable quadrilateral to a square and sample nine inset regions in row-major order.
3. When geometry is weak, let the user align four corners or retake. Show the actual sampled regions on the preview. Treat the existing grid fallback as a candidate requiring review.

**Release check** — Use asymmetric scrambles to catch mirrored or rotated faces. Blank frames and clutter must never auto-confirm. Compare exact-face accuracy and retries against stage 1 before enabling automatic acceptance.

## 4. Recognize colors across all six faces

Keep the [current HSV classifier](./PROJECT_GUIDE.md#s11) as a baseline. Add a scan response containing nine ordered sample summaries, grid quality and warnings alongside existing fields. Keep the summaries in browser memory. Send all 54 together for a stateless classification pass once the six centers are available.

- Compare robust median Lab colors from inset patches with the existing rim samples. Exclude reflections and dark borders, and flag patches with too few usable pixels. Check center separation before using centers as session-specific color references.
- Rank each sample by distance to the six centers. Flag small gaps between the two best matches and large distances from every center. Tune thresholds on development sessions. A distance gap is a ranking signal, not a probability.
- Show uncertain stickers first with their two likely colors, text labels and a photo crop. Preserve manual choices. If testing a nine-per-color assignment, show proposed changes for confirmation. Correct counts alone cannot establish a legal cube or prove the scan matches reality.

**Release check** — Compare both methods on untouched sessions. Ship calibration if it improves exact-cube accuracy without increasing confidently wrong scans. Report sample counts, retries and latency alongside the result.

## 5. Make every move visible and reversible

Split browser code into capture, state, API, turn simulation and rendering modules. Keep an immutable starting state and a list of parsed turns. Precompute the state after each move using sticker permutations. At position k show the state after k completed turns and highlight the next turn. Back, Next, Replay and scrubbing all read the same snapshots.

> **Move 3 of 18 · R′**  
> Look directly at the right face. Turn it 90° counterclockwise. Keep the original front facing you.

Start with the existing 2D net, highlighting the moving layer and affected strips. Evaluate Three.js for a rotatable 3D view with a curved arrow, a fixed front/up reference, reset view, speed controls and reduced motion. Camera orbit must leave cube state unchanged. Explain that a plain letter means clockwise viewed face-on, a prime reverses it and 2 means a half turn. Label progress as instructions followed by the user. Kociemba supplies a move sequence with no beginner-method stage labels.

**Release check** — Test all 18 basic turns against known examples, move/inverse pairs, four quarter turns and backtracking to the initial state. Replay every returned solution to a solved state before displaying it. Verify the physical instructions on an asymmetric scramble.

**Delivery order** — Ship stages 1–3 as the first usable upgrade. Once stage 2 defines the state contract, the 2D player can progress independently of camera work using manually entered cubes. Add 3D after replay passes. Revisit learned detection only if labeled failures show where geometry or calibration still falls short.
