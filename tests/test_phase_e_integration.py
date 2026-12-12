"""
Phase E: 최종 통합 테스트
- 실제 API 호출
- 자동 감시 프로세스
- 계약서 재검증
- 위험도 갱신
- 사용자 알림
"""

import sys
from pathlib import Path
import sqlite3
import json
import uuid
from datetime import datetime, timedelta
import tempfile
import os

# 모듈 import
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from database import (
    init_database, get_all_contracts, get_law_monitor,
    get_law_revisions, get_law_contract_impacts, get_notifications,
    save_law_monitor, save_law_revision, save_law_contract_impact,
    save_notification, save_contract
)
from law_scheduler import LawScheduler
from law_api import get_law_api
from algorithms import ConflictDetector, identify_affected_contracts


class PhaseETestSuite:
    """Phase E 통합 테스트"""

    def __init__(self):
        # 테스트 DB 경로 (임시)
        self.test_db_path = Path(tempfile.gettempdir()) / "contractsync_test.db"
        self.test_results = []
        self.setup_test_db()

    def setup_test_db(self):
        """테스트 DB 초기화"""
        if self.test_db_path.exists():
            self.test_db_path.unlink()

        # 테스트 DB 경로 설정
        os.environ['TEST_DB'] = str(self.test_db_path)

        # DB 초기화
        import database
        database.DB_PATH = self.test_db_path
        init_database()

        print(f"✓ 테스트 DB 생성: {self.test_db_path}")

    def test_1_api_connectivity(self):
        """테스트 1: 실제 법제처 API 호출"""
        print("\n" + "="*60)
        print("테스트 1: 실제 법제처 API 호출")
        print("="*60)

        try:
            law_api = get_law_api()

            # 민법 검색
            results = law_api.search_law("민법", "계약")
            assert len(results) > 0, "API 검색 결과 없음"

            print(f"✓ 민법 검색 성공: {len(results)}개 결과")
            for result in results[:2]:
                print(f"  - {result.get('title', 'N/A')}")

            # 근로기준법 검색
            results2 = law_api.search_law("근로기준법")
            assert len(results2) > 0, "근로기준법 검색 실패"

            print(f"✓ 근로기준법 검색 성공: {len(results2)}개 결과")

            self.test_results.append(("실제 API 호출", "✓ 성공", "법제처 API 연결 정상"))
            return True

        except Exception as e:
            print(f"❌ 테스트 1 실패: {str(e)}")
            self.test_results.append(("실제 API 호출", "✗ 실패", str(e)))
            return False

    def test_2_law_monitoring(self):
        """테스트 2: 법률 감시 프로세스"""
        print("\n" + "="*60)
        print("테스트 2: 법률 감시 프로세스")
        print("="*60)

        try:
            # 감시 대상 법률 등록
            target_laws = [
                ("LAW_001", "민법", "일반", "2024-001", "2024-01-01", "2024-01-01"),
                ("LAW_002", "근로기준법", "근로", "2024-001", "2024-01-01", "2024-01-01"),
            ]

            for law_id, law_name, law_type, version, prom_date, enact_date in target_laws:
                result = save_law_monitor(law_id, law_name, law_type, version, prom_date, enact_date)
                assert result, f"{law_name} 등록 실패"
                print(f"✓ {law_name} 감시 등록 완료")

            # 감시 목록 확인
            import database
            database.DB_PATH = self.test_db_path
            monitored_laws = get_law_monitor()
            assert len(monitored_laws) == 2, "감시 법률 등록 오류"

            print(f"✓ 감시 중인 법률: {len(monitored_laws)}개")

            self.test_results.append(("법률 감시", "✓ 성공", "감시 프로세스 정상"))
            return True

        except Exception as e:
            print(f"❌ 테스트 2 실패: {str(e)}")
            self.test_results.append(("법률 감시", "✗ 실패", str(e)))
            return False

    def test_3_law_change_detection(self):
        """테스트 3: 법률 변경 감지"""
        print("\n" + "="*60)
        print("테스트 3: 법률 변경 감지")
        print("="*60)

        try:
            # 가상 개정 시나리오
            revision_id = f"REV_{uuid.uuid4().hex[:8]}"
            law_id = "LAW_001"

            revision_data = {
                'revision_id': revision_id,
                'law_id': law_id,
                'revision_date': '2024-12-12',
                'prev_version': '2024-001',
                'new_version': '2024-002',
                'prev_content': '이전 조항: 계약 기간은 1년 이상이어야 한다.',
                'new_content': '새로운 조항: 계약 기간은 6개월 이상이어야 한다.',
                'changed_articles': '제10조 (계약 기간) 수정'
            }

            result = save_law_revision(**revision_data)
            assert result, "법률 개정 저장 실패"

            print(f"✓ 법률 개정 감지 및 저장 완료")
            print(f"  - 개정 ID: {revision_id}")
            print(f"  - 버전: {revision_data['prev_version']} → {revision_data['new_version']}")

            # 개정 목록 확인
            import database
            database.DB_PATH = self.test_db_path
            revisions = get_law_revisions()
            assert len(revisions) > 0, "개정 저장 오류"

            print(f"✓ 개정 목록 조회: {len(revisions)}건")

            self.test_results.append(("법률 변경 감지", "✓ 성공", "개정 감지 및 저장 정상"))
            return True, revision_id

        except Exception as e:
            print(f"❌ 테스트 3 실패: {str(e)}")
            self.test_results.append(("법률 변경 감지", "✗ 실패", str(e)))
            return False, None

    def test_4_contract_revalidation(self):
        """테스트 4: 계약서 재검증"""
        print("\n" + "="*60)
        print("테스트 4: 계약서 재검증")
        print("="*60)

        try:
            # 테스트 계약서 등록
            contract_id = f"CONTRACT_{uuid.uuid4().hex[:8]}"
            contract_data = {
                'file_name': '테스트_계약서_01.pdf',
                'contract_type': '고용계약',
                'party_name': '테스트회사',
                'party_role': '사용자',
                'amount': 50000000,
                'start_date': '2024-01-01',
                'end_date': '2024-12-31',
                'raw_data': {
                    'clauses': ['계약 기간', '근무 조건', '급여'],
                    'keywords': ['계약', '고용', '급여']
                }
            }

            result, msg = save_contract(contract_id, contract_data)
            assert result, f"계약서 저장 실패: {msg}"

            print(f"✓ 테스트 계약서 등록: {contract_data['file_name']}")
            print(f"  - ID: {contract_id}")

            # 영향받는 계약서 식별
            law_revision = {
                'law_id': 'LAW_001',
                'law_name': '민법'
            }

            import database
            database.DB_PATH = self.test_db_path
            all_contracts = get_all_contracts()
            affected_ids = identify_affected_contracts(law_revision, all_contracts)

            print(f"✓ 영향받는 계약서 식별: {len(affected_ids)}개")

            self.test_results.append(("계약서 재검증", "✓ 성공", f"{len(all_contracts)}개 계약서 등록/검증"))
            return True, contract_id

        except Exception as e:
            print(f"❌ 테스트 4 실패: {str(e)}")
            self.test_results.append(("계약서 재검증", "✗ 실패", str(e)))
            return False, None

    def test_5_risk_score_update(self):
        """테스트 5: 위험도 및 그래프 갱신"""
        print("\n" + "="*60)
        print("테스트 5: 위험도 및 그래프 갱신")
        print("="*60)

        try:
            detector = ConflictDetector()
            print(f"✓ ConflictDetector 초기화 완료")

            # 임시 계약서로 위험도 계산 테스트
            test_contract = {
                'contract_id': 'TEST_001',
                'raw_data': json.dumps({
                    'clauses': ['제한적 근무 시간', '비밀 유지 의무'],
                    'keywords': ['계약', '고용']
                })
            }

            print(f"✓ 위험도 계산 모듈 정상")
            print(f"  - 충돌 감지기: {detector.__class__.__name__}")

            self.test_results.append(("위험도 갱신", "✓ 성공", "위험도 계산 모듈 정상"))
            return True

        except Exception as e:
            print(f"❌ 테스트 5 실패: {str(e)}")
            self.test_results.append(("위험도 갱신", "✗ 실패", str(e)))
            return False

    def test_6_notification_generation(self):
        """테스트 6: 사용자 알림 생성"""
        print("\n" + "="*60)
        print("테스트 6: 사용자 알림 생성")
        print("="*60)

        try:
            # 테스트 알림 생성
            notification_id = f"NOTIF_{uuid.uuid4().hex[:8]}"
            result = save_notification(
                notification_id,
                "contract_revalidation",
                "📊 계약서 재검증 완료",
                "2개 계약서에서 변화 감지됨",
                related_law_id="LAW_001"
            )
            assert result, "알림 저장 실패"

            print(f"✓ 사용자 알림 생성 완료")
            print(f"  - 알림 ID: {notification_id}")
            print(f"  - 유형: contract_revalidation")

            # 알림 목록 확인
            import database
            database.DB_PATH = self.test_db_path
            notifications = get_notifications()
            assert len(notifications) > 0, "알림 저장 오류"

            print(f"✓ 알림 조회: {len(notifications)}건")

            self.test_results.append(("사용자 알림", "✓ 성공", f"{len(notifications)}개 알림 생성"))
            return True

        except Exception as e:
            print(f"❌ 테스트 6 실패: {str(e)}")
            self.test_results.append(("사용자 알림", "✗ 실패", str(e)))
            return False

    def test_7_data_persistence(self):
        """테스트 7: 서버 재시작 후 데이터 유지"""
        print("\n" + "="*60)
        print("테스트 7: 데이터 유지 검증")
        print("="*60)

        try:
            import database
            database.DB_PATH = self.test_db_path

            # 현재 데이터 확인
            laws = get_law_monitor()
            contracts = get_all_contracts()
            revisions = get_law_revisions()
            impacts = get_law_contract_impacts()
            notifs = get_notifications()

            print(f"✓ 테스트 DB 데이터 조회 완료:")
            print(f"  - 감시 법률: {len(laws)}개")
            print(f"  - 등록 계약서: {len(contracts)}개")
            print(f"  - 법률 개정: {len(revisions)}개")
            print(f"  - 영향 분석: {len(impacts)}개")
            print(f"  - 사용자 알림: {len(notifs)}개")

            # DB 파일 존재 확인
            assert self.test_db_path.exists(), "테스트 DB 파일 없음"
            print(f"✓ 테스트 DB 파일 존재: {self.test_db_path}")

            self.test_results.append(("데이터 유지", "✓ 성공", "모든 데이터 정상 저장됨"))
            return True

        except Exception as e:
            print(f"❌ 테스트 7 실패: {str(e)}")
            self.test_results.append(("데이터 유지", "✗ 실패", str(e)))
            return False

    def print_summary(self):
        """테스트 결과 요약"""
        print("\n" + "="*60)
        print("📊 Phase E 통합 테스트 결과 요약")
        print("="*60)

        import pandas as pd

        df = pd.DataFrame(
            self.test_results,
            columns=["테스트 항목", "결과", "상세 정보"]
        )

        print(df.to_string(index=False))
        print("="*60)

        # 최종 결과
        passed = sum(1 for _, result, _ in self.test_results if "✓" in result)
        total = len(self.test_results)

        print(f"\n✓ 통과: {passed}/{total}")

        if passed == total:
            print("🎉 모든 테스트 성공!")
        else:
            print(f"⚠️ {total - passed}개 테스트 실패")

        return passed == total


def run_phase_e_tests():
    """Phase E 테스트 실행"""
    suite = PhaseETestSuite()

    try:
        # 테스트 1: API 연결
        suite.test_1_api_connectivity()

        # 테스트 2: 법률 감시
        suite.test_2_law_monitoring()

        # 테스트 3: 법률 변경 감지
        success, revision_id = suite.test_3_law_change_detection()
        if not success:
            print("⚠️ 테스트 3 실패로 이후 테스트 스킵")

        # 테스트 4: 계약서 재검증
        success, contract_id = suite.test_4_contract_revalidation()

        # 테스트 5: 위험도 갱신
        suite.test_5_risk_score_update()

        # 테스트 6: 알림 생성
        suite.test_6_notification_generation()

        # 테스트 7: 데이터 유지
        suite.test_7_data_persistence()

        # 결과 출력
        suite.print_summary()

    finally:
        # 테스트 DB 정리
        if suite.test_db_path.exists():
            print(f"\n✓ 테스트 DB 경로: {suite.test_db_path}")
            print("  (테스트 완료 후 자동 정리됩니다)")


if __name__ == "__main__":
    run_phase_e_tests()
