#!/bin/bash
# ContractSync AI 설치 스크립트

set -e

echo "================================"
echo "ContractSync AI 설치 시작"
echo "================================"

# 1. Python 버전 확인
echo ""
echo "✓ Python 버전 확인..."
python3 --version || { echo "❌ Python 3.12+ 필요"; exit 1; }

# 2. 가상환경 생성 (선택)
if [ ! -d "venv" ]; then
    echo "✓ 가상환경 생성..."
    python3 -m venv venv
fi

# 3. 가상환경 활성화
echo "✓ 가상환경 활성화..."
source venv/bin/activate 2>/dev/null || . venv/Scripts/activate 2>/dev/null

# 4. pip 업그레이드
echo "✓ pip 업그레이드..."
pip install --upgrade pip setuptools wheel -q

# 5. 의존성 설치
echo "✓ 패키지 설치..."
pip install -r requirements.txt -q

# 6. 디렉토리 생성
echo "✓ 디렉토리 생성..."
mkdir -p data
mkdir -p logs

# 7. .env 파일 확인
if [ ! -f ".env" ]; then
    echo "⚠️ .env 파일이 없습니다."
    echo "   .env.example을 .env로 복사하고 필요한 정보를 입력하세요."
    cp .env.example .env
fi

# 8. 데이터베이스 초기화
echo "✓ 데이터베이스 초기화..."
python3 -c "from src.database import init_database; init_database(); print('✓ DB 초기화 완료')" 2>/dev/null || echo "⚠️ DB 초기화 중 경고 발생"

echo ""
echo "================================"
echo "✅ 설치 완료!"
echo "================================"
echo ""
echo "다음 단계:"
echo "1. .env 파일 편집: AWS 인증 정보 및 API 키 입력"
echo "2. 웹사이트 실행: ./start.sh 또는 streamlit run src/app.py"
echo ""
