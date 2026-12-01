# RSI 테스트 , Bithumb.get_latest_two_rsi 메서드 작동을 test 한다.

from util.bithumb import Bithumb
from const.bithumb_consts import Consts
import pandas as pd

def test_rsi():
    """
    Bithumb.get_latest_rsi() 메서드를 테스트합니다.
    최근 5개의 30분봉 RSI 데이터를 조회하고 결과를 출력합니다.
    """
    print("=" * 80)
    print("RSI 지표 테스트 시작")
    print("=" * 80)
    print()
    
    try:
        # RSI 데이터 조회
        print("📊 최근 5개의 30분봉 RSI 데이터를 조회합니다...")
        rsi_df = Bithumb.get_latest_rsi(16,16)

        print(f"✅ RSI 데이터 조회 성공!")
        print(f"📈 RSI 매수 신호 임계값: {Consts.RSI_BID_SIGNAL}")
        print()
        
        # 데이터프레임 출력 옵션 설정
        pd.set_option('display.max_columns', None)
        pd.set_option('display.width', None)
        pd.set_option('display.max_colwidth', None)
        
        # 전체 데이터 출력
        print("-" * 80)
        print("전체 데이터:")
        print("-" * 80)
        print(rsi_df)
        print()
        
        # 주요 정보만 출력
        print("-" * 80)
        print("주요 RSI 정보:")
        print("-" * 80)
        for idx, row in rsi_df.iterrows():
            print(f"시간: {row['open_date']}")
            print(f"  종가: {row['close_price']:,.0f} KRW")
            print(f"  RSI: {row['RSI']:.2f}")
            print(f"  신호: {row['RSI_sign']}")
            print()
        
        # RSI 변화 분석
        if len(rsi_df) >= 2:
            rsi_prev = rsi_df.iloc[-2]['RSI']
            rsi_curr = rsi_df.iloc[-1]['RSI']
            rsi_change = rsi_curr - rsi_prev
            
            print("-" * 80)
            print("RSI 변화 분석:")
            print("-" * 80)
            print(f"이전 RSI: {rsi_prev:.2f}")
            print(f"현재 RSI: {rsi_curr:.2f}")
            print(f"변화량: {rsi_change:+.2f}")
            
            if rsi_change > 0:
                print("📈 RSI 상승 중 (상승 모멘텀)")
            elif rsi_change < 0:
                print("📉 RSI 하락 중 (하락 모멘텀)")
            else:
                print("➡️ RSI 변화 없음")
            print()
            
            # 매수 조건 체크
            print("-" * 80)
            print("매수 조건 체크:")
            print("-" * 80)
            rsi_condition = rsi_curr <= Consts.RSI_BID_SIGNAL
            print(f"RSI 매수 조건 (RSI({rsi_curr:.2f}) <= {Consts.RSI_BID_SIGNAL}): {rsi_condition}")
            
            if rsi_condition:
                print("✅ RSI 매수 조건 충족! (과매도 상태)")
            else:
                print("❌ RSI 매수 조건 미충족")
            print()
        
        print("=" * 80)
        print("RSI 지표 테스트 완료")
        print("=" * 80)
        
    except Exception as e:
        print(f"❌ 오류 발생: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_rsi()
