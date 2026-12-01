import sys
import os

# 프로젝트 루트 디렉토리를 Python 경로에 추가
sys.path.append(os.path.dirname(os.path.abspath(os.path.dirname(__file__))))

from util.bithumb import Bithumb
from const.market import Market
from const.bithumb_consts import Consts



def main():
    print("=== Bithumb.get_total_bid_amount 실행 시작 ===")
    
    # 파라미터 설정
    target_market = Market.KRW_USDT

    print(f"조회 대상 마켓: {target_market}")
    try:
        # 함수 실행
        result = Bithumb.get_pending_bid_amount(target_market)
        
        # 결과 출력
        print(f"대기 중 매수 금액 (Pending Bid Amount): {result} 원")
        
    except Exception as e:
        print(f"❌ 실행 중 오류 발생: {str(e)}")
        import traceback
        traceback.print_exc()

    # Bithumb.get_balance 실행
    try:
        # 함수 실행
        result = Bithumb.get_balance("XRP")        
        # 결과 출력
        print(f"XRP 잔고: {result}")
        
    except Exception as e:
        print(f"❌ 실행 중 오류 발생: {str(e)}")
        import traceback
        traceback.print_exc()

    try:
        # 함수 실행
        result = Bithumb.get_balance("KRW")        
        # 결과 출력
        print(f"KRW 잔고: {result}")
        
    except Exception as e:
        print(f"❌ 실행 중 오류 발생: {str(e)}")
        import traceback
        traceback.print_exc()


    try:
        # 현재 테더의 CCI를 조회 (최근 5개)
        cciDf = Bithumb.get_latest_cci()
        # CCI 데이터프레임 출력 
        print(cciDf)
        # 매수타이밍 인지 확인 (CCI <= -150일 때 매수)
        buyCondition = cciDf["CCI"].iloc[-1] <= Consts.CCI_SIGNAL
        
        print(f"LAST CCI: {cciDf['CCI'].iloc[-1]}")
        # print(f"cciDf[CCI].iloc[-2]: {cciDf['CCI'].iloc[-2]}")
        # print(f"cciDf[CCI].iloc[-1]: {cciDf['CCI'].iloc[-1]}") 
        # print(f"cciDf[CCI_sign].iloc[-1]: {cciDf['CCI_sign'].iloc[-1]}")           
        print(f"매수조건 (CCI <= {Consts.CCI_SIGNAL}): {buyCondition}")

    except Exception as e:
        print(f"❌ 실행 중 오류 발생: {str(e)}")
        import traceback
        traceback.print_exc()


    try:
        # 함수 실행
        result = Bithumb.get_total_holding_asset(target_market)        
        # 결과 출력
        print(f"총 보유자산(KRW + USDT): {result}")
        
    except Exception as e:
        print(f"❌ 실행 중 오류 발생: {str(e)}")
        import traceback
        traceback.print_exc()

    print("=== 실행 완료 ===")

if __name__ == "__main__":
    main()
