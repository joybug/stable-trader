import time
from util.upbit import Upbit
from util.utils import Utils
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from util.dbutil import DBUtil
from const.market import Market
from const.upbit_consts import Consts
from vo.order import OrderVO

# DBUtil 클래스의 인스턴스를 생성
dbutil = DBUtil("upbit_order") 
market = Market.KRW_USDT

def transition_ask():
    try:
        
        #현재 테더가격을 조회
        marketVo = Upbit.get_market_data(market)
        all_orders = dbutil.select_all_orders()
        
        print(f"transition_ask 실행, 현재 오더 개수:{  len(all_orders) if all_orders else 0 }")  

        if all_orders:
            # OrderVO 객체로 변환
            all_orders = [OrderVO(*order) for order in all_orders]
            nested_orders = [all_orders[i:i + 100] for i in range(0, len(all_orders), 100)]

            for orders in nested_orders:
                uuids = [order.uuid for order in orders]
                orderList = Upbit.get_order_list(market, uuids)
                doneOrders = [order for order in orders if order.uuid not in [o.uuid for o in orderList if o.state == "wait"]]
                for order in doneOrders:
                    if order.side == "ask":
                        dbutil.delete_order(order.uuid)
                        print(f"DB삭제 (매도주문): {order.__dict__}")  
                    elif order.side == "bid":
                        try:
                            price = max(float(order.price)+Consts.PROFIT, marketVo.trade_price)   
                            print(f"askOrder: 가격-{price}, 수량-{Consts.ORDER_COIN_CNT}")                                             
                            resOrder = Upbit.ask_order(market, price, Consts.ORDER_COIN_CNT)
                            print(f"매도 (매수완료기반으로): {resOrder.__dict__}")
                            dbutil.insert_order(resOrder)
                            print(f"DB입력 (매도주문): {resOrder.__dict__}")   
                        except Exception as e:
                            print(f"매도(매수완료기반으로)시 예외 발생: {str(e)}")
                            
                        dbutil.delete_order(order.uuid)
                        print(f"DB삭제 (매수주문): {order.__dict__}")   
                        time.sleep(0.3)  # 0.3초 대기
        # 다시 현재 대기중인 전체 오더를 조회 
        all_orders = dbutil.select_all_orders()        
        if all_orders:
            # OrderVO 객체로 변환
            all_orders = [OrderVO(*order) for order in all_orders]        
            # 매수 오더중 가장금액이 낮은 오더를 얻는다.
            min_bid_order = min([order for order in all_orders if order.side == "bid"], key=lambda x: x.price, default=None)            
            # 현재가격과 min_bid_order 가격차가 3원 이상일 경우 min_bid_order를 삭제한다.
            if min_bid_order and (marketVo.trade_price - float(min_bid_order.price)) > 1:
                try:
                    # 매수대기 주문 삭제
                    Upbit.delete_order(min_bid_order.uuid)            
                    dbutil.delete_order(min_bid_order.uuid)
                    print(f"MIN BID ORDER 삭제 : {min_bid_order.__dict__}")
                except Exception as e:
                    print(f"MIN BID ORDER 삭제시 예외 발생: {str(e)}")
    except Exception as e:
        print(f"transition_ask 예외 발생: {str(e)}")

    
def examine_bid():
    try:

        #현재 테더가격을 조회
        marketVo = Upbit.get_market_data(market)
        #오늘 최고가/최저가 조회 
        today_price = Upbit.get_today_price(market)
        high_price = today_price["high_price"]
        low_price = today_price["low_price"]           
        # 현재 대기중인 전체 오더를 조회 
        all_orders = dbutil.select_all_orders()
        # OrderVO 객체로 변환
        all_orders = [OrderVO(*order) for order in all_orders]          
        orderCnt = len(all_orders) if all_orders else 0
        # 매도 주문 개수를 구한다.
        askOrders = [order for order in all_orders if order.side == "ask"]
        askOrderCnt = len(askOrders) if askOrders else 0

        print(f"오늘 최고가: {high_price}")
        print(f"오늘 최저저가: {low_price}")
        print(f"현재 가격: {marketVo.trade_price}")           
        print(f"허용 매도주문 개수: {Consts.AA_REMAIN_CNT}")
        print(f"현재 매도주문 개수: {askOrderCnt}")

        if orderCnt < Consts.ORDER_MAX_SIZE and askOrderCnt < Consts.AA_REMAIN_CNT:
            macdDf = Upbit.get_latest_five_macd(market)
            # MACD 데이터프레임 출력 
            # print(macdDf)             
            buyCondition = (
                macdDf["trade_price"].iloc[-2] >  macdDf["trade_price"].iloc[-3] and                
                macdDf["trade_price"].iloc[-1] >=  macdDf["trade_price"].iloc[-2] and
                macdDf["high_price"].iloc[-1] - macdDf["trade_price"].iloc[-1] < 1    
            )

            print(f"macdDf[trade_price].iloc[-3]: {macdDf['trade_price'].iloc[-3]}")
            print(f"macdDf[trade_price].iloc[-2]: {macdDf['trade_price'].iloc[-2]}")
            print(f"macdDf[trade_price].iloc[-1]: {macdDf['trade_price'].iloc[-1]}")            
            print(f"macdDf[high_price].iloc[-1]: {macdDf['high_price'].iloc[-1]}")
            print(f"매수조건:{buyCondition}")

            if buyCondition:       
                bid_price = marketVo.trade_price - 0.5     
                resOrder = Upbit.bid_order(market, bid_price, Consts.ORDER_COIN_CNT)
                dbutil.insert_order(resOrder)
                print(f"매수 (추가): {resOrder.__dict__}")
                #오더수 1증가가
                orderCnt += 1             
        print(f"허용 오더 개수: {Consts.ORDER_MAX_SIZE}")  
        print(f"현재 오더 개수: {orderCnt}")

    except Exception as e:
        print(f"examine_bid 예외 발생: {str(e)}")

def sync_orders():
    for i in range(1, 100):
        orders = Upbit.get_open_list(market, i)
        if not orders:
           break
        print(f"주문(대기) 개수: {len(orders)}")
        for order in orders:
            try :
                dbutil.insert_order(order)    
                print(f"DB입력 (주문): {order}")
            except Exception as e:
                print(f"DB입력 예외 발생: {str(e)}")

        # 주문 리스트를 0.3초 대기 후 다음 페이지로 이동
        time.sleep(0.3)    
    print("주문 동기화 완료")


if __name__ == "__main__":
    # db를 초기화한다.(db가 존재하지 않으면 db를 생성한다.)
    dbutil.init()
    sync_orders()
    scheduler = BackgroundScheduler()

    # 1. 매시 14, 29, 44, 59분의 51~58초에 실행되는 작업
    target_minutes = [14, 29, 44, 59]
    target_seconds = list(range(57, 59))  # 51~58

    for m in target_minutes:
        for s in target_seconds:
            scheduler.add_job(examine_bid, 'cron', minute=m, second=s)

    # 2. 매 10초마다 실행되는 작업
    scheduler.add_job(transition_ask, 'cron', second='*/10')

    scheduler.start()  

    try:
        while True:
            time.sleep(1)
    except Exception as e:
        print(f"scheduler 실행 중 예외 발생: {str(e)}")
        scheduler.shutdown()