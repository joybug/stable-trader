import sqlite3

class BackTestDBUtil:
    def __init__(self, db_name='backtest_order'):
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
                trades_count INTEGER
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
        cursor.execute('''INSERT INTO order_info (uuid, side, ord_type, price, state, market, created_at, volume, remaining_volume, reserved_fee, remaining_fee, paid_fee, locked, executed_volume, trades_count)
        VALUES ( ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
        (order.uuid,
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
         order.trades_count))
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
# NOTE: This module provides the BackTestDBUtil class only.
# Any trading logic (sell/buy conditions) should live in the
# backtest_trader_bithum.py script. Removed stray runtime
# code that caused NameError on import.
