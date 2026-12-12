"""AWS Bedrock/Anthropic Claude 모델 통합 모듈"""
import os
import logging
from pathlib import Path
from typing import Dict, Any
from dotenv import load_dotenv

# .env 파일 로드
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(env_path)

logger = logging.getLogger(__name__)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
BEDROCK_REGION = os.getenv("AWS_REGION", "us-east-1")
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "us.anthropic.claude-haiku-4-5-20251001-v1:0")


class ClaudeClient:
    """Claude AI 모델 클라이언트 (Anthropic API)"""

    def __init__(self):
        self.api_key = ANTHROPIC_API_KEY and ANTHROPIC_API_KEY.strip()
        self.model_id = "claude-3-5-haiku-20241022"
        self.anthropic_client = None

        if self.api_key:
            self._initialize_client()
        else:
            logger.warning("⚠️ ANTHROPIC_API_KEY 환경 변수가 없습니다.")

    def _initialize_client(self):
        """Anthropic 클라이언트 초기화"""
        try:
            import anthropic
            self.anthropic_client = anthropic.Anthropic(api_key=self.api_key)
            logger.info(f"✓ Claude 클라이언트 초기화 성공 (Model: {self.model_id})")
        except ImportError:
            logger.error("✗ anthropic 라이브러리 미설치: pip install anthropic")
            self.anthropic_client = None
        except Exception as e:
            logger.error(f"✗ Claude 클라이언트 초기화 실패: {e}")
            self.anthropic_client = None

    def invoke_model(self, prompt: str, max_tokens: int = 2048) -> Dict[str, Any]:
        """
        Claude 모델 호출

        Args:
            prompt: 모델에 전달할 프롬프트
            max_tokens: 최대 토큰 수

        Returns:
            {
                'success': bool,
                'content': str,  # 성공 시 응답 텍스트
                'model': str,  # 사용된 모델
                'tokens': int,  # 사용된 토큰
                'error': str,  # 오류 메시지
            }
        """
        result = {
            'success': False,
            'content': '',
            'model': self.model_id,
            'tokens': 0,
            'error': '',
        }

        if not self.anthropic_client:
            result['error'] = "Claude 클라이언트가 초기화되지 않았습니다. ANTHROPIC_API_KEY를 설정하세요."
            logger.error(result['error'])
            return result

        try:
            message = self.anthropic_client.messages.create(
                model=self.model_id,
                max_tokens=max_tokens,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )

            if message.content:
                result['success'] = True
                result['content'] = message.content[0].text
                result['tokens'] = message.usage.output_tokens
                logger.info(f"✓ Claude 모델 호출 성공")

        except Exception as e:
            result['error'] = f"{type(e).__name__}: {str(e)}"
            logger.error(f"✗ Claude 호출 오류: {result['error']}")

        return result

    def test_connection(self) -> Dict[str, Any]:
        """
        Claude 연결 테스트

        Returns:
            테스트 결과
        """
        test_result = {
            'available': self.anthropic_client is not None,
            'model': self.model_id,
            'api_key_configured': bool(self.api_key),
            'test_success': False,
            'test_message': ''
        }

        if not test_result['available']:
            test_result['test_message'] = "Claude 클라이언트가 초기화되지 않았습니다."
            return test_result

        # 간단한 모델 호출 테스트
        response = self.invoke_model(
            "한 단어로 대답해: 계약서란?",
            max_tokens=100
        )

        test_result['test_success'] = response['success']
        test_result['test_message'] = response['content'] if response['success'] else response['error']

        return test_result


# 싱글톤 인스턴스
_claude_client = None


def get_claude_client() -> ClaudeClient:
    """Claude 클라이언트 싱글톤 인스턴스 반환"""
    global _claude_client
    if _claude_client is None:
        _claude_client = ClaudeClient()
    return _claude_client


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    client = get_claude_client()
    test_result = client.test_connection()

    print("\n" + "="*60)
    print("Claude AI 모델 연결 테스트")
    print("="*60)
    print(f"클라이언트 사용 가능: {test_result['available']}")
    print(f"모델: {test_result['model']}")
    print(f"API 키 설정: {test_result['api_key_configured']}")
    print(f"\n테스트 결과: {'✓ 성공' if test_result['test_success'] else '✗ 실패'}")
    print(f"\n응답:\n{test_result['test_message']}")
    print("="*60)
