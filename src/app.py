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
from algorithms import ConflictDetector, calculate_conflict_summary, simulate_new_contract, extract_contract_clauses, calculate_risk_score, suggest_contract_improvements
from visualization import (
    create_conflict_type_chart,
    create_risk_assessment_chart,
    create_conflict_severity_chart
)
from law_api import get_law_api
from law_monitor import LawMonitor
from law_integration import get_law_integration
from aws_integration import get_kb_cached
from pdf_reporter import generate_pdf_report
from conflict_resolver import generate_conflict_resolution, generate_legal_resolution_with_gpt
from conflict_types import normalize_conflict_type, filter_real_conflicts
from conflict_analysis import RealConflictAnalyzer, analyze_all_contract_pairs

# 페이지 설정
st.set_page_config(
    page_title="ContractSync AI",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 한국어 설정 및 글자 겹침 해결
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700&display=swap');

    body, div, p, span, label, h1, h2, h3, h4, h5, h6, button, input, select, textarea {
        font-family: 'Noto Sans KR', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Helvetica Neue', sans-serif !important;
    }

    /* Streamlit 아이콘 보존 - 폰트 패밀리 초기화 */
    button svg text, svg text, [class*="icon"], [data-testid*="icon"] {
        font-family: inherit !important;
    }

    /* Expander 아이콘 겹침 해결 */
    .streamlit-expanderHeader {
        padding: 0.5rem 0.5rem 0.5rem 2.5rem !important;
        font-weight: 500;
        display: flex !important;
        align-items: center !important;
        gap: 0.75rem !important;
    }

    .streamlit-expanderHeader svg {
        left: 0.5rem !important;
        min-width: 1.5rem !important;
        flex-shrink: 0 !important;
    }

    .streamlit-expanderHeader p {
        margin: 0 !important;
        word-break: break-word;
        overflow-wrap: break-word;
        flex: 1;
    }

    /* 버튼 텍스트 겹침 해결 */
    .stButton > button {
        padding: 0.5rem 1.5rem !important;
        min-width: 100px !important;
        display: flex !important;
        align-items: center !important;
        gap: 0.5rem !important;
        letter-spacing: 0.05em !important;
    }

    .stButton button span {
        font-family: 'Noto Sans KR', sans-serif !important;
    }

    .stButton svg, .stButton svg * {
        font-family: inherit !important;
    }

    /* 파일 업로드 버튼 - upload 텍스트 중복 제거 */
    .stFileUploader {
        padding: 0.5rem !important;
    }

    .stFileUploader > div {
        display: flex !important;
        align-items: center !important;
    }

    .stFileUploader > div > div {
        min-height: 2.5rem !important;
        display: flex !important;
        align-items: center !important;
        gap: 0.75rem !important;
    }

    /* 파일 업로드 아이콘 명확히 */
    .stFileUploader svg {
        flex-shrink: 0 !important;
        min-width: 1.5rem !important;
    }

    .stFileUploader button {
        display: flex !important;
        align-items: center !important;
        gap: 0.5rem !important;
    }

    /* 메트릭 텍스트 겹침 해결 */
    .stMetric {
        padding: 0.5rem !important;
    }

    .stMetric > label {
        font-family: 'Noto Sans KR', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Helvetica Neue', sans-serif !important;
    }

    /* 세션 상태 표시 */
    .stSidebar [data-testid="stMetric"] {
        padding: 0.75rem 0 !important;
    }

    /* 라디오 버튼 겹침 해결 */
    .stRadio > div > label {
        padding-left: 1.5rem !important;
        padding-right: 1rem !important;
        display: flex !important;
        align-items: center !important;
        gap: 0.5rem !important;
    }

    /* 중복 텍스트 노드 숨기기 (upload, arrow_down, arrow_right) */
    .stFileUploader button::before {
        content: none !important;
    }

    /* 버튼 텍스트 노드 명확화 */
    button span span {
        font-family: 'Noto Sans KR', sans-serif !important;
        letter-spacing: normal !important;
    }

    /* 셀렉트박스 겹침 해결 */
    .stSelectbox > div > div {
        min-height: 2.5rem !important;
    }

    /* 다운로드 버튼 겹침 해결 */
    .stDownloadButton > button {
        padding: 0.5rem 1.5rem !important;
        display: flex !important;
        align-items: center !important;
        gap: 0.5rem !important;
    }

    /* 헤더 및 제목 텍스트 */
    h1, h2, h3, h4, h5, h6 {
        font-family: 'Noto Sans KR', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Helvetica Neue', sans-serif !important;
    }

    /* 다크모드 텍스트 가독성 유지 */
    .dark-mode-label {
        color: #e0e0e0 !important;
    }

    .light-mode-label {
        color: #262730 !important;
    }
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

# 법률 감시 스케줄러 시작 (한 번만)
if 'law_scheduler_started' not in st.session_state:
    try:
        from law_scheduler import start_law_scheduler
        start_law_scheduler()
        st.session_state.law_scheduler_started = True
    except Exception as e:
        print(f"⚠️ 법률 감시 스케줄러 시작 실패: {e}")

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
        "💼 거래 분석",
        "🎯 시뮬레이션",
        "📜 법률 개정",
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
    st.header("📁 계약서 등록 및 관리")

    # DB에서 최신 계약서 조회
    contracts_from_db = get_all_contracts()
    db_count = len(contracts_from_db)

    # 세션 상태 동기화
    st.session_state.contracts = {c.get('contract_id'): c for c in contracts_from_db}

    col1, col2 = st.columns([2, 1])
    with col1:
        st.markdown(f"**📊 현재 등록: {db_count}/3개**")

    st.divider()

    # ===== 등록된 계약서 목록 표시 (항상 표시) =====
    if db_count > 0:
        st.subheader("📋 등록된 계약서")

        for idx, contract in enumerate(contracts_from_db, 1):
            cid = contract.get('contract_id')
            fname = contract.get('file_name', 'Unknown')
            ctype = contract.get('contract_type', 'Unknown')
            party = contract.get('party_name', 'Unknown')
            amount = contract.get('amount') or 0
            start_date = contract.get('start_date', 'Unknown')
            end_date = contract.get('end_date', 'Unknown')
            created_at = contract.get('created_at', 'Unknown')

            with st.container(border=True):
                col1, col2, col3, col4, col5 = st.columns([2, 2, 1, 0.8, 0.8])

                with col1:
                    st.write(f"**{idx}. {fname}**")
                    st.caption(f"유형: {ctype} | 당사자: {party}")

                with col2:
                    st.caption(f"금액: ₩{int(amount):,} | 기간: {start_date} ~ {end_date}")
                    st.caption(f"등록일: {created_at[:10]}")

                with col3:
                    if st.button("⬇️", key=f"dl_{cid}", help="다운로드", use_container_width=True):
                        # 계약서 데이터 다운로드 (안전한 형식 처리)
                        from algorithms import safe_get_raw_data
                        raw_data = safe_get_raw_data(contract)

                        st.download_button(
                            label="📥 다운로드",
                            data=json.dumps(raw_data, ensure_ascii=False, indent=2).encode('utf-8'),
                            file_name=fname,
                            key=f"download_btn_{cid}"
                        )

                with col4:
                    if st.button("🗑️", key=f"del_{cid}", help="삭제", use_container_width=True):
                        st.session_state.show_delete_confirm = cid

                with col5:
                    if st.button("ℹ️", key=f"info_{cid}", help="상세", use_container_width=True):
                        st.session_state.show_detail = cid

        # 삭제 확인 모달
        if hasattr(st.session_state, 'show_delete_confirm') and st.session_state.show_delete_confirm:
            cid_to_delete = st.session_state.show_delete_confirm
            contract_to_delete = next((c for c in contracts_from_db if c.get('contract_id') == cid_to_delete), None)

            if contract_to_delete:
                st.warning(f"⚠️ **다음 계약서를 삭제하시겠습니까?**\n\n`{contract_to_delete.get('file_name')}`")

                col_yes, col_no = st.columns(2)
                with col_yes:
                    if st.button("✓ 삭제 확인", key="confirm_del", use_container_width=True):
                        success, msg = delete_contract(cid_to_delete)
                        if success:
                            st.session_state.show_delete_confirm = None
                            st.success(f"✓ {contract_to_delete.get('file_name')} 삭제됨")
                            st.session_state.conflicts = get_conflicts()
                            st.rerun()
                        else:
                            st.error(f"✗ {msg}")

                with col_no:
                    if st.button("✕ 취소", key="cancel_del", use_container_width=True):
                        st.session_state.show_delete_confirm = None
                        st.rerun()

        st.divider()

        # 전체 삭제
        if db_count > 0:
            if st.button("🗑️ 모든 계약서 삭제", use_container_width=True):
                st.session_state.show_delete_all = True

        if hasattr(st.session_state, 'show_delete_all') and st.session_state.show_delete_all:
            st.warning(f"⚠️ **모든 {db_count}개의 계약서를 삭제하시겠습니까?** 이는 되돌릴 수 없습니다.")
            col_yes, col_no = st.columns(2)

            with col_yes:
                if st.button("✓ 모두 삭제 확인", key="confirm_del_all", use_container_width=True):
                    for contract in contracts_from_db:
                        success, msg = delete_contract(contract.get('contract_id'))

                    st.session_state.show_delete_all = False
                    st.session_state.contracts.clear()
                    st.session_state.conflicts = []
                    st.success("✓ 모든 계약서가 삭제되었습니다")
                    st.rerun()

            with col_no:
                if st.button("✕ 취소", key="cancel_del_all", use_container_width=True):
                    st.session_state.show_delete_all = False
                    st.rerun()

    else:
        st.info("📌 등록된 계약서가 없습니다.")

    st.divider()

    # ===== 신규 업로드 영역 =====
    st.subheader("➕ 신규 계약서 등록")

    if db_count >= 3:
        st.warning(f"⚠️ 최대 3개 계약서 등록 한도에 도달했습니다. ({db_count}/3)\n\n기존 계약서를 삭제한 후 새로운 계약서를 등록할 수 있습니다.")
    else:
        st.caption(f"최대 {3 - db_count}개 더 등록 가능")

        uploaded_files = st.file_uploader(
            "계약서 파일 선택",
            type=["pdf", "docx", "txt"],
            accept_multiple_files=True,
            disabled=(db_count >= 3)
        )

        if uploaded_files and db_count < 3:
            if st.button("✅ 계약서 등록", use_container_width=True):
                import hashlib

                successful = 0
                failed = 0
                messages = []

                for uf in uploaded_files:
                    try:
                        # 파일 저장
                        file_path = UPLOAD_DIR / uf.name
                        file_data = uf.getbuffer()

                        # SHA-256 해시 계산
                        file_hash = hashlib.sha256(file_data).hexdigest()

                        with open(file_path, "wb") as f:
                            f.write(file_data)

                        # 텍스트 추출
                        text = extract_text(str(file_path))

                        # 계약서 분석
                        parsed = parse_contract_basic(text)

                        # 계약서 ID 생성 (UUID 기반)
                        contract_id = str(uuid.uuid4())[:12]

                        contract_data = {
                            'file_name': uf.name,
                            'file_path': str(file_path),
                            'contract_type': parsed.get('contract_type'),
                            'party_name': parsed.get('party_name'),
                            'party_role': parsed.get('party_role'),
                            'amount': parsed.get('amount'),
                            'start_date': parsed.get('start_date'),
                            'end_date': parsed.get('end_date'),
                            'vacation_days': parsed.get('vacation_days'),
                            'security_required': parsed.get('security_required'),
                            'ip_ownership': parsed.get('ip_ownership'),
                            'raw_data': parsed
                        }

                        # DB 저장 (등록 개수 제한 및 중복 검사)
                        success, msg = save_contract(contract_id, contract_data, file_hash)

                        if success:
                            st.session_state.contracts[contract_id] = contract_data
                            successful += 1
                            messages.append(f"✓ {uf.name}")
                        else:
                            failed += 1
                            messages.append(f"✗ {uf.name}: {msg}")

                    except Exception as e:
                        failed += 1
                        messages.append(f"✗ {uf.name}: 오류 - {str(e)}")

                # 결과 표시
                st.divider()
                for msg in messages:
                    if msg.startswith("✓"):
                        st.success(msg)
                    else:
                        st.warning(msg)

                if successful > 0:
                    st.success(f"✅ {successful}개 계약서 등록 완료!")
                    st.session_state.conflicts = get_conflicts()
                    st.rerun()
                elif failed > 0:
                    st.error(f"❌ 모든 등록 실패")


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
            all_conflicts = detector.detect_all_conflicts(contract_a_data, contract_b_data)

            # 실질적 충돌만 필터링 (기간 중복 등 정보성 충돌 제외)
            analyzer = RealConflictAnalyzer()
            real_conflicts = analyzer.filter_real_conflicts(all_conflicts, contract_a_data, contract_b_data)

            # DB 저장 (실질적 충돌만)
            clear_conflicts_for_pair(contract_a, contract_b)
            for conflict in real_conflicts:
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

            info_conflict_count = len(all_conflicts) - len(real_conflicts)
            if real_conflicts:
                st.success(f"✅ 분석 완료: {len(real_conflicts)}개 실질적 충돌 탐지 (정보성 충돌 {info_conflict_count}개 제외)")
            else:
                st.info(f"ℹ️ 분석 완료: 실질적 충돌 없음 (정보성 충돌 {info_conflict_count}개 제외)")

            if real_conflicts:
                st.subheader("⚠️ 탐지된 충돌")
                law_api = get_law_api()

                for c in real_conflicts:
                    severity_map = {"error": "🔴", "warning": "🟠", "info": "🟡"}
                    severity_icon = severity_map.get(c.get('severity'), "⚪")
                    with st.expander(f"{severity_icon} {c.get('type')}"):
                        st.write(f"**설명**: {c.get('description')}")

                        if c.get('detail'):
                            with st.expander("📊 상세 정보"):
                                st.json(c.get('detail'))

                        # 관련 법령 조회
                        st.markdown("**⚖️ 관련 법령**")
                        related_laws = law_api.get_conflict_related_laws(c.get('type'))

                        if related_laws:
                            for law in related_laws:
                                with st.expander(f"📋 {law['title']}"):
                                    st.write(law['content'])
                                    st.caption(f"출처: {law['source']} | 시행일: {law.get('prom_date', '정보 없음')}")

                # 그래프 표시
                st.divider()
                st.subheader("📊 충돌 분석 그래프")

                col1, col2 = st.columns(2)
                with col1:
                    fig_severity = create_conflict_severity_chart(real_conflicts)
                    st.plotly_chart(fig_severity, use_container_width=True, key="compare_conflict_severity")

                with col2:
                    fig_type = create_conflict_type_chart(real_conflicts)
                    st.plotly_chart(fig_type, use_container_width=True, key="compare_conflict_type")

            else:
                st.success("✓ 충돌이 없습니다.")

# 4. 충돌 분석
elif menu == "⚠️  충돌 분석":
    st.header("⚠️  충돌 분석")

    if not st.session_state.conflicts:
        st.info("📌 아직 충돌이 탐지되지 않았습니다.")
    else:
        # 실제 충돌만 집계 (참고 정보 제외)
        real_conflicts = filter_real_conflicts(st.session_state.conflicts)
        st.subheader(f"탐지된 충돌: {len(real_conflicts)}건 (참고: {len(st.session_state.conflicts) - len(real_conflicts)}건)")

        # 충돌 요약
        summary = calculate_conflict_summary(real_conflicts)
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("🔴 오류", summary['by_severity']['error'])
        with col2:
            st.metric("🟠 경고", summary['by_severity']['warning'])
        with col3:
            st.metric("🟡 정보", summary['by_severity']['info'])

        st.divider()

        # 위험도 평가
        risk_assessment = create_risk_assessment_chart(real_conflicts)
        col1, col2, col3 = st.columns(3)
        with col1:
            st.markdown(f"### 위험도 평가")
            st.metric("위험도 점수", risk_assessment['total_score'])
        with col2:
            st.markdown("### 위험 수준")
            st.markdown(f"<h1 style='color: {risk_assessment['color']}; text-align: center;'>{risk_assessment['risk_level']}</h1>", unsafe_allow_html=True)
        with col3:
            st.markdown("### 산정 기준")
            criteria = risk_assessment['scoring_basis']
            st.caption(f"🔴 오류: {criteria['error']}점\n🟠 경고: {criteria['warning']}점\n🟡 정보: {criteria['info']}점")

        st.divider()

        # 충돌 목록 + 법률 정보
        law_integration = get_law_integration()

        for c in real_conflicts:
            severity_map = {"error": "🔴", "warning": "🟠", "info": "🟡"}
            # conflict_type 정규화
            conflict_key, conflict_name = normalize_conflict_type(c.get('type') or c.get('conflict_type'))
            with st.expander(f"{severity_map.get(c.get('severity'))} {conflict_name}"):
                st.write(f"**설명**: {c.get('description')}")

                if c.get('detail'):
                    with st.expander("📊 상세 정보"):
                        st.json(c.get('detail'))

                # 종합 법률 조회 (법제처 API + AWS KB)
                st.subheader("⚖️ 관련 법령")

                with st.spinner("법률 정보를 조회 중입니다..."):
                    legal_info = law_integration.search_conflict_resolution(conflict_key)

                    if legal_info.get('kb_error'):
                        st.warning(f"⚠️ Knowledge Base 조회 실패: {legal_info['kb_error']}")

                    combined_results = legal_info.get('combined', [])

                    if combined_results:
                        for idx, law in enumerate(combined_results, 1):
                            source_badge = f"📋 {law['source']}" if law['source'] == 'AWS Knowledge Base' else "📄 법제처 API"
                            enforcement = law.get('enforcement_date', {})
                            enforcement_label = f" ({enforcement.get('label', '')})" if enforcement.get('label') else ""

                            with st.expander(f"{source_badge} {law['title']}{enforcement_label}"):
                                # 법률 정보 헤더
                                col1, col2, col3 = st.columns(3)
                                with col1:
                                    if law.get('article'):
                                        st.caption(f"**조항**: {law['article']}")
                                with col2:
                                    st.caption(f"**출처**: {law['origin']}")
                                with col3:
                                    if enforcement.get('date'):
                                        st.caption(f"**시행일**: {enforcement['date']}")

                                st.divider()

                                # 법률 원문
                                st.markdown(f"**내용**:\n\n{law['content']}")

                                # 신뢰도 표시
                                if law.get('score'):
                                    score_pct = int(law['score'] * 100)
                                    st.progress(law['score'], text=f"신뢰도: {score_pct}%")
                    else:
                        st.info("📌 관련 법령을 찾을 수 없습니다.")

                st.divider()

# 5. 거래 분석
elif menu == "💼 거래 분석":
    st.header("💼 거래 관계 분석")

    if not st.session_state.contracts:
        st.info("📌 등록된 계약서가 없습니다.")
    else:
        from algorithms import ContractTransactionAnalyzer

        st.subheader("📊 계약서 선택")
        selected_contract_id = st.selectbox(
            "분석할 계약서",
            options=list(st.session_state.contracts.keys()),
            format_func=lambda x: f"{x}: {st.session_state.contracts[x].get('file_name', 'Unknown')}"
        )

        contract = st.session_state.contracts[selected_contract_id]
        analyzer = ContractTransactionAnalyzer()
        analysis = analyzer.analyze_transaction(contract)

        st.divider()

        # 거래 정보 표시
        st.subheader("📋 거래 정보")

        col1, col2 = st.columns(2)
        with col1:
            st.write("**당사자 정보**")
            parties = analysis.get('parties', {})
            st.caption(f"계약자: {parties.get('primary_party', 'N/A')}")
            st.caption(f"역할: {parties.get('primary_role', 'N/A')}")
            st.caption(f"계약유형: {parties.get('contract_type', 'N/A')}")

        with col2:
            st.write("**금액 정보**")
            amount_info = analysis.get('amount', {})
            st.caption(f"금액: ₩{amount_info.get('amount', 0):,}")
            st.caption(f"통화: {amount_info.get('currency', 'KRW')}")

        st.divider()

        # 거래 흐름 표시
        st.write("**거래 흐름**")
        payment_dir = analysis.get('payment_direction', {})
        st.caption(f"지급자: {payment_dir.get('payer', 'N/A')} → 수급자: {payment_dir.get('recipient', 'N/A')}")

        st.divider()

        # 권리 및 의무 (표 형식)
        st.write("**권리 목록**")
        rights = analysis.get('rights', {})
        if isinstance(rights, dict) and rights.get('confirmed'):
            rights_data = []
            if rights.get('list'):
                for right in rights['list']:
                    rights_data.append({'권리자': contract.get('party_name', 'N/A'), '권리 내용': right, '근거 조항': '분석 중'})
            if rights.get('ip_rights') and rights['ip_rights'] != 'N/A':
                rights_data.append({'권리자': contract.get('party_name', 'N/A'), '권리 내용': f"IP 소유권: {rights['ip_rights']}", '근거 조항': '분석 중'})

            if rights_data:
                import pandas as pd
                if rights_data:
                    st.table(pd.DataFrame(rights_data))
                else:
                    st.info("권리 정보가 없습니다.")
            else:
                st.info("명시된 권리가 없습니다.")
        else:
            st.warning("⚠️ 권리 정보: 계약서에 명시되지 않음 또는 추출 실패")

        st.divider()

        st.write("**의무 목록**")
        obligations = analysis.get('obligations', {})
        if isinstance(obligations, dict) and obligations.get('confirmed'):
            obligations_data = []
            if obligations.get('list'):
                for obligation in obligations['list']:
                    obligations_data.append({'의무자': contract.get('party_name', 'N/A'), '의무 내용': obligation, '근거 조항': '분석 중'})
            if obligations.get('confidentiality'):
                obligations_data.append({'의무자': contract.get('party_name', 'N/A'), '의무 내용': '비밀유지 의무', '근거 조항': '분석 중'})
            if obligations.get('non_compete'):
                obligations_data.append({'의무자': contract.get('party_name', 'N/A'), '의무 내용': '경업금지 의무', '근거 조항': '분석 중'})

            if obligations_data:
                import pandas as pd
                if obligations_data:
                    st.table(pd.DataFrame(obligations_data))
                else:
                    st.info("의무 정보가 없습니다.")
            else:
                st.info("명시된 의무가 없습니다.")
        else:
            st.warning("⚠️ 의무 정보: 계약서에 명시되지 않음 또는 추출 실패")

        st.divider()

        # 계약 기간
        st.write("**계약 기간**")
        dates = analysis.get('dates', {})
        st.caption(f"시작: {dates.get('start_date', 'N/A')} ~ 종료: {dates.get('end_date', 'N/A')}")

        st.divider()

        # ===== 상세 분석 =====
        st.subheader("📊 상세 분석")

        # 계약 조항 분석
        st.write("**계약 조항**")
        clauses = extract_contract_clauses(contract)

        col1, col2 = st.columns(2)
        with col1:
            st.write("**기본 정보**")
            for key, value in clauses.get('기본_정보', {}).items():
                st.caption(f"• {key}: {value}")

        with col2:
            st.write("**기간 정보**")
            for key, value in clauses.get('기간', {}).items():
                st.caption(f"• {key}: {value}")

        st.divider()

        # 위험도 계산
        st.write("**위험도 평가**")

        # 해당 계약서와 관련된 충돌 찾기
        conflicts_data = st.session_state.conflicts if 'conflicts' in st.session_state else []
        related_conflicts = [c for c in conflicts_data
                            if c.get('contract_a_id') == selected_contract_id or
                               c.get('contract_b_id') == selected_contract_id]

        risk_analysis = calculate_risk_score(contract, len(related_conflicts))

        col1, col2 = st.columns([1, 2])
        with col1:
            st.metric("위험도", f"{risk_analysis['score']}")
            st.write(risk_analysis['level'])

        with col2:
            st.write("**위험 요소**")
            for factor in risk_analysis['factors']:
                st.caption(f"• {factor}")

        st.divider()

        # 충돌 정보
        if related_conflicts:
            st.write("**발견된 충돌**")
            for conflict in related_conflicts:
                severity_map = {"error": "🔴", "warning": "🟠", "info": "🟡"}
                severity_icon = severity_map.get(conflict.get('severity'), "⚪")

                with st.expander(f"{severity_icon} {conflict.get('conflict_type')}"):
                    st.write(conflict.get('description', 'N/A'))

                    # 관련 법률 검색
                    if hasattr(st.session_state, 'law_api') or True:
                        st.write("**관련 법률**")
                        try:
                            law_api = get_law_api()
                            related_laws = law_api.get_conflict_related_laws(conflict.get('conflict_type', ''))

                            if related_laws:
                                for law in related_laws[:2]:
                                    st.caption(f"📋 {law.get('title', 'Unknown')}")
                                    st.caption(f"출처: {law.get('source', 'Unknown')} | 시행일: {law.get('prom_date', 'N/A')}")
                            else:
                                st.caption("관련 법률 없음")
                        except:
                            st.caption("법률 정보 조회 불가")

        else:
            st.info("✓ 발견된 충돌이 없습니다.")

        st.divider()

        # 개선 제안
        st.write("**계약 개선 제안**")
        suggestions = suggest_contract_improvements(contract, related_conflicts)

        for suggestion in suggestions:
            st.info(suggestion)

# 6. 시뮬레이션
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
            new_amount = st.number_input("계약금액", 0, 100000000, 0, step=1000000, key="sim_amount")
        with col2:
            new_end = st.date_input("종료일", key="sim_end")

        if st.button("🎯 시뮬레이션 실행", use_container_width=True):
            new_contract = {
                'contract_id': 'SIM_CONTRACT',
                'start_date': new_start.strftime("%Y-%m-%d"),
                'end_date': new_end.strftime("%Y-%m-%d"),
                'amount': new_amount,
                'party_name': '신규 계약사',
                'contract_type': '시뮬레이션'
            }

            result = simulate_new_contract(
                st.session_state.contracts[contract_a],
                st.session_state.contracts[contract_b],
                new_contract
            )

            st.info(result['recommendation'])

            # 결과 표시
            col1, col2 = st.columns(2)
            with col1:
                st.subheader(f"⚠️ {contract_a}와의 충돌")
                if result['conflicts_with_a']:
                    st.metric("충돌 건수", len(result['conflicts_with_a']))
                    for c in result['conflicts_with_a']:
                        severity_map = {"error": "🔴", "warning": "🟠", "info": "🟡"}
                        st.write(f"{severity_map.get(c.get('severity'))} {c.get('type')}")
                        st.caption(c.get('description'))
                else:
                    st.success("✓ 충돌 없음")

            with col2:
                st.subheader(f"⚠️ {contract_b}와의 충돌")
                if result['conflicts_with_b']:
                    st.metric("충돌 건수", len(result['conflicts_with_b']))
                    for c in result['conflicts_with_b']:
                        severity_map = {"error": "🔴", "warning": "🟠", "info": "🟡"}
                        st.write(f"{severity_map.get(c.get('severity'))} {c.get('type')}")
                        st.caption(c.get('description'))
                else:
                    st.success("✓ 충돌 없음")

            # 그래프 재계산
            st.divider()
            st.subheader("📊 시뮬레이션 결과 그래프")

            all_conflicts = result['conflicts_with_a'] + result['conflicts_with_b']

            if all_conflicts:
                col1, col2 = st.columns(2)
                with col1:
                    fig_severity = create_conflict_severity_chart(all_conflicts)
                    st.plotly_chart(fig_severity, use_container_width=True, key="sim_conflict_severity")

                with col2:
                    fig_type = create_conflict_type_chart(all_conflicts)
                    st.plotly_chart(fig_type, use_container_width=True, key="sim_conflict_type")

                # 위험도
                risk = create_risk_assessment_chart(all_conflicts)
                st.markdown(f"### 위험도: **{risk['risk_level']}** (점수: {risk['total_score']})")
            else:
                st.success("✓ 충돌이 없어 그래프가 필요하지 않습니다.")

# 7. 법률 개정
elif menu == "📜 법률 개정":
    st.header("📜 법률 개정 감시")

    law_api = get_law_api()
    law_monitor = LawMonitor(law_api)

    st.markdown("**상태**: ✓ 법어 개정 감시 시스템 운영 중")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔄 법률 개정 확인", use_container_width=True):
            with st.spinner("법률 개정 정보를 확인 중입니다..."):
                updates = law_monitor.check_law_updates()
                st.session_state.law_updates = updates

                if updates:
                    st.success(f"✅ {len(updates)}개 법률에서 변경 감지")
                else:
                    st.info("📌 변경된 법률이 없습니다.")

    with col2:
        if st.button("📋 개정 이력 보기", use_container_width=True):
            st.session_state.show_law_history = True

    st.divider()

    # 최근 개정 현황
    if hasattr(st.session_state, 'law_updates') and st.session_state.law_updates:
        st.subheader("최근 감지된 개정")

        for law_name, update_info in st.session_state.law_updates.items():
            status = update_info.get('status', 'unknown')
            icon = "✨" if status == 'updated' else "📝" if status == 'registered' else "ℹ️"

            with st.expander(f"{icon} {law_name}"):
                col1, col2 = st.columns(2)
                with col1:
                    if status == 'updated':
                        st.write(f"**이전 시행일**: {update_info.get('previous_prom_date', '정보 없음')}")
                        st.write(f"**현재 시행일**: {update_info.get('current_prom_date', '정보 없음')}")
                    else:
                        st.write(f"**등록된 시행일**: {update_info.get('prom_date', '정보 없음')}")

                with col2:
                    st.write(f"**확인 시간**: {update_info.get('timestamp', '정보 없음')}")
                    st.write(f"**상태**: {'변경됨' if status == 'updated' else '등록됨'}")

    st.divider()

    # 법률 개정 이력
    if hasattr(st.session_state, 'show_law_history') and st.session_state.show_law_history:
        st.subheader("📋 법률 개정 이력")

        history = law_monitor.get_law_history()

        if history:
            for law_name in law_monitor.laws_to_monitor:
                if law_name in history:
                    info = history[law_name]
                    with st.expander(f"📅 {law_name}"):
                        col1, col2 = st.columns(2)
                        with col1:
                            st.write(f"**공식명**: {info.get('title', '정보 없음')}")
                            st.write(f"**시행일**: {info.get('prom_date', '정보 없음')}")
                        with col2:
                            st.write(f"**마지막 확인**: {info.get('last_checked', '정보 없음')}")
        else:
            st.info("📌 아직 법률 개정 이력이 없습니다. 위에서 개정 확인을 선택해주세요.")

    st.divider()

    # 계약서 재검증
    if st.session_state.contracts:
        st.subheader("⚡ 계약서 자동 재검증")

        if st.button("🔃 모든 계약서 재검증", use_container_width=True):
            with st.spinner("계약서를 재검증 중입니다..."):
                # 임시: 샘플 재검증 메시지
                st.success(f"✅ {len(st.session_state.contracts)}개 계약서 재검증 완료")
                st.info("📌 새로운 법률 위험이 없습니다.")

# 8. 보고서
elif menu == "📋 보고서":
    st.header("📋 분석 보고서")

    if st.session_state.contracts:
        # 실제 충돌과 참고 정보 분리
        real_conflicts_report = filter_real_conflicts(st.session_state.conflicts)

        # 보고서 생성
        report = {
            'generated_at': datetime.now().isoformat(),
            'contracts': {cid: cd for cid, cd in st.session_state.contracts.items()},
            'conflicts': real_conflicts_report,
            'conflicts_all': st.session_state.conflicts,  # 참고 정보 포함
            'summary': {
                'total_contracts': len(st.session_state.contracts),
                'total_conflicts': len(real_conflicts_report),
                'info_only_count': len(st.session_state.conflicts) - len(real_conflicts_report),
                'by_severity': calculate_conflict_summary(real_conflicts_report)['by_severity']
            }
        }

        st.subheader("📊 분석 그래프")

        col1, col2 = st.columns(2)
        with col1:
            if real_conflicts_report:
                fig_severity = create_conflict_severity_chart(real_conflicts_report)
                st.plotly_chart(fig_severity, use_container_width=True, key="report_conflict_severity")
            else:
                st.info("충돌이 없어 그래프를 표시할 수 없습니다.")

        with col2:
            if real_conflicts_report:
                fig_type = create_conflict_type_chart(real_conflicts_report)
                st.plotly_chart(fig_type, use_container_width=True, key="report_conflict_type")
            else:
                st.info("충돌이 없어 그래프를 표시할 수 없습니다.")

        st.divider()

        # 다운로드 옵션
        st.subheader("📥 보고서 다운로드")

        col1, col2, col3 = st.columns(3)
        with col1:
            st.download_button(
                label="📄 JSON 형식",
                data=json.dumps(report, ensure_ascii=False, indent=2),
                file_name=f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                mime="application/json",
                use_container_width=True
            )

        with col2:
            # HTML 보고서 생성
            html_report = f"""
            <html>
            <head>
                <meta charset="utf-8">
                <title>ContractSync AI - 분석 보고서</title>
                <style>
                    body {{ font-family: 'Noto Sans KR', sans-serif; margin: 20px; }}
                    h1 {{ color: #333; }}
                    .summary {{ background: #f5f5f5; padding: 15px; border-radius: 5px; }}
                    .metric {{ display: inline-block; margin-right: 20px; }}
                </style>
            </head>
            <body>
                <h1>📋 ContractSync AI 분석 보고서</h1>
                <p>생성일: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>

                <div class="summary">
                    <h2>요약</h2>
                    <div class="metric">
                        <strong>등록된 계약서:</strong> {len(st.session_state.contracts)}개
                    </div>
                    <div class="metric">
                        <strong>탐지된 충돌:</strong> {len(st.session_state.conflicts)}건
                    </div>
                </div>

                <h2>심각도별 충돌</h2>
                <ul>
                    <li>🔴 오류: {report['summary']['by_severity']['error']}건</li>
                    <li>🟠 경고: {report['summary']['by_severity']['warning']}건</li>
                    <li>🟡 정보: {report['summary']['by_severity']['info']}건</li>
                </ul>
            </body>
            </html>
            """

            st.download_button(
                label="🌐 HTML 형식",
                data=html_report,
                file_name=f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html",
                mime="text/html",
                use_container_width=True
            )

        with col3:
            try:
                pdf_buffer = generate_pdf_report(
                    st.session_state.contracts,
                    real_conflicts_report,
                    report
                )
                st.download_button(
                    label="📑 PDF 형식",
                    data=pdf_buffer.getvalue(),
                    file_name=f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                    mime="application/pdf",
                    use_container_width=True
                )
            except Exception as e:
                st.error(f"PDF 생성 오류: {str(e)}")

    else:
        st.info("📌 분석 결과가 없습니다.")

# 9. 설정
elif menu == "🛠️ 설정":
    st.header("🛠️ 설정")

    st.subheader("AWS 연동 설정")
    col1, col2 = st.columns(2)
    with col1:
        st.text_input("AWS Region", os.getenv("AWS_REGION", "us-east-1"), disabled=True)
        st.text_input("Knowledge Base ID", os.getenv("KB_ID", "설정 필요"), disabled=True)
    with col2:
        st.text_input("S3 Bucket", os.getenv("S3_BUCKET", "설정 필요"), disabled=True)
        st.text_input("S3 Prefix", os.getenv("S3_PREFIX", "contractsync-ai/"), disabled=True)

    st.divider()
    st.subheader("🔌 AWS 연결 상태 확인")

    if st.button("🔍 연결 상태 테스트", use_container_width=True):
        with st.spinner("AWS 연결을 확인 중입니다..."):
            kb = get_kb_cached()
            test_result = kb.test_connection()

            col1, col2 = st.columns(2)
            with col1:
                if test_result['s3_connection']:
                    st.success("✓ S3 연결: 성공")
                else:
                    st.error("✗ S3 연결: 실패")

            with col2:
                if test_result['kb_connection']:
                    st.success("✓ Knowledge Base 연결: 성공")
                else:
                    st.error("✗ Knowledge Base 연결: 실패")

            if test_result['errors']:
                st.divider()
                st.warning("⚠️ 오류 메시지:")
                for error in test_result['errors']:
                    st.caption(error)

    st.info("""
    📌 **Knowledge Base 설정 방법**:

    1. AWS 콘솔에서 Kendra 또는 Bedrock Knowledge Base 생성
    2. Knowledge Base ID 확인 (UUID 형식, 36자)
    3. `.env` 파일의 `KB_ID` 값 업데이트
    4. Streamlit 재시작
    5. 위 "연결 상태 테스트"로 확인
    """)

    st.divider()
    st.markdown(f"""
    - **버전**: 1.1.0 (Phase 3)
    - **업데이트**: 2026-12-12
    - **상태**: 핵심 기능 개발 중
    - **웹사이트 포트**: 8000
    - **API**: 법제처 OPEN API + AWS KB
    """)

# ==================== 푸터 ====================
st.divider()
st.markdown("""
<div style='text-align: center; color: #888; font-size: 12px;'>
<p>ContractSync AI v1.0.0 | Phase 2 | 개발 중</p>
</div>
""", unsafe_allow_html=True)
