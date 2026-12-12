"""
법률 개정 자동 감시 모듈
APScheduler를 활용한 주기적 법률 개정 확인 및 계약서 재검증
"""
import json
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)

class LawMonitor:
    """법률 개정 감시 엔진"""

    def __init__(self, law_api=None, db_path: str = None):
        self.law_api = law_api
        self.db_path = db_path or "/home/ec2-user/contractsync-ai/data/law_history.json"
        self.history_file = Path(self.db_path)
        self.history_file.parent.mkdir(parents=True, exist_ok=True)
        self.laws_to_monitor = [
            "민법",
            "근로기준법",
            "저작권법",
            "약관의 규제에 관한 법률",
            "부정경쟁방지 및 영업비밀보호법"
        ]

    def _load_history(self) -> Dict:
        """법률 개정 이력 로드"""
        if not self.history_file.exists():
            return {}
        try:
            with open(self.history_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}

    def _save_history(self, history: Dict):
        """법률 개정 이력 저장"""
        try:
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(history, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"법률 이력 저장 실패: {e}")

    def _get_law_hash(self, law_data: Dict) -> str:
        """법률 데이터의 해시값 생성"""
        content = f"{law_data.get('title', '')}{law_data.get('content', '')}{law_data.get('prom_date', '')}"
        return hashlib.md5(content.encode()).hexdigest()

    def check_law_updates(self) -> Dict:
        """모든 감시 대상 법률 개정 확인"""
        if not self.law_api:
            logger.warning("법제처 API 미설정")
            return {}

        history = self._load_history()
        updates = {}

        for law_name in self.laws_to_monitor:
            try:
                # 법제처 API에서 최신 법률 조회
                law_data = self.law_api.search_law(law_name)

                if not law_data:
                    logger.info(f"{law_name}: 조회 불가")
                    continue

                current_hash = self._get_law_hash(law_data)
                prev_hash = history.get(law_name, {}).get('hash')

                if prev_hash and current_hash != prev_hash:
                    # 법률 변경 감지
                    updates[law_name] = {
                        'status': 'updated',
                        'previous_prom_date': history[law_name].get('prom_date'),
                        'current_prom_date': law_data.get('prom_date'),
                        'title': law_data.get('title'),
                        'timestamp': datetime.now().isoformat(),
                        'changes_detected': True
                    }

                    # 이력 업데이트
                    history[law_name] = {
                        'hash': current_hash,
                        'title': law_data.get('title'),
                        'prom_date': law_data.get('prom_date'),
                        'last_checked': datetime.now().isoformat()
                    }

                elif not prev_hash:
                    # 처음 등록
                    history[law_name] = {
                        'hash': current_hash,
                        'title': law_data.get('title'),
                        'prom_date': law_data.get('prom_date'),
                        'last_checked': datetime.now().isoformat()
                    }

                    updates[law_name] = {
                        'status': 'registered',
                        'title': law_data.get('title'),
                        'prom_date': law_data.get('prom_date'),
                        'timestamp': datetime.now().isoformat()
                    }

            except Exception as e:
                logger.error(f"{law_name} 감시 오류: {e}")

        # 이력 저장
        self._save_history(history)

        return updates

    def get_law_history(self, law_name: Optional[str] = None) -> Dict:
        """법률 개정 이력 조회"""
        history = self._load_history()

        if law_name:
            return history.get(law_name, {})
        return history

    def mark_contract_reviewed(self, contract_id: str, law_updates: Dict):
        """계약서 재검증 완료 표시"""
        history = self._load_history()

        if 'contracts_reviewed' not in history:
            history['contracts_reviewed'] = {}

        history['contracts_reviewed'][contract_id] = {
            'reviewed_at': datetime.now().isoformat(),
            'laws_reviewed': list(law_updates.keys()),
            'status': 'reviewed'
        }

        self._save_history(history)

    def get_affected_contracts(self, law_name: str, contracts: List[Dict]) -> List[str]:
        """변경된 법률과 관련된 계약서 목록 반환"""
        # 간단한 키워드 매칭 (실제로는 더 정교한 로직 필요)
        affected = []

        law_to_keywords = {
            '민법': ['계약', '권리', '의무', '책임'],
            '근로기준법': ['근로', '근무', '업무', '휴가', '시간'],
            '저작권법': ['저작권', '지식재산권', 'IP', '소스코드'],
            '약관의 규제에 관한 법률': ['약관', '계약조건'],
            '부정경쟁방지 및 영업비밀보호법': ['영업비밀', '비밀', '정보보호']
        }

        keywords = law_to_keywords.get(law_name, [])

        for contract in contracts:
            contract_text = str(contract.get('raw_data', {}).get('content', '')).lower()

            for keyword in keywords:
                if keyword.lower() in contract_text:
                    affected.append(contract.get('contract_id'))
                    break

        return affected

    def should_revalidate(self, contract_id: str, law_updates: Dict) -> bool:
        """계약서 재검증 필요 여부 판단"""
        # 모든 계약서에 대해 재검증 필요 (보수적 접근)
        return bool(law_updates)

class LawUpdateNotifier:
    """법률 개정 알림 기능"""

    def __init__(self):
        self.notifications = []

    def add_notification(self, law_name: str, update_info: Dict):
        """알림 추가"""
        self.notifications.append({
            'law_name': law_name,
            'update_info': update_info,
            'timestamp': datetime.now().isoformat(),
            'read': False
        })

    def get_unread_notifications(self) -> List[Dict]:
        """읽지 않은 알림 조회"""
        return [n for n in self.notifications if not n['read']]

    def mark_as_read(self, index: int):
        """알림 읽음 표시"""
        if 0 <= index < len(self.notifications):
            self.notifications[index]['read'] = True

    def clear_notifications(self):
        """모든 알림 초기화"""
        self.notifications = []
