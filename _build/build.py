#!/usr/bin/env python3
"""Rebuild the static site from data/content.json:  python3 _build/build.py"""
import json, re, html, os, pathlib
from html.parser import HTMLParser
from urllib.parse import unquote

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = json.load(open(ROOT / '_build/data/content.json'))
LIVE = 'https://thechurchillcenter.com'
UP = LIVE + '/wp-content/uploads/'
LOGO = UP + '2024/11/cropped-Logo-Thechurchill.png'
DOC = 'https://thechurchillcenter.com/wp-content/uploads/2023/01/Dr-Dana-Chruchill.jpg'

def path_of(url):
    return unquote(url.split('thechurchillcenter.com', 1)[-1]).strip('/')
def slugpath(p):  # non-ascii slugs -> safe ascii folder names
    return re.sub(r'[^a-z0-9/_-]+', '-', p.lower()).strip('-')

PAGES, POSTS, CATS = D['pages'], D['posts'], D['cats']
KNOWN = {path_of(x['link']): slugpath(path_of(x['link'])) for x in PAGES + POSTS}
KNOWN['ourdoctors'] = 'ourdoctors'
for c in CATS: KNOWN['category/' + c['slug']] = 'category/' + c['slug']

def rel(target, here):
    r = os.path.relpath(target or '.', here or '.')
    return ('' if r == '.' else r + '/') + 'index.html'

def link(href, here):
    href = href.replace('the-churchill-center.websitepro.hosting', 'thechurchillcenter.com')  # old host is down
    if re.match(r'(https?:)?//(www\.)?thechurchillcenter\.com(?!\.)|/(?!/)', href):
        u, _, frag = href.partition('#')
        p = path_of(u) if 'thechurchillcenter.com' in u else u.strip('/')
        if '?' not in p and p in KNOWN:
            return rel(KNOWN[p], here) + ('#' + frag if frag else '')
        if href.startswith('/'): return LIVE + href
    if href.startswith('#elementor-action'): return rel('appointments', here)
    return href

def yt(v): return f'<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/{v}" title="Video" loading="lazy" allowfullscreen></iframe></div>'
YT = re.compile(r'(?:youtu\.be/|youtube(?:-nocookie)?\.com/(?:watch\?v=|embed/|shorts/|live/))([\w-]{11})')

KEEP = set('h1 h2 h3 h4 h5 h6 p ul ol li a strong b em i u br blockquote figure figcaption table thead tbody tr td th hr sup sub'.split())
VOID = {'br','hr','img','input','source','meta','link','area','wbr','embed','col'}
SKIP = {'script','style','noscript','svg','button','select','nav'}

class Clean(HTMLParser):
    def __init__(s, here):
        super().__init__(convert_charrefs=True); s.here=here; s.o=[]; s.stack=[]; s.skip=0
    def handle_starttag(s, t, a):
        a = {k: (v or '') for k, v in a}; cls = a.get('class','').split()
        close = ''; drop = False
        if t in SKIP or 'elementor-widget-breadcrumbs' in cls or 'elementor-post' in cls or 'elementor-screen-only' in cls or (t == 'form' and s.here in ('contact-us','newsletter')):
            drop = True
        if 'data-settings' in a:
            for v in dict.fromkeys(YT.findall(a['data-settings'].replace('\\/','/'))):
                if not s.skip: s.o.append(yt(v))
        if t == 'form' and not s.skip and s.here in ('contact-us','newsletter'): s.o.append('<!--form-->')
        if not s.skip and not drop:
            if t == 'img':
                src = (a.get('src') or a.get('data-src','')).replace('the-churchill-center.websitepro.hosting', 'thechurchillcenter.com')
                if src.startswith('http') or src.startswith('/'):
                    s.o.append(f'<img src="{html.escape(LIVE+src if src.startswith("/") else src)}" alt="{html.escape(a.get("alt",""))}" loading="lazy">')
            elif t == 'iframe':
                src = a.get('src') or a.get('data-src',''); m = YT.search(src)
                if m: s.o.append(yt(m[1]))
                elif src: s.o.append(f'<div class="embed"><iframe src="{html.escape(src)}" title="{html.escape(a.get("title") or "Embedded content")}" loading="lazy"></iframe></div>')
            elif t == 'a' and 'elementor-accordion-title' in cls or 'elementor-tab-title' in cls:
                s.o.append('<h3>'); close='</h3>'
            elif t == 'a':
                h = a.get('href','')
                if h and h != '#':
                    btn = ' class="btn"' if 'elementor-button' in cls else ''
                    s.o.append(f'<a href="{html.escape(link(h, s.here))}"{btn}>'); close='</a>'
            elif t in KEEP:
                i = f' id="{html.escape(a["id"])}"' if a.get('id') in ('dana','thong') else ''
                tag = 'h2' if t == 'h1' else t
                s.o.append(f'<{tag}{i}>'); close = '' if t in VOID else f'</{tag}>'
            elif a.get('id') in ('dana','thong'):
                s.o.append(f'<span class="anchor" id="{a["id"]}"></span>')
        if t not in VOID:
            s.stack.append((t, close, drop)); s.skip += drop
    def handle_endtag(s, t):
        if t in VOID or not any(x[0]==t for x in s.stack): return
        while s.stack:
            tag, close, drop = s.stack.pop()
            s.skip -= drop
            if close and not s.skip: s.o.append(close)
            if tag == t: break
    def handle_data(s, d):
        if not s.skip: s.o.append(html.escape(d, quote=False))

def clean(raw, here):
    c = Clean(here); c.feed(raw); c.close()
    while c.stack: c.handle_endtag(c.stack[-1][0])
    out = ''.join(c.o)
    out = re.sub(r'\[/?[a-z_]+(?: [^\]]*)?\]', '', out)  # leftover WP shortcodes
    out = re.sub(r'(?m)^\s*(https?://(?:www\.)?youtu\S+)\s*$', lambda m: yt(YT.search(m[1])[1]) if YT.search(m[1]) else m[0], out)
    for _ in range(3):
        out = re.sub(r'<(p|h[2-6]|li|ul|ol|strong|b|em|i|u|a|figure|blockquote)(?: [^>]*)?>(?:\s|&nbsp;|\xa0|<br>)*</\1>', '', out)
    # the theme's slider flattens into a run of "heading + one link"; the menu and photo tiles cover it
    out = re.sub(r'(?:<a [^>]*>[^<]*</a>\s*)?(?:<h([23])>(?:[^<]|<br>)*</h\1>\s*<a [^>]*>[^<]*</a>\s*){3,}(?:<h[23]>(?:[^<]|<br>)*</h[23]>\s*$)?', '', out)
    return re.sub(r'\n\s*\n+', '\n', out).strip()

def text(h): return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', h)).split())
def excerpt(h, n=150):
    t = text(h); return html.escape(t if len(t)<=n else t[:n].rsplit(' ',1)[0]+'…')

NAV = [('Home',''), ('About',[('Welcome','welcome'),('Our Doctors','ourdoctors'),('Dr. Dana Churchill, NMD','ourdoctors#dana'),('Dr. Julietta Thong, DAIM','ourdoctors#thong'),('FAQs','faq')]),
 ('Treatments',[('All Treatments','treatments'),('Prevention Why?','treatments/prevention-why'),('Diagnostic Testing','treatments/diagnostic-testing'),('Detoxification','treatments/detoxification'),('IV Therapy and Injections','treatments/iv-therapy-and-injections'),('Mobile IV Therapy','treatments/mobile-ivs-therapy'),('Women’s Health','treatments/women-health'),('Men’s Health','treatments/mens-health'),('Hypothyroidism Treatment','treatments/hypothyroidism'),('Naturopathic Medicine','naturopathic-medicine-2'),('Vibrational Acoustic Sound Therapy','vibrational-individualized-body-enhancement-system-v-i-b-e-s'),('LumaGenix LED Light Therapy','lumagenix-led-light-therapy'),('Migraine & Cluster Headache','the-drug-free-solution-for-migraine-and-cluster-headache'),('AcuRoma™ Wellness & Lymphatic','acuroma-wellness-lymphatic-therapy')]),
 ('Beauty',[('Rejuvenation for Women','rejuvenation-treatment-for-women-beauty-therapy'),('Rejuvenation for Men','rejuvenation-for-men-beauty-therapy'),('Anti Aging Cream','anti-aging-cream')]),
 ('Library',[('Dr Dana Show','dr-dana-show'),('Show episodes','category/dr-dana-show'),('Doctor’s Blog','category/blog'),('Articles & Press','category/articles'),('Media','category/meda'),('Video Library','category/videos'),('Reviews','category/reviews'),('News','category/news')]),
 ('Contact','contact-us')]
SHOP = 'https://thechurchillcenter.store/product-category/organic-health/'

def nl(t, here):
    p, _, f = t.partition('#'); return rel(p, here) + ('#'+f if f else '')

def shell(here, title, body, desc=''):
    items=[]
    for name, v in NAV:
        if isinstance(v,str):
            cur=' aria-current="page"' if v==here else ''
            items.append(f'<li><a href="{nl(v,here)}"{cur}>{name}</a></li>')
        else:
            sub=''.join(f'<li><a href="{nl(t,here)}">{html.escape(n)}</a></li>' for n,t in v)
            items.append(f'<li><details{" open" if any(t.split("#")[0]==here for _,t in v) else ""} name="nav"><summary>{name}</summary><ul>{sub}</ul></details></li>')
    css = os.path.relpath('style.css', here or '.')
    foot = lambda l: ''.join(f'<a href="{nl(t,here) if not t.startswith("http") else t}">{n}</a>' for n,t in l)
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">
<title>{html.escape(html.unescape(title))} | The Churchill Center</title><meta name="description" content="{desc or 'Integrative and functional medicine in Arcadia, California with Dr. Dana Churchill, NMD.'}">
<link rel="icon" href="{LOGO}">
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,700&family=DM+Sans:opsz,wght@9..40,400;9..40,500;9..40,700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{css}?v=2"></head><body>
<a class="skip" href="#main">Skip to content</a>
<header><a class="brand" href="{rel('',here)}"><img src="{LOGO}" alt=""><span>The Churchill<br>Center</span></a>
<input type="checkbox" id="mt" aria-label="Toggle menu"><label for="mt" class="burger">Menu</label>
<nav aria-label="Main"><ul>{''.join(items)}<li><a href="{SHOP}">Shop</a></li></ul>
<a class="btn" href="{rel('appointments',here)}">Book a consult</a>
<p class="side">Arcadia<br><a href="tel:6268429123">(626) 842-9123</a><br><span lang="zh">中文熱線</span><br><a href="tel:3104299307">(310) 429-9307</a><br><a href="https://wa.me/13103516474">WhatsApp</a></p></nav></header>
<div class="shell">
<main id="main">
{body}
</main>
<section class="cta-band"><div><h2>Start with a free 15-minute online consultation.</h2><p>Consultations are held by Zoom.</p></div><a class="btn light" href="{rel('appointments',here)}">Make an appointment</a></section>
<footer><div class="cols">
<div><h4>Office</h4><p>Churchill Center – Arcadia<br>289 W. Huntington Blvd, Ste 307<br>Arcadia, CA 91007</p><p>O: <a href="tel:6268429123">(626) 842-9123</a><br>F: (626) 842-9124</p></div>
<div><h4>Chat with Dr. Dana Churchill</h4><p>Thursdays 6:00–7:00 PM PST<br>Saturdays 10:00–11:00 AM PST</p><h4>Newsletter</h4><p>Stay updated with the latest news, tips, and exclusive offers. <a href="{rel('newsletter',here)}">Subscribe</a></p></div>
<div><h4>Library</h4>{foot([('Dr Dana Show','category/dr-dana-show'),('Doctor’s Blog','category/blog'),('Media','category/meda'),('Articles','category/articles'),('Video Library','category/videos'),('Reviews','category/reviews')])}</div>
<div><h4>More</h4>{foot([('Privacy','privacy-policy'),('Terms','terms-conditions'),('FAQs','faq'),('Site map','site-map'),('Wellness Library','https://wellnesslibrary.us/'),('My Account','https://thechurchillcenter.store/my-account/'),('Facebook','https://www.facebook.com/pg/The-Churchill-Center-Functional-Medicine-109382003913838/'),('Instagram','https://instagram.com/thechurchillcenter'),('YouTube','https://www.youtube.com/channel/UCDyZLpvVo5U7Jgb7illzdbA'),('Yelp','https://www.yelp.com/biz/the-churchill-center-arcadia-2'),('Gan Jing World','https://www.ganjingworld.com/channel/1eiqjdnq7go467iZvnZx0Yf4q1mg0c'),('HealthProfs profile','https://www.healthprofs.com/us/naturopaths/dana-churchill-arcadia-ca/500409')])}</div>
</div><p class="legal">© Copyright 2025 The Churchill Center. All Rights Reserved by Vector International Pictures &amp; Zrills Digital.</p></footer></div>

</body></html>'''

def write(here, doc):
    p = ROOT / here / 'index.html'; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(doc)

def hero(title, kicker='The Churchill Center'):
    return f'<div class="page-hero"><p class="kicker">{kicker}</p><h1>{title}</h1></div>'

def cards(items, here):
    o=[]
    for x in items:
        k=KNOWN[path_of(x['link'])]
        v = x['yt'] or YT.findall(x['content'])
        img = x['img'] or (f'https://i.ytimg.com/vi/{v[0]}/hqdefault.jpg' if v else '')
        pic = f'<img src="{img}" alt="" loading="lazy">' if img else '<span class="ph">DC</span>'
        o.append(f'<a class="card" href="{rel(k,here)}">{pic}<div><time datetime="{x["date"]}">{x["date"]}</time><h3>{x["title"]}</h3></div></a>')
    return f'<div class="cards">{"".join(o)}</div>'

POSTS.sort(key=lambda x:x['date'], reverse=True)
CAT = {c['id']:c for c in CATS}
def in_cat(slug): return [p for p in POSTS if any(CAT[i]['slug']==slug for i in p['cats'] if i in CAT)]

def form(kind):
    f = (['Name','Last Name','Email','Telephone'] if kind=='contact' else ['Email'])
    fields=''.join(f'<label>{n}<input type="{"email" if n=="Email" else "tel" if n=="Telephone" else "text"}"></label>' for n in f)
    if kind=='contact': fields+='<label class="wide">Health Concern or Goal<textarea rows="4"></textarea></label>'
    return f'<form class="form" onsubmit="return false">{fields}<button class="btn" disabled>{"Send Message" if kind=="contact" else "Subscribe"}</button><p class="wide note">Preview only: this form is not connected yet. Please call (626) 842-9123.</p></form>'

TREAT = [t for t in NAV[2][1][1:]]
PHOTO = {'treatments/prevention-why': 'https://thechurchillcenter.com/wp-content/uploads/2021/03/Smiling-healthy-woman.jpg', 'treatments/diagnostic-testing': 'https://thechurchillcenter.com/wp-content/uploads/2021/04/Diagnostic-Testing-1-1.jpg', 'treatments/detoxification': 'https://thechurchillcenter.com/wp-content/uploads/2021/04/Detoxification-11.jpg', 'treatments/iv-therapy-and-injections': 'https://thechurchillcenter.com/wp-content/uploads/2021/04/iv.jpg', 'treatments/mobile-ivs-therapy': 'https://thechurchillcenter.com/wp-content/uploads/2021/09/Mobile-services-home-IV-therapy-2.jpg', 'treatments/women-health': 'https://thechurchillcenter.com/wp-content/uploads/2021/04/Womens-Health-1.jpg', 'treatments/mens-health': 'https://thechurchillcenter.com/wp-content/uploads/2021/04/Untitled-design-40-1.jpg', 'treatments/hypothyroidism': 'https://thechurchillcenter.com/wp-content/uploads/2024/12/Medication-for-hypothyroidism-Fullerton.png', 'naturopathic-medicine-2': 'https://thechurchillcenter.com/wp-content/uploads/2021/03/alternative-herbal-medicine-scaled.jpg', 'vibrational-individualized-body-enhancement-system-v-i-b-e-s': 'https://thechurchillcenter.com/wp-content/uploads/2025/04/Wellness-Treatments.jpg', 'lumagenix-led-light-therapy': 'https://thechurchillcenter.com/wp-content/uploads/2024/10/lumagenix.jpg', 'the-drug-free-solution-for-migraine-and-cluster-headache': 'https://thechurchillcenter.com/wp-content/uploads/2025/03/Best-Medication-for-hypothyroidism.jpg', 'acuroma-wellness-lymphatic-therapy': 'https://thechurchillcenter.com/wp-content/uploads/2025/03/Wellness-Treatments.jpg'}

def chunks_ok(c):  # only collapse markup whose tags balance
    return all(len(re.findall(rf'<{t}[ >]', c)) == c.count(f'</{t}>') for t in ('p','ul','ol','li','a','blockquote','table','figure','div','h2','h3','strong'))

def more(label, inner):
    return f'<details class="more"><summary>{label}</summary><div>{inner}</div></details>' if inner.strip() else ''

PIC = re.compile(r'<div class="(?:video|embed)">.*?</div>|<img [^>]+>', re.S)

def shorten(body):
    # Nothing is removed: pictures stay visible, extra text folds under its heading.
    if len(text(body).split()) < 180: return body
    out = []
    for i, sec in enumerate(re.split(r'(?=<h[23][ >])', body)):
        if not chunks_ok(sec): out.append(sec); continue
        m = re.match(r'(<h([23])[^>]*>)(.*?)</h\2>', sec, re.S)
        rest = sec[m.end():] if m else sec
        pics = ''.join(PIC.findall(rest)); words = PIC.sub('', rest)
        if len(text(words).split()) < 45: out.append(sec); continue
        gallery = f'<div class="gallery">{pics}</div>' if pics else ''
        first = re.search(r'<p>.*?</p>', words, re.S)
        if not out and first and len(text(first[0]).split()) < 90:  # lead stays open
            out.append((m[0] if m else '') + first[0] + gallery + more('Read more', words.replace(first[0], '', 1)))
        elif m:
            anchor = re.search(r'id="([^"]+)"', m[1])
            ident = f' id="{anchor[1]}"' if anchor else ''
            out.append(f'<div{ident} class="sec">{gallery}{more(text(m[3]) and m[3], words)}</div>')
        else:
            out.append(gallery + more('Read more', words))
    return ''.join(out)

def tiles(here):
    return '<div class="tiles">'+''.join(f'<a href="{nl(t,here)}"><img src="{PHOTO[t]}" alt="" loading="lazy"><span>{html.escape(n)}</span></a>' for n,t in TREAT if t in PHOTO)+'</div>'

def bands(body):  # alternate a background band at every h2
    parts=[shorten(s) for s in re.split(r'(?=<h2[ >])', body) if s.strip()]
    return ''.join(f'<section class="band"><div class="prose">{s}</div></section>' for s in parts)

ARCHIVE = {'press':'articles','video':'videos'}
for x in PAGES:
    src = path_of(x['link']); here = KNOWN[src]; title = x['title']
    body = clean(x['content'], here)
    if '<!--form-->' in body:
        body = body.replace('<!--form-->', form('contact' if src=='contact-us' else 'news') if src in('contact-us','newsletter') else '')
    if src == '':
        out = f'''<section class="bento">
<div class="b intro"><p class="kicker">Center for Integrative &amp; Functional Medicine · Arcadia, CA</p><h1>Take back your health for life.</h1><p>Highest quality natural medicines, and care for the whole person: body, mind and spirit.</p></div>
<figure class="b photo"><img src="{DOC}" alt="Dr. Dana Churchill, NMD"><figcaption>Dr. Dana Churchill, NMD · Medical Director</figcaption></figure>
<a class="b act coral" href="{rel('appointments',here)}">Free 15-minute online consult <span>→</span></a>
<a class="b act lime" href="{rel('treatments',here)}">Explore treatments <span>→</span></a>
<a class="b act blue" href="tel:6268429123">Call (626) 842-9123 <span>→</span></a></section>
<section class="wrap"><p class="kicker">Treatments</p><h2>Where would you like to begin?</h2>{tiles(here)}</section>
{bands(body)}
<section class="wrap"><p class="kicker">Dr Dana Show</p><h2>Latest episodes</h2>{cards(in_cat("dr-dana-show")[:6],here)}</section>
<section class="wrap"><p class="kicker">Doctor’s blog</p><h2>Latest articles</h2>{cards(POSTS[:6],here)}</section>
<section class="wrap"><p class="kicker">Patient stories</p><h2>Recent reviews</h2>{cards(in_cat("reviews")[:3],here)}<p><a class="btn ghost" href="{rel("category/reviews",here)}">All reviews</a></p></section>'''
        write(here, shell(here,'Integrative & Functional Medicine in Arcadia',out)); continue
    extra=''
    body = shorten(body)
    if src=='treatments': extra=f'<section class="wrap">{tiles(here)}</section>'
    if src=='dr-dana-show': extra=f'<section class="wrap"><h2>Episodes</h2>{cards(in_cat("dr-dana-show"),here)}</section>'
    if src in ARCHIVE: extra=f'<section class="wrap">{cards(in_cat(ARCHIVE[src]),here)}</section>'
    if src=='site-map':
        li=lambda l:''.join(f'<li><a href="{rel(KNOWN[path_of(i["link"])],here)}">{i["title"]}</a></li>' for i in l)
        body=''; extra=f'<section class="wrap sitemap"><h2>Pages</h2><ul>{li(sorted(PAGES,key=lambda i:i["title"]))}</ul><h2>Posts</h2><ul>{li(POSTS)}</ul></section>'
    if not text(body) and '<img' not in body and not extra and 'iframe' not in body:
        body=f'<p>This page has no content on the current website yet.</p><p><a class="btn" href="{rel("contact-us",here)}">Contact us</a></p>'
    pic = f'<img class="lead-photo" src="{PHOTO[here]}" alt="">' if here in PHOTO else ''
    main = pic + (f'<article class="prose page">{body}</article>' if body else '')
    if src == 'treatments': main, extra = extra, main  # photos first
    write(here, shell(here, title, hero(title)+main+extra, excerpt(body,155)))

for x in POSTS:
    here = KNOWN[path_of(x['link'])]
    body = clean(x['content'], here)
    if x['yt']: body = ''.join(map(yt,x['yt'])) + body
    if not body and x['img']: body=f'<img src="{x["img"]}" alt="">'
    body = shorten(body)
    cats=' · '.join(f'<a href="{rel("category/"+CAT[i]["slug"],here)}">{CAT[i]["name"]}</a>' for i in x['cats'] if i in CAT)
    head=f'<div class="page-hero post"><p class="kicker">{cats}</p><h1>{x["title"]}</h1><time datetime="{x["date"]}">{x["date"]}</time></div>'
    write(here, shell(here, x['title'], head+(f'<img class="lead-photo" src="{x["img"]}" alt="">' if x['img'] and x['img'] not in body else '')+f'<article class="prose page">{body}</article>', excerpt(body,155)))

for c in CATS:
    here='category/'+c['slug']; items=in_cat(c['slug'])
    write(here, shell(here, c['name'], hero(c['name'],f'Library · {len(items)} posts')+f'<section class="wrap">{cards(items,here)}</section>'))
print(len(PAGES),'pages',len(POSTS),'posts',len(CATS),'categories')
