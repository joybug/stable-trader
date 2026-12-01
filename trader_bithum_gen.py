import time
import os
import datetime
import asyncio
import logging
from util.utils import Utils
from util.bithumb import Bithumb
from apscheduler.schedulers.background import BackgroundScheduler
from const.market import Market
from const.bithumb_consts import Consts
from util.dbutil import DBUtil
from vo.order import OrderVO

# ============================================================================
# 로깅(기록) 설정
# ============================================================================
# 프로그램 실행 중 발생하는 모든 거래 정보와 에러를 파일(.log)과 화면에 기록합니다.
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',  # 시간-로그등급-메시지 형식으로 기록
    handlers=[
        logging.FileHandler('bithum_order.log'),  # backtest_order.log 파일에 저장
        logging.StreamHandler()  # 동시에 화면에도 출력
    ]
)
logger = logging.getLogger(__name__)

# ============================================================================
# 전략: 급등 타이밍 (Soar Strategy)
# 타임프레임: 30분봉
# 지표: MA(5,20,50), CCI(14, 과매수 100), MACD(12,26,9), RSI(14)
# ============================================================================

# DBUtil 클래스의 인스턴스를 생성
dbutil = DBUtil() 
market = Market.KRW_USDT

#매도 로직
def transition_ask():
    try:
        Consts.refresh()
        
        logger.info(f"Consts.CIRCUIT_BREAKER: {Consts.CIRCUIT_BREAKER}")
        
        if Consts.CIRCUIT_BREAKER:
            logger.info("Circuit Breaker activated. Skipping ask examination.")
            # asyncio.run(Utils.send_telegram(Consts,f"[transition_ask] Circuit Breaker activated. Skipping ask examination."))
            return        

        logger.info(f"Consts.USE_AVG_PRICE: {Consts.USE_AVG_PRICE}")
        logger.info(f"Consts.PROFIT: {Consts.PROFIT}")
        logger.info(f"Consts.RSI_ASK_SIGNAL: {Consts.RSI_ASK_SIGNAL}")   
        
        #현재 테더가격을 조회
        marketVo = Bithumb.get_market_data(market)

        orders = []
        # 평균 매수 가격 사용시 (평균매수가격 기준으로 판단)
        if Consts.USE_AVG_PRICE:     
            #테더평균가격을 조회       
            currency = market.split('-')[1]
            avg_buy_price = Bithumb.get_avg_buy_price(currency)
            logger.info(f"[transition_ask] 테더평균 매수가 : {avg_buy_price}")

            if avg_buy_price + Consts.PROFIT <= marketVo.trade_price:
                #매수주문(side="bid") 중에서 state가 done 인 오더 전체를 조회한다.
                orders = dbutil.select_target_bid_orders()
        else:
            #매수주문(side="bid") 중에서 state가 done 인 오더중에  '오더의price+Consts.PROFIT <= 현재가격' 조건을 만족하는 오더를 조회한다.
            orders = dbutil.select_target_bid_orders(marketVo.trade_price,Consts.PROFIT)

        #orders가 존재하지 않으면 리턴
        if orders == []:
            logger.info("[transition_ask] No target orders found. Skipping ask transition.")
            # asyncio.run(Utils.send_telegram(Consts,f"[transition_ask] No target orders found. Skipping ask transition."))
            return

        soarDf = Bithumb.get_soar_indicators()
        ############################################################################################################################# oversold 전략
        #RSI값으로 추가판단 (Wilder's Smoothing (RMA) 기반 - 빗썸/트레이딩뷰 표준)
        #rsiDf = Bithumb.get_latest_rsi()

        overSoldCondition = ((soarDf["RSI"].iloc[-3] >= Consts.RSI_ASK_SIGNAL) or (soarDf["RSI"].iloc[-2] >= Consts.RSI_ASK_SIGNAL)) and \
					        ((soarDf["RSI"].iloc[-3] >  soarDf["RSI"].iloc[-2]) or (soarDf["RSI"].iloc[-2] >  soarDf["RSI"].iloc[-1]))

        ############################################################################################################################# soar 전략
        # 전략 지표 조회
        latest = soarDf.iloc[-1]
        prev = soarDf.iloc[-2]

        current_price = latest['close_price']
        ma5 = latest['MA5']
        cci = latest['CCI']

        # 매도 조건 검사
        # 1. 30분봉 종가 < MA5 (하향 이탈)
        # 2. CCI < 100 (100선 하향 이탈, 즉 과열 구간 종료)
        
        # 주의: 현재 진행 중인 30분봉(latest)의 종가는 '현재가'로서 변동 중임.
        # 확정된 캔들(prev)로 판단할지, 실시간(latest)으로 판단할지 결정 필요.
        # "종가 기준으로 이탈"은 보통 캔들이 마감되었을 때 확정됨.
        # 따라서 prev(직전 30분봉)가 기준을 깼는지 보거나, 현재가가 기준을 깼는지 봐야 함.
        # 급등주 특성상 실시간 대응이 중요하므로 latest(현재가) 기준으로 판단하되,
        # 너무 잦은 매매를 방지하기 위해 30분 단위 스케줄러 실행 시점(캔들 마감 직전/직후)에 판단.
        
        soarCondition = False

        # 조건 1: MA5 이탈
        if current_price < ma5:
            soarCondition = True
            #reason += f"Price({current_price}) < MA5({ma5:.2f}); "

        # 조건 2: CCI 100 이탈 (이전에는 100 이상이었는데 현재 100 미만으로 떨어짐 -> 더 확실한 하락 반전)
        # 혹은 단순히 현재 CCI가 100 미만이면 급등세가 꺾인 것으로 간주
        if cci < Consts.CCI_BREAK_SIGNAL:
            if not soarCondition: # 이미 MA5로 매도 결정났으면 중복 체크 불필요하지만 로깅용
                pass
            soarCondition = True
            #reason += f"CCI({cci:.2f}) < {Consts.CCI_BREAK_SIGNAL}; "
        ############################################################################################################################# 평가결과
        #logger.info(f"[transition_ask] Oversold RSI DataFrame: {rsiDf}")     
        logger.info(f"[transition_ask] RSI DataFrame: {soarDf["RSI"]}")   
        logger.info(f"[transition_ask] Soar close_price: {current_price}")
        logger.info(f"[transition_ask] Soar ma5: {ma5}")
        logger.info(f"[transition_ask] Soar cci: {cci}")
        logger.info(f"[transition_ask] Oversold RSI condition: {overSoldCondition}")
        logger.info(f"[transition_ask] Soar soarCondition: {soarCondition}")

        if not overSoldCondition:
            logger.info("[transition_ask] Oversold RSI condition not met.")
            # asyncio.run(Utils.send_telegram(Consts,f"[transition_ask] Oversold RSI condition not met."))
        if not soarCondition:
            logger.info("[transition_ask] Soar condition not met.")
            # asyncio.run(Utils.send_telegram(Consts,f"[transition_ask] Soar condition not met."))
        
        if not overSoldCondition and not soarCondition:
            logger.info(f"[transition_ask] Conditions are not met. Skipping ask examination.")
            # asyncio.run(Utils.send_telegram(Consts,f"[transition_ask] Conditions are not met. Skipping ask examination."))   
            return

        target_orders = [OrderVO(*order) for order in orders]

        #루프를 돌면서 매수한 금액 만큼 매도주문을 생성한다.
        for order in target_orders:
            try:
                # 매수한 금액 만큼 매도주문을 생성한다.
                ask_order = Bithumb.ask_order(market, marketVo.trade_price, order.volume)
                # 매도주문을 db에 저장한다.
                dbutil.insert_order(ask_order)
                # print(f"매도주문 생성: {ask_order.__dict__}")
                logger.info(f"매도주문 생성: {ask_order.__dict__}")
                
                # 매도주문이 생성되면 매수주문은 state 값을 sold로 변경한다.
                dbutil.update_order_state(order.uuid, "sold")
                # print(f"매도주문 생성: 가격: {ask_order.price}, 수량: {ask_order.volume}")
                logger.info(f"매도주문 생성: 가격: {ask_order.price}, 수량: {ask_order.volume}")
                
                asyncio.run(Utils.send_telegram(Consts,f"[transition_ask] 매도주문 uuid: {ask_order.uuid}, 가격: {ask_order.price}, 수량: {ask_order.volume}"))

            except Exception as e:
                # print(f"매도주문 생성 실패: {e}")
                logger.error(f"[transition_ask] 매도주문 생성 실패: {e}")
                asyncio.run(Utils.send_telegram(Consts,f"[transition_ask] 매도주문 실패, {e}"))

    except Exception as e:
        # print(f"transition_ask 예외 발생: {str(e)}")
        logger.error(f"[transition_ask] 예외 발생: {str(e)}")
        asyncio.run(Utils.send_telegram(Consts,f"[transition_ask] 예외 발생, {e}"))

#매수 로직
def examine_bid():
    """
    매수 조건을 검사하고 조건 충족 시 매수 주문을 실행하는 함수입니다.
    주요 기능:
    1. 환경변수에서 투자 허용 금액 설정
    2. 시장 데이터(현재가, CCI 등) 조회
    3. 매수 신호(CCI) 확인
    4. 자금 관리 규칙(매수 한도, 잔고 확인) 적용
    5. 매수 주문 실행 및 DB 기록
    """

    try:
        Consts.refresh()
       
        logger.info(f"Consts.CIRCUIT_BREAKER: {Consts.CIRCUIT_BREAKER}")

        if Consts.CIRCUIT_BREAKER:
            logger.info("Circuit Breaker activated. Skipping bid examination.")
            # asyncio.run(Utils.send_telegram(Consts,f"[examine_bid] Circuit Breaker activated. Skipping bid examination."))
            return

        # 1. 💰 [투자 한도 설정]
        # 환경변수 'BITHUMB_ALLOW_TRADE_AMOUNT'에서 총 투자 허용 금액을 불러옵니다.
        # 기본값은 1,000,000원입니다.
        logger.info(f"Consts.ALLOW_TRADE_AMOUNT: {Consts.ALLOW_TRADE_AMOUNT}")
        logger.info(f"Consts.ORDER_COIN_CNT: {Consts.ORDER_COIN_CNT}")
        logger.info(f"Consts.CCI_SIGNAL: {Consts.CCI_SIGNAL}")
        logger.info(f"Consts.RSI_BID_SIGNAL: {Consts.RSI_BID_SIGNAL}")
        # 2. 📊 [시장 데이터 조회]
        # 현재 테더(KRW-USDT) 가격을 조회합니다. 매수 가격의 기준이 됩니다.
        marketVo = Bithumb.get_market_data(market)        

        # 4. 📈 [매수 신호 분석 - CCI 지표]
        # 최근 5개의 CCI(Commodity Channel Index) 지표를 조회합니다.
        # cciDf = Bithumb.get_latest_cci()
        soarDf = Bithumb.get_soar_indicators() # 30분봉 지표
        
        # 매수 타이밍 판단 로직:
        # 가장 최근의 CCI 값(iloc[-1])이 설정된 매수 임계값(Consts.CCI_SIGNAL, 예: -150) 이하인지 확인합니다.
        # CCI가 -150 이하라는 것은 과매도 상태(가격이 많이 떨어짐)를 의미하여 반등 가능성을 시사합니다.
        cciCondition = soarDf["CCI"].iloc[-1] <= Consts.CCI_SIGNAL or soarDf["CCI"].iloc[-2] <= Consts.CCI_SIGNAL

        # MACD값으로 추가판단
        # macdDf = Bithumb.get_latest_macd()
        # macdCondition = macdDf["MACD"].iloc[-1] - macdDf["MACD"].iloc[-2] > 0
        macdCondition = True
        
        # RSI값으로 추가판단 (Wilder's Smoothing (RMA) 기반 - 빗썸/트레이딩뷰 표준)
        rsiDf = Bithumb.get_latest_rsi()
		
        rsiCondition =  ( soarDf["RSI"].iloc[-1] <= Consts.RSI_BID_SIGNAL or soarDf["RSI"].iloc[-2] <= Consts.RSI_BID_SIGNAL ) and soarDf["RSI"].iloc[-1] > soarDf["RSI"].iloc[-2] 

        oversoldBuyCondition = cciCondition and macdCondition and rsiCondition

        # print(f"cciDf[CCI].iloc[-2]: {cciDf['CCI'].iloc[-2]}")
        # print(f"cciDf[CCI].iloc[-1]: {cciDf['CCI'].iloc[-1]}") 
        # print(f"cciDf[CCI_sign].iloc[-1]: {cciDf['CCI_sign'].iloc[-1]}")  
        # print(f"매수조건 (CCI <= {Consts.CCI_SIGNAL}): {buyCondition}")
        # logger.info(f"MACD 조건 (MACD({macdDf['MACD'].iloc[-1]}) - MACD({macdDf['MACD'].iloc[-2]}) > 0): {macdCondition}")

        logger.info(f"[examine_bid] Oversold CCI 조건 (CCI({soarDf['CCI'].iloc[-1]}) <= {Consts.CCI_SIGNAL} or CCI({soarDf['CCI'].iloc[-2]}) <= {Consts.CCI_SIGNAL}): {cciCondition}")
        logger.info(f"[examine_bid] Oversold MACD 조건 : {macdCondition}")
        logger.info(f"[examine_bid] Oversold RSI 조건 (RSI({soarDf['RSI'].iloc[-1]}) <= {Consts.RSI_BID_SIGNAL} or RSI({soarDf['RSI'].iloc[-2]}) <= {Consts.RSI_BID_SIGNAL} and RSI({soarDf['RSI'].iloc[-1]}) > RSI({soarDf['RSI'].iloc[-2]})): {rsiCondition}")
        logger.info(f"[examine_bid] Oversold 매수 조건 : {oversoldBuyCondition}")
        
        bidMark = ""

        if oversoldBuyCondition:
            bidMark += "O"

        # soar 전략 로직
        # soarDf = Bithumb.get_soar_indicators() # 30분봉 지표
        
        latest = soarDf.iloc[-1]
        prev = soarDf.iloc[-2]
        pprev = soarDf.iloc[-3]

        current_price = latest['close_price']
        ma20 = latest['MA20']
        ma5 = latest['MA5']
        cci_curr = latest['CCI']       
        macd_curr = latest['MACD']
        macd_sig_curr = latest['MACD_signal']
        cci_prev = prev['CCI']
        ma20_prev = prev['MA20']
        ma5_prev = prev['MA5']
        cci_pprev = pprev['CCI']
        ma20_pprev = pprev['MA20']
        ma5_pprev = pprev['MA5']        
        
        # CCI 데이터프레임 출력        
        logger.info(f"[examine_bid] CCI DataFrame: {soarDf['CCI']}")
        # RSI 데이터프레임 출력
        logger.info(f"[examine_bid] RSI DataFrame: {soarDf['RSI']}")
        logger.info(f"[examine_bid] Soar latest - close_price: {current_price}, cci: {cci_curr}, macd: {macd_curr}, macd_sig_curr: {macd_sig_curr}") 
        logger.info(f"[examine_bid] Soar latest - ma20: {ma20}, ma5: {ma5}") 
        logger.info(f"[examine_bid] Soar prev   - cci_prev: {cci_prev}, ma20_prev: {ma20_prev}, ma5_prev: {ma5_prev}")  
        logger.info(f"[examine_bid] Soar pprev  - cci_pprev: {cci_pprev}, ma20_pprev: {ma20_pprev}, ma5_pprev: {ma5_pprev}")  
        
        # 매수 조건 판별
        # 1. 캔들 > 20일선, 5일선 > 20일선, 5일선이 20일선을 이어가고 있음
        cond_ma = current_price > ma20 and ma5 > ma20 and ma5_prev <= ma20_prev 

        # 2. CCI > 100 (돌파 혹은 유지)
        # 돌파를 잡으려면: prev <= 100 and curr > 100
        # 이미 급등 중인 것을 잡으려면: curr > 100 (하지만 고점 매수 위험 있음)
        # 전략 설명: "CCI > 100 돌파" -> 돌파 순간을 가장 중요시 함.
        # 그러나 30분 간격 실행이므로 돌파 순간을 놓칠 수 있음. 
        # 안전하게는 돌파했거나, 돌파한지 얼마 안 된 시점이어야 함.
        # 여기서는 "현재 100 이상"이면서 "이전 봉은 100 이하였거나, 아니면 여전히 상승세"인지를 봐야함.
        # 하지만 요건에 충실하게 "CCI > 100 돌파"를 메인 트리거로 삼습니다.
        cond_cci = cci_curr > Consts.CCI_SOAR_SIGNAL and ( cci_prev <= Consts.CCI_SOAR_SIGNAL or cci_pprev <= Consts.CCI_SOAR_SIGNAL )
        
        # 3. MACD 골든크로스 (MACD > Signal)
        cond_macd = macd_curr > macd_sig_curr

        # 4. Soar 매수 조건
        soarBuyCondition = (cond_ma or cond_cci) and cond_macd

        logger.info(f"[examine_bid] Soar 이평선 조건 current_price({current_price}) > ma20({ma20}) and ma5({ma5}) > ma20({ma20}) and ma5_prev({ma5_prev}) <= ma20_prev({ma20_prev}) : {cond_ma}") 
        logger.info(f"[examine_bid] Soar CCI 조건 cci_curr({cci_curr}) > {Consts.CCI_SOAR_SIGNAL} and ( cci_prev({cci_prev}) <= {Consts.CCI_SOAR_SIGNAL} or cci_pprev({cci_pprev}) <= {Consts.CCI_SOAR_SIGNAL} ) : {cond_cci}") 
        logger.info(f"[examine_bid] Soar MACD 조건 macd_curr({macd_curr}) > macd_sig_curr({macd_sig_curr}) : {cond_macd}") 
        logger.info(f"[examine_bid] Soar 매수 조건 (cond_ma({cond_ma}) or cond_cci({cond_cci}) ) and cond_macd({cond_macd}) : {soarBuyCondition}") 
        
        if soarBuyCondition:
            bidMark += "S"

        # 5. ✅ [매수 실행 로직]
        # 매수 조건이 충족되면 자금 상황을 체크하고 주문을 넣습니다.
        if oversoldBuyCondition or soarBuyCondition:
            # 매수 가격은 현재 시장가에서 1원 아래로 설정합니다.
            bid_price = marketVo.trade_price - 1

            # (참고용 계산 공식 주석)
            # unit_cost_with_fee = bid_price * (1 + Consts.FEE_RATE)
            # total_cost_full = unit_cost_with_fee * ORDER_COIN_CNT
            
            # 5-1. 🧮 [자금 여력 계산]
            # 현재 미체결된 매수 주문 금액(USDT)을 조회하고 수수료를 포함하여 계산합니다.
            pending_bid_amount = Bithumb.get_pending_bid_amount(market)
            pending_bid_amount = pending_bid_amount * (1+Consts.FEE_RATE)
            
            # 현재 보유 중인 USDT(이미 매수된 자산)의 가치를 원화로 환산합니다. (수수료 포함)
            usdt_balance = Bithumb.get_balance("USDT")
            usdt_balance = usdt_balance * (1+Consts.FEE_RATE)

            # 추정 총 매수 금액 (보유 USDT + 미체결 매수 주문)
            # 이 금액이 우리가 설정한 총 투자 허용 금액(Consts.ALLOW_TRADE_AMOUNT)을 넘지 않아야 합니다.
            assume_usdt_balance = usdt_balance + pending_bid_amount
            
            # 남은 투자 가능 금액 계산
            # 전체 허용 금액에서 현재 운용 중인 금액(보유분 + 미체결분)을 뺍니다.
            remain_trade_amount  = Consts.ALLOW_TRADE_AMOUNT - assume_usdt_balance 
            
            # 5-2. 🚫 [매수 중단 조건 1 - 허용 투자금 초과]
            # 남은 투자 가능 금액이 최소 1개(단위)를 살 수 있는 금액보다 적다면 매수를 포기합니다.
            # if  remain_trade_amount  < bid_price * (1+Consts.FEE_RATE):
            #     print(f"허용매수총액:{Consts.ALLOW_TRADE_AMOUNT}원을 초과하여 취소")
            #     return
            
            # 5-3. 🔢 [매수 수량 계산]
            # 남은 투자 가능 금액(remain_trade_amount)으로 살 수 있는 최대 수량을 계산합니다.
            available_coin_cnt = int(remain_trade_amount  / (bid_price * (1+Consts.FEE_RATE)))

            if available_coin_cnt == 0:
                # print(f"매수 가능 수량이 0 이므로 취소, 허용투자금{Consts.ALLOW_TRADE_AMOUNT}원을 초과")                
                raise Exception(f"매수 가능 수량이 0 이므로 취소, 허용투자금{Consts.ALLOW_TRADE_AMOUNT}원을 초과")

            # 기본 1회 매수 설정 수량(ORDER_COIN_CNT)과 잔여 한도로 살 수 있는 수량 중 더 작은 값을 선택합니다.
            # 즉, 자금이 충분해도 한 번에 너무 많이 사지 않도록 제한합니다.
            available_coin_cnt = min(available_coin_cnt,Consts.ORDER_COIN_CNT)

            # 5-4. 💳 [실제 원화(KRW) 잔고 확인]
            # 계좌의 실제 원화 예수금을 조회합니다.
            krw_balance = Bithumb.get_balance("KRW")

            # 실제 원화 잔고로 매수 가능한 수량을 계산합니다.
            krw_usdt_available_coin_cnt = int(krw_balance / (bid_price * (1+Consts.FEE_RATE)))

            # 5-5. 🚫 [매수 중단 조건 2 - 원화 잔고 부족]
            if krw_usdt_available_coin_cnt == 0:
                # print(f"KRW 잔고가 부족하여 취소")
                raise Exception(f"KRW 잔고가 부족하여 취소")

            # 투자 한도 기준 수량과 실제 원화 잔고 기준 수량 중 더 작은 것을 최종 매수 수량으로 결정합니다.
            # 투자 한도가 남아있어도 실제 돈이 없으면 못 사고, 돈이 많아도 투자 한도를 넘기면 안 됩니다.
            available_coin_cnt = min(available_coin_cnt,krw_usdt_available_coin_cnt)
            logger.info(f"available_coin_cnt: {available_coin_cnt}")
            # 6. 🚀 [주문 실행]
            # 최종 결정된 가격과 수량으로 빗썸에 매수 주문을 요청합니다.
            bid_order = Bithumb.bid_order(market,bid_price,available_coin_cnt)

            # 과매도 상태에서 매수 표시
            bid_order.mark = bidMark            
            # 주문 성공 시 DB에 주문 내역을 저장하여 트래킹합니다.
            dbutil.insert_order(bid_order)
            # print(f"[매수주문 생성] uuid: {bid_order.uuid}, 가격: {bid_order.price}, 수량: {bid_order.volume}")
            logger.info(f"[examine_bid] 매수주문 생성 uuid: {bid_order.uuid}, 가격: {bid_order.price}, 수량: {bid_order.volume}")
            asyncio.run(Utils.send_telegram(Consts,f"[examine_bid] 매수주문 생성 uuid: {bid_order.uuid}, 가격: {bid_order.price}, 수량: {bid_order.volume}"))            

        else:
            # else일 때는 아무 동작도 하지 않음
            pass
            # asyncio.run(Utils.send_telegram(Consts,f"[examine_bid] Condition is not met. Skipping bid examination."))            

    except Exception as e:
        # print(f"examine_bid 예외 발생: {str(e)}")
        logger.error(f"[examine_bid] 예외 발생: {str(e)}")
        asyncio.run(Utils.send_telegram(Consts,f"[examine_bid] 예외 발생: {e}"))


def check_order():
    try:
        # 미체결 매수 주문 조회  
        orders = dbutil.select_orders("bid", "wait")
        # 미체결 매도 주문 조회
        orders.extend(dbutil.select_orders("ask", "wait"))
        # orders를 OrderVO 객체 배열로 변환
        wait_orders = [OrderVO(*order) for order in orders]
        # uuids 추출
        uuids = [order.uuid for order in wait_orders]
        # uuids가 비어있으면 return
        if not uuids:
            return

        # uuids에 대한 주문 상태 조회
        # 각 uuid에 대해 Bithumb.get_order 실행하여 반환객체가 None이 아니면 order_list에 반환객체를 추가한다. 
        order_list = []
        for uuid in uuids:
            order = Bithumb.get_order(uuid)
            if order is not None:
                order_list.append(order)
        
        # 각 주문의 상태에 따른 처리
        for order in order_list:
            # 주문이 완료된 경우
            if order.state == 'done':
                dbutil.update_order_state(order.uuid, 'done')
            # 주문이 취소된 경우
            elif order.state == 'cancel':
                dbutil.delete_order(order.uuid)
            # 주문이 완료되지 않은 경우
            else:
                pass

    except Exception as e:
        # print(f"check_order 예외 발생: {str(e)}")
        logger.error(f"check_order 예외 발생: {str(e)}")
        asyncio.run(Utils.send_telegram(Consts,f"[check_order 예외 발생] {e}"))

def  log_statistics():
    try:
        stats = Bithumb.get_current_stats(market)        
        dbutil.insert_stats(stats)
    except Exception as e:
        # print(f"log_statistics 예외 발생: {str(e)}")
        logger.error(f"log_statistics 예외 발생: {str(e)}")
        asyncio.run(Utils.send_telegram(Consts,f"[log_statistics 예외 발생] {e}"))



if __name__ == "__main__":
    # db를 초기화한다.(db가 존재하지 않으면 db를 생성한다.)
    dbutil.init()
    scheduler = BackgroundScheduler()

    # 현재 시각 기준 다음 정시(시작시간: 현재시간 +1시간, 분:0, 초:0)로 설정
    now = datetime.datetime.now()
    now_hour = now.replace(minute=0, second=0, microsecond=0)

    # examine_bid를 분의 1의자리가 1,5,9 일때 실행되도록 cron 트리거로 등록 (01,05,09,11,15,19,21,25,29,31,35,39,41,45,49,51,55,59분)
    scheduler.add_job(examine_bid,    'cron', minute='1,5,9,11,15,19,21,25,29,31,35,39,41,45,49,51,55,59', start_date=now_hour)
    # transition_ask를 분의 1의자리가 3,7 일때 실행되도록 cron 트리거로 등록 (03,07,13,17,23,27,33,37,43,47,53,57분)
    scheduler.add_job(transition_ask, 'cron', minute='3,7,13,17,23,27,33,37,43,47,53,57', start_date=now_hour)
    # check_order를 매 2분마다 0초에 실행되도록 cron 트리거로 등록
    scheduler.add_job(check_order,    'cron', minute='*/2', second=0,  start_date=now_hour)
    # 매일 23시 59분에  '년','월','일', '잔고', '미체결 테더 매수액', '체결 테더 매수액', 미체결+체결 매수액 , '미체결 테더 매도액' 을 db에 저장
    scheduler.add_job(log_statistics, 'cron', hour=23,     minute=59,   start_date=now_hour)
    # 스케쥴 실행
    scheduler.start()  

    try:
        while True:
            time.sleep(1)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()