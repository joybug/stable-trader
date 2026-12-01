import jwt 
import uuid
import hashlib
import time
import json
import logging
import requests
import pandas as pd
from urllib.parse import urlencode
from util.utils import Utils
from datetime import datetime
from const.bithumb_consts import Consts
from const.market import Market
from vo.market_data import MarketDataVO
from vo.stats import StatsVO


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


class Bithumb:
    """
    빗썸(Bithumb) 거래소 API 클래스
    """
    
    @staticmethod
    def get_today_price(market):
        """
        일별 캔들 데이터를 조회합니다.
        
        Args:
            market: 마켓 ID
            
        Returns:
            dict: 일별 캔들 데이터
        """
        url = "{}/v1/candles/days?count=1&market={}".format(Consts.API_URL, market)
        headers = {"accept": "application/json"}
        response = requests.get(url, headers=headers)
        data = json.loads(response.text)[0]
        return data

    @staticmethod
    def get_order(puuid):
        """
        UUID로 주문을 조회합니다.
        state 관계없이 uuid로 조회
        
        Args:
            uuid: 주문 UUID
            
        Returns:
            OrderVO: 주문 정보
        """
        # Set API parameters
        param = dict( uuid=puuid )

        # Generate access token
        query = urlencode(param).encode()
        hash = hashlib.sha512()
        hash.update(query)
        query_hash = hash.hexdigest()
        payload = {
            'access_key': Consts.ACCESS_KEY,
            'nonce': str(uuid.uuid4()),
            'timestamp': round(time.time() * 1000), 
            'query_hash': query_hash,
            'query_hash_alg': 'SHA512',
        }   
        jwt_token = jwt.encode(payload, Consts.SECRET_KEY)
        authorization_token = 'Bearer {}'.format(jwt_token)
        headers = {
        'Authorization': authorization_token
        }

        try:
            # Call API
            response = requests.get(Consts.API_URL + '/v1/order', params=param, headers=headers)
            # handle to success or fail
            # logger.info(f"get_order status_code: {response.status_code}")
            # logger.info(f"get_order response: {response.json()}")

            # response.status_code 가 404 면 주문을 찾지 못한 것 
            if response.status_code == 200:
                return Utils.parse_order(response.text)
            else:
                return None
        except Exception as err:
            # handle exception
            logger.info(f"get_order 실행 중 예외 발생: {str(err)}")

    
    @staticmethod
    def get_order_list(market, uuids):
        """
        UUID로 주문 리스트를 조회합니다.
        state가 'wait' 인 건들만 조회 됨,  state 관계없이 uuid로 조회 하려면 개별주문 조회(get_order)를 이용할 것 
        
        Args:
            market: 마켓 ID
            uuids: 주문 UUID 리스트
            
        Returns:
            list: OrderVO 객체 리스트
        """
        # Set API parameters
        param = dict(market=market, limit=100, page=1, order_by='desc')
        query = urlencode(param)
        uuid_query = '&'.join([f'uuids[]={uuid}' for uuid in uuids])
        query = query + "&" + uuid_query    
        # states_query = '&'.join([f'states[]={state}' for state in ['wait','done','cancel']])        
        # query = query + '&' + states_query

        # Generate access token
        hash = hashlib.sha512()
        hash.update(query.encode())
        query_hash = hash.hexdigest()
        payload = {
            'access_key': Consts.ACCESS_KEY,
            'nonce': str(uuid.uuid4()),
            'timestamp': round(time.time() * 1000), 
            'query_hash': query_hash,
            'query_hash_alg': 'SHA512',
        }   
        jwt_token = jwt.encode(payload, Consts.SECRET_KEY)
        authorization_token = 'Bearer {}'.format(jwt_token)
        headers = {
            'Authorization': authorization_token
        }

        try:
            url = "{}/v1/orders?{}".format(Consts.API_URL, query)
            response = requests.get(url, headers=headers)
            return Utils.parse_order_list(response.text)
        
        except Exception as e:
            logger.info(f"get_order_list 실행 중 예외 발생: {str(e)}")
            return []

    @staticmethod
    def get_latest_macd(period=14):
        """
        최근 2개의 15분봉 MACD 데이터를 조회합니다.
        
        Returns:
            DataFrame: MACD 지표가 포함된 데이터프레임
        """
        # Bithumb candlestic API 설정
        url = "{}/public/candlestick/USDT_KRW/30m?count={}".format(Consts.API_URL, period + 5)
        # MACD 지표 설정
        macd_long, macd_short, macd_signal = 26, 12, 9

        # Bithumb API를 통해 분별 캔들Stick 데이터를 가져옵니다.
        response = requests.get(url)
        data = response.json()

        # 캔들Stick 데이터를 Pandas DataFrame으로 변환합니다.
        df = pd.DataFrame(data["data"])
        df.columns = ["open_date", "open_price", "high_price", "low_price", "close_price", "volume"]

        # MACD 지표를 계산합니다.
        df["open_date"] = df["open_date"].apply(lambda x: datetime.fromtimestamp(x/1000))
        df["MACD_short"] = df["close_price"].ewm(span=macd_short).mean()
        df["MACD_long"] = df["close_price"].ewm(span=macd_long).mean()
        df["MACD"] = df.apply(lambda x: (x["MACD_short"] - x["MACD_long"]), axis=1)
        df["MACD_signal"] = df["MACD"].ewm(span=macd_signal).mean()
        df["MACD_oscillator"] = df.apply(lambda x: (x["MACD"] - x["MACD_signal"]), axis=1)
        # 매수/매도 신호를 생성합니다.
        df["MACD_sign"] = df.apply(lambda x: ("매수" if x["MACD"] > x["MACD_signal"] else "매도"), axis=1)

        # 결과를 리턴한다.
        return df.tail(5)

    @staticmethod
    def get_latest_cci(period=20):
        """
        CCI (Commodity Channel Index) 지표를 계산합니다.
        CCI 값이 -150 이하일 때 매수 신호로 판단합니다.
        
        Args:
            period: 계산에 사용할 캔들 개수 (기본값 20)
            
        Returns:
            DataFrame: CCI 지표가 포함된 데이터프레임
        """
        # Bithumb candlestick API 설정
        url = "{}/public/candlestick/USDT_KRW/30m?count={}".format(Consts.API_URL, period + 5)
        
        # Bithumb API를 통해 분별 캔들Stick 데이터를 가져옵니다.
        response = requests.get(url)
        data = response.json()
        
        # 캔들Stick 데이터를 Pandas DataFrame으로 변환합니다.
        df = pd.DataFrame(data["data"])
        df.columns = ["open_date", "open_price", "high_price", "low_price", "close_price", "volume"]
        
        # 데이터 타입 변환
        df["open_date"] = df["open_date"].apply(lambda x: datetime.fromtimestamp(x/1000))
        df["high_price"] = pd.to_numeric(df["high_price"])
        df["low_price"] = pd.to_numeric(df["low_price"])
        df["close_price"] = pd.to_numeric(df["close_price"])
        
        # CCI 계산: (Typical Price - SMA) / (0.015 * Mean Deviation)
        # Typical Price = (High + Low + Close) / 3
        df["typical_price"] = (df["high_price"] + df["low_price"] + df["close_price"]) / 3
        
        # SMA (Simple Moving Average) 계산
        df["sma"] = df["typical_price"].rolling(window=period).mean()
        
        # Mean Deviation 계산
        df["mean_dev"] = df["typical_price"].rolling(window=period).apply(
            lambda x: (abs(x - x.mean())).mean()
        )
        
        # CCI 계산
        df["CCI"] = (df["typical_price"] - df["sma"]) / (0.015 * df["mean_dev"])
        
        # CCI 값이 Consts.CCI_SIGNAL 이하면 매수 신호
        # logger.info("CCI_SIGNAL: {}".format(Consts.CCI_SIGNAL))

        df["CCI_sign"] = df["CCI"].apply(lambda x: ("매수" if x <= Consts.CCI_SIGNAL else "매도"))
        
        # 결과를 리턴한다.
        return df.tail(5)

    @staticmethod
    def get_market_data(market):
        """
        현재가 정보를 조회합니다.
        
        Args:
            market: 마켓 ID
            
        Returns:
            MarketDataVO: 시장 데이터 객체
        """
        url = "{}/v1/ticker?markets={}".format(Consts.API_URL, market)
        headers = {"accept": "application/json"}
        response = requests.get(url, headers=headers)
        return Utils.parse_market_data(response.text)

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
        return Bithumb.order(market, price, volume, 'bid')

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
        return Bithumb.order(market, price, volume, 'ask')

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
        # Set API parameters
        requestBody = dict(market=market, side=side, volume=volume, price=price, ord_type='limit')

        # Generate access token
        query = urlencode(requestBody).encode()
        hash = hashlib.sha512()
        hash.update(query)
        query_hash = hash.hexdigest()
        payload = {
            'access_key': Consts.ACCESS_KEY,
            'nonce': str(uuid.uuid4()),
            'timestamp': round(time.time() * 1000), 
            'query_hash': query_hash,
            'query_hash_alg': 'SHA512',
        }   
        jwt_token = jwt.encode(payload, Consts.SECRET_KEY)
        authorization_token = 'Bearer {}'.format(jwt_token)
        headers = {
        'Authorization': authorization_token,
        'Content-Type': 'application/json'
        }

        try:
            apiUrl = "{}/v1/orders".format(Consts.API_URL)
            response = requests.post(apiUrl, data=json.dumps(requestBody), headers=headers)
            return Utils.parse_order_data(response.text)
        except Exception as e:
            logger.info(f"order 실행 중 예외 발생: {str(e)}")

    @staticmethod
    def delete_order(order_uuid):
        """
        Bithumb 주문 취소를 요청합니다.
        
        Args:
            order_uuid: 주문 식별자
            
        Returns:
            OrderVO: 주문 취소 요청 결과
        """
        requestBody = {
            "uuid": order_uuid
        }
        query = urlencode(requestBody).encode()
        h = hashlib.sha512()
        h.update(query)
        query_hash = h.hexdigest()

        payload = {
            "access_key": Consts.ACCESS_KEY,
            "nonce": str(uuid.uuid4()),
            "timestamp": round(time.time() * 1000),
            "query_hash": query_hash,
            "query_hash_alg": "SHA512",
        }
        jwt_token = jwt.encode(payload, Consts.SECRET_KEY)
        authorization_token = f"Bearer {jwt_token}"
        headers = {
            "Authorization": authorization_token,
            "Content-Type": "application/json"
        }

        try:
            url = f"{Consts.API_URL}/v1/order/cancel"
            response = requests.post(url, data=json.dumps(requestBody), headers=headers)
            return Utils.parse_order_data(response.text)
        except Exception as e:
            logger.info(f"delete_order 실행 중 예외 발생: {str(e)}")

    @staticmethod
    def get_pending_ask_amount(market):
        """
        특정 마켓의 대기 중인 매도(ask) 주문 총 금액을 조회합니다.
        
        Args:
            market: 마켓 ID (예: KRW-BTC)
            
        Returns:
            float: 대기 중인 매도 주문의 총 금액 (price * remaining_volume의 합계)
        """
        # Set API parameters
        param = {
            'market': market,
            'state': 'wait',  # 체결 대기 상태
            'limit': 100,
            'page': 1,
            'order_by': 'desc'
        }
        query = urlencode(param)
        
        # Generate access token
        hash = hashlib.sha512()
        hash.update(query.encode())
        query_hash = hash.hexdigest()
        payload = {
            'access_key': Consts.ACCESS_KEY,
            'nonce': str(uuid.uuid4()),
            'timestamp': round(time.time() * 1000),
            'query_hash': query_hash,
            'query_hash_alg': 'SHA512',
        }
        jwt_token = jwt.encode(payload, Consts.SECRET_KEY)
        authorization_token = f'Bearer {jwt_token}'
        headers = {
            'Authorization': authorization_token
        }
        
        try:
            url = f"{Consts.API_URL}/v1/orders?{query}"
            response = requests.get(url, headers=headers)
            
            if response.status_code == 200:
                orders = response.json()
                
                # 매도(ask) 주문만 필터링하여 총 금액 계산
                total_ask_amount = 0.0
                for order in orders:
                    if order.get('side') == 'ask':
                        price = float(order.get('price', 0))
                        remaining_volume = float(order.get('remaining_volume', 0))
                        total_ask_amount += price * remaining_volume
                
                return total_ask_amount
            else:
                error_msg = f"get_pending_ask_amount API 호출 실패: {response.status_code}, 응답: {response.text}"
                raise Exception(error_msg)
                
        except requests.exceptions.RequestException as e:
            raise Exception(f"get_pending_ask_amount API 요청 중 네트워크 오류 발생: {str(e)}")
        except Exception as e:
            raise Exception(f"get_pending_ask_amount 실행 중 예외 발생: {str(e)}")

    @staticmethod
    def get_pending_bid_amount (market):
        """
        특정 마켓의 전체 매수(bid) 주문 총 금액을 조회합니다.
        체결 대기(wait) 및 체결 완료(done) 상태의 주문을 모두 포함합니다.
        
        Args:
            market: 마켓 ID (예: KRW-BTC)
            
        Returns:
            float: 매수 주문의 총 금액 (price * remaining_volume의 합계)
        """
        # Set API parameters - states를 사용하여 wait와 done 상태 모두 조회
        param = {
            'market': market,
            'limit': 100,
            'page': 1,
            'order_by': 'desc'
        }
        query = urlencode(param)
        # states 파라미터 추가 (배열 형태)
        states_query = '&'.join([f'states[]={state}' for state in ['wait']])
        query = query + '&' + states_query
        
        # Generate access token
        hash = hashlib.sha512()
        hash.update(query.encode())
        query_hash = hash.hexdigest()
        payload = {
            'access_key': Consts.ACCESS_KEY,
            'nonce': str(uuid.uuid4()),
            'timestamp': round(time.time() * 1000),
            'query_hash': query_hash,
            'query_hash_alg': 'SHA512',
        }
        jwt_token = jwt.encode(payload, Consts.SECRET_KEY)
        authorization_token = f'Bearer {jwt_token}'
        headers = {
            'Authorization': authorization_token
        }
        
        try:
            url = f"{Consts.API_URL}/v1/orders?{query}"
            response = requests.get(url, headers=headers)
            
            if response.status_code == 200:
                orders = response.json()

                #orders 내용출력
                #logger.info(f"orders: {orders}")

                #orders 내용을 파일로 출력
                # with open("orders.json", "w") as f:
                #     json.dump(orders, f, indent=4)
                
                # 매수(bid) 주문만 필터링하여 총 금액 계산
                pending_bid_amount  = 0.0
                for order in orders:
                    if order.get('side') == 'bid':
                        price = float(order.get('price', 0))
                        remaining_volume = float(order.get('remaining_volume', 0))
                        pending_bid_amount  += price * remaining_volume
                
                return pending_bid_amount 
            else:
                error_msg = f"get_pending_bid_amount  API 호출 실패: {response.status_code}, 응답: {response.text}"
                raise Exception(error_msg)
                

        except requests.exceptions.RequestException as e:
            raise Exception(f"get_pending_bid_amount  API 요청 중 네트워크 오류 발생: {str(e)}")
        except Exception as e:
            raise Exception(f"get_pending_bid_amount  실행 중 예외 발생: {str(e)}")

    @staticmethod
    def get_balance(currency):
        """
        특정 화폐의 보유 잔고를 조회합니다.
        
        Args:
            currency: 화폐 코드 (예: KRW, BTC)
            
        Returns:
            float: 보유 잔고 (balance)
        """
        # Set API parameters
        # reference: https://apidocs.bithumb.com/reference/%EC%A0%84%EC%B2%B4-%EA%B3%84%EC%A2%8C-%EC%A1%B0%ED%9A%8C
        # API requires no parameters for all accounts, or verify if filtering is needed.
        # The prompt says: "unit_currency 는 'KRW' 로 고정이다." -> usually implies endpoint parameter?
        # But v1/accounts doesn't explicitly take unit_currency in path, maybe query?
        # Let's use standard v1/accounts and filter.
        
        # NOTE: Bithumb v1/accounts response is a list of assets.
        
        payload = {
            'access_key': Consts.ACCESS_KEY,
            'nonce': str(uuid.uuid4()),
            'timestamp': round(time.time() * 1000)
        }
        
        # v1/accounts usually doesn't need query hash if no params? 
        # But let's check Bithumb signature requirements. 
        # Usually it requires signature even for no params.
        # Construct empty query or just signature payload?
        # Let's assume no query params for now as documentation 'reference' link implies list.
        
        # However, to be safe with auth, we follow the pattern:
        # If no query params, query_hash might obscure?
        # Let's look at `get_order_list` pattern.
        # It creates `query`.
        # If we have no params, `query` is empty string?
        # Let's Try to filter by currency if possible. 
        # But Docs say 'View All Accounts'.
        
        # To be safe and consistent with existing auth, we'll assume we just need to sign the payload.
        # But Bithumb might require query_hash in payload.
        # If query is empty, hash of empty string?
        
        # Let's check if we can pass include_currency?
        # Only 'markets' is common.
        
        # Let's implement with empty query logic.
        
        query = ""
        hash = hashlib.sha512()
        hash.update(query.encode())
        query_hash = hash.hexdigest()
        
        payload.update({
            'query_hash': query_hash,
            'query_hash_alg': 'SHA512',
        })
        
        jwt_token = jwt.encode(payload, Consts.SECRET_KEY)
        authorization_token = f'Bearer {jwt_token}'
        headers = {
            'Authorization': authorization_token
        }
        
        try:
            url = f"{Consts.API_URL}/v1/accounts"
            response = requests.get(url, headers=headers)
            
            if response.status_code == 200:
                assets = response.json()
                # assets is list of dicts: [{'currency': 'KRW', 'balance': '...', ...}, ...]
                # Assets 내용 출력
                # logger.info(f"assets: {assets}")
                
                for asset in assets:
                    if asset.get('currency') == currency:
                        # logger.info(f"asset: {asset}")                        
                        if currency == 'KRW':
                            # logger.info(f"KRW asset: {asset}")     
                            # 최종 반환 값 ( 소수점 버림 ) , balance 에 locked 금액이 반영되어 있으므로 locked 금액을 다시 뺄필요 없음
                            return int(float(asset.get('balance', 0)))
                        else:
                            # 최종 반환 값 ( 1의 자리까지 반올림 )
                            return round(float(asset.get('balance', 0)) * float(asset.get('avg_buy_price', 0)))
                
                return 0 # Not found implies 0 balance
                
            else:
                raise Exception(f"get_purchased_amount API 호출 실패: {response.status_code}, 응답: {response.text}")
                
        except Exception as e:
            raise Exception(f"get_purchased_amount 실행 중 예외 발생: {str(e)}")

    def get_total_holding_asset(market):

        payload = {
            'access_key': Consts.ACCESS_KEY,
            'nonce': str(uuid.uuid4()),
            'timestamp': round(time.time() * 1000)
        }
        
        # v1/accounts usually doesn't need query hash if no params? 
        # But let's check Bithumb signature requirements. 
        # Usually it requires signature even for no params.
        # Construct empty query or just signature payload?
        # Let's assume no query params for now as documentation 'reference' link implies list.
        
        # However, to be safe with auth, we follow the pattern:
        # If no query params, query_hash might obscure?
        # Let's look at `get_order_list` pattern.
        # It creates `query`.
        # If we have no params, `query` is empty string?
        # Let's Try to filter by currency if possible. 
        # But Docs say 'View All Accounts'.
        
        # To be safe and consistent with existing auth, we'll assume we just need to sign the payload.
        # But Bithumb might require query_hash in payload.
        # If query is empty, hash of empty string?
        
        # Let's check if we can pass include_currency?
        # Only 'markets' is common.
        
        # Let's implement with empty query logic.
        
        query = ""
        hash = hashlib.sha512()
        hash.update(query.encode())
        query_hash = hash.hexdigest()
        
        payload.update({
            'query_hash': query_hash,
            'query_hash_alg': 'SHA512',
        })
        
        jwt_token = jwt.encode(payload, Consts.SECRET_KEY)
        authorization_token = f'Bearer {jwt_token}'
        headers = {
            'Authorization': authorization_token
        }
        
        try:
            url = f"{Consts.API_URL}/v1/accounts"
            response = requests.get(url, headers=headers)
            
            if response.status_code == 200:
                assets = response.json()
                # assets is list of dicts: [{'currency': 'KRW', 'balance': '...', ...}, ...]
                # Assets 내용 출력
                # logger.info(f"assets: {assets}")
                # assests를 json파일로 출력
                # with open("assets.json", "w") as f:
                #     json.dump(assets, f)
                
                total_asset = 0

                # 현재 테더가격을 조회
                marketVo = Bithumb.get_market_data(market) 

                for asset in assets:                   
                    # KRW 와 USDT만                         
                    if asset.get('currency') == 'KRW':
                        # logger.info(f"KRW asset: {asset}")                              
                        # balance + locked 금액
                        total_asset += round(float(asset.get('balance', 0))+float(asset.get('locked', 0)))
                    elif asset.get('currency') == 'USDT':
                        # balnce + locked 수량 * USDT현재가격
                        # logger.info(f"USDT asset: {asset}") 
                        total_asset += round( (float(asset.get('balance', 0))+float(asset.get('locked', 0))) * marketVo.trade_price) 
                
                return total_asset
                
            else:
                raise Exception(f"get_total_holding_asset API 호출 실패: {response.status_code}, 응답: {response.text}")
                
        except Exception as e:
            raise Exception(f"get_total_holding_asset 실행 중 예외 발생: {str(e)}")

    def get_current_stats(market):
        try:
            stats = StatsVO()
            # 현재 시각
            now = datetime.now()            
            stats.year = now.year
            stats.month = f"{now.month:02}"
            stats.day = f"{now.day:02}"
            
            stats.remaining_buy = Bithumb.get_pending_bid_amount(market) 
            stats.balance = Bithumb.get_balance("KRW") - stats.remaining_buy            
            stats.remaining_sell = Bithumb.get_pending_ask_amount(market)
            # market ex) KRW-BTC -> BTC
            currency = market.split('-')[1]
            stats.executed_buy = Bithumb.get_balance(currency) - stats.remaining_sell
            stats.total_buy = stats.remaining_buy + stats.executed_buy
            stats.assets = stats.balance + stats.remaining_buy + stats.executed_buy + stats.remaining_sell
            stats.created_at = now.strftime("%Y-%m-%d %H:%M:%S")

            return stats
        except Exception as e:
            raise Exception(f"get_current_stats 실행 중 예외 발생: {str(e)}")

    # 단기 RSI 지표를 리턴한다. (비썸 차트 설정과 동일)
    @staticmethod
    def get_latest_rsi(period=14, smoothing_period=14):
        """
        최근 5개의 30분봉 RSI 데이터를 조회합니다.
        비썸 차트 설정: RSI(14) + SMA 스무딩
        
        Args:
            period: RSI 계산 기간 (기본값 14)
            smoothing_period: 평균 계산에 사용할 SMA 기간 (기본값 14)
        
        Returns:
            DataFrame: RSI 지표가 포함된 데이터프레임
        """
        try:
            # Bithumb candlestick API 설정
            count = max(200, (period + smoothing_period) * 3)
            url = "{}/public/candlestick/USDT_KRW/30m?count={}".format(Consts.API_URL, count)
            
            # Bithumb API를 통해 30분봉 캔들 데이터를 가져옵니다.
            response = requests.get(url)
            data = response.json()
            
            # 캔들 데이터를 Pandas DataFrame으로 변환합니다.
            df = pd.DataFrame(data["data"])
            # Bithumb API 응답 순서: [기준 시간, 시가, 종가, 고가, 저가, 거래량]
            df.columns = ["open_date", "open_price", "close_price", "high_price", "low_price", "volume"]
            
            # 데이터 타입 변환
            df["open_date"] = df["open_date"].apply(lambda x: datetime.fromtimestamp(x/1000))
            df["close_price"] = pd.to_numeric(df["close_price"])
            
            # RSI 계산 (SMA 방식 - 비썸 차트 설정)
            # 1. 가격 변화 계산
            delta = df["close_price"].diff()
            
            # 2. 상승분과 하락분 분리
            gain = delta.where(delta > 0, 0)
            loss = -delta.where(delta < 0, 0)
            
            # 3. Wilder's Smoothing (RMA) 로 평균 계산 (빗썸/트레이딩뷰 표준)
            # Wilder's Smoothing은 alpha=1/period인 EMA와 동일합니다.
            avg_gain = gain.ewm(alpha=1/smoothing_period, min_periods=smoothing_period, adjust=False).mean()
            avg_loss = loss.ewm(alpha=1/smoothing_period, min_periods=smoothing_period, adjust=False).mean()
            
            # 4. RS (Relative Strength) 계산
            rs = avg_gain / avg_loss.replace(0, 1e-10)
            
            # 5. RSI 계산
            df["RSI"] = 100 - (100 / (1 + rs))
            
            # RSI 신호 생성 (30 이하: 과매도/매수, 70 이상: 과매수/매도)
            df["RSI_sign"] = df["RSI"].apply(lambda x: "매수" if x <= 30 else ("매도" if x >= 70 else "중립"))
            
            # 결과를 리턴한다.
            return df.tail(5)
        except Exception as e:
            raise Exception(f"get_latest_rsi 실행 중 예외 발생: {str(e)}")



    @staticmethod
    def get_soar_indicators():
        """
        '급등 타이밍' 및 '급등 매도 타이밍' 전략을 위한 30분봉 기준 지표들을 종합적으로 계산하여 반환합니다.
        
        Returns:
            DataFrame: 다음 지표가 포함된 데이터프레임 (최근 5개 행 반환)
                - Candle: open_price, close_price, high_price, low_price
                - MA: MA5, MA20, MA60
                - CCI(14)
                - MACD(12,26,9): MACD, MACD_signal
                - RSI(14)
        """
        try:
            # 1. 캔들 데이터 조회 (여유있게 200개 조회)
            url = "{}/public/candlestick/USDT_KRW/30m?count=200".format(Consts.API_URL)
            response = requests.get(url)
            data = response.json()
            
            df = pd.DataFrame(data["data"])
            df.columns = ["open_date", "open_price", "close_price", "high_price", "low_price", "volume"]
            
            # 데이터 타입 변환
            df["open_date"] = df["open_date"].apply(lambda x: datetime.fromtimestamp(x/1000))
            df["close_price"] = pd.to_numeric(df["close_price"])
            df["high_price"] = pd.to_numeric(df["high_price"])
            df["low_price"] = pd.to_numeric(df["low_price"])
            
            # 2. 이동평균선(MA) 계산
            df["MA5"] = df["close_price"].rolling(window=5).mean()
            df["MA20"] = df["close_price"].rolling(window=20).mean()
            df["MA60"] = df["close_price"].rolling(window=60).mean()
            
            # 3. CCI(14) 계산
            # Typical Price
            period_cci = 14
            df["tp"] = (df["high_price"] + df["low_price"] + df["close_price"]) / 3
            df["sma_tp"] = df["tp"].rolling(window=period_cci).mean()
            df["mean_dev"] = df["tp"].rolling(window=period_cci).apply(lambda x: (abs(x - x.mean())).mean())
            df["CCI"] = (df["tp"] - df["sma_tp"]) / (0.015 * df["mean_dev"])
            
            # 4. MACD(12, 26, 9) 계산
            macd_short, macd_long, macd_signal = 12, 26, 9
            df["MACD_short"] = df["close_price"].ewm(span=macd_short, adjust=False).mean()
            df["MACD_long"] = df["close_price"].ewm(span=macd_long, adjust=False).mean()
            df["MACD"] = df["MACD_short"] - df["MACD_long"]
            df["MACD_signal"] = df["MACD"].ewm(span=macd_signal, adjust=False).mean()
            df["MACD_oscillator"] = df["MACD"] - df["MACD_signal"]
            
            # 5. RSI(14) 계산 (Wilder's Smoothing 방식 - 빗썸/트레이딩뷰 표준)
            period_rsi = 14
            delta = df["close_price"].diff()
            gain = delta.where(delta > 0, 0)
            loss = -delta.where(delta < 0, 0)
            
            avg_gain = gain.ewm(alpha=1/period_rsi, min_periods=period_rsi, adjust=False).mean()
            avg_loss = loss.ewm(alpha=1/period_rsi, min_periods=period_rsi, adjust=False).mean()
            
            rs = avg_gain / avg_loss.replace(0, 1e-10)
            df["RSI"] = 100 - (100 / (1 + rs))
            
            return df.tail(5)
            
        except Exception as e:
            raise Exception(f"get_soar_indicators 실행 중 예외 발생: {str(e)}")

    @staticmethod
    def get_avg_buy_price(currency):
        """
        특정 화폐의 평균 구매가를 조회합니다.
        
        Args:
            currency: 화폐 코드 (예: KRW, BTC)
            
        Returns:
            int: 평균 구매가
        """
        payload = {
            'access_key': Consts.ACCESS_KEY,
            'nonce': str(uuid.uuid4()),
            'timestamp': round(time.time() * 1000)
        }
        
        query = ""
        hash = hashlib.sha512()
        hash.update(query.encode())
        query_hash = hash.hexdigest()
        
        payload.update({
            'query_hash': query_hash,
            'query_hash_alg': 'SHA512',
        })
        
        jwt_token = jwt.encode(payload, Consts.SECRET_KEY)
        authorization_token = f'Bearer {jwt_token}'
        headers = {
            'Authorization': authorization_token
        }
        
        try:
            url = f"{Consts.API_URL}/v1/accounts"
            response = requests.get(url, headers=headers)
            
            if response.status_code == 200:
                assets = response.json()
                # assets is list of dicts: [{'currency': 'KRW', 'balance': '...', ...}, ...]
                # Assets 내용 출력
                # logger.info(f"assets: {assets}")
                
                for asset in assets:
                    if asset.get('currency') == currency:
                        # 최종 반환 값 ( 소수점 버림 )
                        return int(asset.get('avg_buy_price', 0))
                
                return 0 # Not found implies 0 balance
                
            else:
                raise Exception(f"get_purchased_amount API 호출 실패: {response.status_code}, 응답: {response.text}")
                
        except Exception as e:
            raise Exception(f"get_purchased_amount 실행 중 예외 발생: {str(e)}")

# 하위 호환성을 위한 함수 별칭 (기존 코드가 계속 작동하도록)
get_today_price = Bithumb.get_today_price
get_order = Bithumb.get_order
get_order_list = Bithumb.get_order_list
get_latest_macd = Bithumb.get_latest_macd
get_latest_cci = Bithumb.get_latest_cci
get_market_data = Bithumb.get_market_data
bidOrder = Bithumb.bid_order
askOrder = Bithumb.ask_order
order = Bithumb.order
delete_order = Bithumb.delete_order
get_pending_ask_amount = Bithumb.get_pending_ask_amount
get_pending_bid_amount  = Bithumb.get_pending_bid_amount 
get_balance = Bithumb.get_balance
get_total_holding_asset = Bithumb.get_total_holding_asset
get_current_stats = Bithumb.get_current_stats
get_latest_rsi = Bithumb.get_latest_rsi
get_soar_indicators = Bithumb.get_soar_indicators
get_avg_buy_price = Bithumb.get_avg_buy_price
