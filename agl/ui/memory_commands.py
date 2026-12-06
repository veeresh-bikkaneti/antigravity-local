"""The memory CLI commands: the orchestration and the printing for index, search, status, wiki and sync.

Platform objects never come in by import. memory.py builds a Ports object from its own paths and the
platform adapters, and every command takes it, so this module imports only app, core and the renderers.
"""
import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from agl.app import memory as app_memory
from agl.core import memory as core_memory
from agl.ui import memory_cli


@dataclass(frozen=True)
class Ports:
    """Paths and adapters for one command run. memory.py builds it when the command runs."""
    db_path: Path
    wiki_dir: Path
    repo_root: Path                       # where the index and graphify run: the project under --project
    project_root: Any                     # None unless --project
    open_store: Callable[[Path], Any]     # (db_path) -> store
    make_embedder: Callable[[], Any]      # () -> embedder with .mode and .fell_back
    make_indexer: Callable[[Any, Any], Any]  # (store, embedder) -> object with index_all(force, keep_vectors)
    recover: Callable[..., Any]           # memory_store.recover(db_path, first, retry, on_corrupt)
    move_error: type                      # memory_store.MoveAsideError
    db_error: type                        # memory_store.DatabaseError
    graphify: Callable[[Path], tuple]     # graphify_sync.update(cwd) -> (outcome, text)
    max_limit: int


def _positive_limit(value: str, max_limit: int) -> int:
    return core_memory._positive_limit(value, max_limit)


def _add_index(sub):
    p = sub.add_parser("index", help="Index or re-index repository memory")
    p.add_argument("--force", action="store_true", help="Force re-indexing of all files")
    p.add_argument("--keep-vectors", action="store_true",
                   help="Leave unchanged files as they are, even when another embedding backend is in use")


def _add_search(sub, max_limit):
    p = sub.add_parser("search", help="Hybrid BM25 + Vector search across memory")
    p.add_argument("query", type=str, help="Search query string")
    p.add_argument("--limit", type=lambda v: _positive_limit(v, max_limit), default=5,
                   help=f"Number of results, 1-{max_limit} (default: 5; larger values are capped)")
    p.add_argument("--json", action="store_true", help="Output results in JSON format")


def parse_args(argv, max_limit):
    """The memory CLI arguments; argv None means sys.argv[1:]."""
    parser = argparse.ArgumentParser(description="Homeport Embedded Hybrid Memory Engine")
    parser.add_argument("--project", metavar="PATH",
                        help="index this project into <PATH>/.agl/memory instead of this repo")
    sub = parser.add_subparsers(dest="command", required=True)
    _add_index(sub)
    _add_search(sub, max_limit)
    sub.add_parser("status", help="Show memory store status and statistics")
    p_wiki = sub.add_parser("wiki", help="Read or list canonical LLMWiki topic pages")
    p_wiki.add_argument("topic", nargs="?", default=None, help="Topic name to display")
    sub.add_parser("sync", help="Synchronize both Graphify AST and SQLite memory store")
    return parser.parse_args(argv)


def _run_index(p, force, embedder, keep_vectors=False):
    """Index; if the DB file is corrupt, move it aside to .bak and rebuild from scratch."""
    def once(forced, keep):
        return p.make_indexer(p.open_store(p.db_path), embedder).index_all(force=forced, keep_vectors=keep)

    try:
        return p.recover(p.db_path, lambda: once(force, keep_vectors), lambda: once(True, False),
                         memory_cli.render_index_corrupt)
    except p.move_error as oe:
        sys.exit(f"[!] Could not move the corrupt index aside ({oe}). Close other memory.py or serve.py processes and retry.")


def index(args, p):
    memory_cli.render_index_header()
    embedder = p.make_embedder()
    memory_cli.render_index_backend(embedder.mode)
    stats = _run_index(p, args.force, embedder, getattr(args, "keep_vectors", False))
    memory_cli.render_index_done(stats, p.db_path)


def search(args, p):
    if not p.db_path.exists():
        memory_cli.render_no_index()
        sys.exit(1)
    embedder = p.make_embedder()
    try:
        results = app_memory.search(args.query, args.limit, store=p.open_store(p.db_path), embedder=embedder)
    except p.db_error as e:
        memory_cli.render_search_unreadable(str(e))
        sys.exit(1)
    if args.json:
        return memory_cli.render_search_json(results)
    memory_cli.render_search_header(args.query, embedder.mode)
    if not results:
        return memory_cli.render_search_empty()
    memory_cli.render_search_results(results)


def status(args, p):
    embedder = p.make_embedder()
    memory_cli.render_status_header(p.db_path, embedder.mode)
    if not p.db_path.exists():
        return memory_cli.render_status_uninitialized()
    memory_cli.render_status_size(p.db_path.stat().st_size / 1024)
    try:
        counts = app_memory.status(p.open_store(p.db_path))
    except p.db_error as e:
        memory_cli.render_status_unreadable(str(e))
        sys.exit(1)
    memory_cli.render_status_counts(*counts)


def wiki(args, p):
    """View or list canonical LLMWiki pages."""
    if not p.wiki_dir.is_dir():
        return memory_cli.render_wiki_missing_dir(p.wiki_dir)
    if not args.topic:
        return memory_cli.render_wiki_list(app_memory.wiki_entries(p.wiki_dir))
    target = app_memory.find_wiki_page(p.wiki_dir, args.topic)
    if target is None:
        memory_cli.render_wiki_not_found(args.topic, p.wiki_dir)
        sys.exit(1)
    memory_cli.render_wiki_page(target.stem.upper(), target.name, target.read_text(encoding="utf-8"))


def sync(args, p):
    """Dual-sync: Update Graphify AST graph + SQLite memory store in one step."""
    memory_cli.render_sync_header()
    memory_cli.render_sync_memory_done(_run_index(p, True, p.make_embedder()))
    memory_cli.render_sync_graphify(*p.graphify(p.repo_root))


def run(args, p):
    """Run the command named by args.command with these ports."""
    handlers = {"index": index, "search": search, "status": status, "wiki": wiki, "sync": sync}
    handlers[args.command](args, p)
