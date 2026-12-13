"""GPT 기반 거래 정보 추출 및 분석 엔진"""
import json
import logging
from typing import Dict, List, Optional
from dataclasses import dataclass

try:
    from openai_client import get_openai_client
except ImportError:
    from src.openai_client import get_openai_client

logger = logging.getLogger(__name__)


@dataclass
class PartyInfo:
    """거래 당사자 정보"""
    name: str
    role: str  # 갑/을/발주자/공급자/구매자/판매자 등
    contact: Optional[str] = None
    source_clause: Optional[str] = None


@dataclass
class AmountInfo:
    """금액 정보"""
    total_amount: Optional[int] = None  # 총계약금액
    down_payment: Optional[int] = None  # 계약금
    interim_payment: Optional[int] = None  # 중도금
    final_payment: Optional[int] = None  # 잔금
    currency: str = "KRW"
    is_specified: bool = False  # 금액 명시 여부
    description: str = ""  # "계약금액 미명시" 등
    source_clause: Optional[str] = None


@dataclass
class TransactionFlow:
    """거래 흐름"""
    payer: Optional[str] = None  # 지급자
    payee: Optional[str] = None  # 수급자
    product_or_service: Optional[str] = None  # 제공 대상
    payment_direction: Optional[str] = None  # 금전 흐름 (A→B)
    supply_direction: Optional[str] = None  # 공급 흐름 (A→B)
    source_clause: Optional[str] = None


@dataclass
class RightInfo:
    """권리 정보"""
    right_holder: str
    counterparty: str
    content: str
    source_clause: str
    contract_text: str
    is_verified: bool = False


@dataclass
class ObligationInfo:
    """의무 정보"""
    obligor: str
    counterparty: str
    content: str
    source_clause: str
    contract_text: str
    is_verified: bool = False


class GPTTransactionAnalyzer:
    """GPT 기반 거래 정보 분석 엔진"""

    def __init__(self):
        self.client = get_openai_client()
        self.model = "gpt-4o-mini"

    def analyze_transaction(self, contract_text: str, contract_id: str) -> Dict:
        """계약서 원문에서 거래 정보 분석"""
        analysis = {
            'contract_id': contract_id,
            'parties': [],
            'transaction_flows': [],
            'amounts': None,
            'payment_conditions': {},
            'rights': [],
            'obligations': [],
            'analysis_status': 'pending',
            'error': None
        }

        try:
            # 조항 단위로 청킹
            clauses = self._chunk_contract(contract_text)

            # GPT를 통한 거래 정보 추출
            extraction_result = self._extract_with_gpt(clauses)

            if extraction_result.get('success'):
                analysis['parties'] = extraction_result.get('parties', [])
                analysis['transaction_flows'] = extraction_result.get('flows', [])
                analysis['amounts'] = extraction_result.get('amounts')
                analysis['payment_conditions'] = extraction_result.get('payment_conditions', {})
                analysis['rights'] = extraction_result.get('rights', [])
                analysis['obligations'] = extraction_result.get('obligations', [])
                analysis['analysis_status'] = 'completed'
            else:
                analysis['error'] = extraction_result.get('error', 'GPT 분석 실패')
                analysis['analysis_status'] = 'failed'

        except Exception as e:
            logger.error(f"거래 분석 오류: {e}")
            analysis['error'] = str(e)
            analysis['analysis_status'] = 'error'

        return analysis

    def _chunk_contract(self, contract_text: str) -> List[Dict]:
        """계약서를 조항 단위로 청킹"""
        clauses = []
        lines = contract_text.split('\n')
        current_clause = {
            'number': '',
            'title': '',
            'content': []
        }

        for line in lines:
            # 조항 번호 감지 (제1조, 제1-1조 등)
            if line.strip().startswith('제') and '조' in line:
                if current_clause['content']:
                    clauses.append(current_clause)
                current_clause = {
                    'number': line.strip().split()[0],
                    'title': line.strip(),
                    'content': []
                }
            else:
                current_clause['content'].append(line)

        if current_clause['content']:
            clauses.append(current_clause)

        return clauses

    def _extract_with_gpt(self, clauses: List[Dict]) -> Dict:
        """GPT를 이용한 거래 정보 추출"""
        # 주요 조항만 선택 (처음 20개)
        key_clauses = clauses[:20]

        clause_text = "\n".join([
            f"{c['number']} {c['title']}\n" + "\n".join(c['content'][:100])
            for c in key_clauses
        ])

        system_prompt = """당신은 계약서 분석 전문가입니다.
주어진 계약서 조항을 분석하여 다음 정보를 JSON 형식으로 추출하세요:

1. parties: 계약 당사자 목록 (name, role, source_clause)
2. transaction_flows: 거래 흐름 (payer, payee, product_or_service, source_clause)
3. amounts: 금액 정보 (total_amount, down_payment, interim_payment, final_payment, description, source_clause)
4. payment_conditions: 지급 조건 (terms, timing, source_clause)
5. rights: 권리 목록 (right_holder, counterparty, content, source_clause, contract_text)
6. obligations: 의무 목록 (obligor, counterparty, content, source_clause, contract_text)

주의사항:
- 금액이 한글로 작성된 경우 숫자로 변환하세요.
- 금액이 명시되지 않으면 "계약금액 미명시"로 표시하세요.
- 모든 정보에 근거 조항을 포함하세요.
- 추출한 텍스트가 실제 계약서에 존재하는지 검증하세요.
- 추출 실패한 항목은 명시적으로 null 또는 빈 배열로 표시하세요."""

        user_prompt = f"""다음 계약서 조항을 분석하여 거래 정보를 추출하세요:

{clause_text}

JSON 형식으로 반환하세요."""

        try:
            # OpenAIClient의 invoke_with_json_response 메서드 사용
            response = self.client.invoke_with_json_response(
                prompt=user_prompt,
                system_prompt=system_prompt,
                max_tokens=2048
            )

            if response.get('success'):
                content = response.get('content', '')
                try:
                    result = json.loads(content)
                    result['success'] = True
                    return result
                except json.JSONDecodeError:
                    logger.error(f"JSON 파싱 실패: {content[:200]}")
                    return {'success': False, 'error': 'JSON 파싱 실패'}
            else:
                return {'success': False, 'error': response.get('error', 'GPT 호출 실패')}

        except Exception as e:
            logger.error(f"GPT API 호출 실패: {e}")
            return {'success': False, 'error': str(e)}

    def verify_extraction(self, extracted_text: str, contract_text: str) -> bool:
        """추출된 텍스트가 계약서에 존재하는지 검증"""
        if not extracted_text:
            return False

        # 첫 30자만 비교 (정확도 향상)
        search_text = extracted_text[:30].strip()
        return search_text.lower() in contract_text.lower()
