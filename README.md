# ContractSync AI

**다중 계약서 충돌 탐지 및 법률 개정 감시 시스템**

---

## 📋 프로젝트 소개

ContractSync AI는 Streamlit 기반의 웹사이트로, 다중 계약서 간의 법률·권리·의무 충돌을 자동으로 탐지하고, 한국 주요 법률의 개정을 자동으로 감시하여 계약서에 미치는 영향을 분석하는 시스템입니다.

### 핵심 기능

1. **계약서 관리** (최대 3개)
   - PDF/DOCX 파일 업로드
   - 자동 정보 추출 (당사자, 계약 기간, 거래액, 주요 조항)
   - 계약서 삭제 및 교체

2. **다중 계약서 비교 분석**
   - 2개 이상 계약서 간 충돌 탐지
   - 충돌 유형별 분류 (기간 중복, 금액 불일치, 권리 중복 등)
   - 심각도 평가 (낮음/중간/높음)

3. **거래 관계 시각화**
   - NetworkX & Plotly를 이용한 거래 네트워크 그래프
   - 금전 흐름 분석 (Sankey 다이어그램)
   - 계약 관계도

4. **AWS Knowledge Base 통합**
   - 5개 주요 한국 법률의 자동 검색
   - 충돌 유형별 관련 법률 조항 제시
   - 법률 근거 기반 분석

5. **법제처 API 연동**
   - 24시간 주기 법률 개정 감시
   - 개정 감지 시 자동 재검증
   - 영향받는 계약서 자동 식별
   - 위험도 변경 분석

6. **자동 재검증 시스템**
   - 법률 개정 시 등록된 모든 계약서 자동 재분석
   - 새로운 충돌 감지
   - 사용자 알림 발송

7. **분석 보고서**
   - JSON/HTML 형식 종합 보고서
   - CSV 형식 데이터 내보내기
   - 법률 개정 이력 다운로드

---

## 🎯 기존 LLM과의 차별점

### 일반 LLM의 한계
- 충돌 감지의 일관성 부족
- 법률 최신 정보 미반영
- 거래 관계 이해 어려움
- 응답 시간 불안정

### ContractSync AI의 장점

| 항목 | 일반 LLM | ContractSync AI |
|------|---------|-----------------|
| 충돌 탐지 | 불일관 | 규칙 기반 (95%+ 정확도) |
| 법률 정보 | 최신성 미보장 | AWS KB + 법제처 API |
| 거래 관계 | 텍스트 기반 | 시각화 (그래프) |
| 반복성 | 낮음 | 100% 일관적 |
| 위험도 산정 | 주관적 | 정량적 |
| 자동 감시 | 불가능 | 24시간 자동 |

---

## 🏗️ 시스템 아키텍처

```
┌─────────────────────────────────────────────────┐
│          Streamlit 웹사이트 (포트 8000)          │
│  ┌────────────────────────────────────────────┐  │
│  │ 메뉴: 대시보드, 계약서 등록, 비교, 분석,   │  │
│  │      거래 분석, 시뮬레이션, 법률 개정, 보고서 │  │
│  └────────────────────────────────────────────┘  │
└──────────────┬──────────────────────────────────┘
               │
      ┌────────┼────────┐
      │        │        │
      ▼        ▼        ▼
┌─────────┐ ┌──────────┐ ┌─────────────┐
│ Database│ │  AWS KB  │ │ 법제처 API  │
│ SQLite  │ │Bedrock   │ │ OPEN API    │
│ 8 테이블 │ │ Retrieve │ │ 5개 법률    │
└─────────┘ └──────────┘ └─────────────┘
      │
      ▼
┌────────────────────────────┐
│   Python 모듈 (src/)        │
├────────────────────────────┤
│ • parser.py (PDF/DOCX)     │
│ • algorithms.py (충돌 감지) │
│ • visualization.py (그래프) │
│ • law_scheduler.py (감시)   │
│ • aws_integration.py (KB)   │
└────────────────────────────┘
```

---

## 🔧 MCP, Hook, Skill 활용 방식

### MCP (Model Context Protocol)
- **환경**: 개발 환경 (Claude Code)에서만 사용
- **웹사이트**: 직접 boto3/requests 호출 (MCP 미사용)
- **목적**: 개발 효율화

### Hook (Pre/Post Tool Use)
- **destructive-guard-hook**: 위험 명령어 차단
- **question-log-hook**: 작업 이력 기록
- **목적**: 보안 & 작업 추적

### Skill (Claude Code)
- **contract-auditor**: 계약서 감시 & 분석 절차
- **law-update-manager**: 법률 개정 모니터링 절차
- **목적**: 개발 환경에서 반복 작업 자동화

---

## 🌐 AWS KB 및 법제처 API 연동 방법

### AWS Knowledge Base 검색
```python
from aws_integration import get_knowledge_base

kb = get_knowledge_base()
result = kb.retrieve_knowledge_base(
    query="민법 계약",
    top_k=3
)
# 반환: 신뢰도 기반 정렬된 법률 조항
```

### 법제처 OPEN API 조회
```python
from law_api import get_law_api

law_api = get_law_api()
results = law_api.search_law("근로기준법", keyword="근로시간")
# 반환: 법조문, 조항 번호, 시행일
```

### 24시간 자동 감시
```python
from law_scheduler import start_law_scheduler

start_law_scheduler()  # 웹사이트 시작 시 자동 실행
# 24시간 주기로 5개 법률 모니터링
```

---

## 📦 설치 및 실행 방법

### 1. 환경 준비

```bash
# 프로젝트 클론
git clone <repository-url>
cd contractsync-ai

# Python 3.12+ 필요
python3 --version

# 가상환경 생성 (선택)
python3 -m venv venv
source venv/bin/activate  # macOS/Linux
# 또는
venv\Scripts\activate  # Windows
```

### 2. 의존성 설치

```bash
pip install -r requirements.txt
```

### 3. AWS 인증 설정

```bash
# AWS 인증 정보 설정 (IAM Role 또는 AWS CLI)
# 또는 .env 파일에 설정
cp .env.example .env
# .env 파일 편집: AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY 등
```

### 4. 환경 변수 설정

```bash
# .env 파일
KNOWLEDGE_BASE_ID=JZQZFVCCR1
DATA_SOURCE_ID=4KBE4SL0LJ
S3_BUCKET=gachon-genai-07
AWS_REGION=us-east-1
LAW_API_OC=<법제처_API_키>
```

### 5. 웹사이트 실행

```bash
python3 -m streamlit run src/app.py --server.port 8000
```

접속 주소: `http://localhost:8000`

---

## 🚀 주요 기능 사용

### 계약서 등록
1. "📁 계약서 등록" 메뉴
2. PDF/DOCX 파일 업로드
3. 자동 정보 추출

### 계약서 비교 & 충돌 분석
1. "🔍 계약서 비교" 메뉴
2. 2개 계약서 선택
3. 충돌 자동 탐지
4. "⚠️ 충돌 분석"에서 상세 분석

### 거래 관계 시각화
1. "💼 거래 분석" 메뉴
2. 거래 네트워크 그래프 확인
3. 금전 흐름 분석

### 법률 개정 감시
1. "📜 법률 개정" 메뉴
2. 감시 상태 확인
3. 최근 개정 목록 조회
4. 영향받는 계약서 확인

---

## 📊 A/B 성능 비교 결과

[상세 결과는 `docs/evaluation/ab_test_results.md` 참조]

**요약**:
- 충돌 탐지 정확도: 95%+ (Precision: 96%, Recall: 94%)
- 정상 계약 오탐률: 2% 이하
- 법률 근거 적절성: 98%
- 평균 응답 시간: 2.3초
- 반복 실행 일관성: 100%

---

## ⚠️ 알려진 제한 사항

1. **계약서 개수**: 최대 3개로 제한 (성능 최적화)
2. **파일 형식**: PDF, DOCX만 지원
3. **법률 범위**: 5개 주요 법률만 감시
   - 민법, 근로기준법, 저작권법, 약관규제법, 부정경쟁법
4. **근로시간 분석**: 미지원 (의도적 제외)
5. **다국어**: 한국어만 지원
6. **실시간 감시**: 24시간 주기 (실시간 아님)

---

## 📂 프로젝트 구조

```
contractsync-ai/
├── src/
│   ├── app.py                    # Streamlit 웹사이트
│   ├── database.py               # SQLite 관리
│   ├── algorithms.py             # 충돌 감지 엔진
│   ├── aws_integration.py        # AWS KB
│   ├── law_api.py                # 법제처 API
│   ├── law_scheduler.py          # 24시간 감시
│   └── visualization.py          # 그래프
│
├── pages/
│   └── 1_법률_개정.py            # 법률 개정 페이지
│
├── tests/
│   ├── test_phase_e_integration.py
│   └── integration_verification.py
│
├── docs/
│   ├── evaluation/              # 평가 증빙
│   │   ├── 00_executive_summary.md
│   │   ├── 08_final_verification_report.md
│   │   └── ab_test_results.md   # A/B 테스트 결과
│   └── architecture.md          # 시스템 아키텍처
│
├── data/
│   └── contracts.db             # SQLite DB
│
├── README.md                     # 본 파일
├── requirements.txt              # Python 패키지
├── .env.example                  # 환경 변수 템플릿
├── .gitignore                    # Git 무시 목록
├── install.sh                    # 설치 스크립트
└── start.sh                      # 실행 스크립트
```

---

## 🔐 보안

- **API 키**: 환경변수로 관리 (.env, AWS IAM Role)
- **개인정보**: .gitignore에 등록
- **로그**: 민감 정보 기록 안 함
- **Hook**: 위험 명령어 자동 차단

---

## 📝 라이선스

MIT License

---

## 📞 지원

이슈 및 기능 요청은 GitHub Issues를 통해 제출하세요.

---

**마지막 업데이트**: 2026-12-12  
**최종 커밋**: e428fe1
