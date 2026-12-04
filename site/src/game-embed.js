// Click-to-play embed for the home #game card. Nothing loads before the click:
// the poster stays (with reduced motion, no-3d, or any other state) until the
// player presses Play, then the real game page (game/?embed=1) replaces it.
const TITLE = "The zero-to-coding game";

export function initGameEmbed() {
  const box = document.querySelector("[data-game-embed]");
  if (!box) return;
  const play = box.querySelector("[data-game-play]");
  play.addEventListener("click", () => {
    const frame = document.createElement("iframe");
    frame.className = "game-frame";
    frame.title = TITLE;
    frame.loading = "lazy";
    frame.src = "game/?embed=1";
    box.replaceChildren(frame);
    // bring the whole card under the sticky bar, then move focus without scrolling again
    const show = () => box.scrollIntoView({ block: "start", behavior: "instant" });
    frame.focus({ preventScroll: true });
    show();
    frame.addEventListener("load", () => {
      frame.contentDocument?.getElementById("stage")?.focus({ preventScroll: true });
      requestAnimationFrame(show);
    }, { once: true });
  });
}
