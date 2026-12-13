"""GPT 기반 다중 계약서 충돌 분석 엔진"""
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


class GPTConflictAnalyzer:
    """GPT 기반 계약서 충돌 분석"""

    def __init__(self):
        self.gpt_client = get_openai_client()
        self.approval_mgr = get_approval_manager()

    def analyze_pair_conflicts(self, contract_a: Dict, contract_b: Dict) -> Optional[Dict]:
        """두 계약서 간 충돌 분석

        Args:
            contract_a: 계약서 A 분석 결과
            contract_b: 계약서 B 분석 결과

        Returns:
            {
                'contract_a_id': str,
                'contract_b_id': str,
                'conflicts': [
                    {
                        'type': str,
                        'severity': 'critical'|'high'|'medium'|'low',
                        'description': str,
                        'clause_a': str,
                        'clause_b': str,
                        'legal_basis': str,
                        'recommendation': str
                    }
                ],
                'summary': str,
                'confidence': float,
                'raw_response': str
            }
        """
        try:
            contract_a_id = contract_a.get('contract_id', 'A')
            contract_b_id = contract_b.get('contract_id', 'B')

            prompt = self._build_analysis_prompt(contract_a, contract_b)

            response = self.gpt_client.invoke_with_json_response(
                prompt=prompt,
                temperature=0.3,
                max_tokens=4000,
                system_prompt=self._get_system_prompt()
            )

            if not response['success']:
                logger.error(f"충돌 분석 실패 ({contract_a_id} vs {contract_b_id}): {response['error']}")
                return None

            # API 사용량 로깅
            self.approval_mgr.log_usage(
                operation="gpt_conflict_analysis",
                input_tokens=response.get('input_tokens', 0),
                output_tokens=response.get('output_tokens', 0),
                cost=response.get('cost', 0.0),
                success=True
            )

            # JSON 파싱
            try:
                analysis_data = json.loads(response['content'])
                analysis_data['contract_a_id'] = contract_a_id
                analysis_data['contract_b_id'] = contract_b_id
                analysis_data['raw_response'] = response['content']
                return analysis_data
            except json.JSONDecodeError as e:
                logger.error(f"JSON 파싱 실패: {e}")
                return None

        except Exception as e:
            logger.error(f"충돌 분석 중 오류: {e}")
            return None

    def analyze_all_combinations(self, contracts: Dict[str, Dict]) -> List[Dict]:
        """모든 계약서 조합 분석 (최대 3개)

        Args:
            contracts: {contract_id: analysis_result}

        Returns:
            List of conflict analyses for all combinations
        """
        contract_list = list(contracts.items())[:3]  # 최대 3개
        all_conflicts = []

        # 모든 조합 비교 (1-2, 1-3, 2-3)
        for i in range(len(contract_list)):
            for j in range(i + 1, len(contract_list)):
                contract_a_id, contract_a_data = contract_list[i]
                contract_b_id, contract_b_data = contract_list[j]

                if contract_a_data.get('error') or contract_b_data.get('error'):
                    logger.warning(f"분석 불완전: {contract_a_id} 또는 {contract_b_id}")
                    continue

                conflicts = self.analyze_pair_conflicts(contract_a_data, contract_b_data)
                if conflicts:
                    all_conflicts.append(conflicts)

        return all_conflicts

    def _get_system_prompt(self) -> str:
        """시스템 프롬프트"""
        return """당신은 계약법 전문가입니다.

두 계약서를 비교하여 실질적인 법적 충돌을 판단하세요.

중요 원칙:
1. 단순 계약기간 중복은 충돌이 아닙니다.
2. 동일한 종료일이나 시작일은 충돌이 아닙니다.
3. 실질적인 충돌:
   - 동일한 대상에 대한 상충하는 권리 (독점, 지식재산권)
   - 상충하는 의무 (비밀유지 vs 공개 의무)
   - 제3자 제한으로 인한 의무 불이행
   - 상충하는 지배 조항

4. 모든 충돌은 계약서의 실제 조항으로 근거를 제시하세요.
5. JSON 형식으로만 응답하세요."""

    def _build_analysis_prompt(self, contract_a: Dict, contract_b: Dict) -> str:
        """분석 프롬프트 생성"""
        return f"""다음 두 계약서를 비교하여 실질적인 법적 충돌을 분석하세요.

계약서 A ({contract_a.get('contract_id', 'A')}):
- 당사자: {contract_a.get('parties', {})}
- 목적: {contract_a.get('purpose', 'N/A')}
- 기간: {contract_a.get('period', {})}
- 권리: {json.dumps(contract_a.get('rights', [])[:2], ensure_ascii=False)}
- 의무: {json.dumps(contract_a.get('obligations', [])[:2], ensure_ascii=False)}
- 독점: {contract_a.get('exclusivity', {})}
- IP: {contract_a.get('ip_ownership', {})}
- 비밀유지: {contract_a.get('confidentiality', {})}
- 제3자 제한: {contract_a.get('third_party_restrictions', {})}

계약서 B ({contract_b.get('contract_id', 'B')}):
- 당사자: {contract_b.get('parties', {})}
- 목적: {contract_b.get('purpose', 'N/A')}
- 기간: {contract_b.get('period', {})}
- 권리: {json.dumps(contract_b.get('rights', [])[:2], ensure_ascii=False)}
- 의무: {json.dumps(contract_b.get('obligations', [])[:2], ensure_ascii=False)}
- 독점: {contract_b.get('exclusivity', {})}
- IP: {contract_b.get('ip_ownership', {})}
- 비밀유지: {contract_b.get('confidentiality', {})}
- 제3자 제한: {contract_b.get('third_party_restrictions', {})}

다음 JSON 형식으로 충돌을 분석하세요:
{{
  "conflicts": [
    {{
      "type": "충돌 유형 (독점권 충돌, IP 소유권 충돌, 비밀유지 충돌 등)",
      "severity": "critical/high/medium/low",
      "description": "충돌의 구체적 설명",
      "clause_a": "계약 A의 관련 조항",
      "clause_b": "계약 B의 관련 조항",
      "legal_basis": "법적 근거 (민법, 저작권법 등)",
      "recommendation": "해결 방안"
    }}
  ],
  "summary": "종합 평가 (충돌 없음 / 잠재적 충돌 / 충돌 가능성 높음)",
  "confidence": 0.85
}}"""
