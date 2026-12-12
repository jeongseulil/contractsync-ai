"""계약 충돌 관계도 테스트"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from clause_chunking import ContractChunker, chunk_existing_contract
from contract_graph import ContractConflictGraph
from conflict_types import normalize_conflict_type


def test_clause_chunking():
    """테스트 1: 조항 청킹"""
    print("\n=== 테스트 1: 조항 청킹 ===")

    test_text = """
제1조(계약의 목적)
본 계약은 갑과 을 간의 소프트웨어 개발에 관한 계약을 체결한다.

제2조(계약금액)
본 계약의 총 계약금액은 1억 원이며 다음과 같이 분할 지급한다.
(1) 선금: 계약 체결 시 50%
(2) 기성금: 월별 기성고 기준 40%
(3) 기타: 준공 시 10%

제3조(지급 조건)
을은 본 계약의 대금을 월단위로 청구서를 제출하여 지급받는다.

제4조(지식재산권)
본 계약으로 인해 발생한 모든 지식재산권은 갑에게 귀속된다.

제5조(기밀유지)
을은 본 계약 이행 과정에서 알게 된 갑의 모든 기밀정보를 제3자에게 공개하지 않는다.

제6조(계약기간)
본 계약의 기간은 2026년 12월 15일부터 2027년 12월 31일까지로 한다.
"""

    chunker = ContractChunker()
    clauses = chunker.chunk_contract('CONTRACT_001', test_text)

    print(f"✓ 청킹 완료: {len(clauses)}개 조항 추출")

    for clause in clauses:
        print(f"  - {clause.clause_number} ({clause.clause_type})")
        print(f"    제목: {clause.clause_title}")
        print(f"    요약: {clause.summary[:60]}")
        if clause.entities['금액']:
            print(f"    금액: {clause.entities['금액']}")
        if clause.entities['기간']:
            print(f"    기간: {clause.entities['기간']}")

    assert len(clauses) >= 6, f"예상 6개 이상의 조항, 실제 {len(clauses)}"
    # 조항 유형이 추출됨을 확인
    types = set(c.clause_type for c in clauses)
    assert len(types) > 0, "조항 유형 미분류"
    print(f"  추출된 유형: {types}")

    print("✓ 청킹 테스트 통과")


def test_contract_graph():
    """테스트 2: 계약 관계도"""
    print("\n=== 테스트 2: 계약 관계도 ===")

    contracts = {
        'CONTRACT_001': {
            'contract_id': 'CONTRACT_001',
            'contract_type': '소프트웨어 개발',
            'party_name': '주식회사 넥스트로보틱스',
            'amount': 100000000,
            'start_date': '2026-12-15',
            'end_date': '2027-12-31',
            'payment_direction': {'payer': '고객사', 'recipient': '주식회사 넥스트로보틱스'}
        },
        'CONTRACT_002': {
            'contract_id': 'CONTRACT_002',
            'contract_type': '용역',
            'party_name': '주식회사 스마트물류시스템',
            'amount': 50000000,
            'start_date': '2026-12-20',
            'end_date': '2027-12-31',
            'payment_direction': {'payer': '고객사', 'recipient': '주식회사 스마트물류시스템'}
        }
    }

    conflicts = [
        {
            'conflict_id': 'CONFLICT_001',
            'type': 'delivery_schedule',
            'severity': 'info',
            'description': '납품 일정이 가깝습니다',
            'detail': {}
        }
    ]

    graph_engine = ContractConflictGraph()
    fig = graph_engine.build_graph(contracts, conflicts)

    print(f"✓ 관계도 생성 완료")
    print(f"  노드 수: {len(graph_engine.G.nodes)}")
    print(f"  엣지 수: {len(graph_engine.G.edges)}")

    assert len(graph_engine.G.nodes) >= 2, "노드 부족"
    print("✓ 관계도 테스트 통과")


def test_conflict_type_normalization():
    """테스트 3: 충돌 유형 정규화"""
    print("\n=== 테스트 3: 충돌 유형 정규화 ===")

    test_cases = [
        ('delivery_schedule', 'delivery_schedule', '납품 일정 충돌'),
        ('period_overlap_info', 'period_overlap_info', '계약기간 중복 정보'),
        ('ip_ownership', 'ip_ownership', '지식재산권 귀속 충돌'),
        ('exclusivity', 'exclusivity', '독점 공급 충돌'),
    ]

    for raw_type, expected_key, expected_name in test_cases:
        key, name = normalize_conflict_type(raw_type)
        assert key == expected_key, f"키 불일치: {key} != {expected_key}"
        assert name == expected_name, f"이름 불일치: {name} != {expected_name}"
        print(f"  ✓ {raw_type} → {key} ({name})")

    print("✓ 정규화 테스트 통과")


def test_integration():
    """통합 테스트: 전체 흐름"""
    print("\n=== 통합 테스트 ===")

    # 계약서 데이터
    contract_data = {
        'contract_id': 'TEST_001',
        'content': """
제1조(계약금액)
본 계약의 총 계약금액은 1억 원이다.

제2조(기간)
본 계약기간은 2026년 12월 15일부터 2027년 12월 31일까지이다.
"""
    }

    # 청킹 적용
    clauses = chunk_existing_contract('TEST_001', contract_data)
    print(f"✓ 계약서 청킹: {len(clauses)}개 조항")

    # 충돌 유형 정규화
    test_conflict = {
        'type': 'delivery_schedule',
        'severity': 'info'
    }
    type_key, type_name = normalize_conflict_type(test_conflict['type'])
    print(f"✓ 충돌 유형 정규화: {type_name}")

    print("✓ 통합 테스트 통과")


if __name__ == "__main__":
    try:
        test_clause_chunking()
        test_contract_graph()
        test_conflict_type_normalization()
        test_integration()

        print("\n" + "=" * 60)
        print("✓ 모든 테스트 통과!")
        print("=" * 60)

    except AssertionError as e:
        print(f"\n✗ 테스트 실패: {str(e)}")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ 오류: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
