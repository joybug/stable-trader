"""
간단한 import 테스트: 모든 리팩토링된 파일이 정상적으로 import 되는지 확인
"""
import sys
sys.path.insert(0, '.')

print("=== Import 테스트 시작 ===\n")

# Test 1: utils 모듈
try:
    from util.utils import Utils
    print("✅ util.utils.Utils 임포트 성공")
except Exception as e:
    print(f"❌ util.utils.Utils 임포트 실패: {e}")

# Test 2: const 파일들
try:
    from const.bithumb_consts import Consts as BithumbConsts
    print("✅ const.bithumb_consts 임포트 성공")
except Exception as e:
    print(f"❌ const.bithumb_consts 임포트 실패: {e}")

try:
    from const.upbit_consts import Consts as UpbitConsts
    print("✅ const.upbit_consts 임포트 성공")
except Exception as e:
    print(f"❌ const.upbit_consts 임포트 실패: {e}")

try:
    from const.coinone_consts import Consts as CoinoneConsts
    print("✅ const.coinone_consts 임포트 성공")
except Exception as e:
    print(f"❌ const.coinone_consts 임포트 실패: {e}")

# Test 3: util 파일들
try:
    import util.bithumb as bithumb
    print("✅ util.bithumb 임포트 성공")
except Exception as e:
    print(f"❌ util.bithumb 임포트 실패: {e}")

try:
    import util.upbit as upbit
    print("✅ util.upbit 임포트 성공")
except Exception as e:
    print(f"❌ util.upbit 임포트 실패: {e}")

try:
    from util.coinone import Coinone
    print("✅ util.coinone.Coinone 클래스 임포트 성공")
except Exception as e:
    print(f"❌ util.coinone.Coinone 클래스 임포트 실패: {e}")

try:
    import util.coinone as coinone
    print("✅ util.coinone 모듈 임포트 성공 (하위 호환성)")
except Exception as e:
    print(f"❌ util.coinone 모듈 임포트 실패: {e}")

# Test 4: Utils 클래스 메서드 호출 테스트
try:
    result = Utils.convert_to_number("123")
    assert result == 123
    print("✅ Utils.convert_to_number() 메서드 호출 성공")
except Exception as e:
    print(f"❌ Utils.convert_to_number() 메서드 호출 실패: {e}")

print("\n=== 모든 Import 테스트 완료 ===")
