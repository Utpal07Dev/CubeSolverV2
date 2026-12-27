# Rubik's Cube Solver

**Live Demo:** [cubesolverv2.onrender.com](https://cubesolverv2.onrender.com)

Scan a 3×3 cube with your camera, upload photos or enter stickers manually. Review the colors, then follow a verified solution on a draggable 3D cube or unfolded net.

[Frontend guide](./FRONTEND.md) · [Backend guide](./BACKEND.md) · [Project guide](./PROJECT_GUIDE.md) · [Upgrade roadmap](./UPGRADE_PATH.md)

## Technical Architecture & Vision Pipeline

The application processes user-uploaded or live-captured webcam frames through a custom OpenCV pipeline before routing the normalized state to Kociemba's algorithm.

**1. Contour-Based Facelet Detection**
OpenCV finds sticker candidates in each captured image.
* It applies a bilateral filter to smooth textures and lighting glares while preserving hard edges.
* It combines Canny edge detection with Adaptive Thresholding to find geometric boundaries.
* Filters check area, polygon shape (four to six vertices), aspect ratio and fill.
* The pipeline removes duplicates, trims extra candidates by size and estimates a grid if fewer than nine remain. Check the annotated image before confirming.

**2. Color Extraction & Classification**
Once the 9 facelets are isolated, the system extracts the color data to rebuild the digital state:
* The region of interest (ROI) for each facelet is converted from BGR to the HSV (Hue, Saturation, Value) color space to better handle variations in room lighting and shadows.
* The classifier votes over a square ring within each patch, with a fallback for empty masks.
* The pixels are passed through tuned heuristic thresholds to classify them into one of the 6 standard Rubik's Cube colors (White, Yellow, Green, Blue, Red, Orange).

**3. Kociemba Resolution & Frontend State Management**
The editor checks color totals and the encoder checks center uniqueness. For a scrambled cube, the browser sends 54 face letters to FastAPI. Kociemba returns a move sequence without a shortest-path guarantee. The player simulates every move and checks the final state before showing the instructions.

## Tech Stack

* **Backend:** Python 3, FastAPI, Uvicorn (ASGI web server)
* **Computer Vision:** OpenCV (`opencv-python-headless` for server deployment), NumPy
* **Solver Logic:** `kociemba` (Two-Phase algorithm)
* **Frontend** — [HTML](./index.html), [CSS 3D transforms](./static/styles.css) and [vanilla JavaScript with Web Animations](./static/app.js)
* **Hosting:** Render (Web Service deployment)

## Local Development Setup

From the repository root in an activated Python virtual environment, run the following.

```bash
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
```

Open [the local app](http://127.0.0.1:8000/) and choose **Try a scramble → Solve cube** to test without a camera.
