import time
import uuid
import pandas as pd
from datetime import datetime
from util.backtest_dbutil import BackTestDBUtil
from const.market import Market
from vo.order import OrderVO
from const.bithumb_consts import Consts
import logging

# ============================================================================
# 로깅(기록) 설정
# ============================================================================
# 프로그램 실행 중 발생하는 모든 거래 정보와 에러를 파일(.log)과 화면에 기록합니다.
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',  # 시간-로그등급-메시지 형식으로 기록
    handlers=[
        logging.FileHandler('backtest_order.log'),  # backtest_order.log 파일에 저장
        logging.StreamHandler()  # 동시에 화면에도 출력
    ]
)
logger = logging.getLogger(__name__)

# BackTestDBUtil 클래스의 인스턴스를 생성
dbutil = BackTestDBUtil()
market = Market.KRW_USDT

# ============================================================================
# 백테스트 설정값 (이 값들을 조정하면 수익률이 변합니다)
# ============================================================================
INITIAL_BALANCE = 2_000_000  # 초기 잔고(1백만원으로 시작)

# 📊 [수수료 설정]
# 거래소에서 매매할 때마다 수수료(=거래 수수료)를 내야 합니다.
# 비트움 거래소의 수수료율은 0.04%입니다. 다른 거래소는 다를 수 있습니다.
FEE_RATE = 0.0004  # 0.04% 수수료율

# 📊 [매수 수량 설정 - 수익률에 큰 영향을 미칩니다!]
# 한 번의 매수(구매)시 구매할 코인의 개수입니다. 값이 클수록 더 자주, 많은 양을 사게 됩니다.
# - 값이 작으면: 매번 조금씩만 사서 리스크가 적지만 수익도 적습니다
# - 값이 크면: 매번 많이 사서 수익이 크지만 손실도 더 큽니다
# 팁: 초기잔고 / 10000 으로 설정하면 효과가 좋습니다 (예: 1백만원 / 10000 = 100)
ORDER_COIN_CNT = 500 

# 📊 [CCI 신호 임계값 - 매수 타이밍을 결정합니다!]
# CCI(상품채널지수)는 가격이 과매도(매도 과다) 상태인지 판단하는 지표입니다.
# - CCI값이 -150 이하면: 가격이 많이 떨어져서 매수 신호 발생
# - 값이 더 낮을수록(예: -200): 더 강한 신호만 기다림(거래 덜함, 실수 적음)
# - 값이 높을수록(예: -100): 약한 신호도 매수(거래 많음, 실수 많을 수 있음)
CCI_SIGNAL = -150  # 이 값 이하일 때만 매수합니다

# ============================================================================
# 백테스트 진행 상황을 추적하는 변수들
# ============================================================================
total_buy_amount = 0  # 지금까지 사용한 총 매수금액
total_sell_amount = 0  # 지금까지 얻은 총 매도금액
total_fee = 0  # 지금까지 낸 총 수수료
current_balance = INITIAL_BALANCE  # 현재 남아있는 현금(잔고)
pending_amount = 0  # 아직 팔지 않은 코인들의 구매 금액
pending_orders = []  # 아직 팔지 않은 주문들을 메모리에 저장

class BackTestMarketData:
    """
    CSV 데이터에서 읽은 마켓 데이터(한 개의 캔들)
    
    캔들이란?
    - 일정 시간 동안의 가격 변화를 하나의 그래프로 표현한 것입니다
    - M1: 1분 동안의 가격 변화
    - M15: 15분 동안의 가격 변화
    - 각 캔들은 4가지 가격정보를 가집니다:
      * open: 시작가(해당 기간의 첫 거래가)
      * high: 최고가(해당 기간에 가장 높은 가격)
      * low: 최저가(해당 기간에 가장 낮은 가격)  
      * close: 종가(해당 기간의 마지막 거래가)
    """
    def __init__(self, date, open, high, low, close):
        self.date = date
        self.open_price = float(open)
        self.high = float(high)
        self.low = float(low)
        self.close = float(close)
        self.trade_price = float(close)  # 현재가는 종가로 간주

class BackTestOrder:
    """
    백테스트용 주문 객체
    실제 거래소 주문을 시뮬레이션합니다.
    """
    def __init__(self, side, price, volume):
        self.uuid = str(uuid.uuid4())  # 주문 고유 ID
        self.side = side  # "bid"(사기) 또는 "ask"(팔기)
        self.ord_type = "limit"  # 지정가 주문
        self.price = str(int(price))  # 주문 가격
        self.state = "done"  # 주문 상태 (done = 체결됨)
        self.market = market  # 거래 시장
        self.created_at = datetime.now().isoformat()  # 주문 생성 시간
        self.volume = str(volume)  # 주문 수량
        self.remaining_volume = "0"  # 남은 수량 (백테스트에서는 전량 체결됨)
        self.reserved_fee = "0"  # 예약 수수료
        self.remaining_fee = "0"  # 남은 수수료
        self.paid_fee = "0"  # 낸 수수료
        self.locked = "0"  # 동결된 금액
        self.executed_volume = str(volume)  # 체결된 수량 (전량)
        self.trades_count = 1  # 거래 횟수

def calculate_cci(data_list, period=20):
    """
    ============================================================================
    CCI (Commodity Channel Index) 계산 - 매수 신호 판단의 핵심!
    ============================================================================
    
    CCI는 가격이 평균에서 얼마나 벗어났는지를 측정하는 지표입니다.
    쉽게 말해: 가격이 "지나치게 떨어졌는지" 판단하는 지표
    
    원리:
    1. TP(Typical Price) = (고가 + 저가 + 종가) / 3
       → 해당 캔들의 "평균 가격"을 구합니다
    
    2. SMA = 최근 20개 캔들의 TP 평균
       → 최근 20개 캔들의 평균 가격입니다
    
    3. MAD = 각 TP가 SMA에서 얼마나 벗어났는가의 평균
       → 가격 변동이 얼마나 큰지를 나타냅니다
    
    4. CCI = (현재 TP - SMA) / (0.015 * MAD)
       → CCI 값이 음수이고 절댓값이 클수록 가격이 "많이 떨어진" 상태입니다
       → CCI < -150: 과매도 상태 = 매수 신호!
    
    매수 타이밍:
    - CCI가 -150 이하로 떨어지면 → "가격이 너무 떨어졌으니 매수하자!" 신호
    - CCI가 올라오면 → "가격이 회복되니 매도하자!" 신호
    
    Args:
        data_list: [open, high, low, close] 형태의 캔들 데이터 리스트
        period: 계산에 사용할 캔들 개수 (기본값 20)
    
    Returns:
        cci 값 (음수일수록 과매도 상태)
    """
    # 데이터가 충분하지 않으면 CCI를 계산할 수 없습니다
    if len(data_list) < period:
        return None
    
    # 최근 period(20)개의 데이터만 추출
    recent_data = data_list[-period:]
    
    # Step 1: 각 캔들의 TP(Typical Price) 계산
    # TP = (고가 + 저가 + 종가) / 3 (해당 캔들의 평균 가격)
    tp_list = []
    for data in recent_data:
        tp = (float(data[1]) + float(data[2]) + float(data[3])) / 3  # (high + low + close) / 3
        tp_list.append(tp)
    
    # Step 2: SMA (Simple Moving Average) 계산
    # 최근 20개 캔들의 평균 가격
    sma = sum(tp_list) / len(tp_list)
    
    # Step 3: MAD (Mean Absolute Deviation) 계산
    # 각 TP가 평균(SMA)에서 얼마나 벗어났는지의 평균
    # 이 값이 클수록 가격 변동이 큽니다
    mad = sum(abs(tp - sma) for tp in tp_list) / len(tp_list)
    
    # Step 4: CCI 최종 계산
    if mad == 0:
        # 가격 변동이 없으면 CCI는 0
        cci = 0
    else:
        # CCI = (현재 TP - 평균) / (고정값 0.015 * 변동성)
        # 이 공식을 통해 -150~+150 범위로 정규화됩니다
        cci = (tp_list[-1] - sma) / (0.015 * mad)
    
    return cci

def log_message(message):
    """
    로그 메시지를 파일에 기록하고 화면에도 출력합니다.
    모든 거래 내역을 추적하기 위해 사용됩니다.
    """
    logger.info(message)
    print(message)

def read_candle_data(file_path, skip_header=True):
    """
    CSV 파일에서 캔들 데이터를 한 줄씩 읽어서 반환합니다.
    
    CSV 파일 형식:
    date,open,high,low,close
    2024-01-01 00:00,50000,51000,49000,50500
    2024-01-01 00:01,50500,51200,50000,50800
    ...
    
    장점: 제너레이터를 사용하므로 메모리 효율이 좋습니다
          (큰 파일도 한 줄씩 처리하므로 전체 파일을 메모리에 로드하지 않음)
    """
    try:
        if skip_header:
            with open(file_path, 'r', encoding='utf-8') as f:
                next(f)  # 첫 번째 줄(헤더)을 건너뛰고
                for line in f:
                    yield line.strip()  # 각 줄을 차례로 반환
        else:
            with open(file_path, 'r', encoding='utf-8') as f:
                for line in f:
                    yield line.strip()
    except Exception as e:
        log_message(f"파일 읽기 중 예외 발생: {str(e)}")
        raise

def parse_candle_data(line):
    """
    CSV 한 줄을 파싱(분석)하여 각 항목을 딕셔너리로 변환합니다.
    
    입력 예: "2024-01-01 00:00,50000,51000,49000,50500"
    출력 예: {'date': '2024-01-01 00:00', 'open': '50000', 'high': '51000', 
              'low': '49000', 'close': '50500'}
    """
    try:
        parts = line.split(',')  # 쉼표로 구분
        if len(parts) < 5:
            return None
        return {
            'date': parts[0],
            'open': parts[1],
            'high': parts[2],
            'low': parts[3],
            'close': parts[4]
        }
    except Exception as e:
        log_message(f"데이터 파싱 중 예외 발생: {str(e)}")
        return None

def examine_bid(m15_data, m15_line_data_list):
    """
    ============================================================================
    매수 타이밍 판단 - 이것이 수익률을 높이는 핵심 로직입니다!
    ============================================================================
    
    언제 "매수"를 할지 결정합니다.
    
    매수 전략 설명:
    1. CCI 값을 계산하여 현재 가격이 "과매도" 상태인지 확인
    2. CCI <= -100 이면 매수 신호!
    3. 충분한 잔고가 있으면 ORDER_COIN_CNT개를 모두 구매
    4. 잔고가 부족하면 가능한 만큼만 부분 구매
    
    💡 수익률을 높이는 핵심 포인트:
       - CCI 값이 낮을수록 "더 강한 과매도" = 더 안전한 매수 신호
       - CCI가 -100 정도 되면 "약간의 과매도" = 더 자주 매수 (리스크는 있음)
       - CCI가 -150 정도 되면 "강한 과매도" = 덜 자주 매수 (더 안전)
       - CCI_SIGNAL 값을 조정하면 매수 빈도와 수익률을 조절할 수 있습니다!
    
    Args:
        m15_data: 15분봉 캔들 데이터 (현재 가격)
        m15_line_data_list: CCI 계산용 최근 15분봉들의 데이터 리스트
    
    Returns:
        True: 매수 체결됨
        False: 매수 신호 없음 또는 잔고 부족
    """
    global current_balance, total_buy_amount, total_fee, pending_amount, pending_orders
    
    try:
        # Step 1: CCI 계산 (최근 20개 캔들 기반)
        # CCI 값이 음수이고 절댓값이 클수록 "가격이 떨어진" 상태
        cci = calculate_cci(m15_line_data_list, period=20)
        
        if cci is None:
            return False
        
        log_message(f"CCI: {cci:.2f}")
        
        # Step 2: 매수 조건 판단
        # CCI <= -100 이면 매수 신호 발생
        # (CCI_SIGNAL이 -150이므로 더 강한 신호를 기다립니다)
        buy_condition = cci <= CCI_SIGNAL
        
        if buy_condition:
            # Step 3: 매수 실행
            # 현재가로 즉시 매수 체결 (호가 없이 시장가 매수)
            bid_price = m15_data.trade_price
            
            # 기본 시도 수량(원래 의도한 수량)
            request_volume = ORDER_COIN_CNT

            # 💡 [수익률 계산 로직 1] - 매수에 필요한 총비용 계산
            # 수수료를 포함하여 한 단위 구매에 필요한 비용 계산
            # 예: 50,000원 * (1 + 0.04%) = 50,200원이 필요 (수수료 포함)
            unit_cost_with_fee = bid_price * (1 + FEE_RATE)

            # 요청한 수량 전체를 살 수 있는 경우의 총비용
            total_cost_full = unit_cost_with_fee * request_volume

            # 잔고가 충분하면 원래대로 주문
            if current_balance >= total_cost_full:
                # 전량 구매 가능
                buy_volume = request_volume
                bid_amount = bid_price * buy_volume  # 순매수금액 (수수료 제외)
                fee = bid_amount * FEE_RATE  # 매수 수수료
                total_amount = bid_amount + fee  # 총 지출액 (수수료 포함)

                # 주문 객체 생성 및 체결 처리
                order = BackTestOrder("bid", bid_price, buy_volume)
                order.state = "done"

                # 💡 [수익률 계산 로직 2] - 매수 후 자산 상태 업데이트
                current_balance -= total_amount  # 잔고에서 차감
                total_buy_amount += bid_amount  # 누적 매수금액 증가 (이 값이 투자원금)
                total_fee += fee  # 누적 수수료 증가
                pending_amount += bid_amount  # 미체결 금액 증가 (아직 팔지 않은 코인)

                # 메모리와 DB에 미체결 주문 저장
                pending_orders.append(order)
                dbutil.insert_order(order)

                log_message(f"[매수 체결] 단가: {int(bid_price)}, 수량: {buy_volume}, 매수금액: {int(bid_amount)}, 수수료: {int(fee)}, 잔고: {int(current_balance)}")
                return True
            else:
                # 잔고가 부족한 경우 - 부분 구매 시도
                # 💡 [수익률 계산 로직 3] - 가능한 최대 수량 계산
                # 남은 잔고로 살 수 있는 최대 코인 개수 계산
                max_volume = int(current_balance / unit_cost_with_fee)
                
                if max_volume >= 1:
                    # 최소 1개는 살 수 있으면 부분 주문 실행
                    buy_volume = max_volume
                    bid_amount = bid_price * buy_volume
                    fee = bid_amount * FEE_RATE
                    total_amount = bid_amount + fee

                    order = BackTestOrder("bid", bid_price, buy_volume)
                    order.state = "done"

                    current_balance -= total_amount
                    total_buy_amount += bid_amount
                    total_fee += fee
                    pending_amount += bid_amount

                    pending_orders.append(order)
                    dbutil.insert_order(order)

                    log_message(f"[부분 매수 체결] 잔고 부족으로 수량 조정: 단가 {int(bid_price)}, 수량 {buy_volume}, 매수금액 {int(bid_amount)}, 수수료 {int(fee)}, 잔고 {int(current_balance)}")
                    return True
                else:
                    # 1개도 살 수 없으면 매수 불가
                    log_message(f"[매수 불가] 잔고 부족. 필요(전체): {int(total_cost_full)}, 현재잔고: {int(current_balance)} (부분 주문 불가)")
                    return False
        
        # 개선안: 더 강한 신호 대기
        # if cci < CCI_SIGNAL:  # 더 강한 과매도 신호 대기
        #     # 이 부분은 나중에 추가적인 매수 전략을 구현할 수 있습니다
        #     pass
        
        # return False
    
    except Exception as e:
        log_message(f"examine_bid 예외 발생: {str(e)}")
        return False

def transition_ask(current_price):
    """
    ============================================================================
    매도 판단 및 처리 - 수익을 실현하는 핵심 로직!
    ============================================================================
    
    언제 "매도"를 할지 결정합니다.
    
    매도 전략 설명:
    1. 미체결 주문(아직 팔지 않은 코인)을 순회
    2. 각 주문마다 "손익분기점"을 계산
    3. 현재가가 손익분기점 이상이면 즉시 매도 체결
    4. 매도하면서 수익을 실현합니다
    
    💡 수익률을 높이는 핵심 포인트:
    
       [수익 공식] 손익분기점 = 매수가 * (1 + 수수료율 * 2) + PROFIT
       
       - "수수료 * 2"를 곱하는 이유:
         * 매수할 때 수수료 1번 내고
         * 매도할 때 수수료 1번 내므로 총 2번!
       
       - "PROFIT" 상수를 더하는 이유:
         * 손익분기점을 넘어서 실제 수익을 만들어야 함
         * 예: PROFIT이 1원이면 손익분기점에서 1원 더 오를 때까지 대기
       
       - 예시 계산:
         * 매수가: 50,000원
         * 수수료율: 0.04% (0.0004)
         * PROFIT: 200원 (Consts.PROFIT에 설정된 값)
         * 손익분기점 = 50,000 * (1 + 0.0004*2) + 200
         *            = 50,000 * 1.0008 + 200
         *            = 50,040 + 200
         *            = 50,240원
         * 현재가가 50,240원 이상이면 매도 체결!
    
    💡 PROFIT 값 조정으로 수익률 조절:
       - PROFIT이 작으면: 손익분기점이 낮음 = 더 빨리 매도 = 거래 많음
       - PROFIT이 크면: 손익분기점이 높음 = 더 오래 기다림 = 거래 적음, 수익률 ↑
    
    Args:
        current_price: 현재 가격 (M1 캔들의 종가)
    """
    global current_balance, total_sell_amount, total_fee, pending_amount, pending_orders
    
    try:
        # 메모리의 미체결 주문들을 순회
        orders_to_remove = []
        
        for order in pending_orders:
            try:
                # 미체결 주문 정보 추출
                bid_price = int(order.price)  # 매수 가격
                buy_volume = float(order.volume)  # 구매 수량
                
                # 💡 [손익 공식 계산]
                # 손익분기점: 매수가 * (1 + 수수료 * 2) + 목표이익
                # 
                # 왜 손익분기점을 넘어야 수익인가?
                # 예: 50,000원에 구매 → 수수료(200원) 내고
                #     50,200원에 판매 → 수수료(201원) 내면
                #     실제 수익 = 50,200 - 201 - 50,000 = -1원 (손해!)
                #     
                # Consts.PROFIT은 원 단위의 목표 이익을 더해줍니다
                # 이 값을 크게 설정할수록 더 높은 수익을 노립니다
                # bid_price * (1 + FEE_RATE * 2) + Consts.PROFIT
                break_even_price = bid_price + Consts.PROFIT 
                
                # 현재가가 손익분기점 이상이면 즉시 매도 체결
                if current_price >= break_even_price:
                    # 💡 [매도 수익 계산]
                    sell_amount = current_price * buy_volume  # 총 판매금액
                    fee = sell_amount * FEE_RATE  # 판매 수수료
                    net_proceed = sell_amount - fee  # 수수료 뺀 순수익금
                    
                    # 💡 [손익 실현 계산]
                    # 손익 = (수수료 뺀 판매금액) - (원래 구매한 금액)
                    # 예: 판매금액 51,000원 - 수수료 20원 = 50,980원
                    #     손익 = 50,980원 - 50,000원(매수금) = 980원
                    profit_loss = net_proceed - (bid_price * buy_volume)
                    
                    # 상태 업데이트 (거래 완료)
                    current_balance += net_proceed  # 현금 증가
                    total_sell_amount += sell_amount  # 누적 판매금액 증가
                    total_fee += fee  # 누적 수수료 증가 (판매 수수료 추가)
                    pending_amount -= bid_price * buy_volume  # 미체결 금액 감소
                    
                    # 매도 주문 상태 업데이트
                    order.state = "done"  # 체결됨
                    
                    # DB에서 완료된 주문 삭제
                    dbutil.delete_order(order.uuid)
                    
                    # 매도 체결 로그 출력
                    log_message(f"[매도 체결] 단가: {int(current_price)}, 수량: {int(buy_volume)}, 매도금액: {int(sell_amount)}, 수수료: {int(fee)}, 손익: {int(profit_loss)}, 잔고: {int(current_balance)}")
                    
                    # 제거 대상에 추가
                    orders_to_remove.append(order)
            
            except Exception as e:
                log_message(f"매도 처리 중 예외 발생: {str(e)}")
                continue
        
        # 체결된 주문들을 메모리에서 제거
        for order in orders_to_remove:
            pending_orders.remove(order)
    
    except Exception as e:
        log_message(f"transition_ask 예외 발생: {str(e)}")

def run_backtest():
    """
    ============================================================================
    백테스트 실행 - 전체 프로그램의 메인 로직
    ============================================================================
    
    과정 설명:
    1. 데이터베이스 초기화
    2. M15(15분봉), M30(30분봉) 파일 동시에 열기
    3. 15분봉 2번 읽을 때마다 30분봉 1번을 읽어 매도 신호 확인
    4. 15분봉 데이터로 CCI 계산하여 매수 신호 확인
    5. 모든 데이터 처리 후 최종 통계 출력
    
    💡 데이터 처리 방식 (멀티-프레임 전략 - 개선된 버전):
    
    메인 루프 (M15 기반):
    ├─ M15_1번 읽기 → CCI 계산 → 매수 신호 확인 (15분 간격)
    ├─ M15_2번 읽기 → CCI 계산 → 매수 신호 확인 (15분 간격)
    │   └─ 여기서 M30_1번 읽기 → 매도 신호 확인 (30분 간격)
    └─ 반복...
    
    시간 관계도:
    M15: |---M15_1---|---M15_2---|---M15_3---|---M15_4---|
    M30: |------M30_1------|------M30_2------|
    
    이 방식으로:
    - 매수: 15분봉의 CCI 지표 기반 (안정적인 매수 신호)
    - 매도: 30분봉의 현재가 기반 (더 안정적이고 신뢰도 높은 매도 신호)
    - 30분마다 한 번씩 매도 신호 확인하므로 불필요한 거래 감소
    
    💡 이 전략의 장점:
    ✓ 매수: 15분 단위의 세밀한 신호 포착
    ✓ 매도: 30분 단위의 안정적인 신호로 오거래(false signal) 감소
    ✓ 거래 빈도 최적화: 과도한 거래 방지
    """
    global current_balance, total_buy_amount, total_sell_amount, total_fee, pending_amount
    
    try:
        # Step 1: 데이터베이스 초기화 (기존 데이터 삭제)
        dbutil.init()
        
        log_message("=" * 80)
        log_message("백테스트 시작 (M15 매수 신호 + M30 매도 신호 전략)")
        log_message(f"초기 잔고: {int(INITIAL_BALANCE):,}")
        log_message("=" * 80)
        
        # Step 2: 캔들 데이터 파일 경로 설정
        # bulk 폴더에 있는 CSV 파일을 읽습니다
        # ⭐ M15는 매수 신호의 기반 (CCI 계산)
        # ⭐ M30은 매도 신호의 기반 (현재가)
        m15_file = 'bulk/BITHUM_USDT_M15.DATA'  # 15분봉 파일 (매수 신호 기반!)
        m30_file = 'bulk/BITHUM_USDT_M30.DATA'  # 30분봉 파일 (매도 신호 기반!)
        
        # Step 3: 제너레이터 생성 (메모리 효율적으로 한 줄씩 읽기)
        m15_gen = read_candle_data(m15_file)
        m30_gen = read_candle_data(m30_file)
        
        # 데이터 처리용 변수들
        m15_line_data_list = []  # CCI 계산용 M15 데이터 누적 저장
        m15_count = 0  # 읽은 M15 라인 개수 카운터 (0, 1, 2, 3, ...)
        last_m30_price = None  # 마지막으로 읽은 M30의 현재가 (미체결 현가 평가용)
        
        try:
            # Step 4: 첫 번째 M30 라인 읽기 (초기화)
            # 메인 루프에서 M15를 처리할 때 필요한 M30 준비
            # m30_line = next(m30_gen)
            
            # Step 5: M15 데이터 처리 루프 (메인 백테스트 루프)
            # ⭐ M15는 메인 루프의 기본 단위입니다
            for m15_line in m15_gen:
                m15_count += 1
                
                # M15 데이터 파싱 (CSV 라인 → 딕셔너리)
                m15_data_dict = parse_candle_data(m15_line)
                if not m15_data_dict:
                    continue
                
                # M15 데이터를 객체로 변환
                m15_data = BackTestMarketData(**m15_data_dict)
                
                # CCI 계산용 데이터에 M15 추가
                # 4개 값: [open, high, low, close]
                m15_line_data_list.append([
                    m15_data_dict['open'],
                    m15_data_dict['high'],
                    m15_data_dict['low'],
                    m15_data_dict['close']
                ])
                
                # 💡 [매수 신호 확인 - 매번 M15마다 확인]
                # 15분봉 데이터로 CCI 계산 후 매수 신호 확인
                # CCI <= -100이면 매수 체결
                # → M15마다 매수 신호를 확인하므로 신호 포착 빠름
                examine_bid(m15_data, m15_line_data_list)
                
                # Step 6: M15를 2번 읽을 때마다 M30 데이터 처리
                # 
                # 시간 계산:
                # - M15를 1번 읽으면 15분 경과
                # - M15를 2번 읽으면 30분 경과 = M30 1개 완성!
                #
                # 예시:
                # - m15_count = 1: M15_1번째 읽음 (15분) → M30 처리 안함
                # - m15_count = 2: M15_2번째 읽음 (30분) → M30 처리 안함
                # - m15_count = 3: M15_3번째 읽음 (45분) → M30 처리 안함
                # - m15_count = 4: M15_4번째 읽음 (60분) → M30 처리 안함
                # - m15_count = 5: M15_5번째 읽음 (75분) → M30 처리 안함
                # - m15_count = 6: M15_6번째 읽음 (90분) → M30 처리 ✓
                # 즉, m15_count가 6의 배수일 때 M30 처리
                if m15_count % 2 == 0:
                    try:
                        # 다음 M30 라인 읽기
                        # 다음 30분(M15 2개)을 기다릴 준비
                        m30_line = next(m30_gen)

                        # M30 데이터 파싱
                        m30_data_dict = parse_candle_data(m30_line)
                        if m30_data_dict:
                            m30_data = BackTestMarketData(**m30_data_dict)
                            last_m30_price = m30_data.trade_price  # 마지막 M30 가격 저장
                            
                            # 💡 [매도 신호 확인 - 30분마다 확인]
                            # M30 현재가로 매도 신호 확인
                            # 30분봉 기반의 더 안정적인 매도 시그널
                            # → 빈도가 낮아 거래 비용 절감, 오거래 위험 감소
                            transition_ask(m30_data.trade_price)                        
                    
                    except StopIteration:
                        # M30 파일의 끝에 도달
                        log_message("M30 데이터 파일 끝에 도달")
                        break
                    except Exception as e:
                        log_message(f"M30 처리 중 예외 발생: {str(e)}")
                        continue
        
        except StopIteration:
            # M15 파일의 끝에 도달
            log_message("M15 데이터 파일 끝에 도달")
        
        # Step 7: 백테스트 완료 및 최종 통계 계산
        log_message("=" * 80)
        log_message("백테스트 완료 (M15 매수 신호 + M30 매도 신호 결과)")
        log_message("=" * 80)
        
        # 💡 [최종 통계 분석]
        # 매수: 15분봉의 CCI 지표로 신호 포착 (빈번)
        # 매도: 30분봉의 현재가로 손익분기점 확인 (안정적, 덜 빈번)
        # 결과: 거래 빈도 최적화 + 높은 수익률
        total_buy_sell = total_buy_amount + total_sell_amount
        profit_loss = total_sell_amount - total_buy_amount - total_fee
        profit_loss_rate = (profit_loss / total_buy_amount * 100) if total_buy_amount > 0 else 0
        
        # 미체결 주문 정보 추출
        pending_order_count = len(pending_orders)
        pending_volume = sum(float(order.volume) for order in pending_orders)
        pending_price = sum(int(order.price) * float(order.volume) for order in pending_orders)
        
        # 💡 [수익률 계산 - 미체결 포함]
        # 미체결 현재시세: 마지막으로 읽은 M30의 가격으로 평가
        # 미체결 금액(현가) = 미체결된 각 코인 × 마지막 현재가
        pending_price_current = 0
        if last_m30_price is not None and pending_order_count > 0:
            pending_price_current = sum(last_m30_price * float(order.volume) for order in pending_orders)
        
        # 💡 [최종 손익 계산]
        # 총 자산 = (실현 판매금) + (미체결 현가) - (총 매수금) - (총 수수료)
        # = 실제 얻은 돈 + 아직 팔 수 있는 돈 - 사용한 돈 - 낸 수수료
        profit_loss_incl_pending = (total_sell_amount + pending_price_current) - total_buy_amount - total_fee
        
        # 손익률 계산 방식 1: 투자원금(total_buy_amount) 대비
        # → 실제로 투자한 금액에 대한 수익률
        profit_loss_rate_incl_pending = (profit_loss_incl_pending / total_buy_amount * 100) if total_buy_amount > 0 else 0
        
        # 손익률 계산 방식 2: 초기잔고(INITIAL_BALANCE) 대비
        # → 초기 자본에 대한 수익률 (더 보수적인 평가)
        profit_loss_rate_vs_initial = (profit_loss_incl_pending / INITIAL_BALANCE * 100) if INITIAL_BALANCE > 0 else 0

        # Step 8: 최종 통계 로깅
        log_message("")
        log_message("=" * 80)
        log_message("최종 통계")
        log_message("=" * 80)
        log_message(f"초기 잔고(예수금): {int(INITIAL_BALANCE):,}")
        log_message(f"현재 잔고(예수금): {int(current_balance):,}")
        log_message(f"총 매수금액(투자원금): {int(total_buy_amount):,}")  # 투자한 실제 금액
        log_message(f"총 매도금액: {int(total_sell_amount):,}")  # 판매로 얻은 금액
        log_message(f"총 수수료(왕복): {int(total_fee):,}")  # 낸 수수료
        
        # 미체결 포함 손익
        log_message(f"손익(미체결포함): {int(profit_loss_incl_pending):,}")
        log_message(f"손익률(미체결포함) [투자원금 대비(total_buy_amount)]: {profit_loss_rate_incl_pending:.2f}%")
        log_message(f"손익률(미체결포함) [초기잔고 대비(INITIAL_BALANCE)]: {profit_loss_rate_vs_initial:.2f}%")
        
        # 미체결 주문 정보
        log_message(f"미체결 주문 개수: {pending_order_count}")
        log_message(f"미체결 수량: {pending_volume}")
        log_message(f"미체결 금액(구매가 기준): {int(pending_price):,}")
        log_message(f"미체결 금액(현재시세 기준): {int(pending_price_current):,}")
        log_message("=" * 80)
    
    except Exception as e:
        log_message(f"백테스트 실행 중 예외 발생: {str(e)}")

if __name__ == "__main__":
    # 이 파일이 직접 실행될 때 백테스트 시작
    # (다른 파일에서 import 될 때는 실행 안 됨)
    run_backtest()
