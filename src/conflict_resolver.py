"""OpenAI 기반 충돌 해결책 자동 생성 엔진"""
import json
import logging
from typing import Dict, List, Optional
from datetime import datetime
try:
    from conflict_types import normalize_conflict_type
    from openai_client import get_openai_client
    from aws_integration import AWSKnowledgeBase
except ImportError:
    from src.conflict_types import normalize_conflict_type
    from src.openai_client import get_openai_client
    from src.aws_integration import AWSKnowledgeBase

logger = logging.getLogger(__name__)


def generate_conflict_resolution(conflict: Dict, contracts: Dict,
                                use_gpt: bool = True) -> Dict:
    """충돌별 구체적인 해결책 자동 생성

    Args:
        conflict: 탐지된 충돌 정보
        contracts: {contract_id: contract_data}

    Returns:
        {
            'conflict_id': str,
            'resolution_title': str,
            'involved_parties': [str],
            'root_cause': str,
            'legal_risk': str,
            'business_risk': str,
            'resolution_methods': [str],
            'priority': 'critical' | 'high' | 'medium' | 'low',
            'estimated_risk_after': float
        }
    """
    """충돌별 구체적인 해결책 자동 생성 (GPT 활용)"""
    # conflict_type 정규화
    raw_type = conflict.get('type') or conflict.get('conflict_type', '')
    conflict_type_key, conflict_type = normalize_conflict_type(raw_type)
    severity = conflict.get('severity', 'info')

    # 우선순위 결정
    priority_map = {
        'error': 'critical',
        'warning': 'high',
        'info': 'medium'
    }
    priority = priority_map.get(severity, 'medium')

    # GPT 활용 해결책 생성 (선택적)
    if use_gpt:
        try:
            gpt_methods = _generate_gpt_resolution_methods(
                conflict_type, conflict, contracts
            )
        except Exception as e:
            logger.warning(f"GPT 해결책 생성 실패: {e}. 기본 방법 사용.")
            gpt_methods = None
    else:
        gpt_methods = None

    # 기본 구조
    resolution = {
        'conflict_id': conflict.get('conflict_id'),
        'type': conflict_type,
        'resolution_title': _get_resolution_title(conflict_type),
        'involved_parties': _get_involved_parties(conflict, contracts),
        'root_cause': _get_root_cause(conflict_type, conflict),
        'legal_risk': _get_legal_risk(conflict_type, conflict),
        'business_risk': _get_business_risk(conflict_type, conflict),
        'resolution_methods': gpt_methods or _get_resolution_methods(conflict_type, conflict),
        'priority': priority,
        'estimated_risk_after': _calculate_risk_reduction(severity)
    }

    return resolution


def _get_resolution_title(conflict_type: str) -> str:
    """충돌 유형별 해결책 제목"""
    titles = {
        '지식재산권 소유권 충돌': '지식재산권 소유권 명확화',
        '독점계약 충돌 가능성': '독점 범위 재정의 및 예외 조항 추가',
        '비밀유지 의무 충돌 가능성': '비밀유지 범위 조정 및 공개 절차 정의',
        '제3자 제공 제한 충돌': '제3자 제공 허용 대상 및 조건 명시',
        '권리 및 의무 충돌': '권리와 의무의 균형 조정',
        '납품 일정 근접': '납품 일정 조정 또는 담당 역할 재정의',
        '유지보수 조건 충돌': '유지보수 범위 및 비용 명확화',
        '계약금액 및 지급 조건 충돌': '지급 일정 및 금액 명확화',
        '계약 날짜 오류': '계약 시작일 및 종료일 수정',
        '경업 제한 충돌 가능성': '경업 제한 범위 명확화',
        '계약기간 중복': '계약 기간 조율 및 역할 분담 정의'
    }
    return titles.get(conflict_type, f'{conflict_type} 해결')


def _get_involved_parties(conflict: Dict, contracts: Dict) -> List[str]:
    """충돌에 관련된 당사자 추출"""
    parties = []
    detail = conflict.get('detail', {})

    # 계약서 관련 정보에서 당사자 추출
    for contract_id, contract_data in contracts.items():
        party = contract_data.get('party_name', '')
        if party and party not in parties:
            parties.append(party)

    return parties[:5]  # 최대 5개


def _get_root_cause(conflict_type: str, conflict: Dict) -> str:
    """충돌 유형별 근본 원인"""
    root_causes = {
        '지식재산권 소유권 충돌': '동일한 프로젝트나 소프트웨어에 대해 두 계약에서 서로 다른 지식재산권 소유자를 명시하고 있습니다.',
        '독점계약 충돌 가능성': '독점 조항을 포함한 계약들이 겹치는 기간에 존재하여 독점권 행사에 제약이 발생할 수 있습니다.',
        '비밀유지 의무 충돌 가능성': '두 계약 모두 비밀유지 의무를 포함하고 있어 정보 공개 시 의무 충돌 가능성이 있습니다.',
        '제3자 제공 제한 충돌': '한 계약의 제3자 제공 제한이 다른 계약의 필요한 협력사 참여와 충돌합니다.',
        '권리 및 의무 충돌': '계약 간 부여된 권리 또는 부과된 의무가 상호 모순됩니다.',
        '납품 일정 근접': '두 계약의 납품 완료 시기가 매우 가깝거나 겹쳐서 리소스 분산 문제가 발생합니다.',
        '유지보수 조건 충돌': '동일 대상에 대한 유지보수 의무가 계약 간에 상이하게 정의되어 있습니다.',
        '계약금액 및 지급 조건 충돌': '동일 거래 상대방에 대한 계약금액이나 지급 조건이 상이합니다.',
        '계약 날짜 오류': '계약서에 기록된 시작일이 종료일보다 이후입니다.',
        '경업 제한 충돌 가능성': '경업 제한 조항이 있는 계약들이 겹쳐서 사업 운영에 제약이 발생합니다.',
        '계약기간 중복': '여러 계약의 기간이 겹쳐 있어 동시 이행으로 인한 충돌 가능성이 있습니다.'
    }
    return root_causes.get(conflict_type, '계약 간에 조율이 필요한 사항이 발견되었습니다.')


def _get_legal_risk(conflict_type: str, conflict: Dict) -> str:
    """충돌 유형별 법률 위험"""
    legal_risks = {
        '지식재산권 소유권 충돌': '지식재산권 소유권 분쟁으로 인한 소송 위험, 라이선스 위반, 저작권 침해 책임',
        '독점계약 충돌 가능성': '독점권 침해로 인한 채무불이행 소송 및 손해배상 청구 위험',
        '비밀유지 의무 충돌 가능성': '비밀 정보 공개로 인한 계약 위반 및 손해배상 청구 위험',
        '제3자 제공 제한 충돌': '계약 위반 소송 및 협력사에 대한 의무 불이행 책임',
        '권리 및 의무 충돌': '계약 해석 분쟁 및 의무 이행 거부에 따른 소송 위험',
        '납품 일정 근접': '납품 지연으로 인한 채무불이행 및 손해배상 청구 위험',
        '유지보수 조건 충돌': '유지보수 의무 불이행으로 인한 계약 위반 및 손해배상 청구',
        '계약금액 및 지급 조건 충돌': '중복 지급 또는 미지급으로 인한 채무 분쟁',
        '계약 날짜 오류': '계약의 효력 불안정 및 법적 분쟁',
        '경업 제한 충돌 가능성': '경업 제한 의무 위반으로 인한 소송 및 손해배상 청구',
        '계약기간 중복': '동시 의무 이행 불가로 인한 채무불이행 및 손해배상'
    }
    return legal_risks.get(conflict_type, '계약 위반 및 소송 위험 발생 가능')


def _get_business_risk(conflict_type: str, conflict: Dict) -> str:
    """충돌 유형별 사업 위험"""
    business_risks = {
        '지식재산권 소유권 충돌': '사업 운영 중단, 개발 완성 저해, 거래처 신뢰도 하락',
        '독점계약 충돌 가능성': '사업 범위 제약, 매출 기회 상실, 경쟁 역량 감소',
        '비밀유지 의무 충돌 가능성': '경쟁사에 정보 유출 위험, 경쟁 우위 상실',
        '제3자 제공 제한 충돌': '협력 비용 증가, 프로젝트 지연, 품질 저하',
        '권리 및 의무 충돌': '의무 이행 비용 증가, 사업 운영 비효율화',
        '납품 일정 근접': '리소스 부족, 품질 저하, 고객 만족도 하락',
        '유지보수 조건 충돌': '비용 중복, 운영 복잡성 증가, 고객 만족도 저하',
        '계약금액 및 지급 조건 충돌': '현금 흐름 악화, 재정 계획 오류, 수익성 저하',
        '계약 날짜 오류': '계약 효력 불명확으로 인한 사업 계획 차질',
        '경업 제한 충돌 가능성': '사업 범위 제약, 신규 거래처 개발 어려움',
        '계약기간 중복': '자원 배분 어려움, 품질 관리 곤란, 비용 초과'
    }
    return business_risks.get(conflict_type, '사업 운영에 부정적 영향 발생 가능')


def _get_resolution_methods(conflict_type: str, conflict: Dict) -> List[str]:
    """충돌 유형별 해결책 목록"""
    methods = {
        '지식재산권 소유권 충돌': [
            '지식재산권 소유권 명확하게 명시 (어느 당사자가 소유하는지)',
            '계약 간 이용 허락(라이선스) 범위 정의',
            '파생 지식재산권 소유권 사전 합의',
            '분쟁 발생 시 중재 조항 추가',
            '지적재산권 보험 검토'
        ],
        '독점계약 충돌 가능성': [
            '독점 범위(지역, 상품, 용도)를 명확히 제한',
            '기존 계약의 독점권은 인정하되 새 계약은 비독점으로 체결',
            '독점 기간 단축 또는 종료 조건 설정',
            '독점권 위반 시 손해배상액 사전 결정',
            '정기적 검토 및 개정 조항 추가'
        ],
        '비밀유지 의무 충돌 가능성': [
            '비밀유지 대상 정보 목록 명확히 정의',
            '사전 동의하에 허용되는 공개 범위 명시',
            '계약 간 정보 공유 시 필요한 별도 동의 절차 정의',
            '비밀유지 기간 명확히 설정',
            '비밀 정보 처리 절차 및 담당자 지정'
        ],
        '제3자 제공 제한 충돌': [
            '제3자 제공이 허용되는 경우를 구체적으로 명시',
            '승인 대상이 되는 협력사 범위 정의',
            '승인 절차 및 사전 통보 의무 명시',
            '제3자 제공 금지 대상 명확히 한정',
            '제3자 제공 시 책임 소재 명확히'
        ],
        '권리 및 의무 충돌': [
            '계약별 권리와 의무의 범위를 구체적으로 정의',
            '중복되는 권리/의무에 대해 우선순위 설정',
            '상호 배제적 조항으로 양립 불가능성 인정',
            '한 계약의 권리 행사가 다른 계약에 미치는 영향 사전 정의',
            '분쟁 시 조정 절차 추가'
        ],
        '납품 일정 근접': [
            '납품 일정 간격 최소 7일 이상 확보',
            '리소스 부족 시 외부 인력 지원 계획 수립',
            '우선순위 명확히 설정 (A 계약 우선 vs 동시 진행)',
            '지연 시 페널티 및 보상 조건 사전 협의',
            '정기 모니터링 및 조정 회의 일정 수립'
        ],
        '유지보수 조건 충돌': [
            '유지보수 범위(기능 vs 성능 vs 보안) 명확히 구분',
            '각 계약별 유지보수 비용 및 대금 명시',
            '유지보수 대상 시스템 명확히 구분',
            '공동 유지보수 시 비용 분담 비율 명시',
            '우선순위 및 응답 시간(SLA) 정의'
        ],
        '계약금액 및 지급 조건 충돌': [
            '각 계약별 금액을 명확히 구분하여 명시',
            '지급 일정을 정확한 날짜로 명시',
            '할인, 수수료, 세금 등 모든 조정사항 명시',
            '중복 지급 방지를 위한 확인 절차 추가',
            '지급 증거(인보이스, 영수증) 관리 체계 수립'
        ],
        '계약 날짜 오류': [
            '오류 계약 즉시 수정 또는 재작성',
            '계약 효력 개시일 명확히 명시',
            '이전 오류 기간의 의무 이행 상태 확인 및 조정',
            '수정 과정에서 모든 당사자 서명 취득',
            '수정본 배포 및 보관 체계 정립'
        ],
        '경업 제한 충돌 가능성': [
            '경업 제한 범위(업종, 지역, 기간)를 명확히 한정',
            '예외 조항으로 필요한 범위 사전 명시',
            '경업 제한 위반 시 손해배상액 명시',
            '경업 제한 기간을 합리적 범위 내로 제한',
            '이해 당사자와의 사전 협의 및 동의'
        ],
        '계약기간 중복': [
            '계약 기간을 명확히 조정하여 겹침 방지',
            '겹치는 기간에 양립 가능한 역할 분담 정의',
            '거래 상대방 간 협력 체계 수립',
            '기간 연장/종료 조건 사전 정의',
            '분기별 모니터링 회의 추가'
        ]
    }
    return methods.get(conflict_type, ['당사자 간 협의를 통한 추가 조정'])


def _calculate_risk_reduction(severity: str) -> float:
    """해결책 적용 후 위험도 감소율"""
    reduction_map = {
        'error': 0.70,      # 오류: 70% 감소
        'warning': 0.50,    # 경고: 50% 감소
        'info': 0.30        # 정보: 30% 감소
    }
    return reduction_map.get(severity, 0.4)


def generate_legal_solution(conflict: Dict, contracts: Dict, bedrock_client=None) -> Dict:
    """충돌에 대한 구체적인 법적 해결책 생성

    Args:
        conflict: 탐지된 충돌
        contracts: {contract_id: contract_data}
        bedrock_client: Claude AI 클라이언트 (선택적)

    Returns:
        {
            'conflict_id': str,
            'conflicting_parties': [str],
            'contract_a_clauses': [{'text': str, 'page': int, 'clause_num': str}],
            'contract_b_clauses': [{'text': str, 'page': int, 'clause_num': str}],
            'conflict_reason': str,
            'affected_parties': [str],
            'legal_risks': [str],
            'related_laws': [{'law_name': str, 'article': str, 'summary': str}],
            'negotiation_strategy': [str],
            'contract_amendment_options': [str],
            'amendment_examples': {'before': str, 'after': str},
            'consent_required': bool,
            'resolution_priority': str,
            'remaining_risks': [str],
            'legal_review_needed': bool,
            'analysis_confidence': float
        }
    """
    contract_a_id = conflict.get('contract_a_id')
    contract_b_id = conflict.get('contract_b_id')

    contract_a = contracts.get(contract_a_id, {})
    contract_b = contracts.get(contract_b_id, {})

    solution = {
        'conflict_id': conflict.get('conflict_id'),
        'type': conflict.get('type', 'unknown'),
        'conflicting_parties': [
            contract_a.get('party_name', 'Unknown Party A'),
            contract_b.get('party_name', 'Unknown Party B')
        ],
        'contract_a_clauses': _extract_relevant_clauses(contract_a, conflict.get('type')),
        'contract_b_clauses': _extract_relevant_clauses(contract_b, conflict.get('type')),
        'conflict_reason': _get_conflict_reason(conflict.get('type'), contract_a, contract_b),
        'affected_parties': [
            contract_a.get('party_name', ''),
            contract_b.get('party_name', ''),
            contract_a.get('contract_counterparty', ''),
            contract_b.get('contract_counterparty', '')
        ],
        'legal_risks': _get_legal_risks_detailed(conflict.get('type')),
        'related_laws': _get_related_laws(conflict.get('type')),
        'negotiation_strategy': _get_negotiation_strategy(conflict.get('type')),
        'contract_amendment_options': _get_contract_amendments(conflict.get('type')),
        'amendment_examples': _get_amendment_examples(conflict.get('type')),
        'consent_required': _requires_consent(conflict.get('type')),
        'resolution_priority': _calculate_priority(conflict.get('severity', 'info')),
        'remaining_risks': _get_remaining_risks(conflict.get('type')),
        'legal_review_needed': True,
        'analysis_confidence': 0.85
    }

    return solution


def _extract_relevant_clauses(contract: Dict, conflict_type: str) -> List[Dict]:
    """계약서에서 충돌과 관련된 조항 추출"""
    clauses = []
    raw_data = contract.get('raw_data', {})

    if isinstance(raw_data, str):
        try:
            raw_data = json.loads(raw_data)
        except:
            raw_data = {'content': raw_data}

    content = raw_data.get('content', '')

    # 충돌 유형별 키워드 검색
    keywords = {
        '독점': ['독점', '배타적', 'exclusive'],
        '지식재산권': ['저작권', 'IP', '지적재산', 'intellectual'],
        '비밀유지': ['비밀', '기밀', 'confidential', 'trade secret'],
        '제3자': ['제3자', '제삼자', 'third party'],
        '지급': ['지급', '지불', 'payment'],
        '납품': ['납품', '배송', 'delivery']
    }

    for keyword_set in keywords.values():
        for keyword in keyword_set:
            if keyword.lower() in content.lower():
                start = max(0, content.lower().find(keyword.lower()) - 100)
                end = min(len(content), start + 300)
                clauses.append({
                    'text': content[start:end].strip(),
                    'page': 1,
                    'clause_num': 'TBD',
                    'keyword': keyword
                })

    return clauses[:3]  # 최대 3개


def _get_conflict_reason(conflict_type: str, contract_a: Dict, contract_b: Dict) -> str:
    """충돌 원인 상세 분석"""
    party_a = contract_a.get('party_name', 'Company A')
    party_b = contract_b.get('party_name', 'Company B')

    reasons = {
        '독점 공급 충돌': f"{party_a}와 {party_b} 모두 동일한 거래 대상에 대해 배타적 권리를 주장하고 있으며, 적용 기간과 범위가 겹칩니다.",
        '지식재산권 충돌': f"{party_a}와 {party_b}가 동일한 저작물 또는 발명에 대해 서로 다른 소유권 주장을 하고 있습니다.",
        '비밀유지 의무 충돌': f"{party_a}와 {party_b} 모두 상이한 비밀유지 조건을 규정하고 있어 정보 공개 시 의무 충돌 가능성이 있습니다.",
        '제3자 제공 제한 충돌': f"{party_a}의 제3자 제공 제한이 {party_b}의 필요한 협력사 참여와 충돌합니다."
    }

    return reasons.get(conflict_type, f"{party_a}와 {party_b} 간 계약 조건이 상충합니다.")


def _get_legal_risks_detailed(conflict_type: str) -> List[str]:
    """충돌 유형별 상세 법률 위험"""
    risks = {
        '독점 공급 충돌': [
            '독점권 침해로 인한 채무불이행 소송',
            '손해배상 청구 (실제 손해액 + 징벌적 손해배상)',
            '계약 무효화 위험',
            '가처분 신청에 의한 사업 중단'
        ],
        '지식재산권 충돌': [
            '지식재산권 소유권 분쟁 소송',
            '저작권 침해 금지 가처분',
            '라이선스 위반 책임',
            '부정경쟁행위로 인한 손해배상'
        ],
        '비밀유지 의무 충돌': [
            '비밀 정보 공개로 인한 계약 위반',
            '손해배상 청구',
            '가처분 신청에 의한 정보 공개 금지',
            '형사 처벌 가능성 (상법, 부정경쟁 관련)'
        ]
    }

    return risks.get(conflict_type, ['계약 위반 소송', '손해배상 청구'])


def _get_related_laws(conflict_type: str) -> List[Dict]:
    """충돌 유형별 관련 법률"""
    laws = {
        '독점 공급 충돌': [
            {'law_name': '민법', 'article': '제552조', 'summary': '독점계약의 의의 및 성립'},
            {'law_name': '민법', 'article': '제558조', 'summary': '독점계약의 해지'}
        ],
        '지식재산권 충돌': [
            {'law_name': '저작권법', 'article': '제1조', 'summary': '저작권의 보호 목적'},
            {'law_name': '특허법', 'article': '제1조', 'summary': '특허권 보호'}
        ],
        '비밀유지 의무 충돌': [
            {'law_name': '부정경쟁방지법', 'article': '제2조', 'summary': '영업비밀의 정의'},
            {'law_name': '상법', 'article': '제108조', 'summary': '상인의 비밀유지 의무'}
        ]
    }

    return laws.get(conflict_type, [{'law_name': '민법', 'article': '제1조', 'summary': '계약의 자유'}])


def _get_negotiation_strategy(conflict_type: str) -> List[str]:
    """충돌 해결을 위한 협의 전략"""
    strategies = {
        '독점 공급 충돌': [
            '기존 독점 계약의 범위(지역, 용도, 기간)를 명확히 한정하여 신규 계약과 차별화',
            '신규 거래처와 협의하여 독점 범위 외의 시장 세그먼트 정의',
            '기존 거래처로부터 독점권 범위 조정에 대한 서면 동의 확보',
            '독점 기간 내에서 예외 사항을 명시하는 추가 약정서 작성',
            '분쟁 발생 시 즉시 협의 절차를 통한 조정'
        ],
        '지식재산권 충돌': [
            '양쪽 계약서에 명시된 IP 소유권 조항을 상세히 비교 검토',
            '기존 계약의 IP 소유권은 존중하되, 신규 계약에서는 명확한 라이선스 조항 포함',
            '파생 IP(2차 저작물)의 소유권에 대한 명확한 합의',
            '상호 라이선스 조항을 통한 양립 방안 검토'
        ],
        '비밀유지 의무 충돌': [
            '비밀유지 대상 정보를 구체적으로 목록화하여 명확히 정의',
            '계약 간 정보 공유가 필요한 경우 사전 동의 절차 수립',
            '정보 공개의 허용 범위를 구체적으로 명시',
            '비밀유지 기간을 각 계약별로 명확히 설정'
        ]
    }

    return strategies.get(conflict_type, ['당사자 간 협의를 통한 추가 조정'])


def _get_contract_amendments(conflict_type: str) -> List[str]:
    """충돌 해결을 위한 계약 수정 방안"""
    amendments = {
        '독점 공급 충돌': [
            '독점 계약의 적용 범위를 명확히 한정 (지역, 상품, 용도, 채널)',
            '독점 기간을 단축하거나 갱신 조건 추가',
            '독점권 위반 시 손해배상액 사전 결정',
            '비독점 시장 세그먼트 명시적 허용',
            '정기 검토 및 개정 조항 추가'
        ],
        '지식재산권 충돌': [
            'IP 소유권 명확하게 명시 (어느 당사자가 소유하는지)',
            '계약 간 이용 허락(라이선스) 범위 정의',
            '파생 지식재산권 소유권 사전 합의',
            '라이선스료 및 로열티 조건 명시'
        ]
    }

    return amendments.get(conflict_type, ['계약 조항 추가 및 개정'])


def _get_amendment_examples(conflict_type: str) -> Dict[str, str]:
    """수정 전후 계약 조항 예시"""
    examples = {
        '독점 공급 충돌': {
            'before': '을은 갑에게 K-소프트웨어를 독점적으로 공급한다.',
            'after': '을은 갑에게 K-소프트웨어를 한국 지역의 엔터프라이즈 고객에 한하여 독점적으로 공급한다. 단, 소비자용 일반 판매, 중국/동남아 지역, 클라우드 서비스 형태로의 제공은 제외한다. 독점 기간은 2026년 12월 31일까지이며, 연 1회 범위를 재검토한다.'
        },
        '지식재산권 충돌': {
            'before': '을이 개발한 모든 소프트웨어의 저작권은 을이 소유한다.',
            'after': '을이 개발한 소프트웨어 중 갑의 사양서에 따라 맞춤형으로 개발된 부분의 저작권은 갑이 소유하며, 을의 기존 라이브러리 및 공통 모듈은 을이 소유한다. 갑은 맞춤형 부분에 대해 을이 개발한 다른 프로젝트에서도 활용할 수 있는 라이선스를 을에게 부여한다.'
        }
    }

    return examples.get(conflict_type, {'before': '(기존 조항)', 'after': '(수정 권장 조항)'})


def _requires_consent(conflict_type: str) -> bool:
    """상대방 동의 필요 여부"""
    consent_required_types = [
        '독점 공급 충돌',
        '지식재산권 충돌',
        '비밀유지 의무 충돌'
    ]
    return conflict_type in consent_required_types


def _calculate_priority(severity: str) -> str:
    """해결 우선순위 결정"""
    priority_map = {
        'error': 'critical - 즉시 해결 필요',
        'warning': 'high - 1주일 이내 해결',
        'info': 'medium - 1개월 이내 협의'
    }
    return priority_map.get(severity, 'medium')


def _get_remaining_risks(conflict_type: str) -> List[str]:
    """해결 후에도 남을 수 있는 위험"""
    risks = {
        '독점 공급 충돌': [
            '기존 거래처의 불만족으로 인한 계약 종료 위험',
            '신규 거래처와 기존 거래처 간 무한 경쟁으로 인한 가격 하락',
            '범위 조정 과정에서의 추가 분쟁 가능성'
        ],
        '지식재산권 충돌': [
            '파생 IP에 대한 재분쟁 가능성',
            '라이선스 비용 분쟁',
            '국제 IP 법규에 따른 차이'
        ]
    }

    return risks.get(conflict_type, ['추가 협의 필요 가능성'])


def _generate_gpt_resolution_methods(conflict_type: str, conflict: Dict,
                                    contracts: Dict) -> Optional[List[str]]:
    """GPT를 활용한 해결책 생성"""
    try:
        gpt_client = get_openai_client()

        # 계약서 정보 수집
        contract_a_id = conflict.get('contract_a_id')
        contract_b_id = conflict.get('contract_b_id')
        contract_a = contracts.get(contract_a_id, {})
        contract_b = contracts.get(contract_b_id, {})

        prompt = f"""다음 계약 충돌에 대해 구체적이고 실행 가능한 해결책 5-7개를 제시해주세요.

충돌 유형: {conflict_type}
충돌 심각도: {conflict.get('severity', 'unknown')}
충돌 설명: {conflict.get('description', '')}

계약서 A ({contract_a_id}):
- 당사자: {contract_a.get('party_name', 'Unknown')}
- 계약 목적: {contract_a.get('contract_purpose', '')}

계약서 B ({contract_b_id}):
- 당사자: {contract_b.get('party_name', 'Unknown')}
- 계약 목적: {contract_b.get('contract_purpose', '')}

다음 형식으로 JSON 배열로 응답하세요:
{{
  "solutions": [
    "첫 번째 해결책",
    "두 번째 해결책",
    ...
  ]
}}

각 해결책은:
1. 구체적이고 실행 가능해야 함
2. 법률적 근거가 있어야 함
3. 양쪽 당사자가 수용 가능해야 함"""

        response = gpt_client.invoke_with_json_response(
            prompt=prompt,
            temperature=0.3,
            max_tokens=1500
        )

        if not response['success']:
            logger.warning(f"GPT 해결책 생성 실패: {response['error']}")
            return None

        # JSON 파싱
        try:
            data = json.loads(response['content'])
            solutions = data.get('solutions', [])
            return solutions if solutions else None
        except json.JSONDecodeError:
            logger.error(f"GPT 응답 JSON 파싱 실패: {response['content'][:200]}")
            return None

    except Exception as e:
        logger.error(f"GPT 해결책 생성 중 오류: {e}")
        return None


def generate_legal_resolution_with_gpt(conflict: Dict, contracts: Dict) -> Dict:
    """GPT와 AWS KB를 활용한 법적 해결책 생성 (다중 계약서 지원)"""
    try:
        gpt_client = get_openai_client()
        kb_client = AWSKnowledgeBase()

        conflict_type = conflict.get('type', '')
        contract_ids = conflict.get('contract_ids', [])  # 최대 3개

        # 계약서 정보 수집
        contract_data = {}
        for contract_id in contract_ids[:3]:  # 최대 3개
            if contract_id in contracts:
                contract_data[contract_id] = contracts[contract_id]

        # AWS KB에서 관련 법률 검색
        try:
            kb_results = kb_client.retrieve_documents(query=conflict_type, limit=5)
        except:
            kb_results = []

        related_laws = [
            {
                'law_name': r.get('source', 'Unknown Law'),
                'content': r.get('content', '')[:500],
                'score': r.get('score', 0)
            }
            for r in kb_results
        ]

        # 법률 정보
        law_details = []
        for law in related_laws[:2]:
            law_details.append({
                'name': law['law_name'],
                'content_snippet': law['content'],
                'score': law['score']
            })

        # GPT로 종합 해결책 생성
        contracts_summary = ""
        for contract_id, contract_info in contract_data.items():
            contracts_summary += f"\n- {contract_id}: {contract_info.get('contract_purpose', '')}"

        prompt = f"""다음은 {len(contract_data)}개 계약서 간의 법적 충돌 분석입니다.

충돌 유형: {conflict_type}
충돌 계약서: {contracts_summary}

관련 법규:
{json.dumps(law_details, indent=2, ensure_ascii=False)}

다음 형식의 JSON으로 종합 해결책을 제시하세요:
{{
  "conflict_summary": "충돌의 핵심 내용",
  "legal_basis": ["관련 법률 조항 및 근거 1", "근거 2", ...],
  "negotiation_steps": ["첫 번째 협의 단계", "두 번째 단계", ...],
  "contract_amendment_examples": [
    {{
      "clause_before": "기존 조항 예시",
      "clause_after": "수정 권장 조항",
      "reason": "수정 이유"
    }}
  ],
  "risk_assessment": {{
    "legal_risks": ["법적 위험 1", ...],
    "business_risks": ["사업 위험 1", ...],
    "mitigation_strategies": ["위험 완화 방안 1", ...]
  }},
  "recommendation": "최종 권고안",
  "legal_review_required": true,
  "estimated_resolution_time": "예상 소요 기간"
}}"""

        response = gpt_client.invoke_with_json_response(
            prompt=prompt,
            temperature=0.3,
            max_tokens=3000
        )

        if not response['success']:
            logger.error(f"GPT 법적 해결책 생성 실패: {response['error']}")
            return {}

        # JSON 파싱
        try:
            solution = json.loads(response['content'])
            solution['conflict_id'] = conflict.get('conflict_id')
            solution['type'] = conflict_type
            solution['related_laws'] = law_details
            solution['analysis_confidence'] = 0.85
            solution['legal_review_needed'] = True
            return solution
        except json.JSONDecodeError:
            logger.error(f"해결책 JSON 파싱 실패: {response['content'][:200]}")
            return {}

    except Exception as e:
        logger.error(f"법적 해결책 생성 중 오류: {e}")
        return {}
