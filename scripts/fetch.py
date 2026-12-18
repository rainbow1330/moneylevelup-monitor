"""머니레벨업 모니터링 노트 - 지표 데이터를 받아 data/data.json 으로 저장.

- 주가지수·달러지수·VIX: Yahoo Finance (yfinance, 키 불필요)
- 금리·스프레드: FRED (FRED_API_KEY 가 있으면 API, 없으면 공개 CSV)
- 기존 data.json 과 합쳐서 저장하므로, 원본이 짧은 기간만 주는 지표(하이일드 스프레드)도
  시간이 지나면 기록이 계속 쌓인다.
"""
import io, json, os, sys, urllib.request
from datetime import datetime, timedelta, timezone

import pandas as pd
import yfinance as yf

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "data.json")
START = (datetime.now() - timedelta(days=365 * 10 + 60)).strftime("%Y-%m-%d")

YAHOO = {"sp500": "^GSPC", "ndx": "^NDX", "dxy": "DX-Y.NYB", "vix": "^VIX"}
FRED = {"us10y": "DGS10", "hy": "BAMLH0A0HYM2", "t10y2y": "T10Y2Y"}


def fred_series(code):
    key = os.environ.get("FRED_API_KEY", "").strip()
    if key:
        from fredapi import Fred
        s = Fred(api_key=key).get_series(code, observation_start=START)
    else:
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={code}&cosd={START}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        raw = urllib.request.urlopen(req, timeout=60).read().decode()
        df = pd.read_csv(io.StringIO(raw))
        df.columns = ["date", "v"]
        df["v"] = pd.to_numeric(df["v"], errors="coerce")
        s = pd.Series(df["v"].values, index=pd.to_datetime(df["date"]))
    return s.dropna()


def to_dict(s, nd):
    return {d.strftime("%Y-%m-%d"): round(float(v), nd) for d, v in s.items()}


def main():
    old = {}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            old = json.load(f).get("series", {})

    fresh, errors = {}, []
    try:
        px = yf.download(list(YAHOO.values()), start=START, progress=False, auto_adjust=True)["Close"]
        for k, t in YAHOO.items():
            fresh[k] = to_dict(px[t].dropna(), 2)
    except Exception as e:  # noqa
        errors.append(f"yahoo: {e}")
    for k, code in FRED.items():
        try:
            fresh[k] = to_dict(fred_series(code), 2)
        except Exception as e:  # noqa
            errors.append(f"{code}: {e}")

    cutoff = (datetime.now() - timedelta(days=365 * 10 + 30)).strftime("%Y-%m-%d")
    out = {}
    for k in list(YAHOO) + list(FRED):
        prev = dict(zip(old.get(k, {}).get("d", []), old.get(k, {}).get("v", [])))
        prev.update(fresh.get(k, {}))
        items = sorted((d, v) for d, v in prev.items() if d >= cutoff)
        if items:
            out[k] = {"d": [d for d, _ in items], "v": [v for _, v in items]}

    if not out:
        sys.exit("데이터를 하나도 받지 못했어요: " + "; ".join(errors))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                   "errors": errors, "series": out}, f, ensure_ascii=False, separators=(",", ":"))
    print("저장:", {k: (v["d"][0], v["d"][-1], len(v["d"])) for k, v in out.items()}, "오류:", errors)


if __name__ == "__main__":
    main()
