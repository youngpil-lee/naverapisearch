import streamlit as st
import pandas as pd
import requests
import json
import os
from datetime import datetime
from dateutil.relativedelta import relativedelta
import plotly.express as px
import plotly.graph_objects as go
import koreanize_matplotlib
import urllib.request
import math
from dotenv import load_dotenv

# 환경변수 로드
load_dotenv()
CLIENT_ID = os.getenv("NAVER_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("NAVER_CLIENT_SECRET", "")

st.set_page_config(page_title="네이버 쇼핑 트렌드 대시보드", layout="wide")

# 프리미엄 디자인을 위한 Custom CSS
st.markdown("""
    <style>
    @import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');
    
    * {
        font-family: 'Pretendard', sans-serif !important;
    }
    
    .main {
        background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
    }
    
    [data-testid="stSidebar"] {
        background-color: #ffffff;
        border-right: 1px solid #e0e0e0;
    }
    
    .stButton>button {
        width: 100%;
        border-radius: 8px;
        background-color: #03c75a;
        color: white;
        font-weight: 600;
        border: none;
        padding: 0.6rem 1rem;
        transition: all 0.3s ease;
    }
    
    .stButton>button:hover {
        background-color: #02b350;
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(3, 199, 90, 0.2);
    }
    
    .stTabs [data-baseweb="tab-list"] {
        gap: 24px;
        background-color: transparent;
    }
    
    .stTabs [data-baseweb="tab"] {
        height: 50px;
        background-color: transparent;
        border-radius: 4px;
        color: #495057;
        font-weight: 500;
    }
    
    .stTabs [aria-selected="true"] {
        color: #03c75a !important;
        font-weight: 700 !important;
    }
    
    .metric-card {
        background: rgba(255, 255, 255, 0.7);
        backdrop-filter: blur(10px);
        border-radius: 12px;
        padding: 20px;
        border: 1px solid rgba(255, 255, 255, 0.3);
        box-shadow: 0 8px 32px 0 rgba(31, 38, 135, 0.07);
    }
    
    h1, h2, h3 {
        color: #212529;
    }
    </style>
    """, unsafe_allow_html=True)

# 사이드바 설정
st.sidebar.title("검색 조건 설정")
end_date_default = datetime.now().date()
start_date_default = end_date_default - relativedelta(years=1)

start_date = st.sidebar.date_input("시작일", value=start_date_default)
end_date = st.sidebar.date_input("종료일", value=end_date_default)

keywords_input = st.sidebar.text_input("트렌드 비교 키워드 (쉼표로 구분)", value="노트북,아이패드")
search_button = st.sidebar.button("데이터 조회 및 분석")

@st.cache_data(show_spinner="검색 트렌드 데이터 수집 중…")
def fetch_trend_data(start, end, keywords_str):
    if not CLIENT_ID or not CLIENT_SECRET:
        return None, "API Key가 설정되지 않았습니다."
        
    keyword_list = [k.strip() for k in keywords_str.split(",") if k.strip()]
    if not keyword_list:
        return None, "키워드를 하나 이상 입력해주세요."
        
    start_str = start.strftime("%Y-%m-%d")
    end_str = end.strftime("%Y-%m-%d")
    
    # 통합 검색어 트렌드 API 형식에 맞게 변환 (keywordGroups)
    keyword_groups = [{"groupName": kw, "keywords": [kw]} for kw in keyword_list[:5]] 
    
    body = {
        "startDate": start_str,
        "endDate": end_str,
        "timeUnit": "date",
        "keywordGroups": keyword_groups
    }
    
    url = "https://openapi.naver.com/v1/datalab/search"
    headers = {
        "X-Naver-Client-Id": CLIENT_ID,
        "X-Naver-Client-Secret": CLIENT_SECRET,
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.post(url, headers=headers, json=body)
        response.raise_for_status()
        data = response.json()
        
        # 데이터프레임 변환
        all_data = []
        for result in data.get('results', []):
            title = result['title']
            for item in result['data']:
                all_data.append({
                    "날짜": item['period'],
                    "키워드": title,
                    "클릭비율": item['ratio'] # 검색 데이터에서도 키워드 검색량 상대적 비율임
                })
        
        if not all_data:
            return pd.DataFrame(), "결과 데이터가 없습니다."
            
        df = pd.DataFrame(all_data)
        df['날짜'] = pd.to_datetime(df['날짜'])
        return df, "success"
    except Exception as e:
        return None, f"API 호출 오류: {str(e)}"

def format_html_text(text):
    return text.replace("<b>", "").replace("</b>", "").replace("&quot;", "\"").replace("&amp;", "&")

@st.cache_data(show_spinner="검색 결과 수집 중…")
def fetch_search_items(query, api_type, start=1, display=10):
    if not CLIENT_ID or not CLIENT_SECRET:
        return [], 0
    
    url = f"https://openapi.naver.com/v1/search/{api_type}.json"
    headers = {
        "X-Naver-Client-Id": CLIENT_ID,
        "X-Naver-Client-Secret": CLIENT_SECRET,
    }
    params = {
        "query": query,
        "display": display,
        "start": start,
        "sort": "sim"
    }
    try:
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()
        data = response.json()
        return data.get('items', []), data.get('total', 0)
    except Exception as e:
        st.error(f"검색 API 호출 오류: {str(e)}")
        return [], 0

@st.cache_data(show_spinner="상세 데이터 수집 중…")
def fetch_deep_trend(start, end, kw, dim):
    if not CLIENT_ID or not CLIENT_SECRET: return pd.DataFrame()
    url = "https://openapi.naver.com/v1/datalab/search"
    headers = {"X-Naver-Client-Id": CLIENT_ID, "X-Naver-Client-Secret": CLIENT_SECRET, "Content-Type": "application/json"}
    
    # 성별/기기별 데이터를 위해 keywordGroups 구성
    body = {
        "startDate": start.strftime("%Y-%m-%d"),
        "endDate": end.strftime("%Y-%m-%d"),
        "timeUnit": "date",
        "keywordGroups": [{"groupName": kw, "keywords": [kw]}]
    }
    
    # 필터 적용
    if dim == "device":
        # 기기별 비교를 위해 두 번 호출 또는 API 구조에 맞게 처리
        # 통합 검색 API는 필터를 걸어서 호출해야 하므로, 각 그룹별 결과를 위해 로직 변경
        results = []
        for device in ['pc', 'mo']:
            body['device'] = device
            res = requests.post(url, headers=headers, json=body)
            if res.status_code == 200:
                data = res.json().get('results', [])
                for item in data[0].get('data', []):
                    results.append({"날짜": item['period'], "그룹": device, "클릭비율": item['ratio']})
        return pd.DataFrame(results)
    
    elif dim == "gender":
        results = []
        for gender in ['m', 'f']:
            body['gender'] = gender
            res = requests.post(url, headers=headers, json=body)
            if res.status_code == 200:
                data = res.json().get('results', [])
                for item in data[0].get('data', []):
                    results.append({"날짜": item['period'], "그룹": gender, "클릭비율": item['ratio']})
        return pd.DataFrame(results)
        
    return pd.DataFrame()

# 메인 화면 구성
st.title("네이버 쇼핑 트렌드 대시보드")
tab1, tab2, tab3 = st.tabs(["📊 쇼핑 트렌드 EDA", "📈 트렌드 시각화 차트", "🔎 연관 검색 결과"])

if search_button or "trend_df" in st.session_state:
    if search_button:
        df, msg = fetch_trend_data(start_date, end_date, keywords_input)
        if df is not None:
            if df.empty:
                st.warning("수집된 데이터가 없습니다. 키워드를 확인해주세요.")
            else:
                st.session_state["trend_df"] = df
                st.session_state["keywords"] = keywords_input
        else:
            st.error(f"데이터 수집 실패: {msg}")
            
    if "trend_df" in st.session_state and not st.session_state["trend_df"].empty:
        df = st.session_state["trend_df"]
        keywords_str = st.session_state["keywords"]
        
        # Tab 1: EDA
        with tab1:
            st.header("기초 탐색적 데이터 분석 (EDA)")
            col1, col2 = st.columns(2)
            with col1:
                st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                st.subheader("1. 데이터 원본 일부 보기")
                st.dataframe(df.head(), use_container_width=True)
                st.markdown('</div>', unsafe_allow_html=True)
            with col2:
                st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                st.subheader("2. 기술 통계량 산출")
                desc_df = df.groupby('키워드')['클릭비율'].describe().reset_index()
                st.dataframe(desc_df, use_container_width=True)
                st.markdown('</div>', unsafe_allow_html=True)
            
            st.markdown('<br>', unsafe_allow_html=True)
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            st.subheader("3. 키워드별 누적/평균 클릭량 집계표")
            agg_df = df.groupby('키워드')['클릭비율'].agg(['sum', 'mean', 'max', 'min']).reset_index()
            agg_df.columns = ['키워드', '누적합계', '평균', '최댓값', '최솟값']
            st.dataframe(agg_df, use_container_width=True)
            st.markdown('</div>', unsafe_allow_html=True)
            
            col_chart1, col_chart2 = st.columns(2)
            with col_chart1:
                st.subheader("4. 키워드별 일간 분포 (Box Plot)")
                fig_box = px.box(df, x="키워드", y="클릭비율", color="키워드", 
                                 title="클릭비율 분포 및 이상치",
                                 color_discrete_sequence=px.colors.qualitative.Pastel)
                fig_box.update_layout(template="simple_white", plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)')
                st.plotly_chart(fig_box, use_container_width=True)
            
            with col_chart2:
                st.subheader("5. 키워드 간 상관관계 (Heatmap)")
                pivot_df = df.pivot(index='날짜', columns='키워드', values='클릭비율').fillna(0)
                if len(pivot_df.columns) > 1:
                    corr = pivot_df.corr()
                    fig_heat = px.imshow(corr, text_auto=True, title="검색 키워드 간 상관성", 
                                         color_continuous_scale='GnBu')
                    fig_heat.update_layout(template="simple_white", plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)')
                    st.plotly_chart(fig_heat, use_container_width=True)
                else:
                    st.info("상관관계를 분석하려면 키워드가 2개 이상 필요합니다.")

        # Tab 2: 시각화
        with tab2:
            st.header("트렌드 비교 시각화 (Plotly)")
            
            st.subheader("1. 종합 일자별 트렌드 흐름 (Line Chart)")
            fig_line = px.line(df, x="날짜", y="클릭비율", color="키워드", 
                               title="일자별 쇼핑 트렌드 비율 추이",
                               color_discrete_sequence=px.colors.qualitative.Bold)
            fig_line.update_layout(
                template="simple_white",
                plot_bgcolor='rgba(0,0,0,0)',
                paper_bgcolor='rgba(0,0,0,0)',
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            fig_line.update_xaxes(
                rangeslider_visible=True,
                rangeselector=dict(
                    buttons=list([
                        dict(count=1, label="1m", step="month", stepmode="backward"),
                        dict(count=6, label="6m", step="month", stepmode="backward"),
                        dict(count=1, label="YTD", step="year", stepmode="todate"),
                        dict(count=1, label="1y", step="year", stepmode="backward"),
                        dict(step="all")
                    ])
                )
            )
            st.plotly_chart(fig_line, use_container_width=True)
            
            st.divider()
            st.subheader("💡 특정 키워드의 심층 트렌드 분석")
            keyword_list = [k.strip() for k in keywords_str.split(",") if k.strip()]
            target_kw = st.selectbox("분석할 핵심 키워드 선택", keyword_list)
            
            df_device = fetch_deep_trend(start_date, end_date, target_kw, "device")
            df_gender = fetch_deep_trend(start_date, end_date, target_kw, "gender")
            
            col_v1, col_v2 = st.columns(2)
            with col_v1:
                st.subheader("2. 기기별(PC/모바일) 트렌드 비교 (Bar Chart)")
                if not df_device.empty:
                    df_device['그룹'] = df_device['그룹'].map({'pc': 'PC', 'mo': '모바일'}).fillna(df_device['그룹'])
                    fig_bar = px.bar(df_device, x="날짜", y="클릭비율", color="그룹", barmode='group', title=f"[{target_kw}] 기기별 클릭 추세")
                    fig_bar.update_layout(xaxis_title="날짜", yaxis_title="클릭비율")
                    st.plotly_chart(fig_bar, use_container_width=True)
                else:
                    st.info("해당 키워드의 기기별 데이터가 부족합니다.")
            
            with col_v2:
                st.subheader("3. 성별 검색 분포 (Pie Chart)")
                if not df_gender.empty:
                    df_gender['그룹'] = df_gender['그룹'].map({'m': '남성', 'f': '여성'}).fillna(df_gender['그룹'])
                    gender_agg = df_gender.groupby('그룹')['클릭비율'].sum().reset_index()
                    fig_pie = px.pie(gender_agg, names="그룹", values="클릭비율", title=f"[{target_kw}] 전체 기간 성별 점유율", hole=0.4)
                    st.plotly_chart(fig_pie, use_container_width=True)
                else:
                    st.info("해당 키워드의 성별 데이터가 부족합니다.")
                
            col_v3, col_v4 = st.columns(2)
            with col_v3:
                st.subheader("4. 요일별 트렌드 평균 (Polar Chart)")
                df['요일'] = df['날짜'].dt.day_name()
                # 월~일 순서 정렬
                day_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
                day_agg = df.groupby(['키워드', '요일'])['클릭비율'].mean().reset_index()
                
                fig_polar = px.line_polar(day_agg, r='클릭비율', theta='요일', color='키워드', line_close=True,
                                          title="요일별 평균 클릭 추세")
                st.plotly_chart(fig_polar, use_container_width=True)
                
            with col_v4:
                st.subheader("5. 월간 이동 평균 추세 (Moving Average)")
                pivot_df_ma = df.pivot(index='날짜', columns='키워드', values='클릭비율').fillna(0)
                ma_df = pivot_df_ma.rolling(window=30, min_periods=1).mean().reset_index()
                ma_melt = ma_df.melt(id_vars=['날짜'], value_name='30일 이동평균')
                fig_ma = px.line(ma_melt, x='날짜', y='30일 이동평균', color='키워드', title="30일 이동 평균선")
                st.plotly_chart(fig_ma, use_container_width=True)

        # Tab 3: 검색 API
        with tab3:
            st.header("연관 검색 결과")
            search_query = st.text_input("검색할 키워드를 입력하세요 (API 대상)", value=keywords_str.split(",")[0].strip())
            search_target = st.selectbox("검색 대상", ["shop", "news", "blog", "cafearticle"], format_func=lambda x: {"shop":"쇼핑", "news":"뉴스", "blog":"블로그", "cafearticle":"카페"}[x])
            
            # 페이지네이션 상태 관리 (검색어나 대상이 바뀌면 1페이지로 리셋)
            if "last_query" not in st.session_state or st.session_state["last_query"] != (search_query, search_target):
                st.session_state["current_page"] = 1
                st.session_state["last_query"] = (search_query, search_target)
                
            page = st.session_state["current_page"]
            items_per_page = 10
            start_index = (page - 1) * items_per_page + 1
            
            if search_query:
                items, total = fetch_search_items(search_query, search_target, start=start_index, display=items_per_page)
                
                if total > 0:
                    st.write(f"총 {total:,}건의 검색 결과 중 {start_index} - {start_index + len(items) - 1}건 표시")
                    
                    for item in items:
                        title = format_html_text(item.get('title', '제목 없음'))
                        link = item.get('link', '#')
                        
                        if search_target == "news":
                            pubDate = item.get('pubDate', '')
                            desc = format_html_text(item.get('description', ''))
                            st.markdown(f"**[{title}]({link})** | {pubDate}")
                            st.caption(desc)
                        elif search_target == "shop":
                            lprice = item.get('lprice', '0')
                            mall = item.get('mallName', '알수없음')
                            st.markdown(f"**[{title}]({link})** | {int(lprice):,}원 | {mall}")
                        elif search_target in ["blog", "cafearticle"]:
                            pdate = item.get('postdate', '')
                            desc = format_html_text(item.get('description', ''))
                            st.markdown(f"**[{title}]({link})** | 작성일: {pdate}")
                            st.caption(desc)
                        st.markdown("---")
                    
                    # 페이징 버튼
                    total_pages = min(100, math.ceil(total / items_per_page)) # 최대 1000건(100페이지) 제한 네이버 API
                    col_p1, col_p2, col_p3 = st.columns([1, 2, 1])
                    with col_p1:
                        if page > 1:
                            if st.button("⬅️ 이전 페이지"):
                                st.session_state["current_page"] -= 1
                                st.rerun()
                    with col_p2:
                        page_selected = st.selectbox("페이지 이동", range(1, total_pages + 1), index=page-1)
                        if page_selected != page:
                            st.session_state["current_page"] = page_selected
                            st.rerun()
                    with col_p3:
                        if page < total_pages:
                            if st.button("다음 페이지 ➡️"):
                                st.session_state["current_page"] += 1
                                st.rerun()
                else:
                    st.info("검색 결과가 없습니다.")
else:
    st.info("👈 좌측 사이드바에서 조건을 설정하고 '데이터 조회 및 분석' 버튼을 눌러주세요.")
