#!/usr/bin/env python3
"""Export every Wix blog post, with its full rich content, into one JSON file.

The file holds published posts, optional drafts, tag labels, plus optional
views, likes, and comments per post. Keep it as your backup: the converter
reads this file, so you can rerun the conversion as often as you like without
going back to Wix.

Shannon Eldridge-Kuehn, December 26, 2026

Usage:
  export WIX_API_KEY="..."   # from https://manage.wix.com/account/api-keys
  export WIX_SITE_ID="..."   # the ID in your site's dashboard address
  python3 export_wix_blog.py --out wix-export.json.gz [--drafts] [--metrics]

Needs Python 3.9 or newer. No packages to install.
"""
import argparse
import csv
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = os.environ.get("WIX_API_BASE", "https://www.wixapis.com")  # override only for testing


def call(method, path, query=None, body=None, tries=4):
    url = API + path
    if query:
        url += "?" + urllib.parse.urlencode(query, doseq=True)
    data = json.dumps(body).encode() if body is not None else None
    headers = {
        "Authorization": os.environ["WIX_API_KEY"],
        "wix-site-id": os.environ["WIX_SITE_ID"],
        "Content-Type": "application/json",
    }
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            text = e.read().decode(errors="replace")[:300]
            if e.code in (401, 403):
                sys.exit(f"Wix refused the request ({e.code}). Check the API key's permissions "
                         f"include Wix Blog, then check WIX_SITE_ID.\n{text}")
            if e.code == 428:
                sys.exit("Wix says the Blog app isn't installed on this site. Check WIX_SITE_ID.")
            if e.code < 500 and e.code != 429:
                sys.exit(f"Wix answered {e.code} for {path}: {text}")
        except urllib.error.URLError as e:
            if attempt == tries - 1:
                sys.exit(f"Couldn't reach Wix: {e.reason}")
        time.sleep(2 * (attempt + 1))
    sys.exit(f"Wix kept failing for {path}. Try again in a few minutes.")


def list_all(path, key, extra):
    """Page through a Wix list call 100 items at a time."""
    items, offset = [], 0
    while True:
        page = call("GET", path, dict(extra, **{"paging.limit": 100, "paging.offset": offset}))
        batch = page.get(key) or []
        items += batch
        total = (page.get("metaData") or {}).get("total")
        offset += len(batch)
        print(f"  {key}: {len(items)}" + (f" of {total}" if total else ""), flush=True)
        if not batch or len(batch) < 100 or (total is not None and offset >= total):
            return items


def all_tags():
    tags, offset = {}, 0
    while True:
        page = call("POST", "/blog/v3/tags/query", body={"query": {"paging": {"limit": 100, "offset": offset}}})
        batch = page.get("tags") or []
        for t in batch:
            tags[t["id"]] = t.get("label") or t.get("slug") or t["id"]
        offset += len(batch)
        if len(batch) < 100:
            return tags


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="wix-export.json.gz", help="Where to save the export")
    ap.add_argument("--drafts", action="store_true", help="Also export unpublished drafts")
    ap.add_argument("--metrics", action="store_true",
                    help="Also save views, likes, plus comments for each post, and write history.csv")
    ap.add_argument("--path-prefix", default="/post/",
                    help="Address prefix your new site uses for posts, for history.csv (default /post/)")
    args = ap.parse_args()
    for name in ("WIX_API_KEY", "WIX_SITE_ID"):
        if not os.environ.get(name):
            sys.exit(f"Set {name} first. The README's Step 1 shows where to find it.")

    print("Exporting published posts...")
    posts = list_all("/blog/v3/posts", "posts", {"fieldsets": ["RICH_CONTENT", "SEO", "URL"]})
    drafts = []
    if args.drafts:
        print("Exporting drafts...")
        drafts = list_all("/blog/v3/draft-posts", "draftPosts",
                          {"status": "UNPUBLISHED", "fieldsets": ["RICH_CONTENT", "URL"]})
    print("Exporting tags...")
    tags = all_tags()

    metrics = {}
    if args.metrics:
        print("Exporting views, likes, plus comments...")
        for i, p in enumerate(posts, 1):
            metrics[p["id"]] = call("GET", f"/blog/v3/posts/{p['id']}/metrics").get("metrics") or {}
            if i % 25 == 0:
                print(f"  metrics: {i} of {len(posts)}", flush=True)
        with open("history.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["path", "title", "topic", "published", "views", "likes", "comments"])
            for p in posts:
                m = metrics.get(p["id"], {})
                w.writerow([f"{args.path_prefix}{p['slug']}/", p.get("title", ""), "",
                            (p.get("firstPublishedDate") or "")[:10],
                            m.get("views", 0), m.get("likes", 0), m.get("comments", 0)])
        print("Wrote history.csv")

    export = {
        "exportedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tags": tags,
        "posts": posts,
        "drafts": drafts,
        "metrics": metrics,
    }
    with gzip.open(args.out, "wt", encoding="utf-8") as fh:
        json.dump(export, fh)
    print(f"Saved {len(posts)} posts, {len(drafts)} drafts, plus {len(tags)} tags to {args.out}")


if __name__ == "__main__":
    main()
