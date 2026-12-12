"""데이터 스키마 정의 및 정규화"""
from typing import Dict, List, Any, Optional, Union
import json

# 충돌 유형 공통 스키마
CONFLICT_TYPES = {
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
    'period_overlap': '계약기간 중복 정보'
}

# 분석 결과의 통일된 스키마
ContractAnalysisSchema = {
    'contract_id': str,
    'parties': dict,
    'transaction_target': dict,
    'amount': dict,
    'payment_condition': dict,
    'payment_direction': dict,
    'dates': dict,
    'rights': dict,
    'obligations': dict,
    'ip_rights': dict,
    'exclusivity_terms': dict,
    'confidentiality': dict,
    'termination_terms': dict,
    'kb_references': list,
    'kb_error': Optional[str]
}

def normalize_dict_field(value: Any, default: Optional[Dict] = None) -> Dict:
    """Dict 필드 정규화

    dict, list, str, None 등 모든 형식을 Dict로 변환
    """
    if value is None:
        return default or {}

    if isinstance(value, dict):
        return value

    if isinstance(value, list):
        return {'list': value}

    if isinstance(value, str):
        return {'text': value}

    return default or {}

def normalize_list_field(value: Any, default: Optional[List] = None) -> List:
    """List 필드 정규화"""
    if value is None:
        return default or []

    if isinstance(value, list):
        return value

    if isinstance(value, dict):
        return value.get('list', [])

    if isinstance(value, str):
        return [value]

    return default or []

def normalize_rights(value: Any) -> Dict:
    """권리 정보 정규화

    Returns:
        {
            'list': List[str],  # 권리 목록
            'ip_rights': str,   # IP 소유권
            'exclusivity': bool,  # 독점권
            'confirmed': bool
        }
    """
    result = {
        'list': [],
        'ip_rights': 'N/A',
        'exclusivity': False,
        'confirmed': False
    }

    if isinstance(value, list):
        result['list'] = value
        result['confirmed'] = len(value) > 0 and 'N/A' not in value
    elif isinstance(value, dict):
        result['list'] = normalize_list_field(value.get('list', value.get('rights', [])))
        result['ip_rights'] = str(value.get('ip_rights', 'N/A'))
        result['exclusivity'] = bool(value.get('exclusivity', False))
        result['confirmed'] = value.get('confirmed', False)
    elif isinstance(value, str):
        result['list'] = [value] if value and value != 'N/A' else []
        result['confirmed'] = bool(result['list'])

    return result

def normalize_obligations(value: Any) -> Dict:
    """의무 정보 정규화

    Returns:
        {
            'list': List[str],  # 의무 목록
            'confidentiality': bool,  # 비밀유지
            'non_compete': bool,  # 경업금지
            'confirmed': bool
        }
    """
    result = {
        'list': [],
        'confidentiality': False,
        'non_compete': False,
        'confirmed': False
    }

    if isinstance(value, list):
        result['list'] = value
        result['confidentiality'] = any('비밀' in str(x) for x in value)
        result['non_compete'] = any('경업' in str(x) for x in value)
        result['confirmed'] = len(value) > 0 and 'N/A' not in value
    elif isinstance(value, dict):
        result['list'] = normalize_list_field(value.get('list', value.get('obligations', [])))
        result['confidentiality'] = bool(value.get('confidentiality', False))
        result['non_compete'] = bool(value.get('non_compete', False))
        result['confirmed'] = value.get('confirmed', False)
    elif isinstance(value, str):
        result['list'] = [value] if value and value != 'N/A' else []
        result['confidentiality'] = '비밀' in value.lower()
        result['non_compete'] = '경업' in value.lower()
        result['confirmed'] = bool(result['list'])

    return result

def normalize_amount(value: Any) -> Dict:
    """금액 정보 정규화

    Returns:
        {
            'value': int|None,
            'currency': str,
            'confirmed': bool
        }
    """
    result = {
        'value': None,
        'currency': '미확인',
        'confirmed': False
    }

    if isinstance(value, dict):
        result['value'] = value.get('value')
        result['currency'] = value.get('currency', '미확인')
        result['confirmed'] = value.get('confirmed', False)
    elif isinstance(value, (int, float)):
        result['value'] = int(value) if value > 0 else None
        result['currency'] = 'KRW' if value > 0 else '미확인'
        result['confirmed'] = value > 0

    return result

def normalize_analysis_result(result: Dict) -> Dict:
    """분석 결과 전체 정규화"""
    normalized = {
        'contract_id': result.get('contract_id', 'N/A'),
        'parties': normalize_dict_field(result.get('parties', {})),
        'transaction_target': normalize_dict_field(result.get('transaction_target', {})),
        'amount': normalize_amount(result.get('amount', {})),
        'payment_condition': normalize_dict_field(result.get('payment_condition', {})),
        'payment_direction': normalize_dict_field(result.get('payment_direction', {})),
        'dates': normalize_dict_field(result.get('dates', {})),
        'rights': normalize_rights(result.get('rights', [])),
        'obligations': normalize_obligations(result.get('obligations', [])),
        'ip_rights': normalize_dict_field(result.get('ip_rights', {})),
        'exclusivity_terms': normalize_dict_field(result.get('exclusivity_terms', {})),
        'confidentiality': normalize_dict_field(result.get('confidentiality', {})),
        'termination_terms': normalize_dict_field(result.get('termination_terms', {})),
        'kb_references': normalize_list_field(result.get('kb_references', [])),
        'kb_error': result.get('kb_error')
    }

    return normalized
