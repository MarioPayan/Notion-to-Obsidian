"""Offline test: run fetch.sh against the fake workspace in demo_notion.py and check the vault.

    python3 tools/test_fetch.py

For each note language (the default, English, and "language": "es"): a full
crawl writes every note, an idle run makes 2 API requests and a one-row edit
4, and a page trashed in Notion keeps its note with the status banner, its
listing label and an entry in the status index. Last, switching the language
replaces the index file. Stdlib only; CI runs it on Linux and macOS.
"""
import json
import sys

sys.dont_write_bytecode = True  # leave no __pycache__ in the repo
import demo_notion as dn  # noqa: E402  (the script's own folder is on sys.path)

TEXT = {
    "en": {"index": "_status.md", "file": "📎 bed-3.jpg (in Notion)", "tag": "[[Garlic]] (in the trash)",
           "banner": "> ⚠️ This page has been in the Notion trash since "},
    "es": {"index": "_estado.md", "file": "📎 bed-3.jpg (en Notion)", "tag": "[[Garlic]] (en la papelera)",
           "banner": "> ⚠️ Esta página está en la papelera de Notion desde "},
}
NOTES = ["Garden Club.md", "Garden Club/Seed Swap 2027.md", "Garden Club/Plantings.md",
         "Garden Club/Plantings/Tomatoes.md", "Garden Club/Plantings/Basil.md", "Garden Club/Plantings/Garlic.md"]


def set_language(demo, lang):
    cfg_file = demo.app / "config.json"
    cfg = json.loads(cfg_file.read_text())
    if lang:
        cfg["language"] = lang
    else:
        cfg.pop("language", None)
    cfg_file.write_text(json.dumps(cfg))


def check(lang):
    t = TEXT[lang or "en"]
    demo = dn.Demo()
    try:
        set_language(demo, lang)
        vault = demo.vault("garden")
        demo.run(*dn.ARGS)
        for note in NOTES + [t["index"]]:
            assert (vault / note).is_file(), f"missing {note}"
        assert t["file"] in (vault / "Garden Club/Plantings/Tomatoes.md").read_text()

        _, idle = demo.run(*dn.ARGS)
        assert idle == 2, f"idle run made {idle} requests, expected 2"
        demo.touch(dn.TOMATO)
        _, one = demo.run(*dn.ARGS)
        assert one == 4, f"one-row edit made {one} requests, expected 4"

        demo.ws.trashed.add(dn.GARLIC)
        demo.run(*dn.ARGS, "--full")
        assert t["banner"] in (vault / "Garden Club/Plantings/Garlic.md").read_text(), "no trash banner"
        assert t["tag"] in (vault / "Garden Club/Plantings.md").read_text(), "no trash label in the rows"
        assert "[[Garlic]]" in (vault / t["index"]).read_text(), "Garlic missing from the status index"

        other = "en" if lang == "es" else "es"
        set_language(demo, other)
        demo.run(*dn.ARGS)
        assert (vault / TEXT[other]["index"]).is_file() and not (vault / t["index"]).exists(), \
            "switching language did not replace the status index"
    finally:
        demo.close()
    print(f"ok  language {lang or 'default'}")


if __name__ == "__main__":
    for lang in (None, "es"):
        check(lang)
