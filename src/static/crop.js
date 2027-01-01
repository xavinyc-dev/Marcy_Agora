// Preview a new profile picture and choose which part to keep.
//
// Nothing is uploaded or cut here. This only draws a preview and fills in three
// hidden form fields (x, y, zoom). The server does the real cut with the same
// rule, in framing() in src/photos.py. Without this script the upload still
// works and keeps the middle.
(() => {
  const file = document.getElementById("picture");
  const box = document.getElementById("framing");
  const note = document.getElementById("preview-note");
  const large = document.getElementById("preview");
  const small = document.getElementById("preview-small");
  const slider = document.getElementById("zoom-slider");
  const status = document.getElementById("preview-status");
  const form = file.form;
  const STEP = 0.05; // one button or key press moves 5% of the preview
  const MAX_BYTES = 5 * 1024 * 1024;

  let image = null; // the chosen picture, already turned upright
  let x = 0.5, y = 0.5, zoom = 1;
  let latest = 0; // so a slow earlier file can't replace a newer one

  const clamp = (value, low, high) => Math.min(Math.max(value, low), high);
  // The width of the square being kept, in the picture's own pixels.
  const side = () => Math.min(image.width, image.height) / zoom;

  function draw() {
    const size = side();
    for (const canvas of [large, small]) {
      const pen = canvas.getContext("2d");
      pen.fillStyle = "white"; // see-through areas are saved as white
      pen.fillRect(0, 0, canvas.width, canvas.height);
      pen.drawImage(image, (image.width - size) * x, (image.height - size) * y,
        size, size, 0, 0, canvas.width, canvas.height);
    }
    form.elements.x.value = x;
    form.elements.y.value = y;
    form.elements.zoom.value = zoom;
    slider.value = zoom;
  }

  // Move the picture by a share of the preview: right and down are positive.
  // Moving the picture right shows more of its left side, so x goes down.
  function move(across, down) {
    if (!image) return;
    const size = side();
    const spareX = image.width - size, spareY = image.height - size;
    if (spareX > 0) x = clamp(x - across * size / spareX, 0, 1);
    if (spareY > 0) y = clamp(y - down * size / spareY, 0, 1);
    draw();
  }

  // Zoom, keeping whatever is in the middle of the preview in the middle.
  function setZoom(value) {
    if (!image) return;
    const before = side();
    const middleX = (image.width - before) * x + before / 2;
    const middleY = (image.height - before) * y + before / 2;
    zoom = clamp(value, 1, Number(slider.max));
    const size = side();
    if (image.width > size) x = clamp((middleX - size / 2) / (image.width - size), 0, 1);
    if (image.height > size) y = clamp((middleY - size / 2) / (image.height - size), 0, 1);
    draw();
  }

  function reset() {
    x = 0.5; y = 0.5; zoom = 1;
    if (image) draw();
  }

  // Both messages are live regions, so screen readers speak new text.
  function say(problem, progress = "") {
    note.textContent = problem;
    status.textContent = progress;
  }

  // Start a preview of whatever file is chosen now.
  async function choose() {
    const turn = ++latest;
    if (image) image.close(); // free the memory the last picture used
    image = null;
    box.hidden = true;
    say("");
    reset();
    form.elements.x.value = x;
    form.elements.y.value = y;
    form.elements.zoom.value = zoom;
    const chosen = file.files[0];
    if (!chosen) return;
    if (chosen.size > MAX_BYTES) {
      say("That file is over 5 MB. Choose a smaller one.");
      return;
    }
    try {
      // "from-image" turns sideways phone photos upright, as the server does.
      const decoded = await createImageBitmap(chosen, { imageOrientation: "from-image" });
      if (turn !== latest) {
        decoded.close();
        return;
      }
      image = decoded;
      box.hidden = false;
      draw();
      say("", "Preview ready. Move or zoom it, then upload.");
    } catch {
      if (turn === latest)
        say("This file can't be previewed. Check that it is a JPEG, PNG or WebP picture. If it is, you can still upload it and the middle will be kept.");
    }
  }

  file.addEventListener("change", choose);
  // A file can already be chosen: picked before this script loaded, or put back
  // by the browser after Back.
  if (file.files.length) choose();
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) choose();
  });

  slider.addEventListener("input", () => setZoom(Number(slider.value)));
  for (const button of box.querySelectorAll("[data-zoom]"))
    button.addEventListener("click", () => setZoom(zoom + Number(button.dataset.zoom)));
  for (const button of box.querySelectorAll("[data-move]")) {
    const [across, down] = button.dataset.move.split(",").map(Number);
    button.addEventListener("click", () => move(across * STEP, down * STEP));
  }
  document.getElementById("reset").addEventListener("click", reset);

  large.addEventListener("keydown", (event) => {
    const arrows = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    if (event.ctrlKey || event.metaKey || event.altKey) return; // leave browser shortcuts alone
    if (arrows[event.key]) move(arrows[event.key][0] * STEP, arrows[event.key][1] * STEP);
    else if (event.key === "+" || event.key === "=") setZoom(zoom + 0.25);
    else if (event.key === "-") setZoom(zoom - 0.25);
    else return;
    event.preventDefault(); // don't also scroll the page
  });

  // Dragging with a mouse or one finger moves; two fingers pinch to zoom.
  const pointers = new Map();
  const apart = () => {
    const [a, b] = [...pointers.values()];
    return Math.hypot(a.x - b.x, a.y - b.y);
  };
  large.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return; // not a right or middle click
    large.setPointerCapture(event.pointerId);
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
  });
  large.addEventListener("pointermove", (event) => {
    const last = pointers.get(event.pointerId);
    if (!last) return;
    if (event.buttons === 0) { // let go without us being told, e.g. by a menu
      pointers.delete(event.pointerId);
      return;
    }
    const spread = pointers.size === 2 ? apart() : 0;
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    if (pointers.size === 1)
      move((event.clientX - last.x) / large.clientWidth, (event.clientY - last.y) / large.clientHeight);
    else if (pointers.size === 2 && spread > 0)
      setZoom(zoom * apart() / spread);
  });
  for (const end of ["pointerup", "pointercancel", "lostpointercapture"])
    large.addEventListener(end, (event) => pointers.delete(event.pointerId));
})();
