"""Face ordering, working resolution and OpenCV annotation colors."""

FACE_ORDER = ["U", "R", "F", "D", "L", "B"]
WORK_WIDTH = 640

# Color mapping for annotations (BGR format for OpenCV)
COLOR_BGR = {
    "white": (220, 220, 220),
    "yellow": (0, 230, 255),
    "green": (0, 255, 128),
    "blue": (255, 100, 0),
    "red": (30, 30, 240),
    "orange": (0, 140, 255),
}
