import os
from util.utils import Utils
from dotenv import load_dotenv
import sys


class Consts:

    @staticmethod
    def refresh():
        Consts.load_env()
        Consts.load_consts()

    @staticmethod
    def load_env():
        # .env 파일 로딩 설정
        # 실행 파일(exe)로 변환되었을 때(frozen 상태)는 실행 파일이 있는 위치에서 .env를 찾습니다.
        if getattr(sys, 'frozen', False):
            application_path = os.path.dirname(sys.executable)
            dotenv_path = os.path.join(application_path, '.env')
            load_dotenv(dotenv_path, override=True)
        else:
            # 개발 환경에서는 기본적으로 현재 디렉토리나 상위 디렉토리에서 .env를 찾습니다.
            load_dotenv(override=True)

    @staticmethod
    def load_consts():
        Consts.ACCESS_KEY = os.getenv("BITHUMB_ACCESS_KEY")
        Consts.SECRET_KEY = os.getenv("BITHUMB_SECRET_KEY")
        Consts.API_URL    = os.getenv("BITHUMB_API_URL")
        Consts.ALLOW_TRADE_AMOUNT = Utils.convert_to_number(os.getenv("BITHUMB_ALLOW_TRADE_AMOUNT","1_000_000")) # 허용 투자금액 (원)
        Consts.PROFIT = Utils.convert_to_number(os.getenv("BITHUMB_PROFIT","2")) # 수익
        Consts.FEE_RATE = Utils.convert_to_number(os.getenv("BITHUMB_FEE_RATE","0.0004")) # 수수료율        
        Consts.CCI_SIGNAL = int(os.getenv("BITHUMB_CCI_SIGNAL", "-150")) # CCI 신호 임계값  
        Consts.RSI_BID_SIGNAL = int(os.getenv("BITHUMB_RSI_BID_SIGNAL", "30")) # RSI 매수 신호 임계값
        Consts.RSI_ASK_SIGNAL = int(os.getenv("BITHUMB_RSI_ASK_SIGNAL", "50")) # RSI 매도 신호 임계값
        Consts.TELEGRAM_TOKEN = os.getenv("BITHUMB_TELEGRAM_TOKEN")
        Consts.TELEGRAM_CHAT_ID = int(os.getenv("BITHUMB_TELEGRAM_CHAT_ID"))  
        Consts.ORDER_COIN_CNT = int(os.getenv("BITHUMB_ORDER_COIN_CNT", "1000")) # Order 하나당 coin 개수
        Consts.CIRCUIT_BREAKER = Utils.str_to_bool(os.getenv("BITHUMB_CIRCUIT_BREAKER", "false"))
        Consts.USE_AVG_PRICE = Utils.str_to_bool(os.getenv("BITHUMB_USE_AVG_PRICE", "false"))        
        Consts.CCI_SOAR_SIGNAL = int(os.getenv("BITHUMB_CCI_SOAR_SIGNAL", "100"))
        Consts.CCI_BREAK_SIGNAL = int(os.getenv("BITHUMB_CCI_BREAK_SIGNAL", "100"))

# 클래스가 메모리로 로드될 때 실행 (모듈 import 시)
Consts.load_env()
Consts.load_consts()