// Script for the scrum board page: the site's fonts and styles, plus the board's own.
import "@fontsource/big-shoulders-display/latin-800";
import "@fontsource/atkinson-hyperlegible-next/400.css";
import "@fontsource/atkinson-hyperlegible-next/700.css";
import "@fontsource/ibm-plex-mono/latin-500";
import "./styles.css";
import "./board.css";

// Hovering or focusing a segment of the cargo manifest spotlights the matching cards on the board.
const board = document.getElementById("board");
const spot = (seg) => {
  board.classList.toggle("spotting", Boolean(seg));
  for (const cell of board.querySelectorAll(".cell")) {
    const hit = seg && cell.dataset.status === seg.dataset.status && (!seg.dataset.lane || cell.dataset.lane === seg.dataset.lane);
    cell.classList.toggle("spot", Boolean(hit));
  }
};
for (const seg of document.querySelectorAll(".manifest .seg")) {
  for (const [on, off] of [["pointerenter", "pointerleave"], ["focus", "blur"]]) {
    seg.addEventListener(on, () => spot(seg));
    seg.addEventListener(off, () => spot(null));
  }
  // The board sits below the charts, so a click also brings the spotlit cards into view.
  seg.addEventListener("click", () => {
    spot(seg);
    const motion = matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
    board.querySelector(".cell.spot")?.scrollIntoView({ behavior: motion, block: "center" });
  });
}
