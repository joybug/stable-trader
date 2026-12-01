import time
import os
import datetime
from util.utils import Utils
from util.bithumb import Bithumb
from apscheduler.schedulers.background import BackgroundScheduler
from const.market import Market
from const.bithumb_consts import Consts
from util.dbutil import DBUtil
from vo.order import OrderVO


# DBUtil 클래스의 인스턴스를 생성
dbutil = DBUtil() 
market = Market.KRW_USDT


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

        # # 단건 주문조회
        # order_1 = Bithumb.get_order("C0866000000141665588")
        # order_2 = Bithumb.get_order("C0866000000141665553")
        
        # # order_1이 None이면 주문을 찾지 못한 것
        # if order_1 is None:
        #     print("주문을 찾지 못했습니다.")
        # else:
        #     print(order_1.__dict__)

        # order_2이 None이면 주문을 찾지 못한 것
        # if order_2 is None:
        #     print("주문을 찾지 못했습니다.")
        # else:
        #     print(order_2.__dict__)

    except Exception as e:
        print(f"check_order 예외 발생: {str(e)}")



if __name__ == "__main__":
    # db를 초기화한다.(db가 존재하지 않으면 db를 생성한다.)
    dbutil.init()


    # # 강제로 주문
    # resOrder = Bithumb.bid_order(market,1491,4)
    
    # # 주문 성공 시 DB에 주문 내역을 저장하여 트래킹합니다.
    # if resOrder:
    #     dbutil.insert_order(resOrder)
    #     print(f"매수 (추가): {resOrder.__dict__}")

    # # 강제로 주문
    # resOrder = Bithumb.bid_order(market,1490,4)

    # # 주문 성공 시 DB에 주문 내역을 저장하여 트래킹합니다.
    # if resOrder:
    #     dbutil.insert_order(resOrder)
    #     print(f"매수 (추가): {resOrder.__dict__}")

    scheduler = BackgroundScheduler()
    scheduler.add_job(check_order, 'interval', seconds=10)
    scheduler.start()

    try:
        while True:
            time.sleep(1)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()