from datetime import datetime
from typing import Dict, List, Tuple, Optional
import uuid
import json
from pathlib import Path
import sys

# schemas 모듈 import 처리
try:
    from schemas import normalize_analysis_result, normalize_rights, normalize_obligations, normalize_amount
except ImportError:
    # 테스트 환경에서의 import
    sys.path.insert(0, str(Path(__file__).parent))
    from schemas import normalize_analysis_result, normalize_rights, normalize_obligations, normalize_amount

import logging

logger = logging.getLogger(__name__)

# AWS Knowledge Base 싱글톤
_kb_instance = None

def get_kb_instance():
    """AWS Knowledge Base 싱글톤 반환"""
    global _kb_instance
    if _kb_instance is None:
        try:
            from aws_integration import AWSKnowledgeBase
            _kb_instance = AWSKnowledgeBase()
        except Exception as e:
            logger.warning(f"AWS Knowledge Base 초기화 실패: {e}")
    return _kb_instance

def search_kb_for_conflict(conflict_type: str, keyword: str = None) -> Dict:
    """충돌 관련 법률 검색"""
    kb = get_kb_instance()
    if not kb:
        return {'kb_references': [], 'kb_error': 'Knowledge Base 초기화 실패'}

    search_query = keyword or conflict_type
    result = {'kb_references': [], 'kb_error': None}

    try:
        kb_result = kb.retrieve_knowledge_base(search_query, top_k=3)
        if kb_result.get('success') and kb_result.get('results'):
            result['kb_references'] = kb_result['results']
        elif not kb_result.get('success'):
            result['kb_error'] = kb_result.get('error', '검색 실패')
    except Exception as e:
        result['kb_error'] = str(e)

    return result

def search_kb_for_risk(risk_factor: str) -> Dict:
    """위험 요소 관련 법률 검색"""
    kb = get_kb_instance()
    if not kb:
        return {'kb_references': [], 'kb_error': 'Knowledge Base 초기화 실패'}

    result = {'kb_references': [], 'kb_error': None}

    try:
        kb_result = kb.retrieve_knowledge_base(risk_factor, top_k=2)
        if kb_result.get('success') and kb_result.get('results'):
            result['kb_references'] = kb_result['results']
        elif not kb_result.get('success'):
            result['kb_error'] = kb_result.get('error', '검색 실패')
    except Exception as e:
        result['kb_error'] = str(e)

    return result

def parse_date(date_str: str) -> datetime:
    """날짜 문자열을 datetime으로 변환"""
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except:
        return None

def days_between(d1: datetime, d2: datetime) -> int:
    """두 날짜 사이의 일수"""
    if not d1 or not d2:
        return 0
    return abs((d2 - d1).days)

def safe_get_raw_data(contract: Dict) -> Dict:
    """raw_data를 안전하게 추출하고 dict로 정규화

    raw_data가 dict, JSON 문자열, 일반 문자열, None인 경우를 모두 처리
    """
    raw_data = contract.get('raw_data', {})

    # None 처리
    if raw_data is None:
        return {}

    # 이미 dict인 경우
    if isinstance(raw_data, dict):
        return raw_data

    # 문자열인 경우
    if isinstance(raw_data, str):
        # 빈 문자열
        if not raw_data:
            return {}

        # JSON 문자열인지 확인
        try:
            parsed = json.loads(raw_data)
            if isinstance(parsed, dict):
                return parsed
        except (json.JSONDecodeError, ValueError):
            pass

        # 일반 문자열인 경우 content 필드로 감싸기
        return {'content': raw_data}

    # 그 외의 경우
    return {}

def safe_get_content(contract: Dict) -> str:
    """계약서의 content 필드를 안전하게 추출"""
    raw_data = safe_get_raw_data(contract)
    content = raw_data.get('content', '')

    if isinstance(content, str):
        return content

    # content가 string이 아닌 경우 문자열로 변환
    return str(content) if content else ''

class ContractTransactionAnalyzer:
    """거래 관계 분석 엔진"""

    def __init__(self):
        self.transaction_info = {}

    def analyze_transaction(self, contract: Dict) -> Dict:
        """계약서에서 거래 관계 정보 추출"""
        analysis = {
            'contract_id': contract.get('contract_id'),
            'parties': self._extract_parties(contract),
            'transaction_target': self._extract_transaction_target(contract),
            'amount': self._extract_amount(contract),
            'payment_condition': self._extract_payment_condition(contract),
            'payment_direction': self._extract_payment_direction(contract),
            'dates': self._extract_dates(contract),
            'rights': self._extract_rights(contract),
            'obligations': self._extract_obligations(contract),
            'ip_rights': self._extract_ip_rights(contract),
            'exclusivity_terms': self._extract_exclusivity_terms(contract),
            'confidentiality': self._extract_confidentiality(contract),
            'termination_terms': self._extract_termination_terms(contract),
            'kb_references': []  # AWS KB 검색 결과
        }

        # 계약 유형별 KB 검색
        contract_type = contract.get('contract_type', '')
        if contract_type:
            kb_search = search_kb_for_conflict(f"계약 {contract_type}")
            if kb_search.get('kb_references'):
                analysis['kb_references'] = kb_search['kb_references']
            if kb_search.get('kb_error'):
                analysis['kb_error'] = kb_search['kb_error']

        return normalize_analysis_result(analysis)

    def _extract_parties(self, contract: Dict) -> Dict:
        """계약 당사자 추출"""
        return {
            'primary_party': contract.get('party_name', 'N/A'),
            'primary_role': contract.get('party_role', 'N/A'),
            'contract_type': contract.get('contract_type', 'N/A'),
            'raw_text_evidence': 'party_name' in str(contract)
        }

    def _extract_transaction_target(self, contract: Dict) -> Dict:
        """거래 대상 및 목적 추출"""
        content = safe_get_content(contract)

        return {
            'purpose': self._find_purpose_in_content(content),
            'target_description': content[:200] if content else 'N/A',
            'confirmed': bool(content)
        }

    def _extract_amount(self, contract: Dict) -> Dict:
        """계약금액 추출"""
        amount = contract.get('amount')
        # None, 0, 음수는 모두 미확인
        is_valid = isinstance(amount, (int, float)) and amount > 0
        return {
            'value': amount,
            'currency': 'KRW' if is_valid else '미확인',
            'confirmed': is_valid
        }

    def _extract_payment_condition(self, contract: Dict) -> Dict:
        """지급 조건 추출"""
        content = safe_get_content(contract)
        payment_info = {
            'terms': self._find_payment_terms_in_content(content),
            'timing': self._find_payment_timing_in_content(content),
            'confirmed': bool(content)
        }
        return payment_info

    def _extract_payment_direction(self, contract: Dict) -> Dict:
        """지급 방향 추출"""
        payer = contract.get('party_role', '')
        return {
            'from': payer,
            'to': 'Other Party',
            'confirmed': bool(payer)
        }

    def _extract_dates(self, contract: Dict) -> Dict:
        """계약 관련 날짜 추출"""
        return {
            'start_date': contract.get('start_date', 'N/A'),
            'end_date': contract.get('end_date', 'N/A'),
            'delivery_date': 'N/A',  # 계약서에서 추출 필요
            'payment_date': 'N/A',   # 계약서에서 추출 필요
            'confirmed_start': bool(contract.get('start_date')),
            'confirmed_end': bool(contract.get('end_date'))
        }

    def _extract_rights(self, contract: Dict) -> Dict:
        """권리 추출"""
        rights_list = []
        content = safe_get_content(contract).lower()

        if '권리' in content or '사용권' in content:
            rights_list.append('사용권')
        if '양도' in content or '이전' in content:
            rights_list.append('양도권')
        if '라이센싱' in content or '라이선스' in content:
            rights_list.append('라이센싱권')

        return normalize_rights({
            'list': rights_list if rights_list else [],
            'ip_rights': contract.get('ip_ownership', 'N/A'),
            'exclusivity': contract.get('exclusivity_clause', False),
            'confirmed': len(rights_list) > 0
        })

    def _extract_obligations(self, contract: Dict) -> Dict:
        """의무 추출"""
        obligations_list = []
        content = safe_get_content(contract).lower()

        if '의무' in content:
            obligations_list.append('계약상 의무')
        if '책임' in content:
            obligations_list.append('책임')
        if '성능' in content or '이행' in content:
            obligations_list.append('성능 이행')

        return normalize_obligations({
            'list': obligations_list if obligations_list else [],
            'confidentiality': contract.get('security_required', False),
            'non_compete': contract.get('non_compete_clause', False),
            'confirmed': len(obligations_list) > 0
        })

    def _extract_ip_rights(self, contract: Dict) -> Dict:
        """저작권, 소유권 추출"""
        ip_ownership = contract.get('ip_ownership', 'N/A')
        content = safe_get_content(contract).lower()

        return {
            'copyright_owner': ip_ownership,
            'ownership_type': '지식재산권' if ip_ownership != 'N/A' else '미확인',
            'usage_rights': 'Yes' if '사용' in content else '미확인',
            'confirmed': ip_ownership != 'N/A'
        }

    def _extract_exclusivity_terms(self, contract: Dict) -> Dict:
        """독점권 및 경업금지 추출"""
        content = safe_get_content(contract).lower()

        return {
            'exclusivity': contract.get('exclusivity_clause', False),
            'non_compete': contract.get('non_compete_clause', False),
            'exclusivity_scope': '계약 기간 중' if contract.get('exclusivity_clause') else 'N/A',
            'non_compete_scope': '동일 사업 분야' if contract.get('non_compete_clause') else 'N/A',
            'confirmed': bool(contract.get('exclusivity_clause') or contract.get('non_compete_clause'))
        }

    def _extract_confidentiality(self, contract: Dict) -> Dict:
        """비밀유지 및 기술자료 조건 추출"""
        security_required = contract.get('security_required', False)

        return {
            'confidentiality_required': security_required,
            'retention_period': '2년' if security_required else 'N/A',
            'tech_data_provision': 'Yes' if security_required else '미확인',
            'confirmed': security_required
        }

    def _extract_termination_terms(self, contract: Dict) -> Dict:
        """계약 해지, 위약금, 손해배상 추출"""
        content = safe_get_content(contract).lower()

        return {
            'termination_allowed': '해지' in content or '중단' in content,
            'termination_condition': '상호 합의' if '합의' in content else '미확인',
            'penalty_clause': '위약금' in content or '손해배상' in content,
            'penalty_amount': 'contract_value' if '위약금' in content else 'N/A',
            'confirmed': '해지' in content
        }

    def _find_purpose_in_content(self, content: str) -> str:
        """콘텐츠에서 거래 목적 찾기"""
        if '개발' in content:
            return '소프트웨어 개발'
        elif '용역' in content:
            return '용역'
        elif '근로' in content or '고용' in content:
            return '근로'
        elif '컨설팅' in content:
            return '컨설팅'
        return '미확인'

    def _find_payment_terms_in_content(self, content: str) -> str:
        """콘텐츠에서 지급 조건 찾기"""
        if '월급' in content:
            return '월급'
        elif '선금' in content:
            return '선금'
        elif '지급' in content:
            return '계약금액'
        return '미확인'

    def _find_payment_timing_in_content(self, content: str) -> str:
        """콘텐츠에서 지급 시기 찾기"""
        if '월' in content and '지급' in content:
            return '월별 지급'
        elif '완료' in content and '지급' in content:
            return '완료 후 지급'
        return '미확인'

class ConflictDetector:
    """충돌 탐지 엔진 (규칙 2: 근로시간 삭제)"""

    def __init__(self):
        self.conflicts = []

    def detect_all_conflicts(self, contract_a: Dict, contract_b: Dict) -> List[Dict]:
        """두 계약서 간의 충돌 탐지 (규칙 1,3,4-10 - 규칙 2 근로시간 삭제)"""
        self.conflicts = []

        self._check_period_overlap(contract_a, contract_b)
        # 규칙 2 삭제: _check_working_hours_total
        self._check_delivery_overlap(contract_a, contract_b)
        self._check_date_validity(contract_a, contract_b)
        self._check_exclusivity_conflict(contract_a, contract_b)
        self._check_non_compete_conflict(contract_a, contract_b)
        self._check_ip_double_transfer(contract_a, contract_b)
        self._check_confidentiality_disclosure_conflict(contract_a, contract_b)
        self._check_maintenance_conflict(contract_a, contract_b)
        self._check_rights_obligations_contradiction(contract_a, contract_b)

        return self.conflicts

    def _add_conflict(self, rule_num: int, conflict_type: str, severity: str,
                     description: str, detail: Dict = None):
        """충돌 추가"""
        conflict_id = f"CONFLICT_{uuid.uuid4().hex[:8].upper()}"

        # AWS KB 검색
        kb_search = search_kb_for_conflict(conflict_type)

        conflict_obj = {
            'conflict_id': conflict_id,
            'rule': rule_num,
            'type': conflict_type,
            'severity': severity,
            'description': description,
            'detail': detail or {},
            'kb_references': kb_search.get('kb_references', [])
        }

        if kb_search.get('kb_error'):
            conflict_obj['kb_error'] = kb_search['kb_error']

        self.conflicts.append(conflict_obj)

    def _check_period_overlap(self, contract_a: Dict, contract_b: Dict):
        """규칙 1: 계약기간 중복 검사 (위험 후보, 법적 충돌 아님)"""
        start_a = parse_date(contract_a.get('start_date'))
        end_a = parse_date(contract_a.get('end_date'))
        start_b = parse_date(contract_b.get('start_date'))
        end_b = parse_date(contract_b.get('end_date'))

        if not all([start_a, end_a, start_b, end_b]):
            return

        if start_a <= end_b and start_b <= end_a:
            overlap_start = max(start_a, start_b)
            overlap_end = min(end_a, end_b)
            days = days_between(overlap_start, overlap_end)

            self._add_conflict(
                1,
                "period_overlap_info",
                "info",
                f"두 계약의 기간이 {days}일 동안 겹칩니다. (법적 충돌 여부는 추가 검증 필요)",
                {
                    'overlap_start': overlap_start.strftime("%Y-%m-%d"),
                    'overlap_end': overlap_end.strftime("%Y-%m-%d"),
                    'days': days
                }
            )

    def _check_delivery_overlap(self, contract_a: Dict, contract_b: Dict):
        """규칙 3: 납품 일정 근접 검사"""
        end_a = parse_date(contract_a.get('end_date'))
        end_b = parse_date(contract_b.get('end_date'))

        if not (end_a and end_b):
            return

        days_diff = days_between(end_a, end_b)
        if days_diff <= 7:
            self._add_conflict(
                3,
                "delivery_schedule",
                "info",
                f"두 계약의 종료일이 {days_diff}일 차이로 가깝습니다. (일정 조율 권장)",
                {
                    'end_a': end_a.strftime("%Y-%m-%d"),
                    'end_b': end_b.strftime("%Y-%m-%d"),
                    'days_diff': days_diff
                }
            )

    def _check_date_validity(self, contract_a: Dict, contract_b: Dict):
        """규칙 4: 계약 시작일 및 종료일 오류"""
        for idx, contract in enumerate([contract_a, contract_b], 1):
            start = parse_date(contract.get('start_date'))
            end = parse_date(contract.get('end_date'))

            if start and end and start > end:
                self._add_conflict(
                    4,
                    "legal_risk",
                    "error",
                    f"계약서 {idx}: 시작일({start.strftime('%Y-%m-%d')})이 종료일({end.strftime('%Y-%m-%d')})보다 뒤에 있습니다.",
                    {
                        'contract_index': idx,
                        'start_date': start.strftime("%Y-%m-%d"),
                        'end_date': end.strftime("%Y-%m-%d")
                    }
                )

    def _check_exclusivity_conflict(self, contract_a: Dict, contract_b: Dict):
        """규칙 5: 독점계약 충돌 가능성"""
        exclusivity_a = contract_a.get('exclusivity_clause', False)
        exclusivity_b = contract_b.get('exclusivity_clause', False)

        if exclusivity_a or exclusivity_b:
            start_a = parse_date(contract_a.get('start_date'))
            end_a = parse_date(contract_a.get('end_date'))
            start_b = parse_date(contract_b.get('start_date'))
            end_b = parse_date(contract_b.get('end_date'))

            if all([start_a, end_a, start_b, end_b]):
                if start_a <= end_b and start_b <= end_a:
                    self._add_conflict(
                        5,
                        "exclusivity",
                        "warning",
                        f"독점 조항이 있는 계약이 중복됩니다. 상세 조항 검토 필요.",
                        {
                            'exclusivity_a': exclusivity_a,
                            'exclusivity_b': exclusivity_b,
                            'overlap_period': f"{max(start_a, start_b).strftime('%Y-%m-%d')} ~ {min(end_a, end_b).strftime('%Y-%m-%d')}"
                        }
                    )

    def _check_non_compete_conflict(self, contract_a: Dict, contract_b: Dict):
        """규칙 6: 경업 제한 충돌 가능성"""
        non_compete_a = contract_a.get('non_compete_clause', False)
        non_compete_b = contract_b.get('non_compete_clause', False)

        if non_compete_a or non_compete_b:
            party_a = contract_a.get('party_name', '')
            party_b = contract_b.get('party_name', '')

            start_a = parse_date(contract_a.get('start_date'))
            end_a = parse_date(contract_a.get('end_date'))
            start_b = parse_date(contract_b.get('start_date'))
            end_b = parse_date(contract_b.get('end_date'))

            if all([start_a, end_a, start_b, end_b]):
                if start_a <= end_b and start_b <= end_a:
                    self._add_conflict(
                        6,
                        "exclusivity",
                        "warning",
                        f"경업 제한 조항이 있는 계약이 중복됩니다. 조항 검토 필요.",
                        {
                            'non_compete_a': non_compete_a,
                            'non_compete_b': non_compete_b,
                            'party_a': party_a,
                            'party_b': party_b,
                            'overlap_period': f"{max(start_a, start_b).strftime('%Y-%m-%d')} ~ {min(end_a, end_b).strftime('%Y-%m-%d')}"
                        }
                    )

    def _check_ip_double_transfer(self, contract_a: Dict, contract_b: Dict):
        """규칙 7: 동일 지식재산권 중복 양도"""
        ip_a = contract_a.get('ip_ownership')
        ip_b = contract_b.get('ip_ownership')

        if ip_a and ip_b and ip_a != ip_b:
            if contract_a.get('contract_type') == contract_b.get('contract_type'):
                self._add_conflict(
                    7,
                    "ip_ownership",
                    "warning",
                    f"두 계약에서 지식재산권 소유권이 다릅니다 (A: {ip_a}, B: {ip_b}). 소유권 명확화 필요.",
                    {
                        'ip_ownership_a': ip_a,
                        'ip_ownership_b': ip_b
                    }
                )

    def _check_confidentiality_disclosure_conflict(self, contract_a: Dict, contract_b: Dict):
        """규칙 8: 비밀유지 의무 충돌 가능성"""
        security_a = contract_a.get('security_required')
        security_b = contract_b.get('security_required')

        if security_a and security_b:
            self._add_conflict(
                8,
                "confidentiality",
                "info",
                "두 계약 모두 비밀유지 의무가 있어 정보 공유 시 조율이 필요합니다.",
                {
                    'security_a': security_a,
                    'security_b': security_b
                }
            )

    def _check_maintenance_conflict(self, contract_a: Dict, contract_b: Dict):
        """규칙 9: 무상 유지보수와 유상 유지보수 충돌"""
        raw_data_a = safe_get_raw_data(contract_a)
        raw_data_b = safe_get_raw_data(contract_b)

        # 금액 상세 정보 확인
        maintenance_a = raw_data_a.get('amount_details', {}).get('maintenance') if isinstance(raw_data_a, dict) else None
        maintenance_b = raw_data_b.get('amount_details', {}).get('maintenance') if isinstance(raw_data_b, dict) else None

        # 무상 유지보수 여부 확인
        content_a = safe_get_content(contract_a).lower()
        content_b = safe_get_content(contract_b).lower()

        is_free_a = ('무상' in content_a or '무료' in content_a) and 'maintenance' in str(raw_data_a).lower()
        is_free_b = ('무상' in content_b or '무료' in content_b) and 'maintenance' in str(raw_data_b).lower()

        # 한 계약은 무상, 다른 계약은 유상인 경우
        if (is_free_a and maintenance_b) or (is_free_b and maintenance_a):
            overlap_start = max(parse_date(contract_a.get('start_date')), parse_date(contract_b.get('start_date')))
            overlap_end = min(parse_date(contract_a.get('end_date')), parse_date(contract_b.get('end_date')))

            if overlap_start and overlap_end and overlap_start <= overlap_end:
                self._add_conflict(
                    9,
                    "maintenance",
                    "warning",
                    "한 계약의 무상 유지보수와 다른 계약의 유상 유지보수 조건이 충돌할 수 있습니다.",
                    {
                        'free_maintenance': is_free_a or is_free_b,
                        'paid_maintenance': maintenance_a or maintenance_b
                    }
                )

    def _check_rights_obligations_contradiction(self, contract_a: Dict, contract_b: Dict):
        """규칙 10: 권리와 의무의 상호 모순"""
        # 한 계약에서는 A가 권리, 다른 계약에서는 A가 의무인 경우
        party_a = contract_a.get('party_name', '')
        party_b = contract_b.get('party_name', '')

        if party_a == party_b:  # 같은 당사자인 경우만 검사
            raw_data_a = safe_get_raw_data(contract_a)
            raw_data_b = safe_get_raw_data(contract_b)
            content_a = safe_get_content(contract_a)
            content_b = safe_get_content(contract_b)

            # IP 소유권 모순
            ip_a = contract_a.get('ip_ownership')
            ip_b = contract_b.get('ip_ownership')

            if ip_a and ip_b and ip_a != ip_b and party_a == party_b:
                self._add_conflict(
                    10,
                    "ip_ownership",
                    "error",
                    f"동일 당사자 '{party_a}'가 한 계약에서는 '{ip_a}' 역할, 다른 계약에서는 '{ip_b}' 역할입니다.",
                    {
                        'party': party_a,
                        'role_a': ip_a,
                        'role_b': ip_b
                    }
                )

def calculate_conflict_summary(conflicts: List[Dict]) -> Dict:
    """충돌 요약 계산"""
    summary = {
        'total_conflicts': len(conflicts),
        'by_severity': {
            'error': 0,
            'warning': 0,
            'info': 0
        },
        'by_rule': {},
        'conflicts': conflicts
    }

    for conflict in conflicts:
        severity = conflict.get('severity', 'info')
        summary['by_severity'][severity] = summary['by_severity'].get(severity, 0) + 1

        rule = conflict.get('rule')
        if rule not in summary['by_rule']:
            summary['by_rule'][rule] = 0
        summary['by_rule'][rule] += 1

    return summary

def simulate_new_contract(contract_a: Dict, contract_b: Dict,
                         new_contract: Dict, existing_contracts: List[Dict] = None) -> Dict:
    """신규 계약 시뮬레이션"""
    detector = ConflictDetector()

    conflicts_with_a = detector.detect_all_conflicts(contract_a, new_contract)
    detector.conflicts = []
    conflicts_with_b = detector.detect_all_conflicts(contract_b, new_contract)

    result = {
        'conflicts_with_a': conflicts_with_a,
        'conflicts_with_b': conflicts_with_b,
        'total_conflicts': len(conflicts_with_a) + len(conflicts_with_b),
        'recommendation': ""
    }

    if result['total_conflicts'] == 0:
        result['recommendation'] = "✓ 신규 계약 체결 가능 (충돌 없음)"
    elif result['total_conflicts'] <= 2:
        result['recommendation'] = "⚠️ 주의 필요 (경미한 충돌)"
    else:
        result['recommendation'] = "❌ 협상 필요 (심각한 충돌)"

    return result

def extract_contract_clauses(contract: Dict) -> Dict:
    """계약 조항 추출"""
    clauses = {}

    # 기본 조항
    amount = contract.get('amount')
    amount_str = f"₩{amount:,}" if amount and isinstance(amount, (int, float)) else "미확인"

    clauses['기본_정보'] = {
        '계약자': contract.get('party_name', 'N/A'),
        '역할': contract.get('party_role', 'N/A'),
        '계약유형': contract.get('contract_type', 'N/A'),
        '금액': amount_str,
    }

    # 기간 조항
    clauses['기간'] = {
        '시작': contract.get('start_date', 'N/A'),
        '종료': contract.get('end_date', 'N/A'),
        '기간': f"{days_between(parse_date(contract.get('start_date')), parse_date(contract.get('end_date')))}일" if contract.get('start_date') and contract.get('end_date') else 'N/A',
    }

    # raw_data 안전 처리
    raw_data = safe_get_raw_data(contract)

    # 권리 조항
    rights_info = raw_data.get('ip_ownership', 'N/A')
    clauses['권리'] = {
        'IP소유권': rights_info,
        '독점권': '포함' if contract.get('exclusivity_clause') else '미포함',
    }

    # 의무 조항
    confidentiality = raw_data.get('confidentiality', False)
    clauses['의무'] = {
        '비밀유지': '의무' if confidentiality else '미명시',
        '경업금지': '포함' if contract.get('non_compete_clause') else '미포함',
    }

    # 기타 조항
    clauses['기타'] = {
        '보안요구': '필요' if contract.get('security_required') else '불필요',
        '휴가': f"{contract.get('vacation_days', 0)}일",
    }

    return clauses

def calculate_risk_score(contract: Dict, conflicts_count: int) -> Dict:
    """위험도 계산"""
    risk_score = 0
    factors = []

    # 계약 기간이 짧으면 위험
    if contract.get('start_date') and contract.get('end_date'):
        duration = days_between(parse_date(contract.get('start_date')),
                               parse_date(contract.get('end_date')))
        if duration < 30:
            risk_score += 20
            factors.append("단기 계약 (30일 미만)")
        elif duration > 365:
            risk_score += 10
            factors.append("장기 계약 (1년 초과)")

    # 금액이 크면 위험
    amount = contract.get('amount')
    if amount and isinstance(amount, (int, float)) and amount > 100000000:
        risk_score += 30
        factors.append(f"고액 계약 (₩{amount:,.0f})")
    elif amount and isinstance(amount, (int, float)) and amount > 50000000:
        risk_score += 15
        factors.append(f"중액 계약 (₩{amount:,.0f})")

    # 독점권이 있으면 위험
    if contract.get('exclusivity_clause'):
        risk_score += 20
        factors.append("독점권 조항")

    # 충돌이 있으면 위험
    risk_score += conflicts_count * 25
    if conflicts_count > 0:
        factors.append(f"충돌 {conflicts_count}건")

    # IP 권리 미명시면 위험
    raw_data = safe_get_raw_data(contract)
    if not raw_data.get('ip_ownership'):
        risk_score += 15
        factors.append("IP 권리 미명시")

    # 위험도 등급
    if risk_score >= 80:
        level = "🔴 높음"
    elif risk_score >= 50:
        level = "🟠 중간"
    else:
        level = "🟡 낮음"

    # 위험 요소별 KB 검색
    kb_references_all = []
    kb_error = None
    for factor in factors[:3]:  # 상위 3개 위험 요소만 검색
        kb_search = search_kb_for_risk(factor)
        if kb_search.get('kb_references'):
            kb_references_all.extend(kb_search['kb_references'])
        if kb_search.get('kb_error') and not kb_error:
            kb_error = kb_search['kb_error']

    result = {
        'score': min(100, risk_score),
        'level': level,
        'factors': factors,
        'kb_references': kb_references_all[:5]  # 상위 5개만
    }

    if kb_error:
        result['kb_error'] = kb_error

    return result

def suggest_contract_improvements(contract: Dict, conflicts: List) -> List:
    """계약 개선 제안"""
    suggestions = []

    # 기간 관련 제안
    if contract.get('start_date') and contract.get('end_date'):
        duration = days_between(parse_date(contract.get('start_date')),
                               parse_date(contract.get('end_date')))
        if duration < 30:
            suggestions.append("⚠️ 계약 기간이 너무 짧습니다. 최소 30일 이상의 기간을 권장합니다.")
        elif duration > 730:
            suggestions.append("⚠️ 계약 기간이 너무 깁니다. 연단위 갱신 조항 추가를 권장합니다.")

    # raw_data 안전 처리
    raw_data = safe_get_raw_data(contract)

    # IP 권리 제안
    if not raw_data.get('ip_ownership'):
        suggestions.append("💡 IP 소유권을 명확히 명시하세요. (발주자/수행사 중 선택)")

    # 독점권 제안
    if contract.get('exclusivity_clause'):
        suggestions.append("💡 독점권 기간을 명확히 정의하고 예외 조항을 포함하세요.")

    # 비밀유지 제안
    if not raw_data.get('confidentiality'):
        suggestions.append("💡 비밀유지 조항을 추가하여 정보 보호를 강화하세요.")

    # 충돌 관련 제안
    for conflict in conflicts:
        if conflict.get('conflict_type') == '기간_중복':
            suggestions.append(f"⚠️ 계약 기간이 중복됩니다. 계약자와 협상이 필요합니다.")
        elif conflict.get('conflict_type') == 'IP_이중_양도':
            suggestions.append(f"⚠️ IP 권리가 중복 양도되었습니다. 계약 조항을 수정하세요.")
        elif conflict.get('conflict_type') == '경업금지_위반':
            suggestions.append(f"⚠️ 경업금지 조항이 충돌합니다. 명확한 경업 범위를 정의하세요.")

    return suggestions if suggestions else ["✓ 추가 개선이 필요 없습니다."]

# ============ 자동 재검증 시스템 ============

def identify_affected_contracts(law_revision: Dict, all_contracts: List[Dict]) -> List[str]:
    """법률 개정과 관련된 계약서 식별"""
    affected_contract_ids = []

    law_id = law_revision.get('law_id', '')
    law_name = law_revision.get('law_name', '')

    # 법률별 관련 계약 조항 매핑
    law_keyword_map = {
        '민법': ['계약', '권리', '의무', '책임'],
        '근로기준법': ['고용', '근로자', '휴가', '업무시간'],
        '저작권법': ['저작권', 'IP', '이용권', '저작재산권'],
        '약관규제법': ['약관', '불공정', '부당'],
        '부정경쟁법': ['영업비밀', '경업금지', '독점']
    }

    keywords = law_keyword_map.get(law_name, [])

    for contract in all_contracts:
        contract_id = contract.get('contract_id', '')
        raw_data = safe_get_raw_data(contract)

        # 계약서 내용에서 관련 키워드 검색
        # raw_data와 contract를 함께 검색
        content = safe_get_content(contract).lower()
        contract_text = str(contract).lower()

        for keyword in keywords:
            if keyword.lower() in contract_text or keyword.lower() in content:
                if contract_id not in affected_contract_ids:
                    affected_contract_ids.append(contract_id)
                break

    return affected_contract_ids

def revalidate_contract(contract: Dict, detector: 'ConflictDetector', all_contracts: List[Dict]) -> Dict:
    """계약서 자동 재검증"""
    result = {
        'contract_id': contract.get('contract_id'),
        'previous_conflicts': 0,
        'new_conflicts': 0,
        'previous_risk_score': 0,
        'new_risk_score': 0,
        'changes': []
    }

    try:
        # 새 충돌 감지
        new_conflicts = []

        for other_contract in all_contracts:
            if other_contract.get('contract_id') == contract.get('contract_id'):
                continue

            conflicts = detector.detect_all_conflicts(contract, other_contract)
            new_conflicts.extend(conflicts)

        result['new_conflicts'] = len(new_conflicts)

        # 새 위험도 계산
        new_risk = calculate_risk_score(contract, len(new_conflicts))
        result['new_risk_score'] = new_risk['score']

        # 변화 감지
        if result['new_conflicts'] > result['previous_conflicts']:
            result['changes'].append(f"⚠️ 새로운 충돌 {result['new_conflicts']}건 감지")

        if result['new_risk_score'] > result['previous_risk_score']:
            result['changes'].append(f"🔴 위험도 증가: {result['previous_risk_score']} → {result['new_risk_score']}")

        result['status'] = 'completed'

    except Exception as e:
        result['status'] = 'error'
        result['error'] = str(e)

    return result

def batch_revalidate_contracts(contract_ids: List[str], detector: 'ConflictDetector', all_contracts: List[Dict]) -> Dict:
    """여러 계약서 일괄 재검증"""
    results = {
        'total': len(contract_ids),
        'processed': 0,
        'with_changes': 0,
        'details': []
    }

    contract_map = {c.get('contract_id'): c for c in all_contracts}

    for contract_id in contract_ids:
        if contract_id not in contract_map:
            continue

        contract = contract_map[contract_id]
        revalidation = revalidate_contract(contract, detector, all_contracts)

        results['details'].append(revalidation)
        results['processed'] += 1

        if revalidation.get('changes'):
            results['with_changes'] += 1

    return results

def analyze_law_contract_impact(law_revision: Dict, affected_contracts: List[Dict]) -> List[Dict]:
    """법률-계약서 영향 분석"""
    impacts = []

    law_name = law_revision.get('law_name', '')
    law_id = law_revision.get('law_id', '')
    new_version = law_revision.get('new_version', 'unknown')

    impact_descriptions = {
        '민법': "민법 개정으로 계약 권리/의무 관계가 변경될 수 있습니다.",
        '근로기준법': "근로기준법 개정으로 고용 관계 조항이 영향을 받을 수 있습니다.",
        '저작권법': "저작권법 개정으로 IP 소유권 및 이용권이 영향을 받을 수 있습니다.",
        '약관규제법': "약관규제법 개정으로 부당 조항에 대한 규제 기준이 변경될 수 있습니다.",
        '부정경쟁법': "부정경쟁법 개정으로 영업비밀 보호 및 경업금지 조항이 영향을 받을 수 있습니다."
    }

    description = impact_descriptions.get(law_name, "법률 개정으로 계약 조항이 영향을 받을 수 있습니다.")

    for contract in affected_contracts:
        impact = {
            'law_id': law_id,
            'law_name': law_name,
            'contract_id': contract.get('contract_id'),
            'contract_name': contract.get('file_name'),
            'impact_level': 'medium',  # 기본값
            'description': description,
            'recommendation': f"{law_name} v{new_version} 변경사항을 검토하고 계약 조항 수정 필요 여부를 판단하세요.",
            'review_required': True
        }

        # 영향도 조정
        if contract.get('exclusivity_clause') and '독점' in law_name.lower():
            impact['impact_level'] = 'high'
        elif contract.get('non_compete_clause') and '부정경쟁' in law_name.lower():
            impact['impact_level'] = 'high'

        impacts.append(impact)

    return impacts
