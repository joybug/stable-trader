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


# DBUtil 클래스의 인스턴스를 생성
dbutil = DBUtil() 
market = Market.KRW_USDT

# 📊 [수수료 설정]
# 거래소에서 매매할 때마다 수수료(=거래 수수료)를 내야 합니다.
# 비트움 거래소의 수수료율은 0.04%입니다. 다른 거래소는 다를 수 있습니다.
# FEE_RATE = 0.0004  # 0.04% 수수료율
# Consts.PROFIT  = 2  # 매도 시 얻고자 하는 최소 수익 (원)

# 📊 [매수 수량 설정 - 수익률에 큰 영향을 미칩니다!]
# 한 번의 매수(구매)시 구매할 코인의 개수입니다. 값이 클수록 더 자주, 많은 양을 사게 됩니다.
# - 값이 작으면: 매번 조금씩만 사서 리스크가 적지만 수익도 적습니다
# - 값이 크면: 매번 많이 사서 수익이 크지만 손실도 더 큽니다
# 팁: 초기잔고 / 10000 으로 설정하면 효과가 좋습니다 (예: 1백만원 / 10000 = 100)
# ORDER_COIN_CNT = Consts.ORDER_COIN_CNT
# current_balance = Consts.ALLOW_TRADE_AMOUNT  # 현재 남아있는 현금(잔고)

# 📊 [CCI 신호 임계값 - 매수 타이밍을 결정합니다!]
# CCI(상품채널지수)는 가격이 과매도(매도 과다) 상태인지 판단하는 지표입니다.
# - CCI값이 -150 이하면: 가격이 많이 떨어져서 매수 신호 발생
# - 값이 더 낮을수록(예: -200): 더 강한 신호만 기다림(거래 덜함, 실수 적음)
# - 값이 높을수록(예: -100): 약한 신호도 매수(거래 많음, 실수 많을 수 있음)
# CCI_SIGNAL = -150  # 이 값 이하일 때만 매수합니다
# Consts.CCI_SIGNAL  = -150  # 이 값 이하일 때만 매수합니다

#매도 로직
def transition_ask():
    try:
        Consts.refresh()
        logger.info(f"Consts.CIRCUIT_BREAKER: {Consts.CIRCUIT_BREAKER}")

        if Consts.CIRCUIT_BREAKER:
            logger.info("Circuit Breaker activated. Skipping ask examination.")
            asyncio.run(Utils.send_telegram(Consts,f"[transition_ask] Circuit Breaker activated. Skipping ask examination."))
            return        
        #현재 테더가격을 조회
        marketVo = Bithumb.get_market_data(market)

        #매수주문(side="bid") 중에서 state가 done 인 오더중에  오더의price+Consts.PROFIT이 테더 현재가격보다 작은 오더를 db에서 조회한다.
        orders = dbutil.select_target_bid_orders(marketVo.trade_price,Consts.PROFIT)

        target_orders = [OrderVO(*order) for order in orders]

        #orders가 존재하지 않으면 리턴
        if not target_orders:
            logger.info("No target orders found. Skipping ask examination.")
            asyncio.run(Utils.send_telegram(Consts,f"[transition_ask] No target orders found. Skipping ask examination."))
            return

        #RSI값으로 추가판단 (SMA 기반 - 비썸 차트 설정과 동일)
        rsiDf = Bithumb.get_latest_rsi(16,16)

        rsiCondition = ((rsiDf["RSI"].iloc[-3] >= Consts.RSI_ASK_SIGNAL) or (rsiDf["RSI"].iloc[-2] >= Consts.RSI_ASK_SIGNAL)) and \
                       ((rsiDf["RSI"].iloc[-3] >  rsiDf["RSI"].iloc[-2]) or (rsiDf["RSI"].iloc[-2] >  rsiDf["RSI"].iloc[-1]))

        if not rsiCondition:
            logger.info("ASK RSI condition not met. Skipping ask examination.")
            asyncio.run(Utils.send_telegram(Consts,f"[transition_ask] ASK RSI condition not met. Skipping ask examination."))
            return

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
                logger.error(f"매도주문 생성 실패: {e}")
                asyncio.run(Utils.send_telegram(Consts,f"[transition_ask] 매도주문 실패, {e}"))

    except Exception as e:
        # print(f"transition_ask 예외 발생: {str(e)}")
        logger.error(f"transition_ask 예외 발생: {str(e)}")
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

    # global current_balance , total_buy_amount, total_fee, pending_amount
    #, pending_orders, min_cci

    try:
        Consts.refresh()
        logger.info(f"Consts.CIRCUIT_BREAKER: {Consts.CIRCUIT_BREAKER}")

        if Consts.CIRCUIT_BREAKER:
            logger.info("Circuit Breaker activated. Skipping bid examination.")
            asyncio.run(Utils.send_telegram(Consts,f"[examine_bid] Circuit Breaker activated. Skipping bid examination."))
            return

        # 1. 💰 [투자 한도 설정]
        # 환경변수 'BITHUMB_ALLOW_TRADE_AMOUNT'에서 총 투자 허용 금액을 불러옵니다.
        # 기본값은 1,000,000원입니다.
        logger.info(f"Consts.ALLOW_TRADE_AMOUNT: {Consts.ALLOW_TRADE_AMOUNT}")
        logger.info(f"Consts.ORDER_COIN_CNT: {Consts.ORDER_COIN_CNT}")
        # 2. 📊 [시장 데이터 조회]
        # 현재 테더(KRW-USDT) 가격을 조회합니다. 매수 가격의 기준이 됩니다.
        marketVo = Bithumb.get_market_data(market)        
        
        # 오늘 최고가/최저가 조회 (참고용 데이터)
        # today_price = Bithumb.get_today_price(market)
        # high_price = today_price["high_price"]
        # low_price = today_price["low_price"]        
        
        # 3. 📝 [현재 주문 상태 확인]
        # DB에 저장된 모든 대기 중인 주문을 조회합니다.
        # all_orders = dbutil.select_all_orders()        
        # 조회된 튜플 데이터를 OrderVO 객체로 변환하여 사용하기 쉽게 만듭니다.
        # all_orders = [OrderVO(*order) for order in all_orders]          
        # orderCnt = len(all_orders) if all_orders else 0        
        
        # 현재 매도 대기 중인 주문의 개수를 파악합니다.
        # askOrders = [order for order in all_orders if order.side == "ask"]
        # askOrderCnt = len(askOrders) if askOrders else 0        
        
        # (디버깅용 출력 주석)
        # print(f"오늘 최고가: {high_price}")
        # print(f"오늘 최저저가: {low_price}")
        # print(f"현재 가격: {marketVo.trade_price}")           
        # print(f"허용 매도주문 개수: {Consts.AA_REMAIN_CNT}")
        # print(f"현재 매도주문 개수: {askOrderCnt}")

        # if orderCnt < Consts.ORDER_MAX_SIZE and askOrderCnt < Consts.AA_REMAIN_CNT:
        # (위 조건은 주석 처리되어 있음: 주문 개수 제한 없이 자금 한도 내에서 운용)

        # 4. 📈 [매수 신호 분석 - CCI 지표]
        # 최근 5개의 CCI(Commodity Channel Index) 지표를 조회합니다.
        cciDf = Bithumb.get_latest_cci()
        # CCI 데이터프레임 출력 (디버깅용)
        # print(cciDf)
        
        # 매수 타이밍 판단 로직:
        # 가장 최근의 CCI 값(iloc[-1])이 설정된 매수 임계값(Consts.CCI_SIGNAL, 예: -150) 이하인지 확인합니다.
        # CCI가 -150 이하라는 것은 과매도 상태(가격이 많이 떨어짐)를 의미하여 반등 가능성을 시사합니다.
        cciCondition = cciDf["CCI"].iloc[-1] <= Consts.CCI_SIGNAL

        # MACD값으로 추가판단
        # macdDf = Bithumb.get_latest_macd()
        # macdCondition = macdDf["MACD"].iloc[-1] - macdDf["MACD"].iloc[-2] > 0
        macdCondition = True
        
        # RSI값으로 추가판단 (SMA 기반 - 비썸 차트 설정과 동일)
        rsiDf = Bithumb.get_latest_rsi(16,16)
        rsiCondition = rsiDf["RSI"].iloc[-1] <= Consts.RSI_BID_SIGNAL and rsiDf["RSI"].iloc[-1] > rsiDf["RSI"].iloc[-2] 

        buyCondition = cciCondition and macdCondition and rsiCondition

        # print(f"cciDf[CCI].iloc[-2]: {cciDf['CCI'].iloc[-2]}")
        # print(f"cciDf[CCI].iloc[-1]: {cciDf['CCI'].iloc[-1]}") 
        # print(f"cciDf[CCI_sign].iloc[-1]: {cciDf['CCI_sign'].iloc[-1]}")  

        # print(f"매수조건 (CCI <= {Consts.CCI_SIGNAL}): {buyCondition}")
        logger.info(f"CCI 조건 (CCI({cciDf['CCI'].iloc[-1]}) <= {Consts.CCI_SIGNAL}): {cciCondition}")
        #logger.info(f"MACD 조건 (MACD({macdDf['MACD'].iloc[-1]}) - MACD({macdDf['MACD'].iloc[-2]}) > 0): {macdCondition}")
        logger.info(f"MACD 조건 : {macdCondition}")
        logger.info(f"RSI 조건 (RSI({rsiDf['RSI'].iloc[-1]}) <= {Consts.RSI_BID_SIGNAL} and RSI({rsiDf['RSI'].iloc[-1]}) > RSI({rsiDf['RSI'].iloc[-2]})): {rsiCondition}")
        logger.info(f"매수 조건 : {buyCondition}")

        # 5. ✅ [매수 실행 로직]
        # 매수 조건이 충족되면 자금 상황을 체크하고 주문을 넣습니다.
        if buyCondition:
            # 매수 가격은 현재 시장가로 설정합니다.
            bid_price = marketVo.trade_price 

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
            bid_order.mark = "O"            
            # 주문 성공 시 DB에 주문 내역을 저장하여 트래킹합니다.
            dbutil.insert_order(bid_order)
            # print(f"[매수주문 생성] uuid: {bid_order.uuid}, 가격: {bid_order.price}, 수량: {bid_order.volume}")
            logger.info(f"[매수주문 생성] uuid: {bid_order.uuid}, 가격: {bid_order.price}, 수량: {bid_order.volume}")

            asyncio.run(Utils.send_telegram(Consts,f"[매수주문 생성] uuid: {bid_order.uuid}, 가격: {bid_order.price}, 수량: {bid_order.volume}"))            

            # 💡 [수익률 계산 로직 2] - 매수 후 자산 상태 업데이트 (현재는 주석 처리됨)
            # current_balance -= total_cost_full  # 잔고에서 차감
            # total_buy_amount += bid_price * ORDER_COIN_CNT  # 누적 매수금액 증가 (이 값이 투자원금)
            # total_fee += bid_price * ORDER_COIN_CNT * Consts.FEE_RATE  # 누적 수수료 증가
            # pending_amount += bid_price * ORDER_COIN_CNT  # 미체결 금액 증가 (아직 팔지 않은 코인)                

    except Exception as e:
        # print(f"examine_bid 예외 발생: {str(e)}")
        logger.error(f"examine_bid 예외 발생: {str(e)}")
        asyncio.run(Utils.send_telegram(Consts,f"[examine_bid 예외 발생] {e}"))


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
    next_hour = (now + datetime.timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    # bid_start_date = next_hour

    # examine_bid 시작을 now_hour로 설정하고
    # 매 시 0분 15초에 실행되도록 cron 트리거로 등록
    scheduler.add_job(examine_bid, 'cron', minute=0, second=15, start_date=now_hour)    
    # examine_bid 시작을 now_hour로 설정하고
    # 매 시 30분 15초에 실행되도록 cron 트리거로 등록
    scheduler.add_job(examine_bid, 'cron', minute=30, second=15, start_date=now_hour)
    # transition_ask 시작을 next_hour로 설정하고
    # 매 시 0분 20초에 실행되도록 cron 트리거로 등록
    scheduler.add_job(transition_ask, 'cron', minute=0, second=20, start_date=next_hour)
    # check_order를 매 10분마다 실행되도록 cron 트리거로 등록
    scheduler.add_job(check_order, 'cron', minute='*/10', second=0, start_date=now_hour)
    # 매일 23시 59분에  '년','월','일', '잔고', '미체결 테더 매수액', '체결 테더 매수액', 미체결+체결 매수액 , '미체결 테더 매도액' 을 db에 저장
    scheduler.add_job(log_statistics, 'cron', hour=23, minute=59)
    # 스케쥴 실행
    scheduler.start()  

    try:
        while True:
            time.sleep(1)
    except Exception as e:
        # print(f"scheduler 실행 중 예외 발생: {str(e)}")
        logger.error(f"scheduler 실행 중 예외 발생: {str(e)}")
        asyncio.run(Utils.send_telegram(Consts,f"[scheduler 실행 중 예외 발생] {e}"))
        scheduler.shutdown()