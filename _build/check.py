import re,html,build as b   # re-runs the build
def words(s): return re.findall(r'[a-z0-9]{3,}',html.unescape(re.sub(r'<(style|script|nav|select|button)\b[\s\S]*?</\1>|<[^>]+>',' ',s)).lower())
bad=[];empty=[]
for x in b.PAGES+b.POSTS:
    f=b.ROOT/b.KNOWN[b.path_of(x['link'])]/'index.html'; out=f.read_text()
    have=set(words(out)); src=words(re.sub(r'\[/?[a-z_]+[^\]]*\]','',x['content']))
    miss=[w for w in src if w not in have]
    if src and len(miss)/len(src)>.02: bad.append((x['link'],len(miss),len(src),miss[:12]))
    main=out.split('<main id="main">')[1].split('</main>')[0]
    art=re.search(r'<article[^>]*>([\s\S]*?)</article>',main)
    if art and not art[1].strip(): empty.append(x['link'])
print('content gaps',len(bad)); [print(i) for i in bad[:15]]
print('empty articles',empty[:20])
broken=set()
for f in b.ROOT.rglob('index.html'):
    for h in re.findall(r'(?:href)="([^"#:]+\.html)',f.read_text()):
        if not (f.parent/h).exists(): broken.add((str(f.parent.name),h))
print('broken local links',len(broken),list(broken)[:5])
