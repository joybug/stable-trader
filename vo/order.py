import datetime

class OrderVO:
    def __init__(self, uuid, side, ord_type, price, state, market, created_at, volume, remaining_volume, reserved_fee, remaining_fee, paid_fee, locked, executed_volume, trades_count, mark=None, modified_at=datetime.datetime.now()):
        self.uuid = uuid
        self.side = side
        self.ord_type = ord_type
        self.price = price
        self.state = state
        self.market = market
        self.created_at = created_at
        self.volume = volume
        self.remaining_volume = remaining_volume
        self.reserved_fee = reserved_fee
        self.remaining_fee = remaining_fee
        self.paid_fee = paid_fee
        self.locked = locked
        self.executed_volume = executed_volume
        self.trades_count = trades_count    
        self.mark = mark
        self.modified_at = modified_at
