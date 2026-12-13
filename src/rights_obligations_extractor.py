"""GPT 기반 권리·의무 추출 엔진 (청킹 활용)"""
import json
import logging
from typing import Dict, List, Optional
from pydantic import BaseModel, Field

try:
    from openai_client import get_openai_client
    from api_approval import get_approval_manager
    from contract_chunking import ContractClause
except ImportError:
    from src.openai_client import get_openai_client
    from src.api_approval import get_approval_manager
    from src.contract_chunking import ContractClause

logger = logging.getLogger(__name__)


class RightItem(BaseModel):
    """권리 항목"""
    contract_id: str
    clause_number: str
    page_number: int
    holder: str  # 권리자
    counterparty: str  # 상대방
    content: str  # 권리 내용
    condition: str = ""  # 이행 조건
    deadline: str = ""  # 기한
    source_text: str  # 원문 근거


class ObligationItem(BaseModel):
    """의무 항목"""
    contract_id: str
    clause_number: str
    page_number: int
    obligor: str  # 의무자
    counterparty: str  # 상대방
    content: str  # 의무 내용
    condition: str = ""  # 이행 조건
    deadline: str = ""  # 기한
    source_text: str  # 원문 근거


class ExtractionResult(BaseModel):
    """추출 결과"""
    contract_id: str
    total_clauses: int
    successful_clauses: int
    failed_clauses: List[str] = []
    rights: List[RightItem] = []
    obligations: List[ObligationItem] = []


class RightsObligationsExtractor:
    """GPT 기반 권리·의무 추출"""

    def __init__(self):
        self.gpt_client = get_openai_client()
        self.approval_mgr = get_approval_manager()

    def extract_from_clauses(self, clauses: List[ContractClause],
                            parties: Dict[str, str]) -> ExtractionResult:
        """조항 목록에서 권리·의무 추출

        Args:
            clauses: 계약서 조항 목록
            parties: {'purchaser': 'Company A', 'supplier': 'Company B'}

        Returns:
            ExtractionResult
        """
        result = ExtractionResult(
            contract_id=clauses[0].contract_id if clauses else "UNKNOWN",
            total_clauses=len(clauses),
            successful_clauses=0,
            rights=[],
            obligations=[]
        )

        if not clauses:
            return result

        for idx, clause in enumerate(clauses):
            try:
                extracted = self._extract_from_clause(clause, parties)
                if extracted:
                    result.rights.extend(extracted['rights'])
                    result.obligations.extend(extracted['obligations'])
                    result.successful_clauses += 1
                    logger.info(f"✓ 조항 분석: {clause.clause_number}")
            except Exception as e:
                logger.error(f"✗ 조항 분석 실패 ({clause.clause_number}): {e}")
                result.failed_clauses.append(clause.clause_number)

        return result

    def _extract_from_clause(self, clause: ContractClause,
                            parties: Dict[str, str]) -> Optional[Dict]:
        """단일 조항에서 권리·의무 추출"""
        prompt = self._build_extraction_prompt(clause, parties)

        response = self.gpt_client.invoke_with_json_response(
            prompt=prompt,
            temperature=0.2,
            max_tokens=1500,
            system_prompt=self._get_system_prompt()
        )

        if not response['success']:
            return None

        try:
            data = json.loads(response['content'])
            return self._parse_extraction_response(data, clause, parties)
        except json.JSONDecodeError:
            logger.error(f"JSON 파싱 실패: {clause.clause_number}")
            return None

    def _parse_extraction_response(self, data: Dict, clause: ContractClause,
                                   parties: Dict[str, str]) -> Dict:
        """GPT 응답 파싱"""
        rights = []
        obligations = []

        for right in data.get('rights', []):
            if self._verify_source_text(right.get('source_text'), clause.original_text):
                rights.append(RightItem(
                    contract_id=clause.contract_id,
                    clause_number=clause.clause_number,
                    page_number=clause.page_number,
                    holder=right.get('holder', ''),
                    counterparty=right.get('counterparty', ''),
                    content=right.get('content', ''),
                    condition=right.get('condition', ''),
                    deadline=right.get('deadline', ''),
                    source_text=right.get('source_text', '')
                ))

        for obligation in data.get('obligations', []):
            if self._verify_source_text(obligation.get('source_text'), clause.original_text):
                obligations.append(ObligationItem(
                    contract_id=clause.contract_id,
                    clause_number=clause.clause_number,
                    page_number=clause.page_number,
                    obligor=obligation.get('obligor', ''),
                    counterparty=obligation.get('counterparty', ''),
                    content=obligation.get('content', ''),
                    condition=obligation.get('condition', ''),
                    deadline=obligation.get('deadline', ''),
                    source_text=obligation.get('source_text', '')
                ))

        return {'rights': rights, 'obligations': obligations}

    def _verify_source_text(self, source_text: str, clause_text: str) -> bool:
        """원문 근거가 조항에 존재하는지 확인"""
        if not source_text or not clause_text:
            return False
        return source_text[:30].lower() in clause_text.lower()

    def _get_system_prompt(self) -> str:
        """시스템 프롬프트"""
        return """당신은 계약법 전문가입니다.

주어진 계약서 조항에서 권리와 의무를 정확하게 추출하세요.

중요 원칙:
1. 조항 원문에 명시된 내용만 추출하세요.
2. 존재하지 않는 권리나 의무를 생성하지 마세요.
3. 모든 추출 내용에 원문 근거를 포함하세요.
4. 하나의 조항에 여러 권리나 의무가 있으면 각각 분리하세요.
5. JSON 형식으로만 응답하세요."""

    def _build_extraction_prompt(self, clause: ContractClause,
                                parties: Dict[str, str]) -> str:
        """추출 프롬프트 생성"""
        return f"""다음 계약서 조항을 분석하여 권리와 의무를 추출하세요.

조항번호: {clause.clause_number}
페이지: {clause.page_number}

당사자:
- 갑(구매자): {parties.get('purchaser', 'Unknown')}
- 을(공급자): {parties.get('supplier', 'Unknown')}

조항 원문:
---
{clause.original_text}
---

다음 JSON 형식으로 추출하세요:
{{
  "rights": [
    {{
      "holder": "권리자 (갑/을/기타)",
      "counterparty": "상대방",
      "content": "권리 내용",
      "condition": "조건 (있으면)",
      "deadline": "기한 (있으면)",
      "source_text": "원문 근거 (조항의 첫 부분)"
    }}
  ],
  "obligations": [
    {{
      "obligor": "의무자 (갑/을/기타)",
      "counterparty": "상대방",
      "content": "의무 내용",
      "condition": "조건 (있으면)",
      "deadline": "기한 (있으면)",
      "source_text": "원문 근거 (조항의 첫 부분)"
    }}
  ]
}}"""
