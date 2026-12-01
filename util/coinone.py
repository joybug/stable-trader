import time
import uuid
import hashlib
import json
import requests
import pandas as pd
from urllib.parse import urlencode
from datetime import datetime
from util.utils import Utils
from const.coinone_consts import Consts

class Coinone:
    """
    코인원(Coinone) 거래소 API 클래스
    """

    @staticmethod
    def get_today_price(market, to=None, count=1):
        """
        Coinone 차트 엔드포인트를 호출하여 오늘의 가격 정보를 가져옵니다.
        참고: https://docs.coinone.co.kr/reference/chart
        리턴타입: dict (upbit.py 의 경우 data[0]를 그대로 반환)
        """
        params = {"currency": market, "count": count}
        if to:
            params["to"] = to
        query_string = urlencode(params)
        url = f"{Consts.API_URL}/public/v2/chart?{query_string}"
        headers = {"accept": "application/json"}
        response = requests.get(url, headers=headers)
        data = response.json()
        if not data:
            raise Exception("차트 데이터를 반환하지 않았습니다.")
        return data[0]

    @staticmethod
    def get_order_list(market):
        """
        Coinone 활성 주문 목록을 조회합니다.
        참고: https://docs.coinone.co.kr/reference/find-active-orders
        API 엔드포인트: {Consts.API_URL}/v2.1/order/active_orders
        리턴타입: list of OrderVO
        'limit'을 100으로 설정하고 페이지 번호를 증가시키며 활성 주문 목록을 모두 축적합니다.
        각 API 요청 후 0.3초의 휴식 시간을 두어 연속 호출 시 부담을 줄입니다.
        """
        orders_accum = []
        page = 1

        while True:
            params = {
                'access_token': Consts.ACCESS_KEY,
                'market': market,
                'page': page,
                'limit': 100,
                'nonce': str(uuid.uuid4())
            }
            query_string = urlencode(params)
            signature = hashlib.sha512(query_string.encode()).hexdigest()
            params['signature'] = signature

            url = f"{Consts.API_URL}/v2.1/order/active_orders"
            response = requests.get(url, params=params)
            response_json = response.json()
            current_orders = response_json.get("active_orders", [])

            if not current_orders:
                break

            orders_accum.extend(current_orders)
            page += 1
            time.sleep(0.3)  # 다음 API 호출 전 0.3초 대기

        return Utils.parse_order_list(json.dumps(orders_accum))

    @staticmethod
    def get_open_list(market, page=1):
        """
        Coinone 활성(진행중) 주문 목록을 조회합니다.
        참고: https://docs.coinone.co.kr/v1.1/reference/find-active-orders
        리턴타입: list of OrderVO (upbit.py 의 get_open_list 와 동일)
        """
        params = {
            'access_token': Consts.ACCESS_KEY,
            'market': market,
            'page': page,
            'limit': 100,
            'status': 'active',
            'nonce': str(uuid.uuid4())
        }
        query_string = urlencode(params)
        signature = hashlib.sha512(query_string.encode()).hexdigest()
        params['signature'] = signature

        url = f"{Consts.API_URL}/v1.1/order/active"
        response = requests.get(url, params=params)
        return Utils.parse_order_list(response.text)

    @staticmethod
    def get_latest_five_macd(market):
        """
        Coinone 차트 엔드포인트를 이용해 15분봉 기준 최근 5개 데이터의 MACD를 계산합니다.
        참고: https://docs.coinone.co.kr/v1.1/reference/chart
        현재가는 'last' 필드를 사용하며, 리턴타입은 pandas DataFrame (upbit.py와 동일)
        """
        params = {
            'currency': market,
            'interval': '15m',
            'count': 5
        }
        query_string = urlencode(params)
        url = f"{Consts.API_URL}/v1.1/chart?{query_string}"
        response = requests.get(url, headers={"accept": "application/json"})
        data = response.json()
        df = pd.DataFrame(data)
        if df.empty:
            raise Exception("차트 데이터를 반환하지 않았습니다.")
        df = df.iloc[::-1].reset_index(drop=True)
        df["candle_date_time"] = pd.to_datetime(df["candle_date_time"])
        macd_short, macd_long, macd_signal = 12, 26, 9
        df["MACD_short"] = df["last"].ewm(span=macd_short, adjust=False).mean()
        df["MACD_long"] = df["last"].ewm(span=macd_long, adjust=False).mean()
        df["MACD"] = df["MACD_short"] - df["MACD_long"]
        df["MACD_signal"] = df["MACD"].ewm(span=macd_signal, adjust=False).mean()
        df["MACD_oscillator"] = df["MACD"] - df["MACD_signal"]
        df["MACD_sign"] = df["MACD"].gt(df["MACD_signal"]).map({True: "매수", False: "매도"})
        return df

    @staticmethod
    def get_market_data(market):
        """
        Coinone 티커 정보를 조회합니다.
        참고: https://docs.coinone.co.kr/v1.1/reference/ticker
        현재가는 응답 데이터의 'last' 필드를 사용하며, 리턴타입은 MarketDataVO (upbit.py와 동일)
        """
        params = {
            'currency': market,
        }
        url = f"{Consts.API_URL}/v1.1/ticker"
        response = requests.get(url, params=params, headers={"accept": "application/json"})
        if response.status_code != 200:
            raise Exception(f"티커 조회 실패: {response.status_code} - {response.text}")
        return Utils.parse_market_data(response.text)

    @staticmethod
    def order(market, price, volume, side):
        """
        Coinone 주문을 실행하는 내부 함수.
        side 가 "bid" 인 경우 매수, "ask" 인 경우 매도로 주문합니다.
        참고: 매수는 https://docs.coinone.co.kr/v1.1/reference/limit-buy,
             매도는 https://docs.coinone.co.kr/v1.1/reference/limit-sell 를 참조
        리턴타입: OrderVO (upbit.py의 order 함수와 동일)
        """
        params = {
            'access_token': Consts.ACCESS_KEY,
            'market': market,
            'price': str(price),
            'volume': str(volume),
            'side': side,
            'nonce': str(uuid.uuid4())
        }
        query_string = urlencode(params)
        signature = hashlib.sha512(query_string.encode()).hexdigest()
        params['signature'] = signature

        endpoint = '/v1.1/limit_buy' if side == "bid" else '/v1.1/limit_sell'
        url = f"{Consts.API_URL}{endpoint}"
        response = requests.post(url, data=params)
        if response.status_code != 201:
            raise Exception(f"주문 실패: {response.status_code} - {response.text}")
        return Utils.parse_order_data(response.text)

    @staticmethod
    def bid_order(market, price, volume):
        """
        Coinone 매수 주문 실행 함수.
        참고: https://docs.coinone.co.kr/v1.1/reference/limit-buy
        리턴타입: OrderVO
        """
        return Coinone.order(market, price, volume, side="bid")

    @staticmethod
    def ask_order(market, price, volume):
        """
        Coinone 매도 주문 실행 함수.
        참고: https://docs.coinone.co.kr/v1.1/reference/limit-sell
        리턴타입: OrderVO
        """
        return Coinone.order(market, price, volume, side="ask")


# 하위 호환성을 위한 함수 별칭 (기존 코드가 계속 작동하도록)
get_today_price = Coinone.get_today_price
get_order_list = Coinone.get_order_list
get_open_list = Coinone.get_open_list
get_latest_five_macd = Coinone.get_latest_five_macd
get_market_data = Coinone.get_market_data
order = Coinone.order
bidOrder = Coinone.bid_order
askOrder = Coinone.ask_order
