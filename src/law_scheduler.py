"""법률 개정 자동 감시 스케줄러"""
import schedule
import time
import threading
import json
import uuid
from datetime import datetime
from typing import List, Dict
import logging

from database import (
    save_law_monitor, get_law_monitor, save_law_revision,
    get_law_revisions, save_notification, save_law_contract_impact,
    get_all_contracts
)
from law_api import get_law_api
from algorithms import (
    identify_affected_contracts, batch_revalidate_contracts,
    analyze_law_contract_impact, ConflictDetector
)

# 로깅 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 감시 대상 법률 (5개)
TARGET_LAWS = [
    {"id": "민법", "name": "민법", "type": "민법"},
    {"id": "근로기준법", "name": "근로기준법", "type": "근로법"},
    {"id": "저작권법", "name": "저작권법", "type": "지적재산권법"},
    {"id": "약관규제법", "name": "약관의 규제에 관한 법률", "type": "소비자보호법"},
    {"id": "부정경쟁법", "name": "부정경쟁방지 및 영업비밀보호에 관한 법률", "type": "지식재산권법"}
]

class LawScheduler:
    """법률 감시 스케줄러"""

    def __init__(self):
        self.is_running = False
        self.scheduler_thread = None
        self.law_api = get_law_api()
        self.revision_cache = {}  # 중복 감지 방지

    def start(self):
        """스케줄러 시작"""
        if self.is_running:
            logger.warning("스케줄러가 이미 실행 중입니다")
            return

        self.is_running = True
        self.scheduler_thread = threading.Thread(daemon=True, target=self._run_scheduler)
        self.scheduler_thread.start()
        logger.info("✓ 법률 감시 스케줄러 시작")

        # 초기 조회 (기준 데이터 저장)
        self.initialize_laws()

    def stop(self):
        """스케줄러 중지"""
        self.is_running = False
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5)
        logger.info("법률 감시 스케줄러 중지")

    def _run_scheduler(self):
        """스케줄러 실행 루프"""
        # 24시간마다 법률 조회
        schedule.every(24).hours.do(self.check_all_laws)

        # 초기 실행 (바로)
        schedule.every(2).seconds.do(self.check_all_laws).tag('initial')

        while self.is_running:
            try:
                schedule.run_pending()
                time.sleep(1)
            except Exception as e:
                logger.error(f"스케줄러 오류: {e}")
                time.sleep(5)

    def initialize_laws(self):
        """초기 법률 데이터 저장"""
        for law in TARGET_LAWS:
            try:
                # 현재 법률 정보 조회
                result = self.law_api.search_law(law['name'])

                if result and result.get('status') == 'success':
                    laws_data = result.get('laws', [])
                    if laws_data:
                        law_info = laws_data[0]
                        version = law_info.get('version', 'unknown')
                        enactment_date = law_info.get('enactment_date', 'unknown')
                        promulgate_date = law_info.get('promulgate_date', 'unknown')

                        # DB에 저장
                        save_law_monitor(
                            law_id=law['id'],
                            law_name=law['name'],
                            law_type=law['type'],
                            version=version,
                            promulgate_date=promulgate_date,
                            enactment_date=enactment_date
                        )

                        logger.info(f"✓ {law['name']} 초기 등록: v{version}")

            except Exception as e:
                logger.error(f"❌ {law['name']} 초기화 실패: {e}")

    def check_all_laws(self):
        """모든 대상 법률 조회 및 변경 감지"""
        logger.info("🔍 법률 개정 감시 시작...")

        for law in TARGET_LAWS:
            try:
                self.check_law(law)
            except Exception as e:
                logger.error(f"❌ {law['name']} 조회 실패: {e}")

    def check_law(self, law: Dict):
        """개별 법률 조회 및 변경 감지"""
        try:
            # 법제처 API 조회
            result = self.law_api.search_law(law['name'])

            if result and result.get('status') == 'success':
                laws_data = result.get('laws', [])
                if not laws_data:
                    return

                law_info = laws_data[0]
                new_version = law_info.get('version', 'unknown')
                new_content = json.dumps(law_info, ensure_ascii=False)

                # 기존 데이터 조회
                existing = get_law_monitor(law['id'])

                if existing:
                    existing_law = existing[0]
                    old_version = existing_law.get('current_version', 'unknown')

                    # 버전 비교
                    if new_version != old_version:
                        self._handle_revision(law, existing_law, new_version, new_content)
                else:
                    # 초기 저장
                    save_law_monitor(
                        law_id=law['id'],
                        law_name=law['name'],
                        law_type=law['type'],
                        version=new_version,
                        promulgate_date=law_info.get('promulgate_date', 'unknown'),
                        enactment_date=law_info.get('enactment_date', 'unknown')
                    )

        except Exception as e:
            logger.error(f"❌ {law['name']} 조회 오류: {e}")

    def _handle_revision(self, law: Dict, existing_law: Dict, new_version: str, new_content: str):
        """법률 개정 처리"""
        revision_id = f"REV_{uuid.uuid4().hex[:8]}"
        old_version = existing_law.get('current_version', 'unknown')

        # 중복 감지 (같은 개정을 중복 등록하지 않도록)
        cache_key = f"{law['id']}_{old_version}_{new_version}"
        if cache_key in self.revision_cache:
            logger.info(f"⊘ {law['name']} 중복 개정 감지 (무시)")
            return

        try:
            # DB에 개정 이력 저장
            save_law_revision(
                revision_id=revision_id,
                law_id=law['id'],
                revision_date=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                prev_version=old_version,
                new_version=new_version,
                prev_content=json.dumps(existing_law, ensure_ascii=False),
                new_content=new_content,
                changed_articles="분석 필요"
            )

            # 사용자 알림 저장
            save_notification(
                notification_id=f"NOTIF_{uuid.uuid4().hex[:8]}",
                notification_type="law_revision",
                title=f"🚨 {law['name']} 개정 감지",
                message=f"{old_version} → {new_version}로 개정되었습니다. 계약서 영향 분석이 필요합니다.",
                related_law_id=law['id']
            )

            # 캐시에 추가
            self.revision_cache[cache_key] = True

            # 자동 재검증 (Phase C)
            self._trigger_auto_revalidation(revision_id, law)

            logger.info(f"✓ {law['name']} 개정 감지: v{old_version} → v{new_version}")

        except Exception as e:
            logger.error(f"❌ {law['name']} 개정 처리 실패: {e}")

    def manual_check(self, law_id: str = None) -> Dict:
        """수동 법률 개정 검사"""
        logger.info("👤 수동 법률 개정 검사 시작...")

        results = {
            'checked': 0,
            'revisions_found': 0,
            'revisions': []
        }

        laws_to_check = [l for l in TARGET_LAWS if not law_id or l['id'] == law_id]

        for law in laws_to_check:
            try:
                self.check_law(law)
                results['checked'] += 1

                # 최신 개정 조회
                revisions = get_law_revisions(law['id'], processed=False)
                if revisions:
                    results['revisions_found'] += len(revisions)
                    results['revisions'].extend(revisions)

            except Exception as e:
                logger.error(f"❌ {law['name']} 수동 검사 실패: {e}")

        logger.info(f"✓ 수동 검사 완료: {results['checked']}개 법률, {results['revisions_found']}개 개정 감지")
        return results

    def _trigger_auto_revalidation(self, revision_id: str, law: Dict):
        """자동 재검증 트리거 (Phase C)"""
        try:
            logger.info(f"🔄 {law['name']} 개정에 대한 자동 재검증 시작...")

            # 모든 등록된 계약서 조회
            all_contracts = get_all_contracts()
            if not all_contracts:
                logger.info("📌 등록된 계약서가 없어 재검증 스킵")
                return

            # 영향을 받는 계약서 식별
            affected_ids = identify_affected_contracts(
                {'law_id': law['id'], 'law_name': law['name']},
                all_contracts
            )

            if not affected_ids:
                logger.info(f"📌 {law['name']} 개정에 영향을 받는 계약서 없음")
                return

            logger.info(f"📊 영향을 받는 계약서: {len(affected_ids)}개")

            # 계약서 일괄 재검증
            detector = ConflictDetector()
            revalidation_results = batch_revalidate_contracts(affected_ids, detector, all_contracts)

            # 영향 분석
            affected_contracts = [c for c in all_contracts if c.get('contract_id') in affected_ids]
            impacts = analyze_law_contract_impact(
                {'law_id': law['id'], 'law_name': law['name']},
                affected_contracts
            )

            # 영향 분석 결과 DB 저장
            for impact in impacts:
                save_law_contract_impact(
                    impact_id=f"IMPACT_{uuid.uuid4().hex[:8]}",
                    revision_id=revision_id,
                    contract_id=impact['contract_id'],
                    impact_level=impact['impact_level'],
                    affected_clauses="분석 필요",
                    description=impact['description'],
                    recommendation=impact['recommendation']
                )

            # 재검증 결과 알림
            if revalidation_results['with_changes'] > 0:
                save_notification(
                    notification_id=f"NOTIF_{uuid.uuid4().hex[:8]}",
                    notification_type="contract_revalidation",
                    title=f"📊 {len(affected_ids)}개 계약서 재검증 완료",
                    message=f"{revalidation_results['with_changes']}개 계약서에서 변화 감지됨",
                    related_law_id=law['id']
                )

            logger.info(f"✓ 자동 재검증 완료: {revalidation_results['with_changes']}개 계약서 변화 감지")

        except Exception as e:
            logger.error(f"❌ 자동 재검증 실패: {e}")

    def get_status(self) -> Dict:
        """스케줄러 상태 반환"""
        return {
            'is_running': self.is_running,
            'target_laws': len(TARGET_LAWS),
            'laws': [
                {
                    'id': law['id'],
                    'name': law['name'],
                    'type': law['type'],
                    'monitoring': True
                }
                for law in TARGET_LAWS
            ]
        }

# 전역 스케줄러 인스턴스
_scheduler = None

def get_scheduler() -> LawScheduler:
    """스케줄러 인스턴스 반환"""
    global _scheduler
    if _scheduler is None:
        _scheduler = LawScheduler()
    return _scheduler

def start_law_scheduler():
    """법률 감시 스케줄러 시작"""
    scheduler = get_scheduler()
    scheduler.start()

def stop_law_scheduler():
    """법률 감시 스케줄러 중지"""
    scheduler = get_scheduler()
    scheduler.stop()
