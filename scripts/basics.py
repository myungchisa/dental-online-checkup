#!/usr/bin/env python3
"""SEO·AEO·GEO 기본 체크리스트. 사용: python3 -I basics.py 홈페이지주소 [하위 페이지 주소...]  (읽기만)
결과는 마크다운 표. ✅ 갖춤 / ⚠️ 고칠 것 / ❌ 없음 / ❔ 확인 못함"""
import concurrent.futures as cf, gzip, html, json, re, sys, time, urllib.error, urllib.parse, urllib.request
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36'
def get(u, ua=UA):
    u = urllib.parse.quote(u, safe=":/?=&%#+,;@~!$'()*")
    start = u
    for n in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': ua, 'Accept-Language': 'ko'}), timeout=12) as r:
                b = r.read(6_000_000); code, final = r.status, r.geturl()
        except urllib.error.HTTPError as e: return e.code, u, ''
        except Exception: return 0, u, ''
        if b[:2] == b'\x1f\x8b':
            try: b = gzip.decompress(b)
            except OSError: pass
        m = re.search(rb'charset=["\']?([\w-]+)', b[:3000], re.I)
        try: t = b.decode(m[1].decode() if m else 'utf-8', 'replace')
        except LookupError: t = b.decode('utf-8', 'replace')
        if len(b) < 2000 and re.search(r'http-equiv=.?refresh', t, re.I): 
            nx = re.search(r'url=["\']?([^"\'>\s]+)', t, re.I); nx = nx and [0, urllib.parse.urljoin(u, html.unescape(nx[1]))]; h = lambda s: urllib.parse.urlsplit(s).hostname
            if nx and h(nx[1]) == h(start): u = nx[1]   # 통신망·보안 대기 화면 — 같은 사이트 안내만 따라간다
            time.sleep(2); continue
        return code, final, t
    return -1, u, ''
if len(sys.argv) < 2: print(__doc__); sys.exit(2)
host = re.sub(r'^https?://', '', sys.argv[1]).split('/')[0]; bare = re.sub(r'^www\.', '', host)
code, final, home = get('https://' + host + '/')
if not home: code, final, home = get('http://' + host + '/')
if not home: print('홈페이지를 읽지 못함(응답', code, ')'); sys.exit(1)
base = re.match(r'https?://[^/]+', final)[0]
meta_re = re.compile(r'''<meta\b(?:"[^"]*"|'[^']*'|[^>"'])*>''', re.I)   # 값 안의 > 를 견딘다
def metas(t):
    d = {}
    for tag in meta_re.findall(t):
        k = re.search(r'\b(?:name|property)=["\']?([^"\'\s>]+)', tag, re.I); v = re.search(r'content=(["\'])(.*?)\1', tag, re.S | re.I) or re.search(r'content=()([^"\'\s>]+)', tag, re.I)
        if k: d.setdefault(k[1].lower(), html.unescape(v[2]).strip() if v else '')
    return d
title = lambda t: html.unescape((re.search(r'<title[^>]*>(.*?)</title>', t, re.S | re.I) or [0, ''])[1]).strip()
jobs = {'robots': base + '/robots.txt', 'llms': base + '/llms.txt', 'none': base + '/no-such-page-check-zz.html', 'http': 'http://' + host + '/', 'other': 'https://' + (bare if host != bare else 'www.' + bare) + '/'}
bots = ['Googlebot', 'Yeti', 'OAI-SearchBot', 'ChatGPT-User', 'Claude-SearchBot', 'PerplexityBot', 'GPTBot', 'ClaudeBot']
with cf.ThreadPoolExecutor(6) as x:
    F = dict(zip(jobs, x.map(get, jobs.values()))); B = dict(zip(bots, x.map(lambda b: get(base + '/', b)[0], bots)))
def unq(u):   # 옛 한글(EUC-KR) 주소는 풀면 깨지므로 그대로 둔다
    try: return urllib.parse.unquote(u, errors='strict')
    except UnicodeDecodeError: return u
norm = lambda u: re.sub(r'/(index\.(php|html?))?$', '', re.sub(r'^https?://(www\.)?', '', urllib.parse.unquote(u).split('#')[0]))
loc = lambda t: [unq(html.unescape(re.sub(r'<!\[CDATA\[|\]\]>', '', u).strip())) for u in re.findall(r'<loc>\s*(.*?)\s*</loc>', t, re.S)]
is_html = lambda t: bool(re.search(r'<!doctype html|<html', t[:500], re.I))
robots = F['robots'][2] if F['robots'][0] == 200 and not is_html(F['robots'][2]) else ''
sm_url = (re.findall(r'(?im)^sitemap:\s*(\S+)', robots) or [base + '/sitemap.xml'])[0]
sc, _, sm = get(sm_url); locs = loc(sm)
if '<sitemapindex' in sm:
    kids = locs[:12]
    with cf.ThreadPoolExecutor(4) as x: locs = [u for r in x.map(get, kids) for u in loc(r[2])]
spam = [u for u in locs if re.search(r'casino|jackpot|roulette|gambl|viagra|cialis|\bslots?\b|[a-z]bet\b|betting|poker', u, re.I)]
names = [u for u in locs if re.search(r'\d{4}-?\d{2}-?\d{2}_?[가-힣]{2,4}\d{2,6}|[가-힣]{2,4}\d{3,5}_', u)]
mine = [u for u in locs if u not in spam and u not in names and norm(u).split('/')[0] == norm(base)]   # 스팸·이름·바깥 주소는 열지 않는다
chk = mine if len(mine) <= 40 else [mine[i * len(mine) // 40] for i in range(40)]   # 많으면 고르게 40개만
with cf.ThreadPoolExecutor(4) as x: SC = list(x.map(lambda u: get(u)[0], chk))
dead = sum(c in (404, 410) for c in SC); unread = sum(c not in (200, 404, 410) for c in SC)
priv = [u for u in locs if re.search(r'/(login|register|join|signup)\b', u, re.I)]
extra = sys.argv[2:]
if not extra:
    seen = [urllib.parse.urljoin(base + '/', html.unescape(h)) for h in re.findall(r'<a\b[^>]*href=["\']([^"\'#]+)', home, re.I)]
    extra = [u for u in dict.fromkeys(seen) if re.sub(r'^https?://(www\.)?', '', u).startswith(bare) and not re.search(r'\.(pdf|jpe?g|png|zip|webp)$|login|join|member|wp-|feed|mode=|mod=|logout|privacy|[?]', u, re.I) and u.rstrip('/') != base][:12]
with cf.ThreadPoolExecutor(4) as x: P = [(final, home)] + [(r[1], r[2]) for r in x.map(get, extra) if r[2]]
N = len(P); M = [metas(t) for _, t in P]; T = [title(t) for _, t in P]
nodes, bad = [], 0
def walk(o):
    if isinstance(o, dict):
        nodes.append(o); [walk(v) for v in o.values()]
    elif isinstance(o, list): [walk(v) for v in o]
ldp = 0
for _, t in P:
    bl = re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', t, re.S | re.I); ldp += bool(bl)
    for b in bl:
        try: walk(json.loads(b))
        except ValueError: bad += 1
def typ(*n): return [o for o in nodes if set(n) & set(o['@type'] if isinstance(o.get('@type'), list) else [o.get('@type')])]
D = typ('Dentist', 'MedicalClinic', 'LocalBusiness', 'MedicalBusiness'); has = lambda k: any(o.get(k) for o in D)
same = sorted({u for o in D + typ('Organization', 'Hospital', 'MedicalOrganization') for u in (o['sameAs'] if isinstance(o.get('sameAs'), list) else [o.get('sameAs')]) if u})
rows = []
def row(area, item, state, value, why): rows.append((area, item, state, str(value).replace('|', '\\|').replace('\n', ' ')[:150], why))
ok = lambda c, miss='❌': '✅' if c else miss
hs = F['http'][1].startswith('https'); row('SEO', '보안 주소(https)로 통일', ok(base.startswith('https') and hs, '⚠️'), '모두 https로 이동' if hs else 'http 주소가 따로 열리거나 https가 안 됨', '주소가 둘이면 평가가 나뉨')
o = F['other']; oh = re.match(r'https?://[^/]+', o[1])[0] if o[2] else ''; row('SEO', 'www 있는 주소·없는 주소 통일', '❔' if not o[2] else ok(oh == base, '⚠️'), '한 주소로 이동' if oh == base else ('다른 쪽 주소를 읽지 못함' if not o[2] else '둘 다 열림'), '같음')
row('SEO', 'robots.txt (로봇 출입 안내)', '❔' if F['robots'][0] not in (200, 404, 410) else ok(robots), ('있음, 사이트맵 줄 ' + ('있음' if re.search(r'(?im)^sitemap:', robots) else '없음')) if robots else ('없음' if F['robots'][0] in (200, 404, 410) else f"읽지 못함(응답 {F['robots'][0]})"), '전체를 막는 줄(Disallow: /)이 있는지는 직접 확인')
row('SEO', 'sitemap.xml (페이지 목록)', '❔' if sc not in (200, 404, 410) else ('⚠️' if spam or names or dead or priv else '❔' if unread else ok(locs)), (f'주소 {len(locs)}개' if sc in (200, 404, 410) else f'읽지 못함(응답 {sc})') + (f', {len(chk)}개 열어 봄' if locs else '') + (f', 없는 주소 {dead}개' if dead else '') + (f', 못 읽음 {unread}개' if unread else '') + (f', 로그인·가입 {len(priv)}개' if priv else '') + (f', 도박·약 스팸 의심 {len(spam)}개' if spam else '') + (f', 사람 이름 형식 {len(names)}개' if names else ''), '스팸·개인정보가 섞이면 최우선')
row('SEO', '없는 주소는 404', '❔' if F['none'][0] < 1 else ok(F['none'][0] in (404, 410), '⚠️'), '404' if F['none'][0] in (404, 410) else f"응답 {F['none'][0]}, 다른 화면으로 보냄", '빈 페이지가 검색에 쌓임')
row('SEO', '페이지마다 다른 제목', ok(all(T) and len(set(T)) >= N * .8, '⚠️'), f'{N}쪽 중 서로 다른 제목 {len(set(T))}개', '네이버: 모든 페이지를 같은 제목으로 하지 말 것')
ds = [m.get('description', '') for m in M]; row('SEO', '페이지 설명(description)', ok(all(ds) and len(set(ds)) >= N * .8, '⚠️' if any(ds) else '❌'), f'{N}쪽 중 {sum(map(bool, ds))}쪽에 있음, 서로 다른 것 {len(set(filter(None, ds)))}개', '검색 결과에 보이는 소개 글')
rep = [u for (u, _), t, d in zip(P, T, ds) for s in (t, d) if s.count('치과') > 2 or s.count('출구') > 2 or max([s.count(w) for w in set(re.findall(r'[가-힣]{2,}역', s))] or [0]) > 2]
row('SEO', '제목·설명에 검색어 되풀이 없음', ok(not rep, '⚠️'), f'{len(set(rep))}쪽에서 3번 이상 되풀이' if rep else '치과·출구·역 이름만 셈, 3번 이상 없음', '네이버: 2회 이상 반복 키워드는 불이익 가능')
def canon(u, t):
    tag = next((g for g in re.findall(r'<link\b[^>]*>', t, re.I) if re.search(r'rel=["\']?canonical', g, re.I)), ''); m = re.search(r'href=["\']?([^"\'\s>]+)', tag, re.I)
    return urllib.parse.urljoin(u, html.unescape(m[1])) if m else ''
C = [(u, canon(u, t)) for u, t in P]; can = sum(bool(c) for _, c in C); diff = [(u, c) for u, c in C if c and norm(c) != norm(u)]; homes = {norm(base), norm(final)}; subs = [u for u, _ in C if norm(u) not in homes]; tohome = sum(norm(c) in homes for u, c in diff if norm(u) not in homes)
row('SEO', '대표 주소 표시(canonical)', '❌' if not can or (subs and tohome == len(subs)) else ok(can == N and not diff, '⚠️'), f'{N}쪽 중 {can}쪽' + (f', 자기 주소가 아닌 쪽 {len(diff)}개(홈을 가리킴 {tohome}개)' if diff else ''), '하위 쪽이 모두 홈을 가리키면 고칠 것')
h1 = sum(bool(re.sub(r'<[^>]+>|\s', '', ''.join(re.findall(r'<h1\b.*?</h1>', t, re.S | re.I)))) for _, t in P); row('SEO', '큰 제목(h1) 글자', ok(h1 == N, '⚠️' if h1 else '❌'), f'{N}쪽 중 {h1}쪽', '페이지 주제')
og = sum(all(m.get(k) for k in ('og:title', 'og:description', 'og:image')) for m in M); imgs = {m.get('og:image') for m in M if m.get('og:image')}
row('SEO', '공유 정보(og) 제목·설명·이미지', ok(og == N and (len(imgs) > 1 or N == 1), '⚠️' if og or imgs else '❌'), f'세 가지 다 있는 쪽 {og}/{N}, 이미지 {len(imgs)}종', '카카오톡 공유 화면, 네이버도 참고')
vp = sum('viewport' in m for m in M); row('SEO', '휴대폰 화면 맞춤', ok(vp == N, '⚠️' if vp else '❌'), f'{N}쪽 중 {vp}쪽', '휴대폰 검색')
nv, gg = 'naver-site-verification' in M[0], 'google-site-verification' in M[0]; row('SEO', '네이버·구글 등록 확인 표시', '✅' if nv and gg else '❔', f"네이버 {'있음' if nv else '안 보임'} / 구글 {'있음' if gg else '안 보임'}", '파일·DNS로도 등록하므로 관리 화면에서 확인')
row('AEO', '치과 정보표(Dentist 구조화 데이터)', ok(D), f'구조화 데이터 {N}쪽 중 {ldp}쪽' + (f', 읽기 오류 {bad}' if bad else ''), '프로그램이 읽는 치과 신분증')
for k, n in (('telephone', '전화'), ('address', '주소'), ('openingHoursSpecification', '진료 시간'), ('geo', '좌표')): row('AEO', f'정보표에 {n}', ok(has(k) or (k.startswith('opening') and has('openingHours')), '❌'), '있음' if has(k) or (k.startswith('opening') and has('openingHours')) else '없음', '화면 값과 같아야 함')
row('AEO', '자주 묻는 질문 정보표(FAQPage)', ok(typ('FAQPage')), f"질문 {len(typ('Question'))}개", '질문과 답을 짝으로 읽힘. 노출 보장은 아님')
row('AEO', '진료별 정보표(MedicalProcedure 등)', ok(typ('MedicalProcedure', 'MedicalWebPage', 'Service')), f"{len(typ('MedicalProcedure', 'Service'))}개", '무슨 진료 페이지인지')
row('AEO', '경로 정보표(BreadcrumbList)', ok(typ('BreadcrumbList')), '있음' if typ('BreadcrumbList') else '없음', '페이지 위치')
sb = [b for b in bots[:6] if B[b] != 200]; row('GEO', 'AI 검색 로봇 접근', '✅' if not sb else '❌', '검색용 6종 열림' if not sb else '막힘: ' + ', '.join(sb), '막히면 그 AI가 홈페이지를 직접 읽고 인용하기 어려움')
tb = [b for b in bots[6:] if B[b] != 200]; row('GEO', 'AI 학습 로봇 접근', '✅' if not tb else '⚠️', '2종 열림' if not tb else '막힘: ' + ', '.join(tb), '막아도 AI 검색 인용과는 별개. 병원이 선택')
bl = [m for m in re.findall(r'(?im)^user-agent:\s*(\S+)', robots) if re.search('gpt|claude|perplexity|oai|google-extended', m, re.I)]; row('GEO', 'robots.txt의 AI 로봇 규칙', '✅', 'AI 로봇 규칙 ' + (', '.join(bl) if bl else '없음(모든 로봇 공통 규칙 적용)'), '일부러 막은 것이 있는지')
l = F['llms']; lo = l[0] == 200 and not is_html(l[2]); row('GEO', 'llms.txt (AI용 요약)', '❔' if l[0] == -1 else ok(lo, '⚠️'), f'있음, {len(l[2])}자' if lo else '없음', '선택 항목. 구글은 쓰지 않는다고 밝힘')
row('GEO', '의료진 정보표(Person·자격)', ok(typ('Person', 'Physician')), f"{len({json.dumps(o.get('name'), ensure_ascii=False) for o in typ('Person', 'Physician') if o.get('name')})}개 이름, 자격 표시 {'있음' if any(o.get('hasCredential') for o in typ('Person', 'Physician')) else '없음'}", '누가 진료하는지')
row('GEO', '공식 채널 연결(sameAs)', ok(len(same) >= 3, '⚠️' if same else '❌'), f'{len(same)}개', '플레이스·블로그·인스타가 같은 치과라는 표시')
c = lambda s: sum(r[2] == s for r in rows)
print(f'기준 {time.strftime("%Y-%m-%d")} · {base} · {N}쪽 확인 · ✅ {c("✅")} ⚠️ {c("⚠️")} ❌ {c("❌")} ❔ {c("❔")}\n')
print('| 관점 | 항목 | 상태 | 본 값 | 왜 보나 |\n|---|---|---|---|---|'); [print('| ' + ' | '.join(r) + ' |') for r in rows]
