"""충돌 유형 공통 스키마 및 매핑"""

# 공식 충돌 유형 목록 (한글)
CONFLICT_TYPE_NAMES = {
    'ip_ownership': '지식재산권 귀속 충돌',
    'exclusivity': '독점 공급 충돌',
    'confidentiality': '비밀유지 의무 충돌',
    'third_party': '제3자 제공 제한 충돌',
    'rights_obligation': '권리 및 의무 충돌',
    'delivery_schedule': '납품 일정 충돌',
    'maintenance': '유지보수 조건 충돌',
    'payment': '계약금액 및 지급 조건 충돌',
    'termination': '계약 해지 조건 충돌',
    'legal_risk': '법률 위반 가능성',
    'period_overlap_info': '계약기간 중복 정보',  # 충돌 아님, 참고정보
}

# 역매핑: 한글 → 키
CONFLICT_TYPE_KEYS = {v: k for k, v in CONFLICT_TYPE_NAMES.items()}

# 한글 문자열 → 공식 유형 매핑 (알고리즘에서 반환하는 문자열)
CONFLICT_TYPE_MAPPING = {
    '지식재산권 소유권 충돌': 'ip_ownership',
    '지식재산권 귀속 충돌': 'ip_ownership',
    '독점계약 충돌 가능성': 'exclusivity',
    '독점 공급 충돌': 'exclusivity',
    '비밀유지 의무 충돌 가능성': 'confidentiality',
    '비밀유지 의무 충돌': 'confidentiality',
    '제3자 제공 제한 충돌': 'third_party',
    '권리 및 의무 충돌': 'rights_obligation',
    '권리의무 충돌': 'rights_obligation',
    '납품 일정 근접': 'delivery_schedule',
    '납품 일정 충돌': 'delivery_schedule',
    '유지보수 조건 충돌': 'maintenance',
    '계약금액 및 지급 조건 충돌': 'payment',
    '계약 해지 조건 충돌': 'termination',
    '계약 날짜 오류': 'legal_risk',
    '경업 제한 충돌 가능성': 'exclusivity',
    '계약기간 중복': 'period_overlap_info',
    '법률 위반 가능성': 'legal_risk',
}

# 심각도 매핑
SEVERITY_WEIGHTS = {
    'error': 3,      # 치명적
    'warning': 2,    # 경고
    'info': 1,       # 정보
}

# 계산 불가능한 충돌 여부 (참고정보만)
INFO_ONLY_TYPES = {'period_overlap_info'}


def normalize_conflict_type(raw_type: str) -> tuple[str, str]:
    """
    알고리즘에서 반환한 conflict type을 공식 유형으로 정규화

    Returns:
        (공식_키, 한글_이름)
    """
    if not raw_type:
        return 'unknown', '분류 실패'

    # 직접 매핑 확인
    if raw_type in CONFLICT_TYPE_MAPPING:
        key = CONFLICT_TYPE_MAPPING[raw_type]
        return key, CONFLICT_TYPE_NAMES.get(key, raw_type)

    # 공식 키인 경우
    if raw_type in CONFLICT_TYPE_NAMES:
        return raw_type, CONFLICT_TYPE_NAMES[raw_type]

    # 한글 이름인 경우
    if raw_type in CONFLICT_TYPE_KEYS:
        key = CONFLICT_TYPE_KEYS[raw_type]
        return key, raw_type

    # 분류 실패
    return 'unknown', f'분류 실패: {raw_type}'


def is_info_only_conflict(conflict_type_key: str) -> bool:
    """참고 정보 전용 충돌 여부 (충돌 건수에 포함하지 않음)"""
    return conflict_type_key in INFO_ONLY_TYPES


def get_conflict_severity_level(severity: str) -> int:
    """심각도를 숫자로 변환 (높을수록 심각)"""
    return SEVERITY_WEIGHTS.get(severity, 0)


def filter_real_conflicts(conflicts: list) -> list:
    """
    참고 정보 충돌을 제외한 실제 충돌만 필터링

    계약기간 중복 등은 충돌 건수 집계에서 제외
    """
    real_conflicts = []
    for conflict in conflicts:
        conflict_type = conflict.get('type') or conflict.get('conflict_type', '')
        type_key, _ = normalize_conflict_type(conflict_type)

        if not is_info_only_conflict(type_key):
            real_conflicts.append(conflict)

    return real_conflicts


def get_all_conflict_types() -> list[tuple[str, str]]:
    """공식 충돌 유형 목록 반환"""
    return list(CONFLICT_TYPE_NAMES.items())
