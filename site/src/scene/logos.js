// Draws the symbol tile and the hologram card for each stop onto plain canvases.
export const INK = "#dffcf8";
export const GLOW = "#5fe3d6";

export const logoUrl = (mark) => (mark === "homeport" ? "brand/homeport-mark.svg" : `brand/logos/${mark}.svg`);

const load = (src) => new Promise((done) => {
  const img = new Image();
  img.onload = () => done(img);
  img.onerror = () => done(null); // a missing logo leaves a gap, never a broken scene
  img.src = src;
});

const CELLS = {
  1: [[48, 48, 160]],
  2: [[24, 74, 100], [132, 74, 100]],
  3: [[78, 26, 100], [24, 132, 100], [132, 132, 100]],
  4: [[28, 28, 96], [132, 28, 96], [28, 132, 96], [132, 132, 96]],
};

function sheet(width, height) {
  const cv = document.createElement("canvas");
  cv.width = width; cv.height = height;
  return [cv, cv.getContext("2d")];
}
function box(c, x, y, w, h, r, fill) {
  c.beginPath(); c.roundRect(x, y, w, h, r);
  c.fillStyle = fill; c.fill();
  c.lineWidth = 5; c.strokeStyle = GLOW; c.stroke();
}
function chip(c, name, x, y, size) {
  box(c, x, y + size * 0.28, size, size * 0.44, 8, "rgba(95, 227, 214, .18)");
  let px = size * 0.26;
  do { c.font = `700 ${px--}px sans-serif`; } while (c.measureText(name).width > size * 0.9 && px > 8);
  c.fillStyle = INK; c.textAlign = "center"; c.textBaseline = "middle";
  c.fillText(name, x + size / 2, y + size / 2);
  c.textAlign = "left"; c.textBaseline = "alphabetic";
}

export async function iconTile(stop) {
  const [cv, c] = sheet(256, 256);
  box(c, 8, 8, 240, 240, 36, "rgba(10, 30, 34, .92)");
  const images = await Promise.all(stop.logos.map((m) => (m.startsWith("txt:") ? null : load(logoUrl(m)))));
  stop.logos.forEach((mark, i) => {
    const [x, y, size] = CELLS[stop.logos.length][i];
    if (mark.startsWith("txt:")) chip(c, mark.slice(4), x, y, size);
    else if (images[i]) c.drawImage(images[i], x, y, size, size);
  });
  return cv;
}

export function cardFace(stop, i, tile) {
  const [cv, c] = sheet(640, 256);
  box(c, 6, 6, 628, 244, 22, "rgba(12, 60, 66, .88)");
  c.drawImage(tile, 26, 28, 200, 200);
  c.fillStyle = GLOW; c.font = "500 28px monospace"; c.fillText(`STOP ${String(i + 1).padStart(2, "0")}`, 250, 70);
  c.fillStyle = INK; c.font = "600 44px sans-serif"; c.fillText(stop.name, 250, 124, 370);
  c.fillStyle = "rgba(223, 252, 248, .82)"; c.font = "400 25px sans-serif";
  let line = "", y = 168;
  for (const word of stop.line.split(" ")) {
    if (line && c.measureText(`${line} ${word}`).width > 360) { c.fillText(line, 250, y); line = word; y += 30; }
    else line = line ? `${line} ${word}` : word;
  }
  c.fillText(line, 250, y);
  return cv;
}

/** One name chip drawn on its own canvas: the top face of the 3D name tiles the hero pulls. */
export function chipTile(name) {
  const [cv, c] = sheet(512, 320);
  box(c, 10, 10, 492, 300, 40, "rgba(10, 34, 40, .96)");
  let px = 92;
  do { c.font = `700 ${px--}px sans-serif`; } while (c.measureText(name).width > 430 && px > 20);
  c.fillStyle = INK; c.textAlign = "center"; c.textBaseline = "middle";
  c.fillText(name, 256, 168);
  return cv;
}
