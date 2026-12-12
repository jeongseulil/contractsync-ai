"""충돌 해결책 자동 생성 엔진"""
from typing import Dict, List
from datetime import datetime
from conflict_types import normalize_conflict_type

def generate_conflict_resolution(conflict: Dict, contracts: Dict) -> Dict:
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

    # 기본 구조
    resolution = {
        'conflict_id': conflict.get('conflict_id'),
        'type': conflict_type,
        'resolution_title': _get_resolution_title(conflict_type),
        'involved_parties': _get_involved_parties(conflict, contracts),
        'root_cause': _get_root_cause(conflict_type, conflict),
        'legal_risk': _get_legal_risk(conflict_type, conflict),
        'business_risk': _get_business_risk(conflict_type, conflict),
        'resolution_methods': _get_resolution_methods(conflict_type, conflict),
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
