#!/usr/bin/env python3
"""
충돌 탐지 알고리즘 테스트
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from fixtures.sample_contracts import TEST_CONTRACTS, EXPECTED_CONFLICTS
from algorithms import ConflictDetector, calculate_conflict_summary

def test_conflict_detection():
    """3개 계약서 간 충돌 탐지 테스트"""
    print("\n" + "="*70)
    print("충돌 탐지 알고리즘 테스트")
    print("="*70)

    detector = ConflictDetector()
    contracts = TEST_CONTRACTS

    # 각 계약 쌍 조합 테스트
    pairs = [
        (0, 1, "CONTRACT_001_VS_002"),
        (0, 2, "CONTRACT_001_VS_003"),
        (1, 2, "CONTRACT_002_VS_003")
    ]

    all_results = {}

    for idx_a, idx_b, pair_key in pairs:
        contract_a = contracts[idx_a]
        contract_b = contracts[idx_b]

        print(f"\n{pair_key}:")
        print(f"  A: {contract_a['contract_id']} ({contract_a['party_name']})")
        print(f"  B: {contract_b['contract_id']} ({contract_b['party_name']})")

        # 충돌 탐지
        conflicts = detector.detect_all_conflicts(contract_a, contract_b)
        summary = calculate_conflict_summary(conflicts)

        # 결과 출력
        print(f"  → 발견된 충돌: {summary['total_conflicts']}건")

        for conflict in conflicts:
            rule = conflict['rule']
            severity = conflict['severity']
            conflict_type = conflict['type']
            description = conflict['description']

            icon = "❌" if severity == "error" else "⚠️" if severity == "warning" else "ℹ️"
            print(f"    {icon} [규칙 {rule}] {conflict_type}")
            print(f"       → {description}")

            if conflict.get('detail'):
                for key, value in conflict['detail'].items():
                    print(f"          • {key}: {value}")

        all_results[pair_key] = {
            'conflicts': conflicts,
            'summary': summary
        }

        # 심각도별 분류
        severity_counts = summary['by_severity']
        print(f"  심각도: 🔴 오류 {severity_counts['error']}건, " +
              f"🟡 경고 {severity_counts['warning']}건, " +
              f"🔵 정보 {severity_counts['info']}건")

    # 최종 요약
    print("\n" + "="*70)
    print("테스트 요약")
    print("="*70)

    total_conflicts = sum(result['summary']['total_conflicts'] for result in all_results.values())
    print(f"총 충돌: {total_conflicts}건\n")

    # 규칙별 통계
    rule_stats = {}
    for result in all_results.values():
        for rule_id, count in result['summary']['by_rule'].items():
            rule_stats[rule_id] = rule_stats.get(rule_id, 0) + count

    rule_names = {
        1: "계약기간 중복",
        2: "업무시간 초과",
        3: "납품 일정 중복",
        4: "계약 날짜 오류",
        5: "독점계약 충돌",
        6: "경업 제한 충돌",
        7: "지식재산권 중복",
        8: "비밀유지 의무 충돌"
    }

    print("규칙별 충돌 건수:")
    for rule_id in sorted(rule_stats.keys()):
        count = rule_stats[rule_id]
        name = rule_names.get(rule_id, "미정")
        print(f"  규칙 {rule_id}: {name:20} → {count}건")

    print("\n" + "="*70)
    print("✅ 테스트 완료")
    print("="*70)

    return all_results

if __name__ == "__main__":
    results = test_conflict_detection()
    sys.exit(0)
