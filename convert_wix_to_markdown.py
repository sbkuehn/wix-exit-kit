#!/usr/bin/env python3
"""Turn a Wix blog export into Markdown files for Hugo (or any Markdown site).

Reads the file export_wix_blog.py saved, walks each post's rich content, then
writes one Markdown file per post plus wix-images.json, the list of images
and files to download next. Nothing gets downloaded here, so you can rerun
the conversion as often as you like.

Shannon Eldridge-Kuehn, December 26, 2026

Usage:
  python3 convert_wix_to_markdown.py wix-export.json.gz --site ./my-site \\
      --old-domain www.example.com [--rules tag-rules.json]

Needs Python 3.9 or newer. No packages to install.
"""
import argparse
import gzip
import json
import os
import re
import sys
import unicodedata
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit

WIX_MEDIA = "https://static.wixstatic.com/media/"

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("export", help="The file export_wix_blog.py saved, such as wix-export.json.gz")
ap.add_argument("--site", default=".", help="Your new site's folder (default: this folder)")
ap.add_argument("--old-domain", required=True, help="Your Wix site's domain, such as www.example.com")
ap.add_argument("--section", default="post", help="Address section for posts on the new site (default: post)")
ap.add_argument("--posts-dir", default="content/post", help="Where post files go, inside --site")
ap.add_argument("--images-dir", default="static/images", help="Where images go, inside --site")
ap.add_argument("--image-url", default="/images/", help="Address the images get on the new site")
ap.add_argument("--files-dir", default="static/files", help="Where attached documents go, inside --site")
ap.add_argument("--file-url", default="/files/", help="Address attached documents get on the new site")
ap.add_argument("--rules", help="Optional JSON file of tag plus topic rules (see tag-rules-example.json)")
ap.add_argument("--no-drafts", action="store_true", help="Skip drafts even if the export has them")
args = ap.parse_args()

opener = gzip.open if args.export.endswith(".gz") else open
with opener(args.export, "rt", encoding="utf-8") as fh:
    export = json.load(fh)
tag_labels = export.get("tags") or {}
posts = [dict(p, _draft=False) for p in export.get("posts") or []]
if not args.no_drafts:
    posts += [dict(p, _draft=True) for p in export.get("drafts") or []]

base = args.old_domain.lower().removeprefix("www.")
OWN_HOSTS = {base, "www." + base}
WIX_FILES = f"https://{args.old_domain}/_files/ugd/"


def slug_of(post):
    s = post.get("slug") or post.get("seoSlug") or ""
    if not s:
        s = re.sub(r"[^a-z0-9]+", "-", post.get("title", "untitled").lower()).strip("-")
    return s


slugs = {slug_of(p) for p in posts}

# ---------------------------------------------------------------- tags + topics
rules = {"tags": {}, "topics": []}
if args.rules:
    with open(args.rules, encoding="utf-8") as fh:
        rules.update(json.load(fh))
TAG_RULES = {name: re.compile(rx, re.I) for name, rx in rules.get("tags", {}).items()}
TOPIC_RULES = [(name, re.compile(rx, re.I)) for name, rx in rules.get("topics", [])]


def tag_slug(label):
    s = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def classify(post):
    labels = [tag_labels.get(t, "") for t in (post.get("tagIds") or [])]
    labels += post.get("hashtags") or []
    tags = []
    for label in labels:
        s = tag_slug(label)
        if s and s not in tags:
            tags.append(s)
    hay = post.get("title", "") + " | " + " | ".join(labels)
    for name, rx in TAG_RULES.items():
        if rx.search(hay) and name not in tags:
            tags.append(name)
    topic = next((name for name, rx in TOPIC_RULES if rx.search(hay)), None)
    return topic, tags


# ---------------------------------------------------------------- links
TRACKING = re.compile(r"^(wt\.mc_id|utm_.*|fbclid|gclid|mc_cid|mc_eid|ocid|igshid|_hs.*)$", re.I)


def clean_url(url):
    """Drop tracking parameters, then point links to your own posts at the new site."""
    url = (url or "").strip()
    if not url or url.startswith(("mailto:", "#", "tel:")):
        return url
    parts = urlsplit(url)
    q = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not TRACKING.match(k)]
    parts = parts._replace(query=urlencode(q, doseq=True))
    if parts.netloc.lower() in OWN_HOSTS:
        m = re.match(r"^/post/([^/?#]+)", unquote(parts.path))
        if m and m.group(1) in slugs:
            frag = f"#{parts.fragment}" if parts.fragment else ""
            return f"/{args.section}/{m.group(1)}/{frag}"
        if parts.path in ("", "/"):
            return "/"
    return urlunsplit(parts)


# ---------------------------------------------------------------- inline text
MD_ESCAPE = re.compile(r"([\\`*_\[\]<>|])")


def esc(text):
    return MD_ESCAPE.sub(r"\\\1", text)


def run_style(node):
    """Wix keeps bold, italics, plus links as "decorations" on each run of text."""
    style = {"b": False, "i": False, "s": False, "link": None}
    for d in (node.get("textData") or {}).get("decorations") or []:
        kind = d.get("type")
        if kind == "BOLD" and (d.get("fontWeightValue") or 700) >= 600:
            style["b"] = True
        elif kind == "ITALIC" and d.get("italicData", True):
            style["i"] = True
        elif kind == "STRIKETHROUGH":
            style["s"] = True
        elif kind == "LINK":
            link = (d.get("linkData") or {}).get("link") or {}
            if link.get("url"):
                style["link"] = clean_url(link["url"])
    return style


def wrap(text, style, in_table=False):
    if not text:
        return ""
    lead = re.match(r"^\s*", text).group(0)
    trail = re.search(r"\s*$", text).group(0)
    core = text.strip()
    if not core:
        return text
    out = esc(core)
    out = out.replace("\n", "<br>" if in_table else "\\\n")
    if style["s"]:
        out = f"~~{out}~~"
    if style["i"]:
        out = f"*{out}*"
    if style["b"]:
        out = f"**{out}**"
    if style["link"]:
        out = f"[{out}]({style['link']})"
    return lead + out + trail


def inline(nodes, in_table=False):
    # Join neighboring runs that share a style, so we never write **a****b**
    runs = []
    for t in nodes:
        if t.get("type") != "TEXT":
            continue
        text = (t.get("textData") or {}).get("text", "")
        st = run_style(t)
        if runs and runs[-1][1] == st:
            runs[-1][0] += text
        else:
            runs.append([text, st])
    return "".join(wrap(text, st, in_table) for text, st in runs)


def plain(nodes):
    out = []
    for t in nodes:
        if t.get("type") == "TEXT":
            out.append((t.get("textData") or {}).get("text", ""))
        else:
            out.append(plain(t.get("nodes", [])))
    return "".join(out)


# ---------------------------------------------------------------- code
def guess_lang(code):
    """Wix doesn't save a code block's language, so make a sensible guess."""
    c = code.strip()
    if not c:
        return ""
    if re.match(r"^[\[{]", c) and re.search(r'"\s*:', c):
        return "json"
    if re.search(r"\b(Get|Set|New|Remove|Install|Import|Connect|Invoke|Add|Update|Start|Stop|Write|Select|Where|ForEach|Export|Test)-[A-Z][A-Za-z]+", c) or (re.search(r"\$[A-Za-z_]+\s*=", c) and "$(" not in c):
        return "powershell"
    if re.search(r"Console\.Write|\bpublic (class|void|string|int|override|static|abstract|interface)\b|^using System|^\s*(string|int|bool|double|var|decimal)\s+\w+\s*=.*;|\bnew [A-Z]\w+\(", c, re.M):
        return "csharp"
    if re.search(r'^\s*(resource|variable|provider|module|output|terraform)\s+"', c, re.M):
        return "hcl"
    if re.search(r"^\s*(def |import |from \S+ import |print\()", c, re.M):
        return "python"
    if re.search(r"^\s*(const|let|function|export|import)\b.*[;{]?$", c, re.M) and re.search(r"=>|\bconsole\.|\bdocument\.", c):
        return "javascript"
    if re.search(r"^\s*<[a-zA-Z!]", c) and re.search(r"</[a-zA-Z]+>", c):
        return "html"
    if re.search(r"^\s*(apiVersion|kind|name|on|jobs|steps):", c, re.M) and "{" not in c[:80]:
        return "yaml"
    if re.search(r"^\s*(SELECT|INSERT|UPDATE|CREATE TABLE)\b", c, re.I | re.M):
        return "sql"
    if re.search(r"^\s*(\$ |sudo |az |apt |brew |git |curl |cd |ls |export |kubectl |ssh |systemctl |chmod |echo |npm |npx |docker |#!/)", c, re.M):
        return "bash"
    if re.search(r"\|\s*(where|summarize|project|extend|take|order by)\b", c):
        return "kusto"
    return ""


# ---------------------------------------------------------------- blocks
LISTS = ("BULLETED_LIST", "ORDERED_LIST")


class Post:
    def __init__(self, raw, name):
        self.raw = raw
        self.name = name
        self.assets = {}  # path inside --site -> Wix address
        self.by_id = {}
        self.img_n = 0

    def add_image(self, src_id, label=None):
        """The same Wix image used twice in a post becomes one file."""
        src_id = src_id.replace(WIX_MEDIA, "").split("?")[0]
        if src_id in self.by_id:
            return self.by_id[src_id]
        ext = os.path.splitext(src_id)[1].lower() or ".png"
        ext = ".jpg" if ext == ".jpeg" else ext
        if label is None:
            self.img_n += 1
            label = f"{self.img_n:02d}"
        file = f"{self.name}-{label}{ext}"
        self.by_id[src_id] = file
        self.assets[f"{args.images_dir}/{file}"] = WIX_MEDIA + src_id
        return file

    def image_md(self, src, alt, link=None):
        sid = (src or {}).get("id") or (src or {}).get("url", "")
        if not sid:
            return None
        file = self.add_image(sid)
        alt = (alt or "").replace("]", ")").replace("[", "(").replace("\n", " ").strip()
        md = f"![{alt}]({args.image_url}{file})"
        return f"[{md}]({clean_url(link)})" if link else md

    def add_file(self, src, name):
        sid = src.get("id") or ""
        url = src.get("url") or (WIX_FILES + sid)
        file = re.sub(r"[^A-Za-z0-9._-]+", "-", name or os.path.basename(sid) or "download").strip("-")
        self.assets[f"{args.files_dir}/{file}"] = url
        return file

    def block(self, n, prev=None):
        t = n.get("type")
        if t == "PARAGRAPH":
            txt = inline(n.get("nodes", [])).strip()
            if not txt:
                return None
            # Escape text that Markdown would otherwise read as a heading, list, or quote
            txt = re.sub(r"^(#+\s|[-+]\s|>)", r"\\\1", txt)
            return re.sub(r"^(\d+)\.(\s)", r"\1\\.\2", txt)
        if t == "HEADING":
            level = min(max((n.get("headingData") or {}).get("level", 2), 2), 4)
            txt = re.sub(r"^\*\*(.*)\*\*$", r"\1", inline(n.get("nodes", [])).strip())
            return f"{'#' * level} {txt}" if txt else None
        if t == "CODE_BLOCK":
            code = plain(n.get("nodes", [])).rstrip("\n")
            fence = "```"
            while fence in code:
                fence += "`"
            return f"{fence}{guess_lang(code)}\n{code}\n{fence}"
        if t in LISTS:
            return self.listing(n, prev)
        if t == "BLOCKQUOTE":
            inner = [x for x in (self.block(c) for c in n.get("nodes", [])) if x]
            return "\n>\n".join("\n".join("> " + line for line in x.split("\n")) for x in inner) or None
        if t == "IMAGE":
            d = n.get("imageData") or {}
            return self.image_md((d.get("image") or {}).get("src"), d.get("altText"), (d.get("link") or {}).get("url"))
        if t == "GALLERY":
            pics = []
            for item in (n.get("galleryData") or {}).get("items") or []:
                img = item.get("image") or {}
                md = self.image_md((img.get("media") or {}).get("src"), item.get("altText") or item.get("title"))
                if md:
                    pics.append(md)
            return "\n\n".join(pics) or None
        if t == "VIDEO":
            src = ((n.get("videoData") or {}).get("video") or {}).get("src") or {}
            url = src.get("url")
            return f"[Watch the video]({clean_url(url)})" if url else None
        if t == "DIVIDER":
            return "---"
        if t == "TABLE":
            return self.table(n)
        if t == "HTML":
            d = n.get("htmlData") or {}
            html = (d.get("html") or "").replace("<strike>", "<del>").replace("</strike>", "</del>").strip()
            if html:
                return f'<div class="legacy-embed">\n{html}\n</div>'
            return f"[Open the embedded content]({clean_url(d['url'])})" if d.get("url") else None
        if t == "FILE":
            d = n.get("fileData") or {}
            file = self.add_file(d.get("src") or {}, d.get("name"))
            size = d.get("size")
            label = esc(d.get("name") or file) + (f" ({round(size / 1024)} KB)" if isinstance(size, (int, float)) and size else "")
            return f"[Download {label}]({args.file_url}{file})"
        if t in ("LINK_PREVIEW", "EMBED"):
            d = n.get("linkPreviewData") or n.get("embedData") or {}
            url = (d.get("link") or {}).get("url") or d.get("src")
            title = esc(d.get("title") or (d.get("oembed") or {}).get("title") or url or "")
            return f"[{title}]({clean_url(url)})" if url else None
        # Anything else (collapsible lists, buttons, polls): keep the blocks or text inside
        kids = [x for x in (self.block(c) for c in n.get("nodes", []) if c.get("type") != "TEXT") if x]
        if kids:
            return "\n\n".join(kids)
        txt = plain(n.get("nodes", [])).strip()
        return esc(txt) or None

    def listing(self, n, prev):
        ordered = n["type"] == "ORDERED_LIST"
        data = n.get("orderedListData") or n.get("bulletedListData") or {}
        indent = data.get("indentation", 0) or 0
        start = data.get("start", 1) or 1
        lines = []
        items = [c for c in n.get("nodes", []) if c.get("type") == "LIST_ITEM"]
        for i, item in enumerate(items):
            marker = f"{start + i}. " if ordered else "- "
            pad = " " * len(marker)
            parts = []
            for c in item.get("nodes", []):
                if c.get("type") in LISTS:
                    sub = self.listing(c, None)
                    if sub:
                        parts.append("\n".join(pad + ln if ln else ln for ln in sub.split("\n")))
                else:
                    b = self.block(c)
                    if b:
                        parts.append(b)
            if not parts:
                continue
            first, *rest = parts
            first_lines = first.split("\n")
            text = marker + first_lines[0] + "".join("\n" + pad + ln for ln in first_lines[1:])
            for r in rest:
                text += ("\n" + r) if r.startswith(pad) else ("\n\n" + "\n".join(pad + ln if ln else ln for ln in r.split("\n")))
            lines.append(text)
        if not lines:
            return None
        out = "\n".join(lines)
        # Wix shows nesting as an indentation level on the next list, not as a list inside a list
        if indent and prev in LISTS:
            out = "\x00NEST\x00" + "\n".join(("    " * indent) + ln if ln else ln for ln in out.split("\n"))
        return out

    def table(self, n):
        rows = []
        for r in n.get("nodes", []):
            if r.get("type") != "TABLE_ROW":
                continue
            cells = []
            for c in r.get("nodes", []):
                parts = []
                for p in c.get("nodes", []):
                    if p.get("type") in LISTS:
                        for li in p.get("nodes", []):
                            parts.append("• " + " ".join(inline(x.get("nodes", []), True) for x in li.get("nodes", [])))
                    elif p.get("type") == "CODE_BLOCK":
                        parts.append("`" + plain(p.get("nodes", [])).replace("|", "\\|").replace("\n", " ") + "`")
                    else:
                        parts.append(inline(p.get("nodes", []), True))
                cells.append("<br>".join(x for x in parts if x.strip()).strip() or " ")
            rows.append(cells)
        if not rows:
            return None
        width = max(len(r) for r in rows)
        rows = [r + [" "] * (width - len(r)) for r in rows]
        head, *body = rows
        out = ["| " + " | ".join(head) + " |", "|" + "|".join(["---"] * width) + "|"]
        return "\n".join(out + ["| " + " | ".join(r) + " |" for r in body])

    def body(self):
        blocks, prev = [], None
        for n in (self.raw.get("richContent") or {}).get("nodes", []):
            b = self.block(n, prev=prev)
            if b:
                if b.startswith("\x00NEST\x00"):
                    b = b[len("\x00NEST\x00"):]
                    if blocks:
                        blocks[-1] += "\n" + b
                        prev = n["type"]
                        continue
                blocks.append(b)
                prev = n["type"]
        return "\n\n".join(blocks).strip() + "\n"


def yq(s):
    return json.dumps(s or "", ensure_ascii=False)


def file_name(slug, taken):
    """Plain-letter file name: accents dropped, long slugs trimmed at a word."""
    s = unicodedata.normalize("NFKD", slug).encode("ascii", "ignore").decode()
    if len(s) > 60:
        s = s[:61].rsplit("-", 1)[0]
    s = s.strip("-") or "post"
    base_name, n = s, 2
    while s in taken:
        s = f"{base_name}-{n}"
        n += 1
    taken.add(s)
    return s


def cover_of(raw):
    media = raw.get("media") or {}
    img = (media.get("wixMedia") or {}).get("image") or raw.get("heroImage") or {}
    return img.get("id") or img.get("url"), media.get("altText") or img.get("altText") or ""


def main():
    posts_dir = os.path.join(args.site, args.posts_dir)
    os.makedirs(posts_dir, exist_ok=True)
    manifest, taken, drafts = {}, set(), 0
    for raw in posts:
        slug = slug_of(raw)
        name = file_name(slug, taken)
        p = Post(raw, name)
        body = p.body()

        hero, hero_alt = cover_of(raw)
        cover = p.add_image(hero, "cover") if hero else None
        if not cover and p.by_id:
            cover = next(iter(p.by_id.values()))  # fall back to the first picture in the post

        topic, tags = classify(raw)
        date = raw.get("firstPublishedDate") or raw.get("editedDate") or raw.get("createdDate") or ""
        fm = ["---", f"title: {yq(raw.get('title'))}"]
        if date:
            fm.append(f"date: {date[:19]}Z")
        mod = raw.get("lastPublishedDate") or ""
        if mod and date and mod[:10] != date[:10]:
            fm.append(f"lastmod: {mod[:19]}Z")
        fm += [f"slug: {yq(slug)}", f"description: {yq((raw.get('excerpt') or '').strip())}"]
        if topic:
            fm.append(f"topics: [{yq(topic)}]")
        fm.append("tags: [" + ", ".join(yq(t) for t in tags) + "]")
        if cover:
            fm += [f"cover: {yq(args.image_url + cover)}", f"coverAlt: {yq(hero_alt)}",
                   f"images: [{yq(args.image_url + cover)}]"]
        if raw.get("_draft"):
            fm.append("draft: true")
            drafts += 1
        fm.append("---")
        with open(os.path.join(posts_dir, name + ".md"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(fm) + "\n\n" + body)
        manifest.update(p.assets)

    with open(os.path.join(args.site, "wix-images.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print(f"Wrote {len(posts)} posts ({drafts} drafts) to {posts_dir}")
    print(f"Listed {len(manifest)} images plus files in {os.path.join(args.site, 'wix-images.json')}")
    print("Next: run download_wix_images.py, or the GitHub Actions workflow, to fetch them.")


if __name__ == "__main__":
    main()
