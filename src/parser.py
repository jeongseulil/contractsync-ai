import os
from pathlib import Path
from typing import Dict, Tuple, Optional, List
import pdfplumber
from docx import Document
import re
from datetime import datetime

def extract_text_from_pdf(file_path: str) -> str:
    """PDF에서 텍스트 추출 (한글 지원)"""
    try:
        text = ""
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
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

def extract_parties_from_contract(text: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """계약서에서 당사자 정보 추출 (갑/을)

    Returns: (을_party_name, 을_role, contract_type)
    - 을(계약서에서 소프트웨어를 공급하거나 용역을 제공하는 주체)의 정보를 반환
    """
    # 패턴: 갑: xxx / 을: yyy 형식으로 명시된 경우
    parties_pattern = r'갑\s*[:：]\s*([^\n/]+?)\s*(?:/|또는)\s*을\s*[:：]\s*([^\n/,]+)'

    match = re.search(parties_pattern, text)
    if match:
        gaap = match.group(1).strip()  # 갑 (보통 발주자/구매자)
        eul = match.group(2).strip()   # 을 (보통 공급자/서비스 제공자)

        # 을(공급자)의 정보 반환
        return eul, '을', None

    # 단순 갑: 패턴만 있는 경우
    gaap_only_pattern = r'갑\s*[:：]\s*([^\n/]+?)(?:\s|/|또는|$)'
    match = re.search(gaap_only_pattern, text)
    if match:
        gaap = match.group(1).strip()
        return gaap, '갑', None

    # 을: 패턴만 있는 경우
    eul_only_pattern = r'을\s*[:：]\s*([^\n/]+?)(?:\s|/|또는|$)'
    match = re.search(eul_only_pattern, text)
    if match:
        eul = match.group(1).strip()
        return eul, '을', None

    # 회사명 패턴 (최후의 수단)
    company_pattern = r'주식회사\s*([^\n\s/,]+)'
    match = re.search(company_pattern, text)
    if match:
        company_name = match.group(1).strip()
        return company_name, None, None

    return None, None, None

def extract_obligations_from_contract(text: str) -> List[Dict]:
    """계약서에서 의무 추출

    Returns:
        [{'obligor': '을', 'obligation_type': '의무 유형', 'content': '의무 내용', 'clause': '제X조'}]
    """
    obligations = []

    # 라인별로 처리 (조항 경계 정확히 파악)
    lines = text.split('\n')
    current_clause = None
    current_clause_title = None
    current_clause_content = []

    for line in lines:
        # 조항 번호 감지
        clause_match = re.match(r'(제\d+조)\s*\(([^)]+)\)', line)
        if clause_match:
            # 이전 조항 처리
            if current_clause and current_clause_content:
                clause_text = '\n'.join(current_clause_content)

                # 의무 추출
                if '의무' in clause_text or '을은' in clause_text or '을이' in clause_text or '을은' in clause_text:
                    # 의무 유형 분류
                    obligation_type = '기타'
                    if '비밀' in clause_text or '기밀' in clause_text:
                        obligation_type = '비밀유지'
                    elif '지식재산권' in clause_text or '저작권' in clause_text:
                        obligation_type = '지식재산권'
                    elif '납품' in clause_text:
                        obligation_type = '납품'
                    elif '지급' in clause_text or '대금' in clause_text:
                        obligation_type = '지급'
                    elif '유지보수' in clause_text:
                        obligation_type = '유지보수'
                    elif '제3자' in clause_text:
                        obligation_type = '제3자제공'
                    elif '경업' in clause_text:
                        obligation_type = '경업금지'
                    elif '공급' in clause_text or '제공' in clause_text:
                        obligation_type = '공급/제공'

                    obligations.append({
                        'obligor': '을',  # 대부분의 경우 을(공급자)의 의무
                        'obligation_type': obligation_type,
                        'content': clause_text[:100],
                        'clause': current_clause,
                        'clause_title': current_clause_title
                    })

            # 새 조항 시작
            current_clause = clause_match.group(1)
            current_clause_title = clause_match.group(2)
            current_clause_content = []
        else:
            # 현재 조항에 라인 추가
            if line.strip():
                current_clause_content.append(line.strip())

    # 마지막 조항 처리
    if current_clause and current_clause_content:
        clause_text = '\n'.join(current_clause_content)
        if '의무' in clause_text or '을은' in clause_text or '을이' in clause_text:
            obligation_type = '기타'
            if '비밀' in clause_text or '기밀' in clause_text:
                obligation_type = '비밀유지'
            elif '지식재산권' in clause_text or '저작권' in clause_text:
                obligation_type = '지식재산권'
            elif '납품' in clause_text:
                obligation_type = '납품'
            elif '지급' in clause_text or '대금' in clause_text:
                obligation_type = '지급'
            elif '유지보수' in clause_text:
                obligation_type = '유지보수'
            elif '제3자' in clause_text:
                obligation_type = '제3자제공'
            elif '경업' in clause_text:
                obligation_type = '경업금지'
            elif '공급' in clause_text or '제공' in clause_text:
                obligation_type = '공급/제공'

            obligations.append({
                'obligor': '을',
                'obligation_type': obligation_type,
                'content': clause_text[:100],
                'clause': current_clause,
                'clause_title': current_clause_title
            })

    return obligations


def parse_contract_basic(text: str) -> Dict:
    """한국식 계약서 파싱 (정규식 기반, 한글 최적화)"""
    result = {
        'contract_type': None,
        'party_name': None,
        'party_role': None,
        'amount': None,
        'amount_details': {},
        'start_date': None,
        'end_date': None,
        'working_hours_per_week': None,
        'vacation_days': None,
        'security_required': False,
        'ip_ownership': None,
        'raw_text': text[:500],
        'content': text
    }

    # 1. 계약 유형 판단 (한글 정확히 매치)
    if '소프트웨어 개발' in text:
        result['contract_type'] = '소프트웨어 개발'
    elif '용역' in text:
        result['contract_type'] = '용역'
    elif '근로' in text or '고용' in text:
        result['contract_type'] = '근로'
    elif '개발' in text:
        result['contract_type'] = '소프트웨어 개발'
    elif '컨설팅' in text:
        result['contract_type'] = '컨설팅'
    elif '판매' in text or '구매' in text:
        result['contract_type'] = '판매'

    # 2. 당사자 추출 (갑/을)
    party_name, party_role, _ = extract_parties_from_contract(text)
    if party_name:
        result['party_name'] = party_name
        result['party_role'] = party_role or '을'

    # 3. 금액 추출 (한글 단위 최적화)
    amount_details = extract_contract_amounts(text)
    result['amount_details'] = amount_details

    # 금액 추출 개선: "1억 원", "1억원" 형식도 처리
    if amount_details['total'] is not None:
        result['amount'] = amount_details['total']
    else:
        # 직접 한글 금액 패턴
        amount_patterns = [
            r'(\d+)\s*억\s*원',  # 1억 원
            r'(\d+)\s*천만\s*원',  # 2천만 원
        ]
        for pattern in amount_patterns:
            match = re.search(pattern, text)
            if match:
                num = int(match.group(1))
                if '억' in pattern:
                    result['amount'] = num * 100000000
                elif '천만' in pattern:
                    result['amount'] = num * 10000000
                break

    # 4. 날짜 추출 (한글 형식)
    date_patterns = [
        r'(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일',  # 2027년 1월 1일
        r'(\d{4})[년\-/](\d{1,2})[월\-/](\d{1,2})[일]?',
    ]
    dates = []
    for pattern in date_patterns:
        matches = re.findall(pattern, text)
        for match in matches:
            try:
                year, month, day = int(match[0]), int(match[1]), int(match[2])
                date_str = f"{year:04d}-{month:02d}-{day:02d}"
                if date_str not in dates:
                    dates.append(date_str)
            except:
                pass

    if len(dates) >= 2:
        dates.sort()
        result['start_date'] = dates[0]
        result['end_date'] = dates[-1]
    elif len(dates) == 1:
        result['start_date'] = dates[0]

    # 5. 업무시간 추출
    hours_patterns = [
        r'주\s*(\d{1,2})\s*시간',
        r'주당\s*(\d{1,2})\s*시간',
    ]
    for pattern in hours_patterns:
        match = re.search(pattern, text)
        if match:
            try:
                result['working_hours_per_week'] = int(match.group(1))
                break
            except:
                pass

    # 6. 휴가일수 추출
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

    # 7. 보안/기밀 여부
    if '보안' in text or '비밀' in text or '기밀' in text:
        result['security_required'] = True

    # 8. 지식재산권
    if '저작권' in text or '지식재산권' in text:
        if '발주' in text or '갑' in text[:200]:  # 처음에 갑이 나오면 갑이 주인
            result['ip_ownership'] = '발주자'
        elif '을' in text:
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
