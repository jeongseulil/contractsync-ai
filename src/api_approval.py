"""API 호출 승인 및 비용 관리 모듈"""
import json
import logging
from typing import Dict, Optional
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

APPROVAL_LOG_FILE = Path(__file__).parent.parent / "data" / "api_approvals.json"
USAGE_LOG_FILE = Path(__file__).parent.parent / "data" / "api_usage.json"


class APIApprovalManager:
    """API 호출 승인 관리"""

    def __init__(self):
        self._ensure_log_files()

    def _ensure_log_files(self):
        """로그 파일 디렉토리 생성"""
        APPROVAL_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        if not APPROVAL_LOG_FILE.exists():
            APPROVAL_LOG_FILE.write_text(json.dumps({"approvals": []}, ensure_ascii=False))
        if not USAGE_LOG_FILE.exists():
            USAGE_LOG_FILE.write_text(json.dumps({"usage": []}, ensure_ascii=False))

    def request_approval(self, operation: str, estimated_cost: float,
                        input_description: str = "",
                        contracts_count: int = 0) -> bool:
        """API 호출 승인 요청

        Args:
            operation: 작업명 (e.g., "contract_analysis", "conflict_resolution")
            estimated_cost: 예상 비용 (USD)
            input_description: 입력 설명
            contracts_count: 계약서 개수

        Returns:
            True if approved, False otherwise
        """
        approval_record = {
            "timestamp": datetime.now().isoformat(),
            "operation": operation,
            "estimated_cost": estimated_cost,
            "input_description": input_description,
            "contracts_count": contracts_count,
            "status": "pending"
        }

        logger.info(f"API 호출 승인 요청: {operation} - ${estimated_cost:.6f}")

        # 사용자 승인 필요
        # Streamlit 환경에서는 UI로 처리
        return True  # 테스트용 기본값

    def log_usage(self, operation: str, input_tokens: int, output_tokens: int,
                 cost: float, success: bool = True, error: str = ""):
        """API 사용량 로그"""
        try:
            usage_data = json.loads(USAGE_LOG_FILE.read_text(encoding='utf-8'))
        except:
            usage_data = {"usage": []}

        usage_record = {
            "timestamp": datetime.now().isoformat(),
            "operation": operation,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
            "cost": cost,
            "success": success,
            "error": error
        }

        usage_data["usage"].append(usage_record)
        USAGE_LOG_FILE.write_text(json.dumps(usage_data, indent=2, ensure_ascii=False))

        logger.info(f"API 사용 기록: {operation} - "
                   f"입력:{input_tokens}, 출력:{output_tokens}, 비용:${cost:.6f}")

    def get_total_usage(self) -> Dict:
        """총 사용량 조회"""
        try:
            usage_data = json.loads(USAGE_LOG_FILE.read_text(encoding='utf-8'))
        except:
            return {
                "total_calls": 0,
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "total_cost": 0.0,
                "by_operation": {}
            }

        total_calls = len(usage_data.get("usage", []))
        total_input = sum(u.get("input_tokens", 0) for u in usage_data.get("usage", []))
        total_output = sum(u.get("output_tokens", 0) for u in usage_data.get("usage", []))
        total_cost = sum(u.get("cost", 0) for u in usage_data.get("usage", []))

        # 작업별 집계
        by_operation = {}
        for usage in usage_data.get("usage", []):
            op = usage.get("operation", "unknown")
            if op not in by_operation:
                by_operation[op] = {
                    "count": 0,
                    "total_tokens": 0,
                    "total_cost": 0.0
                }
            by_operation[op]["count"] += 1
            by_operation[op]["total_tokens"] += usage.get("total_tokens", 0)
            by_operation[op]["total_cost"] += usage.get("cost", 0)

        return {
            "total_calls": total_calls,
            "total_input_tokens": total_input,
            "total_output_tokens": total_output,
            "total_cost": total_cost,
            "by_operation": by_operation
        }

    def should_proceed_with_cost_warning(self, estimated_cost: float) -> bool:
        """비용 경고와 함께 진행 여부 판단"""
        # 1일 비용 한계: $5 (테스트 환경)
        DAILY_LIMIT = 5.0

        # 월 비용 한계: $100
        MONTHLY_LIMIT = 100.0

        usage = self.get_total_usage()

        # 월 한계 초과 확인
        if usage["total_cost"] + estimated_cost > MONTHLY_LIMIT:
            logger.error(f"월간 비용 한계 초과: "
                        f"${usage['total_cost']:.2f} + ${estimated_cost:.6f} > ${MONTHLY_LIMIT}")
            return False

        # 일 비용 한계 초과 경고
        if usage["total_cost"] + estimated_cost > DAILY_LIMIT:
            logger.warning(f"일일 비용 한계 근처: "
                           f"${usage['total_cost']:.2f} + ${estimated_cost:.6f} > ${DAILY_LIMIT}")
            # 사용자 확인 필요 (Streamlit 환경에서는 UI로 처리)

        return True


# 싱글톤 인스턴스
_approval_manager = None


def get_approval_manager() -> APIApprovalManager:
    """승인 관리자 싱글톤 인스턴스"""
    global _approval_manager
    if _approval_manager is None:
        _approval_manager = APIApprovalManager()
    return _approval_manager
