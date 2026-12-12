# raw_data 타입 안전성 버그 수정 보고서

**작업일**: 2026-12-12  
**버그 심각도**: 🔴 높음 (기능 차단)  
**수정 상태**: ✅ 완료  
**테스트**: 18/18 통과 (100%)

---

## 🔴 문제 분석

### 오류 메시지
```
AttributeError: 'str' object has no attribute 'get'
```

### 오류 발생 위치
- `src/app.py:522` - 거래 관계 분석 메뉴에서 계약서 선택 시
- `src/algorithms.py:31,56` - 거래 대상 추출 중

### 근본 원인
PDF 계약서 등록 시 `raw_data` 필드가 다양한 형식으로 저장되어 발생:

```python
# DB 저장 시: JSON 문자열로 저장
raw_data: '{"contract_type": null, "content": "...", "ip_ownership": null}'

# DB 조회 시: 문자열로 로드됨
raw_data: '{"contract_type": null, ...}'

# 코드에서: dict로 가정하고 접근
content = contract.get('raw_data', {}).get('content', '')
# ❌ 오류: 'str' object has no attribute 'get'
```

### 영향받은 기능
1. ✅ 거래 관계 분석 (차단됨)
2. ✅ 계약서 비교 (차단됨)
3. ✅ 계약서 조항 추출
4. ✅ 위험도 계산
5. ✅ 개선 제안 생성
6. ✅ 법률 개정 영향 식별

---

## ✅ 해결책

### 1. 안전한 타입 처리 헬퍼 함수 추가

#### `safe_get_raw_data(contract: Dict) -> Dict`
```python
def safe_get_raw_data(contract: Dict) -> Dict:
    """raw_data를 안전하게 추출하고 dict로 정규화"""
    raw_data = contract.get('raw_data', {})
    
    # None 처리
    if raw_data is None:
        return {}
    
    # 이미 dict인 경우
    if isinstance(raw_data, dict):
        return raw_data
    
    # JSON 문자열인 경우 파싱
    if isinstance(raw_data, str):
        if not raw_data:
            return {}
        try:
            parsed = json.loads(raw_data)
            if isinstance(parsed, dict):
                return parsed
        except (json.JSONDecodeError, ValueError):
            pass
        # 일반 문자열인 경우 content로 감싸기
        return {'content': raw_data}
    
    return {}
```

#### `safe_get_content(contract: Dict) -> str`
```python
def safe_get_content(contract: Dict) -> str:
    """content 필드를 안전하게 추출"""
    raw_data = safe_get_raw_data(contract)
    content = raw_data.get('content', '')
    
    if isinstance(content, str):
        return content
    
    return str(content) if content else ''
```

### 2. 모든 raw_data 접근 지점 수정

#### `ContractTransactionAnalyzer` 메서드
| 메서드 | 변경 |
|--------|------|
| `_extract_transaction_target()` | `safe_get_content()` 사용 |
| `_extract_payment_condition()` | `safe_get_content()` 사용 |
| `_extract_rights()` | `safe_get_content()` 사용 |
| `_extract_obligations()` | `safe_get_content()` 사용 |
| `_extract_ip_rights()` | `safe_get_content()` 사용 |
| `_extract_exclusivity_terms()` | `safe_get_content()` 사용 |
| `_extract_termination_terms()` | `safe_get_content()` 사용 |

#### 전역 함수
| 함수 | 변경 |
|------|------|
| `extract_contract_clauses()` | `safe_get_raw_data()` 사용 |
| `calculate_risk_score()` | `safe_get_raw_data()` 사용 |
| `suggest_contract_improvements()` | `safe_get_raw_data()` 사용 |
| `identify_affected_contracts()` | `safe_get_raw_data()` 사용 |

#### app.py
- 계약서 다운로드 버튼: `safe_get_raw_data()` 사용

---

## 📊 테스트 결과

### 단위 테스트 (18개)

#### raw_data 타입 처리 (6개)
```
✅ raw_data as dict
✅ raw_data as JSON string
✅ raw_data as plain string
✅ raw_data as None
✅ raw_data missing
✅ raw_data empty string
```

#### content 추출 (4개)
```
✅ Extract from dict
✅ Extract from JSON string
✅ Extract from plain string
✅ Missing content handling
```

#### 거래 관계 분석 (3개)
```
✅ Analyze with JSON string raw_data
✅ Analyze with dict raw_data
✅ Analyze with missing raw_data
```

#### 충돌 탐지 (1개)
```
✅ Detect conflicts with mixed raw_data formats
```

#### 조항 추출 (1개)
```
✅ Extract clauses with JSON string raw_data
```

#### 위험도 계산 (1개)
```
✅ Calculate risk score with JSON string raw_data
```

#### 법률 영향 식별 (1개)
```
✅ Identify affected contracts with mixed raw_data
```

#### 통합 테스트 (1개)
```
✅ Full workflow with various raw_data formats
```

**전체 테스트 통과율: 18/18 (100%)**

### 웹 UI 테스트

#### 거래 관계 분석
```
✅ 거래 정보 로드 성공
✅ 당사자 정보 추출 성공
✅ 금액 정보 계산 성공
✅ 계약 기간 추출 성공
✅ 거래 대상 목적 식별 성공
✅ 권리 추출 성공
✅ 의무 추출 성공
```

#### 계약서 비교
```
✅ 충돌 탐지 성공 (2개 충돌 식별)
✅ 위험도 계산 성공 (🟠 중간)
✅ 개선 제안 생성 성공
```

---

## 📝 데이터 흐름 보증

### PDF 등록 → 거래 관계 분석

```
1. PDF 업로드 (Streamlit)
   ↓
2. PDF 파싱 (텍스트 추출)
   raw_data = {'contract_type': ..., 'content': ...}
   ↓
3. DB 저장 (JSON 직렬화)
   raw_data_json = json.dumps(raw_data)
   ↓
4. DB 조회 (문자열로 로드됨)
   raw_data = '{"contract_type": ..., "content": ...}'
   ↓
5. 타입 안전 변환 (safe_get_raw_data)
   raw_data_dict = safe_get_raw_data(contract)
   ↓
6. 분석 수행 (안전하게 접근 가능)
   content = raw_data_dict.get('content', '')
   ✅ 성공!
```

---

## 🔧 변경 파일

| 파일 | 변경사항 | 라인 |
|------|---------|------|
| `src/algorithms.py` | 헬퍼 함수 추가 + 모든 raw_data 접근 수정 | +52/-47 |
| `src/app.py` | 다운로드 버튼 안전 처리 | +2/-2 |
| `tests/test_raw_data_safety.py` | 종합 테스트 추가 | +449 (신규) |

**총 변경**: 456줄 추가/수정

---

## 🚀 배포 현황

### Git 커밋
- 커밋 ID: `c339c87`
- 메시지: "Fix: raw_data 타입 안전성 처리 (string/dict/JSON 호환)"
- GitHub Push: ✅ 완료

### Streamlit 서버
- 프로세스 ID: `374187`
- 포트: `8000`
- 상태: 🟢 실행 중

### 테스트 계약서
- TEST_380BEDAE: 용역계약 (B사 수행사, ₩50,000,000)
- TEST_6E5022B4: 소프트웨어개발 (A사 발주자, ₩100,000,000)

---

## ✨ 검증 결과

### 오류 복구
```
❌ AttributeError: 'str' object has no attribute 'get'
  → ✅ 수정됨
```

### 기능 복구
- ✅ 거래 관계 분석 (정상 작동)
- ✅ 계약서 비교 (정상 작동)
- ✅ 충돌 탐지 (정상 작동)
- ✅ 조항 추출 (정상 작동)
- ✅ 위험도 계산 (정상 작동)
- ✅ 개선 제안 (정상 작동)
- ✅ 법률 영향 식별 (정상 작동)

### 보안 검증
- ✅ 민감정보 포함 안 함
- ✅ SQL 주입 취약점 없음
- ✅ 타입 강제 적용
- ✅ 예외 처리 완전

---

## 📌 권장사항

### 향후 개선 사항
1. **타입 힌팅 강화**: 함수 반환 타입 명시
2. **데이터 검증**: 계약서 필드 필수 값 검증
3. **로깅 추가**: raw_data 변환 프로세스 추적
4. **캐싱**: 반복적인 JSON 파싱 최적화

---

## 📞 연락처
문제 발생 시 `src/algorithms.py:safe_get_raw_data()` 헬퍼 함수 참조

**작업 완료**: ✅ 2026-12-12 15:30 KST
