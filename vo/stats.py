# order_stats 테이블의 VO
import datetime

class StatsVO:
    def __init__(self, year=0, month=0, day=0, balance=0, remaining_buy=0, executed_buy=0, total_buy=0, remaining_sell=0, assets=0, created_at=None):
        self.year = year
        self.month = month
        self.day = day
        self.balance = balance
        self.remaining_buy = remaining_buy
        self.executed_buy = executed_buy
        self.total_buy = total_buy
        self.remaining_sell = remaining_sell
        self.assets = assets
        if created_at is None:
            self.created_at = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        else:
            self.created_at = created_at
