import jwt
import uuid
import hashlib
import time
import json
import requests
import pandas as pd
from util.utils import Utils
from urllib.parse import urlencode, unquote
from datetime import datetime
from const import upbit_consts

Consts = upbit_consts.Consts


class Upbit:
    """
    업비트(Upbit) 거래소 API 클래스
    """
    
    @staticmethod
    def get_today_price(market, to=None, count=1):
        """
        일별 캔들 데이터를 조회합니다.
        
        Args:
            market: 마켓 ID (예: KRW-BTC)
            to: 마지막 캔들 시각 (포맷: yyyy-MM-dd'T'HH:mm:ss'Z' or yyyy-MM-dd HH:mm:ss)
            count: 캔들 개수 (최대 200개)
            
        Returns:
            dict: 일별 캔들 데이터
        """
        params = {"market": market, "count": count}
        if to:
            params["to"] = to
        query_string = urlencode(params)
        url = f"{Consts.API_URL}/v1/candles/days?{query_string}"
        headers = {"accept": "application/json"}
        response = requests.get(url, headers=headers)
        data = response.json()
        if not data:
            raise Exception("일별 캔들 데이터를 반환하지 않았습니다.")
        return data[0]

    @staticmethod
    def get_order_list(market, uuids):
        """
        UUID로 주문 리스트를 조회합니다.
        
        Args:
            market: 마켓 ID
            uuids: 주문 UUID 리스트
            
        Returns:
            list: OrderVO 객체 리스트
        """
        params = {
            'uuids[]': uuids,
            'market': market,
            'limit': 100,
            'page': 1,
            'order_by': 'desc'
        }

        query_string = unquote(urlencode(params, doseq=True)).encode("utf-8")
        m = hashlib.sha512()
        m.update(query_string)
        query_hash = m.hexdigest()

        payload = {
            'access_key': Consts.ACCESS_KEY,
            'nonce': str(uuid.uuid4()),
            'query_hash': query_hash,
            'query_hash_alg': 'SHA512',
        }

        jwt_token = jwt.encode(payload, Consts.SECRET_KEY)
        authorization = 'Bearer {}'.format(jwt_token)
        headers = {
          'Authorization': authorization,
        }

        try:
            response = requests.get(Consts.API_URL + '/v1/orders/uuids', params=params, headers=headers)
            orders = Utils.parse_order_list(response.text)
            return orders
        except Exception as e:
            print(f"get_order_list 실행 중 예외 발생: {str(e)}")

    @staticmethod
    def get_open_list(market, page=1):
        """
        대기 중인 주문 리스트를 조회합니다.
        
        Args:
            market: 마켓 ID
            page: 페이지 번호
            
        Returns:
            list: OrderVO 객체 리스트
        """
        params = {
            'states[]': ['wait','watch'],
            'market': market,
            'limit': 100,
            'page': {page},
            'order_by': 'desc'
        }

        query_string = unquote(urlencode(params, doseq=True)).encode("utf-8")
        m = hashlib.sha512()
        m.update(query_string)
        query_hash = m.hexdigest()

        payload = {
            'access_key': Consts.ACCESS_KEY,
            'nonce': str(uuid.uuid4()),
            'query_hash': query_hash,
            'query_hash_alg': 'SHA512',
        }

        jwt_token = jwt.encode(payload, Consts.SECRET_KEY)
        authorization = 'Bearer {}'.format(jwt_token)
        headers = {
          'Authorization': authorization,
        }

        try:     
            response = requests.get(Consts.API_URL + '/v1/orders/open', params=params, headers=headers)
            orders = Utils.parse_order_list(response.text)
            return orders
        except Exception as e:
            print(f"get_open_list 실행 중 예외 발생: {str(e)}")

    @staticmethod
    def get_latest_five_macd(market):
        """
        최근 5개의 15분봉 MACD 데이터를 조회합니다.
        
        Args:
            market: 마켓 ID
            
        Returns:
            DataFrame: MACD 지표가 포함된 데이터프레임
        """
        url = f"{Consts.API_URL}/v1/candles/minutes/15?market={market}&count=5"
        response = requests.get(url, headers={"accept": "application/json"})
        data = response.json()
        df = pd.DataFrame(data)
        df = df.iloc[::-1].reset_index(drop=True)
        df["candle_date_time_kst"] = pd.to_datetime(df["candle_date_time_kst"])
        macd_short, macd_long, macd_signal = 12, 26, 9
        df["MACD_short"] = df["trade_price"].ewm(span=macd_short, adjust=False).mean()
        df["MACD_long"] = df["trade_price"].ewm(span=macd_long, adjust=False).mean()
        df["MACD"] = df["MACD_short"] - df["MACD_long"]
        df["MACD_signal"] = df["MACD"].ewm(span=macd_signal, adjust=False).mean()
        df["MACD_oscillator"] = df["MACD"] - df["MACD_signal"]
        df["MACD_sign"] = df["MACD"].gt(df["MACD_signal"]).map({True: "매수", False: "매도"})
        return df

    @staticmethod
    def get_market_data(market):
        """
        현재가 정보를 조회합니다.
        
        Args:
            market: 마켓 ID
            
        Returns:
            MarketDataVO: 시장 데이터 객체
        """
        url = f"{Consts.API_URL}/v1/ticker?markets={market}"
        headers = {"accept": "application/json"}
        response = requests.get(url, headers=headers)
        if response.status_code != 200:
            raise Exception(f"티커 조회 실패: {response.status_code} - {response.text}")
        return Utils.parse_market_data(response.text)

    @staticmethod
    def order(market, price, volume, side):
        """
        주문을 실행합니다.
        
        Args:
            market: 마켓 ID
            price: 주문 가격
            volume: 주문 수량
            side: 주문 종류 (bid: 매수, ask: 매도)
            
        Returns:
            OrderVO: 주문 결과 객체
        """
        request_body = {
            "market": market,
            "side": side,
            "volume": str(volume),
            "price": str(price),
            "ord_type": "limit"
        }

        query = urlencode(request_body)
        hash_obj = hashlib.sha512()
        hash_obj.update(query.encode())
        query_hash = hash_obj.hexdigest()

        payload = {
            'access_key': Consts.ACCESS_KEY,
            'nonce': str(uuid.uuid4()),
            'query_hash': query_hash,
            'query_hash_alg': 'SHA512',
        }

        jwt_token = jwt.encode(payload, Consts.SECRET_KEY)
        authorization_token = f'Bearer {jwt_token}'

        headers = {
            'Authorization': authorization_token,
            'Content-Type': 'application/json'
        }

        try:
            url = f"{Consts.API_URL}/v1/orders"
            response = requests.post(url, data=json.dumps(request_body), headers=headers)

            if response.status_code != 201:
                raise Exception(f"주문 실패: {response.status_code} - {response.text}")

            return Utils.parse_order_data(response.text)

        except Exception as e:
            print(f"order() 예외 발생: {str(e)}")
            raise

    @staticmethod
    def bid_order(market, price, volume):
        """
        매수 주문을 실행합니다.
        
        Args:
            market: 마켓 ID
            price: 주문 가격
            volume: 주문 수량
            
        Returns:
            OrderVO: 주문 결과 객체
        """
        return Upbit.order(market, price, volume, side="bid")

    @staticmethod
    def ask_order(market, price, volume):
        """
        매도 주문을 실행합니다.
        
        Args:
            market: 마켓 ID
            price: 주문 가격
            volume: 주문 수량
            
        Returns:
            OrderVO: 주문 결과 객체
        """
        return Upbit.order(market, price, volume, side="ask")

    @staticmethod
    def delete_order(order_uuid):
        """
        주문을 취소합니다.
        
        Args:
            order_uuid: 주문 UUID
            
        Returns:
            OrderVO: 취소된 주문 정보
        """
        params = {    
            "uuid": order_uuid
        }
        query_string = unquote(urlencode(params, doseq=True)).encode("utf-8")
        m_hash = hashlib.sha512()
        m_hash.update(query_string)
        query_hash = m_hash.hexdigest()
        payload = {
            'access_key': Consts.ACCESS_KEY,
            'nonce': str(uuid.uuid4()),
            'query_hash': query_hash,
            'query_hash_alg': 'SHA512',
        }

        jwt_token = jwt.encode(payload, Consts.SECRET_KEY)
        authorization = 'Bearer {}'.format(jwt_token)
        headers = {
            'Authorization': authorization,
            'Content-Type': 'application/json'
        }

        try:
            url = f"{Consts.API_URL}/v1/order"
            response = requests.delete(url, params=params, headers=headers)
            if response.status_code != 200:
                raise Exception(f"주문 취소 실패: {response.status_code} - {response.text}")
            return Utils.parse_order_data(response.text)
        except Exception as e:
            print(f"delete_order 실행 중 예외 발생: {str(e)}")


# 하위 호환성을 위한 함수 별칭 (기존 코드가 계속 작동하도록)
get_today_price = Upbit.get_today_price
get_order_list = Upbit.get_order_list
get_open_list = Upbit.get_open_list
get_latest_five_macd = Upbit.get_latest_five_macd
get_market_data = Upbit.get_market_data
order = Upbit.order
bidOrder = Upbit.bid_order
askOrder = Upbit.ask_order
delete_order = Upbit.delete_order