#!/usr/bin/env python3
"""Generate the README images in docs/images/ from a real run of fetch.sh.

    python3 tools/readme-svg.py

console.svg  the terminal after `./fetch.sh` mirrors a fictional workspace,
             next to the folder of notes that run wrote.
note.svg     one of those notes, its parts labelled.

Nothing here is typed in by hand: tools/demo_notion.py serves a made-up
workspace on localhost and runs the real fetch.sh against it, and these
pictures draw the lines it printed and the files it wrote. The icon colours
are read from lib/log.sh. So when the script's output changes, rerunning this
redraws it; an image cannot keep showing a log line or a note shape the
script no longer produces.

Two rules from the AImeter generators: fill= attributes rather than a <style>
block, because GitHub serves README SVGs through its image proxy into an <img>;
and every run of text sits at an explicit column with its own textLength, so
columns stay exact whatever monospace font the viewer has.
"""
import pathlib
import re
import sys
from xml.sax.saxutils import escape

sys.dont_write_bytecode = True   # no __pycache__ left in tools/
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import demo_notion  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parent.parent
IMAGES = REPO / "docs" / "images"

MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'DejaVu Sans Mono', monospace"
BG, CHROME, EDGE, HAIR, GROUND = "#17181c", "#1e2027", "#2a2c33", "#3a3d46", "#101114"
BODY, FAINT, LABEL, HEAD = "#c3c7cd", "#727783", "#9aa0aa", "#6c7280"
PROMPT, LINK, TITLE = "#7ba6cd", "#b48ead", "#e3e6ea"
# xterm's eight colours as log.sh uses them (C_BLUE, C_GREEN, ...).
ANSI = {"BLUE": "#5f87d7", "GREEN": "#5faf5f", "YELLOW": "#d7af5f", "RED": "#d75f5f",
        "MAGENTA": "#af87d7", "CYAN": "#5fafaf", "GREY": "#808080", "DIM": "#808080"}


def icon_colours():
    """{icon: colour} for log_info, log_ok, log_warn and log_error, as lib/log.sh defines them."""
    src = (REPO / "lib" / "log.sh").read_text()
    found = dict((icon, ANSI[c]) for c, icon in
                 re.findall(r'^log_\w+\(\)\s*\{\s*_emit "\$C_(\w+)[^"]*"\s+"(.)"', src, re.M))
    if set(found) != set("ℹ✓⚠✗"):
        raise SystemExit(f"lib/log.sh icons changed: {found}")
    return found


def cols(s):
    """Terminal columns: emoji take two."""
    return sum(2 if ord(ch) >= 0x1F000 else 1 for ch in s)


class Canvas:
    def __init__(self, w, h):
        self.w, self.h, self.out = w, h, []

    def run(self, x, y, s, fill=BODY, size=13.0, weight="normal"):
        """One run of text at x, stretched to exactly cols(s) monospace columns."""
        if s.strip():
            self.out.append(
                f'<text x="{x:.1f}" y="{y:.1f}" font-family="{MONO}" font-size="{size}" '
                f'font-weight="{weight}" textLength="{cols(s) * size * 0.6:.1f}" lengthAdjust="spacingAndGlyphs" '
                f'fill="{fill}" xml:space="preserve">{escape(s)}</text>')

    def runs(self, x, y, parts, size=13.0):
        """(text, colour[, weight]) parts laid end to end from column 0."""
        col = 0
        for part in parts:
            s, fill, weight = (part + ("normal",))[:3]
            self.run(x + col * size * 0.6, y, s, fill, size, weight)
            col += cols(s)

    def label(self, x, y, s, size=12, fill=LABEL, anchor="start", weight="normal"):
        self.out.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="{MONO}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}" fill="{fill}" xml:space="preserve">{escape(s)}</text>')

    def raw(self, s):
        self.out.append(s)

    def window(self, x, y, w, h, title):
        self.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{BG}"/>')
        self.raw(f'<path d="M{x} {y + 8}a8 8 0 0 1 8-8h{w - 16}a8 8 0 0 1 8 8v26H{x}z" fill="{CHROME}"/>')
        self.raw(f'<rect x="{x + 0.5}" y="{y + 0.5}" width="{w - 1}" height="{h - 1}" rx="8" fill="none" '
                 f'stroke="{EDGE}"/>')
        self.raw(f'<line x1="{x}" y1="{y + 34}" x2="{x + w}" y2="{y + 34}" stroke="{EDGE}"/>')
        self.label(x + 16, y + 22, title, 12, FAINT)

    def svg(self, aria):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{escape(aria)}">'
                + "".join(self.out) + "</svg>\n")


# ── console.svg ──────────────────────────────────────────────────────────────
def log_parts(line, icons):
    """A log line in the colours a terminal shows: the icon coloured, the message plain."""
    if not line:
        return []
    if line.startswith("━"):
        bar, label = line.split("  ")[0], line.split("  ")[1]
        return [(bar + "  ", ANSI["MAGENTA"]), (label, TITLE, "bold"), ("  " + bar, ANSI["MAGENTA"])]
    icon, rest = line[0], line[1:]
    parts = [(icon, icons.get(icon, BODY), "bold" if icon in "✓✗" else "normal")]
    # The summary's activity line colours its own ✓ ● ✗ like the icons.
    for piece in re.split(r"([✓●✗])", rest):
        colour = {"✓": ANSI["GREEN"], "●": ANSI["BLUE"], "✗": ANSI["RED"]}.get(piece, BODY)
        parts.append((piece, colour))
    return parts


def tree(vault):
    """The vault as `tree` draws it, each note just before the folder of its children."""
    def walk(d, prefix):
        entries = sorted(d.iterdir(), key=lambda p: (p.name.removesuffix(".md"), p.is_dir()))
        entries = [p for p in entries if not p.name.startswith(".")]
        for i, p in enumerate(entries):
            last = i == len(entries) - 1
            yield prefix + ("└─ " if last else "├─ "), p.name + ("/" if p.is_dir() else ""), p.is_dir()
            if p.is_dir():
                yield from walk(p, prefix + ("   " if last else "│  "))
    return list(walk(vault, ""))


def console(log, vault, argv):
    icons = icon_colours()
    size, lh, pad = 12.0, 18, 18
    adv = size * 0.6
    # The command as typed, broken where a shell continuation is legal.
    cmd = [[("$ ", PROMPT), ("./fetch.sh " + " ".join(argv[:2]) + " \\", BODY)],
           [("    " + " ".join(argv[2:]), BODY)]]
    lines = "\n".join(log).strip("\n").split("\n")   # keep the blank line log_rule prints
    term_w = int(pad * 2 + max(cols("    " + " ".join(argv[2:])), *(cols(l) for l in lines)) * adv) + 4
    term_h = 34 + pad + lh * (len(cmd) + 1 + len(lines)) + pad
    rows = tree(vault)
    notes = ("one note per page, database", "and row, in folders that", "follow Notion, linked with",
             "[[wiki-links]]")
    tree_w = int(pad * 2 + max(*(cols(p + n) for p, n, _ in rows), *(cols(n) for n in notes)) * adv) + 24
    gap = 28
    c = Canvas(term_w + gap + tree_w, term_h)

    c.window(0, 0, term_w, term_h, "~/Notion-to-Obsidian")
    y = 34 + pad + 12
    for parts in cmd:
        c.runs(pad, y, parts, size)
        y += lh
    y += lh
    for line in lines:
        c.runs(pad, y, log_parts(line, icons), size)
        y += lh

    x0 = term_w + gap
    vault_rel = "mirrors/" + vault.parent.name + "/vault/"
    c.window(x0, 0, tree_w, term_h, vault_rel)
    y = 34 + pad + 12
    for prefix, name, is_dir in rows:
        c.runs(x0 + pad, y, [(prefix, HAIR), (name, PROMPT if is_dir else BODY)], size)
        y += lh
    y += lh
    for n in notes:
        c.runs(x0 + pad, y, [(n, FAINT)], size)
        y += lh
    return c.svg(
        "A terminal running fetch.sh on a fictional Notion page called Garden Club: a full crawl, "
        "the JSON dump and the vault written, then a summary of 5 pages and 1 database. Beside it, the "
        "folder of markdown notes that run wrote: Garden Club, its child page Seed Swap 2027, and the "
        "Plantings database with one note per row.")


# ── note.svg ─────────────────────────────────────────────────────────────────
def note_parts(line, in_front):
    if in_front:
        if ":" in line:
            k, v = line.split(":", 1)
            return [(k + ":", FAINT), (v, BODY)]
        return [(line, FAINT)]
    if line.startswith("#"):
        return [(line, TITLE, "bold")]
    parts = []
    for piece in re.split(r"(\[\[[^\]]+\]\]|\*\*[^*]+\*\*)", line):
        if piece.startswith("[["):
            parts.append((piece, LINK))
        elif piece.startswith("**"):
            parts += [("**", FAINT), (piece[2:-2], TITLE, "bold"), ("**", FAINT)]
        else:
            parts.append((piece, BODY))
    return parts


def note(path, vault):
    text = path.read_text().rstrip("\n").split("\n")
    size, lh, pad = 13.0, 19, 20
    adv = size * 0.6
    panel_w = int(pad * 2 + max(cols(l) for l in text) * adv) + 24
    panel_h = 34 + pad + lh * len(text) + pad - 6
    m, gap, callout_w = 16, 24, 360
    c = Canvas(m + panel_w + gap + callout_w, m + panel_h + m)
    # A dark ground under the labels too, so they read on GitHub's light theme.
    c.raw(f'<rect x="0" y="0" width="{c.w}" height="{c.h}" rx="10" fill="{GROUND}"/>')
    c.window(m, m, panel_w, panel_h, str(path.relative_to(vault)))

    def find(pred, start=0):
        return next(i for i, l in enumerate(text) if i >= start and pred(l))

    front_end = find(lambda l: l == "---", 1)
    top = m + 34 + pad + 12
    for i, line in enumerate(text):
        c.runs(m + pad, top + i * lh, note_parts(line, i <= front_end), size)

    props = find(lambda l: l == "## Properties")
    photo = find(lambda l: "(en Notion)" in l)
    content = find(lambda l: l == "## Content")

    bx = m + panel_w + 14

    def callout(first, last, head, body):
        y1, y2 = top + first * lh - 13, top + last * lh + 5
        c.raw(f'<path d="M{bx} {y1}h6v{y2 - y1}h-6" fill="none" stroke="{HAIR}"/>')
        mid = (y1 + y2) / 2
        c.raw(f'<line x1="{bx + 6}" y1="{mid:.1f}" x2="{bx + 18}" y2="{mid:.1f}" stroke="{HAIR}"/>')
        ty = mid - 8 * len(body) + 4
        c.label(bx + 26, ty, head, 12, TITLE, weight="bold")
        for j, b in enumerate(body):
            c.label(bx + 26, ty + 16 * (j + 1), b, 11.5, LABEL)

    callout(0, front_end, "frontmatter",
            ["the Notion page id, its parent, and", "whether the page is still live there"])
    callout(props, photo, "properties",
            ["one line each; a relation becomes a", "[[wiki-link]] to the related note; a file",
             "stored in Notion keeps only its name,", "because its link expires in an hour"])
    callout(content, len(text) - 1, "content",
            ["the page body as markdown; a mention", "becomes a [[wiki-link]]"])
    return c.svg(
        "One note from the mirror, Tomatoes.md, labelled: frontmatter with the Notion page id, its "
        "parent and its status; the database row's properties, where a relation is a wiki-link; a file "
        "stored in Notion shown by name only; and the page content as markdown, with a mention as a "
        "wiki-link.")


def main():
    demo = demo_notion.Demo()
    try:
        log, _ = demo.run(*demo_notion.ARGS)
        vault = demo.vault("garden")
        url = demo_notion.ROOT_URL
        argv = ["--name", "garden", "--root", url]
        IMAGES.mkdir(parents=True, exist_ok=True)
        for name, svg in (("console.svg", console(log, vault, argv)),
                          ("note.svg", note(vault / "Garden Club" / "Plantings" / "Tomatoes.md", vault))):
            (IMAGES / name).write_text(svg)
            print(f"wrote {IMAGES / name}")
    finally:
        demo.close()


if __name__ == "__main__":
    main()
