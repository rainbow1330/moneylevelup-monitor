"""머니레벨업 모니터링 노트 - 지표 데이터를 받아 data/data.json 으로 저장.

- 주가지수·달러지수·VIX: Yahoo Finance (yfinance, 키 불필요)
- 금리·스프레드: FRED (FRED_API_KEY 가 있으면 API, 없으면 공개 CSV)
- 기존 data.json 과 합쳐서 저장하므로, 원본이 짧은 기간만 주는 지표(하이일드 스프레드)도
  시간이 지나면 기록이 계속 쌓인다.
"""
import io, json, os, sys, time, urllib.request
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


UA = {"User-Agent": "moneylevelup-monitor/1.0 (+https://github.com/rainbow1330/moneylevelup-monitor)"}


def http_get(url, timeout=60):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()


def finra_margin_yoy():
    """FINRA 월간 신용잔고(마진 데트) → 1년 전 대비 증가율(%)."""
    df = pd.read_excel(io.BytesIO(http_get("https://www.finra.org/sites/default/files/2021-03/margin-statistics.xlsx")))
    df = df.iloc[:, :2].dropna()
    df.columns = ["ym", "debit"]
    df["date"] = pd.to_datetime(df["ym"].astype(str) + "-01") + pd.offsets.MonthEnd(0)
    s = df.set_index("date")["debit"].astype(float).sort_index()
    yoy = (s / s.shift(12) - 1) * 100
    return yoy.dropna(), s


def aaii_spread():
    """AAII 주간 투자심리 설문 → 강세 비율 - 약세 비율 (%p)."""
    df = pd.read_excel(io.BytesIO(http_get("https://www.aaii.com/files/surveys/sentiment.xls")), sheet_name="SENTIMENT", header=None)
    df = df[pd.to_datetime(df[0], errors="coerce").notna()]
    d = pd.to_datetime(df[0])
    bull = pd.to_numeric(df[1], errors="coerce"); bear = pd.to_numeric(df[3], errors="coerce")
    s = pd.Series(((bull - bear) * 100).values, index=d).dropna()
    return s[~s.index.duplicated(keep="last")].sort_index()


def cboe_putcall(old_raw):
    """CBOE 일간 주식 풋콜 비율. 저장된 마지막 날짜 이후만 새로 받는다(첫 실행은 5년치)."""
    have = dict(old_raw)
    start = (datetime.strptime(max(have), "%Y-%m-%d") + timedelta(days=1)) if have else datetime.now() - timedelta(days=365 * 5 + 30)
    d, end = start.date(), (datetime.now(timezone.utc) - timedelta(days=1)).date()
    while d <= end:
        if d.weekday() < 5:
            try:
                j = json.loads(http_get(f"https://cdn.cboe.com/data/us/options/market_statistics/daily/{d.isoformat()}_daily_options", 30))
                for r in j.get("ratios", []):
                    if r.get("name") == "EQUITY PUT/CALL RATIO":
                        have[d.isoformat()] = float(r["value"])
            except Exception:
                pass  # 휴장일·미발표
            time.sleep(0.1)
        d += timedelta(days=1)
    return have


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

    # 시장 온도 나침반용 지표
    try:
        yoy, debit = finra_margin_yoy()
        fresh["margin"] = to_dict(yoy, 1)
        fresh["margin_debit"] = to_dict(debit, 0)
    except Exception as e:  # noqa
        errors.append(f"FINRA: {e}")
    try:
        fresh["aaii"] = to_dict(aaii_spread(), 1)
    except Exception as e:  # noqa
        errors.append(f"AAII: {e}")
    try:
        old_raw = zip(old.get("putcall_raw", {}).get("d", []), old.get("putcall_raw", {}).get("v", []))
        raw = cboe_putcall(old_raw)
        rs = pd.Series(raw, dtype=float); rs.index = pd.to_datetime(rs.index); rs = rs.sort_index()
        fresh["putcall_raw"] = to_dict(rs, 2)
        fresh["putcall"] = to_dict(rs.rolling(10).mean().dropna(), 2)   # 10일 평균
    except Exception as e:  # noqa
        errors.append(f"CBOE: {e}")

    cutoff = (datetime.now() - timedelta(days=365 * 10 + 30)).strftime("%Y-%m-%d")
    out = {}
    for k in list(YAHOO) + list(FRED) + ["margin", "margin_debit", "aaii", "putcall_raw", "putcall"]:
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
