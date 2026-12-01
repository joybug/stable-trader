import os
from util.utils import Utils
from dotenv import load_dotenv
load_dotenv()

class Consts:
    ACCESS_KEY = os.getenv("COINONE_ACCESS_KEY")
    SECRET_KEY = os.getenv("COINONE_SECRET_KEY")
    API_URL = os.getenv("COINONE_API_URL")

    ORDER_MAX_SIZE = Utils.convert_to_number(os.getenv("COINONE_ORDER_MAX_SIZE"))
    ORDER_COIN_CNT = Utils.convert_to_number(os.getenv("COINONE_ORDER_COIN_CNT"))
    ORDER_INTERVAL = Utils.convert_to_number(os.getenv("COINONE_ORDER_INTERVAL"))    
    PROFIT = Utils.convert_to_number(os.getenv("COINONE_PROFIT","2")) # 수익
    AA_REMAIN_CNT = Utils.convert_to_number(os.getenv("COINONE_AA_REMAIN_CNT","999")) # Allow Ask 수량