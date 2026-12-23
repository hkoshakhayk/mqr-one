#!/usr/bin/env python3
"""MQR.ONE static site generator.
   python3 src/build.py            -> dist/     (clean URLs, for GitHub Pages / any static host)
   python3 src/build.py --preview  -> preview/  (explicit index.html links, for the Claude artifact preview)
   PUBLIC = True  -> indexable, no draft bar, sitemap in robots.txt
"""
import os, re, sys, json, shutil, html, copy
from bs4 import BeautifulSoup
sys.path.insert(0, os.path.dirname(__file__))
from posts import POSTS

PUBLIC = True
BASE = "https://mqr.one"
EMAIL = "admin@mqr.one"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = "--preview" in sys.argv
OUT = os.path.join(ROOT, "preview" if PREVIEW else "docs")
SRC = open(os.path.join(ROOT, "src", "home.html"), encoding="utf-8").read()
POSTS = sorted(POSTS, key=lambda p: p["date"], reverse=True)

MONTHS = {"en": ["January","February","March","April","May","June","July","August","September","October","November","December"],
          "ar": ["يناير","فبراير","مارس","أبريل","مايو","يونيو","يوليو","أغسطس","سبتمبر","أكتوبر","نوفمبر","ديسمبر"]}
def fdate(d, L):
    y, m, dd = d.split("-"); return f"{int(dd)} {MONTHS[L][int(m)-1]} {y}"
def mins(n, L): return f"{n} min read" if L == "en" else f"{n} دقائق قراءة"
def T(L, en, ar): return en if L == "en" else ar
def esc(s): return html.escape(s, quote=True)

# ---------- URL model ----------
def path_home(L): return "" if L == "en" else "ar/"
def path_journal(L): return path_home(L) + "journal/"
def path_post(L, slug): return path_journal(L) + slug + "/"
def abs_url(p): return BASE + "/" + p
def rel(frm, to):
    """relative link between two directory paths ('' = site root)"""
    depth = frm.count("/")
    r = "../" * depth + to
    if PREVIEW: r += "index.html"
    return r or "./"
def asset(frm, a): return "../" * frm.count("/") + a

# ---------- split source ----------
style = re.search(r"<style>.*?</style>", SRC, re.S).group(0)
style = style.replace('html[lang="en"] [lang="ar"]:not(html), html[lang="ar"] [lang="en"]:not(html){display:none!important}', "")
body_src = SRC[SRC.index("</style>") + len("</style>"):]

def localise(soup, L, here, is_home):
    other = "ar" if L == "en" else "en"
    for el in list(soup.find_all(attrs={"lang": True})):
        if el.decomposed if hasattr(el, "decomposed") else False: continue
        cls = el.get("class") or []
        if "sub" in cls:
            if el["lang"] != L: el.decompose()
            else: el["lang"] = other; el["dir"] = "rtl" if other == "ar" else "ltr"
            continue
        if el["lang"] != L: el.decompose()
        else: del el["lang"]
    # links
    for a in soup.find_all(href=True):
        h = a["href"]
        if h == "@home": a["href"] = rel(here, path_home(L))
        elif h == "@journal": a["href"] = rel(here, path_journal(L))
        elif h.startswith("#") and not is_home and len(h) > 1: a["href"] = rel(here, path_home(L)) + h
        elif h.startswith("assets/"): a["href"] = asset(here, h)
    for t in soup.find_all(src=True):
        if t["src"].startswith("assets/"): t["src"] = asset(here, t["src"])
    # language switch -> real link to the same page in the other language
    lb = soup.find(id="langBtn")
    if lb:
        a = soup.new_tag("a", attrs={"class": "lang", "id": "langBtn", "hreflang": other, "lang": other})
        a["href"] = "__OTHER__"
        a.string = "عربي" if L == "en" else "English"
        lb.replace_with(a)
    # draft bar off when public
    if PUBLIC:
        db = soup.find(id="draftbar")
        if db: db.decompose()
    # phone removed: all enquiries to EMAIL
    ph = soup.find(id="cPhone")
    if ph:
        line = ph.find_parent(class_="c-line")
        if line: line.decompose()
    # lazy images below the fold
    for img in soup.find_all("img"):
        if img.find_parent(class_="hero-photo") or img.find_parent("header"): img["fetchpriority"] = "high" if img.find_parent(class_="hero-photo") else img.get("fetchpriority","auto")
        else: img["loading"] = "lazy"; img["decoding"] = "async"
    return soup

def config_script():
    return ("<script>\nwindow.MQR = { showDraftBar: %s, formEndpoint: \"\", email: \"%s\", phone: \"\" };\n</script>"
            % ("false" if PUBLIC else "true", EMAIL))

def head(L, here, title, desc, canonical_path, alt_paths, og_img, jsonld, preload=None):
    pre = "../" * here.count("/")
    alts = "".join(f'<link rel="alternate" hreflang="{k}" href="{abs_url(v)}">\n' for k, v in alt_paths.items())
    alts += f'<link rel="alternate" hreflang="x-default" href="{abs_url(alt_paths["en"])}">\n'
    robots = "index, follow, max-image-preview:large" if PUBLIC else "noindex, nofollow"
    pl = f'<link rel="preload" as="image" href="{pre}{preload}" fetchpriority="high">\n' if preload else ""
    return f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="claude:viewport-fit-sides" content="cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{abs_url(canonical_path)}">
{alts}<meta property="og:type" content="{'article' if '/journal/' in '/'+canonical_path and canonical_path.rstrip('/').split('/')[-1] != 'journal' else 'website'}">
<meta property="og:site_name" content="MQR · مقر">
<meta property="og:locale" content="{'en_US' if L=='en' else 'ar_SA'}">
<meta property="og:locale:alternate" content="{'ar_SA' if L=='en' else 'en_US'}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{abs_url(canonical_path)}">
<meta property="og:image" content="{BASE}/{og_img}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{BASE}/{og_img}">
<meta name="theme-color" content="#F4F3F7">
<meta name="format-detection" content="telephone=no">
<link rel="icon" type="image/svg+xml" href="{pre}assets/app-icons/MQR_app-icon_light.svg">
<link rel="icon" type="image/png" sizes="32x32" href="{pre}assets/app-icons/MQR_app-icon_light_32.png">
<link rel="apple-touch-icon" href="{pre}assets/app-icons/MQR_app-icon_dark_180.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Sora:wght@400;600;700&family=IBM+Plex+Sans+Arabic:wght@500;600&family=JetBrains+Mono:wght@500&display=swap">
{pl}<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>
{style.replace('url("assets/', 'url("' + pre + 'assets/')}"""

def business_ld(L):
    return {
      "@context": "https://schema.org", "@type": "LocalBusiness", "@id": BASE + "/#mqr",
      "name": "MQR", "alternateName": "مقر",
      "description": T(L, "Invitation-only, 24/7 headquarters workspace at U Walk, Riyadh: private suites, deep-work pods, business address and member Salons.",
                          "مساحة عمل بالدعوة متاحة على مدار الساعة في يو ووك بالرياض: أجنحة خاصة وأركان للعمل المركّز وعنوان أعمال وصالونات للأعضاء."),
      "url": abs_url(path_home(L)), "email": EMAIL,
      "image": BASE + "/assets/photos/reception-web.jpg",
      "logo": BASE + "/assets/app-icons/MQR_app-icon_dark_512.png",
      "address": {"@type": "PostalAddress", "streetAddress": "4415 Prince Turki Ibn Abdulaziz Al Awwal Rd, U Walk, First Floor",
                  "addressLocality": "Riyadh", "addressRegion": "Riyadh", "postalCode": "12373", "addressCountry": "SA"},
      "geo": {"@type": "GeoCoordinates", "latitude": 24.73908, "longitude": 46.62882},
      "hasMap": "https://maps.app.goo.gl/rQq1nY4F5p3uZDFw6",
      "parentOrganization": {"@type": "Organization", "name": "Faydh Business Incubators & Accelerators Co."},
      "sameAs": ["https://www.instagram.com/mqr.one/", "https://x.com/MQRONE1", "https://www.snapchat.com/add/mqr.one",
                 "https://www.tiktok.com/@mqr.one", "https://www.linkedin.com/company/mqr-one",
                 "https://www.youtube.com/@mqr_one", "https://www.facebook.com/mqr1one"],
      "inLanguage": ["en", "ar"]}

def page(L, here, head_html, body_html):
    d = "rtl" if L == "ar" else "ltr"
    return f'<!doctype html>\n<html lang="{L}" dir="{d}" data-static="1">\n<head>\n{head_html}\n</head>\n<body>\n{body_html}\n</body>\n</html>\n'

def write(path, text):
    full = os.path.join(OUT, path, "index.html") if not path.endswith(".html") else os.path.join(OUT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, "w", encoding="utf-8").write(text)

def post_card(p, L, here, big=False):
    c = p[L]; href = rel(here, path_post(L, p["slug"])); img = asset(here, "assets/photos/" + p["img"])
    meta = f'<div class="post-meta"><span class="cat">{esc(p["cat"][L])}</span><time datetime="{p["date"]}">{fdate(p["date"], L)}</time><span>{mins(p["mins"], L)}</span></div>'
    arrow = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>'
    if big:
        return (f'<a class="j-feature" href="{href}" data-cat="{esc(p["cat"]["en"])}"><div class="ph"><img src="{img}" alt="{esc(c["cap"])}" width="2000" height="1428" loading="lazy" decoding="async"></div>'
                f'<div class="pb">{meta}<h2>{esc(c["title"])}</h2><p>{esc(c["desc"])}</p><span class="more">{T(L,"Read article","اقرأ المقال")} {arrow}</span></div></a>')
    return (f'<a class="post-card" href="{href}" data-cat="{esc(p["cat"]["en"])}"><div class="ph"><img src="{img}" alt="{esc(c["cap"])}" width="2000" height="1428" loading="lazy" decoding="async"></div>'
            f'<div class="pb">{meta}<h3>{esc(c["title"])}</h3><p>{esc(c["desc"])}</p><span class="more">{T(L,"Read article","اقرأ المقال")} {arrow}</span></div></a>')

SMALL_JS = """<script>
(function(){
  var root=document.documentElement, L=function(en,ar){return root.lang==='ar'?ar:en;};
  var toast=document.getElementById('toast'), tt=document.getElementById('toastText'), tmr;
  function say(en,ar){ if(!toast) return; tt.textContent=L(en,ar); toast.classList.add('show'); clearTimeout(tmr); tmr=setTimeout(function(){toast.classList.remove('show');},2200); }
  var c=document.getElementById('aCopy');
  if(c) c.addEventListener('click',function(){ var u=location.href; try{ navigator.clipboard.writeText(u).then(function(){say('Link copied','تم نسخ الرابط');},function(){say(u,u);}); }catch(e){ say(u,u); } });
  var cats=document.querySelectorAll('#jCats button');
  cats.forEach(function(b){ b.addEventListener('click',function(){
    cats.forEach(function(x){x.setAttribute('aria-pressed','false');}); b.setAttribute('aria-pressed','true');
    var k=b.dataset.cat; document.querySelectorAll('[data-cat]').forEach(function(el){ if(el.tagName==='BUTTON') return; el.hidden = !!k && el.dataset.cat!==k; });
  }); });
})();
</script>"""

def chrome(L, here, is_home, main_html=None):
    """returns body html: header/main/footer localised"""
    soup = BeautifulSoup(body_src, "html.parser")
    if not is_home:
        m = soup.find("main", id="top")
        new = BeautifulSoup(main_html, "html.parser")
        m.replace_with(new)
        # replace the big page script with the small one
        for s in soup.find_all("script"):
            if (s.string or "").lstrip().startswith("window.MQR"): continue
            s.decompose()
    else:
        tg = soup.find(id="teaserGrid")
        tg.clear()
        tg.append(BeautifulSoup("".join(post_card(p, L, here) for p in POSTS[:3]), "html.parser"))
    for s in soup.find_all("script"):
        if (s.string or "").lstrip().startswith("window.MQR"): s.replace_with(BeautifulSoup(config_script(), "html.parser"))
    localise(soup, L, here, is_home)
    out = str(soup)
    if here.count("/"):  # JS-built image paths (tenant logos, room panel) need the page depth too
        out = out.replace("'assets/", "'" + "../" * here.count("/") + "assets/")
    if not is_home: out += SMALL_JS
    return out

def build():
    if os.path.exists(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)
    urls = []
    for L in ("en", "ar"):
        other = "ar" if L == "en" else "en"
        # HOME
        here = path_home(L)
        title = T(L, "MQR · مقر | Private Offices & Invitation-only Workspace at U Walk, Riyadh",
                     "مقر · MQR | مكاتب خاصة ومساحة عمل بالدعوة في يو ووك، الرياض")
        desc = T(L, "MQR is an invitation-only, 24/7 headquarters at U Walk, Riyadh: private suites, deep-work pods, a business address and member Salons. Join the Founding 100.",
                    "مقر مساحة عمل بالدعوة متاحة على مدار الساعة في يو ووك بالرياض: أجنحة خاصة وأركان للعمل المركّز وعنوان أعمال وصالونات للأعضاء. انضم إلى المؤسسين المئة.")
        ld = [business_ld(L), {"@context":"https://schema.org","@type":"WebSite","name":"MQR · مقر","url":abs_url(here),"inLanguage":L}]
        h = head(L, here, title, desc, here, {"en": path_home("en"), "ar": path_home("ar")}, "assets/photos/reception-web.jpg", ld, preload="assets/photos/reception-web.jpg")
        b = chrome(L, here, True).replace("__OTHER__", rel(here, path_home(other)))
        write(here, page(L, here, h, b)); urls.append(("home", here))

        # JOURNAL INDEX
        here = path_journal(L)
        cats = []
        for p in POSTS:
            if p["cat"]["en"] not in [c["en"] for c in cats]: cats.append(p["cat"])
        chips = f'<button type="button" aria-pressed="true" data-cat="">{T(L,"All","الكل")}</button>' + "".join(
            f'<button type="button" aria-pressed="false" data-cat="{esc(c["en"])}">{esc(c[L])}</button>' for c in cats)
        main = f"""<main id="journal">
<section class="j-hero"><div class="wrap">
<ol class="breadcrumb" aria-label="Breadcrumb"><li><a href="{rel(here, path_home(L))}">MQR</a></li><li aria-current="page">{T(L,"Journal","المجلة")}</li></ol>
<p class="kicker" style="margin-top:var(--s3)"><span class="node" aria-hidden="true"></span>{T(L,"The Journal","المجلة")}</p>
<h1>{T(L,"Notes from the headquarters.","ملاحظات من المقر.")}</h1>
<p class="lede">{T(L,"How MQR is being built, how membership works, and what we are learning about work in Riyadh.","كيف يُبنى مقر، وكيف تعمل العضوية، وما نتعلمه عن العمل في الرياض.")}</p>
<div class="j-tools" id="jCats" role="group" aria-label="{T(L,'Filter articles','تصفية المقالات')}">{chips}</div>
</div></section>
<section class="j-body"><div class="wrap">{post_card(POSTS[0], L, here, big=True)}<div class="j-grid">{''.join(post_card(p, L, here) for p in POSTS[1:])}</div></div></section>
</main>"""
        title = T(L, "Journal | MQR · مقر, U Walk Riyadh", "المجلة | مقر · MQR، يو ووك الرياض")
        desc = T(L, "Notes from the headquarters: how MQR at U Walk Riyadh is being built, how the Founding 100 membership works, and design for focused work.",
                    "ملاحظات من المقر: كيف يُبنى مقر في يو ووك الرياض، وكيف تعمل عضوية المؤسسين المئة، والتصميم للعمل المركّز.")
        ld = [{"@context":"https://schema.org","@type":"Blog","name":title,"url":abs_url(here),"inLanguage":L,
               "publisher":{"@id":BASE+"/#mqr"},
               "blogPost":[{"@type":"BlogPosting","headline":p[L]["title"],"url":abs_url(path_post(L,p["slug"])),"datePublished":p["date"]} for p in POSTS]},
              {"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[
                {"@type":"ListItem","position":1,"name":"MQR","item":abs_url(path_home(L))},
                {"@type":"ListItem","position":2,"name":T(L,"Journal","المجلة"),"item":abs_url(here)}]}]
        h = head(L, here, title, desc, here, {"en": path_journal("en"), "ar": path_journal("ar")}, "assets/photos/" + POSTS[0]["img"], ld)
        b = chrome(L, here, False, main).replace("__OTHER__", rel(here, path_journal(other)))
        write(here, page(L, here, h, b)); urls.append(("journal", here))

        # ARTICLES
        for i, p in enumerate(POSTS):
            here = path_post(L, p["slug"]); c = p[L]
            def blk(t, v):
                if t == "p": return f"<p>{esc(v)}</p>"
                if t == "h": return f"<h2>{esc(v)}</h2>"
                if t == "q": return f"<blockquote>{esc(v)}</blockquote>"
                if t == "ul": return "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in v) + "</ul>"
            body = "".join(blk(t, v) for t, v in c["body"])
            nxt = [POSTS[(i + k) % len(POSTS)] for k in (1, 2)]
            pad = 'style="padding-inline:max(16px, env(safe-area-inset-left,0px)) max(16px, env(safe-area-inset-right,0px))"'
            main = f"""<main id="journal">
<article class="article">
<header class="a-head" {pad}>
<ol class="breadcrumb" aria-label="Breadcrumb"><li><a href="{rel(here, path_home(L))}">MQR</a></li><li><a href="{rel(here, path_journal(L))}">{T(L,"Journal","المجلة")}</a></li><li aria-current="page">{esc(p["cat"][L])}</li></ol>
<div class="post-meta"><span class="cat">{esc(p["cat"][L])}</span><time datetime="{p["date"]}">{fdate(p["date"], L)}</time><span>{mins(p["mins"], L)}</span></div>
<h1>{esc(c["title"])}</h1>
<p class="lede">{esc(c["desc"])}</p>
</header>
<figure class="a-cover" style="margin-block:0"><div class="img"><img src="{asset(here, 'assets/photos/' + p['img'])}" alt="{esc(c['cap'])}" width="2000" height="1428" fetchpriority="high"></div><figcaption class="cap">{esc(c["cap"])}</figcaption></figure>
<div class="prose" style="padding-top:var(--s6); padding-inline:max(16px, env(safe-area-inset-left,0px)) max(16px, env(safe-area-inset-right,0px))">{body}</div>
<footer class="a-foot" {pad}>
<div class="share-row">{T(L,"Share this article","شارك المقال")}<button class="copy" type="button" id="aCopy" style="color:var(--ink); border-color:var(--linen-line)">{T(L,"Copy link","نسخ الرابط")}</button></div>
<div class="a-cta"><div><h3>{T(L,"Make MQR your headquarters.","اجعل مقر مقرك.")}</h3><p class="muted">{T(L,"The Founding 100 is forming now.","المؤسسون المئة قيد التشكيل.")}</p></div>
<a class="btn btn-primary" href="{rel(here, path_home(L))}#founding">{T(L,"Request an invitation","اطلب دعوة")}</a></div>
<div><p class="kicker" style="margin-bottom:var(--s2)">{T(L,"Keep reading","تابع القراءة")}</p><div class="a-next">{''.join(post_card(q, L, here) for q in nxt)}</div></div>
</footer>
</article>
</main>"""
            title = f'{c["title"]} | MQR · مقر'
            ld = [{"@context":"https://schema.org","@type":"BlogPosting","headline":c["title"],"description":c["desc"],
                   "image":BASE + "/assets/photos/" + p["img"],"datePublished":p["date"],"dateModified":p["date"],"inLanguage":L,
                   "mainEntityOfPage":abs_url(here),"author":{"@type":"Organization","name":"MQR"},
                   "publisher":{"@type":"Organization","name":"MQR","logo":{"@type":"ImageObject","url":BASE+"/assets/app-icons/MQR_app-icon_dark_512.png"}}},
                  {"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[
                    {"@type":"ListItem","position":1,"name":"MQR","item":abs_url(path_home(L))},
                    {"@type":"ListItem","position":2,"name":T(L,"Journal","المجلة"),"item":abs_url(path_journal(L))},
                    {"@type":"ListItem","position":3,"name":c["title"],"item":abs_url(here)}]}]
            h = head(L, here, title, c["desc"], here, {"en": path_post("en", p["slug"]), "ar": path_post("ar", p["slug"])}, "assets/photos/" + p["img"], ld)
            b = chrome(L, here, False, main).replace("__OTHER__", rel(here, path_post(other, p["slug"])))
            write(here, page(L, here, h, b)); urls.append(("post", here))

    # assets
    for d in ("logo", "app-icons", "pattern", "tenants", "fonts"):
        shutil.copytree(os.path.join(ROOT, "assets", d), os.path.join(OUT, "assets", d))
    os.makedirs(os.path.join(OUT, "assets", "photos"))
    for f in os.listdir(os.path.join(ROOT, "assets", "photos")):
        if f.endswith("-web.jpg"): shutil.copy(os.path.join(ROOT, "assets", "photos", f), os.path.join(OUT, "assets", "photos", f))

    # SEO + hosting files
    pairs = {}
    for kind, pth in urls:
        key = pth[3:] if pth.startswith("ar/") else pth
        pairs.setdefault(key, {})["ar" if pth.startswith("ar/") else "en"] = pth
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for key, v in pairs.items():
        for L in ("en", "ar"):
            sm.append(f'  <url><loc>{abs_url(v[L])}</loc><lastmod>2026-11-28</lastmod>'
                      f'<xhtml:link rel="alternate" hreflang="en" href="{abs_url(v["en"])}"/>'
                      f'<xhtml:link rel="alternate" hreflang="ar" href="{abs_url(v["ar"])}"/>'
                      f'<xhtml:link rel="alternate" hreflang="x-default" href="{abs_url(v["en"])}"/></url>')
    sm.append("</urlset>")
    open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8").write("\n".join(sm) + "\n")
    robots = ("User-agent: *\nAllow: /\n\nSitemap: " + BASE + "/sitemap.xml\n") if PUBLIC else "User-agent: *\nDisallow: /\n"
    open(os.path.join(OUT, "robots.txt"), "w").write(robots)
    if not PREVIEW:
        open(os.path.join(OUT, "CNAME"), "w").write("mqr.one\n")
        open(os.path.join(OUT, ".nojekyll"), "w").write("")
        nf = open(os.path.join(OUT, "index.html"), encoding="utf-8").read()
        nf = re.sub(r'(href|src)="(assets/|ar/|journal/)', r'\1="/\2', nf).replace('url("assets/', 'url("/assets/')
        nf = nf.replace('<meta name="robots" content="index, follow, max-image-preview:large">', '<meta name="robots" content="noindex">')
        open(os.path.join(OUT, "404.html"), "w", encoding="utf-8").write(nf)
    print("built", len(urls), "pages ->", OUT)

if __name__ == "__main__":
    build()
