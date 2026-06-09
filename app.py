import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import requests
from datetime import datetime, timedelta
from openai import OpenAI

st.set_page_config(
    page_title="국내 주식 대시보드",
    page_icon="📈",
    layout="wide",
)

DART_API_KEY = st.secrets.get("DART_API_KEY", "")
DART_BASE = "https://opendart.fss.or.kr/api"

STOCKS = {
    "삼성전자":       {"ticker": "005930.KS", "stock_code": "005930"},
    "SK하이닉스":     {"ticker": "000660.KS", "stock_code": "000660"},
    "LG에너지솔루션": {"ticker": "373220.KS", "stock_code": "373220"},
    "삼성바이오로직스":{"ticker": "207940.KS", "stock_code": "207940"},
    "현대차":         {"ticker": "005380.KS", "stock_code": "005380"},
    "네이버":         {"ticker": "035420.KS", "stock_code": "035420"},
    "POSCO홀딩스":    {"ticker": "005490.KS", "stock_code": "005490"},
    "KB금융":         {"ticker": "105560.KS", "stock_code": "105560"},
    "한솔제지":       {"ticker": "213500.KS", "stock_code": "213500"},
    "카카오":         {"ticker": "035720.KS", "stock_code": "035720"},
}

PERIOD_OPTIONS = {
    "1개월": "1mo",
    "3개월": "3mo",
    "6개월": "6mo",
    "1년": "1y",
    "2년": "2y",
}

DART_CATEGORY = {
    "A": "공시서류",
    "B": "주요사항보고",
    "C": "발행공시",
    "D": "지분공시",
    "E": "기업지배구조",
    "F": "펀드공시",
    "G": "자산유동화",
    "H": "거래소공시",
    "I": "공정위공시",
}

st.title("📈 국내 주식 대시보드")
st.caption("yfinance + OpenDART 기반 KOSPI/KOSDAQ 주요 종목 현황")

# 사이드바 설정
with st.sidebar:
    st.header("⚙️ 설정")
    selected_period_label = st.selectbox("조회 기간", list(PERIOD_OPTIONS.keys()), index=2)
    period = PERIOD_OPTIONS[selected_period_label]

    selected_stocks = st.multiselect(
        "종목 선택",
        list(STOCKS.keys()),
        default=list(STOCKS.keys()),
    )

    st.divider()
    st.subheader("📋 공시 설정")
    dart_days = st.slider("공시 조회 기간 (일)", min_value=7, max_value=90, value=30, step=7)
    dart_page_count = st.slider("종목별 공시 건수", min_value=3, max_value=20, value=5)

    st.divider()
    st.subheader("🤖 챗봇 설정")
    openai_api_key = st.text_input(
        "OpenAI API Key",
        type="password",
        placeholder="sk-...",
        help="gpt-4o-mini 사용. https://platform.openai.com 에서 발급",
    )

    st.divider()
    refresh = st.button("🔄 데이터 새로고침", use_container_width=True)

if not selected_stocks:
    st.warning("최소 하나 이상의 종목을 선택하세요.")
    st.stop()


# ── 주가 데이터 로딩 ───────────────────────────────────────────────────────────
def _fetch_one(args):
    name, ticker, period = args
    try:
        data = yf.download(ticker, period=period, progress=False, auto_adjust=True)
        return name, {"history": data}
    except Exception:
        return name, None


@st.cache_data(ttl=300, show_spinner=False)
def load_stock_data(tickers: tuple, period: str):
    from concurrent.futures import ThreadPoolExecutor
    job_args = [(name, ticker, period) for name, ticker in tickers]
    with ThreadPoolExecutor(max_workers=10) as ex:
        pairs = list(ex.map(_fetch_one, job_args))
    return dict(pairs)


# ── OpenDART 공시 로딩 ─────────────────────────────────────────────────────────
@st.cache_data(ttl=600, show_spinner=False)
def load_dart_disclosures(stock_code: str, days: int, page_count: int):
    end_dt = datetime.today()
    bgn_dt = end_dt - timedelta(days=days)
    try:
        r = requests.get(
            f"{DART_BASE}/list.json",
            params={
                "crtfc_key": DART_API_KEY,
                "stock_code": stock_code,
                "bgn_de": bgn_dt.strftime("%Y%m%d"),
                "end_de": end_dt.strftime("%Y%m%d"),
                "page_count": page_count,
                "sort": "date",
                "sort_mth": "desc",
            },
            timeout=10,
        )
        data = r.json()
        if data.get("status") == "000":
            return data.get("list", [])
    except Exception:
        pass
    return []


@st.cache_data(ttl=600, show_spinner=False)
def load_all_disclosures(days: int, page_count: int):
    end_dt = datetime.today()
    bgn_dt = end_dt - timedelta(days=days)
    try:
        r = requests.get(
            f"{DART_BASE}/list.json",
            params={
                "crtfc_key": DART_API_KEY,
                "bgn_de": bgn_dt.strftime("%Y%m%d"),
                "end_de": end_dt.strftime("%Y%m%d"),
                "page_count": 100,
                "sort": "date",
                "sort_mth": "desc",
            },
            timeout=10,
        )
        data = r.json()
        if data.get("status") == "000":
            return data.get("list", [])
    except Exception:
        pass
    return []


def _dart_table(items: list, show_corp: bool = False) -> str:
    header_cols = ["접수일", "기업명", "보고서명", "제출인", "비고", "원문"] if show_corp else ["접수일", "보고서명", "제출인", "비고", "원문"]
    header = "".join(f"<th>{c}</th>" for c in header_cols)
    rows_html = ""
    for d in items:
        dt = d.get("rcept_dt", "")
        if len(dt) == 8:
            dt = f"{dt[:4]}-{dt[4:6]}-{dt[6:]}"
        url = f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={d.get('rcept_no','')}"
        link = f'<a href="{url}" target="_blank" rel="noopener noreferrer">바로가기</a>'
        cells = [dt]
        if show_corp:
            cells.append(d.get("corp_name", ""))
        cells += [d.get("report_nm", "").strip(), d.get("flr_nm", ""), d.get("rm", ""), link]
        rows_html += "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
    return f"""
<style>
.dart-table {{width:100%;border-collapse:collapse;font-size:0.88rem;}}
.dart-table th {{background:#f0f2f6;padding:6px 10px;text-align:left;border-bottom:2px solid #ddd;}}
.dart-table td {{padding:6px 10px;border-bottom:1px solid #eee;}}
.dart-table a {{color:#2e86c1;text-decoration:none;font-weight:600;}}
.dart-table a:hover {{text-decoration:underline;}}
</style>
<table class="dart-table"><thead><tr>{header}</tr></thead><tbody>{rows_html}</tbody></table>
"""


if refresh:
    st.cache_data.clear()

tickers_to_load = {k: STOCKS[k]["ticker"] for k in selected_stocks}

with st.spinner("주가 데이터 불러오는 중..."):
    stock_data = load_stock_data(tuple(tickers_to_load.items()), period)


# ── 종목 현황 요약 ─────────────────────────────────────────────────────────────
st.subheader("📊 종목 현황 요약")

summary_rows = []
for name in selected_stocks:
    entry = stock_data.get(name)
    if entry is None or entry["history"].empty:
        continue
    hist = entry["history"]
    close = hist["Close"].squeeze()
    current = float(close.iloc[-1])
    prev = float(close.iloc[-2]) if len(close) > 1 else current
    change = current - prev
    change_pct = (change / prev) * 100 if prev else 0
    high_52 = float(close.tail(252).max())
    low_52 = float(close.tail(252).min())
    gap = (current - high_52) / high_52 * 100 if high_52 else 0
    summary_rows.append({
        "종목": name,
        "현재가": f"{current:,.0f}",
        "전일비": f"{change:+,.0f}",
        "등락률(%)": f"{change_pct:+.2f}%",
        "52주 최고": f"{high_52:,.0f}",
        "최고가 괴리율(%)": f"{gap:+.2f}%",
        "52주 최저": f"{low_52:,.0f}",
        "_change_pct": change_pct,
    })

if summary_rows:
    df_summary = pd.DataFrame(summary_rows)

    def color_change(val):
        try:
            v = float(val.replace("%", "").replace("+", ""))
            return "color: #e74c3c" if v > 0 else ("color: #3498db" if v < 0 else "")
        except Exception:
            return ""

    styled = df_summary.drop(columns=["_change_pct"]).style.map(
        color_change, subset=["전일비", "등락률(%)", "최고가 괴리율(%)"]
    )
    st.dataframe(styled, use_container_width=True, hide_index=True)


# ── 등락률 바 차트 ─────────────────────────────────────────────────────────────
st.divider()
st.subheader("📉 등락률 비교")

if summary_rows:
    df_bar = pd.DataFrame(summary_rows)[["종목", "_change_pct"]].rename(
        columns={"_change_pct": "등락률(%)"}
    )
    colors = ["#e74c3c" if v >= 0 else "#3498db" for v in df_bar["등락률(%)"]]
    fig_bar = go.Figure(
        go.Bar(
            x=df_bar["종목"],
            y=df_bar["등락률(%)"],
            marker_color=colors,
            text=[f"{v:+.2f}%" for v in df_bar["등락률(%)"]],
            textposition="outside",
        )
    )
    fig_bar.update_layout(
        xaxis_title="종목", yaxis_title="등락률 (%)",
        height=380, margin=dict(t=20, b=20),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    fig_bar.add_hline(y=0, line_color="gray", line_dash="dash", line_width=1)
    st.plotly_chart(fig_bar, use_container_width=True)


# ── 개별 종목 차트 ─────────────────────────────────────────────────────────────
st.divider()
st.subheader("🕯️ 개별 종목 차트")

selected_detail = st.selectbox("차트로 볼 종목", selected_stocks)

entry = stock_data.get(selected_detail)
if entry and not entry["history"].empty:
    hist = entry["history"]
    tab1, tab2 = st.tabs(["캔들차트", "거래량"])

    with tab1:
        fig_candle = go.Figure(data=[go.Candlestick(
            x=hist.index,
            open=hist["Open"].squeeze(), high=hist["High"].squeeze(),
            low=hist["Low"].squeeze(), close=hist["Close"].squeeze(),
            increasing_line_color="#e74c3c", decreasing_line_color="#3498db",
            name=selected_detail,
        )])
        fig_candle.update_layout(
            title=f"{selected_detail} — {selected_period_label} 캔들차트",
            xaxis_title="날짜", yaxis_title="가격 (KRW)",
            height=480, xaxis_rangeslider_visible=False,
            plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_candle, use_container_width=True)

    with tab2:
        if "Volume" in hist.columns:
            vol = hist["Volume"].squeeze()
            close_s = hist["Close"].squeeze()
            vol_colors = [
                "#e74c3c" if close_s.iloc[i] >= close_s.iloc[i - 1] else "#3498db"
                for i in range(len(close_s))
            ]
            fig_vol = go.Figure(
                go.Bar(x=hist.index, y=vol, marker_color=vol_colors, name="거래량")
            )
            fig_vol.update_layout(
                title=f"{selected_detail} 거래량",
                xaxis_title="날짜", yaxis_title="거래량", height=380,
                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_vol, use_container_width=True)
        else:
            st.info("거래량 데이터가 없습니다.")
else:
    st.warning(f"{selected_detail} 데이터를 불러올 수 없습니다.")


# ── 정규화 수익률 비교 ─────────────────────────────────────────────────────────
st.divider()
st.subheader("📈 종목별 정규화 수익률 비교")
st.caption("첫 거래일 종가를 100으로 정규화한 상대 성과 비교")

fig_line = go.Figure()
for name in selected_stocks:
    entry = stock_data.get(name)
    if entry is None or entry["history"].empty:
        continue
    close = entry["history"]["Close"].squeeze().dropna()
    if close.empty:
        continue
    normalized = close / float(close.iloc[0]) * 100
    fig_line.add_trace(go.Scatter(x=normalized.index, y=normalized, mode="lines", name=name))

fig_line.update_layout(
    xaxis_title="날짜", yaxis_title="정규화 수익률 (기준=100)",
    height=450, hovermode="x unified",
    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
)
fig_line.add_hline(y=100, line_color="gray", line_dash="dot", line_width=1)
st.plotly_chart(fig_line, use_container_width=True)


# ── OpenDART 공시 정보 ─────────────────────────────────────────────────────────
st.divider()
st.subheader("📋 OpenDART 공시 정보")

dart_tab1, dart_tab2 = st.tabs(["종목별 최근 공시", "전체 최근 공시"])

with dart_tab1:
    dart_stock = st.selectbox("공시 조회 종목", selected_stocks, key="dart_stock_sel")
    stock_code = STOCKS[dart_stock]["stock_code"]

    with st.spinner(f"{dart_stock} 공시 조회 중..."):
        disclosures = load_dart_disclosures(stock_code, dart_days, dart_page_count)

    if disclosures:
        st.markdown(_dart_table(disclosures), unsafe_allow_html=True)
        st.caption(f"최근 {dart_days}일 공시 {len(disclosures)}건 | 출처: OpenDART")
    else:
        st.info(f"최근 {dart_days}일간 {dart_stock}의 공시가 없습니다.")

with dart_tab2:
    # 선택된 종목들의 공시만 필터링
    selected_codes = {STOCKS[n]["stock_code"] for n in selected_stocks}

    with st.spinner("전체 공시 조회 중..."):
        all_disclosures = load_all_disclosures(dart_days, dart_page_count)

    filtered = [d for d in all_disclosures if d.get("stock_code") in selected_codes]

    if filtered:
        st.markdown(_dart_table(filtered, show_corp=True), unsafe_allow_html=True)
        st.caption(f"최근 {dart_days}일 선택 종목 공시 {len(filtered)}건 | 출처: OpenDART")
    else:
        st.info(f"최근 {dart_days}일간 선택 종목의 공시가 없습니다.")


st.divider()
st.caption(
    f"마지막 업데이트: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} "
    "| 주가: Yahoo Finance | 공시: OpenDART(금융감독원)"
)


# ── GPT 챗봇 ──────────────────────────────────────────────────────────────────
st.divider()
st.subheader("🤖 AI 주식 분석 챗봇")
st.caption("현재 대시보드의 주가 데이터를 기반으로 gpt-4o-mini가 답변합니다.")

if not openai_api_key:
    st.info("사이드바에 OpenAI API Key를 입력하면 챗봇을 사용할 수 있습니다.")
else:
    # 주가 컨텍스트 생성
    def build_stock_context() -> str:
        lines = [f"오늘 날짜: {datetime.now().strftime('%Y-%m-%d')}"]
        lines.append(f"조회 기간: {selected_period_label}\n")
        lines.append("=== 종목 현황 ===")
        for row in summary_rows:
            lines.append(
                f"- {row['종목']}: 현재가 {row['현재가']}원, "
                f"전일비 {row['전일비']}원 ({row['등락률(%)']}), "
                f"52주최고 {row['52주 최고']}원, "
                f"최고가괴리율 {row['최고가 괴리율(%)']}, "
                f"52주최저 {row['52주 최저']}원"
            )
        return "\n".join(lines)

    SYSTEM_PROMPT = """당신은 국내 주식 전문 AI 분석가입니다.
사용자가 제공한 실시간 주가 데이터를 바탕으로 분석하고 답변하세요.
- 데이터에 없는 내용은 추측하지 말고 모른다고 하세요.
- 투자 권유는 하지 말고 객관적인 분석만 제공하세요.
- 한국어로 간결하게 답변하세요."""

    # 세션 채팅 히스토리 초기화
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []

    # 채팅 히스토리 출력
    chat_container = st.container(height=420)
    with chat_container:
        if not st.session_state.chat_messages:
            st.markdown(
                "<div style='text-align:center;color:#aaa;margin-top:160px;'>주식 데이터에 대해 무엇이든 물어보세요 💬</div>",
                unsafe_allow_html=True,
            )
        for msg in st.session_state.chat_messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

    # 입력창
    col_input, col_clear = st.columns([9, 1])
    with col_clear:
        if st.button("초기화", use_container_width=True):
            st.session_state.chat_messages = []
            st.rerun()

    if prompt := st.chat_input("예) SK하이닉스 최근 흐름 분석해줘"):
        # 사용자 메시지 저장 및 표시
        st.session_state.chat_messages.append({"role": "user", "content": prompt})
        with chat_container:
            with st.chat_message("user"):
                st.markdown(prompt)

        # GPT 호출
        try:
            client = OpenAI(api_key=openai_api_key)
            stock_ctx = build_stock_context()
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"[현재 주가 데이터]\n{stock_ctx}"},
                {"role": "assistant", "content": "네, 데이터를 확인했습니다. 무엇이든 물어보세요!"},
            ]
            for m in st.session_state.chat_messages[:-1]:  # 히스토리 포함 (마지막 제외)
                messages.append(m)
            messages.append({"role": "user", "content": prompt})

            with chat_container:
                with st.chat_message("assistant"):
                    response_box = st.empty()
                    full_response = ""
                    stream = client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=messages,
                        stream=True,
                        max_tokens=1024,
                        temperature=0.7,
                    )
                    for chunk in stream:
                        delta = chunk.choices[0].delta.content or ""
                        full_response += delta
                        response_box.markdown(full_response + "▌")
                    response_box.markdown(full_response)

            st.session_state.chat_messages.append(
                {"role": "assistant", "content": full_response}
            )

        except Exception as e:
            st.error(f"API 오류: {e}")
