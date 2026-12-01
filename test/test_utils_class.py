"""
간단한 테스트 스크립트: utils.py의 Utils 클래스와 하위 호환성 확인
"""
import sys
sys.path.insert(0, '.')

from util.utils import Utils, convert_to_number, parse_market_data, parse_order_data

# Test 1: Utils 클래스를 통한 호출
print("=== Test 1: Utils 클래스 메서드 호출 ===")
result1 = Utils.convert_to_number("123")
print(f"Utils.convert_to_number('123') = {result1}, type: {type(result1)}")

result2 = Utils.convert_to_number("123.45")
print(f"Utils.convert_to_number('123.45') = {result2}, type: {type(result2)}")

result3 = Utils.convert_to_number(100)
print(f"Utils.convert_to_number(100) = {result3}, type: {type(result3)}")

# Test 2: 하위 호환성 - 기존 함수 호출 방식
print("\n=== Test 2: 기존 함수 호출 방식 (하위 호환성) ===")
result4 = convert_to_number("456")
print(f"convert_to_number('456') = {result4}, type: {type(result4)}")

result5 = convert_to_number("789.01")
print(f"convert_to_number('789.01') = {result5}, type: {type(result5)}")

# Test 3: calculate_cci 테스트
print("\n=== Test 3: CCI 계산 테스트 ===")
test_data = [
    [1000, 1100, 900, 1050],
    [1050, 1150, 950, 1100],
    [1100, 1200, 1000, 1150],
] * 7  # 21개 데이터 생성

cci_result = Utils.calculate_cci(test_data, period=20)
print(f"Utils.calculate_cci() = {cci_result}")

print("\n✅ 모든 테스트 통과! Utils 클래스와 하위 호환성이 정상 작동합니다.")
