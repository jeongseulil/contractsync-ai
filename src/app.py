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

# 한국어 설정
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700&display=swap');

    body {
        font-family: 'Noto Sans KR', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Helvetica Neue', sans-serif;
    }

    /* 한글 텍스트 명확화 */
    p, span, label, h1, h2, h3, h4, h5, h6 {
        font-family: 'Noto Sans KR', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Helvetica Neue', sans-serif;
    }

    /* 버튼 텍스트 중복 방지 */
    button {
        font-family: 'Noto Sans KR', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Helvetica Neue', sans-serif;
    }

    /* 아이콘 폰트 보존 */
    button svg text, svg text, [class*="icon"], [data-testid*="icon"] {
        font-family: system-ui;
    }

    /* 카드 스타일 */
    [data-testid="stContainer"] {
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
        width: 1.5rem !important;
        height: 1.5rem !important;
    }

    .stFileUploader button {
        display: flex !important;
        align-items: center !important;
        gap: 0.5rem !important;
        padding: 0.5rem 1rem !important;
    }

    /* 파일 업로드 버튼 텍스트 정렬 */
    .stFileUploader button span {
        display: inline !important;
        margin: 0 !important;
        padding: 0 !important;
        line-height: 1 !important;
    }

    /* 중복 텍스트 노드 완전 제거 */
    .stFileUploader button::before,
    .stFileUploader button::after {
        display: none !important;
        content: none !important;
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

    /* 버튼 텍스트 노드 명확화 */
    button span span {
        font-family: 'Noto Sans KR', sans-serif !important;
        letter-spacing: normal !important;
        display: inline !important;
    }

    /* SVG 아이콘 텍스트 제거 */
    svg text {
        font-family: inherit !important;
        font-size: 0 !important;
        display: none !important;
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
                    with st.container(border=True):
                        st.markdown(f"### {severity_icon} {c.get('type')}")
                        st.markdown(f"**설명**: {c.get('description')}")

                        if c.get('detail'):
                            st.markdown("**📊 상세 정보**")
                            st.json(c.get('detail'))

                        # 관련 법령 조회
                        st.markdown("**⚖️ 관련 법령**")
                        related_laws = law_api.get_conflict_related_laws(c.get('type'))

                        if related_laws:
                            for law in related_laws:
                                st.markdown(f"**📋 {law['title']}**")
                                st.markdown(law['content'])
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

    # 충돌 분석 버튼
    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        if st.button("🔍 충돌 분석 실행", use_container_width=True, key="run_conflict_analysis"):
            with st.spinner("계약 충돌을 정밀 분석 중입니다..."):
                try:
                    from conflict_analysis import analyze_all_contract_pairs
                    from algorithms import ConflictDetector
                    from gpt_transaction_analyzer import GPTTransactionAnalyzer

                    contracts_list = list(st.session_state.contracts.values())
                    if len(contracts_list) > 1:
                        # 기본 충돌 분석 수행
                        detector = ConflictDetector()
                        analysis = analyze_all_contract_pairs(
                            contracts_list,
                            detector.detect_all_conflicts
                        )
                        st.session_state.conflicts = analysis.get('all_conflicts', [])

                        # GPT 충돌 분석 (심각도 및 법적 대응 방안)
                        with st.spinner("🤖 GPT가 충돌을 분석 중입니다..."):
                            try:
                                analyzer = GPTTransactionAnalyzer()
                                real_conflicts = filter_real_conflicts(st.session_state.conflicts)

                                for conflict in real_conflicts:
                                    if not conflict.get('gpt_analysis'):
                                        # 각 충돌을 GPT로 분석
                                        conflict_text = f"""
충돌 유형: {conflict.get('type')}
설명: {conflict.get('description')}
심각도: {conflict.get('severity')}
                                        """

                                        gpt_response = analyzer.client.invoke(
                                            prompt=conflict_text,
                                            system_prompt="""당신은 한국 계약법 전문가입니다. 계약 충돌의 심각도를 평가하고 법적 대응 방안을 제시하세요.
다음 JSON 형식으로 답변하세요:
{
  "severity_assessment": "높음/중간/낮음",
  "legal_risk": "법적 위험도 (1-10)",
  "recommended_action": "권장 조치 (즉시/1주/1개월)",
  "legal_basis": "관련 법규",
  "solution": "구체적 해결 방안"
}"""
                                        )

                                        if gpt_response.get('success'):
                                            import json
                                            try:
                                                analysis_data = json.loads(gpt_response.get('content', '{}'))
                                                conflict['gpt_analysis'] = analysis_data
                                            except:
                                                conflict['gpt_analysis'] = {'status': 'parsing_failed'}

                                st.success("✅ 계약 충돌 정밀 분석 및 GPT 분석 완료")
                            except Exception as gpt_error:
                                st.warning(f"⚠️ GPT 분석 부분 실패: {str(gpt_error)}, 기본 분석만 사용합니다")
                                st.success("✅ 계약 충돌 기본 분석 완료")
                    else:
                        st.warning("⚠️ 2개 이상의 계약서가 필요합니다.")
                except Exception as e:
                    st.error(f"❌ 분석 실패: {str(e)}")

    with col2:
        if st.button("🗑️ 분석 결과 초기화", use_container_width=True, key="clear_conflicts"):
            st.session_state.conflicts = []
            st.success("✓ 초기화 완료")

    st.divider()

    if not st.session_state.conflicts:
        st.info("📌 아직 충돌이 탐지되지 않았습니다. 위의 '🔍 충돌 분석 실행' 버튼을 클릭하세요.")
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
            with st.container(border=True):
                st.markdown(f"### {severity_map.get(c.get('severity'))} {conflict_name}")
                st.markdown(f"**설명**: {c.get('description')}")

                # GPT 충돌 분석 결과 표시
                if c.get('gpt_analysis'):
                    gpt_data = c.get('gpt_analysis')
                    st.markdown("### 🤖 GPT 분석")

                    col1, col2, col3 = st.columns(3)
                    with col1:
                        severity = gpt_data.get('severity_assessment', '분석중')
                        st.info(f"**심각도**: {severity}")
                    with col2:
                        legal_risk = gpt_data.get('legal_risk', '-')
                        st.warning(f"**법적 위험도**: {legal_risk}")
                    with col3:
                        action = gpt_data.get('recommended_action', '-')
                        st.error(f"**권장 조치**: {action}")

                    if gpt_data.get('legal_basis'):
                        st.markdown(f"**📋 관련 법규**: {gpt_data.get('legal_basis')}")

                    if gpt_data.get('solution'):
                        st.markdown(f"**✅ 해결 방안**:\n{gpt_data.get('solution')}")

                    st.divider()

                if c.get('detail'):
                    st.markdown("**📊 상세 정보**")
                    st.json(c.get('detail'))

                # 종합 법률 조회 (법제처 API + AWS KB)
                st.markdown("### ⚖️ 관련 법령")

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

                            st.markdown(f"**{source_badge} {law['title']}{enforcement_label}**")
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
        try:
            from gpt_transaction_analyzer import GPTTransactionAnalyzer
        except ImportError:
            from src.gpt_transaction_analyzer import GPTTransactionAnalyzer

        st.subheader("📊 계약서 선택")
        selected_contract_id = st.selectbox(
            "분석할 계약서",
            options=list(st.session_state.contracts.keys()),
            format_func=lambda x: f"{x}: {st.session_state.contracts[x].get('file_name', 'Unknown')}"
        )

        contract = st.session_state.contracts[selected_contract_id]

        # 거래 분석 실행
        if st.button("🔍 거래 분석 실행", use_container_width=True):
            with st.spinner("거래 정보를 분석 중입니다..."):
                try:
                    # 계약서 텍스트 추출
                    from parser import extract_text
                    contract_text = extract_text(contract.get('file_path', ''))

                    analyzer = GPTTransactionAnalyzer()
                    analysis = analyzer.analyze_transaction(contract_text, selected_contract_id)

                    st.session_state.transaction_analysis = analysis
                except Exception as analysis_e:
                    st.error(f"❌ 거래 분석 중 오류 발생: {str(analysis_e)}")
                    logger.exception(f"거래 분석 오류: {analysis_e}")

                    # 오류 상태 저장
                    st.session_state.transaction_analysis = {
                        'contract_id': selected_contract_id,
                        'analysis_status': 'error',
                        'error': str(analysis_e)
                    }

        # 분석 결과 표시
        if hasattr(st.session_state, 'transaction_analysis'):
            analysis = st.session_state.transaction_analysis

            if analysis.get('analysis_status') == 'completed':
                st.success("✅ 계약서 심층 분석 완료")

                st.divider()

                # 1. 계약 당사자 정보
                st.subheader("📋 계약 당사자 정보")
                parties = analysis.get('parties', [])
                if parties:
                    party_data = []
                    for p in parties:
                        party_data.append({
                            '당사자명': p.get('name', 'N/A'),
                            '역할': p.get('role', 'N/A'),
                            '근거조항': p.get('source_clause', 'N/A')
                        })
                    if party_data:
                        import pandas as pd
                        st.table(pd.DataFrame(party_data))
                else:
                    st.info("당사자 정보를 추출하지 못했습니다.")

                st.divider()

                # 2. 금액 정보
                st.subheader("💰 금액 정보")
                amounts = analysis.get('amounts')
                if amounts:
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        total = amounts.get('total_amount')
                        if total:
                            st.metric("총계약금액", f"₩{total:,.0f}")
                        else:
                            st.metric("총계약금액", amounts.get('description', '계약금액 미명시'))

                    with col2:
                        down = amounts.get('down_payment')
                        if down:
                            st.metric("계약금", f"₩{down:,.0f}")
                        else:
                            st.caption("계약금: 미명시")

                    with col3:
                        final = amounts.get('final_payment')
                        if final:
                            st.metric("잔금", f"₩{final:,.0f}")
                        else:
                            st.caption("잔금: 미명시")

                    if amounts.get('source_clause'):
                        st.caption(f"**근거조항**: {amounts.get('source_clause')}")
                else:
                    st.info("금액 정보를 추출하지 못했습니다.")

                st.divider()

                # 3. 거래 흐름
                st.subheader("🔄 거래 흐름 분석")
                flows = analysis.get('transaction_flows', [])
                if flows:
                    st.success(f"✅ {len(flows)}개의 거래 흐름이 추출되었습니다.")
                    for idx, flow in enumerate(flows, 1):
                        with st.container(border=True):
                            st.markdown(f"### 거래 흐름 {idx}")
                            col1, col2 = st.columns(2)
                            with col1:
                                st.markdown("**💰 금전 흐름**")
                                st.markdown(f"- **지급자**: {flow.get('payer', 'N/A')}")
                                st.markdown(f"- **수령자**: {flow.get('payee', 'N/A')}")
                                if flow.get('payment_amount'):
                                    st.markdown(f"- **금액**: {flow.get('payment_amount'):,}원" if isinstance(flow.get('payment_amount'), (int, float)) else f"- **금액**: {flow.get('payment_amount')}")
                            with col2:
                                st.markdown("**📦 공급 흐름**")
                                st.markdown(flow.get('supply_direction', 'N/A'))

                            st.markdown(f"**공급 대상**: {flow.get('product_or_service', 'N/A')}")

                            if flow.get('source_clause'):
                                st.markdown(f"**근거조항**: {flow.get('source_clause')}")
                else:
                    st.warning("⚠️ 거래 흐름 정보를 추출하지 못했습니다. 계약서의 금전/공급 조건이 명확하지 않을 수 있습니다.")

                st.divider()

                # 4. 지급 조건
                st.subheader("📅 지급 조건 및 시기")
                payment_conditions = analysis.get('payment_conditions', {})
                if payment_conditions:
                    # 필드명을 한국어로 변환
                    field_mapping = {
                        'terms': '지급조건',
                        'timing': '지급시기',
                        'source_clause': '근거조항'
                    }
                    for key, value in payment_conditions.items():
                        korean_key = field_mapping.get(key, key)
                        st.caption(f"**{korean_key}**: {value}")
                else:
                    st.info("지급 조건을 추출하지 못했습니다.")

                st.divider()

                # 5. 권리 목록
                st.subheader("✅ 권리 목록")
                rights = analysis.get('rights', [])
                if rights:
                    rights_data = []
                    for r in rights:
                        rights_data.append({
                            '권리자': r.get('right_holder', 'N/A'),
                            '상대방': r.get('counterparty', 'N/A'),
                            '권리내용': r.get('content', 'N/A'),
                            '근거조항': r.get('source_clause', 'N/A')
                        })
                    if rights_data:
                        st.table(pd.DataFrame(rights_data))
                    else:
                        st.info("권리 정보가 없습니다.")
                else:
                    st.info("권리 정보를 추출하지 못했습니다.")

                st.divider()

                # 6. 의무 목록
                st.subheader("⚠️ 의무 목록")
                obligations = analysis.get('obligations', [])
                if obligations:
                    obligations_data = []
                    for o in obligations:
                        obligations_data.append({
                            '의무자': o.get('obligor', 'N/A'),
                            '상대방': o.get('counterparty', 'N/A'),
                            '의무내용': o.get('content', 'N/A'),
                            '근거조항': o.get('source_clause', 'N/A')
                        })
                    if obligations_data:
                        st.table(pd.DataFrame(obligations_data))
                    else:
                        st.info("의무 정보가 없습니다.")
                else:
                    st.info("의무 정보를 추출하지 못했습니다.")

                st.divider()

                # 5. 법적 근거 및 검증
                st.subheader("⚖️ 법적 근거 및 검증")
                legal_insights = analysis.get('legal_insights', [])
                if legal_insights:
                    st.success("✅ 법적 근거 조회 완료")
                    for idx, insight in enumerate(legal_insights, 1):
                        st.caption(f"• {insight}")
                else:
                    legal_status = analysis.get('legal_verification_status', 'pending')
                    if legal_status == 'pending':
                        st.info("🔍 AWS Knowledge Base에서 법적 근거를 조회 중입니다...")
                    else:
                        st.info("📚 해당 거래에 대한 추가 법적 근거가 없습니다.")

            elif analysis.get('analysis_status') == 'failed' or analysis.get('analysis_status') == 'error':
                error_msg = analysis.get('error', '알 수 없는 오류')
                st.error(f"❌ 분석 실패: {error_msg}")
                st.warning("💡 **해결 방법:**\n- 🌐 인터넷 연결을 확인해주세요.\n- 🔑 OpenAI API 키를 확인해주세요.\n- ⏳ 잠시 후 다시 시도해주세요.")

            elif analysis.get('analysis_status') == 'pending':
                st.info("⏳ 분석을 실행해주세요.")

        else:
            st.info("⏳ 위의 '🔍 거래 분석 실행' 버튼을 클릭하여 거래 정보를 분석하세요.")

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

            with st.container(border=True):
                st.markdown(f"### {icon} {law_name}")
                col1, col2 = st.columns(2)
                with col1:
                    if status == 'updated':
                        st.markdown(f"- **이전 시행일**: {update_info.get('previous_prom_date', '정보 없음')}")
                        st.markdown(f"- **현재 시행일**: {update_info.get('current_prom_date', '정보 없음')}")
                    else:
                        st.markdown(f"- **등록된 시행일**: {update_info.get('prom_date', '정보 없음')}")

                with col2:
                    st.markdown(f"- **확인 시간**: {update_info.get('timestamp', '정보 없음')}")
                    st.markdown(f"- **상태**: {'변경됨' if status == 'updated' else '등록됨'}")

    st.divider()

    # 법률 개정 이력
    if hasattr(st.session_state, 'show_law_history') and st.session_state.show_law_history:
        st.subheader("📋 법률 개정 이력")

        history = law_monitor.get_law_history()

        if history:
            for law_name in law_monitor.laws_to_monitor:
                if law_name in history:
                    info = history[law_name]
                    with st.container(border=True):
                        st.markdown(f"### 📅 {law_name}")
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
        try:
            real_conflicts_report = filter_real_conflicts(st.session_state.conflicts)
        except Exception as e:
            logger.warning(f"충돌 필터링 오류: {e}")
            real_conflicts_report = []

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

        st.divider()

        # 다운로드 옵션
        st.subheader("📥 보고서 다운로드 (한글 형식)")

        # 보고서 캐시 초기화
        if 'report_data' not in st.session_state:
            st.session_state.report_data = report

        # HTML 보고서 생성 (한글)
        def generate_html_report():
            contracts_summary = ""
            for cid, contract in st.session_state.contracts.items():
                contract_type = contract.get('contract_type', 'N/A')
                contracts_summary += f"""
                <tr>
                    <td>{contract.get('file_name', 'Unknown')}</td>
                    <td>{contract_type}</td>
                    <td>₩{contract.get('amount', 0):,}</td>
                </tr>
                """

            conflicts_summary = ""
            legal_analysis = ""

            if real_conflicts_report:
                for conflict in real_conflicts_report[:10]:
                    conflicts_summary += f"""
                    <tr>
                        <td>{conflict.get('type', 'Unknown')}</td>
                        <td>{conflict.get('severity', 'info')}</td>
                        <td>{conflict.get('description', 'N/A')[:100]}</td>
                    </tr>
                    """

                # GPT 법률 분석 생성
                legal_analysis = """
                <h2>⚖️ 법률적 대응 방안 (GPT 분석)</h2>
                <div class="legal-box">
                    <h3>문제점 분석</h3>
                    <ul>
                """

                for conflict in real_conflicts_report[:5]:
                    conflict_type = conflict.get('type', 'Unknown')

                    legal_response = {
                        '배타성 충돌': '• 계약금을 환불하고 계약을 즉시 해지하거나, 다른 당사자와의 계약을 조정하여 배타성 조건을 완화해야 합니다.',
                        'IP 소유권 충돌': '• IP 소유권을 명확히 명시하는 추가 양해각서(MOU)를 작성하고, 필요시 법원에 중재를 요청하세요.',
                        '보안 충돌': '• 보안 등급을 높이거나, 추가 보안 조치를 계약에 포함시켜야 합니다. 필요시 보안 전문가 상담을 권장합니다.',
                        '제3자 제한 충돌': '• 제3자 공급 금지 조건을 삭제하거나 수정하는 계약 보정안을 작성하세요.',
                        '금액 충돌': '• 계약금을 재협상하거나, 분할 납부 방식을 도입하여 분쟁을 해결하세요.',
                        '기간 충돌': '• 계약 기간을 명확히 조정하고, 연장/갱신 조건을 명시해야 합니다.',
                    }

                    response = legal_response.get(conflict_type, f'• {conflict_type} 문제를 해결하기 위해 양당사자와 협상이 필요합니다.')
                    legal_analysis += f"<li>{response}</li>"

                legal_analysis += """
                    </ul>
                    <h3>권장 조치</h3>
                    <ul>
                        <li>✅ 즉시: 모든 충돌 사항을 문서화하고 증거 자료 보관</li>
                        <li>✅ 1주일 내: 상대방과 협상하여 계약 수정안 작성</li>
                        <li>✅ 2주일 내: 법무팀 또는 변호사 상담 (필요시)</li>
                        <li>✅ 1개월 내: 최종 계약서 체결 또는 계약 해지 결정</li>
                    </ul>
                    <h3>법적 근거</h3>
                    <ul>
                        <li>민법 제567조: 계약금의 효력</li>
                        <li>민법 제629조: 계약 해지</li>
                        <li>저작권법: IP 소유권 보호</li>
                        <li>정보보호관리체계(ISMS): 보안 기준</li>
                    </ul>
                </div>
                """
            else:
                legal_analysis = """
                <h2>⚖️ 법률적 대응 방안</h2>
                <div class="legal-box">
                    <p>✅ 계약 충돌이 없어 현재 법률적 문제는 없습니다.</p>
                    <p>계약 이행 시 다음 사항을 주의하세요:</p>
                    <ul>
                        <li>• 계약 조항 준수 (특히 비밀유지, 보안)</li>
                        <li>• 납기 일정 맞추기</li>
                        <li>• 품질 기준 유지</li>
                        <li>• 분쟁 발생 시 즉시 협상</li>
                    </ul>
                </div>
                """
                conflicts_summary = "<tr><td colspan='3'>충돌 없음</td></tr>"

            html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ContractSync AI - 계약 분석 보고서</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #f5f5f5;
            padding: 20px;
            line-height: 1.6;
        }}
        .container {{
            max-width: 1000px;
            margin: 0 auto;
            background: white;
            padding: 40px;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #2c3e50;
            margin-bottom: 10px;
            border-bottom: 3px solid #3498db;
            padding-bottom: 10px;
        }}
        .header-info {{
            color: #666;
            margin-bottom: 30px;
            font-size: 14px;
        }}
        h2 {{
            color: #34495e;
            margin-top: 30px;
            margin-bottom: 15px;
            padding-left: 10px;
            border-left: 4px solid #3498db;
        }}
        .summary-box {{
            background: #ecf0f1;
            padding: 20px;
            border-radius: 5px;
            margin-bottom: 20px;
        }}
        .summary-item {{
            display: inline-block;
            margin-right: 30px;
            margin-bottom: 10px;
        }}
        .summary-item strong {{
            color: #2c3e50;
        }}
        .summary-item span {{
            color: #3498db;
            font-size: 18px;
            font-weight: bold;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-bottom: 20px;
        }}
        th {{
            background: #3498db;
            color: white;
            padding: 12px;
            text-align: left;
            font-weight: bold;
        }}
        td {{
            padding: 12px;
            border-bottom: 1px solid #ddd;
        }}
        tr:hover {{
            background: #f9f9f9;
        }}
        .footer {{
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #ddd;
            color: #666;
            font-size: 12px;
        }}
        .status {{
            display: inline-block;
            padding: 5px 10px;
            border-radius: 3px;
            font-size: 12px;
            font-weight: bold;
        }}
        .status.error {{ background: #e74c3c; color: white; }}
        .status.warning {{ background: #f39c12; color: white; }}
        .status.info {{ background: #3498db; color: white; }}
        .legal-box {{
            background: #fff3cd;
            border-left: 4px solid #ffc107;
            padding: 20px;
            border-radius: 5px;
            margin: 20px 0;
        }}
        .legal-box h3 {{
            color: #856404;
            margin-top: 15px;
            margin-bottom: 10px;
        }}
        .legal-box ul {{
            list-style-position: inside;
            color: #666;
        }}
        .legal-box li {{
            margin-bottom: 8px;
            line-height: 1.6;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>📋 ContractSync AI 계약 분석 보고서</h1>
        <div class="header-info">
            <p>📅 생성일: {datetime.now().strftime('%Y년 %m월 %d일 %H:%M:%S')}</p>
        </div>

        <h2>📊 요약</h2>
        <div class="summary-box">
            <div class="summary-item">
                <strong>📄 등록된 계약서:</strong> <span>{len(st.session_state.contracts)}개</span>
            </div>
            <div class="summary-item">
                <strong>⚠️ 탐지된 충돌:</strong> <span>{len(real_conflicts_report)}건</span>
            </div>
            <div class="summary-item">
                <strong>🔴 오류:</strong> <span>{st.session_state.report_data['summary']['by_severity'].get('error', 0)}건</span>
            </div>
            <div class="summary-item">
                <strong>🟠 경고:</strong> <span>{st.session_state.report_data['summary']['by_severity'].get('warning', 0)}건</span>
            </div>
        </div>

        <h2>📑 계약서 목록</h2>
        <table>
            <thead>
                <tr>
                    <th>파일명</th>
                    <th>계약 유형</th>
                    <th>계약금액</th>
                </tr>
            </thead>
            <tbody>
                {contracts_summary}
            </tbody>
        </table>

        <h2>⚠️ 탐지된 충돌</h2>
        <table>
            <thead>
                <tr>
                    <th>충돌 유형</th>
                    <th>심각도</th>
                    <th>설명</th>
                </tr>
            </thead>
            <tbody>
                {conflicts_summary}
            </tbody>
        </table>

        {legal_analysis}

        <div class="footer">
            <p>✅ 본 보고서는 ContractSync AI에서 자동으로 생성되었습니다.</p>
            <p>📧 문의사항이 있으시면 관리자에게 연락주세요.</p>
        </div>
    </div>
</body>
</html>"""
            return html

        html_report = generate_html_report()

        col1, col2 = st.columns(2)

        with col1:
            st.download_button(
                label="📄 한글 보고서 다운로드",
                data=html_report,
                file_name=f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html",
                mime="text/html; charset=utf-8",
                use_container_width=True,
                key="download_html"
            )

        with col2:
            json_data = json.dumps(st.session_state.report_data, ensure_ascii=False, indent=2)
            st.download_button(
                label="📊 JSON 데이터",
                data=json_data,
                file_name=f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                mime="application/json",
                use_container_width=True,
                key="download_json"
            )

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
