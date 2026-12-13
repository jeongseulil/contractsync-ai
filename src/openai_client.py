"""OpenAI GPT 모델 통합 모듈"""
import os
import logging
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from dotenv import load_dotenv

# .env 파일 로드
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(env_path)

logger = logging.getLogger(__name__)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
MAX_OUTPUT_TOKENS = int(os.getenv("OPENAI_MAX_OUTPUT_TOKENS", "2048"))


class OpenAIClient:
    """OpenAI GPT 모델 클라이언트"""

    def __init__(self):
        self.api_key = OPENAI_API_KEY
        self.model = OPENAI_MODEL
        self.openai_client = None
        self.usage_stats = {
            "total_calls": 0,
            "total_input_tokens": 0,
            "total_output_tokens": 0,
            "total_cost": 0.0
        }

        if self.api_key:
            self._initialize_client()
        else:
            logger.warning("⚠️ OPENAI_API_KEY 환경 변수가 없습니다.")

    def _initialize_client(self):
        """OpenAI 클라이언트 초기화"""
        try:
            from openai import OpenAI
            self.openai_client = OpenAI(api_key=self.api_key)
            logger.info(f"✓ OpenAI 클라이언트 초기화 성공 (Model: {self.model})")
        except ImportError:
            logger.error("✗ openai 라이브러리 미설치: pip install openai")
            self.openai_client = None
        except Exception as e:
            logger.error(f"✗ OpenAI 클라이언트 초기화 실패: {e}")
            self.openai_client = None

    def invoke(self, prompt: str, max_tokens: Optional[int] = None,
               temperature: float = 0.3, system_prompt: Optional[str] = None) -> Dict[str, Any]:
        """
        OpenAI GPT 모델 호출

        Args:
            prompt: 사용자 프롬프트
            max_tokens: 최대 출력 토큰 (None이면 DEFAULT 사용)
            temperature: 응답 창의성 (0-1)
            system_prompt: 시스템 프롬프트

        Returns:
            {
                'success': bool,
                'content': str,  # 성공 시 응답 텍스트
                'model': str,  # 사용된 모델
                'input_tokens': int,  # 입력 토큰
                'output_tokens': int,  # 출력 토큰
                'cost': float,  # 추정 비용 (USD)
                'error': str,  # 오류 메시지
            }
        """
        result = {
            'success': False,
            'content': '',
            'model': self.model,
            'input_tokens': 0,
            'output_tokens': 0,
            'cost': 0.0,
            'error': '',
        }

        if not self.openai_client:
            result['error'] = "🔑 **OpenAI API 키가 설정되지 않았습니다.** `.env` 파일에 `OPENAI_API_KEY=sk-...` 형식으로 설정하세요."
            logger.error(result['error'])
            return result

        try:
            if max_tokens is None:
                max_tokens = MAX_OUTPUT_TOKENS

            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            response = self.openai_client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
                store=False  # 추론 결과 저장 금지 (보안)
            )

            if response.choices and response.choices[0].message:
                result['success'] = True
                result['content'] = response.choices[0].message.content
                result['input_tokens'] = response.usage.prompt_tokens
                result['output_tokens'] = response.usage.completion_tokens
                result['cost'] = self._calculate_cost(
                    response.usage.prompt_tokens,
                    response.usage.completion_tokens
                )

                # 사용량 통계 업데이트
                self.usage_stats["total_calls"] += 1
                self.usage_stats["total_input_tokens"] += result['input_tokens']
                self.usage_stats["total_output_tokens"] += result['output_tokens']
                self.usage_stats["total_cost"] += result['cost']

                logger.info(f"✓ GPT 호출 성공 | 입력: {result['input_tokens']}, "
                           f"출력: {result['output_tokens']}, 비용: ${result['cost']:.4f}")

        except Exception as e:
            # 네트워크 오류 타입별 구분
            error_type = type(e).__name__
            error_msg = str(e)

            if '429' in error_msg or 'rate_limit' in error_msg.lower():
                result['error'] = "⏳ API 요청 제한 중입니다. 잠시 후 다시 시도해주세요. (429 Too Many Requests)"
            elif '401' in error_msg or 'authentication' in error_msg.lower():
                result['error'] = "🔑 API 키 오류입니다. OPENAI_API_KEY를 확인해주세요. (401 Unauthorized)"
            elif '403' in error_msg or 'permission' in error_msg.lower():
                result['error'] = "🚫 접근 권한이 없습니다. API 키 권한을 확인해주세요. (403 Forbidden)"
            elif 'timeout' in error_msg.lower() or 'timed out' in error_msg.lower():
                result['error'] = "⏱️ API 응답 시간 초과입니다. 인터넷 연결을 확인해주세요."
            elif 'connection' in error_msg.lower() or 'connect' in error_msg.lower():
                result['error'] = "🌐 인터넷 연결을 확인해주세요. (Connection Error)"
            elif 'dns' in error_msg.lower() or 'name resolution' in error_msg.lower():
                result['error'] = "🔍 DNS 조회 오류입니다. 인터넷 연결을 확인해주세요."
            else:
                result['error'] = f"{error_type}: {error_msg}"

            logger.error(f"✗ GPT 호출 오류 [{error_type}]: {error_msg}")

        return result

    def invoke_with_json_response(self, prompt: str, max_tokens: Optional[int] = None,
                                   temperature: float = 0.3,
                                   system_prompt: Optional[str] = None) -> Dict[str, Any]:
        """JSON 응답을 받는 모델 호출"""
        # gpt-4o-mini는 JSON mode 지원

        if not self.openai_client:
            return {
                'success': False,
                'content': '',
                'model': self.model,
                'input_tokens': 0,
                'output_tokens': 0,
                'cost': 0.0,
                'error': "🔑 **OpenAI API 키가 설정되지 않았습니다.** `.env` 파일에 `OPENAI_API_KEY=sk-...` 형식으로 설정하세요."
            }

        try:
            if max_tokens is None:
                max_tokens = MAX_OUTPUT_TOKENS

            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            response = self.openai_client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
                response_format={"type": "json_object"},
                store=False
            )

            result = {
                'success': False,
                'content': '',
                'model': self.model,
                'input_tokens': response.usage.prompt_tokens,
                'output_tokens': response.usage.completion_tokens,
                'cost': self._calculate_cost(response.usage.prompt_tokens,
                                           response.usage.completion_tokens),
                'error': '',
            }

            if response.choices and response.choices[0].message:
                result['success'] = True
                result['content'] = response.choices[0].message.content

                # 사용량 통계 업데이트
                self.usage_stats["total_calls"] += 1
                self.usage_stats["total_input_tokens"] += result['input_tokens']
                self.usage_stats["total_output_tokens"] += result['output_tokens']
                self.usage_stats["total_cost"] += result['cost']

                logger.info(f"✓ GPT JSON 호출 성공 | 입력: {result['input_tokens']}, "
                           f"출력: {result['output_tokens']}, 비용: ${result['cost']:.4f}")

            return result

        except Exception as e:
            # 네트워크 오류 타입별 구분
            error_type = type(e).__name__
            error_msg = str(e)

            if '429' in error_msg or 'rate_limit' in error_msg.lower():
                error_text = "⏳ API 요청 제한 중입니다. 잠시 후 다시 시도해주세요. (429 Too Many Requests)"
            elif '401' in error_msg or 'authentication' in error_msg.lower():
                error_text = "🔑 API 키 오류입니다. OPENAI_API_KEY를 확인해주세요. (401 Unauthorized)"
            elif '403' in error_msg or 'permission' in error_msg.lower():
                error_text = "🚫 접근 권한이 없습니다. API 키 권한을 확인해주세요. (403 Forbidden)"
            elif 'timeout' in error_msg.lower() or 'timed out' in error_msg.lower():
                error_text = "⏱️ API 응답 시간 초과입니다. 인터넷 연결을 확인해주세요."
            elif 'connection' in error_msg.lower() or 'connect' in error_msg.lower():
                error_text = "🌐 인터넷 연결을 확인해주세요. (Connection Error)"
            elif 'dns' in error_msg.lower() or 'name resolution' in error_msg.lower():
                error_text = "🔍 DNS 조회 오류입니다. 인터넷 연결을 확인해주세요."
            else:
                error_text = f"{error_type}: {error_msg}"

            logger.error(f"✗ GPT JSON 호출 오류 [{error_type}]: {error_msg}")

            return {
                'success': False,
                'content': '',
                'model': self.model,
                'input_tokens': 0,
                'output_tokens': 0,
                'cost': 0.0,
                'error': error_text
            }

    def _calculate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """OpenAI API 비용 계산 (gpt-4o-mini 기준)"""
        # gpt-4o-mini: 입력 $0.00015/1K, 출력 $0.0006/1K (2024년 기준)
        input_cost = (input_tokens / 1000) * 0.00015
        output_cost = (output_tokens / 1000) * 0.0006
        return round(input_cost + output_cost, 6)

    def test_connection(self) -> Dict[str, Any]:
        """OpenAI 연결 테스트"""
        test_result = {
            'available': self.openai_client is not None,
            'model': self.model,
            'api_key_configured': bool(self.api_key),
            'test_success': False,
            'test_message': '',
            'estimated_cost': 0.0
        }

        if not test_result['available']:
            test_result['test_message'] = "OpenAI 클라이언트가 초기화되지 않았습니다."
            return test_result

        # 간단한 테스트
        response = self.invoke(
            "한 단어로 대답해: 계약서란?",
            max_tokens=100
        )

        test_result['test_success'] = response['success']
        test_result['test_message'] = response['content'] if response['success'] else response['error']
        test_result['estimated_cost'] = response['cost']

        return test_result

    def get_usage_stats(self) -> Dict[str, Any]:
        """API 사용 통계 반환"""
        return self.usage_stats.copy()

    def reset_usage_stats(self):
        """사용 통계 초기화"""
        self.usage_stats = {
            "total_calls": 0,
            "total_input_tokens": 0,
            "total_output_tokens": 0,
            "total_cost": 0.0
        }


# 싱글톤 인스턴스
_openai_client = None


def get_openai_client() -> OpenAIClient:
    """OpenAI 클라이언트 싱글톤 인스턴스 반환"""
    global _openai_client
    if _openai_client is None:
        _openai_client = OpenAIClient()
    return _openai_client


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    client = get_openai_client()
    test_result = client.test_connection()

    print("\n" + "="*60)
    print("OpenAI GPT 연결 테스트")
    print("="*60)
    print(f"클라이언트 사용 가능: {test_result['available']}")
    print(f"모델: {test_result['model']}")
    print(f"API 키 설정: {test_result['api_key_configured']}")
    print(f"테스트 성공: {test_result['test_success']}")
    print(f"응답: {test_result['test_message']}")
    print(f"예상 비용: ${test_result['estimated_cost']:.6f}")
    print("="*60)
