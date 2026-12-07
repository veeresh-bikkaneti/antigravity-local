"""The search page at /: plain HTML plus the script that calls /api/search. Pure string building.

The page's one script and its one style block are hashed here, from the same strings the page is built from, so the
Content-Security-Policy names exactly the bytes that are served. Change either string and the hash follows.
"""
import base64
import hashlib
import html
from pathlib import Path

STYLE = """body{font:16px system-ui;max-width:46rem;margin:2rem auto;padding:0 1rem}
input{width:75%;padding:.5rem}pre{white-space:pre-wrap;background:#f4f4f4;padding:.6rem;border-radius:6px}"""
SCRIPT = """f.onsubmit=async e=>{e.preventDefault();out.textContent='...';
const r=await fetch('/api/search?q='+encodeURIComponent(q.value));const j=await r.json();
out.textContent='';(j.results||[]).forEach(x=>{const h=document.createElement('h4');
h.textContent=x.path+' (L'+x.start_line+'-'+x.end_line+')';const p=document.createElement('pre');
p.textContent=x.content.slice(0,600);out.append(h,p)});if(!(j.results||[]).length)out.textContent=j.error||'No results.'};"""


def _source(text):
    """A CSP source expression for an inline element's exact text."""
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii") + "'"


# Only this page's own script and style may run. No 'unsafe-inline', no eval, no other origin.
CSP = (f"default-src 'none'; script-src {_source(SCRIPT)}; style-src {_source(STYLE)}; connect-src 'self'; "
       "base-uri 'none'; form-action 'self'; frame-ancestors 'none'")

PAGE = """<!doctype html><meta charset="utf-8"><title>Memory search</title>
<style>%(style)s</style>
<h1>Memory search</h1>
<p><b>This is not chat.</b> It looks up notes in this project's memory and shows what it finds. Nothing here talks to your model.
To chat, run <code>python run.py</code> and use the <code>You &gt;</code> prompt in your terminal, or open
<a href="http://127.0.0.1:11436/">Homeport</a> (its address is printed in the terminal if it is not 11436).</p>
<p>Search the memory fabric. Backend: <b>%(backend)s</b>.</p>
<form id=f><input id=q placeholder="search the notes, e.g. hardware offloading" autofocus> <button>Search</button></form>
<div id=out></div>
<h3>Diagrams</h3><ul>%(diagrams)s</ul>
<script>%(script)s</script>"""


def index_page(backend, diagram_names):
    """The search page for the embedding backend in use, with a link to each diagram file name."""
    links = "".join(
        f'<li><a href="/diagrams/{html.escape(name)}">{html.escape(Path(name).stem)}</a></li>'
        for name in diagram_names)
    return PAGE % {"style": STYLE, "script": SCRIPT, "backend": html.escape(backend), "diagrams": links}
