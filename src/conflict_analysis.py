"""
실질적인 계약 충돌 분석 엔진

기간 중복만으로는 충돌이 아님을 명시하고,
실질적인 법적 충돌(독점, IP, 비밀유지 등)만 탐지
"""

from typing import Dict, List, Tuple, Optional
from datetime import datetime
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ConflictStatus(str, Enum):
    """충돌 판단 상태"""
    DETECTED = "충돌_탐지"  # 명확한 충돌
    POTENTIAL = "잠재적_충돌"  # 조건부 충돌 가능
    REVIEW_NEEDED = "추가_검토_필요"  # 정보 부족
    NONE = "충돌_없음"  # 문제 없음
    INSUFFICIENT = "분석_불충분"  # 데이터 오류


class RealConflictAnalyzer:
    """실질적 충돌 분석 엔진 - 기간 중복 제외"""

    # 단순 정보성 충돌 유형 (충돌 카운트에서 제외)
    INFO_ONLY_TYPES = {
        "period_overlap_info",  # 계약기간 중복
        "delivery_schedule",  # 종료일 근접
    }

    # 실질적 충돌 유형 (법적 의미 있음)
    SUBSTANTIAL_CONFLICT_TYPES = {
        "exclusivity": "독점_공급_충돌",
        "ip_ownership": "지식재산권_귀속_충돌",
        "confidentiality": "비밀유지_의무_충돌",
        "third_party_restriction": "제3자_제공_제한_충돌",
        "rights_obligations": "권리_의무_충돌",
        "termination_clause": "계약_해지_조건_충돌",
        "delivery_obligation": "납품_의무_충돌",
        "payment_condition": "지급_조건_충돌",
        "maintenance_obligation": "유지보수_의무_충돌",
        "legal_violation": "법률_위반_가능성",
    }

    def __init__(self):
        self.conflicts = []
        self.analyzed_pairs = set()

    def is_simple_overlap_only(self, conflict: Dict) -> bool:
        """단순 기간 중복만 있는 충돌 판정"""
        conflict_type = conflict.get('type')
        severity = conflict.get('severity', '')

        # 정보성 유형은 단순 충돌
        if conflict_type in self.INFO_ONLY_TYPES:
            return True

        # severity가 'info'인 비계약 오류는 단순 충돌
        if severity == 'info' and conflict_type != 'legal_risk':
            return True

        return False

    def should_exclude_conflict(self, conflict: Dict) -> bool:
        """제외해야 할 충돌 판정"""
        conflict_type = conflict.get('type')
        severity = conflict.get('severity', '')
        description = conflict.get('description', '')

        # 단순 기간 중복 제외
        if conflict_type == 'period_overlap_info':
            return True

        # 종료일 동일, 시작일 동일 제외
        if 'end_date' in description and '동일' in description:
            return True
        if 'start_date' in description and '동일' in description:
            return True

        # 단순 거래 대상 유사 제외
        if '거래 대상 유사' in description:
            return True

        # 단순 배송 일정 제외
        if conflict_type == 'delivery_schedule':
            return True

        return False

    def classify_conflict_status(self, conflict: Dict,
                                contract_a: Dict,
                                contract_b: Dict) -> str:
        """충돌 상태 분류"""
        conflict_type = conflict.get('type')
        severity = conflict.get('severity', '')

        # 명확한 오류
        if severity == 'error':
            return ConflictStatus.DETECTED.value

        # 중대한 경고
        if severity == 'warning':
            detail = conflict.get('detail', {})
            # 실제 조항이 충돌하면 명확한 충돌
            if self._verify_conflict_clauses(contract_a, contract_b, conflict_type):
                return ConflictStatus.DETECTED.value
            else:
                return ConflictStatus.POTENTIAL.value

        # 정보성
        if severity == 'info' and self.is_simple_overlap_only(conflict):
            return ConflictStatus.NONE.value

        # 분석 불충분
        if not contract_a.get('raw_data') or not contract_b.get('raw_data'):
            return ConflictStatus.INSUFFICIENT.value

        return ConflictStatus.REVIEW_NEEDED.value

    def _verify_conflict_clauses(self, contract_a: Dict, contract_b: Dict,
                                conflict_type: str) -> bool:
        """실제 충돌 조항 검증 (Claude 분석 결과 사용)"""
        # 향후 Claude 분석 결과로 검증 예정
        # 현재는 기본 규칙 사용

        if conflict_type == "exclusivity":
            excl_a = contract_a.get('exclusivity_clause', False)
            excl_b = contract_b.get('exclusivity_clause', False)
            return excl_a and excl_b

        if conflict_type == "ip_ownership":
            ip_a = contract_a.get('ip_ownership')
            ip_b = contract_b.get('ip_ownership')
            return ip_a and ip_b and ip_a != ip_b

        if conflict_type == "confidentiality":
            sec_a = contract_a.get('security_required', False)
            sec_b = contract_b.get('security_required', False)
            return sec_a and sec_b

        return False

    def filter_real_conflicts(self, conflicts: List[Dict],
                            contract_a: Dict,
                            contract_b: Dict) -> List[Dict]:
        """단순 기간 중복만 있는 충돌 필터링"""
        real_conflicts = []

        for conflict in conflicts:
            # 제외 대상 확인
            if self.should_exclude_conflict(conflict):
                logger.debug(f"제외됨: {conflict.get('type')} - {conflict.get('description')}")
                continue

            # 충돌 상태 업데이트
            status = self.classify_conflict_status(conflict, contract_a, contract_b)
            conflict['status'] = status

            # 상태에 따라 추가
            if status != ConflictStatus.NONE.value:
                real_conflicts.append(conflict)

        return real_conflicts

    def analyze_all_pairs(self, contracts: List[Dict],
                         detect_conflicts_func) -> Dict:
        """모든 계약 쌍 조합 분석"""
        all_pair_conflicts = {}
        num_contracts = len(contracts)

        # 모든 조합 생성 (A-B, A-C, B-C 등)
        for i in range(num_contracts):
            for j in range(i + 1, num_contracts):
                contract_a = contracts[i]
                contract_b = contracts[j]
                pair_id = f"{contract_a.get('contract_id')}_vs_{contract_b.get('contract_id')}"

                # 기존 충돌 탐지 함수 호출
                conflicts = detect_conflicts_func(contract_a, contract_b)

                # 실질적 충돌만 필터링
                real_conflicts = self.filter_real_conflicts(
                    conflicts,
                    contract_a,
                    contract_b
                )

                all_pair_conflicts[pair_id] = {
                    'pair': (contract_a.get('contract_id'), contract_b.get('contract_id')),
                    'total_conflicts': len(conflicts),
                    'info_conflicts': len([c for c in conflicts
                                          if self.is_simple_overlap_only(c)]),
                    'real_conflicts': real_conflicts,
                    'conflict_count': len(real_conflicts),
                    'has_substantial_conflict': len(real_conflicts) > 0,
                }

        return all_pair_conflicts

    def cleanup_obsolete_conflicts(self, conflicts: List[Dict]) -> List[Dict]:
        """기존 DB의 오탐 충돌 정리"""
        cleaned = []

        for conflict in conflicts:
            conflict_type = conflict.get('type')
            severity = conflict.get('severity', '')

            # None, period_overlap_info 같은 미분류 제외
            if conflict_type is None or conflict_type == 'None':
                logger.debug(f"제외: None 타입 충돌")
                continue

            if conflict_type == 'period_overlap_info' or \
               conflict_type == 'delivery_schedule':
                logger.debug(f"제외: {conflict_type} - 정보성 충돌")
                continue

            # 심각도가 명확한 것만 유지
            if severity not in ['error', 'warning']:
                # 'info'인 경우 중 비실질적 충돌 제외
                if self.is_simple_overlap_only(conflict):
                    continue

            cleaned.append(conflict)

        return cleaned

    def generate_conflict_summary(self, pair_conflicts: Dict) -> Dict:
        """충돌 분석 요약"""
        total_pairs = len(pair_conflicts)
        total_real_conflicts = sum(
            c['conflict_count'] for c in pair_conflicts.values()
        )
        pairs_with_conflict = sum(
            1 for c in pair_conflicts.values()
            if c['has_substantial_conflict']
        )

        return {
            'total_contract_pairs': total_pairs,
            'pairs_with_conflicts': pairs_with_conflict,
            'total_real_conflicts': total_real_conflicts,
            'info_only_conflicts': sum(
                c['info_conflicts'] for c in pair_conflicts.values()
            ),
            'conflict_details': pair_conflicts,
        }


def filter_real_conflicts_wrapper(conflicts: List[Dict],
                                 contract_a: Dict,
                                 contract_b: Dict) -> List[Dict]:
    """기존 호환성을 위한 래퍼 함수"""
    analyzer = RealConflictAnalyzer()
    return analyzer.filter_real_conflicts(conflicts, contract_a, contract_b)


def analyze_all_contract_pairs(contracts: List[Dict],
                               detect_conflicts_func) -> Dict:
    """모든 계약 쌍 분석 래퍼"""
    analyzer = RealConflictAnalyzer()
    return analyzer.analyze_all_pairs(contracts, detect_conflicts_func)
