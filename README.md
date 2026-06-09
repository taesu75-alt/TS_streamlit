# 📈 국내 주식 대시보드

yfinance + OpenDART + GPT-4o-mini 기반 국내 주식 분석 대시보드

## 기능

| 기능 | 설명 |
|------|------|
| 종목 현황 요약 | 현재가 · 등락률 · 52주 최고/최저 · 최고가 괴리율 |
| 등락률 바 차트 | 선택 종목 전체 당일 등락률 비교 |
| 캔들차트 / 거래량 | 개별 종목 상세 차트 (기간 선택 가능) |
| 정규화 수익률 비교 | 첫 거래일 기준 100으로 정규화한 상대 성과 |
| OpenDART 공시 | 금융감독원 DART API 기반 최근 공시 (원문 링크 포함) |
| AI 챗봇 | GPT-4o-mini 기반 주가 데이터 분석 챗봇 |

## 수집 종목 (10개)

삼성전자, SK하이닉스, LG에너지솔루션, 삼성바이오로직스, 현대차,
네이버, POSCO홀딩스, KB금융, 한솔제지, 카카오

## 로컬 실행

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Streamlit Community Cloud 배포

1. 이 저장소를 GitHub에 Push
2. [share.streamlit.io](https://share.streamlit.io) 접속 후 저장소 연결
3. **App settings > Secrets** 에 아래 내용 입력:

```toml
DART_API_KEY = "여기에_OpenDART_API_키_입력"
```

4. OpenAI API Key는 배포 후 웹페이지 사이드바에서 직접 입력

## API 키 발급

- **OpenDART**: https://opendart.fss.or.kr (무료)
- **OpenAI**: https://platform.openai.com (유료)
