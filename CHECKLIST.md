# The checklist for leaving Wix for good

Shannon Eldridge-Kuehn, December 26, 2026

Everything in one place, in the order I'd follow next time. The script names point to the files in this kit.

## Before you build anything

- [ ] Export every post, drafts included, with `export_wix_blog.py --drafts --metrics`. Keep the export file as your backup.
- [ ] List every image plus file your posts use (`convert_wix_to_markdown.py` writes the list), then download them all with `download_wix_images.py`.
- [ ] Save your numbers: views, likes, plus comments per post. `--metrics` writes them to `history.csv`.
- [ ] Export your subscribers, contacts, or members if you have them. Wix keeps those under **Contacts** plus **Members** in the dashboard.
- [ ] Write down the pages that aren't blog posts (forms, bookings, a store), then decide what replaces each one.
- [ ] Note your URL patterns, so the new site can match them. Wix posts live at `/post/<slug>`.

## While you build

- [ ] Convert to Markdown, then open a dozen posts side by side with the originals. Check code blocks, tables, lists, plus embedded videos.
- [ ] Give every image alt text. Search the converted posts for `![](` to find pictures with none.
- [ ] Scan screenshots plus post text for personal details (email addresses, IP addresses, host names, account IDs) before anything goes public.
- [ ] Keep slugs the same, so old links map one to one.
- [ ] Search the converted posts for your old domain plus `wixstatic.com`. Any hit is a link the converter couldn't match, usually to a deleted post, or an image that still loads from Wix.
- [ ] Check for links to posts that are still drafts. The converter rewrites those, but they lead to a missing page until the draft goes live.

## Cutting over

- [ ] Point your domain's web records away from Wix, but leave email records (MX, SPF, DKIM, DMARC) alone.
- [ ] Redirect every old address to the same page on the new site with a 301. `redirect-worker.js` does this on Cloudflare.
- [ ] Test a handful of old links from Google, LinkedIn, plus your own posts.
- [ ] Add the new site to Google Search Console plus Bing Webmaster Tools, submit the sitemap, then use Search Console's Change of Address tool.

## After the move

- [ ] Empty the Wix Media Manager, since Wix can keep serving those files at their old image addresses.
- [ ] Cancel the Wix plan.
- [ ] Keep renewing your old domain. If the name lapses, every old link breaks, plus someone else could buy the address.
- [ ] Remove one-time tools, like the image workflow, once their job is done.
- [ ] Clear stale results for your old domain with the Removals tool in Google Search Console. The domain is still yours, so the Removals tool fits better than Refresh Outdated Content, which is meant for sites you don't own.
- [ ] Delete the Wix site.
