"""
실질적 충돌 분석 엔진 테스트

단순 기간 중복만 있는 충돌과 실질적 법적 충돌을 구분
"""

import pytest
from datetime import datetime, timedelta
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from conflict_analysis import (
    RealConflictAnalyzer,
    ConflictStatus,
    filter_real_conflicts_wrapper,
    analyze_all_contract_pairs,
)


class TestConflictAnalysisBasics:
    """기본 충돌 분석 테스트"""

    def test_simple_period_overlap_excluded(self):
        """단순 기간 중복은 제외"""
        analyzer = RealConflictAnalyzer()

        conflict = {
            'type': 'period_overlap_info',
            'severity': 'info',
            'description': '두 계약의 기간이 30일 동안 겹칩니다.',
        }

        assert analyzer.should_exclude_conflict(conflict)
        assert analyzer.is_simple_overlap_only(conflict)

    def test_exclusivity_conflict_detected(self):
        """독점 조항 충돌은 탐지"""
        analyzer = RealConflictAnalyzer()

        conflict = {
            'type': 'exclusivity',
            'severity': 'warning',
            'description': '독점 조항이 있는 계약이 중복됩니다.',
        }

        assert not analyzer.should_exclude_conflict(conflict)
        assert not analyzer.is_simple_overlap_only(conflict)

    def test_delivery_schedule_excluded(self):
        """배송 일정 근접은 정보성"""
        analyzer = RealConflictAnalyzer()

        conflict = {
            'type': 'delivery_schedule',
            'severity': 'info',
            'description': '두 계약의 종료일이 7일 차이로 가깝습니다.',
        }

        assert analyzer.should_exclude_conflict(conflict)

    def test_conflict_status_classification(self):
        """충돌 상태 분류"""
        analyzer = RealConflictAnalyzer()

        contract_a = {
            'contract_id': 'a1',
            'exclusivity_clause': True,
            'raw_data': '{"content": "contract"}',
        }
        contract_b = {
            'contract_id': 'b1',
            'exclusivity_clause': True,
            'raw_data': '{"content": "contract"}',
        }

        # 오류 충돌
        error_conflict = {
            'type': 'legal_risk',
            'severity': 'error',
            'description': '시작일이 종료일보다 뒤에 있습니다.',
        }
        assert analyzer.classify_conflict_status(error_conflict, contract_a, contract_b) == \
               ConflictStatus.DETECTED.value

        # 정보성 충돌
        info_conflict = {
            'type': 'period_overlap_info',
            'severity': 'info',
            'description': '기간 중복',
        }
        assert analyzer.classify_conflict_status(info_conflict, contract_a, contract_b) == \
               ConflictStatus.NONE.value


class TestFilterRealConflicts:
    """실질적 충돌 필터링 테스트"""

    def test_filter_mixed_conflicts(self):
        """혼합된 충돌 필터링"""
        analyzer = RealConflictAnalyzer()

        contract_a = {
            'contract_id': 'a1',
            'exclusivity_clause': True,
            'raw_data': '{"content": ""}',
        }
        contract_b = {
            'contract_id': 'b1',
            'exclusivity_clause': True,
            'raw_data': '{"content": ""}',
        }

        conflicts = [
            {
                'type': 'period_overlap_info',
                'severity': 'info',
                'description': '기간 중복',
            },
            {
                'type': 'exclusivity',
                'severity': 'warning',
                'description': '독점 조항 충돌',
            },
            {
                'type': 'delivery_schedule',
                'severity': 'info',
                'description': '배송 일정 근접',
            },
        ]

        real_conflicts = analyzer.filter_real_conflicts(
            conflicts,
            contract_a,
            contract_b
        )

        # 정보성 충돌 제외, 실질적 충돌만 유지
        assert len(real_conflicts) == 1
        assert real_conflicts[0]['type'] == 'exclusivity'
        assert 'status' in real_conflicts[0]

    def test_period_overlap_only_returns_empty(self):
        """기간 중복만 있는 경우 빈 리스트"""
        analyzer = RealConflictAnalyzer()

        contract_a = {'contract_id': 'a1', 'raw_data': '{}'}
        contract_b = {'contract_id': 'b1', 'raw_data': '{}'}

        conflicts = [
            {
                'type': 'period_overlap_info',
                'severity': 'info',
                'description': '기간 중복',
            }
        ]

        real_conflicts = analyzer.filter_real_conflicts(
            conflicts,
            contract_a,
            contract_b
        )

        assert len(real_conflicts) == 0

    def test_legal_error_always_included(self):
        """법적 오류는 항상 포함"""
        analyzer = RealConflictAnalyzer()

        contract_a = {'contract_id': 'a1', 'raw_data': '{}'}
        contract_b = {'contract_id': 'b1', 'raw_data': '{}'}

        conflicts = [
            {
                'type': 'legal_risk',
                'severity': 'error',
                'description': '시작일 오류',
            }
        ]

        real_conflicts = analyzer.filter_real_conflicts(
            conflicts,
            contract_a,
            contract_b
        )

        assert len(real_conflicts) == 1
        assert real_conflicts[0]['status'] == ConflictStatus.DETECTED.value


class TestMultiContractAnalysis:
    """다중 계약 분석 테스트"""

    def test_analyze_three_contracts(self):
        """3개 계약서 모든 조합 분석"""
        analyzer = RealConflictAnalyzer()

        contracts = [
            {'contract_id': 'c1', 'exclusivity_clause': True, 'raw_data': '{}'},
            {'contract_id': 'c2', 'exclusivity_clause': True, 'raw_data': '{}'},
            {'contract_id': 'c3', 'exclusivity_clause': False, 'raw_data': '{}'},
        ]

        def mock_detect_conflicts(a, b):
            return [
                {
                    'type': 'period_overlap_info',
                    'severity': 'info',
                    'description': '기간 중복',
                }
            ]

        results = analyzer.analyze_all_pairs(contracts, mock_detect_conflicts)

        # 3개 계약에서 3개의 쌍 생성 (C(3,2) = 3)
        assert len(results) == 3
        assert 'c1_vs_c2' in results
        assert 'c1_vs_c3' in results
        assert 'c2_vs_c3' in results

    def test_conflict_summary_generation(self):
        """충돌 분석 요약 생성"""
        analyzer = RealConflictAnalyzer()

        pair_conflicts = {
            'c1_vs_c2': {
                'pair': ('c1', 'c2'),
                'total_conflicts': 2,
                'info_conflicts': 1,
                'real_conflicts': [{'type': 'exclusivity'}],
                'conflict_count': 1,
                'has_substantial_conflict': True,
            },
            'c1_vs_c3': {
                'pair': ('c1', 'c3'),
                'total_conflicts': 1,
                'info_conflicts': 1,
                'real_conflicts': [],
                'conflict_count': 0,
                'has_substantial_conflict': False,
            },
        }

        summary = analyzer.generate_conflict_summary(pair_conflicts)

        assert summary['total_contract_pairs'] == 2
        assert summary['pairs_with_conflicts'] == 1
        assert summary['total_real_conflicts'] == 1
        assert summary['info_only_conflicts'] == 2


class TestConflictCleanup:
    """기존 오탐 충돌 정리 테스트"""

    def test_cleanup_obsolete_conflicts(self):
        """기존 오탐 제거"""
        analyzer = RealConflictAnalyzer()

        conflicts = [
            {
                'type': None,
                'severity': 'info',
                'description': 'None 타입',
            },
            {
                'type': 'period_overlap_info',
                'severity': 'info',
                'description': '기간 중복',
            },
            {
                'type': 'legal_risk',
                'severity': 'error',
                'description': '법적 오류',
            },
        ]

        cleaned = analyzer.cleanup_obsolete_conflicts(conflicts)

        # 법적 오류만 유지
        assert len(cleaned) == 1
        assert cleaned[0]['type'] == 'legal_risk'

    def test_cleanup_removes_period_overlap_info(self):
        """period_overlap_info 제거"""
        analyzer = RealConflictAnalyzer()

        conflicts = [
            {
                'type': 'period_overlap_info',
                'severity': 'info',
                'description': 'period_overlap',
            },
            {
                'type': 'delivery_schedule',
                'severity': 'info',
                'description': 'delivery',
            },
        ]

        cleaned = analyzer.cleanup_obsolete_conflicts(conflicts)

        assert len(cleaned) == 0


class TestWrapperFunctions:
    """래퍼 함수 호환성 테스트"""

    def test_filter_real_conflicts_wrapper(self):
        """기존 호환성 래퍼"""
        contract_a = {'contract_id': 'a1', 'raw_data': '{}'}
        contract_b = {'contract_id': 'b1', 'raw_data': '{}'}

        conflicts = [
            {'type': 'period_overlap_info', 'severity': 'info', 'description': ''}
        ]

        result = filter_real_conflicts_wrapper(conflicts, contract_a, contract_b)

        assert len(result) == 0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
