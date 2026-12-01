class MarketDataVO:
    def __init__(self, market, trade_date, trade_time, trade_date_kst, trade_time_kst, trade_timestamp, 
                 opening_price, high_price, low_price, trade_price, prev_closing_price, change, 
                 change_price, change_rate, signed_change_price, signed_change_rate, trade_volume, 
                 acc_trade_price, acc_trade_price_24h, acc_trade_volume, acc_trade_volume_24h, 
                 highest_52_week_price, highest_52_week_date, lowest_52_week_price, lowest_52_week_date, 
                 timestamp):
        self.market = market
        self.trade_date = trade_date
        self.trade_time = trade_time
        self.trade_date_kst = trade_date_kst
        self.trade_time_kst = trade_time_kst
        self.trade_timestamp = trade_timestamp
        self.opening_price = opening_price
        self.high_price = high_price
        self.low_price = low_price
        self.trade_price = trade_price
        self.prev_closing_price = prev_closing_price
        self.change = change
        self.change_price = change_price
        self.change_rate = change_rate
        self.signed_change_price = signed_change_price
        self.signed_change_rate = signed_change_rate
        self.trade_volume = trade_volume
        self.acc_trade_price = acc_trade_price
        self.acc_trade_price_24h = acc_trade_price_24h
        self.acc_trade_volume = acc_trade_volume
        self.acc_trade_volume_24h = acc_trade_volume_24h
        self.highest_52_week_price = highest_52_week_price
        self.highest_52_week_date = highest_52_week_date
        self.lowest_52_week_price = lowest_52_week_price
        self.lowest_52_week_date = lowest_52_week_date
        self.timestamp = timestamp