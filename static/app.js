"use strict";

// Cube conventions and session state
const order = "URFDLB";
const names = ["Up", "Right", "Front", "Down", "Left", "Back"];
const colors = ["white", "red", "green", "yellow", "orange", "blue"];
const palette = ["#fafaff", "#ff5357", "#38d693", "#ffdb45", "#ff9037", "#559fff"];
const rotations = [
  "rotateX(90deg)",
  "rotateY(90deg)",
  "",
  "rotateX(-90deg)",
  "rotateY(-90deg)",
  "rotateY(180deg)",
];
const ui = {};
for (const element of document.querySelectorAll("[id]")) ui[element.id] = element;
const video = document.querySelector("video"),
  photo = document.querySelector("img");
const solved = [];
for (const color of colors) for (let i = 0; i < 9; i++) solved.push(color);
let state = solved.slice(),
  seen = new Set(),
  historyStack = [];
let page = "scan",
  face = 0,
  brush = 0,
  revision = 0,
  pending = null;
let moves = [],
  frames = [],
  cursor = 0,
  timer = null,
  flat = false;
let yaw = -36,
  pitch = -26,
  drag = null;

// Surface coordinates use x right, y up and z toward the viewer.
const points = [],
  normals = [];
for (let f = 0; f < 6; f++) {
  for (let i = 0; i < 9; i++) {
    const x = (i % 3) - 1,
      y = 1 - Math.floor(i / 3);
    points.push(
      [
        [x, 1, -y],
        [1, y, -x],
        [x, y, 1],
        [x, -1, y],
        [-1, y, x],
        [-x, y, -1],
      ][f],
    );
  }
  normals.push(points[f * 9 + 4]);
}

function turn(input, move) {
  if (!/^[URFDLB]['2]?$/.test(move)) throw Error("Unknown turn");
  const normal = normals[order.indexOf(move[0])];
  const axis = normal.findIndex(nonzero);
  const a = (axis + 1) % 3,
    b = (axis + 2) % 3;
  const steps = move[1] === "2" ? 2 : move[1] === "'" ? 3 : 1;
  const result = input.slice();
  for (let i = 0; i < 54; i++) {
    if (points[i][axis] !== normal[axis]) continue;
    const p = points[i].slice(),
      n = normals[Math.floor(i / 9)].slice();
    for (let k = 0; k < steps; k++)
      for (const v of [p, n]) {
        [v[a], v[b]] = [normal[axis] * v[b], -normal[axis] * v[a]];
      }
    for (let j = 0; j < 54; j++) {
      if (String(normals[Math.floor(j / 9)]) === String(n) && String(points[j]) === String(p)) {
        result[j] = input[i];
        break;
      }
    }
  }
  return result;
}

function nonzero(value) {
  return value !== 0;
}

// DOM helpers and rendering
function button(parent, label, key, value) {
  const item = document.createElement("button");
  item.textContent = label;
  item.dataset[key] = value;
  parent.append(item);
  return item;
}

function orient() {
  ui.cube.style.transform = "rotateX(" + pitch + "deg) rotateY(" + yaw + "deg)";
}

function draw(container, data, f) {
  const panel = document.createElement("div");
  panel.className = "face";
  if (container === ui.net && page === "review" && f === face) panel.classList.add("selected");
  if (container === ui.cube)
    panel.style.transform = rotations[f] + " translateZ(calc(var(--size) / 2))";
  const target = container === ui.editor ? container : panel;
  if (target === panel) container.append(panel);
  for (let i = 0; i < 9; i++) {
    const color = data[f * 9 + i],
      label = names[f] + " sticker " + (i + 1) + ", " + color;
    let tile;
    if (page === "review") {
      tile = button(
        target,
        i === 4 ? order[f] : "",
        target === ui.editor ? "paint" : "face",
        target === ui.editor ? i : f,
      );
      tile.setAttribute("aria-label", target === ui.editor ? label : "Select " + label);
    } else {
      tile = document.createElement("span");
      target.append(tile);
      if (i === 4 && page === "solve") tile.textContent = order[f];
    }
    tile.className = "tile";
    tile.style.setProperty("--color", palette[colors.indexOf(color)]);
  }
}

function render() {
  const focus = document.activeElement;
  const focusKey = focus.dataset && Object.keys(focus.dataset)[0];
  const group = focus.closest("[id]")?.id;
  const scan = page === "scan",
    review = page === "review",
    playing = page === "solve";
  const media = scan && !!(video.srcObject || pending);
  const net = review || (playing && flat);
  ui.scan.hidden = !scan;
  ui.review.hidden = !review;
  ui.solvePanel.hidden = !playing;
  for (const id of ["scan", "review", "solve"])
    ui[id + "Tab"].setAttribute("aria-current", String(page === id));
  ui.solveTab.disabled = !frames.length;
  ui.media.hidden = !media;
  ui.net.hidden = !net;
  ui.cube.hidden = ui.viewControls.hidden = media || net;
  ui.demo.hidden = playing;
  ui.fresh.hidden = playing || !seen.size;
  ui.foot.textContent = net
    ? "U up · R right · F front · D down · L left · B back"
    : media
      ? "Only the captured image is sent for scanning."
      : "Drag the cube to explore all six faces.";
  ui.caption.textContent = review
    ? "Face map"
    : playing
      ? "After " + cursor + (cursor === 1 ? " turn" : " turns")
      : media
        ? names[face] + " face"
        : seen.size
          ? "Your cube"
          : "Example cube";
  ui.cube.replaceChildren();
  ui.net.replaceChildren();
  ui.editor.replaceChildren();
  let data = playing ? frames[cursor] : state;
  if (scan && !seen.size) data = sample;
  if (net) for (const f of [0, 4, 2, 1, 5, 3]) draw(ui.net, data, f);
  else if (!media) for (let f = 0; f < 6; f++) draw(ui.cube, data, f);
  orient();
  if (scan) {
    ui.progress.textContent = seen.size + " of 6 faces saved";
    ui.heading.textContent = "Scan the " + names[face].toLowerCase() + " face";
    ui.hint.textContent = pending
      ? "Check the marked colors before saving. " +
        (pending.method === "grid-fallback" ? "Grid estimated. Check alignment carefully." : "")
      : "Keep the " +
        (face === 0 ? "back" : face === 3 ? "front" : "up") +
        " face at the top edge. Fit all nine stickers inside the square.";
    ui.faces.replaceChildren();
    for (let f = 0; f < 6; f++) {
      const item = button(ui.faces, order[f] + (seen.has(f) ? " ✓" : ""), "face", f);
      item.classList.toggle("done", seen.has(f));
      item.setAttribute("aria-label", names[f] + (seen.has(f) ? ", saved" : ""));
      item.setAttribute("aria-pressed", String(f === face));
      item.classList.toggle("selected", f === face);
    }
    ui.input.hidden = !!pending;
    ui.preview.hidden = !pending;
    photo.hidden = !pending;
    ui.guide.hidden = video.hidden = !!pending;
    ui.camera.textContent = video.srcObject ? "Stop camera" : "Start camera";
    ui.capture.hidden = ui.stop.hidden = !video.srcObject;
  } else if (review) {
    ui.faceName.textContent = names[face];
    draw(ui.editor, state, face);
    ui.brushes.replaceChildren();
    const counts = [];
    for (let i = 0; i < 6; i++) {
      let count = 0;
      for (const color of state) if (color === colors[i]) count++;
      if (count !== 9) counts.push(colors[i] + " " + count + "/9");
      const item = button(ui.brushes, colors[i][0].toUpperCase(), "brush", i);
      item.setAttribute("aria-label", colors[i] + ", " + count + " stickers");
      item.setAttribute("aria-pressed", String(i === brush));
      item.style.setProperty("--color", palette[i]);
      item.classList.toggle("selected", i === brush);
    }
    ui.undo.disabled = !historyStack.length;
    ui.solve.disabled = !!counts.length;
    ui.counts.textContent = counts.length
      ? counts.join(" · ")
      : "9 of each color · " + seen.size + " faces entered. Check all remaining defaults.";
    if (!counts.length && seen.size === 6)
      ui.counts.textContent = "✓ All six colors have nine stickers.";
  } else {
    const m = moves[cursor];
    ui.position.textContent = m ? "Move " + (cursor + 1) + " of " + moves.length : "Complete";
    ui.move.textContent = m || (moves.length ? "Done" : "Solved");
    ui.instruction.textContent = m
      ? "Look at the " +
        names[order.indexOf(m[0])].toLowerCase() +
        " face. Turn " +
        (m[1] === "2" ? "180°" : m[1] === "'" ? "90° counterclockwise" : "90° clockwise") +
        ", then press Next."
      : moves.length
        ? "All moves shown. Does your cube match?"
        : "This cube is already solved.";
    ui.toggle.textContent = flat ? "Show 3D" : "Show net";
    ui.back.disabled = cursor === 0;
    ui.next.disabled = ui.play.disabled = !m;
    ui.play.textContent = timer ? "Pause" : "Play";
    ui.moves.replaceChildren();
    for (let i = 0; i < moves.length; i++) {
      const chip = button(ui.moves, moves[i], "jump", i);
      chip.setAttribute("aria-current", String(i === cursor));
      if (i === cursor)
        ui.moves.scrollLeft = chip.offsetLeft - ui.moves.offsetLeft - ui.moves.clientWidth / 2;
    }
  }
  if (!focus.isConnected && focusKey) {
    for (const item of document.querySelectorAll(
      "button[data-face],button[data-paint],button[data-brush],button[data-jump]",
    )) {
      if (item.closest("[id]")?.id === group && item.dataset[focusKey] === focus.dataset[focusKey])
        item.focus({ preventScroll: true });
    }
  }
}

// Navigation and session changes
function pause() {
  clearInterval(timer);
  timer = null;
}

function stopCamera() {
  if (video.srcObject) for (const track of video.srcObject.getTracks()) track.stop();
  video.srcObject = null;
}

function navigate(destination) {
  revision++;
  pending = null;
  photo.removeAttribute("src");
  pause();
  if (destination !== "scan") stopCamera();
  page = destination;
  ui.message.textContent = "";
  ui.solve.disabled = false;
  render();
}

function commit(values) {
  historyStack.push({ state, face, seen });
  if (historyStack.length > 100) historyStack.shift();
  state = state.slice();
  state.splice(face * 9, 9, ...values);
  seen = new Set(seen).add(face);
  frames = [];
  ui.message.textContent = "";
  revision++;
}

// Image capture and solver requests
async function sendFaceScan(blob, token) {
  if (token !== revision) return;
  ui.message.textContent = "Finding stickers…";
  try {
    const body = new FormData();
    body.append("file", blob, "face.jpg");
    const response = await fetch("/api/scan-face", { method: "POST", body });
    const data = await response.json();
    if (token !== revision) return;
    if (!response.ok) throw Error(data.detail || "Scan failed.");
    if (data.colors.length !== 9 || !data.annotated_image)
      throw Error("Incomplete scan. Retake this face.");
    for (const color of data.colors) if (!colors.includes(color)) throw Error("Unknown color.");
    pending = data;
    photo.src = data.annotated_image;
    ui.message.textContent = "";
    render();
  } catch (error) {
    if (token === revision)
      ui.message.textContent = error.message + " Try another image or enter manually.";
  }
}

function snapshot(blob) {
  sendFaceScan(blob, this.token);
}

function buildFaceletString(data) {
  const centers = [];
  for (let i = 4; i < 54; i += 9) centers.push(data[i]);
  if (new Set(centers).size !== 6) throw Error("Each center must be a different color.");
  let result = "";
  for (const color of data) result += order[centers.indexOf(color)];
  return result;
}

async function requestSolve() {
  const token = ++revision;
  ui.message.textContent = "Checking cube…";
  ui.solve.disabled = true;
  try {
    const facelets = buildFaceletString(state);
    const goal = buildFaceletString(solved);
    let turns = [];
    if (facelets !== goal) {
      const response = await fetch("/api/solve-facelets", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ facelets }),
      });
      const data = await response.json();
      if (token !== revision) return;
      if (!response.ok) throw Error(data.detail || "Solve failed.");
      turns = data.moves;
    }
    const replay = [state];
    for (const m of turns) replay.push(turn(replay.at(-1), m));
    if (buildFaceletString(replay.at(-1)) !== goal)
      throw Error("Solution failed replay verification.");
    frames = replay;
    moves = turns;
    cursor = 0;
    yaw = -36;
    pitch = -26;
    navigate("solve");
  } catch (error) {
    if (token === revision) {
      ui.message.textContent = error.message;
      ui.solve.disabled = false;
    }
  }
}

// Playback
// Animate the destination layer from its previous orientation.
function animateTurn(move) {
  if (flat || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const n = normals[order.indexOf(move[0])];
  const axis = n.findIndex(nonzero);
  const layer = document.createElement("div");
  layer.className = "turn-layer";
  const faces = Array.from(ui.cube.children);
  for (let f = 0; f < 6; f++) {
    const panel = faces[f],
      copy = panel.cloneNode(true);
    for (let i = 0; i < 9; i++) {
      const moving = points[9 * f + i][axis] === n[axis];
      (moving ? panel : copy).children[i].style.visibility = "hidden";
    }
    layer.append(copy);
  }
  ui.cube.append(layer);
  const degrees = move[1] === "2" ? 180 : move[1] === "'" ? 90 : -90;
  const from = "rotate3d(" + [n[0], -n[1], n[2]] + "," + degrees + "deg)";
  layer.animate([{ transform: from }, { transform: "none" }], {
    duration: 480,
    easing: "ease-in-out",
  });
}

function advance() {
  cursor = Math.min(cursor + 1, moves.length);
  if (cursor === moves.length) pause();
  render();
  animateTurn(moves[cursor - 1]);
}

// Control events and pointer interaction
async function handle(event) {
  const target = event.target.closest("button,input");
  if (!target || target.disabled) return;
  const id = target.id,
    d = target.dataset;
  if (event.type === "click" && (id === "file" || id === "speed")) return;
  if (id.endsWith("Tab")) return navigate(id.slice(0, -3));
  if (id === "manual") return navigate("review");
  if (id === "camera" && !video.srcObject) {
    ui.message.textContent = "";
    const token = ++revision;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
      });
      if (token !== revision) {
        for (const track of stream.getTracks()) track.stop();
        return;
      }
      video.srcObject = stream;
    } catch {
      if (token === revision)
        ui.message.textContent =
          "Camera unavailable. Allow access on localhost or HTTPS, upload a photo or enter manually.";
    }
  } else if (id === "camera" || id === "stop") {
    stopCamera();
    return navigate("scan");
  } else if (id === "upload") return ui.file.click();
  else if (id === "file") {
    const file = target.files[0];
    target.value = "";
    if (file) return sendFaceScan(file, ++revision);
  } else if (id === "capture") {
    if (!video.videoWidth) {
      ui.message.textContent = "Wait for the camera to start.";
      return;
    }
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0);
    canvas.toBlob(snapshot.bind({ token: ++revision }), "image/jpeg", 0.9);
    return;
  } else if (id === "confirm") {
    commit(pending.colors);
    for (let i = 1; i <= 6; i++)
      if (!seen.has((face + i) % 6)) {
        face = (face + i) % 6;
        break;
      }
    return navigate(seen.size === 6 ? "review" : "scan");
  } else if (id === "retake") return navigate("scan");
  else if ("face" in d) {
    face = Number(d.face);
    return navigate(page);
  } else if (id === "prevFace" || id === "nextFace")
    face = (face + (id === "prevFace" ? 5 : 1)) % 6;
  else if ("brush" in d) brush = Number(d.brush);
  else if ("paint" in d || id === "rotate") {
    const values = state.slice(face * 9, face * 9 + 9);
    if (id === "rotate") {
      const rotated = [];
      for (const i of [6, 3, 0, 7, 4, 1, 8, 5, 2]) rotated.push(values[i]);
      commit(rotated);
    } else {
      values[Number(d.paint)] = colors[brush];
      commit(values);
    }
  } else if (id === "undo") {
    ({ state, face, seen } = historyStack.pop());
    revision++;
    ui.message.textContent = "";
    frames = [];
  } else if (id === "demo" || id === "fresh") {
    if (historyStack.length > 99) historyStack.shift();
    historyStack.push({ state, face, seen });
    state = id === "demo" ? sample.slice() : solved.slice();
    seen = new Set(id === "demo" ? [0, 1, 2, 3, 4, 5] : []);
    frames = [];
    face = 0;
    stopCamera();
    return navigate(id === "demo" ? "review" : "scan");
  } else if (id === "solve") return requestSolve();
  else if (id === "toggle") flat = !flat;
  else if (id === "play") {
    if (timer) pause();
    else timer = setInterval(advance, Number(ui.speed.value) * 1000);
  } else if (id === "speed") {
    ui.seconds.value = ui.speed.value;
    if (timer) {
      pause();
      timer = setInterval(advance, Number(ui.speed.value) * 1000);
    }
  } else if (id === "left" || id === "right") yaw += id === "left" ? -90 : 90;
  else if (id === "up" || id === "down") pitch += id === "up" ? -45 : 45;
  else if (id === "home") {
    yaw = -36;
    pitch = -26;
  } else {
    pause();
    if (id === "next") return advance();
    if (id === "back") cursor--;
    if (id === "reset") cursor = 0;
    if ("jump" in d) cursor = Number(d.jump);
  }
  render();
}

function orbit(event) {
  if (event.type === "pointerdown") {
    ui.cube.setPointerCapture(event.pointerId);
    ui.cube.classList.add("dragging");
    drag = [event.clientX - yaw, event.clientY + pitch];
  } else if (event.type === "pointermove" && drag) {
    yaw = event.clientX - drag[0];
    pitch = drag[1] - event.clientY;
    orient();
  } else if (event.type === "lostpointercapture") {
    drag = null;
    ui.cube.classList.remove("dragging");
  }
}

// Startup
async function showHealth() {
  try {
    const response = await fetch("/api/health");
    const data = await response.json();
    ui.health.textContent = data.solver ? "● Solver ready" : "Solver unavailable";
    ui.health.classList.toggle("ready", data.solver);
  } catch {
    ui.health.textContent = "Offline";
  }
}
let sample = solved;
for (const move of ["R", "U", "F2", "L", "B", "D'", "R2", "U'"]) sample = turn(sample, move);
document.addEventListener("click", handle);
document.addEventListener("change", handle);
for (const type of ["pointerdown", "pointermove", "lostpointercapture"])
  ui.cube.addEventListener(type, orbit);
window.addEventListener("pagehide", stopCamera);
render();
showHealth();
