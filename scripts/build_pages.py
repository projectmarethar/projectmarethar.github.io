#!/usr/bin/env python3
"""Make the pages of the site from the books in sources/.

Run this script before `quarto render`. It writes:

  books/<slug>/      one page for each chapter, and an index page for each book
  books/index.qmd    the list of the books
  downloads.qmd      every book with its version and its files
  _sidebars.yml      one sidebar for each book (merged into _quarto.yml)

The generated files are not kept in git. The sources stay the only text of each book:
the same file makes the pages of the site and the PDF, EPUB and ODT of the release.
The helpers for splitting and linking come from the website of Project Duskara.
"""

import re
import shutil
import sys
import unicodedata
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REPO = "projectmarethar/projectmarethar.github.io"
RELEASES = f"https://github.com/{REPO}/releases"
FORMATS = [("pdf", "PDF"), ("epub", "EPUB"), ("odt", "ODT"), ("md", "Markdown")]
EXTRA = {"plates": ("_plates.zip", "Plates (JPG)")}

HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*(\{[^}]*\})?\s*#*\s*$")
FENCE = re.compile(r"^(```|~~~)")
LINK = re.compile(r"\]\(#([^)\s]+)\)")


# ---------------------------------------------------------------- text helpers

def split_front_matter(text):
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            meta = yaml.safe_load(text[4:end]) or {}
            body = text[end + 4:].lstrip("\n")
            return meta, body
    return {}, text


def plain(text):
    """Heading text without Markdown marks."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return re.sub(r"[*_`]", "", text).strip()


def pandoc_id(text):
    """The identifier that pandoc gives a heading (auto_identifiers)."""
    s = plain(text).lower()
    s = "".join(c for c in s if c.isalnum() or c in " _-." or unicodedata.category(c) == "Mn")
    s = re.sub(r"\s+", "-", s.strip())
    s = re.sub(r"^[^a-zA-Z\u00C0-\uFFFF]+", "", s)
    return s or "section"


def slugify(text):
    s = unicodedata.normalize("NFKD", plain(text).lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.replace("ŋ", "ng")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "page"


def q(value):
    """A YAML scalar for front matter."""
    return yaml.safe_dump(str(value), allow_unicode=True, default_flow_style=True, width=1000).strip().removesuffix("\n...").strip()


# ---------------------------------------------------------------- splitting

def scan(body):
    """Each heading of the body as (line index, level, text, id), outside code blocks."""
    lines = body.split("\n")
    out, fenced, seen = [], False, {}
    for i, line in enumerate(lines):
        if FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        m = HEADING.match(line)
        if not m:
            continue
        level, text, attrs = len(m.group(1)), m.group(2), m.group(3)
        explicit = re.search(r"#([\w\-.:]+)", attrs or "")
        ident = explicit.group(1) if explicit else pandoc_id(text)
        if not explicit:
            n = seen.get(ident, 0)
            seen[ident] = n + 1
            if n:
                ident = f"{ident}-{n}"
        out.append((i, level, text, ident))
    return lines, out


def cuts(headings, split):
    """The headings that start a page, each with its part (a sidebar section) or None."""
    result, part = [], None
    for idx, (i, level, text, ident) in enumerate(headings):
        if split == "parts":
            if level == 1:
                part = plain(text) if plain(text).lower().startswith("part ") else None
                if part is None:
                    result.append((idx, None))
            elif level == 2 and part is not None:
                result.append((idx, part))
        elif level == int(split):
            result.append((idx, None))
    return result


def split_book(meta, body, split):
    lines, headings = scan(body)
    starts = cuts(headings, split)
    if not starts:
        return "\n".join(lines).strip(), []

    first_line = headings[starts[0][0]][0]
    # In a novel the part headings sit between chapter pages: they become sidebar sections only.
    part_lines = {i for (i, level, text, _) in headings if split == "parts" and level == 1 and plain(text).lower().startswith("part ")}

    pages = []
    for n, (idx, part) in enumerate(starts):
        i, level, text, ident = headings[idx]
        end = headings[starts[n + 1][0]][0] if n + 1 < len(starts) else len(lines)
        chunk = [l for k, l in enumerate(lines[i + 1:end], start=i + 1) if k not in part_lines]
        pages.append({
            "title": plain(text),
            "anchor": ident,
            "level": level,
            "part": part,
            "lines": chunk,
            "ids": [h[3] for h in headings if i <= h[0] < end],
        })

    used = set()
    for n, page in enumerate(pages, start=1):
        base = f"{n:02d}-{slugify(re.sub(r'^\d+[.)]?\s*', '', page['title']))}"
        page["file"] = base + ".qmd"
        used.add(base)

    intro = "\n".join(l for k, l in enumerate(lines[:first_line]) if k not in part_lines).strip()
    return intro, pages


def relink(text, here, where, titles=()):
    """Point links to headings of other pages of the same book at those pages.
    A link to the heading that became the title of a page goes to the page itself."""
    def fix(m):
        target = m.group(1)
        page = where.get(target)
        if page is None or (page == here and target not in titles):
            return m.group(0)
        if target in titles:
            return f"]({page})"
        return f"]({page}#{target})"
    return LINK.sub(fix, text)


def shift_headings(lines, by):
    """Raise the headings of a page so that its first level below the title is level 2."""
    if by <= 0:
        return lines
    out, fenced = [], False
    for line in lines:
        if FENCE.match(line):
            fenced = not fenced
        elif not fenced:
            m = re.match(r"^(#{2,6})(\s)", line)
            if m:
                line = "#" * max(2, len(m.group(1)) - by) + line[len(m.group(1)):]
        out.append(line)
    return out


# ---------------------------------------------------------------- downloads

def version_of(meta):
    v = meta.get("version")
    return str(v).strip() if v is not None else None


def update_of(meta):
    return meta.get("latest_update") or meta.get("last_update") or ""


def files_of(pub_id, version, formats=None):
    tag = f"{pub_id}-v{version}"
    out = []
    for ext in formats or [e for e, _ in FORMATS]:
        if ext in EXTRA:
            suffix, label = EXTRA[ext]
            out.append((label, f"{RELEASES}/download/{tag}/{pub_id}_v{version}{suffix}"))
        else:
            label = dict(FORMATS)[ext]
            out.append((label, f"{RELEASES}/download/{tag}/{pub_id}_v{version}.{ext}"))
    return out


def download_row(pub_id, version, formats=None):
    if not version:
        return f"[Releases]({RELEASES})"
    return " · ".join(f"[{label}]({url})" for label, url in files_of(pub_id, version, formats))


# ---------------------------------------------------------------- writing

def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def frontispiece(title, subtitle, version, date):
    fm = ["---", f"pagetitle: {q(title)}", "title-block-style: none", "toc: false", "---", ""]
    body = ["::: {.frontispiece}", f"[{title}]{{.fp-title}}", ""]
    if subtitle:
        body += [f"[{subtitle}]{{.fp-subtitle}}", ""]
    line = " · ".join(x for x in [f"Version {version}" if version else "", f"updated {date}" if date else ""] if x)
    if line:
        body += [f"[{line}]{{.fp-version}}", ""]
    body.append(":::\n")
    return "\n".join(fm + body)


def build_book(book):
    src = ROOT / book["source"]
    out = ROOT / "books" / book["slug"]
    shutil.rmtree(out, ignore_errors=True)
    if not src.exists():
        return None
    meta, body = split_front_matter(src.read_text(encoding="utf-8"))
    title = plain(str(meta.get("title", book["id"])))
    subtitle = plain(str(meta["subtitle"])) if meta.get("subtitle") else ""
    version = version_of(meta)

    intro, pages = split_book(meta, body, book["split"])
    where = {}
    for page in pages:
        for ident in page["ids"]:
            where.setdefault(ident, page["file"])
    titles = {page["anchor"] for page in pages}
    href = f"books/{book['slug']}"
    contents = [{"href": f"{href}/index.qmd", "text": "About this book"}]
    contents += [f"{href}/{page['file']}" for page in pages]

    for page in pages:
        lines = shift_headings(page["lines"], page["level"] - 1)
        text = relink("\n".join(lines).strip(), page["file"], where, titles)
        fm = ["---", f"title: {q(page['title'])}", f"subtitle: {q(title)}",
              f"description: {q(page['title'] + ' · ' + title + '. ' + book['blurb'])}", "---"]
        write(out / page["file"], "\n".join(fm) + "\n\n" + text)

    parts = [frontispiece(title, subtitle, version, meta.get("date"))]
    if update_of(meta):
        parts.append(f"::: {{.latest-change}}\nLatest change: {plain(str(update_of(meta)))}\n:::\n")
    parts.append(f"::: {{.book-downloads}}\nDownload the whole book: {download_row(book['id'], version, book.get('formats'))}\n:::\n")
    if intro:
        parts.append(relink(intro, "index.qmd", where, titles) + "\n")
    if pages:
        parts.append("## Contents\n")
        parts += [f"- [{page['title']}]({page['file']})" for page in pages]
    write(out / "index.qmd", "\n".join(parts))
    if book.get("assets") and (src.parent / book["assets"]).is_dir():
        shutil.copytree(src.parent / book["assets"], out / book["assets"])

    sidebar = {"id": book["slug"], "title": title, "style": "docked", "contents": contents}
    return {"book": book, "meta": meta, "title": title, "version": version, "href": href, "sidebar": sidebar}


def build_list(built):
    lines = ["---", "title: The Books",
             "description: The Marethar Compendium, its companion books, the Atlas and the fiction.", "---", "",
             "::: {.book-list}"]
    sections = []
    for b in built:
        sec = b["book"].get("section", "The World")
        if sec not in sections:
            sections.append(sec)
    for sec in sections:
        if len(sections) > 1:
            lines.append(f"# {sec}\n")
        for b in built:
            if b["book"].get("section", "The World") == sec:
                lines.append(f"## [{b['title']}]({b['book']['slug']}/index.qmd)\n")
                lines.append(b["book"].get("blurb", "") + "\n")
    lines.append(":::")
    write(ROOT / "books" / "index.qmd", "\n".join(lines))


def build_fiction(built):
    stories = [b for b in built if b["book"].get("section") == "Fiction"]
    lines = ["---", "title: Fiction", "description: Stories set in the Marethar, free to read and download.", "---", "",
             "Stories set in the Marethar. They use the world as the books describe it; what they invent stays "
             "theirs until the canon takes it in.", "", "::: {.book-list}"]
    for b in stories:
        lines.append(f"## [{b['title']}](books/{b['book']['slug']}/index.qmd)\n")
        if b["meta"].get("subtitle"):
            lines.append(f"*{plain(str(b['meta']['subtitle']))}*\n")
        lines.append(b["book"].get("blurb", "") + "\n")
        lines.append(f"Read it here, page by page, or download it: "
                     f"{download_row(b['book']['id'], b['version'], b['book'].get('formats'))}\n")
    lines.append(":::")
    write(ROOT / "fiction.qmd", "\n".join(lines))


def build_downloads(built):
    lines = [
        "---", "title: Downloads",
        "description: The books of the Marethar as PDF, EPUB, ODT and Markdown.", "---", "",
        f"Every book comes as PDF, EPUB, ODT and Markdown; the Atlas as a PDF and its plates as images. All past versions are on the [releases page]({RELEASES}).",
        "", "| Book | Version | Updated | Files |", "|---|---|---|---|",
    ]
    for b in built:
        lines.append(f"| [{b['title']}](books/{b['book']['slug']}/index.qmd) | {b['version'] or ''} | "
                     f"{b['meta'].get('date', '')} | {download_row(b['book']['id'], b['version'], b['book'].get('formats'))} |")
    write(ROOT / "downloads.qmd", "\n".join(lines))


def main():
    cfg = yaml.safe_load((ROOT / "books.yml").read_text(encoding="utf-8"))
    shutil.rmtree(ROOT / "books", ignore_errors=True)
    built = [b for b in (build_book(x) for x in cfg.get("books", [])) if b]
    if not built:
        sys.exit("No book found in sources/.")
    build_list(built)
    build_downloads(built)
    build_fiction(built)
    sidebars = {"website": {"sidebar": [b["sidebar"] for b in built]}}
    write(ROOT / "_sidebars.yml", "# Generated by scripts/build_pages.py. Do not edit.\n"
          + yaml.safe_dump(sidebars, allow_unicode=True, sort_keys=False))
    print(f"{len(built)} books.")


if __name__ == "__main__":
    sys.exit(main())
