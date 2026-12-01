# RSI 디버깅 - 원시 데이터 확인
from util.bithumb import Bithumb
from const.bithumb_consts import Consts
import pandas as pd
import requests
from datetime import datetime

def debug_rsi():
    """
    RSI 계산 과정을 상세히 출력하여 디버깅합니다.
    """
    period = 14
    
    # 데이터 가져오기
    url = "{}/public/candlestick/USDT_KRW/30m?count={}".format(Consts.API_URL, 200)
    response = requests.get(url)
    data = response.json()
    
    df = pd.DataFrame(data["data"])
    df.columns = ["open_date", "open_price", "high_price", "low_price", "close_price", "volume"]
    
    df["open_date"] = df["open_date"].apply(lambda x: datetime.fromtimestamp(x/1000))
    df["close_price"] = pd.to_numeric(df["close_price"])
    
    # 최근 20개만 출력
    print("=" * 100)
    print("최근 20개 캔들 데이터:")
    print("=" * 100)
    print(df[["open_date", "close_price"]].tail(20).to_string())
    print()
    
    # RSI 계산
    delta = df["close_price"].diff()
    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)
    
    # 방법 1: Rolling SMA + Wilder's Smoothing
    avg_gain_1 = gain.rolling(window=period, min_periods=period).mean()
    avg_loss_1 = loss.rolling(window=period, min_periods=period).mean()
    
    for i in range(period, len(df)):
        avg_gain_1.iloc[i] = (avg_gain_1.iloc[i-1] * (period - 1) + gain.iloc[i]) / period
        avg_loss_1.iloc[i] = (avg_loss_1.iloc[i-1] * (period - 1) + loss.iloc[i]) / period
    
    rs_1 = avg_gain_1 / avg_loss_1.replace(0, 1e-10)
    rsi_1 = 100 - (100 / (1 + rs_1))
    
    # 방법 2: EWM (alpha=1/period)
    avg_gain_2 = gain.ewm(alpha=1/period, adjust=False).mean()
    avg_loss_2 = loss.ewm(alpha=1/period, adjust=False).mean()
    rs_2 = avg_gain_2 / avg_loss_2.replace(0, 1e-10)
    rsi_2 = 100 - (100 / (1 + rs_2))
    
    # 방법 3: EWM (span=period)
    avg_gain_3 = gain.ewm(span=period, adjust=False).mean()
    avg_loss_3 = loss.ewm(span=period, adjust=False).mean()
    rs_3 = avg_gain_3 / avg_loss_3.replace(0, 1e-10)
    rsi_3 = 100 - (100 / (1 + rs_3))
    
    # 결과 비교
    df["RSI_Method1"] = rsi_1
    df["RSI_Method2"] = rsi_2
    df["RSI_Method3"] = rsi_3
    
    print("=" * 100)
    print("최근 5개 캔들의 RSI 비교 (3가지 방법):")
    print("=" * 100)
    result = df[["open_date", "close_price", "RSI_Method1", "RSI_Method2", "RSI_Method3"]].tail(5)
    print(result.to_string())
    print()
    
    print("=" * 100)
    print("비썸 차트 비교:")
    print("=" * 100)
    print("20:00 시점 - 비썸 차트: 33.95")
    print(f"20:00 시점 - Method1 (SMA+Wilder): {df[df['open_date'] == '2025-12-28 20:00:00']['RSI_Method1'].values[0] if len(df[df['open_date'] == '2025-12-28 20:00:00']) > 0 else 'N/A':.2f}")
    print(f"20:00 시점 - Method2 (EWM alpha): {df[df['open_date'] == '2025-12-28 20:00:00']['RSI_Method2'].values[0] if len(df[df['open_date'] == '2025-12-28 20:00:00']) > 0 else 'N/A':.2f}")
    print(f"20:00 시점 - Method3 (EWM span): {df[df['open_date'] == '2025-12-28 20:00:00']['RSI_Method3'].values[0] if len(df[df['open_date'] == '2025-12-28 20:00:00']) > 0 else 'N/A':.2f}")
    print()
    print("20:30 시점 - 비썸 차트: 42.81")
    print(f"20:30 시점 - Method1 (SMA+Wilder): {df[df['open_date'] == '2025-12-28 20:30:00']['RSI_Method1'].values[0] if len(df[df['open_date'] == '2025-12-28 20:30:00']) > 0 else 'N/A':.2f}")
    print(f"20:30 시점 - Method2 (EWM alpha): {df[df['open_date'] == '2025-12-28 20:30:00']['RSI_Method2'].values[0] if len(df[df['open_date'] == '2025-12-28 20:30:00']) > 0 else 'N/A':.2f}")
    print(f"20:30 시점 - Method3 (EWM span): {df[df['open_date'] == '2025-12-28 20:30:00']['RSI_Method3'].values[0] if len(df[df['open_date'] == '2025-12-28 20:30:00']) > 0 else 'N/A':.2f}")

if __name__ == "__main__":
    debug_rsi()
