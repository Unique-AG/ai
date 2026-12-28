"""Click entry point with one-shot subcommands and interactive shell mode."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import click
from click.core import ParameterSource

from unique_sdk.cli import __version__
from unique_sdk.cli.commands.agentic_table import (
    cmd_cell_history,
    cmd_get_cell,
    cmd_get_sheet,
    cmd_list_exports,
)
from unique_sdk.cli.commands.agentic_table import (
    is_error_output as _is_agentic_table_error_output,
)
from unique_sdk.cli.commands.agentic_table_write import (
    cmd_create_sheet,
    cmd_delete_row,
    cmd_export,
    cmd_import,
    cmd_rerun_row,
    cmd_set_cell,
)
from unique_sdk.cli.commands.browser import (
    cmd_browser_action,
    cmd_browser_control,
    cmd_browser_download,
    cmd_browser_status,
)
from unique_sdk.cli.commands.browser import (
    is_error_output as _is_browser_error_output,
)
from unique_sdk.cli.commands.cite_file import cmd_cite_file
from unique_sdk.cli.commands.cite_file import (
    is_error_output as _is_cite_error_output,
)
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
from unique_sdk.cli.commands.files import (
    is_permission_denied_output as _is_permission_denied_output,
)
from unique_sdk.cli.commands.files import (
    is_upload_error_output as _is_upload_error_output,
)
from unique_sdk.cli.commands.find import (
    FIND_DEFAULT_LIMIT,
    FIND_MAX_LIMIT,
    cmd_find,
)
from unique_sdk.cli.commands.find import (
    is_find_error_output as _is_find_error_output,
)
from unique_sdk.cli.commands.folders import cmd_mkdir, cmd_mvdir, cmd_rmdir
from unique_sdk.cli.commands.folders import (
    is_mkdir_error_output as _is_mkdir_error_output,
)
from unique_sdk.cli.commands.ls_tree import LS_MAX_DEPTH
from unique_sdk.cli.commands.mcp import cmd_mcp
from unique_sdk.cli.commands.mcp import (
    is_error_output as _is_mcp_error_output,
)
from unique_sdk.cli.commands.navigation import (
    LS_DEFAULT_LIMIT,
    LS_DEPTH_PAGING_ERROR,
    LS_MAX_LIMIT,
    LS_SEVERAL_PAGING_ERROR,
    cmd_cd,
    cmd_ls,
    cmd_pwd,
)
from unique_sdk.cli.commands.navigation import (
    is_ls_error_output as _is_ls_error_output,
)
from unique_sdk.cli.commands.read import cmd_read
from unique_sdk.cli.commands.read import (
    is_error_output as _is_read_error_output,
)
from unique_sdk.cli.commands.scheduled_tasks import (
    SCHEDULE_ERROR_PREFIX,
    cmd_schedule_create,
    cmd_schedule_delete,
    cmd_schedule_get,
    cmd_schedule_list,
    cmd_schedule_update,
)
from unique_sdk.cli.commands.scheduled_tasks import (
    is_error_output as _is_schedule_error_output,
)
from unique_sdk.cli.commands.search import (
    cmd_search,
    cmd_search_many,
    cmd_uploaded_search,
)
from unique_sdk.cli.commands.search import (
    is_error_output as _is_search_error_output,
)
from unique_sdk.cli.commands.search import (
    is_uploaded_search_error_output as _is_uploaded_search_error_output,
)
from unique_sdk.cli.commands.subagent import cmd_subagent
from unique_sdk.cli.commands.subagent import (
    is_error_output as _is_subagent_error_output,
)
from unique_sdk.cli.commands.user_memory import (
    MAX_STDIN_BYTES,
    MEMORY_ERROR_PREFIX,
    access_denied_output,
    cmd_memory_read,
    cmd_memory_write,
    memory_access_enabled,
)
from unique_sdk.cli.commands.user_memory import (
    is_error_output as _is_memory_error_output,
)
from unique_sdk.cli.commands.web_search import (
    QUERY_REVIEW_WAIT_TIMEOUT_SECONDS,
    cmd_web_crawl,
    cmd_web_search,
    cmd_web_search_many,
    cmd_web_search_resume,
)
from unique_sdk.cli.commands.web_search import (
    is_error_output as _is_web_search_error_output,
)
from unique_sdk.cli.commands.web_search_config import ENV_CONFIG_PATH
from unique_sdk.cli.config import load_config
from unique_sdk.cli.identity import (
    TurnIdentityError,
    resolve_chat_id,
    resolve_message_id,
)
from unique_sdk.cli.shell import UniqueShell
from unique_sdk.cli.state import ShellState


def _resolve_cli_message_id(
    ctx: click.Context,
    explicit: str | None,
    *,
    required: bool = False,
) -> str | None:
    """Resolve message id for Click commands; exit on turn-identity errors.

    When *required* is True and no source yields a value, exits with code 2.
    """
    try:
        resolved = resolve_message_id(explicit)
    except TurnIdentityError as exc:
        click.echo(f"Error: {exc}", err=True)
        ctx.exit(2)
    if required and not resolved:
        click.echo(
            "Error: message id is required. Pass --message-id, or set "
            "UNIQUE_TURN_IDENTITY_FILE / UNIQUE_MESSAGE_ID.",
            err=True,
        )
        ctx.exit(2)
    return resolved


def _resolve_cli_chat_id(
    ctx: click.Context,
    explicit: str | None,
    *,
    required: bool = False,
) -> str | None:
    """Resolve chat id for Click commands; exit on turn-identity errors.

    Preboot-placeholder ids (``chat_preboot*``) are re-resolved through the
    turn-identity file so adopted preboot clients never send a chat id the
    platform will reject as nonexistent.
    """
    try:
        resolved = resolve_chat_id(explicit)
    except TurnIdentityError as exc:
        click.echo(f"Error: {exc}", err=True)
        ctx.exit(2)
    if required and not resolved:
        click.echo(
            "Error: chat id is required. Pass --chat-id, or set "
            "UNIQUE_TURN_IDENTITY_FILE / UNIQUE_CHAT_ID.",
            err=True,
        )
        ctx.exit(2)
    return resolved


MAIN_HELP = """\
Unique CLI -- Linux-like file explorer for the Unique AI Platform.

Browse, manage, and search files and folders in the Unique knowledge base
using familiar commands (cd, ls, mkdir, rm, mv, etc.) as if connected to
a remote server via SSH.

\b
Modes:
  Interactive shell   Run without a subcommand to enter the REPL.
  One-shot command    Run with a subcommand (e.g. unique-cli ls /Reports).

\b
Required environment variables:
  UNIQUE_USER_ID      User ID for API requests
  UNIQUE_COMPANY_ID   Company ID for API requests

\b
Optional:
  UNIQUE_API_KEY      API key (not needed on localhost / secured cluster)
  UNIQUE_APP_ID       Application identifier (not needed on localhost / secured cluster)
  UNIQUE_API_BASE     API base URL (default: https://gateway.unique.app/public/chat-gen2)

\b
Path formats accepted by all commands:
  Reports             Relative name (resolved from current directory)
  /Company/Reports    Absolute path (from root)
  scope_abc123        Scope ID (resolved directly)

\b
File identifiers:
  report.pdf          File name (matched in current directory)
  /Reports/report.pdf File path (absolute or relative)
  cont_abc123         Content ID (used directly)

\b
Examples:
  unique-cli                        Launch interactive shell
  unique-cli ls                     List root folders
  unique-cli ls /Reports            List a specific folder
  unique-cli find "annual report"   Find files by part of their name
  unique-cli search "revenue" -l 50 Search with custom limit
  unique-cli upload ./file.pdf      Upload versioned to current folder
  unique-cli download cont_abc123   Download by content ID
  unique-cli versions cont_abc123   List archived file versions
  unique-cli restore-version cver_1 Restore a file from a version
  unique-cli elicit ask "Which?"    Ask the user a question synchronously
  unique-cli memory read            Show your memory profile and its version
  unique-cli subagent Legal "Review" Invoke a connected space/subagent
  unique-cli web-search search "x"  Search the web via the public API
  unique-cli web-search crawl URL   Crawl a URL via the public API
  unique-cli browser get-dom        Read the user's live Chrome tab (a11y tree)
  unique-cli agentic-table get-sheet mt_abc123  Show a magic-table sheet summary
"""


class LazyState:
    """Lazily initializes ShellState on first access so --help works without env vars."""

    @staticmethod
    def get(ctx: click.Context) -> ShellState:
        if ctx.obj is None:
            config = load_config()
            ctx.obj = ShellState(config)
        return ctx.obj


def emit(
    output: str,
    *,
    is_error: Callable[[str], bool] = _is_permission_denied_output,
) -> None:
    """Print a command's *output* and exit non-zero when it is an error.

    Errors (e.g. a scope denial) are written to stderr and raise
    ``SystemExit(1)`` so agent ``&&`` chains stop cleanly; successful output
    goes to stdout. The default predicate matches the ``<cmd>: permission
    denied`` shape shared by the scope-gated commands; pass ``is_error`` for
    commands with their own error-detection helper (cite/read/search/...).
    """
    if is_error(output):
        click.echo(output, err=True)
        raise SystemExit(1)
    click.echo(output)


@click.group(invoke_without_command=True, help=MAIN_HELP)
@click.version_option(version=__version__, prog_name="unique-cli")
@click.pass_context
def main(ctx: click.Context) -> None:
    if ctx.invoked_subcommand is None:
        state = LazyState.get(ctx)
        shell = UniqueShell(state)
        shell.intro = (
            f"Unique File System v{__version__}\n"
            f"Connected as {state.config.user_id} @ {state.config.company_id}\n"
            f"Type 'help' for available commands.\n"
        )
        shell.cmdloop()


@main.command()
@click.pass_context
def pwd(ctx: click.Context) -> None:
    """Print the current working directory path.

    \b
    Shows the full path of your position in the Unique folder
    hierarchy. At startup the directory is always /.
    """
    click.echo(cmd_pwd(LazyState.get(ctx)))


@main.command()
@click.argument("target", default="/")
@click.pass_context
def cd(ctx: click.Context, target: str) -> None:
    """Change the current working directory.

    \b
    TARGET can be:
      folder name       Resolved relative to the current directory
      /absolute/path    Resolved from root
      scope_abc123      Scope ID, resolved directly
      ..                Parent directory
      /                 Root directory

    \b
    Examples:
      unique-cli cd Reports
      unique-cli cd /Company/Reports/Q1
      unique-cli cd scope_abc123
    """
    click.echo(cmd_cd(LazyState.get(ctx), target))


@main.command()
@click.argument("targets", nargs=-1)
@click.option(
    "--limit",
    "-l",
    type=int,
    default=LS_DEFAULT_LIMIT,
    show_default=True,
    help=f"Max folders and max files to show (1-{LS_MAX_LIMIT}).",
)
@click.option(
    "--skip",
    type=int,
    default=0,
    show_default=True,
    help="Skip this many folders and files first (for paging).",
)
@click.option(
    "--all",
    "-a",
    "all_items",
    is_flag=True,
    help=f"Show up to {LS_MAX_LIMIT} folders and {LS_MAX_LIMIT} files.",
)
@click.option(
    "--depth",
    "-d",
    type=int,
    default=1,
    show_default=True,
    help=f"Folder levels to list as one tree (1-{LS_MAX_DEPTH}).",
)
@click.pass_context
def ls(
    ctx: click.Context,
    targets: tuple[str, ...],
    limit: int,
    skip: int,
    all_items: bool,
    depth: int,
) -> None:
    """List folders and files in a directory.

    \b
    Without TARGET, lists the current directory. With TARGET, lists
    the specified folder (by name, absolute path, or scope ID).
    Shows 50 folders and 50 files by default. When a folder holds more,
    the output says "showing ... of N" and prints the command for the
    rest: use --skip to page, --limit to show more, or --all.

    \b
    Output columns: TYPE  NAME  ID  SIZE  UPDATED
      DIR   Reports/     scope_abc123              2025-03-01 10:00
      FILE  readme.txt   cont_ghi789     1.2 KB    2025-03-10 09:00

    \b
    Examples:
      unique-cli ls              List root folders
      unique-cli ls /Reports     List a specific path
      unique-cli ls scope_abc    List by scope ID
      unique-cli ls /Reports --skip 50    Next page of a large folder
      unique-cli ls /Reports --all        Up to 1000 folders and files
      unique-cli ls /Reports --depth 3    Three levels as one tree
      unique-cli ls scope_a scope_b --depth 2    Several folders as one tree

    \b
    With --depth N (up to 5), folders up to N levels deep and the files in
    the folders above level N are shown as an indented tree of NAME and ID.
    Files inside level-N folders are counted as "(+K files below)".
    At most 200 folders and 500 files: a cut listing ends with
    "Continue with:" and the exact commands that list the rest; one such
    command can name several folders, which are then listed as one tree.
    --skip starts the target's own subfolders and files at that row.
    """
    paging_given = any(
        ctx.get_parameter_source(name) is not ParameterSource.DEFAULT
        for name in ("limit", "all_items")
    )
    if depth != 1 and paging_given:
        emit(LS_DEPTH_PAGING_ERROR, is_error=_is_ls_error_output)
        return
    if len(targets) > 1:
        skip_given = ctx.get_parameter_source("skip") is not ParameterSource.DEFAULT
        if paging_given or skip_given:
            emit(LS_SEVERAL_PAGING_ERROR, is_error=_is_ls_error_output)
            return
        output = cmd_ls(
            LazyState.get(ctx),
            targets[0],
            skip=skip,
            limit=limit,
            all_items=all_items,
            depth=depth,
            more_targets=targets[1:],
        )
        emit(output, is_error=_is_ls_error_output)
        return
    output = cmd_ls(
        LazyState.get(ctx),
        targets[0] if targets else None,
        skip=skip,
        limit=limit,
        all_items=all_items,
        depth=depth,
    )
    emit(output, is_error=_is_ls_error_output)


@main.command()
@click.argument("query")
@click.option(
    "--folder",
    "folder",
    default=None,
    help="Search only inside this folder (name, path, or scope ID) and below.",
)
@click.option(
    "--limit",
    "-l",
    type=int,
    default=FIND_DEFAULT_LIMIT,
    show_default=True,
    help=f"Files to read per call (1-{FIND_MAX_LIMIT}).",
)
@click.option("--skip", type=int, default=0, show_default=True, help="Rows to skip.")
@click.pass_context
def find(
    ctx: click.Context,
    query: str,
    folder: str | None,
    limit: int,
    skip: int,
) -> None:
    """Find files by part of their name, in one call.

    \b
    Lists every file whose title or file name contains all words of QUERY,
    in any order, ignoring case. Use it instead of browsing with ls when
    you roughly know the name. Folders are not matched by name.
    Files attached to a chat are not searched.
    Without --folder or a task scope, one word needs at least 3 letters
    or digits in a row.

    \b
    Output columns: NAME  ID  FOLDER
    Only files that ls would list in their folder are shown. A cut result
    ends with the command for the next page.

    \b
    Examples:
      unique-cli find "annual report"
      unique-cli find budget --folder /Finance
      unique-cli find budget --folder /Finance --skip 25
    """
    emit(
        cmd_find(LazyState.get(ctx), query, folder=folder, skip=skip, limit=limit),
        is_error=_is_find_error_output,
    )


@main.command()
@click.argument("name")
@click.pass_context
def mkdir(ctx: click.Context, name: str) -> None:
    """Create a folder by relative name or absolute path.

    \b
    A relative NAME is created under the current directory. An absolute
    path (starting with /) is created from the root, including under
    /home-<userId>. Nested paths create the full hierarchy.

    \b
    Examples:
      unique-cli mkdir Q2
      unique-cli mkdir "2025/Q1"
      unique-cli mkdir /home-user_1/second-brain/clients/X
    """
    output = cmd_mkdir(LazyState.get(ctx), name)
    emit(output, is_error=_is_mkdir_error_output)


@main.command()
@click.argument("target")
@click.option(
    "--recursive",
    "-r",
    is_flag=True,
    help="Delete folder and all its contents recursively.",
)
@click.pass_context
def rmdir(ctx: click.Context, target: str, recursive: bool) -> None:
    """Delete a folder by name, path, or scope ID.

    \b
    Without --recursive, the folder must be empty. Use -r to delete
    the folder and everything inside it.

    \b
    Examples:
      unique-cli rmdir Q2
      unique-cli rmdir /Reports/Q1 --recursive
      unique-cli rmdir scope_abc123 -r
    """
    output = cmd_rmdir(LazyState.get(ctx), target, recursive=recursive)
    emit(output)


@main.command()
@click.argument("old_name")
@click.argument("new_name")
@click.pass_context
def mvdir(ctx: click.Context, old_name: str, new_name: str) -> None:
    """Rename a folder.

    \b
    Changes the folder's display name without moving it. OLD_NAME
    can be a folder name, path, or scope ID.

    \b
    Examples:
      unique-cli mvdir Q1 "Q1-2025"
      unique-cli mvdir scope_abc123 "New Name"
    """
    output = cmd_mvdir(LazyState.get(ctx), old_name, new_name)
    emit(output)


@main.command()
@click.argument("local_path")
@click.argument("destination", required=False, default=None)
@click.pass_context
def upload(ctx: click.Context, local_path: str, destination: str | None) -> None:
    """Upload a local file with versioning enabled (works like Linux cp).

    \b
    Uploads LOCAL_PATH to the Unique platform with immutable versioning
    enabled. DESTINATION works like the target in cp -- it can be a
    folder path, a new filename, or a combination of both. MIME type is
    auto-detected.

    \b
    Destination formats:
      (omitted)       Current dir, keep original name
      .               Current dir, keep original name
      newname.pdf     Current dir, rename to newname.pdf
      subfolder/      Upload into subfolder, keep name
      ./sub/new.pdf   Upload into sub, rename to new.pdf
      /abs/path/      Upload into absolute folder path
      scope_abc123    Upload into that scope ID

    \b
    Examples:
      unique-cli upload ./report.pdf
      unique-cli upload ./report.pdf "Q1 Report.pdf"
      unique-cli upload ./report.pdf Q1/
      unique-cli upload ./report.pdf /Archive/2025/
    """
    output = cmd_upload(LazyState.get(ctx), local_path, destination)
    emit(output, is_error=_is_upload_error_output)


@main.command()
@click.argument("name_or_id")
@click.option("--skip", type=int, default=None, help="Number of versions to skip.")
@click.option("--take", type=int, default=None, help="Number of versions to return.")
@click.pass_context
def versions(
    ctx: click.Context,
    name_or_id: str,
    skip: int | None,
    take: int | None,
) -> None:
    """List archived versions for a file.

    \b
    NAME_OR_ID is a file path, a file name matched in the current
    directory, or a content ID (cont_...) which is resolved directly.

    \b
    Examples:
      unique-cli versions report.pdf
      unique-cli versions /Reports/Q1/report.pdf
      unique-cli versions cont_abc123 --take 10
    """
    output = cmd_versions(LazyState.get(ctx), name_or_id, skip=skip, take=take)
    emit(output)


@main.command(name="restore-version")
@click.argument("content_version_id")
@click.pass_context
def restore_version(ctx: click.Context, content_version_id: str) -> None:
    """Restore a file from a content version ID.

    \b
    CONTENT_VERSION_ID is returned by `unique-cli versions`.

    \b
    Examples:
      unique-cli restore-version cver_abc123
    """
    output = cmd_restore_version(LazyState.get(ctx), content_version_id)
    emit(output)


@main.command()
@click.argument("name_or_id")
@click.argument("local_dest", required=False, default=None)
@click.pass_context
def download(ctx: click.Context, name_or_id: str, local_dest: str | None) -> None:
    """Download a file to your local machine.

    \b
    NAME_OR_ID is a file path, a file name matched in the current
    directory, or a content ID (cont_...) which is resolved directly.

    \b
    LOCAL_DEST is an optional path (directory or file) to save to.
    Defaults to the current local working directory.

    \b
    Examples:
      unique-cli download annual.pdf
      unique-cli download /Reports/Q1/annual.pdf
      unique-cli download annual.pdf ./downloads/
      unique-cli download cont_abc123 ~/Desktop/
    """
    output = cmd_download(LazyState.get(ctx), name_or_id, local_dest)
    emit(output)


@main.command(name="cite")
@click.argument("names_or_ids", nargs=-1, required=True)
@click.option(
    "--pages",
    "-p",
    default=None,
    help="Page numbers to cite: '3-7' or '1,3,5'. Omit for whole-file.",
)
@click.option(
    "--read-method",
    "-m",
    "read_method",
    required=True,
    help=(
        "How you read the cited source: 'text' (page/document text, e.g. "
        "pdftotext, PyMuPDF, MarkItDown), 'vision' (page rendered as an image "
        "and read visually), or 'indexed' (read via the platform index with "
        "unique-cli read). Common tool names (pdftotext, fitz, ocr, ...) are "
        "accepted and normalized. Use separate cite calls when different pages "
        "were read by different methods."
    ),
)
@click.pass_context
def cite(
    ctx: click.Context,
    names_or_ids: tuple[str, ...],
    pages: str | None,
    read_method: str,
) -> None:
    """Declare page citations for one or more files.

    \b
    Registers [filesourceN] markers for pages you referenced in your answer.
    Does NOT read or extract the file — use your own tools for that.
    Each NAME_OR_ID can be a file path, current-directory file name, or
    content ID. Pass several to cite them in one call.
    --read-method is mandatory: it records how you read the page(s).
    --pages is optional; omit it to cite the whole file (e.g. non-paginated
    formats). With several files, --pages and --read-method apply to each.
    A file that fails does not stop the others; the exit code is non-zero
    when any file failed.

    \b
    Examples:
      unique-cli cite report.pdf --pages 3,5,7 --read-method text
      unique-cli cite /Reports/Q1/report.pdf --pages 3,5,7 --read-method vision
      unique-cli cite cont_abc123 --pages 1-4 --read-method indexed
      unique-cli cite notes.docx --read-method text
      unique-cli cite a.xlsx b.xlsx c.csv --read-method text
    """
    state = LazyState.get(ctx)
    any_failed = False
    for name_or_id in names_or_ids:
        output = cmd_cite_file(state, name_or_id, pages, read_method)
        if _is_cite_error_output(output):
            any_failed = True
            click.echo(output, err=True)
        else:
            click.echo(output)
    if any_failed:
        raise SystemExit(1)


@main.command(name="read")
@click.argument("cont_id")
@click.option(
    "--page",
    "-p",
    type=int,
    default=None,
    help="Read a single page (shorthand for --from-page N --to-page N).",
)
@click.option(
    "--from-page",
    type=int,
    default=None,
    help="First page to include (inclusive).",
)
@click.option(
    "--to-page",
    type=int,
    default=None,
    help="Last page to include (inclusive).",
)
@click.option(
    "--max-chars",
    type=int,
    default=None,
    help="Truncate the printed text to at most N characters.",
)
@click.pass_context
def read_cmd(
    ctx: click.Context,
    cont_id: str,
    page: int | None,
    from_page: int | None,
    to_page: int | None,
    max_chars: int | None,
) -> None:
    """Read indexed text chunks for a known content ID.

    \b
    CONT_ID must be a content ID (cont_...) obtained from a prior `ls` or
    `search` result. Retrieves every indexed chunk directly from the database
    — no vector search, no query string needed.

    \b
    Use `search` when you need to find documents by topic or keyword.
    Use `read` when you already know the content ID and want the full text.

    \b
    Restrict to a page range with --page (single page) or --from-page/--to-page.
    A chunk spanning pages 2-4 is returned for any overlapping request; files
    without page numbers (e.g. plain text/markdown) are returned only without a
    page range.

    \b
    Examples:
      unique-cli read cont_abc123
      unique-cli read cont_abc123 --page 12
      unique-cli read cont_abc123 --from-page 5 --to-page 9
      unique-cli read cont_abc123 --to-page 3 --max-chars 8000
    """
    if page is not None and (from_page is not None or to_page is not None):
        click.echo(
            "read: use either --page or --from-page/--to-page, not both", err=True
        )
        raise SystemExit(1)
    if page is not None:
        from_page = page
        to_page = page
    output = cmd_read(
        LazyState.get(ctx),
        cont_id,
        from_page=from_page,
        to_page=to_page,
        max_chars=max_chars,
    )
    emit(output, is_error=_is_read_error_output)


@main.command()
@click.argument("name_or_id")
@click.pass_context
def rm(ctx: click.Context, name_or_id: str) -> None:
    """Delete a file by path, name, or content ID.

    \b
    NAME_OR_ID is a file path, a file name matched in the current
    directory, or a content ID (cont_...).

    \b
    Examples:
      unique-cli rm report.pdf
      unique-cli rm /Reports/Q1/report.pdf
      unique-cli rm cont_abc123
    """
    output = cmd_rm(LazyState.get(ctx), name_or_id)
    emit(output)


@main.command()
@click.argument("old_name")
@click.argument("new_name")
@click.pass_context
def mv(ctx: click.Context, old_name: str, new_name: str) -> None:
    """Rename a file.

    \b
    Changes the file's display title without changing its content ID
    or location. OLD_NAME can be a file path, file name, or content ID.

    \b
    Examples:
      unique-cli mv annual.pdf annual-2025.pdf
      unique-cli mv /Reports/Q1/annual.pdf annual-2025.pdf
      unique-cli mv cont_abc123 "New Title.pdf"
    """
    output = cmd_mv_file(LazyState.get(ctx), old_name, new_name)
    emit(output)


@main.command()
@click.argument("query")
@click.option(
    "--query",
    "-q",
    "extra_queries",
    multiple=True,
    help="Another query to run in the same call. Repeat for more, up to 8 in total.",
)
@click.option(
    "--folder",
    "-f",
    default=None,
    help=(
        "Restrict search to a folder (path, name, or scope ID). Without an "
        "active task scope, defaults to the current directory; with one, the "
        "task scope is the boundary and --folder ANDs an extra constraint."
    ),
)
@click.option(
    "--metadata",
    "-m",
    multiple=True,
    help="Metadata filter as key=value. Can be repeated for AND logic.",
)
@click.option(
    "--limit",
    "-l",
    default=200,
    show_default=True,
    help="Maximum number of results to return.",
)
@click.pass_context
def search(
    ctx: click.Context,
    query: str,
    extra_queries: tuple[str, ...],
    folder: str | None,
    metadata: tuple[str, ...],
    limit: int,
) -> None:
    """Search the knowledge base using combined (vector + full-text) search.

    \b
    QUERY is the search text; quote it when it has several words. Results
    are ranked by relevance using both semantic similarity and keyword
    matching.

    \b
    Pass further queries with -q in ONE call instead of one call per
    query: up to 8 per call, 4 run at the same time. Each query gets its
    own block of results; --folder, --metadata and --limit apply to every
    query. A chunk found by several queries is shown once, and the output
    stops at about 100,000 tokens, best results of every query first.

    \b
    Without an active task scope, searches within the current directory
    scope with up to 200 results; use --folder to target a different
    folder. When the task defines a per-message scope, that scope is the
    search boundary regardless of the current directory, and --folder
    ANDs an additional constraint. Use --metadata to filter by custom
    metadata fields.

    \b
    Examples:
      unique-cli search "revenue growth"
      unique-cli search "revenue growth" -q "operating margin" -q "headcount"
      unique-cli search "earnings" --folder /Reports/Q1 --limit 50
      unique-cli search "compliance" -f scope_abc123
      unique-cli search "audit" -m department=Legal -m year=2025
    """
    state = LazyState.get(ctx)
    parsed_metadata: list[tuple[str, str]] | None = None
    if metadata:
        parsed_metadata = []
        for kv in metadata:
            if "=" not in kv:
                click.echo(f"Invalid metadata format: {kv} (expected key=value)")
                return
            k, v = kv.split("=", 1)
            parsed_metadata.append((k, v))

    if not extra_queries:
        output = cmd_search(
            state, query, folder=folder, metadata=parsed_metadata, limit=limit
        )
    else:
        output = cmd_search_many(
            state,
            [query, *extra_queries],
            folder=folder,
            metadata=parsed_metadata,
            limit=limit,
        )
    click.echo(output)
    if _is_search_error_output(output):
        ctx.exit(1)


@main.command(name="uploaded-search")
@click.argument("query")
@click.option(
    "--limit",
    "-l",
    default=200,
    show_default=True,
    help="Maximum number of results to return.",
)
@click.pass_context
def uploaded_search(
    ctx: click.Context,
    query: str,
    limit: int,
) -> None:
    """Search the documents attached to the current message (not the knowledge base).

    \b
    QUERY is the search text. This searches only the documents this message
    selects (files the user uploaded to this chat, or an Agentic Table row's
    documents), which knowledge-base search never returns. Results cite as
    `[sourceN]`, numbered continuously with knowledge-base search results
    within a turn.

    \b
    Examples:
      unique-cli uploaded-search "target asset classes"
      unique-cli uploaded-search "fee structure" --limit 50
    """
    state = LazyState.get(ctx)
    output = cmd_uploaded_search(state, query, limit=limit)
    click.echo(output)
    if _is_uploaded_search_error_output(output):
        ctx.exit(1)


@main.command()
@click.argument("payload", required=False, default=None)
@click.option(
    "--chat-id",
    "-c",
    default=None,
    help=(
        "Chat ID for the MCP tool call context. Defaults to the current "
        "turn identity file ($UNIQUE_TURN_IDENTITY_FILE), then "
        "$UNIQUE_CHAT_ID."
    ),
)
@click.option(
    "--message-id",
    "-m",
    default=None,
    help=(
        "Message ID for the MCP tool call context. Defaults to the "
        "current turn identity file ($UNIQUE_TURN_IDENTITY_FILE), then "
        "$UNIQUE_MESSAGE_ID."
    ),
)
@click.option(
    "--file",
    "-f",
    "file_path",
    default=None,
    type=click.Path(exists=True),
    help="Read JSON payload from a file instead of a positional argument.",
)
@click.option(
    "--stdin",
    "use_stdin",
    is_flag=True,
    help="Read JSON payload from stdin.",
)
@click.pass_context
def mcp(
    ctx: click.Context,
    payload: str | None,
    chat_id: str | None,
    message_id: str | None,
    file_path: str | None,
    use_stdin: bool,
) -> None:
    """Call an MCP server tool with a JSON payload.

    \b
    PAYLOAD is a JSON string containing the tool name and arguments:
      {"name": "tool_name", "arguments": {"param": "value"}}

    \b
    The JSON is forwarded 1:1 to the MCP call-tool API. Chat ID and
    message ID identify the conversation context. When --message-id or
    --chat-id is omitted, the CLI resolves it from
    $UNIQUE_TURN_IDENTITY_FILE (preferred) or the matching env var.

    \b
    Input sources (exactly one required):
      PAYLOAD              Inline JSON string
      --file / -f PATH     Read JSON from a file
      --stdin              Read JSON from stdin

    \b
    Examples:
      unique-cli mcp -c chat_123 -m msg_456 \\
        '{"name": "search", "arguments": {"query": "test"}}'

      unique-cli mcp -c chat_123 -m msg_456 --file payload.json

      cat payload.json | unique-cli mcp -c chat_123 -m msg_456 --stdin
    """
    resolved_message_id = _resolve_cli_message_id(ctx, message_id, required=True)
    resolved_chat_id = _resolve_cli_chat_id(ctx, chat_id, required=True)
    emit(
        cmd_mcp(
            LazyState.get(ctx),
            chat_id=resolved_chat_id or "",
            message_id=resolved_message_id or "",
            payload=payload,
            file=file_path,
            stdin=use_stdin,
        ),
        is_error=_is_mcp_error_output,
    )


@main.command()
@click.argument("tool_name")
@click.argument("message")
@click.option(
    "--config",
    "config_path",
    default=None,
    type=click.Path(exists=True),
    help="Path to .unique-subagents.json. Defaults to $UNIQUE_SUBAGENTS_CONFIG or cwd.",
)
@click.option(
    "--chat-id",
    "parent_chat_id",
    default=None,
    help=(
        "Parent chat ID for message correlation. Defaults to the current "
        "turn identity file ($UNIQUE_TURN_IDENTITY_FILE), then "
        "$UNIQUE_CHAT_ID."
    ),
)
@click.option(
    "--message-id",
    "parent_message_id",
    default=None,
    help=(
        "Parent message ID for message correlation. Defaults to the "
        "current turn identity file ($UNIQUE_TURN_IDENTITY_FILE), then "
        "$UNIQUE_MESSAGE_ID."
    ),
)
@click.option(
    "--assistant-id",
    "parent_assistant_id",
    default=None,
    envvar="UNIQUE_ASSISTANT_ID",
    help="Parent assistant ID for message correlation.",
)
@click.option(
    "--reset-chat",
    is_flag=True,
    help="Ignore any saved reusable chat for this subagent call.",
)
@click.option(
    "--json",
    "output_json",
    is_flag=True,
    help="Print the raw response JSON instead of a human-readable response.",
)
@click.pass_context
def subagent(
    ctx: click.Context,
    tool_name: str,
    message: str,
    config_path: str | None,
    parent_chat_id: str | None,
    parent_message_id: str | None,
    parent_assistant_id: str | None,
    reset_chat: bool,
    output_json: bool,
) -> None:
    """Invoke a configured connected-space subagent.

    \b
    TOOL_NAME must match an entry in .unique-subagents.json. The command sends
    MESSAGE to that connected assistant and waits for the assistant response.

    \b
    Examples:
      unique-cli subagent LegalReview "Review this contract clause"
      unique-cli subagent Finance "Summarize Q4 revenue" --reset-chat
    """
    resolved_message_id = _resolve_cli_message_id(ctx, parent_message_id)
    resolved_chat_id = _resolve_cli_chat_id(ctx, parent_chat_id)
    output = cmd_subagent(
        LazyState.get(ctx),
        tool_name=tool_name,
        message=message,
        config_path=config_path,
        parent_chat_id=resolved_chat_id,
        parent_message_id=resolved_message_id,
        parent_assistant_id=parent_assistant_id,
        reset_chat=reset_chat,
        output_json=output_json,
    )
    click.echo(output)
    if _is_subagent_error_output(output):
        ctx.exit(1)


# -- Scheduled Tasks -------------------------------------------------------


@main.group()
def schedule() -> None:
    """Manage cron-based scheduled tasks.

    \b
    Scheduled tasks trigger an assistant on a recurring schedule
    defined by a cron expression. A Kubernetes CronJob evaluates all
    enabled tasks every minute and triggers execution for those whose
    cron expression matches the current time.

    \b
    Subcommands:
      list      List all scheduled tasks
      get       Get details of a single task
      create    Create a new scheduled task
      update    Update an existing task
      delete    Delete a task
    """


@schedule.command(name="list")
@click.pass_context
def schedule_list(ctx: click.Context) -> None:
    """List all scheduled tasks for the authenticated user.

    \b
    Shows a table of all tasks with their status, cron expression,
    assistant, prompt snippet, ID, and last run time.

    \b
    Examples:
      unique-cli schedule list
    """
    output = cmd_schedule_list(LazyState.get(ctx))
    click.echo(output)
    if _is_schedule_error_output(output):
        ctx.exit(1)


@schedule.command(name="get")
@click.argument("task_id")
@click.pass_context
def schedule_get(ctx: click.Context, task_id: str) -> None:
    """Get details of a scheduled task by ID.

    \b
    TASK_ID is the scheduled task identifier.

    \b
    Examples:
      unique-cli schedule get clx3ghi4f0003mnopqr345678
    """
    output = cmd_schedule_get(LazyState.get(ctx), task_id)
    click.echo(output)
    if _is_schedule_error_output(output):
        ctx.exit(1)


@schedule.command(name="create")
@click.option(
    "--cron",
    "-c",
    required=True,
    help='5-field cron expression (e.g. "*/15 * * * *").',
)
@click.option(
    "--assistant",
    "-a",
    "assistant_id",
    required=True,
    help="ID of the assistant to execute on each trigger.",
)
@click.option(
    "--prompt",
    "-p",
    required=True,
    help="Prompt text sent to the assistant on each trigger.",
)
@click.option(
    "--timezone",
    "-tz",
    required=True,
    help="IANA timezone the cron runs in, e.g. Europe/Zurich. Use UTC for UTC.",
)
@click.option(
    "--name",
    "-n",
    default=None,
    help="Short label for the task, shown in the UI. Falls back to the prompt if omitted.",
)
@click.option(
    "--chat-id",
    default=None,
    help="Optional chat ID to continue. If omitted, a new chat is created each run.",
)
@click.option(
    "--disabled",
    is_flag=True,
    default=False,
    help="Create the task in a disabled state.",
)
@click.pass_context
def schedule_create(
    ctx: click.Context,
    cron: str,
    assistant_id: str,
    prompt: str,
    timezone: str,
    name: str | None,
    chat_id: str | None,
    disabled: bool,
) -> None:
    """Create a new scheduled task.

    \b
    Defines a cron schedule, an assistant, and a prompt. The task
    will execute the assistant with the given prompt on every cron
    match. The cron is evaluated in --timezone.

    \b
    Cron expression format (5 fields):
      minute hour day-of-month month day-of-week

    \b
    Examples:
      unique-cli schedule create \\
        --cron "0 9 * * 1-5" \\
        --timezone Europe/Zurich \\
        --assistant clx1abc2d0001abcdef123456 \\
        --prompt "Generate the daily sales report" \\
        --name "Daily sales report"

      unique-cli schedule create \\
        -c "*/15 * * * *" -tz Europe/Zurich -a clx1abc -p "Check inbox" --disabled
    """
    output = cmd_schedule_create(
        LazyState.get(ctx),
        cron=cron,
        assistant_id=assistant_id,
        prompt=prompt,
        timezone=timezone,
        name=name,
        chat_id=chat_id,
        enabled=not disabled,
    )
    click.echo(output)
    if _is_schedule_error_output(output):
        ctx.exit(1)


@schedule.command(name="update")
@click.argument("task_id")
@click.option("--cron", "-c", default=None, help="Updated cron expression.")
@click.option(
    "--assistant", "-a", "assistant_id", default=None, help="Updated assistant ID."
)
@click.option("--prompt", "-p", default=None, help="Updated prompt text.")
@click.option("--name", "-n", default=None, help="Updated label (use 'none' to clear).")
@click.option("--chat-id", default=None, help="Updated chat ID (use 'none' to clear).")
@click.option(
    "--timezone",
    "-tz",
    default=None,
    help="IANA timezone the cron runs in (required with --cron).",
)
@click.option("--enable", is_flag=True, default=False, help="Enable the task.")
@click.option("--disable", is_flag=True, default=False, help="Disable the task.")
@click.pass_context
def schedule_update(
    ctx: click.Context,
    task_id: str,
    cron: str | None,
    assistant_id: str | None,
    prompt: str | None,
    name: str | None,
    chat_id: str | None,
    timezone: str | None,
    enable: bool,
    disable: bool,
) -> None:
    """Update an existing scheduled task.

    \b
    TASK_ID is the scheduled task identifier. Only the fields you
    provide will be changed; everything else stays the same.
    --timezone is required whenever --cron is given.

    \b
    Examples:
      unique-cli schedule update clx3ghi4f --cron "0 9 * * 1-5" --timezone Europe/Zurich
      unique-cli schedule update clx3ghi4f --disable
      unique-cli schedule update clx3ghi4f --enable --prompt "New prompt"
      unique-cli schedule update clx3ghi4f --chat-id none
      unique-cli schedule update clx3ghi4f --name "Monthly summary"
    """
    if enable and disable:
        click.echo(
            f"{SCHEDULE_ERROR_PREFIX} cannot use --enable and --disable together"
        )
        ctx.exit(1)

    enabled: bool | None = None
    if enable:
        enabled = True
    elif disable:
        enabled = False

    resolved_chat_id = chat_id
    if chat_id and chat_id.lower() == "none":
        resolved_chat_id = ""

    resolved_name = name
    if name and name.lower() == "none":
        resolved_name = ""

    output = cmd_schedule_update(
        LazyState.get(ctx),
        task_id,
        cron=cron,
        assistant_id=assistant_id,
        prompt=prompt,
        name=resolved_name,
        chat_id=resolved_chat_id,
        timezone=timezone,
        enabled=enabled,
    )
    click.echo(output)
    if _is_schedule_error_output(output):
        ctx.exit(1)


@schedule.command(name="delete")
@click.argument("task_id")
@click.pass_context
def schedule_delete(ctx: click.Context, task_id: str) -> None:
    """Delete a scheduled task by ID.

    \b
    TASK_ID is the scheduled task identifier. This action cannot
    be undone.

    \b
    Examples:
      unique-cli schedule delete clx3ghi4f0003mnopqr345678
    """
    output = cmd_schedule_delete(LazyState.get(ctx), task_id)
    click.echo(output)
    if _is_schedule_error_output(output):
        ctx.exit(1)


# -- User memory ----------------------------------------------------------


@main.group()
def memory() -> None:
    """Read or change the signed-in user's memory profile.

    \b
    The profile is stored per user, not in a knowledge-base folder, so a
    space's knowledge scope does not limit it. Both commands work only
    when the platform sets $UNIQUE_USER_MEMORY_ACCESS=1 for the turn.

    \b
    Subcommands:
      read      Print the profile body and its version
      write     Replace the profile body with the text on stdin
    """


@memory.command(name="read")
@click.pass_context
def memory_read(ctx: click.Context) -> None:
    """Print the memory profile body, preceded by a `version:` line.

    \b
    Pass that version to `unique-cli memory write --expect-version`.
    A user without a profile reads `version: none`.

    \b
    Examples:
      unique-cli memory read
    """
    if not memory_access_enabled():
        emit(access_denied_output(), is_error=_is_memory_error_output)
        return
    emit(cmd_memory_read(LazyState.get(ctx)), is_error=_is_memory_error_output)


@memory.command(name="write")
@click.option(
    "--expect-version",
    required=True,
    help="The version `unique-cli memory read` printed. The write is "
    "refused when the stored profile changed since then.",
)
@click.pass_context
def memory_write(ctx: click.Context, expect_version: str) -> None:
    """Replace the memory profile body with the text on stdin.

    \b
    Pass the complete profile body, starting with its first `## ` section.
    Frontmatter on stdin is ignored; the platform writes its own. The
    text is never written to disk. stdin may hold at most 272 KiB, and
    the body after frontmatter at most 256 KiB.

    \b
    Examples:
      unique-cli memory write --expect-version sha256:3f1c9a0b7d2e4f68 <<'EOF'
      ## Identity
      - Employer: Unique AG
      EOF
    """
    if not memory_access_enabled():
        emit(access_denied_output(), is_error=_is_memory_error_output)
        return
    raw = click.get_binary_stream("stdin").read(MAX_STDIN_BYTES + 1)
    if len(raw) > MAX_STDIN_BYTES:
        emit(
            f"{MEMORY_ERROR_PREFIX} input is larger than {MAX_STDIN_BYTES} "
            "bytes; nothing was saved.",
            is_error=_is_memory_error_output,
        )
        return
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        emit(
            f"{MEMORY_ERROR_PREFIX} input is not valid UTF-8; nothing was saved.",
            is_error=_is_memory_error_output,
        )
        return
    output = cmd_memory_write(LazyState.get(ctx), text, expect_version=expect_version)
    emit(output, is_error=_is_memory_error_output)


# -- Elicitations ----------------------------------------------------------


@main.group()
def elicit() -> None:
    """Ask the user questions via the Unique elicitation API.

    \b
    Elicitations are structured user-input requests displayed in the
    Unique UI. Use this when an agent or tool needs the user to answer
    a clarifying question, confirm a destructive action, or fill in a
    form -- instead of guessing or halting the task.

    \b
    Subcommands:
      ask       Create a form question and wait synchronously for the answer
      create    Low-level: create a FORM or URL elicitation
      pending   List pending elicitations for the current user
      get       Show details of a single elicitation by ID
      respond   Respond to an elicitation (ACCEPT / DECLINE / CANCEL / REJECT)
      wait      Poll an elicitation until it reaches a terminal state
    """


@elicit.command(name="ask")
@click.argument("message")
@click.option(
    "--tool-name",
    "-t",
    default="agent_question",
    show_default=True,
    help="Name of the tool/agent asking the question (appears in the UI).",
)
@click.option(
    "--schema",
    default=None,
    help=(
        "JSON schema for the form. Defaults to a single required "
        '"answer" string field when omitted.'
    ),
)
@click.option(
    "--chat-id",
    "-c",
    default=None,
    help=(
        "Associated chat ID. Defaults to the current turn identity file "
        "($UNIQUE_TURN_IDENTITY_FILE), then $UNIQUE_CHAT_ID."
    ),
)
@click.option(
    "--message-id",
    "-m",
    default=None,
    help=(
        "Associated message ID. Defaults to the current turn identity "
        "file ($UNIQUE_TURN_IDENTITY_FILE), then $UNIQUE_MESSAGE_ID."
    ),
)
@click.option(
    "--timeout",
    type=int,
    default=DEFAULT_WAIT_TIMEOUT_SECONDS,
    show_default=True,
    help=(
        "Max seconds to block waiting for the user's response. Without "
        "--expires-in, this also sets when the elicitation expires, so the "
        "request expires exactly when we stop waiting and the chat UI can "
        "offer a way to continue."
    ),
)
@click.option(
    "--expires-in",
    "expires_in_seconds",
    type=int,
    default=None,
    help=(
        "Seconds before the platform expires the request, decoupled from "
        "--timeout (the local wait budget). Use this when this process's "
        "wait budget is shorter than how long a human should realistically "
        "get to answer (e.g. a harness with its own foreground timeout) -- "
        "otherwise the request expires under the user before they can "
        "answer. Defaults to --timeout, exactly matching prior behavior."
    ),
)
@click.option(
    "--poll-interval",
    type=float,
    default=2.0,
    show_default=True,
    help="Seconds between polls while waiting.",
)
@click.option(
    "--metadata",
    multiple=True,
    help="Metadata key=value pairs (repeatable).",
)
@click.option(
    "--visible/--no-visible",
    "visible",
    default=True,
    show_default=True,
    help=(
        "Wrap the elicitation in a placeholder 'thinking' timeline so the "
        "chat UI renders it (UN-19815 workaround). Requires --chat-id; the "
        "placeholder is collapsed or deleted automatically after the user "
        "responds."
    ),
)
@click.option(
    "--assistant-id",
    default=None,
    help=(
        "Assistant id to use when creating the visibility placeholder. "
        "Defaults to $UNIQUE_ASSISTANT_ID, else the latest assistant in the "
        "chat."
    ),
)
@click.option(
    "--placeholder-text",
    default=None,
    help="Text shown on the placeholder 'thinking' step while waiting.",
)
@click.option(
    "--cleanup",
    "cleanup_mode",
    type=click.Choice(["collapse", "delete"], case_sensitive=False),
    default=None,
    help=(
        "How to tear down the visibility placeholder after the user "
        "responds. 'collapse' (default) sets completedAt + a short note; "
        "'delete' removes the placeholder message entirely."
    ),
)
@click.pass_context
def elicit_ask(
    ctx: click.Context,
    message: str,
    tool_name: str,
    schema: str | None,
    chat_id: str | None,
    message_id: str | None,
    timeout: int,
    expires_in_seconds: int | None,
    poll_interval: float,
    metadata: tuple[str, ...],
    visible: bool = True,
    assistant_id: str | None = None,
    placeholder_text: str | None = None,
    cleanup_mode: str | None = None,
) -> None:
    """Ask the user a question and wait for the answer.

    \b
    Creates a FORM elicitation in the Unique UI with the given MESSAGE
    and blocks until the user responds, the elicitation is declined /
    cancelled / expired, or --timeout is reached. Immediately after
    creation, before polling starts, a single line is written to stderr:
    "UNIQUE_ELICITATION_CREATED id=<id> expires_at=<iso8601>".

    \b
    Examples:
      unique-cli elicit ask "Which report should I send? (Q1 or Q2)"
      unique-cli elicit ask "Confirm deletion of /Archive" --timeout 60
      unique-cli elicit ask "Pick a region" \\
        --schema '{"type":"object","properties":{"region":{"type":"string","enum":["EU","US","APAC"]}},"required":["region"]}'
      unique-cli elicit ask "Long-running approval" \\
        --expires-in 7200 --timeout 300
    """
    parsed_metadata: list[tuple[str, str]] = []
    for kv in metadata:
        if "=" not in kv:
            click.echo(f"Invalid metadata format: {kv} (expected key=value)")
            return
        k, v = kv.split("=", 1)
        parsed_metadata.append((k, v))

    ask_kwargs: dict[str, Any] = {
        "message": message,
        "tool_name": tool_name,
        "schema": schema,
        "chat_id": _resolve_cli_chat_id(ctx, chat_id),
        "message_id": _resolve_cli_message_id(ctx, message_id),
        "timeout": timeout,
        "expires_in_seconds": expires_in_seconds,
        "poll_interval": poll_interval,
        "metadata": parsed_metadata or None,
        "visible": visible,
        "assistant_id": assistant_id,
    }
    if placeholder_text is not None:
        ask_kwargs["placeholder_text"] = placeholder_text
    if cleanup_mode is not None:
        ask_kwargs["cleanup_mode"] = cleanup_mode.lower()
    click.echo(cmd_elicit_ask(LazyState.get(ctx), **ask_kwargs))


@elicit.command(name="create")
@click.argument("message")
@click.option(
    "--mode",
    type=click.Choice(["FORM", "URL"], case_sensitive=False),
    default="FORM",
    show_default=True,
    help="Elicitation display mode.",
)
@click.option(
    "--tool-name",
    "-t",
    required=True,
    help="Name of the tool/agent requesting input.",
)
@click.option(
    "--schema",
    default=None,
    help="JSON schema (required for --mode FORM).",
)
@click.option("--url", default=None, help="External URL (required for --mode URL).")
@click.option(
    "--chat-id",
    "-c",
    default=None,
    help=(
        "Associated chat ID. Defaults to the current turn identity file "
        "($UNIQUE_TURN_IDENTITY_FILE), then $UNIQUE_CHAT_ID."
    ),
)
@click.option(
    "--message-id",
    "-m",
    default=None,
    help=(
        "Associated message ID. Defaults to the current turn identity "
        "file ($UNIQUE_TURN_IDENTITY_FILE), then $UNIQUE_MESSAGE_ID."
    ),
)
@click.option(
    "--expires-in",
    "expires_in_seconds",
    type=int,
    default=None,
    help="Expire the elicitation after N seconds.",
)
@click.option(
    "--external-id",
    "external_elicitation_id",
    default=None,
    help="External identifier for de-duplication / tracking.",
)
@click.option(
    "--metadata",
    multiple=True,
    help="Metadata key=value pairs (repeatable).",
)
@click.option(
    "--visible/--no-visible",
    "visible",
    default=True,
    show_default=True,
    help=(
        "Wrap the elicitation in a placeholder 'thinking' timeline so the "
        "chat UI renders it (UN-19815 workaround). Requires --chat-id; the "
        "placeholder is collapsed or deleted automatically when the user "
        "responds or when you call `elicit wait` on the returned id."
    ),
)
@click.option(
    "--assistant-id",
    default=None,
    help=(
        "Assistant id to use when creating the visibility placeholder. "
        "Defaults to $UNIQUE_ASSISTANT_ID, else the latest assistant in the "
        "chat."
    ),
)
@click.option(
    "--placeholder-text",
    default=None,
    help="Text shown on the placeholder 'thinking' step while pending.",
)
@click.option(
    "--cleanup",
    "cleanup_mode",
    type=click.Choice(["collapse", "delete"], case_sensitive=False),
    default=None,
    help=(
        "How to tear down the visibility placeholder after the user "
        "responds. 'collapse' (default) sets completedAt + a short note; "
        "'delete' removes the placeholder message entirely."
    ),
)
@click.pass_context
def elicit_create(
    ctx: click.Context,
    message: str,
    mode: str,
    tool_name: str,
    schema: str | None,
    url: str | None,
    chat_id: str | None,
    message_id: str | None,
    expires_in_seconds: int | None,
    external_elicitation_id: str | None,
    metadata: tuple[str, ...],
    visible: bool = True,
    assistant_id: str | None = None,
    placeholder_text: str | None = None,
    cleanup_mode: str | None = None,
) -> None:
    """Create an elicitation without waiting for the response.

    \b
    Use this when you want to fire-and-forget, then poll later with
    `elicit wait <id>` or `elicit get <id>`. For interactive question /
    answer flows prefer `elicit ask` which does both in one call.

    \b
    Examples:
      unique-cli elicit create "Please provide feedback" \\
        --mode FORM --tool-name feedback \\
        --schema '{"type":"object","properties":{"rating":{"type":"integer"}},"required":["rating"]}'

      unique-cli elicit create "Complete the survey" \\
        --mode URL --tool-name survey --url https://example.com/s/123
    """
    parsed_metadata: list[tuple[str, str]] = []
    for kv in metadata:
        if "=" not in kv:
            click.echo(f"Invalid metadata format: {kv} (expected key=value)")
            return
        k, v = kv.split("=", 1)
        parsed_metadata.append((k, v))

    create_kwargs: dict[str, Any] = {
        "mode": mode,
        "message": message,
        "tool_name": tool_name,
        "schema": schema,
        "url": url,
        "chat_id": _resolve_cli_chat_id(ctx, chat_id),
        "message_id": _resolve_cli_message_id(ctx, message_id),
        "expires_in_seconds": expires_in_seconds,
        "external_elicitation_id": external_elicitation_id,
        "metadata": parsed_metadata or None,
        "visible": visible,
        "assistant_id": assistant_id,
    }
    if placeholder_text is not None:
        create_kwargs["placeholder_text"] = placeholder_text
    if cleanup_mode is not None:
        create_kwargs["cleanup_mode"] = cleanup_mode.lower()
    click.echo(cmd_elicit_create(LazyState.get(ctx), **create_kwargs))


@elicit.command(name="pending")
@click.pass_context
def elicit_pending(ctx: click.Context) -> None:
    """List all pending elicitations for the current user.

    \b
    Examples:
      unique-cli elicit pending
    """
    click.echo(cmd_elicit_pending(LazyState.get(ctx)))


@elicit.command(name="get")
@click.argument("elicitation_id")
@click.pass_context
def elicit_get(ctx: click.Context, elicitation_id: str) -> None:
    """Show details of a single elicitation by ID.

    \b
    Examples:
      unique-cli elicit get elicit_abc123
    """
    click.echo(cmd_elicit_get(LazyState.get(ctx), elicitation_id))


@elicit.command(name="wait")
@click.argument("elicitation_id")
@click.option(
    "--timeout",
    type=int,
    default=DEFAULT_WAIT_TIMEOUT_SECONDS,
    show_default=True,
    help="Max seconds to wait for a terminal state.",
)
@click.option(
    "--poll-interval",
    type=float,
    default=2.0,
    show_default=True,
    help="Seconds between polls.",
)
@click.pass_context
def elicit_wait(
    ctx: click.Context,
    elicitation_id: str,
    timeout: int,
    poll_interval: float,
) -> None:
    """Poll an elicitation until it is answered, declined, cancelled, or expires.

    \b
    Examples:
      unique-cli elicit wait elicit_abc123
      unique-cli elicit wait elicit_abc123 --timeout 60 --poll-interval 1
    """
    click.echo(
        cmd_elicit_wait(
            LazyState.get(ctx),
            elicitation_id,
            timeout=timeout,
            poll_interval=poll_interval,
        )
    )


@elicit.command(name="respond")
@click.argument("elicitation_id")
@click.option(
    "--action",
    type=click.Choice(["ACCEPT", "DECLINE", "CANCEL", "REJECT"], case_sensitive=False),
    required=True,
    help="Response action.",
)
@click.option(
    "--content",
    default=None,
    help="JSON object with response fields (required for ACCEPT).",
)
@click.pass_context
def elicit_respond(
    ctx: click.Context,
    elicitation_id: str,
    action: str,
    content: str | None,
) -> None:
    """Respond to an elicitation (mostly for scripting / testing).

    \b
    The user normally answers via the Unique UI. Use this to script
    declines / cancels, or to simulate a user response in tests.

    \b
    Examples:
      unique-cli elicit respond elicit_abc123 --action ACCEPT \\
        --content '{"answer":"yes"}'
      unique-cli elicit respond elicit_abc123 --action DECLINE
      unique-cli elicit respond elicit_abc123 --action CANCEL
    """
    click.echo(
        cmd_elicit_respond(
            LazyState.get(ctx),
            elicitation_id,
            action=action,
            content=content,
        )
    )


# -- Browser Steering ------------------------------------------------------


_BROWSER_HELP = """\
Steer the user's live, signed-in Chrome tab via the Unique browser extension.

\b
Commands talk to the browser-bridge relay, which forwards each action to the
extension over the user's outbound WebSocket. You never see the page directly —
work from the DOM snapshot `get-dom` returns.

\b
Core loop:
  1. read   unique-cli browser get-dom          (pruned a11y tree + `ref`s)
  2. act    unique-cli browser click --ref e42   (use a ref from the latest DOM)
  3. re-read after anything that changes the page; refs are per-snapshot only.

\b
Every subcommand prints a JSON envelope: {"ok": true, "result": ...} or
{"ok": false, "error": "<code>", ...}. On `browser_not_connected`, relay the
remediation to the user and stop until the extension is installed and signed in.

\b
Examples:
  unique-cli browser status
  unique-cli browser get-dom
  unique-cli browser navigate --url https://example.com
  unique-cli browser click --ref e42
  unique-cli browser fill --ref e10 --text "hello@unique.ch"
  unique-cli browser download "https://portal/report.pdf" ./output/report.pdf
"""


def _browser_target_args(ref: str | None, selector: str | None) -> dict[str, Any]:
    """Build the {ref|selector} arg map, preferring an explicit ref.

    Empty strings are treated as absent so ``--ref ""`` / ``--selector ""``
    cannot bypass the missing-target guard and reach the bridge.
    """
    args: dict[str, Any] = {}
    if ref:
        args["ref"] = ref
    if selector:
        args["selector"] = selector
    return args


def _browser_missing_target(verb: str) -> str:
    """JSON error envelope for a verb invoked without --ref or --selector."""
    return json.dumps(
        {
            "ok": False,
            "error": "browser_missing_target",
            "message": f"{verb} requires --ref (from the latest get-dom) or --selector.",
        },
        indent=2,
    )


def _browser_missing_condition(verb: str, required: str) -> str:
    """JSON error envelope for a verb invoked without a required condition."""
    return json.dumps(
        {
            "ok": False,
            "error": "browser_missing_target",
            "message": f"{verb} requires {required}.",
        },
        indent=2,
    )


@main.group(help=_BROWSER_HELP)
def browser() -> None:
    pass


@browser.command(name="status")
@click.pass_context
def browser_status(ctx: click.Context) -> None:
    """Check whether a browser extension is connected for this user."""
    emit(cmd_browser_status(LazyState.get(ctx)), is_error=_is_browser_error_output)


@browser.command(name="get-dom")
@click.option(
    "--tab-id", type=int, default=None, help="Target tab id (default: active tab)."
)
@click.pass_context
def browser_get_dom(ctx: click.Context, tab_id: int | None) -> None:
    """Return a pruned accessibility tree with `ref` handles for the active tab."""
    emit(
        cmd_browser_action(LazyState.get(ctx), "get-dom", {}, tab_id=tab_id),
        is_error=_is_browser_error_output,
    )


@browser.command(name="screenshot")
@click.option(
    "--tab-id", type=int, default=None, help="Target tab id (default: active tab)."
)
@click.pass_context
def browser_screenshot(ctx: click.Context, tab_id: int | None) -> None:
    """Capture a PNG of the visible tab (returned as a data URL). Costs tokens."""
    emit(
        cmd_browser_action(LazyState.get(ctx), "screenshot", {}, tab_id=tab_id),
        is_error=_is_browser_error_output,
    )


@browser.command(name="navigate")
@click.option("--url", required=True, help="URL to load in the active tab.")
@click.option(
    "--tab-id", type=int, default=None, help="Target tab id (default: active tab)."
)
@click.pass_context
def browser_navigate(ctx: click.Context, url: str, tab_id: int | None) -> None:
    """Load a URL in the active tab and wait for load."""
    emit(
        cmd_browser_action(LazyState.get(ctx), "navigate", {"url": url}, tab_id=tab_id),
        is_error=_is_browser_error_output,
    )


@browser.command(name="click")
@click.option("--ref", default=None, help="Element ref from the latest get-dom.")
@click.option("--selector", default=None, help="CSS selector (fallback when no ref).")
@click.option(
    "--tab-id", type=int, default=None, help="Target tab id (default: active tab)."
)
@click.pass_context
def browser_click(
    ctx: click.Context, ref: str | None, selector: str | None, tab_id: int | None
) -> None:
    """Click an element by `--ref` (preferred) or `--selector`."""
    if not ref and not selector:
        emit(
            _browser_missing_target("click"),
            is_error=_is_browser_error_output,
        )
        return
    args = _browser_target_args(ref, selector)
    emit(
        cmd_browser_action(LazyState.get(ctx), "click", args, tab_id=tab_id),
        is_error=_is_browser_error_output,
    )


@browser.command(name="type")
@click.option("--text", required=True, help="Text to append into the field.")
@click.option("--ref", default=None, help="Element ref from the latest get-dom.")
@click.option("--selector", default=None, help="CSS selector (fallback when no ref).")
@click.option(
    "--tab-id", type=int, default=None, help="Target tab id (default: active tab)."
)
@click.pass_context
def browser_type(
    ctx: click.Context,
    text: str,
    ref: str | None,
    selector: str | None,
    tab_id: int | None,
) -> None:
    """Append text into a field (does not clear existing value; see `fill`)."""
    if not ref and not selector:
        emit(_browser_missing_target("type"), is_error=_is_browser_error_output)
        return
    args = _browser_target_args(ref, selector)
    args["text"] = text
    emit(
        cmd_browser_action(LazyState.get(ctx), "type", args, tab_id=tab_id),
        is_error=_is_browser_error_output,
    )


@browser.command(name="fill")
@click.option("--text", required=True, help="Replacement value for the field.")
@click.option("--ref", default=None, help="Element ref from the latest get-dom.")
@click.option("--selector", default=None, help="CSS selector (fallback when no ref).")
@click.option(
    "--tab-id", type=int, default=None, help="Target tab id (default: active tab)."
)
@click.pass_context
def browser_fill(
    ctx: click.Context,
    text: str,
    ref: str | None,
    selector: str | None,
    tab_id: int | None,
) -> None:
    """Replace a field's entire value."""
    if not ref and not selector:
        emit(_browser_missing_target("fill"), is_error=_is_browser_error_output)
        return
    args = _browser_target_args(ref, selector)
    args["text"] = text
    emit(
        cmd_browser_action(LazyState.get(ctx), "fill", args, tab_id=tab_id),
        is_error=_is_browser_error_output,
    )


@browser.command(name="select")
@click.option("--value", required=True, help="Option value to select.")
@click.option("--ref", default=None, help="Element ref from the latest get-dom.")
@click.option("--selector", default=None, help="CSS selector (fallback when no ref).")
@click.option(
    "--tab-id", type=int, default=None, help="Target tab id (default: active tab)."
)
@click.pass_context
def browser_select(
    ctx: click.Context,
    value: str,
    ref: str | None,
    selector: str | None,
    tab_id: int | None,
) -> None:
    """Choose a `<select>` option by value."""
    if not ref and not selector:
        emit(_browser_missing_target("select"), is_error=_is_browser_error_output)
        return
    args = _browser_target_args(ref, selector)
    args["value"] = value
    emit(
        cmd_browser_action(LazyState.get(ctx), "select", args, tab_id=tab_id),
        is_error=_is_browser_error_output,
    )


@browser.command(name="press")
@click.option("--key", required=True, help="Key to send, e.g. Enter, Tab, Escape.")
@click.option("--ref", default=None, help="Focus this element first (optional).")
@click.option(
    "--tab-id", type=int, default=None, help="Target tab id (default: active tab)."
)
@click.pass_context
def browser_press(
    ctx: click.Context, key: str, ref: str | None, tab_id: int | None
) -> None:
    """Send a key event (optionally after focusing `--ref`)."""
    args: dict[str, Any] = {"key": key}
    if ref:
        args["ref"] = ref
    emit(
        cmd_browser_action(LazyState.get(ctx), "press", args, tab_id=tab_id),
        is_error=_is_browser_error_output,
    )


@browser.command(name="scroll")
@click.option("--ref", default=None, help="Scroll this element into view (optional).")
@click.option(
    "--y", type=int, default=None, help="Absolute vertical scroll position (px)."
)
@click.option(
    "--tab-id", type=int, default=None, help="Target tab id (default: active tab)."
)
@click.pass_context
def browser_scroll(
    ctx: click.Context, ref: str | None, y: int | None, tab_id: int | None
) -> None:
    """Scroll the page, or to a specific element / y offset."""
    args: dict[str, Any] = {}
    if ref:
        args["ref"] = ref
    if y is not None:
        args["y"] = y
    emit(
        cmd_browser_action(LazyState.get(ctx), "scroll", args, tab_id=tab_id),
        is_error=_is_browser_error_output,
    )


@browser.command(name="wait-for")
@click.option(
    "--selector", default=None, help="Wait until this CSS selector is present."
)
@click.option("--text", default=None, help="Wait until this text appears on the page.")
@click.option("--timeout-ms", type=int, default=None, help="Max wait in milliseconds.")
@click.option(
    "--tab-id", type=int, default=None, help="Target tab id (default: active tab)."
)
@click.pass_context
def browser_wait_for(
    ctx: click.Context,
    selector: str | None,
    text: str | None,
    timeout_ms: int | None,
    tab_id: int | None,
) -> None:
    """Wait for a selector or text to appear before continuing."""
    if not selector and not text:
        emit(
            _browser_missing_condition("wait-for", "--selector or --text"),
            is_error=_is_browser_error_output,
        )
        return
    args: dict[str, Any] = {}
    if selector:
        args["selector"] = selector
    if text:
        args["text"] = text
    if timeout_ms is not None:
        args["timeoutMs"] = timeout_ms
    emit(
        cmd_browser_action(LazyState.get(ctx), "wait-for", args, tab_id=tab_id),
        is_error=_is_browser_error_output,
    )


@browser.command(name="list-tabs")
@click.pass_context
def browser_list_tabs(ctx: click.Context) -> None:
    """List open tabs (tabId, title, url)."""
    emit(
        cmd_browser_action(LazyState.get(ctx), "list-tabs", {}),
        is_error=_is_browser_error_output,
    )


@browser.command(name="open-tab")
@click.option("--url", required=True, help="URL to open in a new tab.")
@click.pass_context
def browser_open_tab(ctx: click.Context, url: str) -> None:
    """Open a new tab at the given URL."""
    emit(
        cmd_browser_action(LazyState.get(ctx), "open-tab", {"url": url}),
        is_error=_is_browser_error_output,
    )


@browser.command(name="extract-links")
@click.option(
    "--tab-id", type=int, default=None, help="Target tab id (default: active tab)."
)
@click.pass_context
def browser_extract_links(ctx: click.Context, tab_id: int | None) -> None:
    """Return all visible links on the active tab."""
    emit(
        cmd_browser_action(LazyState.get(ctx), "extract-links", {}, tab_id=tab_id),
        is_error=_is_browser_error_output,
    )


@browser.command(name="download")
@click.argument("url")
@click.argument("dest")
@click.option("--tab-id", type=int, default=None, help="Tab whose session to use.")
@click.pass_context
def browser_download(
    ctx: click.Context, url: str, dest: str, tab_id: int | None
) -> None:
    """Download URL using the page session and save it to workspace path DEST.

    \b
    Fetches the resource with the tab's existing login/session (essential for
    files behind a sign-in) and writes the bytes to DEST. It does NOT upload to
    the knowledge base or attach to the chat — do that as a separate follow-up
    (e.g. `unique-cli upload <file> <folder>`).

    \b
    Examples:
      unique-cli browser download "https://portal/report.pdf" ./output/report.pdf
    """
    emit(
        cmd_browser_download(LazyState.get(ctx), url, dest, tab_id=tab_id),
        is_error=_is_browser_error_output,
    )


@browser.command(name="open-panel")
@click.pass_context
def browser_open_panel(ctx: click.Context) -> None:
    """Open the Unique side panel in the user's browser (extension shell)."""
    emit(
        cmd_browser_control(LazyState.get(ctx), "open-panel", {}),
        is_error=_is_browser_error_output,
    )


@browser.command(name="focus-tab")
@click.option(
    "--tab-id", type=int, required=True, help="Tab id to bring to the foreground."
)
@click.pass_context
def browser_focus_tab(ctx: click.Context, tab_id: int) -> None:
    """Bring a specific tab to the foreground (extension shell control)."""
    emit(
        cmd_browser_control(LazyState.get(ctx), "focus-tab", {"tabId": tab_id}),
        is_error=_is_browser_error_output,
    )


# -- Web Search ------------------------------------------------------------


# Key under which the `web-search` group stashes its `--config` path on
# `ctx.meta`, so subcommands can read it back via
# ``_resolve_web_search_config_path``. Kept as a module-level constant so the
# writer (group) and reader (subcommand helper) cannot drift.
_WEB_SEARCH_GROUP_CONFIG_KEY = "web_search_config_path"


@main.group("web-search")
@click.version_option(version=__version__, prog_name="unique-cli web-search")
@click.option(
    "--config",
    "-c",
    "config_path",
    default=None,
    type=click.Path(),
    help=(
        "Path to a JSON config file (full WebSearchConfig payload or "
        "simple {search_engine_config: {...}, crawler_config: {...}} "
        f"overrides). Falls back to ${ENV_CONFIG_PATH} and then "
        "~/.unique-websearch.json."
    ),
)
@click.pass_context
def web_search_group(ctx: click.Context, config_path: str | None) -> None:
    """Two-phase web search through the Unique public API.

    \b
    Phase 1 -- search:  query a search engine, get back URLs and snippets.
    Phase 2 -- crawl:   fetch full page content for selected URLs.

    \b
    Engine and crawler are resolved server-side from
    ACTIVE_SEARCH_ENGINES / ACTIVE_INHOUSE_CRAWLERS, matching the
    server's WebSearchConfig defaults. Per-call overrides use the
    same JSON shapes the assistants-core service expects, and can be
    supplied via --config (file), inline --engine-config /
    --crawler-config (JSON), or the equivalent flags on each subcommand.

    \b
    Override precedence (highest first):
      1. Inline --fetch-size / --engine-config / --crawler-config flags
      2. Config file (--config / $UNIQUE_WEBSEARCH_CONFIG / ~/.unique-websearch.json)
      3. Server-side defaults

    \b
    Subcommands:
      search    Run a web search and print URLs + snippets
      crawl     Crawl a list of URLs and print their content

    \b
    Query review:
      A space can require the user to approve search queries before they
      are sent. See `web-search search --help`.
    """
    if config_path is not None:
        ctx.meta[_WEB_SEARCH_GROUP_CONFIG_KEY] = config_path


def _resolve_web_search_config_path(
    ctx: click.Context, subcommand_value: str | None
) -> str | None:
    """Subcommand value wins; otherwise fall back to the group's --config."""
    if subcommand_value is not None:
        return subcommand_value
    return ctx.meta.get(_WEB_SEARCH_GROUP_CONFIG_KEY)


def _emit_web_search(ctx: click.Context, output: str) -> None:
    """Echo a cmd_web_* result and translate error strings to exit code 1."""
    click.echo(output)
    if _is_web_search_error_output(output):
        ctx.exit(1)


_SEARCH_HELP = (
    """\
Run a web search via /web-search-api/search.

\b
Examples:
  unique-cli web-search search "quarterly earnings 2026"
  unique-cli web-search search "AI regulation" -n 10
  unique-cli web-search search "python tutorial" --json
  unique-cli web-search search "git history" "redis history" "docker history"
  unique-cli web-search search "sustainability" --include-content --json
  unique-cli web-search search "tax reform" \\
    --engine-config '{"searchEngineName":"Google","fetchSize":3}'
  unique-cli web-search --config ./ws.json search "EU AI act"
  unique-cli web-search search --review-id rev_123
"""
    + f"""
\b
Query review:
  When the chat's space requires query review, this command asks the user
  to approve the queries and does not search until they do. If the output
  says the review is pending, run `unique-cli elicit wait <review-id>
  --timeout {QUERY_REVIEW_WAIT_TIMEOUT_SECONDS}`, then
  `unique-cli web-search search --chat-id <chat-id> --review-id <review-id>`.
  Repeat the options of the first call (--json, --include-content, -n) and
  pass no queries with --review-id; different wording needs a new search
  without --review-id.
  If the user declines, tell them the search did not run.
"""
)


@web_search_group.command("search", help=_SEARCH_HELP)
@click.argument("queries", nargs=-1, required=False)
@click.option(
    "--fetch-size",
    "-n",
    default=None,
    type=int,
    help="Override the engine's fetchSize (number of results to fetch).",
)
@click.option(
    "--include-content",
    "-i",
    is_flag=True,
    default=False,
    help="Populate result.content via the configured crawler when the engine requires scraping.",
)
@click.option(
    "--engine-config",
    "engine_config_raw",
    default=None,
    help='Override the searchEngineConfig as a JSON object (e.g. \'{"searchEngineName":"Google"}\').',
)
@click.option(
    "--crawler-config",
    "crawler_config_raw",
    default=None,
    help="Override the crawlerConfig as a JSON object (only used with --include-content).",
)
@click.option(
    "--config",
    "-c",
    "config_path",
    default=None,
    type=click.Path(),
    help="Per-call override of the web-search group's --config path.",
)
@click.option(
    "--json",
    "output_json",
    is_flag=True,
    help="Output results as JSON (suitable for piping into web-search crawl --stdin). A pending query review is the object {status, reviewId, chatId}.",
)
@click.option(
    "--chat-id",
    "chat_id",
    default=None,
    help=(
        "Chat id this call is made on behalf of. Defaults to the current "
        "turn identity file ($UNIQUE_TURN_IDENTITY_FILE), then "
        "$UNIQUE_CHAT_ID (auto-set in Conduct sandboxes). When set, the "
        "space's Web Search toggle is enforced server-side and the call is "
        "rejected if Web Search is disabled for that space."
    ),
)
@click.option(
    "--review-id",
    "review_id",
    default=None,
    help=(
        "Id of a query review the user already answered. With no "
        "positional queries, the approved queries are read from the "
        "review. Do not pass other queries with it. After a pending "
        "review, run elicit wait, then search again with this option."
    ),
)
@click.pass_context
def web_search_search_cmd(
    ctx: click.Context,
    queries: tuple[str, ...],
    fetch_size: int | None,
    include_content: bool,
    engine_config_raw: str | None,
    crawler_config_raw: str | None,
    config_path: str | None,
    output_json: bool,
    chat_id: str | None,
    review_id: str | None,
) -> None:
    """Search the web via the Unique public API."""
    if not queries and not (review_id and review_id.strip()):
        raise click.UsageError(
            "Missing argument QUERIES. Pass one or more queries, or "
            "--review-id to search queries the user already approved."
        )
    resolved_config = _resolve_web_search_config_path(ctx, config_path)
    resolved_chat_id = _resolve_cli_chat_id(ctx, chat_id)
    # No chat id means no review, so leave the search call unchanged.
    # The message id only goes on a new review request, never on a resume.
    resolved_message_id = (
        _resolve_cli_message_id(ctx, None)
        if resolved_chat_id and not (review_id and review_id.strip())
        else None
    )
    if not queries:
        output = cmd_web_search_resume(
            LazyState.get(ctx),
            review_id or "",
            resolved_chat_id,
            fetch_size=fetch_size,
            include_content=include_content,
            engine_config_raw=engine_config_raw,
            crawler_config_raw=crawler_config_raw,
            output_json=output_json,
            config_path=resolved_config,
        )
    elif len(queries) == 1:
        output = cmd_web_search(
            LazyState.get(ctx),
            queries[0],
            fetch_size=fetch_size,
            include_content=include_content,
            engine_config_raw=engine_config_raw,
            crawler_config_raw=crawler_config_raw,
            output_json=output_json,
            config_path=resolved_config,
            chat_id=resolved_chat_id,
            message_id=resolved_message_id,
            review_id=review_id,
        )
    else:
        output = cmd_web_search_many(
            LazyState.get(ctx),
            list(queries),
            fetch_size=fetch_size,
            include_content=include_content,
            engine_config_raw=engine_config_raw,
            crawler_config_raw=crawler_config_raw,
            output_json=output_json,
            config_path=resolved_config,
            chat_id=resolved_chat_id,
            message_id=resolved_message_id,
            review_id=review_id,
        )
    _emit_web_search(ctx, output)


_CRAWL_HELP = """\
Crawl a list of URLs via /web-search-api/crawl.

URLs can be passed as positional arguments or piped via stdin (one per line).

\b
Examples:
  unique-cli web-search crawl https://example.com https://other.com
  unique-cli web-search crawl --parallel 5 https://a.com https://b.com
  echo "https://example.com" | unique-cli web-search crawl --stdin
  unique-cli web-search search "query" --json | jq -r '.results[].url' \\
    | unique-cli web-search crawl --stdin
"""


@web_search_group.command("crawl", help=_CRAWL_HELP)
@click.argument("urls", nargs=-1)
@click.option(
    "--parallel",
    "-p",
    default=10,
    type=click.IntRange(min=1),
    show_default=True,
    help="Number of URLs the server crawls concurrently per batch.",
)
@click.option(
    "--stdin",
    "from_stdin",
    is_flag=True,
    help="Read URLs from stdin (one per line).",
)
@click.option(
    "--crawler-config",
    "crawler_config_raw",
    default=None,
    help='Override the crawlerConfig as a JSON object (e.g. \'{"crawlerType":"BasicCrawler"}\').',
)
@click.option(
    "--config",
    "-c",
    "config_path",
    default=None,
    type=click.Path(),
    help="Per-call override of the web-search group's --config path.",
)
@click.option(
    "--json",
    "output_json",
    is_flag=True,
    help="Output results as JSON.",
)
@click.option(
    "--chat-id",
    "chat_id",
    default=None,
    help=(
        "Chat id this call is made on behalf of. Defaults to the current "
        "turn identity file ($UNIQUE_TURN_IDENTITY_FILE), then "
        "$UNIQUE_CHAT_ID (auto-set in Conduct sandboxes). When set, the "
        "space's Web Search toggle is enforced server-side and the call is "
        "rejected if Web Search is disabled for that space."
    ),
)
@click.pass_context
def web_search_crawl_cmd(
    ctx: click.Context,
    urls: tuple[str, ...],
    parallel: int,
    from_stdin: bool,
    crawler_config_raw: str | None,
    config_path: str | None,
    output_json: bool,
    chat_id: str | None,
) -> None:
    """Crawl URLs via the Unique public API."""
    url_list: list[str] = list(urls)
    if from_stdin:
        stdin_urls = [
            line.strip() for line in click.get_text_stream("stdin") if line.strip()
        ]
        url_list.extend(stdin_urls)

    resolved_config = _resolve_web_search_config_path(ctx, config_path)
    output = cmd_web_crawl(
        LazyState.get(ctx),
        url_list,
        parallel=parallel,
        crawler_config_raw=crawler_config_raw,
        output_json=output_json,
        config_path=resolved_config,
        chat_id=_resolve_cli_chat_id(ctx, chat_id),
    )
    _emit_web_search(ctx, output)


# -- Agentic Table ---------------------------------------------------------


_AGENTIC_TABLE_HELP = """\
Work with Agentic Table (magic table) sheets over the public magic-table API.

\b
Reads (get-sheet / get-cell / cell-history / list-exports) are Tier 0: no
confirmation, no side effects. Writes (create-sheet / import / rerun-row /
delete-row / set-cell / export) build and run a sheet — the full loop of
create, populate, run, and export — plus re-answering a single row, deleting
one content row, or writing one cell's text.
Every call is scoped to the current user/company; sheet-role access (Owner / Can
manage / Can edit) is enforced server-side and a denial is reported as
`agentic-table: permission denied`.

\b
Read subcommands:
  get-sheet      Show a sheet summary (state, row count, metadata, cells)
  get-cell       Show a single cell by row/column order
  cell-history   Show a single cell's log/edit history
  list-exports   List a sheet's export artifacts (reports, question exports)

\b
Write subcommands:
  create-sheet   Create a new sheet in a space
  import         Import questions/sources (adding questions triggers the run)
  rerun-row      Re-run the agent for a single row (import cannot redo a row)
  delete-row     Permanently delete one content row by its row id
  set-cell       Write text into one cell by row/column order (no run)
  export         Generate export artifacts (report / question export)

\b
Examples:
  unique-cli agentic-table get-sheet mt_abc123 --cells --metadata
  unique-cli agentic-table create-sheet asst_123 --name "Vendor DDQ"
  unique-cli agentic-table import mt_abc123 --question-file-id c_q --source-file-id c_src --wait
  unique-cli agentic-table set-cell mt_abc123 --row 1 --col 2 --text "Fee is 2%."
  unique-cli agentic-table export mt_abc123 --type FULL_REPORT --wait
"""


@main.group("agentic-table", help=_AGENTIC_TABLE_HELP)
def agentic_table() -> None:
    pass


@agentic_table.command(name="get-sheet")
@click.argument("table_id")
@click.option(
    "--cells",
    "include_cells",
    is_flag=True,
    default=False,
    help="Include cell values in the output.",
)
@click.option(
    "--metadata",
    "include_metadata",
    is_flag=True,
    default=False,
    help="Include sheet-level metadata entries.",
)
@click.option(
    "--json", "output_json", is_flag=True, default=False, help="Print raw JSON."
)
@click.pass_context
def agentic_table_get_sheet(
    ctx: click.Context,
    table_id: str,
    include_cells: bool,
    include_metadata: bool,
    output_json: bool,
) -> None:
    """Show a magic-table sheet summary.

    \b
    TABLE_ID is the magic-table sheet id. By default only the summary
    (name, state, row count) is shown; add --metadata for sheet metadata
    and --cells to include cell values.

    \b
    Examples:
      unique-cli agentic-table get-sheet mt_abc123
      unique-cli agentic-table get-sheet mt_abc123 --cells --metadata
    """
    emit(
        cmd_get_sheet(
            LazyState.get(ctx),
            table_id,
            include_cells=include_cells,
            include_metadata=include_metadata,
            output_json=output_json,
        ),
        is_error=_is_agentic_table_error_output,
    )


@agentic_table.command(name="get-cell")
@click.argument("table_id")
@click.option(
    "--row", "row_order", type=int, required=True, help="Row order (0-based)."
)
@click.option(
    "--col", "column_order", type=int, required=True, help="Column order (0-based)."
)
@click.option(
    "--json", "output_json", is_flag=True, default=False, help="Print raw JSON."
)
@click.pass_context
def agentic_table_get_cell(
    ctx: click.Context,
    table_id: str,
    row_order: int,
    column_order: int,
    output_json: bool,
) -> None:
    """Show a single cell by row/column order.

    \b
    Examples:
      unique-cli agentic-table get-cell mt_abc123 --row 1 --col 2
      unique-cli agentic-table get-cell mt_abc123 --row 1 --col 2 --json
    """
    emit(
        cmd_get_cell(
            LazyState.get(ctx),
            table_id,
            row_order=row_order,
            column_order=column_order,
            output_json=output_json,
        ),
        is_error=_is_agentic_table_error_output,
    )


@agentic_table.command(name="cell-history")
@click.argument("table_id")
@click.option(
    "--row", "row_order", type=int, required=True, help="Row order (0-based)."
)
@click.option(
    "--col", "column_order", type=int, required=True, help="Column order (0-based)."
)
@click.option(
    "--json", "output_json", is_flag=True, default=False, help="Print raw JSON."
)
@click.pass_context
def agentic_table_cell_history(
    ctx: click.Context,
    table_id: str,
    row_order: int,
    column_order: int,
    output_json: bool,
) -> None:
    """Show a single cell's log/edit history.

    \b
    Lists the cell's log entries (actor, timestamp, source message id, and
    the logged text) as recorded by prior edits.

    \b
    Examples:
      unique-cli agentic-table cell-history mt_abc123 --row 1 --col 2
      unique-cli agentic-table cell-history mt_abc123 --row 1 --col 2 --json
    """
    emit(
        cmd_cell_history(
            LazyState.get(ctx),
            table_id,
            row_order=row_order,
            column_order=column_order,
            output_json=output_json,
        ),
        is_error=_is_agentic_table_error_output,
    )


@agentic_table.command(name="list-exports")
@click.argument("table_id")
@click.option(
    "--json", "output_json", is_flag=True, default=False, help="Print raw JSON."
)
@click.pass_context
def agentic_table_list_exports(
    ctx: click.Context,
    table_id: str,
    output_json: bool,
) -> None:
    """List a sheet's export artifacts.

    \b
    Shows generated exports (full report, question export, agentic report)
    with their state and, once ready, the content id to download.

    \b
    Examples:
      unique-cli agentic-table list-exports mt_abc123
      unique-cli agentic-table list-exports mt_abc123 --json
    """
    emit(
        cmd_list_exports(
            LazyState.get(ctx),
            table_id,
            output_json=output_json,
        ),
        is_error=_is_agentic_table_error_output,
    )


@agentic_table.command(name="create-sheet")
@click.argument("assistant_id")
@click.option("--name", "name", default=None, help="Sheet name.")
@click.option(
    "--due-at",
    "due_at",
    default=None,
    help="Due date (ISO-8601, e.g. 2026-12-31T00:00:00Z).",
)
@click.option(
    "--json", "output_json", is_flag=True, default=False, help="Print raw JSON."
)
@click.pass_context
def agentic_table_create_sheet(
    ctx: click.Context,
    assistant_id: str,
    name: str | None,
    due_at: str | None,
    output_json: bool,
) -> None:
    """Create a new sheet in a space.

    \b
    ASSISTANT_ID is the space the sheet is created in; you must have write
    access to it. The printed ID is the table id for import/export/reads.

    \b
    Examples:
      unique-cli agentic-table create-sheet asst_123 --name "Vendor DDQ"
    """
    emit(
        cmd_create_sheet(
            LazyState.get(ctx),
            assistant_id,
            name=name,
            due_at=due_at,
            output_json=output_json,
        ),
        is_error=_is_agentic_table_error_output,
    )


@agentic_table.command(name="import")
@click.argument("table_id")
@click.option(
    "--question-file-id",
    "question_file_ids",
    multiple=True,
    help="Content id of a questionnaire file (repeatable).",
)
@click.option(
    "--question-text",
    "question_texts",
    multiple=True,
    help="A question to add directly (repeatable).",
)
@click.option(
    "--source-file-id",
    "source_file_ids",
    multiple=True,
    help="Content id of a source/knowledge file (repeatable).",
)
@click.option(
    "--context", "context", default=None, help="Free-text context for the run."
)
@click.option(
    "--wait",
    "wait",
    is_flag=True,
    default=False,
    help="Wait for the triggered run to finish before returning.",
)
@click.option(
    "--timeout",
    "timeout",
    type=click.FloatRange(min=0),
    default=600.0,
    show_default=True,
    help="Max seconds to wait when --wait is set.",
)
@click.option(
    "--start-timeout",
    "start_timeout",
    type=click.FloatRange(min=0),
    default=120.0,
    show_default=True,
    help=(
        "Max seconds to wait for the run to be picked up before treating it as "
        "never started. Raise it when the worker queue is slow."
    ),
)
@click.option(
    "--json", "output_json", is_flag=True, default=False, help="Print raw JSON."
)
@click.pass_context
def agentic_table_import(
    ctx: click.Context,
    table_id: str,
    question_file_ids: tuple[str, ...],
    question_texts: tuple[str, ...],
    source_file_ids: tuple[str, ...],
    context: str | None,
    wait: bool,
    timeout: float,
    start_timeout: float,
    output_json: bool,
) -> None:
    """Import questions and sources into a sheet.

    \b
    Adding new questions triggers the agent run; adding only sources does not.
    Ids/texts already on the sheet are skipped. With --wait, blocks until the
    run finishes so you can chain an export.

    \b
    Examples:
      unique-cli agentic-table import mt_abc123 --question-file-id c_q --source-file-id c_src
      unique-cli agentic-table import mt_abc123 --question-text "What is the fee?" --wait
    """
    emit(
        cmd_import(
            LazyState.get(ctx),
            table_id,
            question_file_ids=list(question_file_ids),
            question_texts=list(question_texts),
            source_file_ids=list(source_file_ids),
            context=context,
            wait=wait,
            timeout=timeout,
            start_timeout=start_timeout,
            output_json=output_json,
        ),
        is_error=_is_agentic_table_error_output,
    )


@agentic_table.command(name="rerun-row")
@click.argument("table_id")
# Rejected locally rather than by the endpoint: a rerun is an audited write, so
# a row number that cannot refer to an answerable row would otherwise cost a
# round trip and leave an audit entry for input the client could see was wrong.
@click.argument("row_order", type=click.IntRange(min=1))
@click.option(
    "--wait",
    "wait",
    is_flag=True,
    default=False,
    help="Wait for the triggered rerun to finish before returning.",
)
@click.option(
    "--timeout",
    "timeout",
    type=click.FloatRange(min=0),
    default=600.0,
    show_default=True,
    help="Max seconds to wait when --wait is set.",
)
@click.option(
    "--start-timeout",
    "start_timeout",
    type=click.FloatRange(min=0),
    default=120.0,
    show_default=True,
    help=(
        "Max seconds to wait for the rerun to be picked up before treating it "
        "as never started. Raise it when the worker queue is slow."
    ),
)
@click.option(
    "--json", "output_json", is_flag=True, default=False, help="Print raw JSON."
)
@click.pass_context
def agentic_table_rerun_row(
    ctx: click.Context,
    table_id: str,
    row_order: int,
    wait: bool,
    timeout: float,
    start_timeout: float,
    output_json: bool,
) -> None:
    """Re-run the agent for a single row.

    \b
    Use this to redo one answer: import is delta-based and skips questions the
    sheet already has, so it cannot re-answer an existing row. ROW_ORDER is the
    same number get-cell --row takes: row 0 is the header, so answerable rows
    start at 1. A locked or final row is rejected; so is a rerun while the sheet
    is already processing, which clears once the current run finishes.

    \b
    Examples:
      unique-cli agentic-table rerun-row mt_abc123 4
      unique-cli agentic-table rerun-row mt_abc123 4 --wait
    """
    emit(
        cmd_rerun_row(
            LazyState.get(ctx),
            table_id,
            row_order,
            wait=wait,
            timeout=timeout,
            start_timeout=start_timeout,
            output_json=output_json,
        ),
        is_error=_is_agentic_table_error_output,
    )


@agentic_table.command(name="delete-row")
@click.argument("table_id")
@click.argument("row_id")
@click.option(
    "--json", "output_json", is_flag=True, default=False, help="Print raw JSON."
)
@click.pass_context
def agentic_table_delete_row(
    ctx: click.Context,
    table_id: str,
    row_id: str,
    output_json: bool,
) -> None:
    """Permanently delete one content row by its row id.

    \b
    ROW_ID is the rowId on a cell (mt_row_...), not the row order get-cell
    --row prints. Read it with get-cell --json or get-sheet --cells --json.
    The header row, a locked row, and a row in a final review status are
    rejected. A caller who is not a member of the sheet is rejected. A row on
    a completed sheet can be deleted; the sheet status is then recomputed.
    One call deletes one row, the same way the sheet UI does.

    \b
    Examples:
      unique-cli agentic-table delete-row mt_abc123 mt_row_e4d94icb5mtj99rmu2efhyel
    """
    emit(
        cmd_delete_row(
            LazyState.get(ctx),
            table_id,
            row_id,
            output_json=output_json,
        ),
        is_error=_is_agentic_table_error_output,
    )


@agentic_table.command(name="set-cell")
@click.argument("table_id")
@click.option(
    "--row",
    "row_order",
    type=click.IntRange(min=0),
    required=True,
    help="Row order (0-based; 0 is the header).",
)
@click.option(
    "--col",
    "column_order",
    type=click.IntRange(min=0),
    required=True,
    help="Column order (0-based).",
)
@click.option(
    "--text",
    "text",
    default=None,
    help="Cell text (exactly one of --text, --file, --stdin).",
)
@click.option(
    "--file",
    "file",
    type=click.Path(exists=True, dir_okay=False),
    default=None,
    help="Read cell text from a UTF-8 file.",
)
@click.option(
    "--stdin",
    "stdin",
    is_flag=True,
    default=False,
    help="Read cell text from stdin.",
)
@click.option(
    "--log-file",
    "log_file",
    type=click.Path(exists=True, dir_okay=False),
    default=None,
    help="JSON array of log entries (text, actorType, createdAt).",
)
@click.option(
    "--log-json",
    "log_json",
    default=None,
    help="Inline JSON array of log entries (text, actorType, createdAt).",
)
@click.option(
    "--allow-create",
    "allow_create",
    is_flag=True,
    default=False,
    help="Allow creating the next row or column (not a gap).",
)
@click.option(
    "--force",
    "force",
    is_flag=True,
    default=False,
    help="Write even while the sheet is PROCESSING.",
)
@click.option(
    "--json", "output_json", is_flag=True, default=False, help="Print raw JSON."
)
@click.pass_context
def agentic_table_set_cell(
    ctx: click.Context,
    table_id: str,
    row_order: int,
    column_order: int,
    text: str | None,
    file: str | None,
    stdin: bool,
    log_file: str | None,
    log_json: str | None,
    allow_create: bool,
    force: bool,
    output_json: bool,
) -> None:
    """Write text into one cell by row and column order.

    \b
    This is not a run. Pass the cell value you already have; the API returns
    the updated cell immediately. --row/--col are 0-based like get-cell; row 0
    is the header and is allowed. A missing row or column is refused unless
    --allow-create, which adds only the next index. A PROCESSING sheet is
    refused unless --force. Use
    rerun-row to have the table agent regenerate an answer from sources.

    \b
    Provide exactly one of --text, --file, or --stdin. Long or multi-line
    answers belong in a file or stdin. Optional --log-file / --log-json is a
    JSON array of {text, actorType, createdAt} with actorType TOOL or ASSISTANT.

    \b
    Examples:
      unique-cli agentic-table set-cell mt_abc123 --row 1 --col 2 --text "Fee is 2%."
      unique-cli agentic-table set-cell mt_abc123 --row 1 --col 2 --file ./answer.md
      unique-cli agentic-table set-cell mt_abc123 --row 1 --col 2 --stdin < answer.md
    """
    emit(
        cmd_set_cell(
            LazyState.get(ctx),
            table_id,
            row_order=row_order,
            column_order=column_order,
            text=text,
            file=file,
            stdin=stdin,
            log_file=log_file,
            log_json=log_json,
            allow_create=allow_create,
            force=force,
            output_json=output_json,
        ),
        is_error=_is_agentic_table_error_output,
    )


@agentic_table.command(name="export")
@click.argument("table_id")
@click.option(
    "--type",
    "artifact_types",
    multiple=True,
    required=True,
    type=click.Choice(["FULL_REPORT", "QUESTIONS", "AGENTIC_REPORT"]),
    help="Artifact type to generate (repeatable).",
)
@click.option(
    "--wait",
    "wait",
    is_flag=True,
    default=False,
    help="Wait for the requested artifacts to be ready, then list them.",
)
@click.option(
    "--timeout",
    "timeout",
    type=click.FloatRange(min=0),
    default=600.0,
    show_default=True,
    help="Max seconds to wait when --wait is set.",
)
@click.option(
    "--json", "output_json", is_flag=True, default=False, help="Print raw JSON."
)
@click.pass_context
def agentic_table_export(
    ctx: click.Context,
    table_id: str,
    artifact_types: tuple[str, ...],
    wait: bool,
    timeout: float,
    output_json: bool,
) -> None:
    """Generate export artifacts for a sheet.

    \b
    Generation is asynchronous. With --wait, blocks until each requested type
    is DONE and prints the artifact table with the content id to download.

    \b
    Examples:
      unique-cli agentic-table export mt_abc123 --type FULL_REPORT
      unique-cli agentic-table export mt_abc123 --type FULL_REPORT --type QUESTIONS --wait
    """
    emit(
        cmd_export(
            LazyState.get(ctx),
            table_id,
            artifact_types=list(artifact_types),
            wait=wait,
            timeout=timeout,
            output_json=output_json,
        ),
        is_error=_is_agentic_table_error_output,
    )
