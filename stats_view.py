import streamlit as st
import pandas as pd
import altair as alt
from util.dbutil import DBUtil

# 페이지 기본 설정
st.set_page_config(
    page_title="자동매매 통계 뷰어",
    page_icon="📈",
    layout="wide"
)

# DB 유틸리티 초기화
db = DBUtil()

def load_data(year, month=None):
    """DB에서 데이터를 가져와 DataFrame으로 변환합니다."""
    data = db.select_stats(year, month)
    
    # 컬럼 정의 (dbutil.py의 create table 순서 참고)
    columns = [
        'year', 'month', 'day', 
        'balance', 'remaining_buy', 'executed_buy', 
        'total_buy', 'remaining_sell', 'assets', 'created_at'
    ]
    
    if not data:
        return pd.DataFrame(columns=columns)
        
    df = pd.DataFrame(data, columns=columns)
    
    # 숫자형 데이터 변환
    numeric_cols = ['balance', 'remaining_buy', 'executed_buy', 'total_buy', 'remaining_sell', 'assets']
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        
    return df

def main():
    # 모바일에서 타이틀이 화면 폭을 채우도록 CSS 추가
    st.markdown("""
        <style>
        h1 {
            font-size: clamp(1.5rem, 5vw, 2.5rem) !important;
            line-height: 1.2 !important;
        }
        @media (max-width: 768px) {
            h1 {
                font-size: clamp(1.3rem, 7vw, 2rem) !important;
                word-break: keep-all !important;
            }
        }
        </style>
    """, unsafe_allow_html=True)
    
    st.title("🤖 자동매매 트레이딩 통계")
    st.markdown("---")

    # 사이드바: 설정 영역
    st.sidebar.header("📅 조회 기간 설정")
    
    # 1. 년도 선택
    available_years = db.get_available_years()
    
    if not available_years:
        st.warning("데이터베이스에 저장된 통계 데이터가 없습니다.")
        return

    selected_year = st.sidebar.selectbox(
        "년도 선택",
        available_years,
        index=0
    )

    # ==========================================
    # 1. 연간 통계 (월별 데이터)
    # ==========================================
    st.subheader(f"📊 {selected_year}년 월별 통계")
    
    # 데이터 로드 (월별 마지막 날짜 기준)
    df_year = load_data(selected_year)
    
    if not df_year.empty:
        # 데이터 전처리: month를 인덱스로, 정렬
        df_year['month_int'] = df_year['month'].astype(int)
        df_year = df_year.sort_values('month_int')
        
        # 탭으로 그래프 구분
        tab1, tab2 = st.tabs(["💰 자산 추이", "📉 매수/매도 현황"])
        
        with tab1:
            st.markdown("##### 월별 자산(Total Assets) 변동")
            # Altair 라인 차트로 변경 (툴팁 포맷팅을 위해)
            # 라인과 포인트를 별도 레이어로 표시
            base_year = alt.Chart(df_year).encode(
                x=alt.X('month:N', title='Month'),
                y=alt.Y('assets:Q', 
                    title='Total Assets (KRW)',
                    scale=alt.Scale(nice=False),
                    axis=alt.Axis(tickCount=20, format=',.0f')
                ),
                tooltip=['month', alt.Tooltip('assets', format=',.0f', title='Total Assets')]
            )
            
            # 호버 선택 정의
            hover = alt.selection_point(on='mouseover', nearest=True, empty=False)
            
            line_year = base_year.mark_line(color='#2ecc71')
            points_year = base_year.mark_point(color='#2ecc71', filled=True, shape='circle').encode(
                size=alt.condition(hover, alt.value(120), alt.value(60))
            ).add_params(hover)
            chart_year_line = line_year + points_year
            st.altair_chart(chart_year_line, use_container_width=True)
            
        with tab2:
            st.markdown("##### 월별 잔고/체결/미체결/미체결(매도)")
            # Altair를 이용한 그룹형 바 차트 (툴팁 포맷팅 적용)
            # 데이터 변환 (Wide -> Long)
            df_melted_year = df_year.melt(
                id_vars=['month'], 
                value_vars=['balance', 'executed_buy', 'remaining_buy', 'remaining_sell'],
                var_name='Category', 
                value_name='Value'
            )
            
            # Category 명시적 정렬 순서 정의
            sort_order = ['balance', 'executed_buy', 'remaining_buy', 'remaining_sell']
            
            # 한글 레이블 매핑
            label_mapping = {
                'balance': '잔고',
                'executed_buy': '매수 체결',
                'remaining_buy': '매수 미체결',
                'remaining_sell': '매도 미체결'
            }
            df_melted_year['Category_KR'] = df_melted_year['Category'].map(label_mapping)
            sort_order_kr = [label_mapping[cat] for cat in sort_order]

            chart_year = alt.Chart(df_melted_year).mark_bar().encode(
                x=alt.X('month:N', title='Month'),
                y=alt.Y('Value:Q', 
                    title='Amount (KRW)',
                    scale=alt.Scale(nice=False),
                    axis=alt.Axis(tickCount=20, format=',.0f')
                ),
                color=alt.Color('Category_KR:N', 
                    scale=alt.Scale(
                        domain=sort_order_kr,
                        range=['#2ecc71', '#f1c40f', '#9b59b6', '#e74c3c']
                    ),
                    legend=alt.Legend(title="구분")
                ),
                xOffset=alt.XOffset('Category_KR:N', sort=sort_order_kr), 
                tooltip=['month', 'Category_KR', alt.Tooltip('Value', format=',.0f', title='Amount')]
            )
            st.altair_chart(chart_year, use_container_width=True)
    else:
        st.info(f"{selected_year}년 데이터가 없습니다.")

    st.markdown("---")

    # ==========================================
    # 2. 월간 통계 (일별 데이터)
    # ==========================================
    
    # 월 선택 콤보박스 (1~12월)
    months = [str(i).zfill(2) for i in range(1, 13)]
    
    # 현재 데이터가 있는 월을 기본값으로 하려 했으나, 
    # UX상 사용자가 명시적으로 선택하는게 나을 수 있음.
    # 하지만 편의를 위해 연간 데이터가 있다면 첫번째 월을 기본값으로? 
    # 그냥 1월부터 보여주거나, selectbox 기본 동작 이용.
    
    selected_month = st.sidebar.selectbox(
        "월 선택",
        months,
        index=0 
    )

    st.subheader(f"📅 {selected_year}년 {selected_month}월 일별 통계")

    # 데이터 로드 (일별 데이터)
    df_month = load_data(selected_year, selected_month)

    if not df_month.empty:
        # 일(day) 정렬
        df_month['day_int'] = df_month['day'].astype(int)
        df_month = df_month.sort_values('day_int')
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("##### 📈 일별 자산(Total Assets) 변동")
            # Altair 라인 차트로 변경 (툴팁 포맷팅을 위해)
            # 라인과 포인트를 별도 레이어로 표시
            base_month = alt.Chart(df_month).encode(
                x=alt.X('day:N', title='Day'),
                y=alt.Y('assets:Q', 
                    title='Total Assets (KRW)',
                    scale=alt.Scale(nice=False),
                    axis=alt.Axis(tickCount=20, format=',.0f')
                ),
                tooltip=['day', alt.Tooltip('assets', format=',.0f', title='Total Assets')]
            )
            
            # 호버 선택 정의
            hover = alt.selection_point(on='mouseover', nearest=True, empty=False)
            
            line_month = base_month.mark_line(color='#2ecc71')
            points_month = base_month.mark_point(color='#2ecc71', filled=True, shape='circle').encode(
                size=alt.condition(hover, alt.value(120), alt.value(60))
            ).add_params(hover)
            chart_month_line = line_month + points_month
            st.altair_chart(chart_month_line, use_container_width=True)
            
        with col2:
            st.markdown("##### 📊 일별 매수/매도 현황")
            # Altair를 이용한 스택형 바 차트 (툴팁 포맷팅 적용)
            # 데이터 변환 (Wide -> Long)
            df_melted_month = df_month.melt(
                id_vars=['day'],
                value_vars=['balance', 'executed_buy', 'remaining_buy', 'remaining_sell'],
                var_name='Category',
                value_name='Value'
            )

            # 한글 레이블 매핑
            label_mapping = {
                'balance': '잔고',
                'executed_buy': '매수 체결',
                'remaining_buy': '매수 미체결',
                'remaining_sell': '매도 미체결'
            }
            df_melted_month['Category_KR'] = df_melted_month['Category'].map(label_mapping)
            sort_order_kr = ['잔고', '매수 체결', '매수 미체결', '매도 미체결']

            chart_month = alt.Chart(df_melted_month).mark_bar().encode(
                x=alt.X('day:N', title='Day'),
                y=alt.Y('Value:Q', 
                    title='Amount (KRW)',
                    scale=alt.Scale(nice=False),
                    axis=alt.Axis(tickCount=20, format=',.0f')
                ),
                color=alt.Color('Category_KR:N',
                    scale=alt.Scale(
                        domain=sort_order_kr,
                        range=['#2ecc71', '#f1c40f', '#9b59b6', '#e74c3c']
                    ),
                    legend=alt.Legend(title="구분")
                ),
                order=alt.Order('Category_KR:N', sort='descending'), # 스택 순서를 값 크기가 아닌 카테고리 고정 순서로 하려면 sort=sort_order 사용
                tooltip=['day', 'Category_KR', alt.Tooltip('Value', format=',.0f', title='Amount')]
            )
            
            st.altair_chart(chart_month, use_container_width=True)
            
        # 상세 데이터 테이블 표시 (옵션 - 접을 수 있게)
        with st.expander("상세 데이터 표 보기"):
            display_cols = ['day', 'assets', 'balance', 'total_buy', 'executed_buy', 'remaining_buy', 'remaining_sell']
            st.dataframe(df_month[display_cols].set_index('day'), use_container_width=True)
            
    else:
        st.info(f"{selected_year}년 {selected_month}월 데이터가 없습니다.")

if __name__ == "__main__":
    main()
