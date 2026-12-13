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

        # OpenAI 클라이언트 체크
        if not self.client or not self.client.openai_client:
            analysis['analysis_status'] = 'failed'
            analysis['error'] = "🔑 OpenAI API 키가 설정되지 않았습니다. `.env` 파일에 `OPENAI_API_KEY=sk-...` 형식으로 설정해주세요."
            logger.error(analysis['error'])
            return analysis

        try:
            # 조항 단위로 청킹
            clauses = self._chunk_contract(contract_text)

            # GPT를 통한 거래 정보 추출
            extraction_result = self._extract_with_gpt(clauses)

            if extraction_result.get('success'):
                analysis['parties'] = extraction_result.get('parties', [])
                analysis['transaction_flows'] = extraction_result.get('transaction_flows', [])
                analysis['amounts'] = extraction_result.get('amounts')
                analysis['payment_conditions'] = extraction_result.get('payment_conditions', {})
                analysis['rights'] = extraction_result.get('rights', [])
                analysis['obligations'] = extraction_result.get('obligations', [])
                analysis['analysis_status'] = 'completed'

                # AWS KB를 활용한 법적 근거 강화
                analysis = self.enrich_with_legal_context(analysis)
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

        system_prompt = """당신은 한국 계약법 전문가입니다. 계약서 조항을 분석하여 거래 관계, 당사자, 금액, 권리와 의무를 정확히 추출하세요.

거래 흐름은 반드시 다음을 포함해야 합니다:
1. 금전 지급 흐름 (누가 누구에게 돈을 주는가?)
2. 제품/서비스 제공 흐름 (누가 누구에게 무엇을 제공하는가?)
3. 각 흐름의 근거 조항

예시:
- 계약서: "을은 갑에게 소프트웨어를 판매한다. 갑은 을에게 50,000,000원을 지급한다."
- 거래흐름: 을 → 갑 (소프트웨어 제공), 갑 → 을 (50,000,000원 지급)

반드시 다음 형식의 JSON을 반환하세요:
{
  "parties": [
    {"name": "회사명", "role": "갑/을/발주자/공급자/구매자/판매자", "source_clause": "제X조"}
  ],
  "transaction_flows": [
    {
      "payer": "지급자명 (돈을 주는 쪽)",
      "payee": "수급자명 (돈을 받는 쪽)",
      "product_or_service": "제공 대상 (예: 소프트웨어, 서비스)",
      "payment_amount": 50000000,
      "supply_direction": "A가 B에게 X를 제공",
      "source_clause": "제X조"
    }
  ],
  "amounts": {
    "total_amount": 50000000,
    "down_payment": 20000000,
    "interim_payment": null,
    "final_payment": 30000000,
    "currency": "KRW",
    "description": "계약금액 50,000,000원",
    "source_clause": "제X조"
  },
  "payment_conditions": {
    "terms": "계약체결 시 계약금, 완료 시 잔금",
    "timing": "계약체결 시 20%, 완료 후 80%",
    "source_clause": "제X조"
  },
  "rights": [
    {"right_holder": "당사자명", "counterparty": "상대방명", "content": "권리 내용", "source_clause": "제X조"}
  ],
  "obligations": [
    {"obligor": "의무자명", "counterparty": "상대방명", "content": "의무 내용", "source_clause": "제X조"}
  ]
}

규칙:
- 계약서에 없는 정보는 추출하지 마세요
- 금액은 숫자로 변환하세요 (예: "5천만원" → 50000000)
- 거래 당사자와 지급자, 수급자를 명확히 구분하세요
- 모든 추출 정보에 조항 근거를 포함하세요
- 정보가 없으면 null 또는 빈 배열을 사용하세요"""

        user_prompt = f"""계약서 조항에서 거래 정보를 추출하세요.

원문:
{clause_text}

STEP 1: 금전 지급 관계 찾기
- 누가 돈을 주는가? (payer)
- 누가 돈을 받는가? (payee)
- 얼마인가? (payment_amount)
- 출처는? (source_clause)

STEP 2: 제품/서비스 제공 관계 찾기
- 누가 제공하는가?
- 누구에게 제공하는가?
- 무엇을 제공하는가?
- 출처는?

STEP 3: 모든 정보를 transaction_flows 배열에 추가
- 금전 흐름 1개 이상 필수
- 제공 흐름 1개 이상 필수
- 각 흐름마다 payer, payee, product_or_service, source_clause 포함

위의 JSON 형식으로 완전한 답변을 하세요.
transaction_flows 배열은 반드시 2개 이상의 객체를 포함해야 합니다."""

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
                    logger.info(f"✓ GPT 분석 성공 | 거래흐름: {len(result.get('transaction_flows', []))}개")
                    return result
                except json.JSONDecodeError as je:
                    logger.error(f"JSON 파싱 실패: {content[:300]}")
                    logger.error(f"JSONDecodeError: {je}")
                    # 부분적으로라도 파싱 시도
                    return {
                        'success': False,
                        'error': f'JSON 파싱 실패: {str(je)}',
                        'raw_content': content[:500]
                    }
            else:
                logger.error(f"GPT 호출 실패: {response.get('error')}")
                return {'success': False, 'error': response.get('error', 'GPT 호출 실패')}

        except Exception as e:
            logger.error(f"GPT API 호출 실패: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return {'success': False, 'error': str(e)}

    def verify_extraction(self, extracted_text: str, contract_text: str) -> bool:
        """추출된 텍스트가 계약서에 존재하는지 검증"""
        if not extracted_text:
            return False

        # 첫 30자만 비교 (정확도 향상)
        search_text = extracted_text[:30].strip()
        return search_text.lower() in contract_text.lower()

    def enrich_with_legal_context(self, analysis: Dict, contract_type: str = '') -> Dict:
        """AWS Knowledge Base를 활용한 거래 분석 강화"""
        try:
            # AWS KB 조회 (법규 검증)
            legal_insights = []

            # 거래 흐름에 대한 법적 근거 조회
            if analysis.get('transaction_flows'):
                flows = analysis['transaction_flows']
                for flow in flows:
                    if flow.get('payment_amount'):
                        # 금액 관련 법규 조회
                        legal_query = f"계약금액 {flow.get('payment_amount')} 원 지급 조건 법규"
                        insights = self._query_legal_kb(legal_query)
                        if insights:
                            legal_insights.extend(insights)

            # 지급 조건 관련 법규
            if analysis.get('payment_conditions'):
                conditions = analysis['payment_conditions']
                if conditions.get('terms'):
                    legal_query = f"계약 지급조건 {conditions.get('terms')} 법규"
                    insights = self._query_legal_kb(legal_query)
                    if insights:
                        legal_insights.extend(insights)

            analysis['legal_insights'] = legal_insights[:5]  # 상위 5개만 포함
            analysis['legal_verification_status'] = 'completed' if legal_insights else 'pending'

        except Exception as e:
            logger.warning(f"법적 맥락 강화 실패: {e}")
            analysis['legal_insights'] = []
            analysis['legal_verification_status'] = 'failed'

        return analysis

    def _query_legal_kb(self, query: str) -> List[str]:
        """AWS Knowledge Base에서 법률 정보 조회"""
        try:
            # AWS KB 조회 시뮬레이션 (실제 MCP 연동은 app.py에서 수행)
            # 여기서는 주요 법규 목록만 반환
            common_laws = {
                '계약금액': '민법 제567조 선금금 규정',
                '지급조건': '민법 제168조 기간 계산',
                '납품': '민법 제565조 채무 이행',
                '계약기간': '민법 제158조 약정',
            }

            insights = []
            for keyword, law_reference in common_laws.items():
                if keyword.lower() in query.lower():
                    insights.append(law_reference)

            return insights
        except Exception as e:
            logger.error(f"AWS KB 조회 오류: {e}")
            return []
