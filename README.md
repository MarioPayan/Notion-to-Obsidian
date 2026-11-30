# Notion-to-Obsidian

Mirror a Notion page, and everything under it, into a folder of plain markdown notes
you can grep, hand to an AI assistant or open in [Obsidian](https://obsidian.md/).
Read-only, incremental, and nothing to install but `curl` and `jq`.

![A terminal running fetch.sh on a fictional Notion page called Garden Club: a full crawl, the JSON dump and the vault written, then a summary of 5 pages and 1 database. Beside it, the folder of markdown notes that run wrote: Garden Club, its child page Seed Swap 2027, and the Plantings database with one note per row](docs/images/console.svg)

## What you are looking at

![One note from that mirror, Tomatoes.md, a row of the Plantings database, labelled: frontmatter with the Notion page id, its parent and its status; the row's properties, where a relation is a wiki-link and a file stored in Notion keeps only its name; and the page content as markdown, where a mention is a wiki-link](docs/images/note.svg)

## Get it

```sh
brew install bash coreutils jq flock   # macOS only; Linux has these already
git clone https://github.com/MarioPayan/Notion-to-Obsidian.git
cd Notion-to-Obsidian
echo 'NOTION_TOKEN=ntn_...' > .env
./fetch.sh --name garden --root https://www.notion.so/Your-Page-<id>
```

The token comes from an internal integration you create at
<https://www.notion.so/my-integrations> with *Read content* only. Connect it to the
page you want to mirror (`•••` → *Connections*): it then sees that page and
everything under it. The notes land in `mirrors/garden/vault/`,
which is gitignored; open that folder as a vault in Obsidian, or grep it.

Run the same command again to sync. Add `--full` now and then to also catch pages
that were trashed, deleted or moved away. Needs `bash` 4.3+, `curl`, `jq` 1.7+,
GNU `date` and `flock`: a Linux box has them, and on macOS the `brew install`
line above adds them.

## Why

| | |
|---|---|
| **Read-only** | It never writes to Notion: every call is a read, and the token only needs *Read content* |
| **Incremental** | After the first run it asks Notion's search what changed. Nothing changed: 2 API calls; one row edited: 4 ([measured](docs/how-it-works.md#incremental-sync)) |
| **Plain files** | One note per page, database and row, in folders that follow Notion, linked with `[[wiki-links]]` |
| **Nothing vanishes** | A page later trashed, archived or unshared keeps its note, marked with its status and listed in `_status.md` |
| **No dead links** | A file stored in Notion shows by name: its download link expires in an hour, so it is never written |
| **Small enough to read** | About 2,000 lines of bash and jq. No runtime, no daemon, no package to install |

The text it adds inside the notes (status banners, `_status.md`, labels such as
`(in Notion)`) is English; `"language": "es"` in `config.json` makes it Spanish.

**[How it works](docs/how-it-works.md)**: profiles and several roots, incremental
sync and its limits, page status, config, output layout, using it from an AI
assistant, troubleshooting.
