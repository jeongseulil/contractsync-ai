"""Streamlit 헬퍼 함수 (UI 통합)"""
import streamlit as st
import logging
try:
    from openai_client import get_openai_client
    from api_approval import get_approval_manager
except ImportError:
    from src.openai_client import get_openai_client
    from src.api_approval import get_approval_manager

logger = logging.getLogger(__name__)


def show_openai_connection_status():
    """Streamlit 사이드바에 OpenAI 연결 상태 표시"""
    with st.sidebar:
        st.markdown("---")
        st.subheader("🤖 AI 모델 상태")

        # OpenAI 클라이언트 상태
        gpt_client = get_openai_client()
        gpt_status = "✓ 연결됨" if gpt_client.openai_client else "✗ 미연결"
        gpt_color = "green" if gpt_client.openai_client else "red"

        col1, col2 = st.columns([2, 1])
        with col1:
            st.write(f"OpenAI GPT: {gpt_status}")
        with col2:
            st.markdown(f":{gpt_color}[●]")

        # API 사용량 표시
        if gpt_client.openai_client:
            approval_mgr = get_approval_manager()
            usage = approval_mgr.get_total_usage()

            st.markdown("**API 사용량**")
            col1, col2 = st.columns(2)
            with col1:
                st.metric("호출 횟수", usage["total_calls"])
                st.metric("총 토큰", usage["total_input_tokens"] + usage["total_output_tokens"])
            with col2:
                st.metric("누적 비용", f"${usage['total_cost']:.4f}")

            # 작업별 사용량
            if usage["by_operation"]:
                st.markdown("**작업별 사용량**")
                for op, stats in usage["by_operation"].items():
                    st.write(f"- {op}: {stats['count']}회, "
                            f"${stats['total_cost']:.4f}")


def show_ai_analysis_section(contracts: dict, conflicts: list):
    """AI 분석 섹션 UI"""
    st.markdown("---")
    st.subheader("🔍 AI 기반 상세 분석")

    gpt_client = get_openai_client()

    if not gpt_client.openai_client:
        st.warning("⚠️ OpenAI API 키가 설정되지 않았습니다. "
                   ".env 파일에 OPENAI_API_KEY를 추가해주세요.")
        return

    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("📊 계약 분석 (GPT)", key="btn_gpt_analysis"):
            st.info("💡 각 계약서의 조항을 GPT로 상세 분석합니다.")
            st.write("(기능은 준비 중입니다 - 테스트 환경에서 비용 발생)")

    with col2:
        if st.button("⚖️ 충돌 해결책 생성", key="btn_gpt_resolution"):
            st.info("💡 충돌에 대한 법적 해결책을 GPT로 생성합니다.")
            st.write("(기능은 준비 중입니다 - 테스트 환경에서 비용 발생)")

    with col3:
        if st.button("📋 종합 법률 분석", key="btn_gpt_legal"):
            st.info("💡 AWS KB와 법제처 API를 활용하여 법적 분석을 수행합니다.")
            st.write("(기능은 준비 중입니다)")


def show_cost_warning(estimated_cost: float) -> bool:
    """비용 경고 및 사용자 확인

    Returns:
        True if user confirms, False otherwise
    """
    approval_mgr = get_approval_manager()

    # 월 한계 확인
    usage = approval_mgr.get_total_usage()
    if usage["total_cost"] + estimated_cost > 100.0:
        st.error(f"❌ 월간 비용 한계 초과 예상: "
                f"${usage['total_cost']:.2f} + ${estimated_cost:.4f} = "
                f"${usage['total_cost'] + estimated_cost:.2f}")
        return False

    # 일 한계 확인
    if usage["total_cost"] + estimated_cost > 5.0:
        st.warning(f"⚠️ 높은 비용이 발생할 수 있습니다: "
                   f"예상 비용 ${estimated_cost:.4f}")

        col1, col2 = st.columns(2)
        with col1:
            if st.button("계속 진행"):
                return True
        with col2:
            if st.button("취소"):
                return False

        return False

    return True


def show_api_usage_report():
    """API 사용량 상세 보고서 (별도 페이지)"""
    approval_mgr = get_approval_manager()
    usage = approval_mgr.get_total_usage()

    st.header("📊 API 사용량 보고서")

    # 종합 통계
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("총 호출 횟수", usage["total_calls"])
    col2.metric("입력 토큰", usage["total_input_tokens"])
    col3.metric("출력 토큰", usage["total_output_tokens"])
    col4.metric("누적 비용", f"${usage['total_cost']:.4f}")

    # 작업별 상세 정보
    st.subheader("📈 작업별 사용량")
    if usage["by_operation"]:
        for op, stats in usage["by_operation"].items():
            with st.expander(f"{op} - {stats['count']}회"):
                col1, col2, col3 = st.columns(3)
                col1.metric("호출 횟수", stats["count"])
                col2.metric("총 토큰", stats["total_tokens"])
                col3.metric("비용", f"${stats['total_cost']:.6f}")
    else:
        st.info("아직 사용 기록이 없습니다.")
