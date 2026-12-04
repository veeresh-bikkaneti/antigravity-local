// Our own stage icons (MIT, like the rest of the repo), for stages that have no cleared logo.
// One mark per stop, shared by the hologram, the strip and the guide cards, so they always match.
import { logoUrl } from "./scene/logos.js";

const PATHS = {
  install: "M12 3v11M7 10l5 5 5-5M4 20h16",
  env: "M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9",
  server: "M4 4h16v6H4zM4 14h16v6H4zM7 7h1M7 17h1M12 7h5M12 17h5",
  model: "M7 7h10v10H7zM10 10h4v4h-4zM9 3v4M15 3v4M9 17v4M15 17v4M3 9h4M3 15h4M17 9h4M17 15h4",
  launch: "M12 3c3.5 2.5 5 6 5 10l-2 3H9l-2-3c0-4 1.5-7.5 5-10zM12 9v2M9 16l-3 4M15 16l3 4M12 18v3",
};

export const isIcon = (mark) => mark.startsWith("icon:");

export function iconSvg(mark) {
  const d = PATHS[mark.slice(5)];
  if (!d) throw new Error(`No stage icon called ${mark}`);
  return `<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 24 24"><path d="${d}" fill="none" stroke="#5FE3D6" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
}

export const markHtml = (mark) => (isIcon(mark) ? iconSvg(mark) : `<img src="${logoUrl(mark)}" alt="">`);
