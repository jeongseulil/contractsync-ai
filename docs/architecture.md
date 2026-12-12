# ContractSync AI - 시스템 아키텍처 설계

## 1. 시스템 개요

ContractSync AI는 최대 3개의 계약서를 동시에 분석하여 계약서 간 충돌을 탐지하는 시스템이다. 웹사이트(Streamlit), 백엔드(Python), 데이터베이스(SQLite), MCP 서버, AWS 서비스(S3, Knowledge Base) 등이 연계하여 작동한다.

---

## 2. 아키텍처 다이어그램

```
┌─────────────────────────────────────────────────────────────────┐
│                     사용자 (브라우저)                              │
└────────────────────────┬────────────────────────────────────────┘
                         │ HTTP (8000번 포트)
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│              Streamlit 웹사이트 (UI/UX)                           │
│  - 계약서 업로드: PDF/DOCX/TXT                                   │
│  - 분석 결과 시각화: 6개 그래프 + 표                             │
│  - 계약 조건 수정 시뮬레이션                                      │
└────────────────────────┬────────────────────────────────────────┘
                         │ Python 함수 호출
                         │ (MCP 클라이언트 역할)
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│             MCP 클라이언트 (Streamlit 내부)                      │
│  - 웹사이트 ↔ MCP 서버 간 통신                                   │
│  - tools/list 및 tools/call 지원                                │
└────────────────────────┬────────────────────────────────────────┘
                         │ Streamable HTTP (8001번 포트)
                         │ MCP 프로토콜
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│              MCP 서버 (Python + FastAPI)                         │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ 10개 MCP Tool (Phase별 구현)                             │  │
│  │                                                           │  │
│  │ [Phase 1] 필수 5개 Tool                                  │  │
│  │  1. parse_contract      - 계약서 정보 추출               │  │
│  │  2. register_contract   - 계약서 등록                    │  │
│  │  3. detect_conflicts    - 충돌 자동 탐지                │  │
│  │  4. build_contract_graph - 계약 관계 그래프             │  │
│  │  5. generate_report     - 분석 결과 생성                │  │
│  │                                                           │  │
│  │ [Phase 2+] 추가 5개 Tool                                │  │
│  │  6. simulate_new_contract  - 신규 계약 시뮬레이션        │  │
│  │  7. search_contract_law    - AWS KB 법률 검색           │  │
│  │  8. check_law_updates      - 법률 개정 확인             │  │
│  │  9. sync_knowledge_base    - KB 데이터 갱신             │  │
│  │  10. revalidate_contracts  - 기존 계약서 재검증         │  │
│  └──────────────────────────────────────────────────────────┘  │
└────────────────────────┬────────────────────────────────────────┘
                         │ Python 함수 호출
         ┌───────────────┼───────────────┐
         ▼               ▼               ▼
    ┌─────────┐     ┌──────────┐    ┌─────────┐
    │ Python  │     │   AWS    │    │ SQLite  │
    │ 알고리즘│     │ Services │    │ DB      │
    │         │     │          │    │         │
    │ - 수치  │     │ - S3     │    │ - 계약  │
    │  충돌   │     │ - KB     │    │ - 분석  │
    │  탐지   │     │ - 갱신   │    │ - 이력  │
    │ - 그래프│     │          │    │         │
    │  생성   │     └──────────┘    └─────────┘
    │ - 계산  │
    └─────────┘
```

---

## 3. 컴포넌트 상세 설명

### 3.1 Streamlit 웹사이트 (8000번 포트)

**역할**: 사용자 인터페이스

**주요 기능**:
- 계약서 파일 업로드 (최대 3개)
- 분석 결과 시각화 (6개 그래프 + 표)
- 계약 조건 수정 시뮬레이션
- 법률 검색 (Phase 2+)

**기술 스택**:
- Streamlit (프레임워크)
- Plotly (그래프)
- NetworkX (계약 관계 그래프)

**포트**: 8000

---

### 3.2 MCP 서버 (8001번 포트)

**역할**: 웹사이트와 백엔드 간 통신 계층

**특징**:
- Streamable HTTP 방식으로 구현
- 웹사이트의 MCP 클라이언트와 통신
- 10개 Tool 제공

**포트**: 8001 (사용 가능 여부 먼저 확인)

**기술 스택**:
- FastAPI 또는 Flask (HTTP 서버)
- MCP SDK (Python)

---

### 3.3 Python 백엔드 알고리즘

#### 3.3.1 계약서 파싱 (parse_contract)

```
PDF/DOCX/TXT 파일 → 텍스트 추출 → Claude API
                                    ↓
                          계약 정보 추출 (25개)
                                    ↓
                          데이터 검증 (1차)
                                    ↓
                     계약 정보 JSON 반환
```

**사용 라이브러리**:
- PyPDF2 (PDF 파싱)
- python-docx (DOCX 파싱)
- Claude API (LLM)

#### 3.3.2 충돌 탐지 (detect_conflicts)

```
계약 A 정보
계약 B 정보    → 1차 필터링 (규칙 기반)
계약 C 정보          ↓
                충돌 후보 식별 (99% 정확도)
                     ↓
                2차 검증 (LLM)
                     ↓
                최종 충돌 판정 (95%+ 정확도)
                     ↓
                 충돌 목록 반환
```

**1차 필터링 규칙** (Phase 1: 8-10개):
- 기간 중복: start1 ≤ end2 AND start2 ≤ end1
- 업무시간: week_hours_A + week_hours_B > 60
- 휴가 중복: vacation_start_A ≤ vacation_end_B AND ...
- 보수 중복: payment_A overlaps payment_B
- 등등

**2차 검증** (LLM):
```python
prompt = f"""
계약 A: {contract_A}
계약 B: {contract_B}
잠정적 충돌: {conflicts}

위 충돌이 실제로 문제가 될까? 근거와 함께 판단해줘.
"""
response = claude_api.call(prompt)
```

#### 3.3.3 그래프 생성 (build_contract_graph)

```
충돌 목록 → NetworkX 그래프
              ↓
        계약 간 연결 관계 분석
              ↓
        Plotly로 시각화
              ↓
        6개 그래프 생성
```

**6개 그래프**:
1. 계약 관계 그래프: 계약 노드 + 충돌 에지
2. 업무시간 막대: 계약별 주당 시간
3. 기간 타임라인: 시간축상 계약 기간
4. 충돌 유형 분포: 유형별 건수
5. 수정 전후 비교: 조건 변경 효과
6. 개정 이력: 법률 변경 타임라인

---

### 3.4 데이터베이스 (SQLite)

**역할**: 계약서 정보 및 분석 결과 저장

**테이블 구조**:

#### contracts 테이블
```sql
CREATE TABLE contracts (
    contract_id TEXT PRIMARY KEY,
    file_name TEXT,
    contract_type TEXT,  -- '용역', '근로' 등
    party_name TEXT,
    party_role TEXT,     -- '발주자', '수행사' 등
    amount INTEGER,
    start_date DATE,
    end_date DATE,
    working_hours_per_week INTEGER,
    vacation_days INTEGER,
    security_required BOOLEAN,
    ip_ownership TEXT,
    -- ... 25개 항목 모두
    created_at TIMESTAMP,
    updated_at TIMESTAMP,
    raw_data JSON        -- 계층적 추가 데이터
);
```

#### conflicts 테이블
```sql
CREATE TABLE conflicts (
    conflict_id TEXT PRIMARY KEY,
    contract_a_id TEXT,
    contract_b_id TEXT,
    conflict_type TEXT,  -- '기간_중복', '업무시간_초과' 등
    severity TEXT,       -- 'critical', 'warning', 'info'
    description TEXT,
    detected_at TIMESTAMP,
    resolved BOOLEAN DEFAULT FALSE
);
```

#### analysis_history 테이블
```sql
CREATE TABLE analysis_history (
    analysis_id TEXT PRIMARY KEY,
    contracts JSON,      -- 분석 대상 계약 ID 목록
    result JSON,         -- 분석 결과
    created_at TIMESTAMP
);
```

---

### 3.5 AWS 서비스

#### 3.5.1 S3 (법률 자료 저장)

**경로**: `gachon-genai-07/contractsync-ai/`

**구조**:
```
contractsync-ai/
├── civil_law/
│   ├── 민법_2024.txt
│   └── 민법_개정_이력.json
├── labor_law/
│   ├── 근로기준법_2024.txt
│   └── 근로기준법_개정_이력.json
├── ...
└── metadata/
    └── last_sync_date.json
```

#### 3.5.2 AWS Knowledge Base (법률 검색)

**KB ID**: JZQZFVCCR1

**용도**: RAG (Retrieval-Augmented Generation)

**검색 프로세스**:
```
사용자 쿼리 (예: "지식재산권 소유권 규정")
        ↓
AWS KB 검색 (Vector 유사도)
        ↓
관련 법조 반환 (민법, 근로기준법 등)
        ↓
Claude API로 해석
        ↓
사용자에게 공식 법령 근거와 함께 제시
```

---

## 4. 데이터 흐름

### 4.1 계약서 분석 흐름

```
1. 사용자가 웹사이트에서 계약서 업로드
   (PDF, DOCX, TXT 최대 3개)
                    ↓
2. Streamlit이 파일을 받아 임시 저장
                    ↓
3. MCP 클라이언트가 parse_contract 호출
                    ↓
4. MCP 서버의 parse_contract 실행
   - PyPDF2/python-docx로 텍스트 추출
   - Claude API로 25개 항목 추출
   - SQLite에 저장
                    ↓
5. register_contract 호출하여 DB 등록
                    ↓
6. detect_conflicts 호출하여 충돌 탐지
   - 1차: 규칙 기반 필터링
   - 2차: LLM 검증
                    ↓
7. build_contract_graph 호출하여 그래프 생성
                    ↓
8. generate_report 호출하여 최종 보고서 작성
                    ↓
9. Streamlit이 결과를 그래프와 표로 시각화
   후 사용자에게 표시
```

### 4.2 계약 조건 수정 시뮬레이션 흐름

```
1. 사용자가 웹사이트에서 기존 계약 선택
   후 조건 수정 (예: 업무시간 40시간 → 50시간)
                    ↓
2. Streamlit이 수정된 조건을 임시 저장
                    ↓
3. detect_conflicts 재호출
   - 수정된 조건으로 충돌 탐지
                    ↓
4. build_contract_graph 재호출
                    ↓
5. 수정 전후 비교 그래프 생성
                    ↓
6. 사용자에게 "이 조건으로 바꾸면 충돌 감소"
   등의 결과 제시
```

### 4.3 법률 검색 흐름 (Phase 2+)

```
1. 사용자가 웹사이트에서 법률 검색
   (예: "지식재산권 소유권")
                    ↓
2. MCP 클라이언트가 search_contract_law 호출
                    ↓
3. MCP 서버가 AWS KB에 검색 요청
                    ↓
4. KB가 관련 법조 반환 (Vector 유사도 기반)
                    ↓
5. Claude API로 검색 결과 해석
                    ↓
6. 법령명, 조문 번호, 시행일, 출처 함께 반환
                    ↓
7. 웹사이트에서 결과 표시
```

### 4.4 법률 개정 감시 및 재검증 흐름 (Phase 2+)

```
[자동 스케줄러: 주 1회 실행]
   ↓
1. check_law_updates 호출
   - 공식 법령 API/데이터 확인
   - 변경 항목 식별
                    ↓
2. 변경사항 있으면 sync_knowledge_base 호출
   - S3에 새 법령 데이터 저장
   - AWS KB 자동 동기화
                    ↓
3. revalidate_contracts 호출
   - 기존 모든 계약서 재분석
   - 새로운 법률 위반 항목 발견
                    ↓
4. 사용자에게 경고 알림
   (예: "민법 개정 (2024.12.15)으로 계약 A
    재검증 결과: 새로운 위반 1개 발견")
```

---

## 5. 하이브리드 데이터 구조

### 5.1 계약 정보 JSON 예시

```json
{
  // 플랫 접근 (충돌 탐지용)
  "contract_id": "A001",
  "contract_type": "용역",
  "amount": 10000000,
  "start_date": "2024-01-01",
  "end_date": "2024-12-31",
  "working_hours_per_week": 40,
  "vacation_days": 20,
  "security_required": true,
  "ip_ownership": "발주자",
  
  // 계층적 접근 (상세 분석용)
  "categories": {
    "parties": {
      "primary": {
        "name": "회사 A",
        "role": "발주자",
        "contact": "..."
      }
    },
    "financial_terms": {
      "amount": 10000000,
      "payment_method": "월별",
      "payment_condition": "말일 정산"
    },
    "work_terms": {
      "working_hours": {
        "per_week": 40,
        "start_time": "09:00",
        "end_time": "18:00"
      },
      "vacation": {
        "days": 20,
        "holiday_policy": "공휴일 휴무"
      }
    },
    "security_terms": {
      "required": true,
      "duration": "2년",
      "scope": "회사 정보 및 고객 정보"
    },
    "ip_terms": {
      "ownership": "발주자",
      "secondary_use": false
    }
  }
}
```

---

## 6. 충돌 탐지 규칙 (Phase 1)

### 1차 필터링 규칙 (Python)

```python
# 1. 기간 중복 충돌
def check_period_overlap(contract_a, contract_b):
    return (contract_a['start_date'] <= contract_b['end_date'] and
            contract_b['start_date'] <= contract_a['end_date'])

# 2. 업무시간 초과
def check_working_hours_conflict(contract_a, contract_b):
    total_hours = (contract_a['working_hours_per_week'] + 
                   contract_b['working_hours_per_week'])
    return total_hours > 60

# 3. 휴가 중복
def check_vacation_overlap(contract_a, contract_b):
    # vacation_start, vacation_end 비교
    ...

# ... 등등 8-10개 규칙
```

### 2차 검증 (LLM)

```python
def verify_conflict_with_llm(conflict, contracts):
    prompt = f"""
    다음 충돌이 실제로 문제가 될까?
    
    충돌: {conflict['type']}
    계약 A: {contracts['A']['summary']}
    계약 B: {contracts['B']['summary']}
    
    근거와 함께 판단해줘:
    1. 충돌 여부 (충돌함/충돌하지 않음)
    2. 위험도 (높음/중간/낮음)
    3. 근거
    """
    response = claude_api.call(prompt)
    return response
```

---

## 7. MCP 직접 연결 방식

### 7.1 웹사이트 ↔ MCP 서버 연결

**연결 방식**: Streamable HTTP (MCP 프로토콜)

**포트**: 8001 (기본값, 사용 가능 여부 먼저 확인)

**MCP 클라이언트 코드** (Streamlit 내부):

```python
from mcp import Client

# MCP 서버에 연결
client = Client(
    server_params={"host": "localhost", "port": 8001}
)

# Tool 목록 조회
tools = client.list_tools()

# Tool 호출
result = client.call_tool(
    name="parse_contract",
    arguments={"file_path": "/tmp/contract.pdf"}
)
```

### 7.2 MCP 서버 설정

**MCP 서버 실행 명령어**:
```bash
cd /home/ec2-user/contractsync-ai
python -m mcp.server run src/mcp_server.py --port 8001
```

**MCP 서버 테스트**:
```bash
# tools/list 테스트
curl http://localhost:8001/tools/list

# tools/call 테스트
curl -X POST http://localhost:8001/tools/call \
  -H "Content-Type: application/json" \
  -d '{"tool": "parse_contract", "arguments": {"file": "contract.pdf"}}'
```

---

## 8. 보안 아키텍처

### 8.1 인증 (Authentication)

```
사용자 입력 (로그인)
        ↓
Streamlit 세션 저장
        ↓
로그인 확인 후 접근 허용
```

**구현**: Streamlit `@st.cache_resource`로 세션 관리

### 8.2 데이터 보호

```
웹사이트 ←→ MCP 서버 (HTTPS, MCP 프로토콜)
              ↓
        SQLite (로컬 저장, 암호화 미적용 Phase 1)
              ↓
        .gitignore (계약서, 개인정보 제외)
```

### 8.3 액세스 제어

```
로컬 EC2만 8000, 8001 포트 접근 가능
(기본 설정, 필요시 확장)
```

---

## 9. 확장성 고려사항

### 9.1 Phase 1 → Phase 2 전환

```
Phase 1의 필수 기능이 완성되면:
1. MCP 추가 5개 Tool 구현
2. AWS KB 법률 데이터 확대
3. 자동 감시 스케줄러 추가
4. 조항 충돌 탐지 규칙 확대 (20개)
5. 법률 위반 판정 규칙 추가 (30개)
```

### 9.2 새 계약 유형 추가

```
예: 판매 계약 추가
1. 판매 계약 특화 25개 항목 정의
2. 판매 계약 충돌 규칙 정의 (8-10개)
3. 판매 관련 법률 (상법, 소비자보호법 등) 추가
4. 웹사이트 UI에 "판매 계약" 옵션 추가
```

---

## 10. 배포 환경

### 10.1 개발 환경
```
AWS EC2 (Amazon Linux)
Python 3.12.13
포트: 8000 (Streamlit), 8001 (MCP)
```

### 10.2 디렉토리 구조
```
/home/ec2-user/contractsync-ai/
├── src/
│   ├── app.py              # Streamlit 메인
│   ├── mcp_server.py       # MCP 서버
│   ├── algorithms.py       # 충돌 탐지 등
│   ├── database.py         # SQLite
│   └── utils.py            # 유틸리티
├── docs/
│   ├── proposal.md
│   ├── grilling.md
│   ├── architecture.md
│   └── development_plan.md
├── data/
│   └── contracts.db        # SQLite DB
├── tests/
│   └── test_*.py
└── README.md
```

---

**아키텍처 설계 완료일**: 2026-12-12  
**상태**: 최종 검토 대기 중
