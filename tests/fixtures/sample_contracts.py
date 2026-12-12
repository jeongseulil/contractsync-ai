"""
테스트용 가상 계약서 샘플
실제 개인정보를 포함하지 않는 샘플 데이터
"""

# 샘플 계약서 1: 용역 계약 (기본)
CONTRACT_1_BASIC = {
    "contract_id": "CONTRACT_001",
    "file_name": "sample_contract_1.txt",
    "contract_type": "용역",
    "party_name": "ABC 소프트웨어 주식회사",
    "party_role": "발주자",
    "amount": 10000000,  # 1000만원
    "start_date": "2024-01-01",
    "end_date": "2024-12-31",
    "vacation_days": 20,
    "security_required": True,
    "ip_ownership": "발주자",
    "exclusivity_clause": True,
    "non_compete_clause": False,
    "raw_data": {
        "content": """
소프트웨어 개발 용역 계약서

발주자: ABC 소프트웨어 주식회사
수행사: 개발팀
계약금액: 1000만원
계약기간: 2024년 1월 1일 ~ 2024년 12월 31일
업무내용: 웹 애플리케이션 개발

지식재산권
- 개발된 소프트웨어의 모든 지식재산권은 발주자에게 귀속
- 용역사는 2차 활용 불가

보안의무
- 프로젝트 관련 정보는 2년간 비밀 유지
- 위반시 계약금과 동일 규모의 손해배상 청구 가능

독점 조항
- 계약 기간 중 동일 사업 분야의 다른 프로젝트 수행 불가
        """
    }
}

# 샘플 계약서 2: 근로 계약 (충돌 있음)
CONTRACT_2_CONFLICT = {
    "contract_id": "CONTRACT_002",
    "file_name": "sample_contract_2.txt",
    "contract_type": "근로",
    "party_name": "XYZ 엔지니어링 주식회사",
    "party_role": "고용자",
    "amount": 5000000,  # 500만원
    "start_date": "2024-01-15",
    "end_date": "2024-12-31",
    "vacation_days": 15,
    "security_required": True,
    "ip_ownership": "회사",
    "exclusivity_clause": True,
    "non_compete_clause": False,
    "raw_data": {
        "content": """
근로 계약서

고용자: XYZ 엔지니어링 주식회사
피고용자: 엔지니어
계약금액: 월급 500만원
계약기간: 2024년 1월 15일 ~ 2024년 12월 31일

지식재산권
- 직무상 발명한 모든 소프트웨어는 회사 소유
- 개인 프로젝트는 사전 승인 필요

보안의무
- 고객 정보 및 기술 정보는 근무 중 및 퇴직 후 2년간 비밀유지
- 위반시 계약금 환수 및 법적 조치

독점 조항
- 근무 중 타사 근무 불가
        """
    }
}

# 샘플 계약서 3: 용역 계약 (다중 충돌)
CONTRACT_3_MULTIPLE_CONFLICTS = {
    "contract_id": "CONTRACT_003",
    "file_name": "sample_contract_3.txt",
    "contract_type": "용역",
    "party_name": "DEF 컨설팅 주식회사",
    "party_role": "발주자",
    "amount": 8000000,  # 800만원
    "start_date": "2024-01-01",
    "end_date": "2024-06-30",
    "vacation_days": 10,
    "security_required": False,
    "ip_ownership": "수행사",
    "exclusivity_clause": False,
    "non_compete_clause": True,
    "raw_data": {
        "content": """
컨설팅 용역 계약서

발주자: DEF 컨설팅 주식회사
수행사: 컨설팅팀
계약금액: 800만원
계약기간: 2024년 1월 1일 ~ 2024년 6월 30일
업무내용: IT 시스템 컨설팅

지식재산권
- 컨설팅 결과 및 분석 자료는 용역사 소유
- 발주자는 프로젝트 완료 후 비상업적 사용만 가능

경업 제한
- 용역 기간 중 타사 경쟁사와의 계약 금지
- 위반시 계약 해지 및 손해배상
        """
    }
}

# 테스트 데이터셋
TEST_CONTRACTS = [CONTRACT_1_BASIC, CONTRACT_2_CONFLICT, CONTRACT_3_MULTIPLE_CONFLICTS]

# 예상 충돌 (근로시간 관련 충돌 제거)
EXPECTED_CONFLICTS = {
    "CONTRACT_001_VS_002": [
        "계약기간 중복",
        "지식재산권 소유권 충돌"
    ],
    "CONTRACT_001_VS_003": [
        "계약기간 부분 중복",
        "지식재산권 소유권 충돌"
    ],
    "CONTRACT_002_VS_003": [
        "계약기간 부분 중복",
        "지식재산권 소유권 충돌"
    ]
}
