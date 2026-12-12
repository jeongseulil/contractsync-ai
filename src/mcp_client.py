"""
MCP Client - 웹사이트에서 MCP 서버와 통신
"""

import requests
import json
from typing import Dict, List, Any, Optional, Tuple
import streamlit as st

class MCPClient:
    """MCP 서버 클라이언트"""

    def __init__(self, host: str = "localhost", port: int = 8001):
        self.host = host
        self.port = port
        self.base_url = f"http://{host}:{port}"
        self.connected = False

    def set_connection(self, host: str, port: int):
        """연결 정보 변경"""
        self.host = host
        self.port = port
        self.base_url = f"http://{host}:{port}"
        self.connected = False

    def test_connection(self) -> Tuple[bool, str]:
        """MCP 서버 연결 테스트"""
        try:
            response = requests.get(f"{self.base_url}/health", timeout=5)
            if response.status_code == 200:
                self.connected = True
                return True, "✓ MCP 서버에 연결되었습니다."
            else:
                return False, f"✗ MCP 서버 응답 오류: {response.status_code}"
        except requests.exceptions.ConnectionError:
            return False, f"✗ {self.host}:{self.port}에 연결할 수 없습니다."
        except requests.exceptions.Timeout:
            return False, f"✗ 연결 시간 초과 ({self.host}:{self.port})"
        except Exception as e:
            return False, f"✗ 오류: {str(e)}"

    def disconnect(self):
        """연결 해제"""
        self.connected = False

    def get_tools(self) -> Tuple[bool, List[Dict], str]:
        """사용 가능한 Tool 목록 조회"""
        if not self.connected:
            return False, [], "MCP 서버에 연결되지 않았습니다."

        try:
            response = requests.get(f"{self.base_url}/tools/list", timeout=5)
            if response.status_code == 200:
                data = response.json()
                return True, data.get('tools', []), "✓ Tool 목록 조회 성공"
            else:
                return False, [], f"오류: {response.status_code}"
        except Exception as e:
            return False, [], f"오류: {str(e)}"

    def call_tool(self, tool_name: str, arguments: Dict) -> Tuple[bool, Any, str]:
        """Tool 호출"""
        if not self.connected:
            return False, None, "MCP 서버에 연결되지 않았습니다."

        try:
            payload = {
                "tool": tool_name,
                "arguments": arguments
            }

            response = requests.post(
                f"{self.base_url}/tools/call",
                json=payload,
                timeout=10
            )

            if response.status_code == 200:
                result = response.json()
                return True, result, "✓ Tool 호출 성공"
            else:
                return False, None, f"오류: {response.status_code}"

        except requests.exceptions.Timeout:
            return False, None, "요청 시간 초과"
        except Exception as e:
            return False, None, f"오류: {str(e)}"

    # ==================== 편의 메서드 ====================

    def parse_contract(self, file_path: str) -> Tuple[bool, Any, str]:
        """계약서 정보 추출"""
        return self.call_tool("parse_contract", {"file_path": file_path})

    def register_contract(self, contract_id: str, contract_data: Dict) -> Tuple[bool, Any, str]:
        """계약서 등록"""
        return self.call_tool("register_contract", {
            "contract_id": contract_id,
            "contract_data": contract_data
        })

    def detect_conflicts(self, contract_a_id: str, contract_b_id: str) -> Tuple[bool, Any, str]:
        """충돌 탐지"""
        return self.call_tool("detect_conflicts", {
            "contract_a_id": contract_a_id,
            "contract_b_id": contract_b_id
        })

    def build_contract_graph(self, contract_ids: List[str] = None) -> Tuple[bool, Any, str]:
        """계약 관계 그래프"""
        return self.call_tool("build_contract_graph", {
            "contract_ids": contract_ids or []
        })

    def simulate_new_contract(self, new_contract: Dict, contract_ids: List[str] = None) -> Tuple[bool, Any, str]:
        """신규 계약 시뮬레이션"""
        return self.call_tool("simulate_new_contract", {
            "new_contract": new_contract,
            "existing_contract_ids": contract_ids or []
        })

    def search_law(self, query: str) -> Tuple[bool, Any, str]:
        """법률 검색"""
        return self.call_tool("search_contract_law", {"query": query})

    def check_law_updates(self, law_name: str = "all") -> Tuple[bool, Any, str]:
        """법률 개정 확인"""
        return self.call_tool("check_law_updates", {"law_name": law_name})

    def sync_kb(self) -> Tuple[bool, Any, str]:
        """Knowledge Base 동기화"""
        return self.call_tool("sync_knowledge_base", {})

    def revalidate_contracts(self, contract_ids: List[str] = None) -> Tuple[bool, Any, str]:
        """계약서 재검증"""
        return self.call_tool("revalidate_contracts", {
            "contract_ids": contract_ids or []
        })

    def generate_report(self, contract_ids: List[str] = None) -> Tuple[bool, Any, str]:
        """보고서 생성"""
        return self.call_tool("generate_report", {
            "contract_ids": contract_ids or []
        })


def get_mcp_client() -> MCPClient:
    """Streamlit 세션에서 MCP Client 반환"""
    if 'mcp_client' not in st.session_state:
        st.session_state.mcp_client = MCPClient()

    return st.session_state.mcp_client
