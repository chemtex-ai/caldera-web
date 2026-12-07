# -*- coding: utf-8 -*-
"""Go-live extras for the Caldera white site: 404, robots.txt, sitemap.xml, _redirects."""
import datetime, pathlib, re, build_white as bw

W = bw.WHITE
SITE = bw.SITE_URL
TODAY = datetime.date.today().isoformat()

PAGES = ["index.html","ontap.html","yellow.html","blue.html","strong.html",
         "about.html","faq.html","find.html","blog.html","contact.html","privacy.html",
         "pubcrawl.html"]
ARTICLES = ["blog/the-art-of-the-adda.html","blog/why-your-witbier-is-cloudy.html","blog/lager-vs-ale.html"]
PRIORITY = {"index.html":"1.0","ontap.html":"0.9","yellow.html":"0.9","blue.html":"0.9",
            "strong.html":"0.9","find.html":"0.8","about.html":"0.7","faq.html":"0.6",
            "contact.html":"0.6","blog.html":"0.5","privacy.html":"0.2",
            "pubcrawl.html":"0.8"}

# ---------- sitemap ----------
urls = "\n".join(
  f'  <url>\n    <loc>{bw.canon(p)}</loc>\n    <lastmod>{TODAY}</lastmod>\n'
  f'    <changefreq>{"weekly" if p in ("index.html","find.html","blog.html") else "monthly"}</changefreq>\n'
  f'    <priority>{PRIORITY[p]}</priority>\n  </url>' for p in PAGES)
urls += "\n" + "\n".join(
    f'  <url>\n    <loc>{SITE}/{a[:-5]}</loc>\n    <lastmod>{TODAY}</lastmod>\n'
    f'    <changefreq>yearly</changefreq>\n    <priority>0.7</priority>\n  </url>' for a in ARTICLES)
(W/"sitemap.xml").write_text(
  '<?xml version="1.0" encoding="UTF-8"?>\n'
  '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+urls+'\n</urlset>\n', encoding="utf-8")

# ---------- robots ----------
(W/"robots.txt").write_text(
  "User-agent: *\n"
  "Allow: /\n"
  "Disallow: /wp-admin/\n"
  "Disallow: /wp-content/\n"
  "Disallow: /wp-includes/\n"
  "Disallow: /wp-json/\n\n"
  f"Sitemap: {SITE}/sitemap.xml\n", encoding="utf-8")

# ---------- _redirects ----------
strip = "\n".join(f"/{p:<16} /{p[:-5]:<16} 301!" for p in PAGES if p != "index.html")
(W/"_redirects").write_text(f"""# ---- one canonical host: send the netlify.app copy to the domain ----
http://caldera-beer.netlify.app/*   https://caldera.beer/:splat   301!
https://caldera-beer.netlify.app/*  https://caldera.beer/:splat   301!

# ---- the review URL now lives at the root ----
/white/*           /:splat           301!
/white             /                 301!

# ---- legacy WordPress pages -> new site ----
/find-us/*         /find.html        301!
/find-us           /find.html        301!
/contact-us/*      /contact.html     301!
/contact-us        /contact.html     301!
/apply/*           /contact.html     301!
/apply             /contact.html     301!
/home              /                 301!
/index.html        /                 301!

# ---- drop the .html extension ----
{strip}

# ---- retired WordPress surface: gone, not moved ----
/wp-admin/*        /404.html         410
/wp-content/*      /404.html         410
/wp-includes/*     /404.html         410
/wp-json/*         /404.html         410
/wp-login.php      /404.html         410
/wp-cron.php       /404.html         410
/xmlrpc.php        /404.html         410
/feed              /404.html         410
/comments/feed     /404.html         410

# WordPress brute-force probes hunt xmlrpc.php down every path they can guess.
# ~11,800 hits in the last 7 days. Nothing here to attack, but 410 says gone for
# good so the better-behaved crawlers stop asking.
/*/xmlrpc.php      /404.html         410
/*/wp-login.php    /404.html         410
/wp/*              /404.html         410
/wordpress/*       /404.html         410

# ---- indexed spam URLs from the compromised WordPress ----
# These were returning 200 and serving the homepage, so every spam URL Google
# still had on file looked alive. The canonical tag pointed home, but a 200 is
# not a deindex signal; 410 is. None of our own pages take query parameters,
# so matching the homepage on a WordPress query key is unambiguous.
/  p=:v              /404.html         410!
/  page_id=:v        /404.html         410!
/  cat=:v            /404.html         410!
/  tag=:v            /404.html         410!
/  author=:v         /404.html         410!
/  s=:v              /404.html         410!
/  feed=:v           /404.html         410!
/  m=:v              /404.html         410!
/  attachment_id=:v  /404.html         410!
/  paged=:v          /404.html         410!

# ---- WordPress permalink and metadata shapes: 404 says "maybe later",
#      410 says "gone", which is what gets them out of the index ----
/2019/*            /404.html         410
/2020/*            /404.html         410
/2021/*            /404.html         410
/2022/*            /404.html         410
/2023/*            /404.html         410
/2024/*            /404.html         410
/2025/*            /404.html         410
/category/*        /404.html         410
/tag/*             /404.html         410
/author/*          /404.html         410
/trackback/*       /404.html         410
/*/trackback       /404.html         410
/wp-sitemap.xml    /404.html         410
/wp-sitemap-*.xml  /404.html         410
/sitemap_index.xml /404.html         410
/readme.html       /404.html         410
/license.txt       /404.html         410
""", encoding="utf-8")

# ---------- 404 ----------
BODY404 = '''<section class="chero nf"><div class="wrap maxw">
  <div class="eyebrow">Error 404</div>
  <h1>This page has <em>gone flat.</em></h1>
  <p>The page you were after isn't here any more &mdash; but the beer still is.</p>
  <div class="hero-ctas nf-ctas">
    <a class="btn btn-gold" href="/">Back to Caldera</a>
    <a class="btn btn-ghost" href="/find.html">Where to Find Caldera</a>
  </div>
</div></section>'''

html = bw.clean(bw.standalone_w(
    "Page Not Found — Caldera",
    "That page isn't here any more. Head back to Caldera — Calcutta's Finest Craft.",
    BODY404, "", "", "404.html"))

# root-absolute paths so the page works at ANY depth Netlify serves it from
html = re.sub(r'(href|src)="assets/', r'\1="/assets/', html)
html = re.sub(r'(href|src)="(?!/|https?:|#|mailto:|tel:)([A-Za-z0-9_\-]+\.html)', r'\1="/\2', html)
html = html.replace('<meta name="robots" content="index,follow,max-image-preview:large">',
                    '<meta name="robots" content="noindex,follow">')
html = html.replace(f'<link rel="canonical" href="{SITE}/404.html">\n', '')
(W/"404.html").write_text(html, encoding="utf-8")

# ---- IndexNow: lets Bing, Yandex and DuckDuckGo know the moment a page changes.
# Bing's index is what ChatGPT and Copilot search against, so this matters for AEO
# as much as for search. The key file must stay at the site root.
INDEXNOW_KEY = "fdb85ba8a97210ef6e938e858b867446"
(W/f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY, encoding="utf-8")

print("go-live files written: sitemap.xml, robots.txt, _redirects, 404.html, indexnow key")
