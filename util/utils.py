import os
import sys
import logging
import json
import asyncio
import telegram
from dotenv import load_dotenv
from vo.market_data import MarketDataVO
from vo.order import OrderVO


class Utils:
    """
    유틸리티 함수들을 모아놓은 클래스
    """
    
    @staticmethod
    def convert_to_number(value):
        """
        문자열을 숫자(int 또는 float)로 변환합니다.
        
        Args:
            value: 변환할 값
            
        Returns:
            int 또는 float 타입의 숫자, 변환 실패시 원래 값 반환
        """
        try:
            # 이미 int나 float 타입인 경우 그대로 반환
            if isinstance(value, (int, float)):
                return value
            # 소수점이 있는 경우 float로 변환
            if '.' in value:
                return float(value)
            # 소수점이 없는 경우 int로 변환
            else:
                return int(value)
        except ValueError:
            # 변환할 수 없는 경우 원래 값을 반환
            return value
    
    @staticmethod
    def parse_market_data(response_text):
        """
        API 응답 텍스트를 MarketDataVO 객체로 파싱합니다.
        
        Args:
            response_text: JSON 형태의 응답 텍스트
            
        Returns:
            MarketDataVO 객체
        """
        data = json.loads(response_text)[0]
        return MarketDataVO(**data)

    @staticmethod
    def parse_order_data(response_text):
        """
        API 응답 텍스트를 OrderVO 객체로 파싱합니다.
        
        Args:
            response_text: JSON 형태의 응답 텍스트
            
        Returns:
            OrderVO 객체
        """
        data = json.loads(response_text)
        return OrderVO(**data)

    @staticmethod
    def parse_order(response_text):
        """
        API 응답 텍스트를 OrderVO 객체로 파싱합니다.
        (parse_order_data의 별칭 - 하위 호환성 유지)
        
        Args:
            response_text: JSON 형태의 응답 텍스트
            
        Returns:
            OrderVO 객체
        """
        # 반환 값중 trades를 제외하고 OrderVO 객체로 파싱
        data = json.loads(response_text)
        data.pop('trades', None)
        return OrderVO(**data)

    @staticmethod
    def parse_order_list(response_text):
        """
        API 응답 텍스트를 OrderVO 객체 리스트로 파싱합니다.
        
        Args:
            response_text: JSON 형태의 응답 텍스트
            
        Returns:
            OrderVO 객체 리스트 (에러 발생시 빈 리스트)
        """
        data = json.loads(response_text)
        
        # API 에러 응답인 경우 (dict with 'error' key)
        if isinstance(data, dict):
            if 'error' in data:
                print(f"API 에러 응답: {data['error']}")
            else:
                print(f"예상치 못한 응답 형식: {data}")
            return []
        
        # 정상 응답인 경우 (list of orders)
        return [OrderVO(**order) for order in data]

    @staticmethod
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
        
        2. SMA = 최근 20개 캔들에서 TP의 평균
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

    @staticmethod 
    async def send_telegram(consts,msg):
        try:
            bot = telegram.Bot(token=consts.TELEGRAM_TOKEN)
            await bot.send_message(chat_id=consts.TELEGRAM_CHAT_ID, text=msg)
        except Exception as e:
            print(f"Telegram send failed: {e}")
        #asyncio.run(Utils.__send_telegram(consts,msg))
        
    @staticmethod
    def __send_telegram(consts,msg):
        bot = telegram.Bot(token=consts.TELEGRAM_TOKEN)
        bot.send_message(chat_id=consts.TELEGRAM_CHAT_ID, text=msg)

    @staticmethod
    def str_to_bool(s: str) -> bool:
        return s.strip().lower() == "true"

# 하위 호환성을 위한 함수 별칭 (기존 코드가 계속 작동하도록)
convert_to_number = Utils.convert_to_number
parse_market_data = Utils.parse_market_data
parse_order_data = Utils.parse_order_data
parse_order = Utils.parse_order
parse_order_list = Utils.parse_order_list
calculate_cci = Utils.calculate_cci
send_telegram = Utils.send_telegram
str_to_bool = Utils.str_to_bool
