// Step data, declared once. Never re-declare it anywhere else; scripts/check-steps.mjs fails the build if you do.
//
// STEPS: the ten stops of the hologram, in setup order. Used by src/scene/, and the strip
// under it in site/index.html. `logos` names a file in public/brand/logos/,
// "homeport" is our own mark, and "txt:Name" draws a name chip for a brand with no logo file.
export const STEPS = [
  { key: "install", name: "Install", line: "Python, Git and Ollama on your PC", logos: ["txt:Python", "git", "txt:Ollama"], logo3d: "icon:install" },
  { key: "clone", name: "Clone and run", line: "Clone from GitHub, then run the launcher", logos: ["txt:GitHub", "txt:Python"], logo3d: "git" },
  { key: "env", name: "Environment", line: "Step 1 of 5: Python venv and packages", logos: ["txt:Python"], logo3d: "icon:env" },
  { key: "server", name: "Server", line: "Step 2 of 5: Ollama answers on :11434", logos: ["txt:Ollama"], logo3d: "icon:server" },
  { key: "homeport", name: "Homeport", line: "The live page about your model opens", logos: ["homeport"], logo3d: "homeport" },
  { key: "pick", name: "Model", line: "Step 3 of 5: pick a model, download only on y", logos: ["txt:Ollama", "txt:Hugging Face"], logo3d: "icon:model" },
  { key: "context", name: "Context", line: "Step 4 of 5: window check, optional 16K copy", logos: ["context"], logo3d: "context" },
  { key: "launch", name: "Launch", line: "Step 5 of 5: built-in shell, pi, opencode, codex or Claude Code", logos: ["txt:pi", "txt:opencode", "txt:Claude", "txt:Codex"], logo3d: "icon:launch" },
  { key: "onejob", name: "One job", line: "The agent writes index.html, and it is checked", logos: ["html5"], logo3d: "html5" },
  { key: "apps", name: "Coding apps", line: "VS Code, Continue, Antigravity's terminal or your own code", logos: ["txt:VS Code", "txt:Continue", "txt:Antigravity", "code"], logo3d: "code" },
];
