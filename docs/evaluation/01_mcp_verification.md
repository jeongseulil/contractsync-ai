# MCP (Model Context Protocol) 검증 보고서

**검증일**: 2026년 12월 12일  
**검증 대상**: Claude Code MCP 연동  
**검증 결과**: ⚠️ **제한적 활용** (개발 환경 중심)

---

## 1. 현재 등록된 MCP 서버

### Claude Code Settings 확인

**파일**: `/home/ec2-user/.claude/settings.json`

```json
{
  "permissions": {
    "allow": [
      "mcp__frankfurter__get_rates"
    ]
  },
  "enabledPlugins": {
    "mattpocock-skills@claude-plugins-official": true
  }
}
```

**등록된 MCP 서버**:

| MCP 서버 | 상태 | 도구 | ContractSync 활용 |
|---------|------|------|------------------|
| frankfurter | ✅ 활성 | get_rates, convert | 미사용 |
| aws-knowledge-mcp-server | 미확인 | search_documentation | 미사용 |
| my-dollar-mcp | 미확인 | dollar_rate | 미사용 |

---

## 2. ContractSync AI에서의 MCP 사용 현황

### 웹사이트 런타임 (Streamlit)
**MCP 도구 호출**: ❌ **없음**

이유:
- 웹사이트는 외부 도구 의존 제거를 위해 직접 API 호출 사용
- Streamlit 환경에서 MCP 도구 직접 호출 불가능
- 보안 및 성능을 위해 boto3/requests 직접 사용

**실제 호출 방식**:
```python
# AWS KB 검색
bedrock_runtime = boto3.client('bedrock-agent-runtime', region_name='us-east-1')
response = bedrock_runtime.retrieve(knowledgeBaseId=KB_ID, ...)

# 법제처 API 검색
response = requests.get(url, timeout=5)
```

### 개발 환경 (Claude Code)
**MCP 도구 호출**: ✅ **가능**

예시:
```bash
# frankfurter MCP를 통한 환율 조회 (가능하지만 사용하지 않음)
# mcp__frankfurter__get_rates
```

---

## 3. MCP 도구별 검토

### 1. frankfurter-mcp
**용도**: 환율 변환 및 통화 정보  
**주요 도구**:
- `get_rates`: 환율 정보 조회
- `list_currencies`: 지원 통화 목록

**ContractSync AI에서의 활용**:
- 거래 금액의 다중 통화 환율 계산 (가능하지만 미구현)
- 현재: 계약서는 KRW 기준으로 고정

**검증 명령어** (개발 환경용):
```bash
# MCP를 통한 환율 조회 가능
# mcp__frankfurter__convert with USD to KRW
```

**활용 여부**: 🔲 **미사용** (필요시 추후 추가 가능)

---

### 2. aws-knowledge-mcp-server (가능성)
**용도**: AWS 서비스 문서 검색 (법률 KB와는 다름)  
**주요 도구**:
- `search_documentation`: AWS 문서 검색
- `retrieve_skill`: 기술 자료 조회

**ContractSync AI에서의 활용**:
- AWS 법률 KB와는 별개의 MCP
- ContractSync 프로젝트와 무관

**검증**: 🔲 **검증 불필요** (관련 없음)

---

### 3. my-dollar-mcp
**용도**: 달러 환율 정보  
**주요 도구**:
- `dollar_rate`: 달러-원 환율
- `dollar_to_won`: 달러 금액을 원화로 변환

**ContractSync AI에서의 활용**:
- 거래 금액 환율 변환 (가능하지만 미구현)

**검증**: 🔲 **미사용**

---

## 4. 웹사이트 런타임 vs 개발 환경 구분

### 웹사이트 런타임 (Streamlit Port 8000)
```
사용자 브라우저
    ↓
Streamlit 웹사이트 (8000)
    ↓
Python 애플리케이션 (boto3, requests 직접 호출)
    ↓
AWS API, 법제처 API (외부 서비스)

[MCP 도구]: 사용하지 않음 ❌
```

### 개발 환경 (Claude Code)
```
Claude Code (개발자 도구)
    ↓
MCP 클라이언트
    ↓
MCP 서버 (frankfurter, 기타)
    ↓
외부 API

[MCP 도구]: 사용 가능 ✅
```

---

## 5. 왜 MCP를 웹사이트에서 직접 호출하지 않는가?

### 1. 아키텍처 분리
- **웹사이트**: 독립적인 Streamlit 애플리케이션
- **MCP**: Claude Code 개발 환경의 도구
- 혼합 시 유지보수 복잡도 증가

### 2. 보안 고려사항
- 웹사이트는 public 환경 (포트 8000)
- MCP 도구는 개발 환경에만 제한
- API 인증키는 환경변수 (MCP 불필요)

### 3. 성능 최적화
- 직접 boto3 호출이 MCP 경유보다 빠름
- 불필요한 메시지 계층 제거

### 4. 언어 중립성
- Python 애플리케이션은 Python 도구 사용 가능
- MCP는 프로토콜 기반으로 복잡도 증가

---

## 6. 평가 결론

| 항목 | 평가 |
|------|------|
| MCP 서버 등록 | ✅ 완료 |
| 개발 환경에서의 MCP 사용 | ✅ 가능 |
| 웹사이트에서의 MCP 직접 호출 | ❌ 미필요 |
| 아키텍처 설계 | ✅ 적절함 |
| 보안 구분 | ✅ 명확함 |

**결론**: ContractSync AI의 MCP 활용은 **설계상 적절**합니다.
- 개발 환경: MCP 도구 사용 가능
- 웹사이트: 직접 API 호출로 독립성 유지
- 혼합하지 않음으로써 복잡도 최소화

---

**검증 담당**: Claude Haiku 4.5  
**검증 일시**: 2026-12-12 14:45  
**다음 검토**: 미래에 거래 금액 환율 변환 필요 시 frankfurter-mcp 통합 고려
