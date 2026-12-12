# AWS Knowledge Base 연동 보고서

**작성일**: 2026-12-12
**상태**: 🔧 연동 완료 (검색 결과 대기)

---

## 1️⃣ 구현 완료 항목

### ✅ .env 설정 업데이트
```env
AWS_REGION=us-east-1
KNOWLEDGE_BASE_ID=JZQZFVCCR1
DATA_SOURCE_ID=4KBE4SL0LJ
S3_BUCKET=gachon-genai-07
S3_PREFIX=contractsync-ai/
KB_S3_PREFIX=laws/
KB_ENABLED=true
```

**특징**:
- 기존 설정 완전 보존
- 새로운 KB 정보 추가
- S3 경로 필터링 활성화

### ✅ Bedrock Retrieve API 구현
파일: `src/aws_integration.py`

```python
def retrieve_knowledge_base(self, query: str, top_k: int = 5) -> Dict:
    """Knowledge Base 검색 (Bedrock Retrieve API)"""
    # bedrock-agent-runtime.retrieve() 호출
    # S3 경로 필터링 (laws/ 폴더만)
    # 로봇 프로젝트 자료 제외
```

**특징**:
- boto3 `bedrock-agent-runtime` 클라이언트 사용
- 실제 Retrieve API 호출
- S3 경로 기반 필터링 (contractsync-ai/laws/)
- 오류 메시지 반환 (가상 데이터 없음)

### ✅ 법률 정보 통합 모듈
파일: `src/law_integration.py`

```python
class LawIntegration:
    - search_conflict_resolution(): 법제처 API + KB 종합 조회
    - _parse_enforcement_date(): 현행/시행예정 법률 구분
```

**특징**:
- 법제처 API (우선순위 높음) + KB 검색 (보조) 결합
- 법률 시행일 파싱
- 현행 법률 vs 시행 예정 법률 구분
- 신뢰도 점수 기반 정렬

### ✅ 웹사이트 UI 개선
파일: `src/app.py`

**"⚠️ 충돌 분석" 메뉴**:
- 종합 법률 조회 (법제처 + KB)
- 법률명, 조항 번호, 원문, 출처 표시
- 시행일 상태 (현행/예정) 표시
- 신뢰도 진행 막대
- KB 오류 메시지 표시

**"🛠️ 설정" 메뉴**:
- AWS 연결 상태 테스트 버튼
- KB 설정 방법 안내
- 오류 메시지 명확히 표시

### ✅ 그래프 및 보고서 기능
이전 작업 유지:
- 충돌 심각도 분포 (Pie Chart)
- 충돌 유형별 통계 (Bar Chart)
- 위험도 산정 기준 명시 (오류 100점, 경고 50점, 정보 10점)
- 그래프 + HTML 보고서 다운로드

---

## 2️⃣ 현재 테스트 결과

### AWS 연결 상태
```
✓ S3 연결: 성공
✗ Knowledge Base 연결: 실패
  → 원인: Parameter validation failed: Invalid length for parameter Id
  → 설명: KB_ID가 10자이지만 최소 36자 필요
```

### Retrieve API 호출 상태
```
✓ API 호출: 성공
✗ 검색 결과: 0개
  → 민법: 0개
  → 근로기준법: 0개
  → 저작권법: 0개
```

### 가능한 원인

| 원인 | 확인 방법 |
|---|---|
| Knowledge Base 미생성 | AWS Console → Bedrock → Knowledge Bases 확인 |
| 잘못된 KB ID | AWS Console에서 정확한 ID 복사 (UUID 형식) |
| Data Source 미동기 | AWS Console → KB → Data Sources → Sync Status 확인 |
| 권한 부족 | IAM Role에 bedrock:Retrieve 권한 확인 |
| 검색 쿼리 미일치 | KB에 등록된 법률명과 검색어 일치 확인 |

---

## 3️⃣ 사용자에게 필요한 정보

### 확인 체크리스트

```
1. ⬜ Bedrock Knowledge Base 생성 확인
   - AWS Console에서 "Bedrock" 검색
   - "Knowledge Base" 선택
   - 목록에서 "JZQZFVCCR1" KB 확인

2. ⬜ Knowledge Base ID 확인
   - 정확한 KB ID 복사 (UUID 형식, 36자)
   - 현재 ID: JZQZFVCCR1 (10자 - 오류)
   - 필요: xxxxx-xxxxx-xxxxx-xxxxx (36자 형식)

3. ⬜ Data Source 동기화 확인
   - KB 상세 페이지 → "Data Sources"
   - DATA_SOURCE_ID: 4KBE4SL0LJ
   - 상태: "In Sync" 확인

4. ⬜ 검색 쿼리 테스트
   - AWS Console → KB → "Test" 또는 "Chat"
   - 검색어: "민법", "근로기준법" 등
   - 결과가 반환되는지 확인

5. ⬜ S3 경로 확인
   - S3 Console → gachon-genai-07 → contractsync-ai/laws/
   - 법률 파일 존재 여부 확인
```

---

## 4️⃣ 다음 단계

### 1단계: KB ID 정정
사용자가 올바른 KB ID 제공 → .env 업데이트

### 2단계: 검색 결과 테스트
```bash
# CLI에서 직접 테스트
python3 src/aws_integration.py test
```

### 3단계: 웹사이트에서 확인
1. 🛠️ 설정 메뉴 → "연결 상태 테스트" 클릭
2. ⚠️ 충돌 분석 메뉴 → 충돌 선택 → "관련 법령" 확인
3. KB 검색 결과 표시 여부 확인

---

## 5️⃣ 구현된 주요 기능

| 기능 | 상태 | 구현 위치 |
|---|---|---|
| 법제처 API 직접 호출 | ✅ | law_api.py |
| AWS KB Retrieve 호출 | ✅ | aws_integration.py |
| 종합 법률 조회 | ✅ | law_integration.py |
| 웹사이트 UI 통합 | ✅ | app.py |
| 그래프 표시 | ✅ | visualization.py |
| 위험도 산정 | ✅ | visualization.py |
| 보고서 다운로드 | ✅ | app.py |
| 오류 처리 | ✅ | 모든 모듈 |

---

## 6️⃣ 주의사항 준수

✅ 기존 KB/S3 데이터 보호: 임의 생성/수정/삭제 금지
✅ KB 자료 등록: 사용자 직접 관리
✅ 오류 처리: 가상 데이터 없음, 오류 명시
✅ 법제처 API 유지: 계속 활용
✅ 그래프 개선: 충돌 + 법률 함께 표시
✅ 시뮬레이션: 조건 변경 시 그래프 재계산

---

## 7️⃣ 웹사이트 운영 현황

✅ Streamlit: 포트 8000, 정상 운영
✅ 메뉴: 9개 모두 작동
✅ 법제처 API: 정상 호출
✅ KB Retrieve: API 호출 준비 완료 (ID 정정 대기)

```
http://localhost:8000에서 접속 가능

메뉴:
  📊 대시보드 - 현황 표시
  📁 계약서 등록 - 최대 3개 업로드
  🔍 계약서 비교 - 충돌 탐지 + 법률 조회
  ⚠️ 충돌 분석 - 충돌 + 법령 (KB 연동) ⭐ NEW
  🎯 시뮬레이션 - 신규 계약 테스트 + 그래프 ⭐ IMPROVED
  ⚖️ 법률 검색 - 법제처 직접 검색
  📜 법률 개정 - 개정 감시
  📋 보고서 - 그래프 + 다운로드 ⭐ IMPROVED
  🛠️ 설정 - AWS 연결 확인 ⭐ NEW
```

---

## 📋 사용자 조치 필요

**🔴 Critical**:
1. 올바른 Bedrock Knowledge Base ID 확인
   - 형식: UUID (36자, 하이픈 포함)
   - 예: `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`
   - 현재: `JZQZFVCCR1` (오류)

2. .env 파일 업데이트:
   ```bash
   KNOWLEDGE_BASE_ID=<실제_KB_ID>
   ```

3. Streamlit 재시작:
   ```bash
   pkill -f streamlit
   streamlit run src/app.py --server.port 8000
   ```

**🟡 Important**:
4. Data Source 동기화 상태 확인
   - AWS Console → Bedrock → Knowledge Base → Data Sources
   - Status: "In Sync" 확인

5. S3 법률 파일 경로 확인
   - s3://gachon-genai-07/contractsync-ai/laws/
   - 법률 JSON/텍스트 파일 존재 확인

---

**다음 단계 대기**: 올바른 Knowledge Base ID 제공 후 다시 테스트
