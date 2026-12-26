# Wix Exit Kit

Shannon Eldridge-Kuehn, December 26, 2026

Everything I used to move six years of blog posts off Wix, cleaned up so it works for any Wix blog. You get your posts out as raw data, turn them into Markdown files, bring every picture along, then send every old link to the same page on your new site.

I wrote up the whole move in [Getting Out of Wix: The Converter, the GitHub Action, and the Checklist I Wish I'd Had](https://wrongroadsworthtaking.com/post/getting-out-of-wix-the-converter-the-github-action-and-the-checklist/). This kit is the code from that post, with my domain plus my own tag rules swapped for settings you choose.

## What's in the kit

| File | What it does |
|---|---|
| `export_wix_blog.py` | Downloads every post, with its full content, through Wix's API into one file. That file is your backup. |
| `convert_wix_to_markdown.py` | Turns the export into one Markdown file per post, plus a list of every image to download. |
| `download_wix_images.py` | Downloads the images plus attached files from that list. |
| `get-wix-images.yml` | A GitHub Actions workflow that runs the downloader for you, then commits the pictures. |
| `redirect-worker.js` | A Cloudflare Worker that sends every old Wix address to the same page on your new site. |
| `wrangler.redirect.jsonc` | Settings for the redirect Worker. |
| `tag-rules-example.json` | Optional rules that add tags plus a topic to posts from their titles. |
| `sample-export.json` | A small made-up export, for trying the converter before you touch your own blog. |
| `CHECKLIST.md` | Every step of leaving Wix, in order, including the ones code can't do for you. |

The Python scripts use only Python's standard library, so there's nothing to install except Python itself. The redirect Worker needs Node.js plus a Cloudflare account.

## Before you start

- **Python 3.9 or newer.** Run `python3 --version` to check. On Windows, the command is often `py --version`.
- **A new home for your posts.** The converter writes files for [Hugo](https://gohugo.io) by default, though any site generator that reads Markdown with front matter works. If you don't have a site yet, my guide to [connecting GitHub to Cloudflare](https://wrongroadsworthtaking.com/post/connecting-github-to-cloudflare-the-hugo-site-that-deploys-itself/) walks through building one from scratch.
- **Owner or admin access to your Wix site**, so you can create an API key.

## Try the converter on the sample first

Before you touch your own blog, run the converter on the made-up export in this kit:

```bash
python3 convert_wix_to_markdown.py sample-export.json --site ./try-it --old-domain www.old-example.com
```

Open `try-it/content/post/my-first-post.md`. You'll see headings, bold text, a code block with its language guessed, nested lists, a table, images, plus a link to another post rewritten to the new site's address. Delete the `try-it` folder when you're done looking.

## Step 1: Create a Wix API key

The exporter reads your blog through Wix's REST API, which needs an API key plus your site's ID.

1. Open the [API Keys Manager](https://manage.wix.com/account/api-keys) while signed in to Wix, then select **Generate API Key**.
2. Give the key a name, such as `blog export`.
3. Under the sites the key can reach, pick only the site you're moving.
4. Under permissions, give the key access to **Wix Blog**. Reading is all the exporter does, so you don't need anything else.
5. Select **Generate Key**. Wix may text you a code for two-step verification first.
6. Copy the key right away. Wix shows the full key only once.

Now find your site ID. Open your site's dashboard in Wix, then look at the address bar. The address looks like `https://manage.wix.com/dashboard/12345678-90ab-cdef-1234-567890abcdef/home`, and the long code after `/dashboard/` is your site ID.

Treat the API key like a password. Don't paste it into a file in your repo, plus delete the key in the API Keys Manager once your export is done.

## Step 2: Export everything

Put the key plus site ID in your terminal's environment, then run the exporter.

On a Mac or Linux:

```bash
export WIX_API_KEY="paste-your-key-here"
export WIX_SITE_ID="paste-your-site-id-here"
python3 export_wix_blog.py --out wix-export.json.gz --drafts --metrics
```

On Windows, in PowerShell:

```powershell
$env:WIX_API_KEY = "paste-your-key-here"
$env:WIX_SITE_ID = "paste-your-site-id-here"
py export_wix_blog.py --out wix-export.json.gz --drafts --metrics
```

The exporter prints its progress as it pages through your posts, 100 at a time. It saves:

- `wix-export.json.gz`: every published post with its full content, SEO settings, plus address. `--drafts` adds your unpublished drafts too.
- `history.csv`: each post's views, likes, plus comments, from `--metrics`. The file works as-is with the history importer in my [cookie-free-analytics-kit](https://github.com/sbkuehn/cookie-free-analytics-kit), if you want your old numbers in your new site's stats.

Keep `wix-export.json.gz` somewhere safe. Every later step reads from this one file, so you can rerun the conversion as often as you like without going back to Wix. The file also doubles as a full backup of your blog. The kit's `.gitignore` keeps the export plus `history.csv` out of your repo by default.

## Step 3: Convert your posts to Markdown

Run the converter from your new site's folder, telling it your old Wix domain:

```bash
python3 convert_wix_to_markdown.py wix-export.json.gz --site . --old-domain www.your-old-site.com
```

The converter writes one file per post into `content/post/`, plus `wix-images.json`, the list of pictures to download. Along the way, the converter does the following:

- **Keeps every slug,** so `/post/my-post` on Wix becomes `/post/my-post/` on the new site.
- **Rewrites links to your own posts** as links on the new site, then strips tracking parameters such as `utm_source`, `fbclid`, plus `gclid` from every link.
- **Guesses each code block's language,** since Wix doesn't save one. It knows PowerShell, Bash, Python, C#, JavaScript, HTML, SQL, KQL, HCL, YAML, plus JSON.
- **Escapes accidental Markdown,** so a paragraph that starts with `#` or `1.` stays a paragraph.
- **Turns your Wix tags into tags,** plus your cover image into `cover` plus `images` front matter.
- **Names every picture predictably,** such as `my-post-01.png`. An image used twice in a post becomes one file.
- **Marks drafts** with `draft: true`, so they never go live by accident.

### Fit the output to your site

The defaults suit a standard Hugo site. Change them with these options:

| Option | Default | What it sets |
|---|---|---|
| `--posts-dir` | `content/post` | Where post files go |
| `--section` | `post` | The address section for posts, as in `/post/my-post/` |
| `--images-dir` | `static/images` | Where images go |
| `--image-url` | `/images/` | The address images get on the site |
| `--files-dir` | `static/files` | Where attached documents, such as PDFs, go |
| `--file-url` | `/files/` | The address those documents get |
| `--rules` | none | A tag rules file, described below |
| `--no-drafts` | off | Leaves drafts out even if the export has them |

If your theme expects the cover image under a different name, such as `featured_image` or `cover.image`, search plus replace `cover:` across the post files after converting.

### Add tags plus a topic with rules (optional)

Six years of Wix tags drift. A rules file adds tags based on each post's title plus its Wix tags. Copy `tag-rules-example.json`, edit the patterns, then pass the file with `--rules`:

```bash
python3 convert_wix_to_markdown.py wix-export.json.gz --site . --old-domain www.your-old-site.com --rules my-rules.json
```

Each pattern is a regular expression, matched without regard to case. Under `"tags"`, every match adds that tag. Under `"topics"`, the first match in the list sets a single `topics` value, which suits themes that filter posts by one main subject.

### Check the results

Run `npx hugo server` (or your generator's preview), then open a dozen posts side by side with the originals on Wix. Look closely at code blocks, tables, nested lists, plus embedded videos. When something looks wrong, fix the converter, then run the same command again. The converter overwrites its own files, so start from a clean commit if you've already edited posts by hand.

Wix embeds, such as an iframe for a slide deck, come through as raw HTML. Hugo hides raw HTML unless you allow it in `hugo.toml`:

```toml
[markup.goldmark.renderer]
  unsafe = true
```

## Step 4: Download your images

The converter only lists the pictures, so the downloader fetches them next. From your site's folder:

```bash
pip install pillow   # optional, shrinks very wide images
python3 download_wix_images.py --site .
```

The downloader skips anything already on disk, so a second run only fetches what's missing. Images wider than 1,800 pixels get shrunk to keep your repo lean, as long as Pillow is installed (change the width with `--max-width`). Any file that fails gets listed at the end, plus the script exits with an error, so nothing slips by quietly.

### Or let GitHub Actions download them

Some networks block Wix's image servers, or you may simply rather not download hundreds of files on your laptop. A GitHub Actions runner has an open internet connection, so the workflow in this kit can do the download inside your repo:

1. Commit `wix-images.json` plus `download_wix_images.py` to the top of your repo, then push.
2. Copy `get-wix-images.yml` to `.github/workflows/get-wix-images.yml` in your repo, then push again.
3. On GitHub, open your repo's **Actions** tab, select **Get images from Wix (run once)**, then select **Run workflow**.
4. When the run finishes, pull the new commit with `git pull`.

The workflow commits under the name of whoever pressed **Run workflow**, with that person's private GitHub noreply address. If the run shows red, open the **Download** step to see which files failed, then run the workflow again. Every picture that did come down is already committed.

Once your images are in, delete the workflow file. It only needs to run once.

## Step 5: Keep every old link working

Search results, social posts, plus other people's blogs all point at your Wix addresses. A permanent (301) redirect sends each visitor to the same page on your new site, plus tells search engines the page moved.

This step uses a Cloudflare Worker, so your old domain's DNS has to be on Cloudflare. If Wix registered your domain, transfer the domain out of Wix first, or point its nameservers at Cloudflare.

Before you change anything, write down your domain's email records (MX, SPF, DKIM, DMARC) so mail keeps flowing.

1. Install Wrangler, Cloudflare's command-line tool, in the kit's folder with `npm install`, then sign in with `npx wrangler login`.
2. Open `wrangler.redirect.jsonc`. Under `routes`, put your old domain plus its `www` version. Under `vars`, set `NEW_SITE` to your new site's address, plus `POST_LIST` to where Wix's `/blog` pages should land.
3. In Cloudflare's dashboard, delete any `A`, `AAAA`, or `CNAME` records for your old domain's web addresses that still point at Wix. Leave the email records alone. Cloudflare can't attach a Worker to a name that still has a `CNAME`.
4. Deploy with `npm run redirect:deploy`.

The Worker turns `/post/my-post` into `/post/my-post/` on the new site, sends Wix's blog home, category, plus tag pages to your post list, then keeps any query string. You can try it locally first with `npm run redirect:dev`, then open `http://localhost:8787/post/anything` to see the redirect.

Then test a handful of real old links, from Google results plus your own social posts, to make sure each one lands on the right page.

## Step 6: Finish the move

The rest of leaving Wix is checklist work: search engines, the Media Manager, canceling the plan, plus keeping your old domain renewed. [CHECKLIST.md](CHECKLIST.md) has every step in order.

## When something goes wrong

| What you see | What to check |
|---|---|
| `Wix refused the request (403)` | The API key needs **Wix Blog** permission, plus access to this site. Also check that `WIX_SITE_ID` is the code from your dashboard address. |
| `Wix says the Blog app isn't installed` | The site ID points at a different site. Copy the ID from the dashboard of the site with your blog. |
| `Set WIX_API_KEY first` | The variable isn't set in this terminal window. Set both variables again, in the same window you run the script from. |
| A post's links still point at Wix | `--old-domain` doesn't match the domain in those links. Try it with or without `www`. The converter only rewrites links to posts that are in the export. |
| A code block has the wrong language | Change the label after the opening fence by hand, or add a pattern to `guess_lang` in the converter. |
| Pictures don't show on the new site | Check that `--images-dir` puts files where your site serves them, then that `--image-url` matches that address. |
| Some images fail to download | Run the downloader again. If the same files keep failing, open their Wix addresses from `wix-images.json` in a browser. Wix may have removed the file. |
| The redirect Worker won't deploy on your domain | A `CNAME` record still points at Wix. Delete the record for that name, then deploy again. |

## License

MIT. Use the code however you like, plus change anything that doesn't fit your blog.
