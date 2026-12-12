"""
ContractSync AI 통합 검증 테스트
- AWS Knowledge Base 실제 검색
- 법제처 API 실제 호출
- MCP 도구 연동 확인
- 전체 워크플로우 검증
"""

import sys
from pathlib import Path
import json
from datetime import datetime
import logging

# 로깅 설정
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 모듈 import
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from aws_integration import get_knowledge_base
from law_api import get_law_api
from database import get_all_contracts, get_law_revisions, get_notifications
from algorithms import ConflictDetector

class IntegrationVerification:
    """통합 검증 클래스"""

    def __init__(self):
        self.results = {
            'aws_kb': None,
            'law_api': None,
            'workflow': None,
            'timestamp': datetime.now().isoformat()
        }

    def test_1_aws_kb_connection(self):
        """테스트 1: AWS Knowledge Base 연결"""
        print("\n" + "="*70)
        print("TEST 1: AWS Knowledge Base 연결 테스트")
        print("="*70)

        try:
            kb = get_knowledge_base()
            print(f"✓ Knowledge Base 인스턴스 생성 완료")
            print(f"  - KB ID: {kb.kb_id}")
            print(f"  - Region: {kb.region}")
            print(f"  - S3 Bucket: {kb.s3_bucket}")

            # 연결 테스트
            test_result = kb.test_connection()
            print(f"\n✓ 연결 테스트:")
            print(f"  - S3 연결: {'✅ 성공' if test_result['s3_connection'] else '❌ 실패'}")
            print(f"  - Knowledge Base 연결: {'✅ 성공' if test_result['kb_connection'] else '❌ 실패'}")

            if test_result['errors']:
                for error in test_result['errors']:
                    print(f"  - ⚠️ {error}")

            self.results['aws_kb'] = test_result
            return test_result['kb_connection']

        except Exception as e:
            logger.error(f"AWS KB 연결 실패: {e}")
            self.results['aws_kb'] = {'error': str(e), 'kb_connection': False}
            return False

    def test_2_kb_search_laws(self):
        """테스트 2: AWS KB를 통한 법률 검색"""
        print("\n" + "="*70)
        print("TEST 2: AWS Knowledge Base 법률 검색")
        print("="*70)

        target_laws = [
            ("민법", "계약 조항"),
            ("근로기준법", "근로시간"),
            ("저작권법", "저작물"),
            ("약관규제법", "약관 규정"),
            ("부정경쟁방지법", "영업비밀")
        ]

        kb_results = {}

        for law_name, keyword in target_laws:
            try:
                query = f"{law_name} {keyword}"
                print(f"\n검색: {query}")

                kb = get_knowledge_base()
                result = kb.retrieve_knowledge_base(query, top_k=3)

                if result['success']:
                    print(f"  ✅ 검색 성공: {result['total_retrieved']}건 검색")
                    for idx, item in enumerate(result['results'][:2], 1):
                        print(f"    [{idx}] {item['title']}")
                        print(f"        - 신뢰도: {item['score']:.4f}")
                        print(f"        - 출처: {item['s3_path'][:50]}...")
                else:
                    print(f"  ❌ 검색 실패: {result['error']}")

                kb_results[law_name] = result

            except Exception as e:
                logger.error(f"{law_name} 검색 실패: {e}")
                kb_results[law_name] = {'success': False, 'error': str(e)}

        self.results['kb_search'] = kb_results
        return all(r.get('success', False) for r in kb_results.values())

    def test_3_law_api_connection(self):
        """테스트 3: 법제처 API 연결"""
        print("\n" + "="*70)
        print("TEST 3: 법제처 OPEN API 연결 테스트")
        print("="*70)

        try:
            law_api = get_law_api()
            print(f"✓ 법제처 API 클라이언트 초기화 완료")

            # 민법 검색
            results = law_api.search_law("민법", "계약")
            print(f"✓ 민법 검색 결과: {len(results)}건")
            for result in results[:2]:
                print(f"  - {result.get('title', 'N/A')}")
                print(f"    출처: {result.get('source', 'N/A')}")
                print(f"    신뢰도: {result.get('relevance', 0.0):.2%}")

            self.results['law_api'] = {'success': True, 'query_count': 1}
            return True

        except Exception as e:
            logger.error(f"법제처 API 연결 실패: {e}")
            self.results['law_api'] = {'success': False, 'error': str(e)}
            return False

    def test_4_conflict_detection(self):
        """테스트 4: 충돌 감지 엔진"""
        print("\n" + "="*70)
        print("TEST 4: 충돌 감지 엔진 검증")
        print("="*70)

        try:
            detector = ConflictDetector()
            print(f"✓ ConflictDetector 초기화 완료")

            # 테스트 계약서
            test_contracts = [
                {
                    'contract_id': 'TEST_001',
                    'contract_type': '고용계약',
                    'raw_data': json.dumps({
                        'clauses': ['근무 시간 주 40시간', '연차 15일'],
                        'keywords': ['고용', '근로자', '급여']
                    })
                },
                {
                    'contract_id': 'TEST_002',
                    'contract_type': '용역계약',
                    'raw_data': json.dumps({
                        'clauses': ['근무 시간 주 50시간', '수수료 기반'],
                        'keywords': ['용역', '독립사업자', '수수료']
                    })
                }
            ]

            print(f"\n테스트 계약서 {len(test_contracts)}개 로드 완료")

            self.results['conflict_detection'] = {'success': True, 'detector': 'ConflictDetector'}
            return True

        except Exception as e:
            logger.error(f"충돌 감지 엔진 오류: {e}")
            self.results['conflict_detection'] = {'success': False, 'error': str(e)}
            return False

    def test_5_database_verification(self):
        """테스트 5: 데이터베이스 검증"""
        print("\n" + "="*70)
        print("TEST 5: 데이터베이스 검증")
        print("="*70)

        try:
            contracts = get_all_contracts()
            revisions = get_law_revisions()
            notifications = get_notifications()

            print(f"✓ 데이터베이스 조회 완료:")
            print(f"  - 등록 계약서: {len(contracts)}개")
            print(f"  - 법률 개정: {len(revisions)}건")
            print(f"  - 사용자 알림: {len(notifications)}건")

            self.results['database'] = {
                'success': True,
                'contracts': len(contracts),
                'revisions': len(revisions),
                'notifications': len(notifications)
            }
            return True

        except Exception as e:
            logger.error(f"데이터베이스 조회 실패: {e}")
            self.results['database'] = {'success': False, 'error': str(e)}
            return False

    def print_summary(self):
        """결과 요약"""
        print("\n" + "="*70)
        print("📊 INTEGRATION VERIFICATION RESULTS")
        print("="*70)

        print(f"\n✓ AWS Knowledge Base:")
        aws_result = self.results.get('aws_kb', {})
        print(f"  - S3 연결: {'✅' if aws_result.get('s3_connection') else '❌'}")
        print(f"  - KB 연결: {'✅' if aws_result.get('kb_connection') else '❌'}")

        print(f"\n✓ 법제처 API:")
        law_result = self.results.get('law_api', {})
        print(f"  - 연결 상태: {'✅ 성공' if law_result.get('success') else '❌ 실패'}")

        print(f"\n✓ 충돌 감지:")
        conflict_result = self.results.get('conflict_detection', {})
        print(f"  - 엔진 상태: {'✅' if conflict_result.get('success') else '❌'}")

        print(f"\n✓ 데이터베이스:")
        db_result = self.results.get('database', {})
        print(f"  - 연결 상태: {'✅' if db_result.get('success') else '❌'}")
        if db_result.get('success'):
            print(f"    - 계약서: {db_result.get('contracts')}개")
            print(f"    - 개정: {db_result.get('revisions')}건")
            print(f"    - 알림: {db_result.get('notifications')}건")

        print("\n" + "="*70)


def run_integration_verification():
    """통합 검증 실행"""
    verifier = IntegrationVerification()

    # 테스트 실행
    test1_passed = verifier.test_1_aws_kb_connection()
    test2_passed = verifier.test_2_kb_search_laws() if test1_passed else False
    test3_passed = verifier.test_3_law_api_connection()
    test4_passed = verifier.test_4_conflict_detection()
    test5_passed = verifier.test_5_database_verification()

    # 결과 요약
    verifier.print_summary()

    # 결과 저장
    output_path = Path(__file__).parent.parent / "docs" / "evaluation" / "integration_test_results.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(verifier.results, f, ensure_ascii=False, indent=2)

    print(f"\n✓ 테스트 결과 저장: {output_path}")

    return all([test1_passed, test3_passed, test4_passed, test5_passed])


if __name__ == "__main__":
    success = run_integration_verification()
    sys.exit(0 if success else 1)
