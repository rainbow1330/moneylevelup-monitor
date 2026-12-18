"""공식 공개 데이터 파일이 GitHub Actions에서 받아지는지 한 번 확인한다 (헤더 위장 없음)."""
import urllib.request, re, datetime
UA = {"User-Agent": "moneylevelup-monitor/1.0 (+https://github.com/rainbow1330/moneylevelup-monitor)"}
out = []
def rec(name, url):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40)
        b = r.read(); st = r.status
    except Exception as e:
        b = b""; st = getattr(e, "code", str(e))
    out.append(f"## {name}\n{url}\nstatus={st} bytes={len(b)}\n{b[:300]!r}\n")
    return b
b = rec("FINRA margin page", "https://www.finra.org/rules-guidance/key-topics/margin-accounts/margin-statistics")
links = sorted(set(re.findall(rb'href="([^"]+\.xlsx?)"', b)))
out.append("FINRA links: " + repr(links[:10]))
for l in links[:2]:
    u = l.decode(); rec("FINRA file", u if u.startswith("http") else "https://www.finra.org" + u)
rec("AAII sentiment file", "https://www.aaii.com/files/surveys/sentiment.xls")
d = datetime.date.today() - datetime.timedelta(days=1)
while d.weekday() > 4: d -= datetime.timedelta(days=1)
rec("CBOE daily stats", f"https://cdn.cboe.com/data/us/options/market_statistics/daily/{d.isoformat()}_daily_options")
open("probe/result.txt", "w").write("\n".join(out))
