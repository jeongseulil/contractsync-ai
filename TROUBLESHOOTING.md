# ContractSync AI - 문제 해결 가이드

## 🚨 현재 발생한 문제 및 해결책

### 문제 1: 거래 분석 실패 - AttributeError: 'NoneType' object has no attribute 'chat'

**원인**: OpenAI API 키가 설정되지 않음

**해결책**:

#### Step 1: `.env` 파일 확인
```bash
cat /home/ec2-user/contractsync-ai/.env
```

#### Step 2: `.env` 파일에서 OPENAI_API_KEY 주석 해제 및 설정
```bash
# 현재 상태 (❌ 작동 안 함)
# OPENAI_API_KEY=your_openai_api_key_here

# 변경하기
# 1. nano 편집기로 열기
nano /home/ec2-user/contractsync-ai/.env

# 2. 다음 줄 찾기:
# OPENAI_API_KEY=your_openai_api_key_here

# 3. 다음과 같이 변경 (sk-...는 실제 API 키로 교체):
OPENAI_API_KEY=sk-your-actual-openai-api-key-here

# 4. 저장 (Ctrl+X → Y → Enter)
```

#### Step 3: 웹사이트 재시작
```bash
pkill -9 streamlit
sleep 2
streamlit run /home/ec2-user/contractsync-ai/src/app.py --server.port 8000 &
```

#### Step 4: 웹사이트 접속 및 테스트
```
http://localhost:8000
💼 거래 분석 → 🔍 거래 분석 실행 버튼 클릭
```

**OpenAI API 키 얻기**:
1. https://platform.openai.com/api-keys 접속
2. "Create new secret key" 클릭
3. 생성된 키 복사 (한번만 표시됨)
4. `.env` 파일에 붙여넣기

---

### 문제 2: 보고서 다운로드 - 네트워크 오류

**원인**: 
- ReportLab 라이브러리 미설치
- PDF 생성 프로세스 오류
- 메모리 부족

**해결책**:

#### 방법 1: ReportLab 설치 (가장 흔한 원인)
```bash
pip install reportlab
```

#### 방법 2: Python 패키지 재설치
```bash
cd /home/ec2-user/contractsync-ai
pip install -r requirements.txt  # 있으면 실행
pip install reportlab pdfmetrics
```

#### 방법 3: 웹사이트 재시작
```bash
pkill -9 streamlit
sleep 2
streamlit run /home/ec2-user/contractsync-ai/src/app.py --server.port 8000 &
```

#### 방법 4: 한글 폰트 확인
```bash
ls -la /usr/share/fonts/google-droid-sans-fonts/DroidSansFallbackFull.ttf
```

만약 없으면 설치:
```bash
apt-get install fonts-droid-fallback
```

---

## ✅ 올바른 작업 순서

1. **API 키 설정** ✅ (위의 문제 1 참고)
2. **웹사이트 접속** (http://localhost:8000)
3. **계약서 등록** (📁 계약서 등록 메뉴)
4. **거래 분석 실행** (💼 거래 분석 → 🔍 거래 분석 실행)
5. **보고서 생성** (📋 보고서 → 📑 PDF 생성 → ⬇️ PDF 다운로드)

---

## 🔍 디버깅 팁

### 거래 분석 메뉴 오류 메시지 확인
```python
python3 << 'EOF'
import sys
sys.path.insert(0, '/home/ec2-user/contractsync-ai/src')

from gpt_transaction_analyzer import GPTTransactionAnalyzer
from database import init_database, get_all_contracts
from parser import extract_text

init_database()
contracts = get_all_contracts()

if contracts:
    contract = contracts[0]
    text = extract_text(contract.get('file_path', ''))
    
    analyzer = GPTTransactionAnalyzer()
    result = analyzer.analyze_transaction(text, contract.get('contract_id', ''))
    
    print(f"분석 상태: {result.get('analysis_status')}")
    if result.get('error'):
        print(f"오류: {result.get('error')}")
