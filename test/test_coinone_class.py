"""
Coinone 클래스 테스트: Coinone 클래스와 하위 호환성 확인
"""
import sys
sys.path.insert(0, '.')

print("=== Coinone 클래스 테스트 시작 ===\n")

# Test 1: Coinone 클래스 import
try:
    from util.coinone import Coinone
    print("✅ Coinone 클래스 임포트 성공")
except Exception as e:
    print(f"❌ Coinone 클래스 임포트 실패: {e}")
    sys.exit(1)

# Test 2: 클래스 메서드 존재 확인
methods_to_check = [
    'get_today_price',
    'get_order_list',
    'get_open_list',
    'get_latest_five_macd',
    'get_market_data',
    'order',
    'bid_order',
    'ask_order'
]

print("\n=== 클래스 메서드 확인 ===")
for method_name in methods_to_check:
    if hasattr(Coinone, method_name):
        print(f"✅ Coinone.{method_name} 메서드 존재")
    else:
        print(f"❌ Coinone.{method_name} 메서드 없음")

# Test 3: 하위 호환성 - 기존 함수 별칭 확인
print("\n=== 하위 호환성 확인 (함수 별칭) ===")
try:
    from util.coinone import (
        get_today_price, get_order_list, get_open_list,
        get_latest_five_macd, get_market_data, order,
        bidOrder, askOrder
    )
    print("✅ 기존 함수 별칭 임포트 성공")
    print("   - get_today_price")
    print("   - get_order_list")
    print("   - get_open_list")
    print("   - get_market_data")
    print("   - bidOrder")
    print("   - askOrder")
except Exception as e:
    print(f"❌ 기존 함수 별칭 임포트 실패: {e}")

print("\n=== 모든 Coinone 클래스 테스트 완료 ===")
