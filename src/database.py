import sqlite3
import json
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

DB_PATH = Path("/home/ec2-user/contractsync-ai/data/contracts.db")
MAX_CONTRACTS = 3

def init_database():
    """데이터베이스 초기화"""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 계약서 테이블
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS contracts (
            contract_id TEXT PRIMARY KEY,
            file_name TEXT NOT NULL,
            file_path TEXT,
            file_hash TEXT,
            contract_type TEXT,
            party_name TEXT,
            party_role TEXT,
            amount INTEGER,
            start_date TEXT,
            end_date TEXT,
            working_hours_per_week INTEGER,
            vacation_days INTEGER,
            security_required BOOLEAN,
            ip_ownership TEXT,
            raw_data JSON,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 충돌 테이블
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conflicts (
            conflict_id TEXT PRIMARY KEY,
            contract_a_id TEXT NOT NULL,
            contract_b_id TEXT NOT NULL,
            conflict_type TEXT NOT NULL,
            severity TEXT,
            description TEXT,
            detail JSON,
            detected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            resolved BOOLEAN DEFAULT FALSE,
            FOREIGN KEY(contract_a_id) REFERENCES contracts(contract_id),
            FOREIGN KEY(contract_b_id) REFERENCES contracts(contract_id)
        )
    """)

    # 분석 이력 테이블
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS analysis_history (
            analysis_id TEXT PRIMARY KEY,
            contracts_json TEXT,
            result_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 보고서 테이블 (캐싱)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            report_id TEXT PRIMARY KEY,
            contract_ids TEXT,
            report_type TEXT,
            pdf_data BLOB,
            html_data TEXT,
            json_data TEXT,
            status TEXT DEFAULT 'completed',
            error_message TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP
        )
    """)

    # 법률 감시 테이블
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS law_monitor (
            law_id TEXT PRIMARY KEY,
            law_name TEXT NOT NULL,
            law_type TEXT,
            current_version TEXT,
            promulgate_date TEXT,
            enactment_date TEXT,
            status TEXT DEFAULT 'current',
            last_checked_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 법률 개정 이력 테이블
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS law_revision_history (
            revision_id TEXT PRIMARY KEY,
            law_id TEXT NOT NULL,
            revision_date TEXT,
            prev_version TEXT,
            new_version TEXT,
            prev_content TEXT,
            new_content TEXT,
            changed_articles TEXT,
            detection_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_checked_at TIMESTAMP,
            processed BOOLEAN DEFAULT FALSE,
            processing_status TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(law_id) REFERENCES law_monitor(law_id)
        )
    """)

    # 법률-계약서 영향 분석 테이블
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS law_contract_impact (
            impact_id TEXT PRIMARY KEY,
            revision_id TEXT NOT NULL,
            contract_id TEXT NOT NULL,
            impact_level TEXT,
            affected_clauses TEXT,
            description TEXT,
            recommendation TEXT,
            analysis_status TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(revision_id) REFERENCES law_revision_history(revision_id),
            FOREIGN KEY(contract_id) REFERENCES contracts(contract_id)
        )
    """)

    # 사용자 알림 테이블
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            notification_id TEXT PRIMARY KEY,
            notification_type TEXT,
            title TEXT,
            message TEXT,
            related_law_id TEXT,
            related_contract_id TEXT,
            status TEXT DEFAULT 'unread',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            read_at TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()

def check_duplicate(file_hash: str) -> Optional[str]:
    """중복 파일 검사 (SHA-256 해시)"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT contract_id FROM contracts WHERE file_hash = ?", (file_hash,))
        result = cursor.fetchone()
        return result[0] if result else None
    finally:
        conn.close()

def can_save_contract() -> Tuple[bool, str]:
    """계약서 저장 가능 여부 확인"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT COUNT(*) FROM contracts")
        count = cursor.fetchone()[0]

        if count >= MAX_CONTRACTS:
            return False, f"최대 {MAX_CONTRACTS}개까지 등록 가능합니다. 현재: {count}개"

        return True, ""
    finally:
        conn.close()

def save_contract(contract_id: str, contract_data: Dict, file_hash: str = None) -> Tuple[bool, str]:
    """계약서 저장 (등록 개수 제한 적용)"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        # 활성 계약서 개수 확인 (대소문자 구분 없이)
        cursor.execute("""
            SELECT COUNT(*) FROM contracts
            WHERE contract_id NOT LIKE '%TEST_%' AND contract_id NOT LIKE 'test_%'
        """)
        active_count = cursor.fetchone()[0]

        if active_count >= MAX_CONTRACTS:
            return False, f"최대 {MAX_CONTRACTS}개까지 등록 가능합니다. ({active_count}개 등록됨)"

        # 중복 검사 (모든 계약서 대상)
        if file_hash:
            cursor.execute("SELECT contract_id FROM contracts WHERE file_hash = ?", (file_hash,))
            existing = cursor.fetchone()
            if existing:
                return False, f"동일한 파일이 이미 등록되어 있습니다. (ID: {existing[0]})"

        cursor.execute("""
            INSERT OR REPLACE INTO contracts
            (contract_id, file_name, file_path, file_hash, contract_type, party_name, party_role,
             amount, start_date, end_date, working_hours_per_week, vacation_days,
             security_required, ip_ownership, raw_data, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            contract_id,
            contract_data.get('file_name'),
            contract_data.get('file_path'),
            file_hash,
            contract_data.get('contract_type'),
            contract_data.get('party_name'),
            contract_data.get('party_role'),
            contract_data.get('amount'),
            contract_data.get('start_date'),
            contract_data.get('end_date'),
            contract_data.get('working_hours_per_week'),
            contract_data.get('vacation_days'),
            contract_data.get('security_required'),
            contract_data.get('ip_ownership'),
            json.dumps(contract_data.get('raw_data', {}), ensure_ascii=False),
            datetime.now().isoformat()
        ))

        conn.commit()
        return True, "저장 완료"
    except Exception as e:
        return False, f"계약서 저장 실패: {str(e)}"
    finally:
        conn.close()

def get_contract(contract_id: str) -> Optional[Dict]:
    """계약서 조회"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT * FROM contracts WHERE contract_id = ?", (contract_id,))
        row = cursor.fetchone()

        if row:
            return dict(row)
        return None
    finally:
        conn.close()

def get_all_contracts() -> List[Dict]:
    """활성 계약서만 조회 (TEST_ 제외, 최대 3개)

    활성 계약서: TEST_로 시작하지 않는 계약서만 포함
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        # 활성 계약서 (TEST_로 시작하지 않는 것)
        cursor.execute("""
            SELECT * FROM contracts
            WHERE contract_id NOT LIKE 'TEST_%'
            ORDER BY created_at DESC
            LIMIT ?
        """, (MAX_CONTRACTS,))
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()

def get_all_contracts_including_test() -> List[Dict]:
    """모든 계약서 조회 (TEST 포함, 개발/테스트용)"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT * FROM contracts ORDER BY created_at DESC")
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()

def delete_contract(contract_id: str) -> Tuple[bool, str]:
    """계약서 삭제 (파일 및 DB 정보 모두 삭제)"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        # 계약서 정보 조회 (파일 경로 확인)
        cursor.execute("SELECT file_path FROM contracts WHERE contract_id = ?", (contract_id,))
        result = cursor.fetchone()

        if not result:
            return False, "계약서를 찾을 수 없습니다."

        file_path = result[0]

        # 파일 삭제 (경로 검증)
        if file_path:
            path = Path(file_path)
            # 프로젝트 디렉터리 내 파일만 삭제 (보안)
            if path.exists() and str(path).startswith('/home/ec2-user/contractsync-ai/data/uploads'):
                try:
                    path.unlink()
                except Exception as e:
                    print(f"파일 삭제 실패: {e}")

        # DB에서 삭제
        cursor.execute("DELETE FROM contracts WHERE contract_id = ?", (contract_id,))
        cursor.execute("DELETE FROM conflicts WHERE contract_a_id = ? OR contract_b_id = ?", (contract_id, contract_id))

        conn.commit()
        return True, "삭제 완료"
    except Exception as e:
        return False, f"삭제 실패: {str(e)}"
    finally:
        conn.close()

def save_conflict(conflict_id: str, contract_a_id: str, contract_b_id: str,
                 conflict_type: str, severity: str, description: str, detail: Dict = None) -> bool:
    """충돌 저장"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT OR REPLACE INTO conflicts
            (conflict_id, contract_a_id, contract_b_id, conflict_type, severity, description, detail)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            conflict_id,
            contract_a_id,
            contract_b_id,
            conflict_type,
            severity,
            description,
            json.dumps(detail or {}, ensure_ascii=False)
        ))

        conn.commit()
        return True
    except Exception as e:
        print(f"❌ 충돌 저장 실패: {e}")
        return False
    finally:
        conn.close()

def get_conflicts(contract_a_id: str = None, contract_b_id: str = None) -> List[Dict]:
    """충돌 조회"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        if contract_a_id and contract_b_id:
            cursor.execute("""
                SELECT * FROM conflicts
                WHERE (contract_a_id = ? AND contract_b_id = ?)
                   OR (contract_a_id = ? AND contract_b_id = ?)
                ORDER BY detected_at DESC
            """, (contract_a_id, contract_b_id, contract_b_id, contract_a_id))
        else:
            cursor.execute("SELECT * FROM conflicts ORDER BY detected_at DESC")

        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()

def clear_conflicts_for_pair(contract_a_id: str, contract_b_id: str) -> bool:
    """계약서 쌍의 기존 충돌 삭제"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute("""
            DELETE FROM conflicts
            WHERE (contract_a_id = ? AND contract_b_id = ?)
               OR (contract_a_id = ? AND contract_b_id = ?)
        """, (contract_a_id, contract_b_id, contract_b_id, contract_a_id))

        conn.commit()
        return True
    except Exception as e:
        print(f"❌ 충돌 삭제 실패: {e}")
        return False
    finally:
        conn.close()

def get_contract_count() -> int:
    """등록된 계약서 수"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT COUNT(*) FROM contracts")
        count = cursor.fetchone()[0]
        return count
    finally:
        conn.close()

def clear_all_data() -> bool:
    """모든 데이터 삭제 (테스트용)"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute("DELETE FROM conflicts")
        cursor.execute("DELETE FROM contracts")
        cursor.execute("DELETE FROM analysis_history")
        conn.commit()
        return True
    except Exception as e:
        print(f"❌ 데이터 삭제 실패: {e}")
        return False
    finally:
        conn.close()

# ============ 법률 감시 관련 함수 ============

def save_law_monitor(law_id: str, law_name: str, law_type: str,
                    version: str, promulgate_date: str, enactment_date: str) -> bool:
    """법률 감시 등록"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT OR REPLACE INTO law_monitor
            (law_id, law_name, law_type, current_version, promulgate_date, enactment_date, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (law_id, law_name, law_type, version, promulgate_date, enactment_date))

        conn.commit()
        return True
    except Exception as e:
        print(f"❌ 법률 감시 저장 실패: {e}")
        return False
    finally:
        conn.close()

def get_law_monitor(law_id: str = None) -> List[Dict]:
    """법률 감시 조회"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        if law_id:
            cursor.execute("SELECT * FROM law_monitor WHERE law_id = ?", (law_id,))
        else:
            cursor.execute("SELECT * FROM law_monitor ORDER BY updated_at DESC")

        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()

def save_law_revision(revision_id: str, law_id: str, revision_date: str,
                     prev_version: str, new_version: str,
                     prev_content: str, new_content: str, changed_articles: str) -> bool:
    """법률 개정 이력 저장"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO law_revision_history
            (revision_id, law_id, revision_date, prev_version, new_version,
             prev_content, new_content, changed_articles, last_checked_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (revision_id, law_id, revision_date, prev_version, new_version,
              prev_content, new_content, changed_articles))

        conn.commit()
        return True
    except Exception as e:
        print(f"❌ 법률 개정 이력 저장 실패: {e}")
        return False
    finally:
        conn.close()

def get_law_revisions(law_id: str = None, processed: bool = None) -> List[Dict]:
    """법률 개정 이력 조회"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        if law_id and processed is not None:
            cursor.execute("""
                SELECT * FROM law_revision_history
                WHERE law_id = ? AND processed = ?
                ORDER BY detection_time DESC
            """, (law_id, processed))
        elif law_id:
            cursor.execute("""
                SELECT * FROM law_revision_history
                WHERE law_id = ?
                ORDER BY detection_time DESC
            """, (law_id,))
        else:
            cursor.execute("SELECT * FROM law_revision_history ORDER BY detection_time DESC")

        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()

def save_law_contract_impact(impact_id: str, revision_id: str, contract_id: str,
                           impact_level: str, affected_clauses: str,
                           description: str, recommendation: str) -> bool:
    """법률-계약서 영향 분석 저장"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO law_contract_impact
            (impact_id, revision_id, contract_id, impact_level, affected_clauses,
             description, recommendation, analysis_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')
        """, (impact_id, revision_id, contract_id, impact_level, affected_clauses,
              description, recommendation))

        conn.commit()
        return True
    except Exception as e:
        print(f"❌ 영향 분석 저장 실패: {e}")
        return False
    finally:
        conn.close()

def get_law_contract_impacts(revision_id: str = None, contract_id: str = None) -> List[Dict]:
    """법률-계약서 영향 조회"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        if revision_id:
            cursor.execute("""
                SELECT * FROM law_contract_impact
                WHERE revision_id = ?
                ORDER BY created_at DESC
            """, (revision_id,))
        elif contract_id:
            cursor.execute("""
                SELECT * FROM law_contract_impact
                WHERE contract_id = ?
                ORDER BY created_at DESC
            """, (contract_id,))
        else:
            cursor.execute("SELECT * FROM law_contract_impact ORDER BY created_at DESC")

        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()

def save_notification(notification_id: str, notification_type: str, title: str,
                     message: str, related_law_id: str = None,
                     related_contract_id: str = None) -> bool:
    """사용자 알림 저장"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO notifications
            (notification_id, notification_type, title, message,
             related_law_id, related_contract_id, status)
            VALUES (?, ?, ?, ?, ?, ?, 'unread')
        """, (notification_id, notification_type, title, message,
              related_law_id, related_contract_id))

        conn.commit()
        return True
    except Exception as e:
        print(f"❌ 알림 저장 실패: {e}")
        return False
    finally:
        conn.close()

def get_notifications(status: str = None, unread_only: bool = False) -> List[Dict]:
    """알림 조회"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        if unread_only:
            cursor.execute("SELECT * FROM notifications WHERE status = 'unread' ORDER BY created_at DESC")
        elif status:
            cursor.execute("SELECT * FROM notifications WHERE status = ? ORDER BY created_at DESC", (status,))
        else:
            cursor.execute("SELECT * FROM notifications ORDER BY created_at DESC")

        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()

def mark_notification_as_read(notification_id: str) -> bool:
    """알림 읽음 처리"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute("""
            UPDATE notifications
            SET status = 'read', read_at = CURRENT_TIMESTAMP
            WHERE notification_id = ?
        """, (notification_id,))

        conn.commit()
        return True
    except Exception as e:
        print(f"❌ 알림 업데이트 실패: {e}")
        return False
    finally:
        conn.close()

def save_report(report_id: str, contract_ids: List[str], report_type: str, 
                pdf_data: Optional[bytes] = None, html_data: Optional[str] = None, 
                json_data: Optional[str] = None, error_message: Optional[str] = None) -> bool:
    """보고서 저장 (PDF, HTML, JSON 캐싱)"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        contract_ids_str = ",".join(contract_ids)
        status = 'failed' if error_message else 'completed'
        
        cursor.execute("""
            INSERT OR REPLACE INTO reports 
            (report_id, contract_ids, report_type, pdf_data, html_data, json_data, status, error_message, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (report_id, contract_ids_str, report_type, pdf_data, html_data, json_data, status, error_message))
        
        conn.commit()
        return True
    except Exception as e:
        print(f"❌ 보고서 저장 실패: {e}")
        return False
    finally:
        conn.close()

def get_report(contract_ids: List[str], report_type: str = 'pdf') -> Optional[Dict]:
    """저장된 보고서 조회"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    try:
        contract_ids_str = ",".join(sorted(contract_ids))
        cursor.execute("""
            SELECT * FROM reports 
            WHERE contract_ids = ? AND report_type = ? AND status = 'completed'
            ORDER BY created_at DESC LIMIT 1
        """, (contract_ids_str, report_type))
        
        row = cursor.fetchone()
        return dict(row) if row else None
    except Exception as e:
        print(f"⚠️ 보고서 조회 실패: {e}")
        return None
    finally:
        conn.close()
