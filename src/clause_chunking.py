"""조항 기반 계층적 청킹 (Clause-based Hierarchical Chunking)

계약서를 조·항·호 단위로 분할하고, 각 청크와 원문의 연결을 유지한다.
"""
from typing import Dict, List, Optional, Tuple
import re
from dataclasses import dataclass, asdict
import hashlib


@dataclass
class Clause:
    """계약 조항 단위 청크"""
    chunk_id: str
    contract_id: str
    clause_number: str  # "제1조", "제1조 제1항", "제1조 제1항 제1호"
    clause_title: str   # "계약금액", "지급 조건" 등
    clause_type: str    # "기본", "권리", "의무", "지급", "지식재산권" 등
    full_text: str
    summary: str
    entities: Dict[str, List[str]]  # {'당사자': [...], '거래대상': [...], '권리': [...]}
    related_clauses: List[str]  # 참조하는 다른 조항
    start_char: int     # 원문에서의 시작 위치
    end_char: int       # 원문에서의 종료 위치
    page_number: Optional[int]  # 페이지 번호
    confidence: float = 0.8  # 추출 신뢰도


class ContractChunker:
    """계약서 청킹 엔진"""

    # 조항 번호 정규식
    CLAUSE_PATTERNS = [
        r'제(\d+)조(?:\s*\(([^)]*)\))?',  # 제1조(계약금액)
        r'제(\d+)조\s+제(\d+)항',  # 제1조 제1항
        r'제(\d+)조\s+제(\d+)항\s+제(\d+)호',  # 제1조 제1항 제1호
    ]

    # 조항 유형 키워드
    CLAUSE_TYPE_KEYWORDS = {
        '기본': ['계약서', '정의', '목적', '범위', '계약'],
        '권리': ['권리', '소유권', '독점', '라이선스', '이용', 'IP', '지식재산'],
        '의무': ['의무', '책임', '준수', '이행', '준칙'],
        '지급': ['금액', '가격', '대금', '요금', '수수료', '지급', '결제', '선금'],
        '기간': ['기간', '시작', '종료', '만료', '효력'],
        '비밀': ['비밀', '기밀', '보안', '공개', '기밀정보'],
        '지식재산': ['지식재산', 'IP', '저작권', '특허', '상표', '노하우'],
        '계약해지': ['해지', '중단', '종료', '해제', '취소'],
        '분쟁': ['분쟁', '중재', '소송', '합의', '분쟁해결'],
        '준칙': ['준칙', '법률', '법령', '약관', '효력'],
    }

    def __init__(self):
        self.clauses: List[Clause] = []
        self.contract_text = ""
        self.contract_id = ""

    def chunk_contract(self, contract_id: str, contract_text: str) -> List[Clause]:
        """
        계약서 텍스트를 조항 단위로 청킹

        Args:
            contract_id: 계약서 ID
            contract_text: 계약서 전체 텍스트

        Returns:
            청킹된 조항 목록
        """
        self.contract_text = contract_text
        self.contract_id = contract_id
        self.clauses = []

        # 1. 조항 경계 찾기
        clause_boundaries = self._find_clause_boundaries(contract_text)

        # 2. 각 조항 추출 및 분석
        for i, (start, end, clause_num) in enumerate(clause_boundaries):
            clause_text = contract_text[start:end].strip()
            if len(clause_text) < 10:  # 너무 짧은 조항 제외
                continue

            clause = self._extract_clause_info(
                contract_id, clause_text, clause_num, start, end
            )
            self.clauses.append(clause)

        # 3. 조항 간 참조 관계 파악
        self._identify_clause_references()

        return self.clauses

    def _find_clause_boundaries(self, text: str) -> List[Tuple[int, int, str]]:
        """
        조항 번호(제N조)를 기반으로 조항 경계 찾기

        Returns:
            [(start_char, end_char, clause_number), ...]
        """
        boundaries = []

        # "제\d+조" 패턴으로 모든 조항 번호 찾기
        pattern = r'제(\d+)조'
        matches = list(re.finditer(pattern, text))

        for i, match in enumerate(matches):
            start = match.start()
            # 다음 조항이 시작될 때까지를 현재 조항의 끝으로 설정
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)

            clause_num = match.group(1)
            boundaries.append((start, end, f'제{clause_num}조'))

        return boundaries

    def _extract_clause_info(self, contract_id: str, clause_text: str,
                            clause_number: str, start_char: int,
                            end_char: int) -> Clause:
        """
        조항에서 정보 추출

        Returns:
            추출된 조항 객체
        """
        # 조항 제목 추출
        title_match = re.search(r'[^\n]*[(（【]([^)）】]+)[)）】]', clause_text)
        clause_title = title_match.group(1) if title_match else ""

        # 조항 유형 판단
        clause_type = self._classify_clause_type(clause_text)

        # 엔티티 추출
        entities = self._extract_entities(clause_text)

        # 요약 생성
        summary = self._generate_summary(clause_text)

        # 청크 ID 생성 (계약ID + 조항번호 해시)
        chunk_id = hashlib.md5(
            f"{contract_id}_{clause_number}".encode()
        ).hexdigest()[:12]

        return Clause(
            chunk_id=chunk_id,
            contract_id=contract_id,
            clause_number=clause_number,
            clause_title=clause_title,
            clause_type=clause_type,
            full_text=clause_text,
            summary=summary,
            entities=entities,
            related_clauses=[],
            start_char=start_char,
            end_char=end_char,
            page_number=None,  # PDF 페이지 추출은 나중에
            confidence=0.85
        )

    def _classify_clause_type(self, clause_text: str) -> str:
        """
        조항 텍스트 기반 조항 유형 판단

        Returns:
            조항 유형 ('기본', '권리', '의무' 등)
        """
        clause_lower = clause_text.lower()

        for clause_type, keywords in self.CLAUSE_TYPE_KEYWORDS.items():
            if any(kw.lower() in clause_lower for kw in keywords):
                return clause_type

        return '기타'

    def _extract_entities(self, clause_text: str) -> Dict[str, List[str]]:
        """
        조항에서 주요 엔티티 추출

        Returns:
            {'당사자': [company_name], '거래대상': [items], ...}
        """
        entities = {
            '당사자': [],
            '거래대상': [],
            '권리': [],
            '의무': [],
            '금액': [],
            '기간': [],
        }

        # 당사자 패턴: "갑", "을", "주식회사", "회사" 등
        party_pattern = r'[갑을](?: |$)|주식회사\s+\S+|회사|기업'
        entities['당사자'] = re.findall(party_pattern, clause_text)

        # 금액 패턴: "1억 원", "100,000,000원" 등
        amount_pattern = r'\d+(?:억|천만|만)?[\s]?원'
        entities['금액'] = re.findall(amount_pattern, clause_text)

        # 기간 패턴: "2027년 1월 1일", "12개월" 등
        period_pattern = r'\d{4}년\s*\d{1,2}월\s*\d{1,2}일|\d+개월'
        entities['기간'] = re.findall(period_pattern, clause_text)

        # 권리/의무 추출 (간단한 버전)
        if '권리' in clause_text or '소유권' in clause_text:
            entities['권리'].append('계약기한 내 권리 행사')
        if '의무' in clause_text or '책임' in clause_text:
            entities['의무'].append('계약 조건 이행')

        return entities

    def _generate_summary(self, clause_text: str, max_length: int = 150) -> str:
        """조항의 간단한 요약 생성"""
        # 첫 문장 추출
        sentences = re.split(r'[.。]', clause_text)
        summary = sentences[0].strip() if sentences else ""

        if len(summary) > max_length:
            summary = summary[:max_length] + "..."

        return summary

    def _identify_clause_references(self):
        """조항 간의 참조 관계 파악"""
        for i, clause in enumerate(self.clauses):
            # 현재 조항 텍스트에서 다른 조항 참조 찾기
            for j, other_clause in enumerate(self.clauses):
                if i != j:
                    # "제X조", "위 조항" 등의 참조 찾기
                    if other_clause.clause_number in clause.full_text:
                        clause.related_clauses.append(other_clause.clause_number)

    def get_clauses_by_type(self, clause_type: str) -> List[Clause]:
        """특정 유형의 조항만 반환"""
        return [c for c in self.clauses if c.clause_type == clause_type]

    def get_clauses_dict(self) -> Dict[str, Dict]:
        """청킹된 조항을 딕셔너리로 반환"""
        return {
            clause.chunk_id: asdict(clause)
            for clause in self.clauses
        }


def chunk_existing_contract(contract_id: str, contract_data: Dict) -> List[Dict]:
    """
    기존 계약서 데이터에 청킹 적용

    Args:
        contract_id: 계약서 ID
        contract_data: 계약서 데이터 (content, raw_data 등 포함)

    Returns:
        청킹된 조항 목록 (딕셔너리 형식)
    """
    # 계약서 텍스트 추출
    content = contract_data.get('content')
    if not content:
        # raw_data에서 추출 시도
        raw_data = contract_data.get('raw_data', {})
        if isinstance(raw_data, dict):
            content = raw_data.get('content', '')
        elif isinstance(raw_data, str):
            content = raw_data

    if not content:
        return []

    # 청킹 수행
    chunker = ContractChunker()
    clauses = chunker.chunk_contract(contract_id, content)

    # 딕셔너리로 변환
    return [asdict(clause) for clause in clauses]
