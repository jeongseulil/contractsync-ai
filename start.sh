#!/bin/bash
# ContractSync AI 실행 스크립트

# 가상환경 활성화
source venv/bin/activate 2>/dev/null || . venv/Scripts/activate 2>/dev/null

# .env 로드
if [ -f ".env" ]; then
    export $(cat .env | grep -v '^#' | xargs)
fi

# Streamlit 실행
echo "📋 ContractSync AI 시작..."
echo "접속 주소: http://localhost:8000"
echo ""
python3 -m streamlit run src/app.py --server.port 8000 --logger.level=info
