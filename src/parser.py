import os
from pathlib import Path
from typing import Dict, Tuple
import PyPDF2
from docx import Document
import re
from datetime import datetime

def extract_text_from_pdf(file_path: str) -> str:
    """PDF에서 텍스트 추출"""
    try:
        text = ""
        with open(file_path, "rb") as pdf_file:
            reader = PyPDF2.PdfReader(pdf_file)
            for page in reader.pages:
                text += page.extract_text()
        return text
    except Exception as e:
        print(f"❌ PDF 추출 실패: {e}")
        return ""

def extract_text_from_docx(file_path: str) -> str:
    """DOCX에서 텍스트 추출"""
    try:
        doc = Document(file_path)
        text = ""
        for para in doc.paragraphs:
            text += para.text + "\n"
        return text
    except Exception as e:
        print(f"❌ DOCX 추출 실패: {e}")
        return ""

def extract_text_from_txt(file_path: str) -> str:
    """TXT에서 텍스트 추출"""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    except UnicodeDecodeError:
        try:
            with open(file_path, "r", encoding="euc-kr") as f:
                return f.read()
        except Exception as e:
            print(f"❌ TXT 추출 실패: {e}")
            return ""

def extract_text(file_path: str) -> str:
    """파일 형식에 따라 텍스트 추출"""
    file_ext = Path(file_path).suffix.lower()

    if file_ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif file_ext == ".docx":
        return extract_text_from_docx(file_path)
    elif file_ext == ".txt":
        return extract_text_from_txt(file_path)
    else:
        return ""

def parse_contract_basic(text: str) -> Dict:
    """기본 계약서 파싱 (정규식 기반)"""
    result = {
        'contract_type': None,
        'party_name': None,
        'party_role': None,
        'amount': None,
        'start_date': None,
        'end_date': None,
        'working_hours_per_week': None,
        'vacation_days': None,
        'security_required': None,
        'ip_ownership': None,
        'raw_text': text[:500]  # 첫 500자
    }

    text_lower = text.lower()

    # 계약 유형 판단
    if '용역' in text_lower:
        result['contract_type'] = '용역'
    elif '근로' in text_lower or '고용' in text_lower:
        result['contract_type'] = '근로'
    elif '구매' in text_lower or '판매' in text_lower:
        result['contract_type'] = '판매'

    # 금액 추출 (정규식)
    amount_patterns = [
        r'(\d+),?(\d{3})?만\s*원',
        r'금액.*?(\d+),?(\d{3})?만\s*원',
    ]
    for pattern in amount_patterns:
        match = re.search(pattern, text)
        if match:
            try:
                amount_str = match.group(1) + (match.group(2) or '0')
                result['amount'] = int(amount_str) * 10000
                break
            except:
                pass

    # 날짜 추출
    date_patterns = [
        r'(\d{4})[년\-/](\d{1,2})[월\-/](\d{1,2})[일]?',
    ]
    dates = []
    for pattern in date_patterns:
        matches = re.findall(pattern, text)
        for match in matches:
            try:
                year, month, day = int(match[0]), int(match[1]), int(match[2])
                date_str = f"{year:04d}-{month:02d}-{day:02d}"
                dates.append(date_str)
            except:
                pass

    if len(dates) >= 2:
        dates.sort()
        result['start_date'] = dates[0]
        result['end_date'] = dates[-1]
    elif len(dates) == 1:
        result['start_date'] = dates[0]

    # 업무시간 추출
    hours_patterns = [
        r'주\s*(\d{1,2})\s*시간',
        r'주당\s*(\d{1,2})\s*시간',
        r'시간.*?주\s*(\d{1,2})\s*시간',
    ]
    for pattern in hours_patterns:
        match = re.search(pattern, text)
        if match:
            try:
                result['working_hours_per_week'] = int(match.group(1))
                break
            except:
                pass

    # 휴가일수 추출
    vacation_patterns = [
        r'휴가.*?(\d{1,2})\s*일',
        r'휴무.*?(\d{1,2})\s*일',
        r'(\d{1,2})\s*일\s*휴가',
    ]
    for pattern in vacation_patterns:
        match = re.search(pattern, text)
        if match:
            try:
                result['vacation_days'] = int(match.group(1))
                break
            except:
                pass

    # 보안 여부
    if '보안' in text or '비밀' in text or '기밀' in text:
        result['security_required'] = True
    else:
        result['security_required'] = False

    # 지식재산권
    if '저작권' in text or '지식재산권' in text:
        if '발주자' in text:
            result['ip_ownership'] = '발주자'
        elif '수행사' in text or '용역사' in text:
            result['ip_ownership'] = '수행사'

    return result

def manual_contract_input() -> Dict:
    """사용자가 수동으로 입력한 계약 정보"""
    return {
        'contract_type': None,
        'party_name': None,
        'party_role': None,
        'amount': None,
        'start_date': None,
        'end_date': None,
        'working_hours_per_week': None,
        'vacation_days': None,
        'security_required': None,
        'ip_ownership': None,
    }
