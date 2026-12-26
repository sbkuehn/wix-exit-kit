// Sends every request on your old Wix domain to the same page on your new site,
// with a permanent (301) redirect, so old links plus search results keep working.
// Shannon Eldridge-Kuehn, December 26, 2026
//
// Settings (vars in wrangler.redirect.jsonc):
//   NEW_SITE    your new site's address, such as https://www.example.com
//   POST_LIST   where Wix's /blog pages should land, such as /post/

export default {
  fetch(request, env) {
    const site = (env.NEW_SITE || "").replace(/\/+$/, "");
    if (!site) return new Response("Set NEW_SITE in wrangler.redirect.jsonc", { status: 500 });
    const { pathname, search } = new URL(request.url);
    let path = pathname;
    // Wix's blog home, category, tag, plus paging pages all become the new post list
    if (path === "/blog" || path.startsWith("/blog/")) path = env.POST_LIST || "/post/";
    // Wix addresses have no slash at the end, while Hugo's do. Leave files such as /image.png alone.
    else if (!path.endsWith("/") && !/\.[a-z0-9]+$/i.test(path)) path += "/";
    return Response.redirect(site + path + search, 301);
  },
};
