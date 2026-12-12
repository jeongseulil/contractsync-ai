"""계약서 조항별 청킹 엔진"""
import pdfplumber
import re
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ContractClause:
    """계약서 조항 단위"""
    contract_id: str
    clause_number: str
    page_number: int
    start_line: int
    end_line: int
    original_text: str
    is_nested: bool = False
    parent_clause: Optional[str] = None


class ContractChunker:
    """PDF 계약서를 조항별로 청킹"""

    def __init__(self, file_path: str, contract_id: str):
        self.file_path = file_path
        self.contract_id = contract_id
        self.pdf = None
        self.full_text = None
        self.pages_with_lines = None

    def extract_with_line_numbers(self) -> List[Tuple[int, int, str]]:
        """PDF 추출 (페이지, 라인, 텍스트 포함)"""
        try:
            lines_with_metadata = []
            with pdfplumber.open(self.file_path) as pdf:
                for page_idx, page in enumerate(pdf.pages):
                    page_text = page.extract_text()
                    if not page_text:
                        continue
                    page_lines = page_text.split('\n')
                    for line_idx, line in enumerate(page_lines):
                        if line.strip():
                            lines_with_metadata.append((page_idx + 1, line_idx, line))
            self.pages_with_lines = lines_with_metadata
            return lines_with_metadata
        except Exception as e:
            print(f"❌ PDF 추출 실패: {e}")
            return []

    def identify_clauses(self) -> List[ContractClause]:
        """조항 구조 인식 (1조, 2조, 2-1조 등)"""
        if not self.pages_with_lines:
            self.extract_with_line_numbers()

        clauses: List[ContractClause] = []
        clause_pattern = re.compile(r'제\s*(\d+)(?:[-\.](\d+))?조')
        current_clause = None
        clause_text_lines = []
        clause_start_page = 1

        for page_num, line_idx, line in self.pages_with_lines:
            match = clause_pattern.search(line.strip())

            if match:
                # 이전 조항 저장
                if current_clause and clause_text_lines:
                    clause_text = '\n'.join(clause_text_lines).strip()
                    clauses.append(ContractClause(
                        contract_id=self.contract_id,
                        clause_number=current_clause,
                        page_number=clause_start_page,
                        start_line=0,
                        end_line=len(clause_text_lines),
                        original_text=clause_text,
                        is_nested='-' in current_clause or '.' in current_clause
                    ))

                # 새 조항 시작
                main_num = match.group(1)
                sub_num = match.group(2)
                current_clause = f"{main_num}-{sub_num}" if sub_num else main_num
                clause_start_page = page_num
                clause_text_lines = [line]
            elif current_clause:
                clause_text_lines.append(line)

        # 마지막 조항 저장
        if current_clause and clause_text_lines:
            clause_text = '\n'.join(clause_text_lines).strip()
            clauses.append(ContractClause(
                contract_id=self.contract_id,
                clause_number=current_clause,
                page_number=clause_start_page,
                start_line=0,
                end_line=len(clause_text_lines),
                original_text=clause_text,
                is_nested='-' in current_clause or '.' in current_clause
            ))

        return clauses

    def get_clause_by_number(self, clause_number: str) -> Optional[ContractClause]:
        """특정 조항 번호로 조항 조회"""
        clauses = self.identify_clauses()
        for clause in clauses:
            if clause.clause_number == clause_number:
                return clause
        return None

    def to_dict(self) -> Dict:
        """청킹 결과를 딕셔너리로 변환"""
        clauses = self.identify_clauses()
        return {
            'contract_id': self.contract_id,
            'file_path': self.file_path,
            'total_clauses': len(clauses),
            'clauses': [
                {
                    'clause_number': c.clause_number,
                    'page_number': c.page_number,
                    'line_range': (c.start_line, c.end_line),
                    'original_text': c.original_text,
                    'is_nested': c.is_nested
                }
                for c in clauses
            ]
        }
