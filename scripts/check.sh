#!/bin/bash
# 치과 홈페이지 공개 정보 확인(읽기만). 사용: bash check.sh 주소 [결과폴더] [추가 페이지 주소...]
set -u
[ $# -ge 1 ] || { echo "사용: bash check.sh https://치과주소 [결과폴더] [추가 페이지 주소...]"; exit 2; }
RAW="$1"; OUT="${2:-진단-결과}"; shift; [ $# -gt 0 ] && shift
HOST="${RAW#http://}"; HOST="${HOST#https://}"; HOST="${HOST%%/*}"; HOST="${HOST%%\?*}"
BARE="${HOST#www.}"
case "$BARE" in ""|*[!A-Za-z0-9.:-]*) echo "주소를 읽지 못했어요(한글 주소는 xn-- 형태로): $RAW"; exit 2;; esac
mkdir -p "$OUT" || exit 1
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
get() { curl -sL -m 20 --max-redirs 5 --max-filesize 10000000 "$@"; }

# 진짜 화면 대신 짧은 자동 이동 화면(통신망 안내·보안 대기)이 오면 잠깐 뒤 다시 받는다
fetch_page() {
  local try url="$1" next host
  host=$(printf '%s' "$1" | sed -E 's#^https?://([^/?]+).*#\1#')
  for try in 1 2 3; do
    get -A "$UA" -o "$2" -w '%{http_code}' "$url" > "$2.code"
    if [ "$(wc -c < "$2" 2>/dev/null || echo 0)" -lt 2000 ] && grep -qiE 'http-equiv=.?refresh' "$2"; then
      # 자동 이동 주소가 같은 사이트일 때만 따라간다
      next=$(grep -oiE 'url=https?://[^"'"'"' >]+' "$2" | head -1 | cut -c5-)
      case "$next" in "http://$host/"*|"https://$host/"*) url="$next";; esac
      sleep 3
    else return 0; fi
  done
  echo "  주의: 진짜 화면이 아니라 자동 이동 화면을 받음 — 아래 숫자로 판정하지 말고 브라우저로 확인"
}
tls_note() { case "$1" in 35|51|58|60) echo " (보안 인증서 문제 — 브라우저로도 확인)";; 6) echo " (없는 주소)";; 28) echo " (시간 초과)";; esac; }

echo "## 주소 통합 (첫 응답 → 최종 주소)"
FINAL=""
for u in "https://$BARE/" "https://www.$BARE/" "http://$BARE/" "http://www.$BARE/"; do
  first=$(curl -s -o /dev/null -m 15 -w '%{http_code}' -A "$UA" "$u"); note=$(tls_note $?)
  last=$(get -o /dev/null -A "$UA" -w '%{http_code} %{url_effective}' "$u")
  echo "$u  $first → $last$note"
  [ -z "$FINAL" ] && case "$last" in 200*) FINAL="${last#* }";; esac
done
[ -n "$FINAL" ] || { echo "홈페이지를 읽지 못함(차단·주소 오류·일시 장애 구분은 브라우저로 확인)"; exit 1; }
ORIGIN=$(printf '%s' "$FINAL" | sed -E 's#^(https?://[^/]+).*#\1#')
echo "대표 주소: $ORIGIN"

echo; echo "## 기본 파일 (200이어도 내용이 HTML이면 없는 것)"
for p in robots.txt sitemap.xml llms.txt; do
  rm -f "$OUT/$p"; warn=$(fetch_page "$ORIGIN/$p" "$OUT/$p"); code=$(cat "$OUT/$p.code" 2>/dev/null); rm -f "$OUT/$p.code"
  kind="파일"; head -c 300 "$OUT/$p" 2>/dev/null | grep -qiE '<!doctype html|<html' && kind="HTML(파일 아님)"
  [ -n "$warn" ] && kind="읽지 못함(자동 이동 화면)"
  echo "$p $code $kind"
done
for p in no-such-page-check.html no-such-page-check.xml; do
  warn=$(fetch_page "$ORIGIN/$p" "$OUT/$p"); echo "없는 주소 $p $(cat "$OUT/$p.code" 2>/dev/null) ${warn:+읽지 못함(자동 이동 화면)}"; rm -f "$OUT/$p" "$OUT/$p.code"
done
echo "(없는 주소가 200이면 위 파일의 200도 있다는 뜻이 아니다. 404가 정상)"
echo "인증서: $(echo | perl -e 'alarm 12; exec @ARGV' openssl s_client -connect "${ORIGIN#*://}:443" -servername "${ORIGIN#*://}" 2>/dev/null | openssl x509 -noout -subject -enddate 2>/dev/null | tr '\n' ' ')"
grep -iE '^(user-agent|disallow|sitemap)' "$OUT/robots.txt" 2>/dev/null | head -40

echo; echo "## 봇 이름 기준 응답 (실제 봇과 다를 수 있음) — 최종 코드 / 받은 크기"
bots() { echo "[$1]"; shift; for b in "$@"; do
  printf '%-18s %s\n' "$b" "$(get -o /dev/null -A "$b" -w '%{http_code} %{size_download}' "$ORIGIN/")"; done; }
bots "검색" Googlebot Yeti bingbot
bots "AI 검색·사용자 요청" OAI-SearchBot ChatGPT-User Claude-SearchBot PerplexityBot
bots "AI 학습" GPTBot ClaudeBot CCBot

echo; echo "## 페이지별 글자·이미지 (자바스크립트 실행 전 원본, 메뉴·바닥글 포함)"
n=0
for u in "$FINAL" "$@"; do
  n=$((n+1)); echo "[$n] $u"
  rm -f "$OUT/page-$n.html"; fetch_page "$u" "$OUT/page-$n.html"
  rm -f "$OUT/page-$n.html.code"; [ -s "$OUT/page-$n.html" ] || { echo "  읽지 못함"; continue; }
  python3 -I - "$OUT/page-$n.html" <<'PY'
import sys, re, json
from html.parser import HTMLParser
raw = open(sys.argv[1], 'rb').read()
m = re.search(rb'charset=["\']?([\w-]+)', raw[:3000], re.I)
enc = m[1].decode() if m else 'utf-8'
try: t = raw.decode(enc, 'replace')
except LookupError: t = raw.decode('utf-8', 'replace')
class P(HTMLParser):
    def __init__(s):
        super().__init__(); s.skip = 0; s.text = []; s.img = s.noalt = s.frames = 0
        s.title = ''; s.h1 = []; s.cur = None; s.meta = {}; s.og = 0; s.ogs = []; s.canon = None; s.ld = []; s.isld = False
    def handle_starttag(s, tag, a):
        a = dict(a)
        if tag in ('script', 'style', 'noscript'):
            s.skip += 1; s.isld = tag == 'script' and 'ld+json' in (a.get('type') or '')
            if s.isld: s.ld.append('')
        elif tag == 'img':
            s.img += 1; s.noalt += not (a.get('alt') or '').strip()
        elif tag in ('frame', 'iframe'): s.frames += 1
        elif tag == 'title' and not s.title: s.cur = 'title'
        elif tag == 'h1': s.cur = 'h1'; s.h1.append('')
        elif tag == 'link' and 'canonical' in (a.get('rel') or ''): s.canon = a.get('href')
        elif tag == 'meta':
            k = (a.get('name') or a.get('property') or '').lower(); s.meta.setdefault(k, a.get('content') or ''); s.og += k.startswith('og:'); k.startswith('og:') and s.ogs.append(k)
    def handle_endtag(s, tag):
        if tag in ('script', 'style', 'noscript'): s.skip = max(0, s.skip - 1); s.isld = False
        elif tag in ('title', 'h1'): s.cur = None
    def handle_data(s, d):
        if s.isld: s.ld[-1] += d
        elif s.skip: return
        elif s.cur == 'title': s.title += d
        else:
            if s.cur == 'h1': s.h1[-1] += d
            s.text.append(d)
p = P(); p.feed(t)
def types(o):
    if isinstance(o, dict):
        x = o.get('@type'); yield from (x if isinstance(x, list) else [x] if x else [])
        for v in o.values(): yield from types(v)
    elif isinstance(o, list):
        for v in o: yield from types(v)
found, bad = set(), 0
for b in p.ld:
    try: found |= set(map(str, types(json.loads(b))))
    except ValueError: bad += 1
print('  글자 수(공백 제외):', len(re.sub(r'\s', '', ''.join(p.text))), '/ 이미지:', p.img, '/ 설명(alt) 빈 이미지:', p.noalt, '/ 프레임:', p.frames)
print('  title:', p.title.strip()[:120] or '없음'); print('  description:', p.meta.get('description', '없음')[:160])
print('  h1:', [x.strip()[:60] for x in p.h1]); print('  canonical:', p.canon, '/ robots:', p.meta.get('robots'), '/ og 태그:', p.og)
g = p.meta.get
print('  og 제목:', g('og:title', '없음')[:120], '| <title>과 같음' if g('og:title') == p.title.strip() else '')
print('  og 설명:', g('og:description', '없음')[:220]); print('  og 이미지:', g('og:image', '없음'), '/ alt:', g('og:image:alt', '없음'), '/ og 주소:', g('og:url', '없음'))
dup = sorted({k for k in p.ogs if p.ogs.count(k) > 1 and k not in ('og:locale:alternate', 'og:image')})
if dup: print('  og 두 벌:', dup)
from collections import Counter
for n, s in (('제목', p.title), ('설명', p.meta.get('description', ''))):
    c = {w: k for w, k in Counter(re.findall(r'[가-힣]{2,}', s)).items() if k > 1}
    for w in ('치과', '출구', '임플란트', '레진', '라미네이트', '교정'): 
        if s.count(w) > 1: c[w] = s.count(w)
    if c: print(f'  {n}에서 되풀이된 말:', c)
print('  구조화 데이터:', sorted(found) or '없음', f'(읽기 오류 {bad})' if bad else '')
PY
done
echo; echo "원본 저장: $OUT"
