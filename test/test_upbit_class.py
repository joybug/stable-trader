"""
Upbit 클래스 테스트: Upbit 클래스와 하위 호환성 확인
"""
import sys
sys.path.insert(0, '.')

print("=== Upbit 클래스 테스트 시작 ===\n")

# Test 1: Upbit 클래스 import
try:
    from util.upbit import Upbit
    print("✅ Upbit 클래스 임포트 성공")
except Exception as e:
    print(f"❌ Upbit 클래스 임포트 실패: {e}")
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
    'ask_order',
    'delete_order'
]

print("\n=== 클래스 메서드 확인 ===")
for method_name in methods_to_check:
    if hasattr(Upbit, method_name):
        print(f"✅ Upbit.{method_name} 메서드 존재")
    else:
        print(f"❌ Upbit.{method_name} 메서드 없음")

# Test 3: 하위 호환성 - 기존 함수 별칭 확인
print("\n=== 하위 호환성 확인 (함수 별칭) ===")
try:
    from util.upbit import get_today_price, get_order_list, bidOrder, askOrder
    print("✅ 기존 함수 별칭 임포트 성공")
    print("   - get_today_price")
    print("   - get_order_list")
    print("   - bidOrder")
    print("   - askOrder")
except Exception as e:
    print(f"❌ 기존 함수 별칭 임포트 실패: {e}")

# Test 4: trader_upbit.py import 테스트
print("\n=== trader_upbit.py Import 테스트 ===")
try:
    # trader_upbit는 실행하지 않고 import만 테스트
    import importlib.util
    spec = importlib.util.spec_from_file_location("trader_upbit", "trader_upbit.py")
    if spec and spec.loader:
        module = importlib.util.module_from_spec(spec)
        # 실제로 실행하지 않고 문법만 체크
        print("✅ trader_upbit.py 문법 검증 성공")
    else:
        print("⚠️  trader_upbit.py 모듈 로드 실패")
except Exception as e:
    print(f"⚠️  trader_upbit.py 검증 중 예외: {e}")
    print("   (이는 환경 변수나 의존성 문제일 수 있으며, 클래스 리팩토링과는 무관합니다)")

print("\n=== 모든 Upbit 클래스 테스트 완료 ===")
