# Command Reference

!!! warning "Experimental"
    The CLI is experimental and its interface may change in future releases.

This page documents every command available in Unique CLI, both in the interactive shell and as one-shot subcommands.

## Navigation

### pwd

Print the current working directory path.

**Interactive shell:**

```
/Reports> pwd
/Reports
```

**One-shot:**

```bash
unique-cli pwd
```

The CLI tracks your position in the Unique folder hierarchy. At startup, you begin at `/` (root). The path shown is the human-readable folder path, not the scope ID.

---

### cd

Change the current working directory.

**Synopsis:**

```
cd <target>
```

**Arguments:**

| Argument | Description |
|----------|-------------|
| `target` | Folder name, absolute path, scope ID, `..` for parent, or `/` for root |

**Examples:**

```
/> cd Reports
/Reports>

/Reports> cd Q1
/Reports/Q1>

/Reports/Q1> cd ..
/Reports>

/Reports> cd /
/>

/> cd scope_abc123
/Company/Reports>
```

**Path resolution rules:**

- A plain name like `Reports` is resolved relative to the current directory
- A path starting with `/` is treated as absolute: `/Company/Reports/Q1`
- `..` navigates to the parent directory
- `/` navigates to the root
- A string starting with `scope_` is treated as a scope ID and resolved directly

If the target folder does not exist, an error is shown and the directory is unchanged.

---

### ls

List folders and files in the current (or specified) directory. At the root (`/`) it lists folders only, because every file belongs to a folder. Empty files (0 bytes, including uploads still in progress) are not listed.

**Synopsis:**

```
ls [target ...] [--limit N] [--skip N] [--all] [--depth N]
```

**Arguments:**

| Argument | Description |
|----------|-------------|
| `target` | Optional. Folder name, absolute path, or scope ID to list. Defaults to current directory. Several folders (at most 50) are listed as one tree, see `--depth` below. |
| `--limit`, `-l` | Maximum number of folders and of files to show (1-1000). Default 50. Fewer are shown when the output would exceed 24,000 bytes. |
| `--skip` | Skip this many folders and files first, to page through a large folder. Default 0. |
| `--all`, `-a` | Show up to 1000 folders and 1000 files, as many as fit in 24,000 bytes of output. Cannot be combined with `--limit`. |
| `--depth`, `-d` | List this many folder levels as one tree (1-5). Default 1. Above 1 it cannot be combined with `--limit` or `--all`; `--skip` starts the target's own subfolders and files at that row. |

By default `ls` shows the first 50 folders and the first 50 files. When a folder holds more, the output says which rows are shown and prints the command for the rest (see below).

Pages are read one after another, so if files are added or removed while you page through a folder, a row can be skipped or listed twice. `--skip` is not supported at a task-scoped root.

**Output format:**

```
/Reports> ls
DIR   Q1/                scope_jkl012               2025-01-15 08:00
DIR   Q2/                scope_pqr678               2025-04-01 10:30
FILE  annual.pdf         cont_mno345      5.4 MB    2025-03-01 12:00
FILE  summary.docx       cont_xyz789      128 KB    2025-03-10 09:15
2 folder(s), 2 file(s)
subfolders with their contents: unique-cli ls /Reports --depth 2
file by name: unique-cli find <part of name> --folder scope_abc123
```

Each line shows:

| Column | Description |
|--------|-------------|
| Type | `DIR` for folders, `FILE` for files |
| Name | Folder name (with trailing `/`) or file title |
| ID | Scope ID for folders, content ID for files |
| Size | File size (human-readable). Empty for folders. |
| Updated | Last modification date |

The summary line shows total counts. When the folder has subfolders, the first listing of it (no `--skip`, `--limit` or `--all`) ends with the `--depth` command that lists them with their contents in one call, and with the `find` command that searches the folder by file name.

When the listing is cut off, the output ends with the range shown and the next command:

```
0 folder(s), 100 file(s)
showing files 1-50 of 100
more: unique-cli ls /Reports/Q1 --skip 50 (or: unique-cli ls /Reports/Q1 --all)
```

One `ls` prints at most 24,000 bytes. With long names, or with `--all`, fewer rows than asked can be shown; the note then says `output limit 24000 bytes reached: fewer rows shown`, and `more:` continues after the rows shown.

In a task-scoped chat some files may be hidden. The note then says `read` instead of `showing` and names how many rows the scope hid, for example `read files 1-50 of 100 (13 file(s) hidden by task scope)`.

**Several levels at once (`--depth`):**

With `--depth N` above 1, `ls` lists the folder and the folders below it, N levels deep, as one indented tree of names and IDs (no size or date):

```
/Reports> ls --depth 2
Q1/                       scope_jkl012
  Archive/ (+12 files below)  scope_abc111
  annual.pdf              cont_mno345
summary.docx              cont_xyz789
2 folder(s), 2 file(s) shown, up to 2 level(s) deep
Folders at level 2 are shown without their contents; (+N files below) counts the files under them. To open one: unique-cli ls <id> --depth 2
```

- Files deeper than N are counted on the deepest folder shown, as `(+K files below)`.
- A folder is opened only when all its subfolders and all its own files fit: within the limit of 200 folders, at most 400 folder rows read per call (rows the task scope hides included), 500 files, and the output size. Otherwise it is shown as `(not opened)`. Every opened folder is therefore shown whole. Only the target itself, or the first folder of a several-folder call, is listed in part: when it has more subfolders than fit, or more files of its own than half of the output.
- When the whole tree holds more than 500 files, the files are read folder by folder: each subfolder that is opened is counted on its own, so `(+K files below)` appears wherever the files under a folder were counted. A folder whose own files were cut is shown as `(partly listed)`, and a folder at the last level whose files were not counted as `(contents not listed)`. Once 2,000 files are read in a call no further folder is opened; the folders left are shown as `(not opened)`.
- The target's own files are shown up to the row where its subfolders were cut, so a `--skip` continuation shows each of them once.
- One call prints at most 24,000 bytes, as a one-level `ls` does, so harnesses that shorten long shell output (Claude Code from about 30,000 characters, Pi from 50 KB, Codex from about 64 KB) receive it whole. Long folder and file names therefore lower the number of rows shown; the note says when this limit cut the listing.
- A cut listing ends with `Continue with:` and exact commands for what was left out: `ls <id> <id> ... --depth K` names the folders not opened that have the same number of levels left, as many per command as one call is expected to show (at most 50); `ls <id> --skip S --limit 200` continues files that were cut, and is also printed for a single unopened folder with one level left; `ls <target> --depth N --skip S` continues the target's remaining subfolders, and its files when the call read some of them; otherwise the target's files continue with their own `--skip S --limit 200` command. Every command starts past the rows its call started at. `S` counts rows read, including rows the task scope hid, so following the commands reaches every folder and file without walking the levels above again. The commands of one listing are independent and can run in parallel. A `--skip` continuation skips no row as long as the server returns a folder's rows in the same order on every call; the folder and file listings sort by nothing today, so a change between calls (an upload, a move, a different query plan) can shift rows from one page to another. Commands that name folders by id do not depend on that order.
- `ls <folder> <folder> ... --depth K` lists each folder named, K levels deep, as one tree with a row per folder and its contents one step in (`--depth 1`, the default, shows each folder's own subfolders and files). Folders that do not fit in this call are named in one command for the next call. A folder named twice is listed once. A folder named together with a folder above it is listed as a folder of its own, in this call or the next, so it gets the full K levels. `--skip`, `--limit` and `--all` take a single folder.

```
/Reports> ls scope_jkl012 scope_abc999 --depth 1
Q1/                       scope_jkl012
  Archive/ (+12 files below)  scope_abc111
  annual.pdf              cont_mno345
Q2/                       scope_abc999
  plan.docx               cont_pqr678
3 folder(s), 2 file(s) shown, up to 1 level(s) deep in 2 of the folders named
```

- Task scope applies as for a single folder: folders and files outside it are not shown. Each folder of a several-folder call is checked as a single target is; one outside the task scope is refused under `not listed:` with the message of a single `ls`, and nothing of it is read. The description of the task scope follows once per call, as `task scope: ...`. Refusals count towards the output limit; those that do not fit move to the next call.
- At the root (`/`) `--depth` lists one level and says to run it on a folder.

**One-shot examples:**

```bash
# List root
unique-cli ls

# List a specific path
unique-cli ls /Reports/Q1

# List by scope ID
unique-cli ls scope_abc123

# Next page of a large folder
unique-cli ls /Reports/Q1 --skip 50

# Everything in a folder (up to 1000 folders and 1000 files, within 24,000 bytes)
unique-cli ls /Reports/Q1 --all

# Three folder levels as one tree
unique-cli ls /Reports --depth 3
```

---

### find

Find files by part of their name in one call, instead of listing folder after folder with `ls`. Folders are not matched by name, and files attached to a chat are not searched.

**Synopsis:**

```
find <text> [--folder F] [--limit N] [--skip N]
```

**Arguments:**

| Argument | Description |
|----------|-------------|
| `text` | Part of a file name. Every word (at most 6, 100 characters) must appear in the title or the file name, in any order. Case is ignored. A search of the whole knowledge base (no `--folder` or `--folder /`, and no task scope) needs one word with at least 3 letters or digits in a row. |
| `--folder` | Optional. Search only this folder (name, path, or scope ID) and below. Defaults to the whole knowledge base, or the task scope when one is set. |
| `--limit` | Files to read per call, 1-100 (default 25). |
| `--skip` | Rows to skip (default 0). |

**Output:** one row per file with `NAME  ID  FOLDER`, then a line with the rows read and the total. A result that exceeds 24,000 bytes is cut and ends with `more: unique-cli find ... --skip N`.

**Task scope:** a file is shown only when `ls` would list it in its folder. Files the scope hides are never printed, and under a per-message filter the output carries no total. With `--folder` outside the scope, the command fails with `permission denied`, like `ls`.

**Speed:** on current platform versions, words of three or more letters or digits are found through a name index. Shorter words, and older platform versions, check the name of every file in the search range, so the time grows with the number of files. `--folder` narrows the range. The command waits at most 20 seconds for the name search and then ends with `find: no result after 20 s, search stopped ...`. The folder lookups before and after the name search are outside this limit. Ending the wait does not cancel the request; current platform versions stop a query that runs too long on the server.

**Paging:** the server returns matches in no fixed order (UN-32344), so a later `--skip` page can repeat or miss a row. Prefer more words or `--folder` over paging.

**Examples:**

```bash
unique-cli find "annual report"
unique-cli find budget --folder /Finance
unique-cli find budget --folder /Finance --skip 25
```

---

## Folder Operations

### mkdir

Create a new folder under the current directory.

**Synopsis:**

```
mkdir <name>
```

**Arguments:**

| Argument | Description |
|----------|-------------|
| `name` | Name of the folder to create |

**Examples:**

```
/Reports> mkdir Q2
Created: /Reports/Q2 (scope_pqr678)
```

The folder is created as a child of the current directory. Nested paths in a single `mkdir` are supported by the underlying API (e.g., `mkdir "A/B/C"` creates the full hierarchy).

**One-shot:**

```bash
unique-cli mkdir Q2
```

---

### rmdir

Delete a folder.

**Synopsis:**

```
rmdir <target> [--recursive|-r]
```

**Arguments:**

| Argument | Description |
|----------|-------------|
| `target` | Folder name, absolute path, or scope ID |

**Options:**

| Option | Description |
|--------|-------------|
| `--recursive`, `-r` | Delete the folder and all its contents (subfolders and files) |

**Examples:**

```
/Reports> rmdir Q2
Deleted folder: /Reports/Q2

/Reports> rmdir Q1 --recursive
Deleted folder: /Reports/Q1
```

Without `--recursive`, deleting a non-empty folder will fail. Use `-r` to force deletion of everything inside.

**One-shot:**

```bash
unique-cli rmdir /Reports/Q2
unique-cli rmdir scope_abc123 --recursive
```

---

### mvdir

Rename a folder.

**Synopsis:**

```
mvdir <old_name> <new_name>
```

**Arguments:**

| Argument | Description |
|----------|-------------|
| `old_name` | Current folder name, path, or scope ID |
| `new_name` | New name for the folder |

**Examples:**

```
/Reports> mvdir Q1 "Q1-2025"
Renamed folder -> Q1-2025
ID:       scope_jkl012
Name:     Q1-2025
Parent:   scope_abc123
Created:  2025-01-15 08:00
Updated:  2025-03-19 14:30
```

This renames the folder without moving it. The folder stays in the same parent directory.

**One-shot:**

```bash
unique-cli mvdir Q1 "Q1-2025"
unique-cli mvdir scope_abc123 "New Name"
```

---

## File Operations

### upload

Upload a local file to the Unique platform. The destination argument works like the target in Linux `cp`.

**Synopsis:**

```
upload <local_path> [destination]
```

**Arguments:**

| Argument | Description |
|----------|-------------|
| `local_path` | Path to the local file to upload |
| `destination` | Optional. Where and how to upload (see formats below). Defaults to current directory with original filename. |

**Destination formats:**

| Format | Behavior |
|--------|----------|
| *(omitted)* | Upload to current directory, keep original filename |
| `.` | Upload to current directory, keep original filename |
| `newname.pdf` | Upload to current directory, rename to `newname.pdf` |
| `subfolder/` | Upload into subfolder (trailing `/`), keep original filename |
| `./subfolder/` | Same as above, relative to current directory |
| `subfolder/newname.pdf` | Upload into subfolder with new name |
| `/absolute/path/` | Upload into absolute folder path, keep original filename |
| `scope_abc123` | Upload into that scope ID, keep original filename |

**Examples:**

```
/Reports> upload ./quarterly-report.pdf
Uploaded: quarterly-report.pdf (cont_stu901) to /Reports

/Reports> upload ~/data/raw.csv "Q1 Data Export.csv"
Uploaded: Q1 Data Export.csv (cont_vwx234) to /Reports

/Reports> upload ./report.pdf Q1/
Uploaded: report.pdf (cont_xyz) to /Reports/Q1

/Reports> upload ./report.pdf /Archive/2025/
Uploaded: report.pdf (cont_abc) to /Archive/2025
```

The MIME type is auto-detected from the file extension.

**One-shot:**

```bash
unique-cli upload ./report.pdf
unique-cli upload ./report.pdf "Clean Report.pdf"
unique-cli upload ./data.csv Q1/
unique-cli upload ./data.csv /Archive/2025/
```

---

### download

Download a file from the Unique platform to your local machine.

**Synopsis:**

```
download <name_or_id> [local_path]
```

**Arguments:**

| Argument | Description |
|----------|-------------|
| `name_or_id` | File name (matched in the current directory) or content ID (`cont_...`) |
| `local_path` | Optional. Local directory or file path to save to. Defaults to the current working directory. |

**Examples:**

```
/Reports> download annual.pdf
Downloaded: annual.pdf -> /Users/me/annual.pdf

/Reports> download annual.pdf ./downloads/
Downloaded: annual.pdf -> /Users/me/downloads/annual.pdf

/Reports> download cont_mno345 ~/Desktop/
Downloaded: cont_mno345 -> /Users/me/Desktop/cont_mno345
```

When downloading by name, the file is looked up among the files in the current directory. When downloading by content ID (`cont_...`), the ID is used directly regardless of the current directory.

**One-shot:**

```bash
unique-cli download annual.pdf ./local/
unique-cli download cont_abc123 ~/Desktop/
```

---

### rm

Delete a file.

**Synopsis:**

```
rm <name_or_id>
```

**Arguments:**

| Argument | Description |
|----------|-------------|
| `name_or_id` | File name (matched in the current directory) or content ID (`cont_...`) |

**Examples:**

```
/Reports> rm annual.pdf
Deleted: annual.pdf (cont_mno345)

/Reports> rm cont_xyz789
Deleted: cont_xyz789 (cont_xyz789)
```

**One-shot:**

```bash
unique-cli rm annual.pdf
unique-cli rm cont_abc123
```

---

### mv

Rename a file.

**Synopsis:**

```
mv <old_name> <new_name>
```

**Arguments:**

| Argument | Description |
|----------|-------------|
| `old_name` | Current file name or content ID |
| `new_name` | New title for the file |

**Examples:**

```
/Reports> mv annual.pdf annual-2025.pdf
Renamed: annual.pdf -> annual-2025.pdf
ID:       cont_mno345
Title:    annual-2025.pdf
MIME:     application/pdf
Size:     5.4 MB
Owner:    user_123
Created:  2025-01-15 08:00
Updated:  2025-03-19 14:30
```

This changes the file's display title. The content ID remains the same.

**One-shot:**

```bash
unique-cli mv annual.pdf annual-2025.pdf
unique-cli mv cont_abc123 "New Title.pdf"
```

---

## Search

### search

Search the knowledge base using combined (vector + full-text) search.

**Synopsis:**

```
search <query> [--folder <path|scope_id>] [--metadata <key=value>] [--limit <N>]
```

**Arguments:**

| Argument | Description |
|----------|-------------|
| `query` | The search query text |

**Options:**

| Option | Description | Default |
|--------|-------------|---------|
| `--folder`, `-f` | Restrict search to a folder (by path, name, or scope ID) | Current directory |
| `--metadata`, `-m` | Filter by metadata as `key=value`. Can be repeated. | None |
| `--limit`, `-l` | Maximum number of results | 200 |

**Examples:**

```
/Reports> search "revenue growth"
Found 42 result(s):

    1. annual.pdf (p.5-6)  [cont_mno345]
       ...revenue growth exceeded expectations across all segments...
    2. Q1/summary.docx (p.2)  [cont_xyz789]
       ...growth metrics indicate strong revenue trajectory...

/Reports> search "quarterly earnings" --folder /Reports/Q1 --limit 10

/> search "AI strategy" --folder scope_abc123

/> search "compliance update" --metadata department=Legal --metadata year=2025
```

For full details on search features, see the [Search Guide](search.md).

---

### read

Read indexed text chunks for a known content ID. Use this when you already have a `cont_*` ID from a prior `ls` or `search` result and want the full document text. For discovery by topic or keyword, use `search` instead.

Restrict the output to specific pages with `--page` (single page) or `--from-page`/`--to-page` (inclusive range). Page filtering is applied to the `startPage`/`endPage` the platform already returns for each chunk, so a chunk spanning pages 2-4 is returned for any request that overlaps those pages. Content without page numbers (e.g. plain text/markdown) is only returned when no page range is given.

**Synopsis:**

```
read <cont_id> [--page N | --from-page N --to-page M] [--max-chars N]
```

**Arguments:**

| Argument | Description |
|----------|-------------|
| `cont_id` | Content ID (`cont_...`) |

**Options:**

| Option | Description | Default |
|--------|-------------|---------|
| `--page`, `-p` | Read a single page (shorthand for `--from-page N --to-page N`) | None |
| `--from-page` | First page to include (inclusive) | None |
| `--to-page` | Last page to include (inclusive) | None |
| `--max-chars` | Truncate the printed text to at most N characters | None |

`--page` cannot be combined with `--from-page`/`--to-page`.

**Examples:**

```
/Reports> read cont_mno345
Content: annual.pdf (cont_mno345) — 42 chunk(s)

[p.1] The company was founded in 1998 with a focus on...

[p.2-3] Revenue grew 15% year over year, driven by...
```

```
/Reports> read cont_mno345 --from-page 2 --to-page 3
Content: annual.pdf (cont_mno345) — 1 chunk(s)

[p.2-3] Revenue grew 15% year over year, driven by...
```

If the document exists but has no indexed chunks yet, the command reports that ingestion may still be in progress. If a page range matches no chunks, the command says so and suggests reading without a range.

**One-shot:**

```bash
unique-cli read cont_abc123
unique-cli read cont_abc123 --page 12
unique-cli read cont_abc123 --from-page 5 --to-page 9 --max-chars 8000
```

---

## User Memory

Both commands are one-shot only. They work only when the platform sets `UNIQUE_USER_MEMORY_ACCESS=1` for the turn; otherwise they exit non-zero with `memory: permission denied`.

The profile is stored per user through the context-memory API, not in a knowledge-base folder, so a space's knowledge scope does not limit it. Text moves through stdin and stdout and is never written to disk.

### memory read

Print the stored profile body, preceded by a `version:` line (a hash of the stored profile). A user without a profile reads `version: none`. A failed read exits non-zero with `memory: read failed`.

```bash
unique-cli memory read
```

### memory write

Replace the profile body with the text on stdin, if the stored profile still has the version `memory read` printed.

```bash
unique-cli memory write --expect-version sha256:3f1c9a0b7d2e4f68 <<'EOF'
## Identity
- Employer: Unique AG
EOF
```

- Pass the complete profile body, starting with its first `## ` section heading. Frontmatter on stdin is ignored; the CLI writes `user_id`, `schema_version`, `last_updated` and keeps the stored `turn_count`.
- When the stored profile changed since it was read, the write is refused. Read again and reapply the change.
- An unchanged body writes nothing. An empty body, or one larger than 256 KiB, is refused. stdin as a whole, frontmatter included, may hold at most 272 KiB.

---

## Shell Control

### help

Show available commands or help for a specific command.

```
/> help

Documented commands (type help <topic>):
========================================
cd  download  exit  help  ls  mkdir  mv  mvdir  pwd  quit  read  rm  rmdir  search  upload

/> help search
Search files: search <query> [--folder <path|id>] [--metadata key=value ...] [--limit N]
...
```

### exit / quit

Exit the interactive shell. `Ctrl+D` also works.

```
/Reports> exit
```
