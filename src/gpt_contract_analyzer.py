"""GPT 기반 계약서 분석 엔진 (하이브리드 시스템)"""
import json
import logging
from typing import Dict, List, Optional
try:
    from openai_client import get_openai_client
    from api_approval import get_approval_manager
except ImportError:
    from src.openai_client import get_openai_client
    from src.api_approval import get_approval_manager

logger = logging.getLogger(__name__)


class GPTContractAnalyzer:
    """GPT를 활용한 계약서 분석"""

    def __init__(self):
        self.gpt_client = get_openai_client()
        self.approval_mgr = get_approval_manager()

    def analyze_contract(self, contract_text: str, contract_id: str) -> Optional[Dict]:
        """계약서 전체 분석

        Args:
            contract_text: 계약서 원문
            contract_id: 계약서 ID

        Returns:
            {
                'contract_id': str,
                'contract_type': str,
                'parties': {'purchaser': str, 'supplier': str},
                'purpose': str,
                'amount': {'value': float, 'currency': str, 'payment_terms': str},
                'period': {'start_date': str, 'end_date': str},
                'rights': [{'holder': str, 'content': str, 'clause': str}],
                'obligations': [{'party': str, 'content': str, 'clause': str}],
                'exclusivity': {'is_exclusive': bool, 'terms': str},
                'ip_ownership': {'owner': str, 'scope': str},
                'confidentiality': {'is_required': bool, 'scope': str},
                'third_party_restrictions': {'is_restricted': bool, 'scope': str},
                'termination': {'conditions': str},
                'damages': {'applicable': bool, 'terms': str},
                'confidence': float,
                'raw_response': str  # 원본 GPT 응답
            }
        """
        try:
            # 텍스트 길이 제한 (토큰 절약)
            contract_excerpt = contract_text[:8000] if len(contract_text) > 8000 else contract_text

            prompt = self._build_analysis_prompt(contract_excerpt)

            response = self.gpt_client.invoke_with_json_response(
                prompt=prompt,
                temperature=0.2,
                max_tokens=3000,
                system_prompt=self._get_system_prompt()
            )

            if not response['success']:
                logger.error(f"GPT 분석 실패 ({contract_id}): {response['error']}")
                return None

            # API 사용량 로깅
            self.approval_mgr.log_usage(
                operation="gpt_contract_analysis",
                input_tokens=response.get('input_tokens', 0),
                output_tokens=response.get('output_tokens', 0),
                cost=response.get('cost', 0.0),
                success=True
            )

            # JSON 파싱
            try:
                analysis_data = json.loads(response['content'])
                analysis_data['contract_id'] = contract_id
                analysis_data['raw_response'] = response['content']
                return analysis_data
            except json.JSONDecodeError as e:
                logger.error(f"JSON 파싱 실패 ({contract_id}): {e}")
                return None

        except Exception as e:
            logger.error(f"계약서 분석 중 오류 ({contract_id}): {e}")
            return None

    def _get_system_prompt(self) -> str:
        """시스템 프롬프트"""
        return """당신은 법률 계약서 분석 전문가입니다.

주어진 계약서를 체계적으로 분석하여 JSON 형식으로 응답하세요.

중요 원칙:
1. 계약서에 명시된 정보만 추출하세요. 추측이나 가정은 금지합니다.
2. 모든 추출 정보에 계약서의 조항 번호와 원문을 포함하세요.
3. 존재하지 않는 정보는 null 또는 빈 문자열로 표시하세요.
4. confidence는 추출 정보의 신뢰도(0-1)를 나타냅니다.
5. JSON 형식으로만 응답하세요."""

    def _build_analysis_prompt(self, contract_text: str) -> str:
        """분석 프롬프트 생성"""
        return f"""다음 계약서를 분석하고 JSON 형식으로 응답하세요.

계약서 원문:
---
{contract_text}
---

다음 JSON 형식으로 응답하세요:
{{
  "contract_type": "계약 유형 (용역, 근로, 판매, 라이선스 등)",
  "parties": {{
    "purchaser": "갑(발주자/구매자) 기업명",
    "supplier": "을(이행자/공급자) 기업명"
  }},
  "purpose": "계약 목적 및 거래 대상",
  "amount": {{
    "value": 계약금액 (숫자),
    "currency": "통화 (KRW, USD 등)",
    "payment_terms": "지급 조건 및 기한"
  }},
  "period": {{
    "start_date": "시작일 (YYYY-MM-DD)",
    "end_date": "종료일 (YYYY-MM-DD)"
  }},
  "rights": [
    {{
      "holder": "권리자",
      "content": "권리 내용",
      "clause": "조항 번호 및 원문"
    }}
  ],
  "obligations": [
    {{
      "party": "의무자",
      "content": "의무 내용",
      "type": "의무 유형 (납품, 용역, 비밀유지 등)",
      "clause": "조항 번호 및 원문"
    }}
  ],
  "exclusivity": {{
    "is_exclusive": true/false,
    "terms": "독점 범위 및 조건",
    "clause": "조항 번호"
  }},
  "ip_ownership": {{
    "owner": "IP 소유자",
    "scope": "소유 범위 (저작권, 특허, 영업비밀 등)",
    "clause": "조항 번호 및 원문"
  }},
  "confidentiality": {{
    "is_required": true/false,
    "scope": "비밀 대상 및 범위",
    "clause": "조항 번호"
  }},
  "third_party_restrictions": {{
    "is_restricted": true/false,
    "scope": "제3자 제공 제한 사항",
    "clause": "조항 번호"
  }},
  "termination": {{
    "conditions": "계약 해지 조건 및 절차"
  }},
  "damages": {{
    "applicable": true/false,
    "terms": "손해배상 조건"
  }},
  "confidence": 0.85
}}"""


def analyze_multiple_contracts(contracts_data: Dict[str, str]) -> Dict[str, Dict]:
    """다중 계약서 분석

    Args:
        contracts_data: {contract_id: contract_text}

    Returns:
        {contract_id: analysis_result}
    """
    analyzer = GPTContractAnalyzer()
    results = {}

    for contract_id, contract_text in contracts_data.items():
        result = analyzer.analyze_contract(contract_text, contract_id)
        results[contract_id] = result or {'error': 'Analysis failed', 'contract_id': contract_id}

    return results
