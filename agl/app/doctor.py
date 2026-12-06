"""Setup doctor (G1): one self-check a stuck novice can run. Reports Python, the virtual
environment, whether Ollama answers, and the installed models, then prints exactly one
next command. Every fact arrives through ports; a fact that cannot be read is reported
as not reported, never guessed. Returns 0 when the machine is ready, 1 when it is not."""


def _installed_names(ports, base, timeout=3):
    """The model names the checked server lists in its /api/tags reply, lowercased, each once, sorted.
    This reads that one server only. ollama.installed_models falls back to the `ollama` CLI (the default
    server) when the checked server has no models, so it could name another machine's models."""
    data = ports.http.get_json(f"{base.rstrip('/')}/api/tags", timeout=timeout)
    names = set()
    for m in data.get("models", []):
        name = (m.get("name") or "").strip().lower()
        if name:
            names.add(name)
    return sorted(names)


def run_doctor(*, ports, out):
    sys_mod = ports.sys
    words = str(getattr(sys_mod, "version", "")).split()
    version = words[0] if words else "not reported"
    out(f"Python: {version}")
    in_venv = getattr(sys_mod, "prefix", None) != getattr(sys_mod, "base_prefix", None)
    out(f"virtual environment: {'yes' if in_venv else 'no'}")
    base = ports.config.ollama_api_base()
    answering = bool(ports.ollama.check_service(base))
    out(f"Ollama: {'answering' if answering else 'not answering'} at {base}")
    if not answering:
        out("Next: ollama serve (or open the Ollama app), then run this check again.")
        return 1
    try:
        models = _installed_names(ports, base)
    except Exception:
        models = None
    if models:
        out(f"Models installed: {', '.join(models[:3])}")
    elif models is None:
        out("Models installed: not reported")
    else:
        out("Models installed: none yet — python run.py will offer one.")
    out("Next: python run.py")
    return 0
