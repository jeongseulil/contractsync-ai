"""
법제처 API와 AWS Knowledge Base를 통합한 법률 조회 모듈
충돌 분석 시 두 소스의 결과를 함께 활용
"""
import logging
from datetime import datetime
from typing import Dict, List, Optional
try:
    from law_api import get_law_api
    from aws_integration import get_knowledge_base
except ImportError:
    from src.law_api import get_law_api
    from src.aws_integration import get_knowledge_base

logger = logging.getLogger(__name__)

class LawIntegration:
    """법제처 API + AWS KB 통합 조회"""

    def __init__(self):
        self.law_api = get_law_api()
        self.kb = get_knowledge_base()

    def search_conflict_resolution(self, conflict_type: str) -> Dict:
        """충돌 해결을 위한 종합 법률 조회"""
        result = {
            'conflict_type': conflict_type,
            'law_api_results': [],
            'kb_results': [],
            'combined': [],
            'timestamp': None,
            'kb_status': 'unknown'
        }

        try:
            # 1. 법제처 API 직접 호출
            law_results = self.law_api.get_conflict_related_laws(conflict_type)
            result['law_api_results'] = law_results

            # 2. AWS KB 검색
            kb_response = self.kb.retrieve_knowledge_base(conflict_type, top_k=3)
            result['kb_status'] = 'success' if kb_response['success'] else 'failed'

            if kb_response['error']:
                result['kb_error'] = kb_response['error']
                kb_results = []
            else:
                kb_results = kb_response.get('results', [])

            result['kb_results'] = kb_results

            # 3. 결합: 법제처 결과 + KB 결과
            combined = []

            # 법제처 결과 (우선순위 높음)
            for law in law_results:
                combined.append({
                    'source': 'law_api',
                    'type': '공식 법령',
                    'title': law.get('title'),
                    'article': law.get('article', ''),
                    'content': law.get('content'),
                    'prom_date': law.get('prom_date'),
                    'enforcement_date': self._parse_enforcement_date(law.get('prom_date')),
                    'origin': law.get('source', '법제처'),
                    'score': 1.0
                })

            # KB 결과 (보조 자료)
            for kb_item in kb_results:
                combined.append({
                    'source': 'kb',
                    'type': '법률 자료',
                    'title': kb_item.get('title'),
                    'article': kb_item.get('article', ''),
                    'content': kb_item.get('content'),
                    'prom_date': kb_item.get('prom_date', ''),
                    'enforcement_date': self._parse_enforcement_date(kb_item.get('prom_date')),
                    'origin': kb_item.get('source', 'AWS Knowledge Base'),
                    'score': kb_item.get('score', 0.5)
                })

            # 점수 기준으로 정렬 (높은 순)
            combined.sort(key=lambda x: x['score'], reverse=True)

            result['combined'] = combined
            result['timestamp'] = datetime.now().isoformat()

        except Exception as e:
            logger.error(f"법률 종합 조회 오류: {e}")
            result['error'] = str(e)

        return result

    def _parse_enforcement_date(self, prom_date: Optional[str]) -> Dict:
        """법률 시행일 파싱"""
        if not prom_date:
            return {'status': 'unknown', 'date': '정보 없음'}

        try:
            from datetime import datetime as dt
            date_obj = dt.strptime(prom_date.split()[0], '%Y-%m-%d')
            current_date = dt.now()

            if date_obj <= current_date:
                return {'status': 'in_effect', 'date': prom_date, 'label': '현행 법률'}
            else:
                return {'status': 'pending', 'date': prom_date, 'label': '시행 예정'}

        except Exception as e:
            logger.warning(f"시행일 파싱 실패: {e}")
            return {'status': 'unknown', 'date': prom_date}

    def get_conflict_legal_basis(self, conflict_type: str, detail: Dict) -> Dict:
        """충돌의 법률적 근거 조회"""
        basis = {
            'conflict_type': conflict_type,
            'detail': detail,
            'legal_references': [],
            'recommendations': []
        }

        try:
            # 충돌 유형별 조회
            search_query = f"{conflict_type} 해결 방법"
            combined_results = self.search_conflict_resolution(conflict_type)

            basis['legal_references'] = combined_results['combined']

            # 추천사항 생성 (충돌 유형별)
            recommendations = self._generate_recommendations(conflict_type, detail)
            basis['recommendations'] = recommendations

        except Exception as e:
            logger.error(f"법률적 근거 조회 오류: {e}")
            basis['error'] = str(e)

        return basis

    def _generate_recommendations(self, conflict_type: str, detail: Dict) -> List[str]:
        """충돌 유형별 해결 추천사항"""
        recommendations = []

        conflict_advice = {
            '계약기간 중복': [
                '중복 기간 동안 역할과 책임을 명확히 구분',
                '계약 조건을 조정하여 시간 차이 반영',
                '이해관계자 간 협의'
            ],
            '업무시간 초과': [
                '전체 업무시간 재검토 및 조정',
                '계약금액 추가 협상',
                '휴가 또는 보상 휴무 추가'
            ],
            '지식재산권 중복': [
                'IP 소유권을 명확히 명시',
                '라이센싱 조건 협의',
                '각 계약별 IP 사용 범위 제한'
            ],
            '비밀유지 의무 충돌': [
                '비밀유지 계약 조율',
                '정보 공유 범위 명확화',
                '별도의 보안 합의서 체결'
            ],
            '독점계약 충돌': [
                '독점권 범위 재정의',
                '계약 기간 조정',
                '예외 조항 추가'
            ],
            '경업 제한 충돌': [
                '경업 제한 범위 명확화',
                '시간 또는 공간 제한 추가',
                '면제 조건 협의'
            ]
        }

        return conflict_advice.get(conflict_type, ['전문가 상담 권장'])

def get_law_integration() -> LawIntegration:
    """LawIntegration 싱글톤 인스턴스"""
    global _integration_instance
    if '_integration_instance' not in globals():
        _integration_instance = LawIntegration()
    return _integration_instance
