import os
from pathlib import Path
from typing import Dict, Tuple, Optional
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

def normalize_korean_numbers(text: str) -> str:
    """한글 숫자를 아라비아 숫자로 변환
    예: '이십' → '20', '삼' → '3'
    """
    korean_num_map = {
        '영': '0', '공': '0',
        '일': '1', '이': '2', '삼': '3', '사': '4', '오': '5',
        '육': '6', '칠': '7', '팔': '8', '구': '9'
    }
    result = text
    for korean, digit in korean_num_map.items():
        result = result.replace(korean, digit)
    return result

def parse_korean_amount(amount_text: str) -> Optional[int]:
    """한국어 금액 표현을 정수로 변환

    지원 형식:
    - 100,000,000원 / 100000000원
    - 1억원 / 1억 원
    - 2천만원 / 2천 만 원
    - 월 100만 원
    - 금 일억원정
    """
    if not amount_text:
        return None

    amount_text = amount_text.strip()

    # '월', '금' 등 접두사 제거
    amount_text = re.sub(r'^(월|금|약|총|합계)\s*', '', amount_text)

    # 쉼표 제거
    amount_text = amount_text.replace(',', '')

    # '정' 같은 접미사 제거
    amount_text = re.sub(r'(정|도|이상|이하|까지)$', '', amount_text)

    try:
        # 숫자로 시작하는지 확인
        if re.match(r'^\d', amount_text):
            # 순수 숫자 추출
            match = re.search(r'^(\d+(?:\.\d+)?)', amount_text)
            if match:
                num_str = match.group(1)

                # 단위 판단
                if '억' in amount_text:
                    # 1억 = 100,000,000
                    return int(float(num_str) * 100000000)
                elif '천만' in amount_text or '천 만' in amount_text:
                    # 2천만 = 20,000,000
                    return int(float(num_str) * 10000000)
                elif '만' in amount_text:
                    # 100만 = 1,000,000
                    return int(float(num_str) * 10000)
                else:
                    # 단위 없음 = 원 단위
                    return int(float(num_str))

        # 한글 숫자 처리
        normalized = normalize_korean_numbers(amount_text)
        if normalized != amount_text:
            return parse_korean_amount(normalized)

    except (ValueError, TypeError):
        pass

    return None

def extract_contract_amounts(text: str) -> Dict[str, Optional[int]]:
    """계약서에서 다양한 금액 추출

    Returns:
        {
            'total': 총계약금액,
            'deposit': 계약금,
            'interim': 중도금,
            'balance': 잔금,
            'maintenance': 월 유지보수
        }
    """
    result = {
        'total': None,
        'deposit': None,
        'interim': None,
        'balance': None,
        'maintenance': None,
        'confirmed_items': []  # 확인된 항목 추적
    }

    text_lower = text.lower()

    # 패턴 정의: (키, 패턴 목록)
    patterns = {
        'total': [
            r'총계약금액[:\s]*([^\n]+?(?:원|년|월|일))',
            r'계약금액[:\s]*([^\n]+?(?:원|년|월|일))',
            r'금액[:\s]*([^\n]+?(?:원|년|월|일))',
        ],
        'deposit': [
            r'계약금[:\s]*([^\n]+?(?:원|년|월|일))',
            r'선금[:\s]*([^\n]+?(?:원|년|월|일))',
        ],
        'interim': [
            r'중도금[:\s]*([^\n]+?(?:원|년|월|일))',
            r'기성금[:\s]*([^\n]+?(?:원|년|월|일))',
        ],
        'balance': [
            r'잔금[:\s]*([^\n]+?(?:원|년|월|일))',
            r'준공금[:\s]*([^\n]+?(?:원|년|월|일))',
        ],
        'maintenance': [
            r'월\s*([0-9,]+(?:\d|만|억)\s*원)\s*(?:유지|보수|관리)',
            r'유지보수\s*(?:비용|금액)\s*월\s*([0-9,]+(?:\d|만|억)\s*원)',
        ]
    }

    for key, pattern_list in patterns.items():
        for pattern in pattern_list:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                amount_text = match.group(1)
                amount = parse_korean_amount(amount_text)
                if amount is not None and amount > 0:
                    result[key] = amount
                    result['confirmed_items'].append(key)
                    break

    return result

def parse_contract_basic(text: str) -> Dict:
    """기본 계약서 파싱 (정규식 기반)"""
    result = {
        'contract_type': None,
        'party_name': None,
        'party_role': None,
        'amount': None,
        'amount_details': {},  # 상세 금액
        'start_date': None,
        'end_date': None,
        'working_hours_per_week': None,
        'vacation_days': None,
        'security_required': None,
        'ip_ownership': None,
        'raw_text': text[:500],  # 첫 500자
        'content': text
    }

    text_lower = text.lower()

    # 계약 유형 판단
    if '용역' in text_lower:
        result['contract_type'] = '용역'
    elif '근로' in text_lower or '고용' in text_lower:
        result['contract_type'] = '근로'
    elif '구매' in text_lower or '판매' in text_lower:
        result['contract_type'] = '판매'
    elif '개발' in text_lower or '소프트웨어' in text_lower:
        result['contract_type'] = '소프트웨어 개발'
    elif '컨설팅' in text_lower:
        result['contract_type'] = '컨설팅'

    # 상세 금액 추출
    amount_details = extract_contract_amounts(text)
    result['amount_details'] = amount_details

    # 주요 금액 선택 (우선순위: 총계약금액 > 계약금액)
    if amount_details['total'] is not None:
        result['amount'] = amount_details['total']
    elif amount_details['deposit'] is not None:
        result['amount'] = amount_details['deposit']
    # 금액을 확인할 수 없으면 None 유지 (0으로 조작하지 않음)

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
