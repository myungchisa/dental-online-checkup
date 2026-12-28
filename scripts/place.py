#!/usr/bin/env python3
"""네이버 플레이스 링크 하나의 공개 화면을 한 번 읽는다. 사용: python3 -I place.py 링크 [결과폴더]
naver.me·map.naver.com·place.naver.com 링크를 받는다. 막히면 다시 시도하지 않고 멈춘다."""
import json, os, re, sys, urllib.error, urllib.parse, urllib.request
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36'
def stop(msg): print('읽지 못함:', msg, '— 플레이스 화면 캡처를 받아 진행'); sys.exit(1)
def fetch(u):
    host = (urllib.parse.urlsplit(u).hostname or '').lower()
    if host != 'naver.me' and not host.endswith('.naver.com'): stop('네이버 링크가 아님')
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=20) as r:
            return r.geturl(), r.read(8_000_000).decode('utf-8', 'replace')
    except urllib.error.HTTPError as e: stop(f'응답 {e.code}')
    except OSError as e: stop(str(e))
if len(sys.argv) < 2: print(__doc__); sys.exit(2)
url = sys.argv[1] if '://' in sys.argv[1] else 'https://' + sys.argv[1]
ID = r'/(?:place|hospital|restaurant|hairshop)/(\d{5,})|[?&]id=(\d{5,})'
m = re.search(ID, url)
if not m: url, _ = fetch(url); m = re.search(ID, urllib.parse.unquote(url))
if not m: stop('링크에서 장소 번호를 찾지 못함')
page = f'https://m.place.naver.com/hospital/{m[1] or m[2]}/home'
page, html = fetch(page)
out = sys.argv[2] if len(sys.argv) > 2 else '진단-결과'
os.makedirs(out, exist_ok=True); open(os.path.join(out, 'place.html'), 'w', encoding='utf-8').write(html)
i = html.find('window.__APOLLO_STATE__')
if i < 0: stop('화면 모양이 바뀌었거나 차단됨')
data, _ = json.JSONDecoder().raw_decode(html[html.index('{', i):])
def walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values(): yield from walk(v)
    elif isinstance(o, list):
        for v in o: yield from walk(v)
base = next((v for k, v in data.items() if k.startswith('PlaceDetailBase:')), None)
if not base: stop('장소 정보를 찾지 못함')
print('확인한 주소:', page)
for k, n in (('name', '이름'), ('category', '업종'), ('roadAddress', '도로명 주소'), ('address', '지번 주소'), ('road', '찾아오는 길'), ('phone', '전화'), ('virtualPhone', '네이버 연결 번호'),
             ('conveniences', '편의'), ('visitorReviewsTotal', '방문자 리뷰 수'), ('cafeBlogReviewsTotal', '블로그 리뷰 수'), ('talktalkUrl', '톡톡')):
    print(f'{n}:', base.get(k) or '없음')
hours, links, desc, special = [], [], [], False
for o in walk(data):
    t = o.get('__typename')
    if t == 'WorkingHoursInfo':
        h = o.get('businessHours') or {}; b = ', '.join(f"{x['start']}~{x['end']}" for x in o.get('breakHours') or [])
        s = f"{o.get('day')} {h.get('start')}~{h.get('end')}" if h else f"{o.get('day')} {o.get('description') or '시간 없음'}"
        if o.get('businessHours') and o.get('description'): s += f" [{o['description']}]"
        s += f' (휴게 {b})' if b else ''
        if re.search(r'\d+/\d+', str(o.get('day'))): s += ' ← 이 날짜만의 시간'; special = True
        if s not in hours: hours.append(s)
    elif t == 'HomepageRepr' and o.get('url'):
        s = f"{o.get('type')} {o['url']}"
        if s not in links: links.append(s)
    for k, v in o.items():
        if k.startswith('description') and k != 'description' and isinstance(v, str) and v not in desc: desc.append(v)
print('진료 시간:', *(hours or ['없음']), sep='\n  '); print('연결된 주소:', *(links or ['없음']), sep='\n  ')
if special: print('  주의: 날짜가 붙은 요일은 이번 주만의 시간이다. 평소 시간으로 적지 말고 다른 주에 다시 보거나 원장에게 확인')
print('소개:', *(desc or ['이 화면에서 못 찾음(정보 탭 확인)']), sep='\n  ')
print('원본 저장:', os.path.join(out, 'place.html'))
