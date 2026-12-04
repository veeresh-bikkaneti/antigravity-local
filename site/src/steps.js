// Step data, declared once. Never re-declare it anywhere else; scripts/check-steps.mjs fails the build if you do.
//
// STEPS: the ten stops of the hologram, in setup order. Used by src/scene/, the stack readout
// and the hero labels in site/index.html. `logos` names a file in public/brand/logos/,
// "homeport" is our own mark, and "txt:Name" draws a name chip for a brand with no logo file.
// `logo3d` is the ONE logo the hero pulls for this stop in the 3D scene: a mark name, or "txt:Name" for a chip.
export const STEPS = [
  { key: "install", name: "Install", line: "Python, Git and Ollama on your PC", logos: ["txt:Python", "git", "txt:Ollama"], logo3d: "git" },
  { key: "clone", name: "Clone and run", line: "Clone from GitHub, then python run.py", logos: ["txt:GitHub", "txt:Python"], logo3d: "txt:GitHub" },
  { key: "env", name: "Environment", line: "Stage 1 of 5: Python venv and packages", logos: ["txt:Python"], logo3d: "txt:Python" },
  { key: "server", name: "Server", line: "Stage 2 of 5: Ollama answers on :11434", logos: ["txt:Ollama"], logo3d: "txt:Ollama" },
  { key: "homeport", name: "Homeport", line: "The live page about your model opens", logos: ["homeport"], logo3d: "homeport" },
  { key: "pick", name: "Model", line: "Stage 3 of 5: pick a model, download only on y", logos: ["txt:Ollama", "txt:Hugging Face"], logo3d: "txt:Hugging Face" },
  { key: "context", name: "Context", line: "Stage 4 of 5: window check, optional 16K copy", logos: ["context"], logo3d: "context" },
  { key: "launch", name: "Launch", line: "Stage 5 of 5: built-in shell, pi, opencode, codex or Claude Code", logos: ["txt:pi", "txt:opencode", "txt:Claude", "txt:Codex"], logo3d: "txt:>_" },
  { key: "onejob", name: "One job", line: "The agent writes index.html, and it is checked", logos: ["html5"], logo3d: "html5" },
  { key: "apps", name: "Coding apps", line: "VS Code, Continue, Antigravity's terminal or your own code", logos: ["txt:VS Code", "txt:Continue", "txt:Antigravity", "code"], logo3d: "code" },
];

// GUIDE: the eight written guide steps, in guide order. The game checkpoints follow these.
export const GUIDE = [
  { key: "ollama", name: "Install Ollama", short: "Ollama", plate: "OLLAMA", anchor: "ollama" },
  { key: "model", name: "Choose a model", short: "Qwen model", plate: "QWEN2.5-CODER:14B", anchor: "model" },
  { key: "repo", name: "Clone the repo and run setup", short: "Repo · run.bat", plate: "REPO · RUN.BAT", anchor: "repo" },
  { key: "app", name: "Use your model in a coding app", short: "Coding app", plate: "CODING APP · OLLAMA LAUNCH", anchor: "app" },
  { key: "venv", name: "Activate the virtual environment", short: "venv terminal", plate: "VENV · TERMINAL", anchor: "venv" },
  { key: "agent", name: "Chat with your agent", short: "Agent", plate: "HOMEPORT AGENT", anchor: "agent" },
  { key: "job", name: "Give it one job", short: "One job · Gate", plate: "HARNESS · POLICY GATE", anchor: "job" },
  { key: "editor", name: "Use it from your editor or the browser", short: "Editor", plate: "EDITOR </>", anchor: "editor" },
];
