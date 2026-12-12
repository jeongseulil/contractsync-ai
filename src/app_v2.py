import streamlit as st
import os
import sys
from pathlib import Path
from datetime import datetime
import json
import uuid

# 모듈 import
sys.path.insert(0, str(Path(__file__).parent))
from database import init_database, save_contract, get_all_contracts, delete_contract, save_conflict, get_conflicts, clear_conflicts_for_pair, get_contract
from parser import extract_text, parse_contract_basic
from algorithms import ConflictDetector, calculate_conflict_summary, simulate_new_contract
from visualization import *

# 페이지 설정
st.set_page_config(
    page_title="ContractSync AI",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 한국어 설정
st.markdown("""
    <style>
    * { font-family: 'Noto Sans KR', 'Arial', sans-serif; }
    </style>
""", unsafe_allow_html=True)

# 세션 상태 초기화
if 'contracts' not in st.session_state:
    init_database()
    st.session_state.contracts = {c['contract_id']: c for c in get_all_contracts()}
if 'conflicts' not in st.session_state:
    st.session_state.conflicts = get_conflicts()

UPLOAD_DIR = Path("/home/ec2-user/contractsync-ai/data/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# ==================== 헤더 ====================
st.title("📋 ContractSync AI")
st.markdown("**다중 계약서 간 법률·권리·의무 충돌 자동 탐지 시스템**")
st.divider()

# ==================== 사이드바 ====================
with st.sidebar:
    st.header("🔧 메뉴")
    menu = st.radio("선택하세요", [
        "📊 대시보드",
        "📁 계약서 등록",
        "🔍 계약서 비교",
        "⚠️  충돌 분석",
        "🎯 시뮬레이션",
        "📜 법률 개정",
        "⚙️ MCP 연결",
        "📋 보고서",
        "🛠️ 설정"
    ])

    st.divider()
    st.markdown(f"**상태**: {len(st.session_state.contracts)}/3")
    if st.session_state.contracts:
        for contract_id in st.session_state.contracts:
            st.write(f"• {contract_id}")

# ==================== 메인 콘텐츠 ====================

# 1. 대시보드
if menu == "📊 대시보드":
    st.header("📊 대시보드")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("등록된 계약서", len(st.session_state.contracts), "개")
    with col2:
        st.metric("탐지된 충돌", len(st.session_state.conflicts), "건")
    with col3:
        st.metric("최대 허용", 3, "개")

    st.divider()

    if st.session_state.contracts:
        st.subheader("📋 등록된 계약서")
        contract_list = []
        for cid, cdata in st.session_state.contracts.items():
            contract_list.append({
                "ID": cid,
                "파일": cdata.get('file_name', '—'),
                "유형": cdata.get('contract_type', '미정'),
                "금액": f"{cdata.get('amount', 0):,}" if cdata.get('amount') else "—",
                "기간": cdata.get('start_date', '—') if cdata.get('start_date') else "—"
            })
        st.table(contract_list)

        st.subheader("⚠️ 최근 충돌")
        if st.session_state.conflicts:
            conflict_list = st.session_state.conflicts[:5]
            for c in conflict_list:
                severity_color = {"error": "🔴", "warning": "🟠", "info": "🟡"}.get(c.get('severity'), "⚪")
                st.write(f"{severity_color} {c.get('type')}: {c.get('description')}")
        else:
            st.info("충돌이 없습니다.")
    else:
        st.info("📌 등록된 계약서가 없습니다.")

# 2. 계약서 등록
elif menu == "📁 계약서 등록":
    st.header("📁 계약서 등록")

    col1, col2 = st.columns([2, 1])
    with col1:
        st.markdown(f"**현재: {len(st.session_state.contracts)}/3**")

    if len(st.session_state.contracts) < 3:
        st.divider()

        uploaded_files = st.file_uploader(
            "계약서 파일 선택",
            type=["pdf", "docx", "txt"],
            accept_multiple_files=True
        )

        if uploaded_files:
            if st.button("✅ 계약서 등록", use_container_width=True):
                for uf in uploaded_files:
                    file_path = UPLOAD_DIR / uf.name
                    with open(file_path, "wb") as f:
                        f.write(uf.getbuffer())

                    # 텍스트 추출
                    text = extract_text(str(file_path))

                    # 계약서 분석
                    parsed = parse_contract_basic(text)

                    # DB 저장
                    contract_id = f"CONTRACT_{len(st.session_state.contracts) + 1:03d}"
                    contract_data = {
                        'file_name': uf.name,
                        'file_path': str(file_path),
                        'contract_type': parsed.get('contract_type'),
                        'party_name': parsed.get('party_name'),
                        'party_role': parsed.get('party_role'),
                        'amount': parsed.get('amount'),
                        'start_date': parsed.get('start_date'),
                        'end_date': parsed.get('end_date'),
                        'working_hours_per_week': parsed.get('working_hours_per_week'),
                        'vacation_days': parsed.get('vacation_days'),
                        'security_required': parsed.get('security_required'),
                        'ip_ownership': parsed.get('ip_ownership'),
                        'raw_data': parsed
                    }

                    save_contract(contract_id, contract_data)
                    st.session_state.contracts[contract_id] = contract_data

                st.success(f"✅ {len(uploaded_files)}개 계약서가 등록되었습니다!")
                st.rerun()

        st.divider()
        st.subheader("등록된 계약서")
        for cid, cdata in st.session_state.contracts.items():
            col1, col2 = st.columns([4, 1])
            with col1:
                st.write(f"**{cid}**: {cdata.get('file_name')}")
            with col2:
                if st.button("🗑️ 삭제", key=f"del_{cid}", use_container_width=True):
                    delete_contract(cid)
                    del st.session_state.contracts[cid]
                    st.rerun()
    else:
        st.warning("⚠️ 최대 3개 계약서에 도달했습니다.")

# 3. 계약서 비교
elif menu == "🔍 계약서 비교":
    st.header("🔍 계약서 비교")

    if len(st.session_state.contracts) < 2:
        st.info("📌 2개 이상의 계약서가 필요합니다.")
    else:
        contract_ids = list(st.session_state.contracts.keys())

        col1, col2 = st.columns(2)
        with col1:
            contract_a = st.selectbox("계약서 A", contract_ids, key="compare_a")
        with col2:
            contract_b = st.selectbox("계약서 B", contract_ids, key="compare_b", index=1)

        if st.button("🔍 충돌 분석", use_container_width=True):
            contract_a_data = st.session_state.contracts[contract_a]
            contract_b_data = st.session_state.contracts[contract_b]

            # 충돌 탐지
            detector = ConflictDetector()
            conflicts = detector.detect_all_conflicts(contract_a_data, contract_b_data)

            # DB 저장
            clear_conflicts_for_pair(contract_a, contract_b)
            for conflict in conflicts:
                conflict_id = f"CONFLICT_{uuid.uuid4().hex[:8].upper()}"
                save_conflict(
                    conflict_id,
                    contract_a,
                    contract_b,
                    conflict['type'],
                    conflict['severity'],
                    conflict['description'],
                    conflict.get('detail')
                )

            st.session_state.conflicts = get_conflicts()

            st.success(f"✅ 분석 완료: {len(conflicts)}개 충돌 탐지")

            if conflicts:
                st.subheader("⚠️ 탐지된 충돌")
                for c in conflicts:
                    severity_map = {"error": "🔴", "warning": "🟠", "info": "🟡"}
                    severity_icon = severity_map.get(c.get('severity'), "⚪")
                    with st.expander(f"{severity_icon} {c.get('type')}"):
                        st.write(f"**설명**: {c.get('description')}")
                        if c.get('detail'):
                            st.json(c.get('detail'))
            else:
                st.success("✓ 충돌이 없습니다.")

# 4. 충돌 분석
elif menu == "⚠️  충돌 분석":
    st.header("⚠️  충돌 분석")

    if not st.session_state.conflicts:
        st.info("📌 아직 충돌이 탐지되지 않았습니다.")
    else:
        st.subheader(f"탐지된 충돌: {len(st.session_state.conflicts)}건")

        # 충돌 요약
        summary = calculate_conflict_summary(st.session_state.conflicts)
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("🔴 오류", summary['by_severity']['error'])
        with col2:
            st.metric("🟠 경고", summary['by_severity']['warning'])
        with col3:
            st.metric("🟡 정보", summary['by_severity']['info'])

        st.divider()

        # 충돌 목록
        for c in st.session_state.conflicts:
            severity_map = {"error": "🔴", "warning": "🟠", "info": "🟡"}
            with st.expander(f"{severity_map.get(c.get('severity'))} {c.get('type')}"):
                st.write(f"**설명**: {c.get('description')}")
                if c.get('detail'):
                    st.json(c.get('detail'))

# 5. 시뮬레이션
elif menu == "🎯 시뮬레이션":
    st.header("🎯 신규 계약 시뮬레이션")

    if len(st.session_state.contracts) < 2:
        st.warning("⚠️ 최소 2개의 등록된 계약서가 필요합니다.")
    else:
        contract_ids = list(st.session_state.contracts.keys())
        contract_a = st.selectbox("기준 계약서 A", contract_ids)
        contract_b = st.selectbox("기준 계약서 B", contract_ids, index=1)

        st.divider()
        st.subheader("신규 계약서 조건 입력")

        col1, col2 = st.columns(2)
        with col1:
            new_start = st.date_input("시작일", key="sim_start")
            new_hours = st.number_input("주당 업무시간", 0, 60, 40, key="sim_hours")
        with col2:
            new_end = st.date_input("종료일", key="sim_end")
            new_amount = st.number_input("계약금액", 0, 100000000, 0, step=1000000, key="sim_amount")

        if st.button("🎯 시뮬레이션 실행", use_container_width=True):
            new_contract = {
                'start_date': new_start.strftime("%Y-%m-%d"),
                'end_date': new_end.strftime("%Y-%m-%d"),
                'working_hours_per_week': new_hours,
                'amount': new_amount
            }

            result = simulate_new_contract(
                st.session_state.contracts[contract_a],
                st.session_state.contracts[contract_b],
                new_contract
            )

            st.info(result['recommendation'])

            if result['conflicts_with_a']:
                with st.expander(f"⚠️ {contract_a}와의 충돌 ({len(result['conflicts_with_a'])}건)"):
                    for c in result['conflicts_with_a']:
                        st.write(f"- {c.get('type')}: {c.get('description')}")

            if result['conflicts_with_b']:
                with st.expander(f"⚠️ {contract_b}와의 충돌 ({len(result['conflicts_with_b'])}건)"):
                    for c in result['conflicts_with_b']:
                        st.write(f"- {c.get('type')}: {c.get('description')}")

# 6. 법률 개정
elif menu == "📜 법률 개정":
    st.header("📜 법률 개정 현황")
    st.markdown("**상태**: ⏸️ AWS KB 연동 필요 (Phase 3)")
    st.info("📌 Phase 3에서 구현됩니다.")

# 7. MCP 연결
elif menu == "⚙️ MCP 연결":
    st.header("⚙️ MCP 연결 설정")
    st.markdown("**상태**: ⏸️ Phase 3 준비 중")
    st.info("📌 Phase 3에서 구현됩니다.")

# 8. 보고서
elif menu == "📋 보고서":
    st.header("📋 분석 보고서")

    if st.session_state.contracts:
        report = {
            'generated_at': datetime.now().isoformat(),
            'contracts': {cid: cd for cid, cd in st.session_state.contracts.items()},
            'conflicts': st.session_state.conflicts,
            'summary': {
                'total_contracts': len(st.session_state.contracts),
                'total_conflicts': len(st.session_state.conflicts)
            }
        }

        st.download_button(
            label="📥 JSON 다운로드",
            data=json.dumps(report, ensure_ascii=False, indent=2),
            file_name=f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json"
        )
    else:
        st.info("📌 분석 결과가 없습니다.")

# 9. 설정
elif menu == "🛠️ 설정":
    st.header("🛠️ 설정")

    st.subheader("AWS 설정")
    col1, col2 = st.columns(2)
    with col1:
        st.text_input("AWS Region", "us-east-1", disabled=True)
        st.text_input("Knowledge Base ID", "JZQZFVCCR1", disabled=True)
    with col2:
        st.text_input("S3 Bucket", "gachon-genai-07", disabled=True)
        st.text_input("S3 Prefix", "contractsync-ai/", disabled=True)

    st.divider()
    st.subheader("업무 수용량 설정")
    max_hours = st.slider("주당 최대 업무시간", 40, 80, 60)
    st.caption(f"현재 설정: **주 {max_hours}시간**")

    st.divider()
    st.markdown(f"""
    - **버전**: 1.0.0 (Phase 2)
    - **업데이트**: 2026-12-12
    - **상태**: MVP 개발 중
    """)

# ==================== 푸터 ====================
st.divider()
st.markdown("""
<div style='text-align: center; color: #888; font-size: 12px;'>
<p>ContractSync AI v1.0.0 | Phase 2 | 개발 중</p>
</div>
""", unsafe_allow_html=True)
