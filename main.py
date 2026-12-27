"""Assemble the FastAPI application and serve the browser interface."""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.api.routes import router

app = FastAPI(title="Carbon Fiber Rubik's Cube Solver", version="1.0.0")
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)


@app.get("/")
def index():
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "index.html")
    if os.path.exists(path):
        return FileResponse(path)
    return {"message": "Place index.html next to main.py"}
