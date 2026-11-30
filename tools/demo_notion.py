"""A fictional Notion workspace, served on localhost, and real runs of fetch.sh against it.

The README images are built from what this module returns: the log fetch.sh
actually prints and the vault it actually writes. Nothing in them is typed in
by hand, so an image cannot show a log line or a note shape the script no
longer produces.

How it works: fetch.sh and lib/ are copied into a temporary folder (so no
mirror is ever written into the repo), and a `curl` shim first on PATH rewrites
https://api.notion.com to this module's local HTTP server before calling the
real curl. fetch.sh itself is not changed. Every name in the workspace is made
up; the ids are visibly fake.

Stdlib only. `python3 tools/demo_notion.py` prints the measured request counts
quoted in the README.
"""
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REPO = pathlib.Path(__file__).resolve().parent.parent

ROOT = "0a000000000040008000000000000001"
SWAP = "0a000000000040008000000000000002"
DB = "0a000000000040008000000000000003"
DS = "0a000000000040008000000000000004"
TOMATO = "0a000000000040008000000000000005"
BASIL = "0a000000000040008000000000000006"
GARLIC = "0a000000000040008000000000000007"
ROOT_URL = f"https://www.notion.so/Garden-Club-{ROOT}"

OLD = "2026-11-02T09:14:00.000Z"


def dashed(i):
    return f"{i[:8]}-{i[8:12]}-{i[12:16]}-{i[16:20]}-{i[20:]}"


def rt(text, **annotations):
    return {"type": "text", "plain_text": text, "annotations": annotations}


def mention(page_id, text):
    return {"type": "mention", "plain_text": text, "mention": {"type": "page", "page": {"id": page_id}}}


def block(kind, i, **body):
    return {"object": "block", "id": f"0b00000000004000800000000000{i:04d}", "type": kind,
            "has_children": False, kind: body}


def title_prop(text):
    return {"id": "title", "type": "title", "title": [rt(text)]}


PAGES = {
    ROOT: {"title": "Garden Club", "parent": {"type": "workspace", "workspace": True}, "blocks": [
        block("paragraph", 1, rich_text=[rt("Shared notes for the community garden. Seed packets are traded at "),
                                         mention(SWAP, "Seed Swap 2027"), rt(".")]),
        block("heading_2", 2, rich_text=[rt("This season")]),
        # A child page or database block has the id of the page or database it holds.
        {**block("child_page", 3, title="Seed Swap 2027"), "id": dashed(SWAP)},
        {**block("child_database", 4, title="Plantings"), "id": dashed(DB)},
    ]},
    SWAP: {"title": "Seed Swap 2027", "parent": {"type": "page_id", "page_id": ROOT}, "blocks": [
        block("paragraph", 11, rich_text=[rt("First Saturday of March, in the tool shed.")]),
        block("to_do", 12, rich_text=[rt("Book the long tables")], checked=True),
        block("to_do", 13, rich_text=[rt("Print seed labels")], checked=False),
    ]},
}

ROWS = {
    TOMATO: ("Tomatoes", "Bed 3", "Growing", "2026-04-12", [
        block("paragraph", 21, rich_text=[rt("Staked on day one. Seeds came from "), mention(SWAP, "Seed Swap 2027"),
                                          rt(".")]),
        block("to_do", 22, rich_text=[rt("Pinch out side shoots")], checked=True),
        block("to_do", 23, rich_text=[rt("Feed with "), rt("comfrey tea", bold=True), rt(" every two weeks")],
              checked=False),
    ]),
    BASIL: ("Basil", "Bed 1", "Growing", "2026-05-03", [
        block("paragraph", 31, rich_text=[rt("Planted between the tomatoes to keep pests off.")]),
    ]),
    GARLIC: ("Garlic", "Bed 2", "Harvested", "2025-10-20", [
        block("paragraph", 41, rich_text=[rt("Lifted in July, drying in the shed.")]),
    ]),
}

SCHEMA = {
    "Name": {"id": "title", "type": "title", "title": {}},
    "Bed": {"type": "select", "select": {"options": [{"name": "Bed 1"}, {"name": "Bed 2"}, {"name": "Bed 3"}]}},
    "Status": {"type": "status", "status": {"options": [{"name": "Growing"}, {"name": "Harvested"}]}},
    "Planted": {"type": "date", "date": {}},
    "Seeds from": {"type": "relation", "relation": {"database_id": DB}},
    "Photo": {"type": "files", "files": {}},
}


class Workspace:
    """The API's view of the fictional pages; `edited` and `trashed` are mutable between runs."""

    def __init__(self):
        self.edited = {i: OLD for i in [ROOT, SWAP, DB, TOMATO, BASIL, GARLIC]}
        self.trashed = set()
        self.requests = []

    def page(self, i):
        common = {"object": "page", "id": dashed(i), "last_edited_time": self.edited[i],
                  "in_trash": i in self.trashed, "archived": False, "is_archived": False}
        if i in PAGES:
            return {**common, "parent": PAGES[i]["parent"], "properties": {"title": title_prop(PAGES[i]["title"])}}
        name, bed, status, planted, _ = ROWS[i]
        props = {
            "Name": title_prop(name),
            "Bed": {"type": "select", "select": {"name": bed}},
            "Status": {"type": "status", "status": {"name": status}},
            "Planted": {"type": "date", "date": {"start": planted}},
            "Seeds from": {"type": "relation", "relation": [{"id": dashed(SWAP)}] if i == TOMATO else []},
            "Photo": {"type": "files", "files": [
                {"name": "bed-3.jpg", "type": "file",
                 "file": {"url": "https://prod-files-secure.example/bed-3.jpg?X-Amz-Expires=3600"}}
            ] if i == TOMATO else []},
        }
        return {**common, "parent": {"type": "data_source_id", "data_source_id": dashed(DS),
                                     "database_id": dashed(DB)}, "properties": props}

    def blocks(self, i):
        return PAGES[i]["blocks"] if i in PAGES else ROWS[i][4]

    def database(self):
        return {"object": "database", "id": dashed(DB), "title": [rt("Plantings")],
                "last_edited_time": self.edited[DB], "in_trash": False, "archived": False,
                "parent": {"type": "page_id", "page_id": dashed(ROOT)},
                "data_sources": [{"id": dashed(DS), "name": "Plantings"}]}

    def search(self):
        # Like Notion, search and database queries leave trashed pages out.
        hits = [self.page(i) for i in [ROOT, SWAP, TOMATO, BASIL, GARLIC] if i not in self.trashed]
        return sorted(hits, key=lambda p: p["last_edited_time"], reverse=True)

    def answer(self, method, path):
        """(status, body) for one API call, or 404 like Notion for anything else."""
        self.requests.append(f"{method} {path}")
        parts = path.split("?")[0].strip("/").split("/")[1:]   # drop "v1"
        nid = parts[1].replace("-", "") if len(parts) > 1 else ""
        if parts[:1] == ["pages"] and (nid in PAGES or nid in ROWS):
            return 200, self.page(nid)
        if parts[:1] == ["databases"] and nid == DB:
            return 200, self.database()
        if parts == ["data_sources", dashed(DS)] or parts == ["data_sources", DS]:
            return 200, {"object": "data_source", "id": dashed(DS), "title": [rt("Plantings")],
                         "parent": {"type": "database_id", "database_id": dashed(DB)}, "properties": SCHEMA}
        if parts[:1] == ["data_sources"] and parts[-1:] == ["query"]:
            return 200, {"results": [self.page(i) for i in ROWS if i not in self.trashed], "has_more": False,
                         "next_cursor": None}
        if parts[:1] == ["blocks"] and parts[-1:] == ["children"] and (nid in PAGES or nid in ROWS):
            return 200, {"results": self.blocks(nid), "has_more": False, "next_cursor": None}
        if parts == ["search"]:
            return 200, {"results": self.search(), "has_more": False, "next_cursor": None}
        return 404, {"object": "error", "code": "object_not_found", "message": "Not found"}


def serve(ws):
    class Handler(BaseHTTPRequestHandler):
        def _reply(self):
            length = int(self.headers.get("Content-Length") or 0)
            self.rfile.read(length)
            status, body = ws.answer(self.command, self.path)
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = _reply

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class Demo:
    """A copy of the tool in a temp dir, wired to a local fake of the Notion API."""

    def __init__(self):
        self.ws = Workspace()
        self.server = serve(self.ws)
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="notion-demo-"))
        self.app = self.tmp / "Notion-to-Obsidian"
        self.app.mkdir()
        shutil.copy2(REPO / "fetch.sh", self.app / "fetch.sh")
        shutil.copy2(REPO / "config.json", self.app / "config.json")
        shutil.copytree(REPO / "lib", self.app / "lib")
        shim = self.tmp / "bin"
        shim.mkdir()
        real = shutil.which("curl")
        port = self.server.server_address[1]
        (shim / "curl").write_text(
            "#!/usr/bin/env bash\nargs=()\nfor a in \"$@\"; do\n"
            f"  args+=(\"${{a/https:\\/\\/api.notion.com/http://127.0.0.1:{port}}}\")\ndone\n"
            f"exec {real} \"${{args[@]}}\"\n")
        (shim / "curl").chmod(0o755)
        self.env = {**os.environ, "PATH": f"{shim}:{os.environ['PATH']}", "NOTION_TOKEN": "ntn_demo",
                    "DEBUG": "false", "TMPDIR": str(self.tmp)}

    def run(self, *args):
        """Run fetch.sh; return (stderr lines with the progress lines a TTY would erase, request count)."""
        before = len(self.ws.requests)
        proc = subprocess.run(["bash", str(self.app / "fetch.sh"), *args], cwd=self.app, env=self.env,
                              capture_output=True, text=True, timeout=120)
        if proc.returncode != 0:
            raise SystemExit(f"fetch.sh exited {proc.returncode}\n{proc.stderr}")
        spinner = tuple("⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏")
        lines = [ln for ln in proc.stderr.splitlines() if not ln.startswith(spinner)]
        return lines, len(self.ws.requests) - before

    def vault(self, name):
        return self.app / "mirrors" / name / "vault"

    def touch(self, page_id):
        self.ws.edited[page_id] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:00.000Z")

    def close(self):
        self.server.shutdown()
        shutil.rmtree(self.tmp, ignore_errors=True)


ARGS = ("--name", "garden", "--root", ROOT_URL)


if __name__ == "__main__":
    demo = Demo()
    try:
        _, full = demo.run(*ARGS)
        _, idle = demo.run(*ARGS)
        demo.touch(TOMATO)
        _, one = demo.run(*ARGS)
        print(f"first run (full crawl):        {full} API requests")
        print(f"second run, nothing changed:   {idle} API requests")
        print(f"third run, one row edited:     {one} API requests")
        notes = sorted(str(p.relative_to(demo.vault("garden"))) for p in demo.vault("garden").rglob("*.md"))
        print("vault:", *notes, sep="\n  ")
    finally:
        demo.close()
