"""공식 공개 데이터 파일 구조 확인 (헤더 위장 없음)."""
import urllib.request, io, json
import pandas as pd
UA = {"User-Agent": "moneylevelup-monitor/1.0 (+https://github.com/rainbow1330/moneylevelup-monitor)"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()
out = []
f = pd.read_excel(io.BytesIO(get("https://www.finra.org/sites/default/files/2021-03/margin-statistics.xlsx")), sheet_name=None)
for k, df in f.items(): out.append(f"FINRA sheet {k} shape={df.shape}\n{df.head(4).to_string()}\n{df.tail(3).to_string()}")
a = pd.read_excel(io.BytesIO(get("https://www.aaii.com/files/surveys/sentiment.xls")), sheet_name=None, header=None)
for k, df in a.items(): out.append(f"AAII sheet {k} shape={df.shape}\n{df.head(8).to_string()}\n{df.dropna(how='all').tail(5).to_string()}")
for d in ["2023-12-15", "2020-12-15", "2019-10-15", "2016-12-15"]:
    try:
        j = json.loads(get(f"https://cdn.cboe.com/data/us/options/market_statistics/daily/{d}_daily_options"))
        out.append(f"CBOE {d}: " + json.dumps(j.get("ratios"))[:300])
    except Exception as e:
        out.append(f"CBOE {d}: {getattr(e,'code',e)}")
open("probe/result.txt", "w").write("\n\n".join(out))
