"""The search page at /: plain HTML plus the script that calls /api/search. Pure string building."""
import html
from pathlib import Path

PAGE = """<!doctype html><meta charset="utf-8"><title>Memory search</title>
<style>body{font:16px system-ui;max-width:46rem;margin:2rem auto;padding:0 1rem}
input{width:75%%;padding:.5rem}pre{white-space:pre-wrap;background:#f4f4f4;padding:.6rem;border-radius:6px}</style>
<h1>Memory search</h1>
<p><b>This is not chat.</b> It looks up notes in this project's memory and shows what it finds. Nothing here talks to your model.
To chat, run <code>python run.py</code> and use the <code>You &gt;</code> prompt in your terminal, or open
<a href="http://127.0.0.1:11436/">Homeport</a> (its address is printed in the terminal if it is not 11436).</p>
<p>Search the memory fabric. Backend: <b>%(backend)s</b>.</p>
<form id=f><input id=q placeholder="search the notes, e.g. hardware offloading" autofocus> <button>Search</button></form>
<div id=out></div>
<h3>Diagrams</h3><ul>%(diagrams)s</ul>
<script>
f.onsubmit=async e=>{e.preventDefault();out.textContent='...';
const r=await fetch('/api/search?q='+encodeURIComponent(q.value));const j=await r.json();
out.textContent='';(j.results||[]).forEach(x=>{const h=document.createElement('h4');
h.textContent=x.path+' (L'+x.start_line+'-'+x.end_line+')';const p=document.createElement('pre');
p.textContent=x.content.slice(0,600);out.append(h,p)});if(!(j.results||[]).length)out.textContent=j.error||'No results.'};
</script>"""


def index_page(backend, diagram_names):
    """The search page for the embedding backend in use, with a link to each diagram file name."""
    links = "".join(
        f'<li><a href="/diagrams/{html.escape(name)}">{html.escape(Path(name).stem)}</a></li>'
        for name in diagram_names)
    return PAGE % {"backend": html.escape(backend), "diagrams": links}
