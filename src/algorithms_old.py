from datetime import datetime
from typing import Dict, List, Tuple
import uuid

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

class ConflictDetector:
    """충돌 탐지 엔진"""

    def __init__(self):
        self.conflicts = []

    def detect_all_conflicts(self, contract_a: Dict, contract_b: Dict) -> List[Dict]:
        """두 계약서 간의 모든 충돌 탐지"""
        self.conflicts = []

        # 8개 규칙 실행
        self._check_period_overlap(contract_a, contract_b)
        self._check_working_hours_total(contract_a, contract_b)
        self._check_delivery_overlap(contract_a, contract_b)
        self._check_date_validity(contract_a, contract_b)
        self._check_exclusivity_conflict(contract_a, contract_b)
        self._check_non_compete_conflict(contract_a, contract_b)
        self._check_ip_double_transfer(contract_a, contract_b)
        self._check_confidentiality_disclosure_conflict(contract_a, contract_b)

        return self.conflicts

    def _add_conflict(self, rule_num: int, conflict_type: str, severity: str,
                     description: str, detail: Dict = None):
        """충돌 추가"""
        conflict_id = f"CONFLICT_{uuid.uuid4().hex[:8].upper()}"
        self.conflicts.append({
            'conflict_id': conflict_id,
            'rule': rule_num,
            'type': conflict_type,
            'severity': severity,
            'description': description,
            'detail': detail or {}
        })

    def _check_period_overlap(self, contract_a: Dict, contract_b: Dict):
        """규칙 1: 계약기간 중복 검사"""
        start_a = parse_date(contract_a.get('start_date'))
        end_a = parse_date(contract_a.get('end_date'))
        start_b = parse_date(contract_b.get('start_date'))
        end_b = parse_date(contract_b.get('end_date'))

        if not all([start_a, end_a, start_b, end_b]):
            return

        # 기간이 겹치는지 확인
        if start_a <= end_b and start_b <= end_a:
            overlap_start = max(start_a, start_b)
            overlap_end = min(end_a, end_b)
            days = days_between(overlap_start, overlap_end)

            self._add_conflict(
                1,
                "계약기간 중복",
                "warning",
                f"두 계약의 기간이 {days}일 동안 겹칩니다.",
                {
                    'overlap_start': overlap_start.strftime("%Y-%m-%d"),
                    'overlap_end': overlap_end.strftime("%Y-%m-%d"),
                    'days': days
                }
            )

    def _check_working_hours_total(self, contract_a: Dict, contract_b: Dict):
        """규칙 2: 전체 업무시간 초과 검사"""
        hours_a = contract_a.get('working_hours_per_week')
        hours_b = contract_b.get('working_hours_per_week')

        if not (hours_a and hours_b):
            return

        total_hours = hours_a + hours_b
        max_hours = 60  # 기본값 (설정에서 변경 가능)

        if total_hours > max_hours:
            self._add_conflict(
                2,
                "업무시간 초과",
                "warning",
                f"주당 총 업무시간이 {total_hours}시간으로 {max_hours}시간을 초과합니다.",
                {
                    'hours_a': hours_a,
                    'hours_b': hours_b,
                    'total': total_hours,
                    'limit': max_hours,
                    'excess': total_hours - max_hours
                }
            )

    def _check_delivery_overlap(self, contract_a: Dict, contract_b: Dict):
        """규칙 3: 납품 일정 중복 검사"""
        # 현재는 계약 종료일 기준으로 판단
        end_a = parse_date(contract_a.get('end_date'))
        end_b = parse_date(contract_b.get('end_date'))

        if not (end_a and end_b):
            return

        days_diff = days_between(end_a, end_b)
        if days_diff <= 7:  # 7일 이내
            self._add_conflict(
                3,
                "납품 일정 중복 가능성",
                "info",
                f"두 계약의 종료일이 {days_diff}일 차이로 가깝습니다.",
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
                    "계약 날짜 오류",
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
                        "독점계약 충돌 가능성",
                        "warning",
                        f"독점 조항이 있는 계약이 중복됩니다. 계약서 A 독점: {exclusivity_a}, 계약서 B 독점: {exclusivity_b}",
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
                        "경업 제한 충돌 가능성",
                        "warning",
                        f"경업 제한 조항이 있는 계약이 중복됩니다. 같은 종류의 업무 수행 불가능할 수 있습니다.",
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
            # 동일 프로젝트의 IP를 다른 대상에게 양도
            if contract_a.get('contract_type') == contract_b.get('contract_type'):
                self._add_conflict(
                    7,
                    "지식재산권 소유권 충돌",
                    "warning",
                    f"두 계약에서 지식재산권 소유권이 다릅니다 (A: {ip_a}, B: {ip_b}).",
                    {
                        'ip_ownership_a': ip_a,
                        'ip_ownership_b': ip_b
                    }
                )

    def _check_confidentiality_disclosure_conflict(self, contract_a: Dict, contract_b: Dict):
        """규칙 8: 비밀유지 의무와 정보 제공 의무 충돌"""
        security_a = contract_a.get('security_required')
        security_b = contract_b.get('security_required')

        if security_a and security_b:
            self._add_conflict(
                8,
                "비밀유지 의무 충돌 가능성",
                "info",
                "두 계약 모두 비밀유지 의무가 있어 정보 공유 시 조율이 필요합니다.",
                {
                    'security_a': security_a,
                    'security_b': security_b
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
