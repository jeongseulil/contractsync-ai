"""OpenAI GPT 기반 계약서 문맥 분석"""
import json
from typing import Dict, List, Optional
from dataclasses import dataclass
from pydantic import BaseModel, Field, ValidationError
import logging
try:
    from openai_client import get_openai_client
    from contract_chunking import ContractChunker, ContractClause
    from api_approval import get_approval_manager
except ImportError:
    from src.openai_client import get_openai_client
    from src.contract_chunking import ContractChunker, ContractClause
    from src.api_approval import get_approval_manager


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ContractAnalysisSchema(BaseModel):
    """계약 분석 결과 스키마"""
    parties: List[str] = Field(..., description="계약 당사자 전체 (갑, 을 포함)")
    purchaser_name: str = Field(..., description="갑(purchaser) 실제 기업명")
    supplier_name: str = Field(..., description="을(supplier) 실제 기업명")
    contract_purpose: str = Field(..., description="계약 목적 및 거래 대상")
    rights_holder: str = Field(default="", description="권리자")
    rights_content: str = Field(default="", description="권리 내용")
    obligation_party: str = Field(default="", description="의무자")
    obligation_counterparty: str = Field(default="", description="의무 상대방")
    obligation_content: str = Field(default="", description="의무 내용")
    obligation_type: str = Field(default="", description="의무 유형 (납품, 용역, 비밀유지 등)")
    exclusivity_condition: str = Field(default="", description="독점 공급 조건 (있으면 명시, 없으면 '없음')")
    third_party_restriction: str = Field(default="", description="제3자 제공 제한 (있으면 명시, 없으면 '없음')")
    ip_ownership: str = Field(default="", description="지식재산권 귀속")
    confidentiality_obligation: str = Field(default="", description="비밀유지 의무 (있으면 '의무', 없으면 '없음')")
    delivery_maintenance: str = Field(default="", description="납품 및 유지보수 의무")
    payment_terms: str = Field(default="", description="지급 조건")
    termination_condition: str = Field(default="", description="계약 해지 조건")
    exception_conditions: str = Field(default="", description="예외 조건")
    scope_of_application: str = Field(default="", description="적용 범위")
    contract_period: str = Field(default="", description="적용 기간")
    confidence: float = Field(default=0.0, ge=0, le=1, description="분석 신뢰도 (0-1)")


class AnalysisResult:
    """분석 결과 (원문 연결)"""
    def __init__(self, analysis: ContractAnalysisSchema, clause: ContractClause):
        self.analysis = analysis
        self.contract_id = clause.contract_id
        self.clause_number = clause.clause_number
        self.page_number = clause.page_number
        self.original_text = clause.original_text

    def to_dict(self) -> Dict:
        return {
            'contract_id': self.contract_id,
            'clause_number': self.clause_number,
            'page_number': self.page_number,
            'original_text': self.original_text,
            'analysis': self.analysis.model_dump()
        }


class ContractAnalyzer:
    """OpenAI GPT를 활용한 계약서 분석"""

    def __init__(self, enable_caching: bool = True):
        self.client = get_openai_client()
        self.enable_caching = enable_caching
        self.analysis_cache = {}  # 캐싱: (contract_id, clause_number) -> analysis_result

    def analyze_clause(self, clause: ContractClause, use_cache: bool = True,
                      require_approval: bool = True) -> Optional[AnalysisResult]:
        """단일 조항 분석"""
        try:
            # 캐시 확인
            cache_key = (clause.contract_id, clause.clause_number)
            if use_cache and self.enable_caching and cache_key in self.analysis_cache:
                logger.debug(f"캐시에서 로드: {clause.contract_id}/{clause.clause_number}")
                cached_data = self.analysis_cache[cache_key]
                analysis = ContractAnalysisSchema(**cached_data['analysis'])
                return AnalysisResult(analysis, clause)

            # 사용자 승인 확인 (필요시)
            if require_approval:
                approval_mgr = get_approval_manager()
                estimated_cost = 0.001  # 조항 분석 평균 비용
                if not approval_mgr.should_proceed_with_cost_warning(estimated_cost):
                    logger.warning(f"사용자 승인 거절: {clause.contract_id}/{clause.clause_number}")
                    return None

            prompt = self._build_analysis_prompt(clause)
            response = self.client.invoke_with_json_response(
                prompt=prompt,
                temperature=0.2,  # 낮은 창의성 (일관성)
                system_prompt=self._get_system_prompt()
            )

            if not response['success']:
                logger.warning(f"GPT 응답 오류: {clause.contract_id}/{clause.clause_number}: {response['error']}")
                return None

            # API 사용량 로깅
            approval_mgr = get_approval_manager()
            approval_mgr.log_usage(
                operation="contract_clause_analysis",
                input_tokens=response.get('input_tokens', 0),
                output_tokens=response.get('output_tokens', 0),
                cost=response.get('cost', 0.0),
                success=True
            )

            analysis_data = self._parse_response(response['content'])
            if not analysis_data:
                return None

            analysis = ContractAnalysisSchema(**analysis_data)

            # 캐시 저장
            if self.enable_caching:
                self.analysis_cache[cache_key] = {
                    'analysis': analysis.model_dump(),
                    'page': clause.page_number
                }

            return AnalysisResult(analysis, clause)

        except ValidationError as e:
            logger.error(f"스키마 검증 실패 ({clause.contract_id}/{clause.clause_number}): {e}")
            return None
        except Exception as e:
            logger.error(f"분석 오류 ({clause.contract_id}/{clause.clause_number}): {e}")
            return None

    def analyze_contract(self, file_path: str, contract_id: str) -> List[AnalysisResult]:
        """전체 계약서 분석 (조항 단위 청킹)"""
        logger.info(f"계약서 분석 시작: {contract_id}")
        chunker = ContractChunker(file_path, contract_id)
        clauses = chunker.identify_clauses()

        logger.info(f"총 {len(clauses)}개 조항 식별")
        results = []

        for clause in clauses:
            result = self.analyze_clause(clause)
            if result:
                results.append(result)

        logger.info(f"분석 완료: {len(results)}/{len(clauses)} 조항 성공")
        return results

    def _get_system_prompt(self) -> str:
        """GPT 시스템 프롬프트"""
        return """당신은 법률 계약서 분석 전문가입니다.
주어진 계약서 조항을 분석하여 정확하고 일관된 정보를 추출해야 합니다.

중요 원칙:
1. 조항 원문에 명시되지 않은 정보는 절대 생성하지 마세요.
2. 각 필드는 원문에서 직접 추출한 내용만 포함하세요.
3. 불확실한 내용은 빈 문자열로 처리하세요.
4. confidence는 추출 정보의 신뢰도 (0-1)를 나타냅니다.
5. JSON 형식으로만 응답하세요."""

    def _build_analysis_prompt(self, clause: ContractClause) -> str:
        """GPT 프롬프트 생성"""
        return f"""다음 계약서 조항을 분석하세요.

계약서 ID: {clause.contract_id}
조항번호: {clause.clause_number}
페이지: {clause.page_number}

조항 원문:
---
{clause.original_text}
---

다음 JSON 형식으로 응답하세요:
{{
  "parties": ["모든 당사자 나열"],
  "purchaser_name": "갑(계약 발주자/구매자) 기업명",
  "supplier_name": "을(계약 이행자/공급자) 기업명",
  "contract_purpose": "계약의 목적 및 거래 대상",
  "rights_holder": "권리자",
  "rights_content": "권리 내용",
  "obligation_party": "의무자",
  "obligation_counterparty": "의무 상대방",
  "obligation_content": "의무 내용",
  "obligation_type": "의무 유형 (납품, 용역, 비밀유지, 유지보수 등)",
  "exclusivity_condition": "독점 공급 조건 (있으면 명시, 없으면 '없음')",
  "third_party_restriction": "제3자 제공 제한 (있으면 명시, 없으면 '없음')",
  "ip_ownership": "지식재산권 귀속",
  "confidentiality_obligation": "비밀유지 의무 (있으면 '의무', 없으면 '없음')",
  "delivery_maintenance": "납품 및 유지보수 의무",
  "payment_terms": "지급 조건",
  "termination_condition": "계약 해지 조건",
  "exception_conditions": "예외 조건",
  "scope_of_application": "적용 범위",
  "contract_period": "적용 기간",
  "confidence": 0.85
}}"""

    def _parse_response(self, response: str) -> Optional[Dict]:
        """GPT JSON 응답 파싱"""
        try:
            # 혹시 Markdown 코드블록이 있으면 제거
            response = response.strip()
            if response.startswith('```json'):
                response = response[7:]
            if response.startswith('```'):
                response = response[3:]
            if response.endswith('```'):
                response = response[:-3]
            response = response.strip()

            return json.loads(response)
        except json.JSONDecodeError as e:
            logger.error(f"JSON 파싱 실패: {e}\nResponse: {response[:200]}")
            return None
        except Exception as e:
            logger.error(f"응답 처리 오류: {e}")
            return None
