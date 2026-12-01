"""
Bithumb.get_balance 메서드 테스트
"""
import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(os.path.dirname(__file__))))

from util.bithumb import Bithumb

def main():
    print("=== Bithumb.get_balance 테스트 시작 ===")
    
    # 1. KRW 잔고 조회
    currency = "KRW"
    print(f"\n[{currency}] 잔고 조회 중...")
    try:
        balance = Bithumb.get_balance(currency)
        print(f"✅ {currency} 잔고: {balance}")
    except Exception as e:
        print(f"❌ {currency} 조회 실패: {e}")

    # 2. BTC 잔고 조회
    currency = "BTC"
    print(f"\n[{currency}] 잔고 조회 중...")
    try:
        balance = Bithumb.get_balance(currency)
        print(f"✅ {currency} 잔고: {balance}")
    except Exception as e:
        print(f"❌ {currency} 조회 실패: {e}")

if __name__ == "__main__":
    main()
