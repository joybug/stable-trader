from util.utils import Utils
from util.bithumb import Bithumb
from util.dbutil import DBUtil
from const.market import Market
from const.bithumb_consts import Consts
import logging

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_log_statistics():
    try:
        # 환경 변수 로드
        Consts.load_env()
        
        # DB 초기화
        dbutil = DBUtil()
        dbutil.init()
        
        market = Market.KRW_USDT
        logger.info(f"Testing log_statistics for market: {market}")
        
        # 1. 통계 데이터 조회
        logger.info("Fetching current stats from Bithumb...")
        stats = Bithumb.get_current_stats(market)
        
        logger.info("Fetched Stats:")
        logger.info(f"  Year: {stats.year}")
        logger.info(f"  Month: {stats.month}")
        logger.info(f"  Day: {stats.day}")
        logger.info(f"  Balance (KRW): {stats.balance}")
        logger.info(f"  Remaining Buy (Pending Bid): {stats.remaining_buy}")
        logger.info(f"  Executed Buy (USDT Balance): {stats.executed_buy}")
        logger.info(f"  Total Buy: {stats.total_buy}")
        logger.info(f"  Remaining Sell (Pending Ask): {stats.remaining_sell}")
        logger.info(f"  Created At: {stats.created_at}")

        # 2. DB 저장
        logger.info("Inserting stats into DB...")
        dbutil.insert_stats(stats)
        logger.info("Successfully inserted stats into DB.")

    except Exception as e:
        logger.error(f"Error during test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_log_statistics()
