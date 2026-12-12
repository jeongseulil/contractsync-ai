"""
법제처 OPEN API를 통한 법령 정보 조회
API 문서: https://www.open.go.kr/portal/guide/devGuideView.do?infId=OC_SVC_LAW_INFO
"""

import os
import requests
from typing import Dict, List, Optional
from datetime import datetime
import xml.etree.ElementTree as ET

LAW_API_OC = os.getenv("LAW_API_OC", "")
LAW_API_BASE_URL = "https://www.law.go.kr/api/view"

class LawAPIClient:
    """법제처 OPEN API 클라이언트"""

    def __init__(self):
        self.api_key = LAW_API_OC
        self.base_url = LAW_API_BASE_URL

    def search_law(self, law_name: str, keyword: str = "") -> List[Dict]:
        """
        법령 검색

        Args:
            law_name: 법령명 (예: "민법", "근로기준법")
            keyword: 추가 검색 키워드 (조항 번호 등)

        Returns:
            검색 결과 리스트
        """
        try:
            # API 호출
            query = f"{law_name} {keyword}".strip()

            # 주요 법령 ID 매핑
            law_ids = {
                "민법": "10000",
                "근로기준법": "13735",
                "저작권법": "14433",
                "약관의 규제에 관한 법률": "15433",
                "부정경쟁방지 및 영업비밀보호에 관한 법률": "14205"
            }

            law_id = law_ids.get(law_name)
            if not law_id:
                return [{
                    "title": f"{law_name} - 검색 불가",
                    "content": "조회 가능한 법령 목록에 없습니다.",
                    "source": "오류",
                    "relevance": 0.0
                }]

            # 법제처 API URL
            url = f"{self.base_url}?type=XML&astNo={law_id}&ockind=I"

            response = requests.get(url, timeout=5)

            if response.status_code == 200:
                # XML 파싱
                root = ET.fromstring(response.content)

                results = []
                for item in root.findall(".//law"):
                    article_num = item.find("articleNum")
                    article_text = item.find("articleContent")
                    prom_date = item.find("promulDate")

                    if article_num is not None and article_text is not None:
                        result = {
                            "title": f"{law_name} {article_num.text if article_num.text else ''}조",
                            "content": article_text.text if article_text.text else "내용 없음",
                            "source": f"{law_name}",
                            "prom_date": prom_date.text if prom_date is not None else "정보 없음",
                            "relevance": 0.9
                        }
                        results.append(result)

                return results if results else self._get_sample_law(law_name)

            else:
                return self._get_sample_law(law_name)

        except Exception as e:
            print(f"⚠️ 법제처 API 조회 실패: {e}")
            return self._get_sample_law(law_name)

    def _get_sample_law(self, law_name: str) -> List[Dict]:
        """샘플 법령 정보 반환 (API 미연동 시)"""

        samples = {
            "민법": [
                {
                    "title": "민법 제552조",
                    "content": "계약의 일반 규정. 계약의 성립에는 당사자의 의사표시 일치가 필요하며, 계약의 조건이 명확해야 한다.",
                    "source": "민법",
                    "prom_date": "1960-01-01",
                    "relevance": 0.95
                },
                {
                    "title": "민법 제558조",
                    "content": "계약의 해제. 당사자는 합의에 의하여 계약을 해제할 수 있으며, 계약서에 해제 조건이 있으면 그에 따른다.",
                    "source": "민법",
                    "prom_date": "1960-01-01",
                    "relevance": 0.85
                }
            ],
            "근로기준법": [
                {
                    "title": "근로기준법 제50조",
                    "content": "근로시간. 1일 8시간, 1주일 40시간을 초과할 수 없다. 단, 업종에 따라 다를 수 있다.",
                    "source": "근로기준법",
                    "prom_date": "1953-07-25",
                    "relevance": 0.95
                },
                {
                    "title": "근로기준법 제55조",
                    "content": "휴게시간. 근로자가 휴게시간 동안 휴식을 취하도록 보장해야 한다.",
                    "source": "근로기준법",
                    "prom_date": "1953-07-25",
                    "relevance": 0.90
                }
            ],
            "저작권법": [
                {
                    "title": "저작권법 제10조",
                    "content": "저작물의 종류. 소프트웨어, 문학, 음악, 미술 등이 저작물에 해당한다.",
                    "source": "저작권법",
                    "prom_date": "1986-07-01",
                    "relevance": 0.90
                }
            ]
        }

        return samples.get(law_name, [{
            "title": f"{law_name} - 정보 조회 불가",
            "content": "현재 법제처 API에 접근할 수 없습니다. 샘플 데이터를 표시합니다.",
            "source": "정보 없음",
            "prom_date": "정보 없음",
            "relevance": 0.5
        }])

    def get_conflict_related_laws(self, conflict_type: str) -> List[Dict]:
        """
        충돌 유형에 따른 관련 법령 조회

        Args:
            conflict_type: 충돌 유형

        Returns:
            관련 법령 리스트
        """

        law_mappings = {
            "계약기간 중복": ["민법"],
            "업무시간 초과": ["근로기준법"],
            "지식재산권 중복": ["저작권법"],
            "비밀유지 의무 충돌": ["부정경쟁방지 및 영업비밀보호에 관한 법률"],
            "불공정 약관": ["약관의 규제에 관한 법률"]
        }

        related_laws = law_mappings.get(conflict_type, ["민법"])
        results = []

        for law_name in related_laws:
            results.extend(self.search_law(law_name))

        return results[:3]  # 최대 3개 반환

    def check_law_update(self, law_name: str) -> Dict:
        """
        법률 개정 여부 확인

        Args:
            law_name: 법령명

        Returns:
            개정 정보
        """

        # 최근 개정 정보 (샘플 데이터)
        recent_updates = {
            "근로기준법": {
                "last_update": "2023-03-15",
                "changes": [
                    "주 52시간 근무 기준 강화",
                    "유급 휴가 규정 개선"
                ]
            },
            "민법": {
                "last_update": "2020-12-29",
                "changes": [
                    "계약 해제 조건 명확화"
                ]
            }
        }

        return recent_updates.get(law_name, {
            "last_update": datetime.now().strftime("%Y-%m-%d"),
            "changes": ["정보 없음"]
        })

# 싱글톤 인스턴스
_law_api_instance = None

def get_law_api() -> LawAPIClient:
    """법제처 API 클라이언트 싱글톤 반환"""
    global _law_api_instance
    if _law_api_instance is None:
        _law_api_instance = LawAPIClient()
    return _law_api_instance
