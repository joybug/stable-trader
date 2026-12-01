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
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bithum_soar.log'), 
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# DBUtil 초기화
dbutil = DBUtil() 
market = Market.KRW_USDT

# ============================================================================
# 전략: 급등 타이밍 (Soar Strategy)
# 타임프레임: 30분봉
# 지표: MA(5,20,50), CCI(14, 과매수 100), MACD(12,26,9), RSI(14)
# ============================================================================

def transition_ask():
    """
    매도 전략 (이익 실현 및 손절)
    조건:
      1. 30분봉 종가가 5일 이동평균선(MA5)을 하향 이탈
      2. 또는 CCI가 100 아래로 하향 돌파
    """
    try:
        Consts.refresh()
        
        if Consts.CIRCUIT_BREAKER:
            logger.info("Circuit Breaker activated. Skipping ask examination.")
            return        

        # 현재 시장가 조회
        marketVo = Bithumb.get_market_data(market)

        # 매수 상태인 주문(done 상태인 bid 주문) 조회
        # 여기서는 단순히 profit 조건을 따지는 것이 아니라, 전략적 매도 시그널에 따름
        # 기존 로직: profit 이상일 때 매도 -> 변경 로직: 전략 신호 발생 시 매도
        # 하지만 수익 보전을 위해 최소한의 profit 체크나, 혹은 전략 신호가 강력하면 손절이든 익절이든 나가야 함.
        # 사용자의 요건은 "급등이후 매도 타이밍"이므로, 전략 신호에 따라 전량 매도하는 것을 원칙으로 함.
        
        # 보유 중인 물량을 확인하기 위해 DB에서 매수 완료된 주문을 가져옴
        # 주의: 이 로직은 개별 주문 단위로 매도를 처리함.
        orders = dbutil.select_orders("bid", "done")
        target_orders = [OrderVO(*order) for order in orders]

        if not target_orders:
            # logger.info("매도할 대상 주문이 없습니다.")
            return

        # 전략 지표 조회
        df = Bithumb.get_soar_indicators()
        latest = df.iloc[-1]
        prev = df.iloc[-2]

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
        
        sell_signal = False
        reason = ""

        # 조건 1: MA5 이탈
        if current_price < ma5:
            sell_signal = True
            reason += f"Price({current_price}) < MA5({ma5:.2f}); "

        # 조건 2: CCI 100 이탈 (이전에는 100 이상이었는데 현재 100 미만으로 떨어짐 -> 더 확실한 하락 반전)
        # 혹은 단순히 현재 CCI가 100 미만이면 급등세가 꺾인 것으로 간주
        if cci < 100:
            if not sell_signal: # 이미 MA5로 매도 결정났으면 중복 체크 불필요하지만 로깅용
                pass
            sell_signal = True
            reason += f"CCI({cci:.2f}) < 100; "

        # RSI 다이버전스나 70 하향 돌파 등은 추가 참고 사항 (필수 조건인 1,2가 강력하므로 우선 적용)

        if not sell_signal:
            logger.info(f"[매도 점검] 매도 신호 미발생. Price: {current_price}, MA5: {ma5:.2f}, CCI: {cci:.2f}")
            return

        logger.info(f"🚨 매도 신호 발생! 사유: {reason}")
        asyncio.run(Utils.send_telegram(Consts, f"🚨 [Soar Strategy] 매도 신호 발생! 사유: {reason}"))

        # 매도 실행
        for order in target_orders:
            try:
                # 빗썸 API로 매도 주문
                ask_order = Bithumb.ask_order(market, marketVo.trade_price, order.volume)
                
                # DB 저장 (매도 주문 생성)
                dbutil.insert_order(ask_order)
                
                # 원본 매수 주문 상태 업데이트 (sold)
                dbutil.update_order_state(order.uuid, "sold")
                
                logger.info(f"매도 주문 실행 완료: {ask_order.__dict__}")
                asyncio.run(Utils.send_telegram(Consts, f"[매도 실행] UUID: {ask_order.uuid}, 가격: {ask_order.price}, 수량: {ask_order.volume}"))
                
            except Exception as e:
                logger.error(f"매도 주문 실패 (UUID: {order.uuid}): {e}")
                asyncio.run(Utils.send_telegram(Consts, f"[매도 실패] {e}"))

    except Exception as e:
        logger.error(f"transition_ask 예외 발생: {str(e)}")
        asyncio.run(Utils.send_telegram(Consts, f"[transition_ask 예외] {e}"))

def examine_bid():
    """
    매수 전략 (급등 초입 포착)
    조건:
      1. 캔들(현재가) > MA20 (정배열 혹은 상승 추세)
      2. CCI > 100 상향 돌파 (과열 진입)
      3. MACD 골든크로스 (MACD > Signal)
    """
    try:
        Consts.refresh()
        
        if Consts.CIRCUIT_BREAKER:
            logger.info("Circuit Breaker activated. Skipping bid examination.")
            return

        # 환경변수 로드 - Consts.refresh()로 대체
        # Consts.ALLOW_TRADE_AMOUNT = Utils.convert_to_number(os.getenv("BITHUMB_ALLOW_TRADE_AMOUNT","1_000_000")) 
        # Consts.ORDER_COIN_CNT = Utils.convert_to_number(os.getenv("BITHUMB_ORDER_COIN_CNT","1_000"))

        # 시장 데이터 및 지표 조회
        marketVo = Bithumb.get_market_data(market) # 현재가 등
        df = Bithumb.get_soar_indicators() # 30분봉 지표
        
        latest = df.iloc[-1]
        prev = df.iloc[-2]

        current_price = latest['close_price']
        ma20 = latest['MA20']
        cci_curr = latest['CCI']
        cci_prev = prev['CCI']
        macd_curr = latest['MACD']
        macd_sig_curr = latest['MACD_signal']
        
        # 매수 조건 판별
        # 1. 캔들 > 20일선
        cond_ma = current_price > ma20
        
        # 2. CCI > 100 (돌파 혹은 유지)
        # 돌파를 잡으려면: prev <= 100 and curr > 100
        # 이미 급등 중인 것을 잡으려면: curr > 100 (하지만 고점 매수 위험 있음)
        # 전략 설명: "CCI > 100 돌파" -> 돌파 순간을 가장 중요시 함.
        # 그러나 30분 간격 실행이므로 돌파 순간을 놓칠 수 있음. 
        # 안전하게는 돌파했거나, 돌파한지 얼마 안 된 시점이어야 함.
        # 여기서는 "현재 100 이상"이면서 "이전 봉은 100 이하였거나, 아니면 여전히 상승세"인지를 봐야함.
        # 하지만 요건에 충실하게 "CCI > 100 돌파"를 메인 트리거로 삼습니다.
        cond_cci = cci_curr > 100 and cci_prev <= 100
        
        # 3. MACD 골든크로스 (MACD > Signal)
        cond_macd = macd_curr > macd_sig_curr

        logger.info(f"[매수 점검] Price({current_price})>MA20({ma20:.2f})={cond_ma}, CCI({cci_curr:.2f})>100(Prev {cci_prev:.2f})={cond_cci}, MACD>Sig={cond_macd}")

        buy_signal = cond_ma and cond_cci and cond_macd

        if not buy_signal:
            return

        logger.info(f"🚀 매수 신호 발생! 조건 충족.")
        
        # 자금 확인 및 매수 실행 로직 (기존 trader_bithum.py 참조)
        # -------------------------------------------------------------
        pending_bid_amount = Bithumb.get_pending_bid_amount(market) * (1+Consts.FEE_RATE)
        usdt_balance = Bithumb.get_balance("USDT") * (1+Consts.FEE_RATE)
        assume_usdt_balance = usdt_balance + pending_bid_amount
        remain_trade_amount  = Consts.ALLOW_TRADE_AMOUNT - assume_usdt_balance 

        bid_price = marketVo.trade_price
        available_coin_cnt = int(remain_trade_amount  / (bid_price * (1+Consts.FEE_RATE)))

        if available_coin_cnt <= 0:
            logger.info(f"매수 실패: 허용 투자금 한도 초과 (잔여: {remain_trade_amount})")
            return

        # 1회 매수 수량 제한 적용
        order_cnt = min(available_coin_cnt, Consts.ORDER_COIN_CNT)
        
        # 실제 KRW 잔고 확인
        krw_balance = Bithumb.get_balance("KRW")
        real_affordable_cnt = int(krw_balance / (bid_price * (1+Consts.FEE_RATE)))
        
        if real_affordable_cnt <= 0:
            logger.info("매수 실패: 원화 잔고 부족")
            return
            
        final_cnt = min(order_cnt, real_affordable_cnt)
        
        # 주문 실행
        bid_order = Bithumb.bid_order(market, bid_price, final_cnt)

		# 급등상황에서 매수 표시
        bid_order.mark = "S"
        
        dbutil.insert_order(bid_order)
        
        logger.info(f"[매수 주문 완료] UUID: {bid_order.uuid}, 가격: {bid_order.price}, 수량: {bid_order.volume}")
        asyncio.run(Utils.send_telegram(Consts, f"🚀 [Soar Strategy] 매수 주문 완료\n가격: {bid_order.price}\n수량: {bid_order.volume}"))
        
    except Exception as e:
        logger.error(f"examine_bid 예외 발생: {str(e)}")
        asyncio.run(Utils.send_telegram(Consts, f"[examine_bid 예외] {e}"))

def check_order():
    """주문 상태 업데이트 (체결 확인)"""
    try:
        orders = dbutil.select_orders("bid", "wait")
        orders.extend(dbutil.select_orders("ask", "wait"))
        if not orders:
            return

        for order_tpl in orders:
            order_vo = OrderVO(*order_tpl)
            # API 조회
            server_order = Bithumb.get_order(order_vo.uuid)
            if server_order:
                if server_order.state == 'done':
                    dbutil.update_order_state(server_order.uuid, 'done')
                    logger.info(f"주문 체결 확인: {server_order.uuid} ({server_order.side})")
                elif server_order.state == 'cancel':
                    dbutil.delete_order(server_order.uuid)
    except Exception as e:
        logger.error(f"check_order 예외: {e}")

def log_statistics():
    try:
        stats = Bithumb.get_current_stats(market)        
        dbutil.insert_stats(stats)
    except Exception as e:
        logger.error(f"log_statistics 예외: {str(e)}")

if __name__ == "__main__":
    dbutil.init()
    scheduler = BackgroundScheduler()
    
    # 30분봉 전략이므로 30분마다 매매 판단 실행
    # 매시 00:15, 30:15에 실행 (캔들 생성 직후 데이터 안정화 15초 대기)
    now = datetime.datetime.now()
    
    logger.info("Starting Soar Strategy Bot...")
    
    # 매수 로직: 30분 단위
    scheduler.add_job(examine_bid, 'cron', minute='0,30', second='15')
    
    # 매도 로직: 30분 단위 (종가 기준 대응이므로 캔들 마감 직후 판단)
    # 또한 급변동 대응을 위해 5분 단위 등으로 짧게 가져갈 수도 있지만,
    # 사용자 요구사항인 "30분봉 종가 기준 MA5 이탈"을 준수하기 위해 30분 단위로 설정함.
    scheduler.add_job(transition_ask, 'cron', minute='0,30', second='20')
    
    # 주문 상태 체크: 1분마다
    scheduler.add_job(check_order, 'cron', minute='*')
    
    # 통계 저장
    scheduler.add_job(log_statistics, 'cron', hour=23, minute=59)

    scheduler.start()

    try:
        while True:
            time.sleep(1)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
