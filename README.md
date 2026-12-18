# 머니레벨업 모니터링 노트

장기투자자를 위한 미국 시장 핵심 지표 페이지예요. GitHub Actions가 매일 한국 시간 오전 7시에 새 숫자를 받아 페이지를 다시 올려요.

- 지표: S&P 500, 나스닥 100, 미국 10년물 금리, 달러 지수, 하이일드 스프레드, VIX, 장단기 금리차(10년−2년)
- 데이터: Yahoo Finance(yfinance), FRED (저장소 Secret `FRED_API_KEY`가 있으면 API, 없으면 공개 CSV)
- 수동 실행: Actions 탭 → "매일 지표 업데이트" → Run workflow
