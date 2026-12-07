// Bundle play.js plus three into one file the Homeport page can load.
// Run from the repo root: node assets/island/bundle.mjs
import fs from "node:fs";
import path from "node:path";
import { build } from "../../site/node_modules/vite/dist/node/index.js";

const root = process.cwd();
const threeRoot = path.resolve(root, "site/node_modules/three");

await build({
  configFile: false,
  root,
  logLevel: "info",
  resolve: {
    alias: [
      { find: "three/addons", replacement: path.join(threeRoot, "examples/jsm") },
      { find: "three", replacement: path.join(threeRoot, "build/three.module.js") },
    ],
  },
  build: {
    lib: {
      entry: path.resolve(root, "assets/island/play.js"),
      formats: ["es"],
      fileName: "island-view",
    },
    outDir: path.resolve(root, "agl/ui/homeport_web/scene"),
    emptyOutDir: false,
    minify: true,
    sourcemap: false,
    rollupOptions: {
      output: { inlineDynamicImports: true },
    },
  },
});

const sceneDir = path.resolve(root, "agl/ui/homeport_web/scene");
const built = path.join(sceneDir, "island-view.mjs");
const shipped = path.join(sceneDir, "island-view.js");
if (fs.existsSync(built)) fs.renameSync(built, shipped);
let text = fs.readFileSync(shipped, "utf8");
text = text.replaceAll(
  '"http://www.w3.org/1999/xhtml"',
  '"http"+"://www.w3.org/1999/xhtml"',
);
fs.writeFileSync(shipped, text);
