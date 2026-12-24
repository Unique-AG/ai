"""Interactive REPL shell using cmd.Cmd."""

from __future__ import annotations

import cmd
import shlex
import textwrap
from typing import Any

from unique_sdk.cli import __version__
from unique_sdk.cli.commands.elicitation import (
    DEFAULT_WAIT_TIMEOUT_SECONDS,
    cmd_elicit_ask,
    cmd_elicit_create,
    cmd_elicit_get,
    cmd_elicit_pending,
    cmd_elicit_respond,
    cmd_elicit_wait,
)
from unique_sdk.cli.commands.files import (
    cmd_download,
    cmd_mv_file,
    cmd_restore_version,
    cmd_rm,
    cmd_upload,
    cmd_versions,
)
from unique_sdk.cli.commands.find import (
    FIND_DEFAULT_LIMIT,
    cmd_find,
)
from unique_sdk.cli.commands.folders import cmd_mkdir, cmd_mvdir, cmd_rmdir
from unique_sdk.cli.commands.mcp import cmd_mcp
from unique_sdk.cli.commands.navigation import (
    LS_DEFAULT_LIMIT,
    LS_DEPTH_PAGING_ERROR,
    LS_SEVERAL_PAGING_ERROR,
    cmd_cd,
    cmd_ls,
    cmd_pwd,
)
from unique_sdk.cli.commands.scheduled_tasks import (
    cmd_schedule_create,
    cmd_schedule_delete,
    cmd_schedule_get,
    cmd_schedule_list,
    cmd_schedule_update,
)
from unique_sdk.cli.commands.search import cmd_search
from unique_sdk.cli.state import ShellState

OVERVIEW_HELP = textwrap.dedent("""\
    Unique CLI -- interactive file explorer for the Unique AI Platform.

    Navigate the knowledge base like a Linux filesystem. Folders are
    identified by name, path, or scope ID. Files are identified by
    name, path, or content ID.

    Navigation:
      pwd                       Print current working directory
      cd <path|scope_id>        Change directory (supports .. and /)
      ls [path]                 List folders and files
      find <text> [--folder F]  Find files by part of their name

    Folder operations:
      mkdir <name>              Create a new folder
      rmdir <target> [-r]       Delete a folder (use -r for recursive)
      mvdir <old> <new>         Rename a folder

    File operations:
      upload <local> [name]     Upload a local file with versioning
      versions <name|path|id>   List archived file versions
      restore-version <ver_id>  Restore a file from a version
      download <name|path|id> [dest] Download a file to local machine
      rm <name|path|id>         Delete a file
      mv <old|path|id> <new>    Rename a file
      cite <name|path|id> [...] [--pages] --read-method METHOD  Declare page citations (one or more files)

    Search:
      search <query> [options]  Combined search (vector + full-text)
        --folder <path|id>        Restrict to a folder
        --metadata <key=value>    Filter by metadata (repeatable)
        --limit <N>               Max results (default: 200)
      read <cont_id> [options]  Read indexed text chunks for a content ID
        --page / -p <N>           Read a single page
        --from-page <N>           First page (inclusive)
        --to-page <N>             Last page (inclusive)
        --max-chars <N>           Truncate output to N characters

    MCP:
      mcp [options] <json>      Call an MCP server tool
        --chat-id / -c <id>       Chat ID (required)
        --message-id / -m <id>    Message ID (required)
        --file / -f <path>        Read JSON from file instead
        --stdin                   Read JSON from stdin

    Elicitation (ask the user):
      elicit ask <message> [opts]    Ask a question and wait for the answer
        --tool-name / -t <name>        Tool label shown in the UI
        --schema <json>                JSON schema (default: single 'answer' field)
        --chat-id / -c <id>            Associated chat ID
        --message-id / -m <id>         Associated message ID
        --timeout <seconds>            Max wait time, also sets when the
                                       request expires unless --expires-in
                                       is given (default: 7200)
        --expires-in <seconds>         Decouple server-side expiry from
                                       --timeout (defaults to --timeout)
        --poll-interval <seconds>      Poll frequency (default: 2.0)
        --metadata key=value           Metadata (repeatable)
        --no-visible                   Skip the UN-19815 visibility workaround
        --assistant-id <id>            Assistant id for the placeholder message
        --placeholder-text <text>      Text on the placeholder thinking step
        --cleanup collapse|delete      How to tear down the placeholder
      elicit create <message> [opts] Fire-and-forget create
        --mode FORM|URL                Display mode (default: FORM)
        --tool-name / -t <name>        Tool label (required)
        --schema <json>                JSON schema (FORM mode)
        --url <url>                    External URL (URL mode)
        --chat-id / -c <id>            Associated chat ID
        --message-id / -m <id>         Associated message ID
        --expires-in <seconds>         Auto-expire
        --external-id <id>             External tracking ID
        --metadata key=value           Metadata (repeatable)
        --no-visible                   Skip the UN-19815 visibility workaround
        --assistant-id <id>            Assistant id for the placeholder message
        --placeholder-text <text>      Text on the placeholder thinking step
        --cleanup collapse|delete      Placeholder teardown mode
      elicit pending                 List pending elicitations
      elicit get <id>                Show one elicitation
      elicit wait <id> [opts]        Poll until answered / expired
        --timeout <seconds>            Max wait (default: 7200)
        --poll-interval <seconds>      Poll frequency (default: 2.0)
      elicit respond <id> [opts]     Respond on behalf of the user
        --action ACCEPT|DECLINE|CANCEL|REJECT Response action (required)
        --content <json>               Response body (required for ACCEPT)

    Scheduled tasks:
      schedule list             List all scheduled tasks
      schedule get <id>         Get details of a task
      schedule create [opts]    Create a new task
        --cron / -c <expr>        Cron expression (required)
        --assistant / -a <id>     Assistant ID (required)
        --prompt / -p <text>      Prompt text (required)
        --chat-id <id>            Chat to continue (optional)
        --disabled                Create disabled
      schedule update <id>      Update a task
        --cron / -c <expr>        Updated cron expression
        --assistant / -a <id>     Updated assistant ID
        --prompt / -p <text>      Updated prompt
        --chat-id <id>            Updated chat ID ('none' to clear)
        --enable / --disable      Toggle task state
      schedule delete <id>      Delete a task

    Shell:
      help [command]            Show help (for a specific command)
      exit / quit               Exit the shell
""")


class UniqueShell(cmd.Cmd):
    """Interactive file explorer shell for the Unique AI Platform."""

    intro = f"Unique File System v{__version__}\nType 'help' for available commands.\n"

    def __init__(self, state: ShellState) -> None:
        super().__init__()
        self.state = state
        self._update_prompt()

    def _update_prompt(self) -> None:
        self.prompt = self.state.prompt

    def _print(self, text: str) -> None:
        print(text)

    # -- Overview help --

    def do_help(self, arg: str) -> None:
        """Show available commands or detailed help for a specific command."""
        if arg:
            super().do_help(arg)
        else:
            self._print(OVERVIEW_HELP)

    # -- Navigation --

    def do_pwd(self, _arg: str) -> None:
        """Print the current working directory.

        Usage: pwd

        Shows the full path of your current location in the Unique
        folder hierarchy.

        Example:
          /Reports> pwd
          /Reports
        """
        self._print(cmd_pwd(self.state))

    def do_cd(self, arg: str) -> None:
        """Change the current working directory.

        Usage: cd <target>

        Accepts a folder name, absolute path, scope ID, ".." or "/".

        Path resolution:
          cd Reports          Relative -- child of current directory
          cd /Company/Reports Absolute -- from root
          cd scope_abc123     Scope ID -- resolved directly
          cd ..               Parent directory
          cd /                Root directory

        Examples:
          /> cd Reports
          /Reports> cd Q1
          /Reports/Q1> cd ..
          /Reports> cd /
          /> cd scope_abc123
          /Company/Reports>
        """
        target = arg.strip()
        if not target:
            target = "/"
        self._print(cmd_cd(self.state, target))
        self._update_prompt()

    def do_ls(self, arg: str) -> None:
        """List folders and files in a directory.

        Usage: ls [target ...] [--limit N] [--skip N] [--all] [--depth N]

        Without arguments, lists the current directory. With an argument,
        lists the specified folder (by name, path, or scope ID).
        Shows 50 folders and 50 files by default; when a folder holds more,
        the output says so and prints the command for the rest.

        Output columns: TYPE  NAME  ID  SIZE  UPDATED

        Examples:
          /Reports> ls
          DIR   Q1/           scope_jkl012              2025-01-15 08:00
          FILE  annual.pdf    cont_mno345     5.4 MB    2025-03-01 12:00
          1 folder(s), 1 file(s)
          subfolders with their contents: unique-cli ls /Reports --depth 2
          file by name: unique-cli find <part of name> --folder scope_abc123

          /> ls /Reports/Q1
          /> ls scope_abc123
          /> ls scope_abc123 scope_def456 --depth 2
        """
        try:
            parts = shlex.split(arg)
        except ValueError as e:
            self._print(f"ls: {e}")
            return
        targets: list[str] = []
        skip = 0
        limit = LS_DEFAULT_LIMIT
        all_items = False
        depth = 1
        paging_given = False
        skip_given = False
        # Accept --limit=20 / --skip=50 like the one-shot CLI does.
        expanded: list[str] = []
        literal = False
        for part in parts:
            name, sep, value = part.partition("=")
            if not literal and sep and name in ("--limit", "--skip", "--depth"):
                expanded.extend([name, value])
            else:
                expanded.append(part)
            literal = literal or part == "--"
        it = iter(expanded)
        for part in it:
            if part == "--":
                targets.extend(it)
                break
            if part in ("--all", "-a"):
                all_items = True
                paging_given = True
            elif part in ("--limit", "-l", "--skip", "--depth", "-d"):
                value = next(it, None)
                try:
                    number = int(value) if value is not None else None
                except ValueError:
                    number = None
                if number is None:
                    self._print(f"ls: {part} needs a whole number")
                    return
                if part in ("--limit", "-l"):
                    paging_given = True
                if part == "--skip":
                    skip = number
                    skip_given = True
                elif part in ("--depth", "-d"):
                    depth = number
                else:
                    limit = number
            elif part.startswith("-") and len(part) > 1:
                self._print(f"ls: unknown option {part}")
                return
            else:
                targets.append(part)
        if depth != 1 and paging_given:
            self._print(LS_DEPTH_PAGING_ERROR)
            return
        if len(targets) > 1 and (paging_given or skip_given):
            self._print(LS_SEVERAL_PAGING_ERROR)
            return
        if len(targets) > 1:
            self._print(
                cmd_ls(
                    self.state,
                    targets[0],
                    skip=skip,
                    limit=limit,
                    all_items=all_items,
                    depth=depth,
                    more_targets=targets[1:],
                )
            )
            return
        self._print(
            cmd_ls(
                self.state,
                targets[0] if targets else None,
                skip=skip,
                limit=limit,
                all_items=all_items,
                depth=depth,
            )
        )

    def do_find(self, arg: str) -> None:
        """Find files by part of their name, in one call.

        Usage: find <text> [--folder <path or id>] [--limit N] [--skip N]
        Put -- before a text that starts with a dash.

        Lists files whose title or file name contains every word of <text>,
        ignoring case. Folders are not matched by name. Only files that ls
        would list in their folder are shown. Without --folder or a task
        scope, one word needs at least 3 letters or digits in a row.

        Examples:
          /> find annual report
          /> find budget --folder /Finance
        """
        try:
            parts = shlex.split(arg)
        except ValueError as e:
            self._print(f"find: {e}")
            return
        words: list[str] = []
        folder: str | None = None
        skip = 0
        limit = FIND_DEFAULT_LIMIT
        it = iter(parts)
        for part in it:
            if part == "--":
                words.extend(it)
                break
            name, sep, inline = part.partition("=")
            value: str | None
            if sep and name in ("--folder", "--limit", "--skip"):
                option, value = name, inline
            elif part in ("--folder", "--limit", "-l", "--skip"):
                # The next token is this option's value, also when it is "--".
                option, value = part, next(it, None)
                if value is None:
                    self._print(f"find: {part} needs a value")
                    return
            elif part.startswith("-") and len(part) > 1:
                self._print(f"find: unknown option {part}")
                return
            else:
                words.append(part)
                continue
            if option == "--folder":
                folder = value
                continue
            try:
                number = int(value)
            except ValueError:
                self._print(f"find: {option} needs a whole number")
                return
            if option == "--skip":
                skip = number
            else:
                limit = number
        self._print(
            cmd_find(self.state, " ".join(words), folder=folder, skip=skip, limit=limit)
        )

    # -- Folder operations --

    def do_mkdir(self, arg: str) -> None:
        """Create a folder by relative name or absolute path.

        Usage: mkdir <name>

        A relative name is created under the current directory. An absolute
        path (starting with /) is created from the root, including under
        /home-<userId>. Nested paths create the full hierarchy.

        Examples:
          /Reports> mkdir Q2
          Created: /Reports/Q2 (scope_pqr678)

          /Reports> mkdir "2025/Q1"
          Created: /Reports/2025/Q1 (scope_xyz999)

          /> mkdir /home-user_1/second-brain/clients/X
          Created: /home-user_1/second-brain/clients/X (scope_home1)
        """
        name = arg.strip()
        if not name:
            self._print("Usage: mkdir <name>")
            return
        self._print(cmd_mkdir(self.state, name))

    def do_rmdir(self, arg: str) -> None:
        """Delete a folder.

        Usage: rmdir <target> [--recursive|-r]

        Deletes a folder by name, path, or scope ID. Without --recursive,
        the folder must be empty. Use -r to delete everything inside.

        Examples:
          /Reports> rmdir Q2
          Deleted folder: /Reports/Q2

          /Reports> rmdir Q1 --recursive
          Deleted folder: /Reports/Q1

          /Reports> rmdir scope_abc123 -r
          Deleted folder: scope_abc123
        """
        parts = shlex.split(arg)
        if not parts:
            self._print("Usage: rmdir <target> [--recursive|-r]")
            return
        target = parts[0]
        recursive = "--recursive" in parts or "-r" in parts
        self._print(cmd_rmdir(self.state, target, recursive=recursive))

    def do_mvdir(self, arg: str) -> None:
        """Rename a folder.

        Usage: mvdir <old_name|scope_id> <new_name>

        Changes the folder's display name. The folder stays in the same
        parent directory.

        Examples:
          /Reports> mvdir Q1 "Q1-2025"
          Renamed folder -> Q1-2025

          /Reports> mvdir scope_abc123 "New Name"
          Renamed folder -> New Name
        """
        parts = shlex.split(arg)
        if len(parts) != 2:
            self._print("Usage: mvdir <old_name|scope_id> <new_name>")
            return
        self._print(cmd_mvdir(self.state, parts[0], parts[1]))

    # -- File operations --

    def do_upload(self, arg: str) -> None:
        """Upload a local file with versioning enabled (works like Linux cp).

        Usage: upload <local_path> [destination]

        Uploads a file from your local machine with immutable versioning
        enabled. The destination argument works like cp -- it can be a
        folder, a new filename, or both. MIME type is auto-detected from
        the file extension.

        Destination formats:
          (omitted)       Upload to current dir, keep original name
          .               Upload to current dir, keep original name
          newname.pdf     Upload to current dir, rename to newname.pdf
          subfolder/      Upload into subfolder, keep original name
          ./sub/new.pdf   Upload into sub, rename to new.pdf
          /abs/path/      Upload into absolute folder path
          scope_abc123    Upload into that scope ID

        Examples:
          /Reports> upload ./report.pdf
          Uploaded: report.pdf (cont_abc) to /Reports

          /Reports> upload ./report.pdf "Q1 Report.pdf"
          Uploaded: Q1 Report.pdf (cont_def) to /Reports

          /Reports> upload ./report.pdf Q1/
          Uploaded: report.pdf (cont_ghi) to /Reports/Q1

          /Reports> upload ./report.pdf /Archive/2025/
          Uploaded: report.pdf (cont_jkl) to /Archive/2025
        """
        parts = shlex.split(arg)
        if not parts:
            self._print("Usage: upload <local_path> [destination]")
            return
        local_path = parts[0]
        destination = parts[1] if len(parts) > 1 else None
        self._print(cmd_upload(self.state, local_path, destination))

    def do_versions(self, arg: str) -> None:
        """List archived versions for a file.

        Usage: versions <name|path|content_id> [--skip N] [--take N]

        Lists immutable versions for a file identified by its Unique
        path, name (matched in the current directory), or content ID
        (cont_...). Use the VERSION_ID column with restore-version.

        Examples:
          /Reports> versions annual.pdf
          /Reports> versions /Reports/Q1/annual.pdf
          /Reports> versions cont_mno345 --take 10
        """
        parts = shlex.split(arg)
        if not parts:
            self._print("Usage: versions <name|path|content_id> [--skip N] [--take N]")
            return

        name_or_id = parts[0]
        skip: int | None = None
        take: int | None = None
        i = 1
        while i < len(parts):
            if parts[i] == "--skip" and i + 1 < len(parts):
                try:
                    skip = int(parts[i + 1])
                except ValueError:
                    self._print(f"Invalid --skip: {parts[i + 1]}")
                    return
                i += 2
            elif parts[i] == "--take" and i + 1 < len(parts):
                try:
                    take = int(parts[i + 1])
                except ValueError:
                    self._print(f"Invalid --take: {parts[i + 1]}")
                    return
                i += 2
            else:
                self._print(f"Unknown option: {parts[i]}")
                return

        self._print(cmd_versions(self.state, name_or_id, skip=skip, take=take))

    def do_restore_version(self, arg: str) -> None:
        """Restore a file from a content version ID.

        Usage: restore-version <content_version_id>

        The content version ID is shown by the versions command.

        Example:
          /Reports> restore-version cver_abc123
          Restored: annual.pdf (cont_mno345) from version cver_abc123
        """
        content_version_id = arg.strip()
        if not content_version_id:
            self._print("Usage: restore-version <content_version_id>")
            return
        self._print(cmd_restore_version(self.state, content_version_id))

    def do_download(self, arg: str) -> None:
        """Download a file from the platform to your local machine.

        Usage: download <name|path|content_id> [local_path]

        Downloads a file identified by its Unique path, name (matched in
        the current directory), or content ID (cont_...). Saves to the
        specified local path, or the current working directory if omitted.

        Arguments:
          name_or_id    File path, file name, or content ID (cont_...)
          local_path    Optional local directory or file path

        Examples:
          /Reports> download annual.pdf
          Downloaded: annual.pdf -> /Users/me/annual.pdf

          /Reports> download annual.pdf ./downloads/
          Downloaded: annual.pdf -> ./downloads/annual.pdf

          /Reports> download /Reports/Q1/annual.pdf ./downloads/
          Downloaded: annual.pdf -> ./downloads/annual.pdf

          /Reports> download cont_mno345 ~/Desktop/
          Downloaded: cont_mno345 -> ~/Desktop/cont_mno345
        """
        parts = shlex.split(arg)
        if not parts:
            self._print("Usage: download <name|path|content_id> [local_path]")
            return
        name_or_id = parts[0]
        local_dest = parts[1] if len(parts) > 1 else None
        self._print(cmd_download(self.state, name_or_id, local_dest))

    def do_cite(self, arg: str) -> None:
        """Declare page citations for one or more files.

        Usage: cite <name|path|content_id> [...] [--pages RANGE] --read-method METHOD

        --read-method is mandatory (one of: text, vision, indexed). --pages is
        optional; omit it to cite the whole file. With several files, --pages
        and --read-method apply to each; a file that fails does not stop the
        others.

        Examples:
          /Reports> cite report.pdf --pages 3,5,7 --read-method text
          /Reports> cite /Reports/Q1/report.pdf --pages 3,5,7 --read-method vision
          /Reports> cite cont_abc123 --pages 1-4 --read-method indexed
          /Reports> cite notes.docx --read-method text
          /Reports> cite a.xlsx b.xlsx c.csv --read-method text
        """
        from unique_sdk.cli.commands.cite_file import (
            READ_METHODS,
            cmd_cite_file,
        )

        usage = "Usage: cite <name|path|content_id> [...] [--pages RANGE] --read-method METHOD"
        parts = shlex.split(arg)
        if not parts:
            self._print(usage)
            return
        pages: str | None = None
        read_method: str | None = None
        positional: list[str] = []
        index = 0
        while index < len(parts):
            token = parts[index]
            if token in ("--pages", "-p"):
                if index + 1 >= len(parts):
                    self._print("cite: --pages requires a value")
                    return
                pages = parts[index + 1]
                index += 2
            elif token in ("--read-method", "-m"):
                if index + 1 >= len(parts):
                    self._print(
                        "cite: --read-method requires a value (one of: "
                        f"{', '.join(READ_METHODS)})"
                    )
                    return
                read_method = parts[index + 1]
                index += 2
            else:
                positional.append(token)
                index += 1
        if not positional:
            self._print(usage)
            return
        if read_method is None:
            self._print(
                f"cite: --read-method is required (one of: {', '.join(READ_METHODS)})"
            )
            return
        for name_or_id in positional:
            self._print(cmd_cite_file(self.state, name_or_id, pages, read_method))

    def _parse_int(self, raw: str, flag: str) -> tuple[int | None, bool]:
        """Parse an int option value, returning (value, ok). Prints on failure."""
        try:
            return int(raw), True
        except ValueError:
            self._print(f"Invalid {flag}: {raw} (expected an integer)")
            return None, False

    def do_read(self, arg: str) -> None:
        """Read indexed text chunks for a known content ID (optionally by page).

        Usage: read <cont_id> [--page N | --from-page N --to-page M] [--max-chars N]

        Retrieves every indexed chunk for the document directly from the
        database — no vector search, no query string needed. Use --page for a
        single page or --from-page/--to-page for a range; a chunk spanning
        pages 2-4 is returned for any overlapping request.

        Use `search` to find documents by topic; use `read` once you have
        the content ID and want the full text.

        Examples:
          /Reports> read cont_abc123
          /Reports> read cont_abc123 --page 12
          /Reports> read cont_abc123 --from-page 5 --to-page 9
        """
        from unique_sdk.cli.commands.read import cmd_read

        parts = shlex.split(arg)
        usage = (
            "Usage: read <cont_id> "
            "[--page N | --from-page N --to-page M] [--max-chars N]"
        )
        if not parts:
            self._print(usage)
            return

        cont_id: str | None = None
        page: int | None = None
        from_page: int | None = None
        to_page: int | None = None
        max_chars: int | None = None

        int_flags = ("--page", "-p", "--from-page", "--to-page", "--max-chars")
        i = 0
        while i < len(parts):
            tok = parts[i]
            if tok in int_flags:
                if i + 1 >= len(parts):
                    self._print(f"Missing value for {tok}")
                    return
                value, ok = self._parse_int(parts[i + 1], tok)
                if not ok:
                    return
                if tok in ("--page", "-p"):
                    page = value
                elif tok == "--from-page":
                    from_page = value
                elif tok == "--to-page":
                    to_page = value
                else:  # --max-chars
                    max_chars = value
                i += 2
            elif cont_id is None:
                cont_id = tok
                i += 1
            else:
                self._print(f"Unknown argument: {tok}")
                return

        if cont_id is None:
            self._print(usage)
            return
        if page is not None and (from_page is not None or to_page is not None):
            self._print("read: use either --page or --from-page/--to-page, not both")
            return
        if page is not None:
            from_page = page
            to_page = page

        self._print(
            cmd_read(
                self.state,
                cont_id,
                from_page=from_page,
                to_page=to_page,
                max_chars=max_chars,
            )
        )

    def do_rm(self, arg: str) -> None:
        """Delete a file.

        Usage: rm <name|path|content_id>

        Permanently deletes a file by its Unique path, name (matched in
        the current directory), or content ID.

        Examples:
          /Reports> rm annual.pdf
          Deleted: annual.pdf (cont_mno345)

          /Reports> rm /Reports/Q1/annual.pdf
          Deleted: annual.pdf (cont_mno345)

          /Reports> rm cont_xyz789
          Deleted: cont_xyz789 (cont_xyz789)
        """
        name_or_id = arg.strip()
        if not name_or_id:
            self._print("Usage: rm <name|path|content_id>")
            return
        self._print(cmd_rm(self.state, name_or_id))

    def do_mv(self, arg: str) -> None:
        """Rename a file.

        Usage: mv <old_name|path|content_id> <new_name>

        Changes the file's display title. The content ID and location
        remain the same.

        Examples:
          /Reports> mv annual.pdf annual-2025.pdf
          Renamed: annual.pdf -> annual-2025.pdf

          /Reports> mv /Reports/Q1/annual.pdf annual-2025.pdf
          Renamed: annual.pdf -> annual-2025.pdf

          /Reports> mv cont_abc123 "New Title.pdf"
          Renamed: cont_abc123 -> New Title.pdf
        """
        parts = shlex.split(arg)
        if len(parts) != 2:
            self._print("Usage: mv <old_name|path|content_id> <new_name>")
            return
        self._print(cmd_mv_file(self.state, parts[0], parts[1]))

    # -- Search --

    def do_search(self, arg: str) -> None:
        """Search the knowledge base using combined search.

        Usage: search <query> [--folder <path|id>] [--metadata key=value ...] [--limit N]

        Performs a combined (vector + full-text) search across the knowledge
        base. By default searches within the current directory scope with a
        limit of 200 results.

        Options:
          --folder <path|id>     Restrict search to a specific folder
          --metadata <key=value> Filter by metadata field (can be repeated)
          --limit <N>            Maximum number of results (default: 200)

        Examples:
          /Reports> search "revenue growth"
          /Reports> search "quarterly earnings" --folder /Reports/Q1 --limit 10
          /> search "AI strategy" --folder scope_abc123
          /> search "compliance" --metadata department=Legal --metadata year=2025
        """
        parts = shlex.split(arg)
        if not parts:
            self._print(
                "Usage: search <query> [--folder <path|id>] "
                "[--metadata key=value ...] [--limit N]"
            )
            return

        query_parts: list[str] = []
        folder: str | None = None
        metadata: list[tuple[str, str]] = []
        limit = 200

        i = 0
        while i < len(parts):
            if parts[i] in ("--folder", "-f") and i + 1 < len(parts):
                folder = parts[i + 1]
                i += 2
            elif parts[i] in ("--metadata", "-m") and i + 1 < len(parts):
                kv = parts[i + 1]
                if "=" in kv:
                    k, v = kv.split("=", 1)
                    metadata.append((k, v))
                else:
                    self._print(f"Invalid metadata format: {kv} (expected key=value)")
                    return
                i += 2
            elif parts[i] in ("--limit", "-l") and i + 1 < len(parts):
                try:
                    limit = int(parts[i + 1])
                except ValueError:
                    self._print(f"Invalid limit: {parts[i + 1]}")
                    return
                i += 2
            else:
                query_parts.append(parts[i])
                i += 1

        query = " ".join(query_parts)
        if not query:
            self._print(
                "Usage: search <query> [--folder <path|id>] "
                "[--metadata key=value ...] [--limit N]"
            )
            return

        self._print(
            cmd_search(
                self.state,
                query,
                folder=folder,
                metadata=metadata if metadata else None,
                limit=limit,
            )
        )

    # -- MCP --

    def do_mcp(self, arg: str) -> None:
        """Call an MCP server tool with a JSON payload.

        Usage: mcp -c <chat_id> -m <message_id> '<json>'
               mcp -c <chat_id> -m <message_id> --file <path>
               mcp -c <chat_id> -m <message_id> --stdin

        Calls an MCP tool via the Unique platform. The JSON payload
        must contain "name" and (optionally) "arguments":

          {"name": "tool_name", "arguments": {"param": "value"}}

        Options:
          -c / --chat-id <id>      Chat ID (required)
          -m / --message-id <id>   Message ID (required)
          -f / --file <path>       Read JSON payload from a file
          --stdin                  Read JSON payload from stdin

        Examples:
          /> mcp -c chat_123 -m msg_456 '{"name": "search", "arguments": {"q": "test"}}'
          /> mcp -c chat_123 -m msg_456 --file payload.json
        """
        parts = shlex.split(arg)
        if not parts:
            self._print(
                "Usage: mcp -c <chat_id> -m <message_id> '<json>'\n"
                "       mcp -c <chat_id> -m <message_id> --file <path>"
            )
            return

        chat_id: str | None = None
        message_id: str | None = None
        file_path: str | None = None
        use_stdin = False
        positional: list[str] = []

        i = 0
        while i < len(parts):
            if parts[i] in ("--chat-id", "-c") and i + 1 < len(parts):
                chat_id = parts[i + 1]
                i += 2
            elif parts[i] in ("--message-id", "-m") and i + 1 < len(parts):
                message_id = parts[i + 1]
                i += 2
            elif parts[i] in ("--file", "-f") and i + 1 < len(parts):
                file_path = parts[i + 1]
                i += 2
            elif parts[i] == "--stdin":
                use_stdin = True
                i += 1
            else:
                positional.append(parts[i])
                i += 1

        if not chat_id:
            self._print("Error: --chat-id / -c is required.")
            return
        if not message_id:
            self._print("Error: --message-id / -m is required.")
            return

        payload = " ".join(positional) if positional else None

        self._print(
            cmd_mcp(
                self.state,
                chat_id=chat_id,
                message_id=message_id,
                payload=payload,
                file=file_path,
                stdin=use_stdin,
            )
        )

    # -- Elicitations --

    def do_elicit(self, arg: str) -> None:
        """Ask the user a question via the Unique elicitation API.

        Usage: elicit <subcommand> [options]

        Subcommands:
          ask <message> [options]      Ask and wait synchronously for the answer
          create <message> [options]   Create without waiting
          pending                      List pending elicitations
          get <id>                     Show one elicitation
          wait <id> [options]          Poll until answered / expired
          respond <id> [options]       Respond on behalf of the user

        Ask / create options:
          --tool-name / -t <name>      Tool label shown in the UI
          --schema <json>              JSON schema for form fields
          --url <url>                  External URL (create with --mode URL)
          --mode FORM|URL              Display mode (create only, default: FORM)
          --chat-id / -c <id>          Associated chat ID
          --message-id / -m <id>       Associated message ID
          --expires-in <seconds>       Auto-expire the request. For ask, this
                                       decouples expiry from --timeout
                                       (defaults to --timeout when omitted)
          --timeout <seconds>          (ask / wait) max wait time, default 7200;
                                       for ask this also sets when it expires
                                       unless --expires-in is given
          --poll-interval <seconds>    (ask / wait) poll frequency, default 2
          --external-id <id>           External identifier (create only)
          --metadata key=value         Metadata (repeatable)

        Respond options:
          --action ACCEPT|DECLINE|CANCEL|REJECT  Action (required)
          --content <json>                Response body (required for ACCEPT)

        Examples:
          /> elicit ask "Which quarter should I report on? (Q1 or Q2)"
          /> elicit ask "Confirm delete" --timeout 60
          /> elicit pending
          /> elicit get elicit_abc123
          /> elicit wait elicit_abc123
          /> elicit respond elicit_abc123 --action DECLINE
        """
        parts = shlex.split(arg)
        if not parts:
            self._print(
                "Usage: elicit <ask|create|pending|get|wait|respond> [options]\n"
                "Type 'help elicit' for details."
            )
            return

        subcmd = parts[0]
        rest = parts[1:]

        if subcmd == "pending":
            self._print(cmd_elicit_pending(self.state))
        elif subcmd == "get":
            if not rest:
                self._print("Usage: elicit get <elicitation_id>")
                return
            self._print(cmd_elicit_get(self.state, rest[0]))
        elif subcmd == "ask":
            self._elicit_ask(rest)
        elif subcmd == "create":
            self._elicit_create(rest)
        elif subcmd == "wait":
            if not rest:
                self._print("Usage: elicit wait <elicitation_id> [options]")
                return
            self._elicit_wait(rest[0], rest[1:])
        elif subcmd == "respond":
            if not rest:
                self._print("Usage: elicit respond <elicitation_id> [options]")
                return
            self._elicit_respond(rest[0], rest[1:])
        else:
            self._print(
                f"Unknown subcommand: {subcmd}\n"
                "Usage: elicit <ask|create|pending|get|wait|respond> [options]"
            )

    def _elicit_parse_common(
        self,
        parts: list[str],
    ) -> dict[str, Any] | None:
        """Parse options common to ask / create / wait / respond.

        Returns a dict with parsed values, or None on error (already printed).
        The caller extracts the keys it cares about.
        """
        out: dict[str, Any] = {
            "message": None,
            "tool_name": None,
            "schema": None,
            "url": None,
            "mode": None,
            "chat_id": None,
            "message_id": None,
            "expires_in_seconds": None,
            "external_elicitation_id": None,
            "timeout": DEFAULT_WAIT_TIMEOUT_SECONDS,
            "poll_interval": 2.0,
            "action": None,
            "content": None,
            "metadata": [],
            "visible": True,
            "assistant_id": None,
            "placeholder_text": None,
            "cleanup_mode": None,
        }
        positional: list[str] = []

        i = 0
        while i < len(parts):
            tok = parts[i]
            if tok in ("--tool-name", "-t") and i + 1 < len(parts):
                out["tool_name"] = parts[i + 1]
                i += 2
            elif tok == "--schema" and i + 1 < len(parts):
                out["schema"] = parts[i + 1]
                i += 2
            elif tok == "--url" and i + 1 < len(parts):
                out["url"] = parts[i + 1]
                i += 2
            elif tok == "--mode" and i + 1 < len(parts):
                out["mode"] = parts[i + 1]
                i += 2
            elif tok in ("--chat-id", "-c") and i + 1 < len(parts):
                out["chat_id"] = parts[i + 1]
                i += 2
            elif tok in ("--message-id", "-m") and i + 1 < len(parts):
                out["message_id"] = parts[i + 1]
                i += 2
            elif tok == "--expires-in" and i + 1 < len(parts):
                try:
                    out["expires_in_seconds"] = int(parts[i + 1])
                except ValueError:
                    self._print(f"Invalid --expires-in: {parts[i + 1]}")
                    return None
                i += 2
            elif tok == "--external-id" and i + 1 < len(parts):
                out["external_elicitation_id"] = parts[i + 1]
                i += 2
            elif tok == "--timeout" and i + 1 < len(parts):
                try:
                    out["timeout"] = int(parts[i + 1])
                except ValueError:
                    self._print(f"Invalid --timeout: {parts[i + 1]}")
                    return None
                i += 2
            elif tok == "--poll-interval" and i + 1 < len(parts):
                try:
                    out["poll_interval"] = float(parts[i + 1])
                except ValueError:
                    self._print(f"Invalid --poll-interval: {parts[i + 1]}")
                    return None
                i += 2
            elif tok == "--action" and i + 1 < len(parts):
                out["action"] = parts[i + 1]
                i += 2
            elif tok == "--content" and i + 1 < len(parts):
                out["content"] = parts[i + 1]
                i += 2
            elif tok == "--metadata" and i + 1 < len(parts):
                kv = parts[i + 1]
                if "=" not in kv:
                    self._print(f"Invalid metadata format: {kv} (expected key=value)")
                    return None
                k, v = kv.split("=", 1)
                out["metadata"].append((k, v))
                i += 2
            elif tok == "--no-visible":
                out["visible"] = False
                i += 1
            elif tok == "--visible":
                out["visible"] = True
                i += 1
            elif tok == "--assistant-id" and i + 1 < len(parts):
                out["assistant_id"] = parts[i + 1]
                i += 2
            elif tok == "--placeholder-text" and i + 1 < len(parts):
                out["placeholder_text"] = parts[i + 1]
                i += 2
            elif tok == "--cleanup" and i + 1 < len(parts):
                mode = parts[i + 1].lower()
                if mode not in ("collapse", "delete"):
                    self._print(
                        f"Invalid --cleanup: {parts[i + 1]} (expected collapse or delete)"
                    )
                    return None
                out["cleanup_mode"] = mode
                i += 2
            else:
                positional.append(tok)
                i += 1

        if positional:
            out["message"] = " ".join(positional)
        return out

    def _elicit_ask(self, parts: list[str]) -> None:
        """Parse and run ``elicit ask``."""
        opts = self._elicit_parse_common(parts)
        if opts is None:
            return
        message = opts["message"]
        if not message:
            self._print("Usage: elicit ask <message> [options]")
            return

        ask_kwargs: dict[str, Any] = {
            "message": message,
            "tool_name": opts["tool_name"] or "agent_question",
            "schema": opts["schema"],
            "chat_id": opts["chat_id"],
            "message_id": opts["message_id"],
            "timeout": opts["timeout"],
            "expires_in_seconds": opts["expires_in_seconds"],
            "poll_interval": opts["poll_interval"],
            "metadata": opts["metadata"] or None,
            "visible": opts["visible"],
            "assistant_id": opts["assistant_id"],
        }
        if opts["placeholder_text"] is not None:
            ask_kwargs["placeholder_text"] = opts["placeholder_text"]
        if opts["cleanup_mode"] is not None:
            ask_kwargs["cleanup_mode"] = opts["cleanup_mode"]
        self._print(cmd_elicit_ask(self.state, **ask_kwargs))

    def _elicit_create(self, parts: list[str]) -> None:
        """Parse and run ``elicit create``."""
        opts = self._elicit_parse_common(parts)
        if opts is None:
            return
        message = opts["message"]
        if not message:
            self._print(
                "Usage: elicit create <message> [--mode FORM|URL] --tool-name <name> [options]"
            )
            return
        if not opts["tool_name"]:
            self._print("Error: --tool-name / -t is required.")
            return

        create_kwargs: dict[str, Any] = {
            "mode": opts["mode"] or "FORM",
            "message": message,
            "tool_name": opts["tool_name"],
            "schema": opts["schema"],
            "url": opts["url"],
            "chat_id": opts["chat_id"],
            "message_id": opts["message_id"],
            "expires_in_seconds": opts["expires_in_seconds"],
            "external_elicitation_id": opts["external_elicitation_id"],
            "metadata": opts["metadata"] or None,
            "visible": opts["visible"],
            "assistant_id": opts["assistant_id"],
        }
        if opts["placeholder_text"] is not None:
            create_kwargs["placeholder_text"] = opts["placeholder_text"]
        if opts["cleanup_mode"] is not None:
            create_kwargs["cleanup_mode"] = opts["cleanup_mode"]
        self._print(cmd_elicit_create(self.state, **create_kwargs))

    def _elicit_wait(self, elicitation_id: str, parts: list[str]) -> None:
        """Parse and run ``elicit wait``."""
        opts = self._elicit_parse_common(parts)
        if opts is None:
            return
        self._print(
            cmd_elicit_wait(
                self.state,
                elicitation_id,
                timeout=opts["timeout"],
                poll_interval=opts["poll_interval"],
            )
        )

    def _elicit_respond(self, elicitation_id: str, parts: list[str]) -> None:
        """Parse and run ``elicit respond``."""
        opts = self._elicit_parse_common(parts)
        if opts is None:
            return
        if not opts["action"]:
            self._print("Error: --action ACCEPT|DECLINE|CANCEL|REJECT is required.")
            return
        self._print(
            cmd_elicit_respond(
                self.state,
                elicitation_id,
                action=opts["action"],
                content=opts["content"],
            )
        )

    # -- Scheduled tasks --

    def do_schedule(self, arg: str) -> None:
        """Manage cron-based scheduled tasks.

        Usage: schedule <subcommand> [options]

        Subcommands:
          list                    List all scheduled tasks
          get <task_id>           Get details of a task
          create [options]        Create a new scheduled task
          update <task_id> [opts] Update an existing task
          delete <task_id>        Delete a task

        Create options:
          --cron / -c <expr>      Cron expression (required)
          --assistant / -a <id>   Assistant ID (required)
          --prompt / -p <text>    Prompt text (required)
          --timezone / -tz <tz>   IANA timezone (required)
          --name / -n <text>      Short label shown in the UI (optional)
          --chat-id <id>          Chat to continue (optional)
          --disabled              Create in disabled state

        Update options:
          --cron / -c <expr>      Updated cron expression
          --timezone / -tz <tz>   IANA timezone (required with --cron)
          --assistant / -a <id>   Updated assistant ID
          --prompt / -p <text>    Updated prompt
          --name / -n <text>      Updated label ('none' to clear)
          --chat-id <id>          Updated chat ID ('none' to clear)
          --enable                Enable the task
          --disable               Disable the task

        Examples:
          /> schedule list
          /> schedule get clx3ghi4f0003mnopqr345678
          /> schedule create -c "0 9 * * 1-5" -tz Europe/Zurich -a clx1abc -p "Daily report" -n "Daily report"
          /> schedule update clx3ghi4f --disable
          /> schedule delete clx3ghi4f0003mnopqr345678
        """
        parts = shlex.split(arg)
        if not parts:
            self._print(
                "Usage: schedule <list|get|create|update|delete> [options]\n"
                "Type 'help schedule' for details."
            )
            return

        subcmd = parts[0]
        rest = parts[1:]

        if subcmd == "list":
            self._print(cmd_schedule_list(self.state))

        elif subcmd == "get":
            if not rest:
                self._print("Usage: schedule get <task_id>")
                return
            self._print(cmd_schedule_get(self.state, rest[0]))

        elif subcmd == "create":
            self._schedule_create(rest)

        elif subcmd == "update":
            if not rest:
                self._print("Usage: schedule update <task_id> [options]")
                return
            self._schedule_update(rest[0], rest[1:])

        elif subcmd == "delete":
            if not rest:
                self._print("Usage: schedule delete <task_id>")
                return
            self._print(cmd_schedule_delete(self.state, rest[0]))

        else:
            self._print(
                f"Unknown subcommand: {subcmd}\n"
                "Usage: schedule <list|get|create|update|delete> [options]"
            )

    def _schedule_create(self, parts: list[str]) -> None:
        """Parse and execute schedule create."""
        cron: str | None = None
        assistant_id: str | None = None
        prompt: str | None = None
        timezone: str | None = None
        name: str | None = None
        chat_id: str | None = None
        disabled = False

        i = 0
        while i < len(parts):
            if parts[i] in ("--cron", "-c") and i + 1 < len(parts):
                cron = parts[i + 1]
                i += 2
            elif parts[i] in ("--assistant", "-a") and i + 1 < len(parts):
                assistant_id = parts[i + 1]
                i += 2
            elif parts[i] in ("--prompt", "-p") and i + 1 < len(parts):
                prompt = parts[i + 1]
                i += 2
            elif parts[i] in ("--timezone", "-tz") and i + 1 < len(parts):
                timezone = parts[i + 1]
                i += 2
            elif parts[i] in ("--name", "-n") and i + 1 < len(parts):
                name = parts[i + 1]
                i += 2
            elif parts[i] == "--chat-id" and i + 1 < len(parts):
                chat_id = parts[i + 1]
                i += 2
            elif parts[i] == "--disabled":
                disabled = True
                i += 1
            else:
                self._print(f"Unknown option: {parts[i]}")
                return

        if not cron or not assistant_id or not prompt or not timezone:
            self._print(
                "Usage: schedule create --cron <expr> --assistant <id> --prompt <text> "
                "--timezone <tz> [--name <text>] [--chat-id <id>] [--disabled]"
            )
            return

        self._print(
            cmd_schedule_create(
                self.state,
                cron=cron,
                assistant_id=assistant_id,
                prompt=prompt,
                timezone=timezone,
                name=name,
                chat_id=chat_id,
                enabled=not disabled,
            )
        )

    def _schedule_update(self, task_id: str, parts: list[str]) -> None:
        """Parse and execute schedule update."""
        cron: str | None = None
        assistant_id: str | None = None
        prompt: str | None = None
        name: str | None = None
        chat_id: str | None = None
        timezone: str | None = None
        enable = False
        disable = False

        i = 0
        while i < len(parts):
            if parts[i] in ("--cron", "-c") and i + 1 < len(parts):
                cron = parts[i + 1]
                i += 2
            elif parts[i] in ("--assistant", "-a") and i + 1 < len(parts):
                assistant_id = parts[i + 1]
                i += 2
            elif parts[i] in ("--prompt", "-p") and i + 1 < len(parts):
                prompt = parts[i + 1]
                i += 2
            elif parts[i] in ("--timezone", "-tz") and i + 1 < len(parts):
                timezone = parts[i + 1]
                i += 2
            elif parts[i] in ("--name", "-n") and i + 1 < len(parts):
                name = "" if parts[i + 1].lower() == "none" else parts[i + 1]
                i += 2
            elif parts[i] == "--chat-id" and i + 1 < len(parts):
                chat_id = "" if parts[i + 1].lower() == "none" else parts[i + 1]
                i += 2
            elif parts[i] == "--enable":
                enable = True
                i += 1
            elif parts[i] == "--disable":
                disable = True
                i += 1
            else:
                self._print(f"Unknown option: {parts[i]}")
                return

        if enable and disable:
            self._print("schedule: cannot use --enable and --disable together")
            return

        enabled: bool | None = None
        if enable:
            enabled = True
        elif disable:
            enabled = False

        self._print(
            cmd_schedule_update(
                self.state,
                task_id,
                cron=cron,
                assistant_id=assistant_id,
                prompt=prompt,
                name=name,
                chat_id=chat_id,
                timezone=timezone,
                enabled=enabled,
            )
        )

    # -- Shell control --

    def do_exit(self, _arg: str) -> bool:
        """Exit the interactive shell. Ctrl+D also works."""
        return True

    def do_quit(self, _arg: str) -> bool:
        """Exit the interactive shell. Same as 'exit'."""
        return True

    do_EOF = do_exit

    def emptyline(self) -> bool:
        return False

    def default(self, line: str) -> None:
        if line.startswith("restore-version"):
            self.do_restore_version(line[len("restore-version") :].strip())
            return
        self._print(
            f"Unknown command: {line.split()[0]}. Type 'help' for available commands."
        )
