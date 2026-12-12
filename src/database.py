import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

DB_PATH = Path("/home/ec2-user/contractsync-ai/data/contracts.db")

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

    conn.commit()
    conn.close()

def save_contract(contract_id: str, contract_data: Dict) -> bool:
    """계약서 저장"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT OR REPLACE INTO contracts
            (contract_id, file_name, file_path, contract_type, party_name, party_role,
             amount, start_date, end_date, working_hours_per_week, vacation_days,
             security_required, ip_ownership, raw_data, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            contract_id,
            contract_data.get('file_name'),
            contract_data.get('file_path'),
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
        return True
    except Exception as e:
        print(f"❌ 계약서 저장 실패: {e}")
        return False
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
    """모든 계약서 조회"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT * FROM contracts ORDER BY created_at DESC")
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()

def delete_contract(contract_id: str) -> bool:
    """계약서 삭제"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute("DELETE FROM contracts WHERE contract_id = ?", (contract_id,))
        cursor.execute("DELETE FROM conflicts WHERE contract_a_id = ? OR contract_b_id = ?", (contract_id, contract_id))
        conn.commit()
        return True
    except Exception as e:
        print(f"❌ 계약서 삭제 실패: {e}")
        return False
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
