import unittest
from unittest.mock import patch, MagicMock
import sys
import os

# 프로젝트 루트 디렉토리를 Python 경로에 추가
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from util.bithumb import Bithumb


class TestGetTotalBidAmount(unittest.TestCase):
    """
    Bithumb.get_total_bid_amount 메서드의 테스트 클래스
    """

    @patch('util.bithumb.requests.get')
    def test_get_total_bid_amount_success_with_orders(self, mock_get):
        """
        정상적으로 매수 주문이 있는 경우 총 금액을 계산하는지 테스트
        """
        # Mock API 응답 설정
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = [
            {
                'side': 'bid',
                'price': '1000.0',
                'remaining_volume': '2.5'
            },
            {
                'side': 'bid',
                'price': '1500.0',
                'remaining_volume': '3.0'
            },
            {
                'side': 'ask',  # 매도 주문은 제외되어야 함
                'price': '2000.0',
                'remaining_volume': '1.0'
            }
        ]
        mock_get.return_value = mock_response

        # 함수 호출
        result = Bithumb.get_total_bid_amount('KRW-BTC')

        # 검증: (1000 * 2.5) + (1500 * 3.0) = 2500 + 4500 = 7000
        expected_amount = 7000.0
        self.assertEqual(result, expected_amount)

    @patch('util.bithumb.requests.get')
    def test_get_total_bid_amount_no_bid_orders(self, mock_get):
        """
        매수 주문이 없는 경우 0을 반환하는지 테스트
        """
        # Mock API 응답 설정 - 매도 주문만 있음
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = [
            {
                'side': 'ask',
                'price': '2000.0',
                'remaining_volume': '1.0'
            }
        ]
        mock_get.return_value = mock_response

        # 함수 호출
        result = Bithumb.get_total_bid_amount('KRW-BTC')

        # 검증: 매수 주문이 없으므로 0
        self.assertEqual(result, 0.0)

    @patch('util.bithumb.requests.get')
    def test_get_total_bid_amount_empty_orders(self, mock_get):
        """
        주문 목록이 비어있는 경우 0을 반환하는지 테스트
        """
        # Mock API 응답 설정 - 빈 배열
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = []
        mock_get.return_value = mock_response

        # 함수 호출
        result = Bithumb.get_total_bid_amount('KRW-BTC')

        # 검증: 주문이 없으므로 0
        self.assertEqual(result, 0.0)

    @patch('util.bithumb.requests.get')
    def test_get_total_bid_amount_with_zero_remaining_volume(self, mock_get):
        """
        remaining_volume이 0인 주문이 있는 경우 테스트
        """
        # Mock API 응답 설정
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = [
            {
                'side': 'bid',
                'price': '1000.0',
                'remaining_volume': '0.0'  # 미체결 수량이 0
            },
            {
                'side': 'bid',
                'price': '1500.0',
                'remaining_volume': '2.0'
            }
        ]
        mock_get.return_value = mock_response

        # 함수 호출
        result = Bithumb.get_total_bid_amount('KRW-BTC')

        # 검증: (1000 * 0) + (1500 * 2.0) = 0 + 3000 = 3000
        expected_amount = 3000.0
        self.assertEqual(result, expected_amount)

    @patch('util.bithumb.requests.get')
    def test_get_total_bid_amount_api_error(self, mock_get):
        """
        API 호출이 실패한 경우 예외를 발생시키는지 테스트
        """
        # Mock API 응답 설정 - 에러 상태 코드
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.text = 'Unauthorized'
        mock_get.return_value = mock_response

        # 함수 호출 및 예외 검증
        with self.assertRaises(Exception) as context:
            Bithumb.get_total_bid_amount('KRW-BTC')

        # 예외 메시지 확인
        self.assertIn('get_total_bid_amount API 호출 실패', str(context.exception))
        self.assertIn('401', str(context.exception))

    @patch('util.bithumb.requests.get')
    def test_get_total_bid_amount_network_error(self, mock_get):
        """
        네트워크 오류가 발생한 경우 예외를 발생시키는지 테스트
        """
        # Mock 설정 - 네트워크 오류 발생
        import requests
        mock_get.side_effect = requests.exceptions.ConnectionError('Network error')

        # 함수 호출 및 예외 검증
        with self.assertRaises(Exception) as context:
            Bithumb.get_total_bid_amount('KRW-BTC')

        # 예외 메시지 확인
        self.assertIn('네트워크 오류', str(context.exception))

    @patch('util.bithumb.requests.get')
    def test_get_total_bid_amount_with_missing_fields(self, mock_get):
        """
        응답 데이터에 필드가 누락된 경우 기본값으로 처리하는지 테스트
        """
        # Mock API 응답 설정 - 일부 필드 누락
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = [
            {
                'side': 'bid',
                'price': '1000.0',
                # remaining_volume 누락
            },
            {
                'side': 'bid',
                # price 누락
                'remaining_volume': '2.0'
            },
            {
                'side': 'bid',
                'price': '1500.0',
                'remaining_volume': '3.0'
            }
        ]
        mock_get.return_value = mock_response

        # 함수 호출
        result = Bithumb.get_total_bid_amount('KRW-BTC')

        # 검증: 누락된 필드는 0으로 처리되므로
        # (1000 * 0) + (0 * 2.0) + (1500 * 3.0) = 0 + 0 + 4500 = 4500
        expected_amount = 4500.0
        self.assertEqual(result, expected_amount)

    @patch('util.bithumb.requests.get')
    def test_get_total_bid_amount_with_decimal_values(self, mock_get):
        """
        소수점이 있는 가격과 수량을 정확하게 계산하는지 테스트
        """
        # Mock API 응답 설정
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = [
            {
                'side': 'bid',
                'price': '1234.567',
                'remaining_volume': '0.123'
            },
            {
                'side': 'bid',
                'price': '9876.543',
                'remaining_volume': '0.456'
            }
        ]
        mock_get.return_value = mock_response

        # 함수 호출
        result = Bithumb.get_total_bid_amount('KRW-BTC')

        # 검증: (1234.567 * 0.123) + (9876.543 * 0.456)
        expected_amount = (1234.567 * 0.123) + (9876.543 * 0.456)
        self.assertAlmostEqual(result, expected_amount, places=6)


if __name__ == '__main__':
    unittest.main()
