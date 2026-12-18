"""Talks to Notion, and converts between its Markdown and the plain text you type.

Notion's Markdown: https://developers.notion.com/guides/data-apis/notion-flavored-markdown
"""

import json
import re
import ssl
import urllib.error
import urllib.request
from pathlib import Path

from config import DATA
from mac import MacError

API = "https://api.notion.com/v1"
VERSION = "2026-12-01"
CREDENTIALS = DATA / "notion.json"
MAC_CERTIFICATES = Path("/etc/ssl/cert.pem")  # Python inside the Mac app can't find its own


class NotionError(MacError):
    """Notion couldn't do something. The message is safe to show on the phone."""

    def __init__(self, message: str, status: int = 0, retry_after: float = 15) -> None:
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def explain(status: int) -> str:
    if status == 401:
        return "Notion didn't accept the key. Connect again in Sidedeck on your Mac."
    if status == 403:
        return "The Notion connection needs permission to read, update and insert content."
    if status == 404:
        return "Notion can't find that page. Check it's shared with your connection."
    if status in (429, 529):
        return "Notion is busy. Trying again shortly."
    return f"Notion had a problem (error {status})."


class Notion:
    """The few Notion requests that notes need."""

    def __init__(self, key: str) -> None:
        self.key = key
        self.tls = ssl.create_default_context(
            cafile=str(MAC_CERTIFICATES) if MAC_CERTIFICATES.exists() else None
        )

    def call(self, method: str, path: str, body: dict | None = None) -> dict:
        request = urllib.request.Request(
            API + path,
            method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={
                "Authorization": f"Bearer {self.key}",
                "Notion-Version": VERSION,
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=20, context=self.tls) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            wait = error.headers.get("Retry-After", "")
            raise NotionError(explain(error.code), error.code, float(wait) if wait.isdigit() else 15)
        except (OSError, ValueError):  # no internet, a timeout, or a garbled reply
            raise NotionError("Can't reach Notion. Your notes are safe on your Mac.")

    def page_title(self, page: str) -> str:
        for value in self.call("GET", f"/pages/{page}").get("properties", {}).values():
            if value.get("type") == "title":
                return "".join(part.get("plain_text", "") for part in value["title"])
        return ""

    def subpages(self, parent: str) -> list[dict]:
        """The notes: every page directly inside the parent page."""
        found, cursor = [], ""
        for _ in range(10):  # up to 1000 blocks
            reply = self.call("GET", f"/blocks/{parent}/children?page_size=100{cursor}")
            found += [
                {"id": b["id"], "title": b["child_page"]["title"], "edited": b["last_edited_time"]}
                for b in reply["results"] if b["type"] == "child_page"
            ]
            if not reply.get("has_more"):
                break
            cursor = f"&start_cursor={reply['next_cursor']}"
        return found

    def read(self, page: str) -> tuple[str, bool]:
        """Return a page's Markdown, and whether all of it arrived."""
        reply = self.call("GET", f"/pages/{page}/markdown?markdown_version=v2")
        return reply["markdown"], not (reply.get("truncated") or reply.get("unknown_block_ids"))

    def write(self, page: str, markdown: str) -> str:
        """Replace a page's content. Notion refuses if that would delete a page inside it."""
        reply = self.call("PATCH", f"/pages/{page}/markdown", {
            "type": "replace_content",
            "replace_content": {"new_str": markdown or EMPTY},
            "markdown_version": "v2",
        })
        return reply["markdown"]

    def rename(self, page: str, title: str) -> None:
        self.call("PATCH", f"/pages/{page}", {"properties": title_property(title)})

    def create(self, parent: str, title: str, markdown: str) -> str:
        body = {"parent": {"type": "page_id", "page_id": parent}, "properties": title_property(title)}
        if markdown:
            body |= {"markdown": markdown, "markdown_version": "v2"}
        return self.call("POST", "/pages", body)["id"]


def title_property(title: str) -> dict:
    # Notion allows 2000 characters in each piece of text, so split a long title.
    pieces = [title[i:i + 2000] for i in range(0, len(title), 2000)]
    return {"title": {"title": [{"text": {"content": piece}} for piece in pieces]}}


def page_id(link: str) -> str:
    """Find the page's id, which is the last 32 letters and digits of its link."""
    found = re.findall(r"[0-9a-f]{32}", re.split(r"[?#]", link)[0].replace("-", "").lower())
    if not found:
        raise ValueError("That isn't a link to a Notion page. Use Share > Copy link.")
    return found[-1]


# --- Text -------------------------------------------------------------------
# You type one line per paragraph, as in any notes app. Markdown needs a blank
# line between paragraphs, and Notion writes an empty one as <p />.

EMPTY = "<p />"
FENCE = re.compile(r"(`{3,}|~{3,})")
LIST = re.compile(r"\s*([-*+]|\d+[.)])(\s|$)")
LITERAL = re.compile(r"(`[^`]+`|https?://[^\s>)]+)")  # code and links are never escaped
BARE_LINK = re.compile(r"<(https?://[^>\s]+)>")
BREAK = re.compile(r"(?<!\\)<br\s*/?>")  # Shift-Return in Notion: a new line inside a paragraph
# Things a plain text box can't show faithfully: tags, sums, images, citations.
SPECIAL = re.compile(r"(?<!\\)(<[a-zA-Z/]|\$|!\[|\[\^)")


def _outside_literals(change, line: str) -> str:
    pieces = LITERAL.split(line)
    return "".join(p if i % 2 else change(p) for i, p in enumerate(pieces))


def _kinds(lines: list[str]):
    """Label each line, so code blocks are left exactly as they are."""
    fence = None
    for line in lines:
        mark = FENCE.match(line)
        if fence:
            yield "code", line
            if mark and mark[1].startswith(fence) and not line.strip("`~ "):
                fence = None
        elif mark:
            fence = mark[1]
            yield "fence", line
        elif not line.strip():
            yield "blank", line
        elif LIST.match(line):
            yield "list", line
        elif line.startswith(">"):
            yield "quote", line
        else:
            yield "text", line


def to_markdown(text: str) -> str:
    result, before = "", None
    for kind, line in _kinds(text.rstrip().split("\n")):
        if kind == "blank":
            line = EMPTY
        elif kind not in ("code", "fence"):
            line = line.rstrip() if kind == "list" else line.strip()
            # "a < b" and "$5" are just text, not the start of a tag or a sum.
            line = _outside_literals(lambda s: re.sub(r"(?<!\\)([<$])", r"\\\1", s), line)
        if before is None:
            joint = ""
        elif kind == "code" or kind == before == "list":
            joint = "\n"
        elif kind == before == "quote":
            joint = "\\\n"  # a new line inside the same quote
        else:
            joint = "\n\n"
        result, before = result + joint + line, kind
    return "" if result == EMPTY else result


def from_markdown(markdown: str) -> str:
    lines = []
    for kind, line in _kinds(markdown.strip("\n").split("\n")):
        if kind == "blank":
            continue  # only separates paragraphs
        if line.strip() == EMPTY and kind == "text":
            line = ""
        elif kind not in ("code", "fence"):
            line = re.sub(r"(?<!\\)\\$", "", line)  # a line break inside a paragraph
            line = BARE_LINK.sub(r"\1", line)
            if kind in ("text", "quote"):
                line = _outside_literals(lambda s: BREAK.sub("\n> " if kind == "quote" else "\n", s), line)
            line = _outside_literals(lambda s: re.sub(r"\\([<>$])", r"\1", s), line)
        lines.append(line)
    return "\n".join(lines)


def is_plain(markdown: str) -> bool:
    """Can this be edited as text without losing anything? If unsure, say no."""
    for kind, line in _kinds(markdown.split("\n")):
        if kind in ("code", "fence", "blank") or line.strip() == EMPTY:
            continue
        if kind == "text" and (line[0].isspace() or line.startswith("|")):
            return False  # nested inside something, or a table
        if kind in ("text", "quote"):
            line = BREAK.sub("", line)  # shown as a new line; a list item can't hold one
        if SPECIAL.search(LITERAL.sub("", BARE_LINK.sub("", line))):
            return False
    return True


# --- The saved connection ---------------------------------------------------

def load_credentials(path: Path = CREDENTIALS) -> dict | None:
    """The key, and the page that holds your notes."""
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def save_private(path: Path, data: object) -> None:
    """Write a file only your Mac user can read. Replacing it whole means a crash can't leave half."""
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_suffix(".tmp")
    draft.touch(mode=0o600)
    draft.write_text(json.dumps(data))
    draft.replace(path)
