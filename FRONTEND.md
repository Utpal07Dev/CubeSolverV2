# CubeSolver frontend

The browser takes a cube from **Scan** through **Review** to **Solve**. FastAPI serves the page at the application root and the stylesheet and script under `/static`. No Node build, CDN or new runtime dependency is required.

## Where to edit

| File | Responsibility |
| --- | --- |
| [index.html](./index.html) | Page structure, labels, accessibility attributes and control IDs |
| [static/styles.css](./static/styles.css) | Liquid glass theme, layout, controls, 3D layers and responsive rules |
| [static/app.js](./static/app.js) | Sticker model, rendering, camera, HTTP requests, playback and events |

The [deferred script](./index.html#L7-L8) reads the controls after HTML parsing. Keep button IDs in sync with the [event handler](./static/app.js#L398-L505). Use the FastAPI URL to preview changes. Opening the HTML directly bypasses both the asset mount and API routes.

## Run and explore

From the repository root with the [Python environment configured](./PROJECT_GUIDE.md#s15), run the following in PowerShell.

```powershell
.\.venv\Scripts\python.exe -B -m uvicorn main:app --reload
```

Open [localhost](http://127.0.0.1:8000/). Choose **Try a scramble → Solve cube**. Read the highlighted move, turn the physical face as if looking directly at it and press **Next**. Choose **Show net** to inspect hidden faces. The example uses the fixed scramble `R U F2 L B D' R2 U'` from solved.

Use **New cube** before scanning your own cube. The initial 3D example is illustrative. The editor starts with solved defaults, and a single edit marks a face as entered. Check all 54 stickers before solving. Refreshing discards the session.

## Design decisions

| Area | Behavior | Reason |
| --- | --- | --- |
| Layout | Dark ink on translucent panels, violet primary actions and a pastel backdrop | Keep the six saturated sticker colors distinct from surrounding controls |
| Responsive layout | Side by side above 820 px, visual first on smaller screens | Keep the camera and editor usable on a phone |
| Editing | Select a face in the unfolded net, choose a lettered swatch, then paint in the enlarged grid | Small net tiles serve as selectors. The enlarged grid gives more room for touch |
| Motion | CSS 3D transforms for view rotation, Web Animations for forward turns | The 2D view shares the same snapshots. Reduced motion skips animated turns |
| Accessibility | Native buttons, keyboard view controls, visible focus, named stickers and live status | Users can operate the cube without dragging or distinguishing swatches by hue alone |

### Liquid glass

The [stylesheet](./static/styles.css#L1-L63) draws overlapping gradient arcs behind the workspace. The `--glass`, `--rim` and `--lift` variables control translucency, highlights and depth. Backdrop blur affects the background behind the panels. The photo, video and stickers retain their original colors. No remote stylesheet or CDN is required.

When blur is unavailable the panels become more opaque. Browsers that report a preference for reduced transparency use solid panels and hide the gradient backdrop. Check both modes after changing the color palette.

### Scan orientation

The six face labels are Up, Right, Front, Down, Left and Back. Keep Up at the top of side photos. Put Back above the Up photo and Front above the Down photo. The square camera guide is visual. The full captured frame or uploaded file goes to the server. Confirm the annotated preview only after checking its labels. A fallback grid can produce nine guesses on a blank photo.

## State and data flow

```mermaid
flowchart LR
    Capture --> ScanAPI["POST /api/scan-face"]
    ScanAPI --> Preview
    Preview -->|Confirm| State
    Editor --> State
    State -->|Counts and centers| Encode
    Encode -->|Scrambled| Solver["POST /api/solve-facelets"]
    Encode -->|Already solved| Player
    Solver --> Replay
    Replay -->|Verified| Player
    Replay -->|Mismatch| Editor
```

- **Input** lives in a flat array of 54 colors. Face number `f` and tile number `i` use offset `9*f+i`. Both start at zero. Each face is read row by row. The center at offset 4 defines that face's color.
- **Editing** saves up to 100 prior states. Rotation rearranges one photo's nine stickers. It does not turn neighboring strips. Changes invalidate playback. Undo can also restore the previous cube after loading the demo or starting over.
- **Requests** carry a local revision token. A later capture, navigation or edit invalidates the earlier result. The server can still finish its request. Leaving Scan stops the active stream. Camera access needs permission on localhost or HTTPS.
- **Solving** requires nine of each color and six distinct centers. The browser skips the network for a solved input. For a scramble, the solver returns moves. Only a replay ending in a solved encoding opens the player. A legal state can still represent a misread photograph.

See the [API contracts](./PROJECT_GUIDE.md#s10), [function catalog](./PROJECT_GUIDE.md#s7) and [orientation example](./PROJECT_GUIDE.md#mapping).

## How a turn works

Each sticker has a position and an outward normal. At a corner, three stickers share the same position. Their normals distinguish them. Coordinates use positive x to the right, y upward and z toward the viewer.

For a front turn, select positions with z equal to 1. A clockwise quarter turn maps `(x,y,z)` to `(y,-x,z)` for both the position and normal. The front top-left corner moves to the top-right. Looking up the resulting pair gives the destination sticker. The same rule cycles the axes for other faces and flips direction for negative normals.

The player keeps a snapshot after each turn. At cursor 0 it shows the input and highlights the first instruction. A chip jumps to the instant before its turn. Back and Replay restore snapshots. Next and timed playback animate the arriving layer from its previous angle. Orbiting changes the viewpoint alone. **Done** means all steps were displayed. The app cannot observe the physical turns.

## Regression checklist

| Exercise | Expected outcome |
| --- | --- |
| Deny camera permission, then upload an image | Manual input and upload remain available |
| Throttle a scan and switch faces before it returns | The new face has no stale preview |
| Confirm a face, rotate it four times, then undo | Four rotations restore the starting grid. Undo restores the third rotation |
| Repaint one sticker a different color | Two counts flag the imbalance and Solve is disabled until corrected |
| Change the cube during a delayed solve | The old solution never opens |
| Play the example, step back, jump, switch views and replay | The same cursor always yields the same colors |
| Enable reduced motion and operate with Tab and Enter | Turns update immediately and keyboard controls stay reachable |
| Resize to 360, 768 and 1440 px | No page-level horizontal overflow. Only the move strip scrolls sideways |

## Remaining work

The scanner has no per-sticker confidence or live quality score. A dark rim can still classify as white. The standard palette displays that label as white. Physical camera accuracy, screen reader behavior and touch gestures on real devices need separate verification. See the [upgrade path](./UPGRADE_PATH.md) for proposed improvements.
