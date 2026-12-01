import sqlite3
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class DBUtil:
    def __init__(self, db_name='order'):
        self.db_name = f"{db_name}.sqlite"

    def _connect(self):
        return sqlite3.connect(self.db_name)

    def init(self):
        # 데이터베이스 연결
        conn = self._connect()
        cursor = conn.cursor()
        # order 테이블이 존재하는지 확인
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS order_info (
                uuid TEXT PRIMARY KEY,
                side TEXT,
                ord_type TEXT,
                price TEXT,
                state TEXT,
                market TEXT,
                created_at TEXT,
                volume TEXT,
                remaining_volume TEXT,
                reserved_fee TEXT,
                remaining_fee TEXT,
                paid_fee TEXT,
                locked TEXT,
                executed_volume TEXT,
                trades_count INTEGER,
                mark TEXT,
                modified_at TEXT
            )
        ''')

        # 통계용 테이블 생성, 테이블명 order_stats
        # 컬럼 : '날짜', '잔고', '미체결 매수액', '체결 매수액',  미체결+체결 매수액   , '미체결 매도액',  '전체금액'
        # '날짜'가  pk
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS order_stats (
                year TEXT NOT NULL,
                month TEXT NOT NULL,
                day TEXT NOT NULL,
                balance NUMERIC,
                remaining_buy NUMERIC,
                executed_buy NUMERIC,
                total_buy NUMERIC,
                remaining_sell NUMERIC,
                assets NUMERIC,
                created_at TEXT,
                PRIMARY KEY (year, month, day)
            )
        ''')

        # 변경 사항 저장 및 연결 종료
        conn.commit()
        conn.close()

    def delete_order(self, uuid):
        # 데이터베이스 연결
        conn = self._connect()
        cursor = conn.cursor()
        # order 테이블에서 데이터 삭제
        cursor.execute('DELETE FROM order_info WHERE uuid = ?', (uuid,))
        # 변경 사항 저장 및 연결 종료
        conn.commit()
        conn.close()

    def insert_order(self, order):
        # 데이터베이스 연결
        conn = self._connect()
        cursor = conn.cursor()
        # order 테이블에 데이터 삽입
        # order 테이블에 데이터 삽입
        sql = '''INSERT INTO order_info (uuid, side, ord_type, price, state, market, created_at, volume, remaining_volume, reserved_fee, remaining_fee, paid_fee, locked, executed_volume, trades_count, mark, modified_at)
        VALUES ( ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)'''
        params = (order.uuid,
         order.side,
         order.ord_type,
         order.price,
         order.state,        
         order.market,
         order.created_at,
         order.volume,
         order.remaining_volume,
         order.reserved_fee,
         order.remaining_fee,
         order.paid_fee,
         order.locked,
         order.executed_volume,
         order.trades_count,
         order.mark,
         order.modified_at)

        logger.info(f"insert_order SQL: {sql}")
        logger.info(f"insert_order Parameters: {params}")

        cursor.execute(sql, params)
        # 변경 사항 저장 및 연결 종료
        conn.commit()
        conn.close()

    def select_all_orders(self):
        # 데이터베이스 연결
        conn = self._connect()
        cursor = conn.cursor()
        # order 테이블의 모든 데이터 조회
        cursor.execute('SELECT * FROM order_info')
        orders = cursor.fetchall()
        # 연결 종료
        conn.close()
        return orders

    # side, state 로 목록조회
    def select_orders(self, side, state):
        # 데이터베이스 연결
        conn = self._connect()
        cursor = conn.cursor()
        # order 테이블의 모든 데이터 조회
        cursor.execute('SELECT * FROM order_info WHERE side = ? AND state = ?', (side, state))
        orders = cursor.fetchall()
        # 연결 종료
        conn.close()
        return orders

    # uuid 로 state, modified_at 값 변경
    def update_order_state(self, uuid, state):
        # 데이터베이스 연결
        conn = self._connect()
        cursor = conn.cursor()
        # order 테이블의 state 값 변경
        # order 테이블의 state 값 변경
        sql = 'UPDATE order_info SET state = ? , modified_at = ? WHERE uuid = ?'
        params = (state, datetime.now(), uuid)

        logger.info(f"update_order_state SQL: {sql}")
        logger.info(f"update_order_state Parameters: {params}")

        cursor.execute(sql, params)
        # 변경 사항 저장 및 연결 종료
        conn.commit()
        conn.close()    
    
    # trade_price, profit 로 조건에 맞는 매수목록조회
    def select_target_bid_orders(self, trade_price=None, profit=None):
        # 데이터베이스 연결
        conn = self._connect()
        cursor = conn.cursor()
        # order_info 테이블 조회

        # trade_price, profit 가 없으면 
        # SELECT * FROM order_info WHERE side = 'bid' AND state = 'done' 로 조회
        if trade_price is None or profit is None:
            sql = "SELECT * FROM order_info WHERE side = 'bid' AND state = 'done'"
            logger.info(f"select_target_bid_orders SQL: {sql}")
            cursor.execute(sql)

        else :
            # order_info.price + profit <= trade_price 
            sql = "SELECT * FROM order_info WHERE side = 'bid' AND state = 'done' AND price + ? <= ?"
            params = (profit, trade_price)
            logger.info(f"select_target_bid_orders SQL: {sql}")
            logger.info(f"select_target_bid_orders Parameters: {params}")
            cursor.execute(sql, params)

        orders = cursor.fetchall()
        # 연결 종료
        conn.close()
        return orders 

    # 통계 테이블 입력    
    def insert_stats(self, stats):
        # 데이터베이스 연결
        conn = self._connect()
        cursor = conn.cursor()
        # order 테이블에 데이터 삽입
        # order 테이블에 데이터 삽입
        sql = '''INSERT INTO order_stats (year, month, day, balance, remaining_buy, executed_buy, total_buy, remaining_sell, assets, created_at)
        VALUES ( ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)'''
        params = (stats.year,
         stats.month,
         stats.day,
         stats.balance,
         stats.remaining_buy,
         stats.executed_buy,
         stats.total_buy,
         stats.remaining_sell,
         stats.assets,
         stats.created_at)

        logger.info(f"insert_stats SQL: {sql}")
        logger.info(f"insert_stats Parameters: {params}")

        cursor.execute(sql, params)
        # 변경 사항 저장 및 연결 종료
        conn.commit()
        conn.close()

    # 통계 테이블 조회 (년도별 또는 월별)
    def select_stats(self, year, month=None):
        # 데이터베이스 연결
        conn = self._connect()
        cursor = conn.cursor()
        
        if month:
            # 해당월에 대한 일별 데이터 조회
            cursor.execute('SELECT * FROM order_stats WHERE year = ? AND month = ? ORDER BY day ASC', (year, month))
        else:
            # 해당년도에 대한 월별 마지막 데이터 조회
            # SQLite의 특성을 이용하여 GROUP BY 시 MAX(day)를 가진 행을 가져오도록 유도 (표준 SQL은 아님을 유의)
            # 더 정확한 쿼리: SELECT * FROM order_stats WHERE (year, month, day) IN (SELECT year, month, MAX(day) FROM order_stats WHERE year = ? GROUP BY month)
            # 기존 로직 유지를 위해 유사하게 작성하되 정렬 추가
            cursor.execute('''
                SELECT * 
                FROM order_stats 
                WHERE year = ? 
                GROUP BY month 
                HAVING day = MAX(day)
                ORDER BY CAST(month as INTEGER) ASC
            ''', (year,))
            
        stats = cursor.fetchall()
        # 연결 종료
        conn.close()
        return stats

    # 저장된 통계 데이터의 년도 목록 조회
    def get_available_years(self):
        conn = self._connect()
        cursor = conn.cursor()
        cursor.execute('SELECT DISTINCT year FROM order_stats ORDER BY year DESC')
        years = [row[0] for row in cursor.fetchall()]
        conn.close()
        return years


