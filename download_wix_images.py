#!/usr/bin/env python3
"""Download every image plus file your old Wix posts use into your new site.

Reads wix-images.json (path in your site -> Wix address), skips anything
already on disk, then shrinks oversized images so the repo stays lean. Safe to
run again: only what's missing gets downloaded. Exits with an error when
anything failed, so a GitHub Actions run turns red instead of hiding gaps.

Shannon Eldridge-Kuehn, December 26, 2026

Usage:  python3 download_wix_images.py [--site .] [--max-width 1800]
Pillow (pip install pillow) is optional. Without it, images keep their size.
"""
import argparse
import io
import json
import os
import sys
import time
import urllib.request
import urllib.error

try:
    from PIL import Image  # optional, used to downsize big images
except ImportError:
    Image = None

UA = "Mozilla/5.0 (wix-exit-kit image download)"


def fetch(url, tries=4):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read(), r.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None, "404"
            err = str(e)
        except Exception as e:  # network blips
            err = str(e)
        time.sleep(2 * (attempt + 1))
    return None, err


def alt_urls(url):
    """Wix serves document uploads from a few hosts, so try each one."""
    yield url
    if "/_files/ugd/" in url:
        name = url.rsplit("/", 1)[1]
        prefix = name.split("_", 1)[0]
        yield f"https://{prefix}.filesusr.com/ugd/{name}"
        yield f"https://static.wixstatic.com/ugd/{name}"


def shrink(data, path, max_width):
    if Image is None:
        return data
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        return data
    try:
        im = Image.open(io.BytesIO(data))
        if getattr(im, "is_animated", False) or im.width <= max_width:
            return data
        h = round(im.height * max_width / im.width)
        im = im.resize((max_width, h), Image.LANCZOS)
        out = io.BytesIO()
        if ext == ".png":
            im.save(out, "PNG", optimize=True)
        elif ext == ".webp":
            im.save(out, "WEBP", quality=88)
        else:
            im.convert("RGB").save(out, "JPEG", quality=88, optimize=True, progressive=True)
        return out.getvalue() if out.tell() < len(data) else data
    except Exception:
        return data


def main():
    ap = argparse.ArgumentParser(description="Download the images plus files listed in wix-images.json.")
    ap.add_argument("--site", default=".", help="Your new site's folder, where wix-images.json lives")
    ap.add_argument("--max-width", type=int, default=1800, help="Shrink wider images to this width")
    args = ap.parse_args()
    ROOT = args.site
    with open(os.path.join(ROOT, "wix-images.json"), encoding="utf-8") as fh:
        manifest = json.load(fh)
    got = skipped = 0
    failed = []
    for rel, url in sorted(manifest.items()):
        dest = os.path.join(ROOT, rel)
        if os.path.exists(dest) and os.path.getsize(dest) > 0:
            skipped += 1
            continue
        data, info = None, ""
        for u in alt_urls(url):
            data, info = fetch(u)
            if data:
                break
        if not data:
            failed.append((rel, url, info))
            continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(shrink(data, dest, args.max_width))
        got += 1
        if got % 25 == 0:
            print(f"  ...{got} downloaded", flush=True)
    print(f"downloaded {got}, already present {skipped}, failed {len(failed)}")
    for rel, url, info in failed:
        print(f"  FAILED {rel} <- {url} ({info})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
