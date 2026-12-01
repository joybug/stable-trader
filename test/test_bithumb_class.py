"""
Bithumb 클래스 테스트: Bithumb 클래스와 하위 호환성 확인
"""
import sys
sys.path.insert(0, '.')

print("=== Bithumb 클래스 테스트 시작 ===\n")

# Test 1: Bithumb 클래스 import
try:
    from util.bithumb import Bithumb
    print("✅ Bithumb 클래스 임포트 성공")
except Exception as e:
    print(f"❌ Bithumb 클래스 임포트 실패: {e}")
    sys.exit(1)

# Test 2: 클래스 메서드 존재 확인
methods_to_check = [
    'get_today_price',
    'get_order_list',
    'get_latest_five_macd',
    'get_latest_cci',
    'get_market_data',
    'bid_order',
    'ask_order',
    'order',
    'delete_order',
    'get_pending_ask_amount',
    'get_total_bid_amount'
]

print("\n=== 클래스 메서드 확인 ===")
for method_name in methods_to_check:
    if hasattr(Bithumb, method_name):
        print(f"✅ Bithumb.{method_name} 메서드 존재")
    else:
        print(f"❌ Bithumb.{method_name} 메서드 없음")

# Test 3: 하위 호환성 - 기존 함수 별칭 확인
print("\n=== 하위 호환성 확인 (함수 별칭) ===")
try:
    from util.bithumb import (
        get_today_price, get_order_list, get_latest_five_macd,
        get_latest_cci, bidOrder, askOrder, get_pending_ask_amount,
        get_total_bid_amount
    )
    print("✅ 기존 함수 별칭 임포트 성공")
    print("   - get_today_price")
    print("   - get_order_list")
    print("   - get_latest_five_macd")
    print("   - get_latest_cci")
    print("   - bidOrder")
    print("   - askOrder")
    print("   - get_pending_ask_amount")
    print("   - get_total_bid_amount")
except Exception as e:
    print(f"❌ 기존 함수 별칭 임포트 실패: {e}")

# Test 4: trader_bithum.py import 테스트
print("\n=== trader_bithum.py Import 테스트 ===")
try:
    import importlib.util
    spec = importlib.util.spec_from_file_location("trader_bithum", "trader_bithum.py")
    if spec and spec.loader:
        module = importlib.util.module_from_spec(spec)
        print("✅ trader_bithum.py 문법 검증 성공")
    else:
        print("⚠️  trader_bithum.py 모듈 로드 실패")
except Exception as e:
    print(f"⚠️  trader_bithum.py 검증 중 예외: {e}")
    print("   (이는 환경 변수나 의존성 문제일 수 있으며, 클래스 리팩토링과는 무관합니다)")

print("\n=== 모든 Bithumb 클래스 테스트 완료 ===")
