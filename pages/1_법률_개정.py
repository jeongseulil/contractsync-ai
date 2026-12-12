import streamlit as st
import sys
from pathlib import Path
from datetime import datetime, timedelta
import json
import uuid
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from typing import Dict, List, Optional

# 모듈 import
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from database import (
    init_database, get_all_contracts, get_law_monitor,
    get_law_revisions, get_law_contract_impacts,
    get_notifications, mark_notification_as_read,
    save_law_contract_impact, save_notification
)
from law_scheduler import get_scheduler, start_law_scheduler
from algorithms import (
    ConflictDetector, identify_affected_contracts,
    batch_revalidate_contracts, analyze_law_contract_impact
)
from law_api import get_law_api

# 페이지 설정
st.set_page_config(
    page_title="법률 개정 감시",
    page_icon="⚖️",
    layout="wide"
)

st.markdown("""
    <style>
    * { font-family: 'Noto Sans KR', 'Arial', sans-serif; }
    </style>
""", unsafe_allow_html=True)

st.title("⚖️ 법률 개정 감시 시스템")
st.markdown("**한국 주요 법률의 개정 사항을 자동으로 감시하고 계약서 영향도를 분석합니다.**")
st.divider()

# ==================== 1. 자동 감시 상태 대시보드 ====================
st.header("1️⃣ 자동 감시 상태 대시보드")

col1, col2, col3, col4 = st.columns(4)

try:
    scheduler = get_scheduler()
    is_running = scheduler.is_running if scheduler else False
except:
    is_running = False

with col1:
    st.metric(
        "감시 상태",
        "🟢 실행 중" if is_running else "🔴 중지됨",
        help="법률 개정 자동 감시 상태"
    )

# 대상 법률 정보
target_laws = get_law_monitor()
target_law_count = len(target_laws) if target_laws else 0

with col2:
    st.metric(
        "감시 대상",
        f"{target_law_count}개 법률",
        help="자동 감시 대상 법률 수"
    )

# 최근 개정 감지
recent_revisions = get_law_revisions() if get_law_revisions else []
revision_count = len([r for r in recent_revisions if r.get('detection_time')]) if recent_revisions else 0

with col3:
    st.metric(
        "최근 개정",
        f"{revision_count}건 감지",
        help="최근 감지된 법률 개정 건수"
    )

# 영향받은 계약서
impacts = get_law_contract_impacts() if get_law_contract_impacts else []
affected_contracts = len(set([i.get('contract_id') for i in impacts])) if impacts else 0

with col4:
    st.metric(
        "영향받는 계약서",
        f"{affected_contracts}개",
        help="개정으로 영향받은 계약서 수"
    )

st.divider()

# ==================== 2. 감시 대상 법률 목록 ====================
st.header("2️⃣ 감시 대상 법률")

col1, col2 = st.columns([3, 1])

with col2:
    if st.button("🔄 수동 검사", key="manual_check", use_container_width=True):
        with st.spinner("법률 개정 검사 중..."):
            try:
                scheduler = get_scheduler()
                if scheduler:
                    result = scheduler.manual_check()
                    st.success(f"✓ 검사 완료: {result}")
                else:
                    st.error("❌ 스케줄러 초기화 실패")
            except Exception as e:
                st.error(f"❌ 검사 실패: {str(e)}")

if target_laws:
    # 법률 목록 테이블
    law_data = []
    for law in target_laws:
        law_data.append({
            "법률명": law.get('law_name', 'N/A'),
            "법률 유형": law.get('law_type', 'N/A'),
            "현재 버전": law.get('current_version', 'N/A'),
            "공포일": law.get('promulgate_date', 'N/A'),
            "시행일": law.get('enactment_date', 'N/A'),
            "상태": law.get('status', 'current'),
            "마지막 검사": law.get('last_checked_at', 'N/A')
        })

    if law_data:
        df_laws = pd.DataFrame(law_data)
        st.dataframe(df_laws, use_container_width=True, hide_index=True)
else:
    st.info("📌 감시 대상 법률 정보가 없습니다.")

# ==================== 3. 마지막/다음 검사 시간 ====================
st.header("3️⃣ 검사 스케줄")

col1, col2 = st.columns(2)

if target_laws:
    with col1:
        latest_check = max(
            [law.get('last_checked_at') for law in target_laws if law.get('last_checked_at')],
            default=None
        )
        if latest_check:
            st.metric("마지막 검사 시간", latest_check)
        else:
            st.metric("마지막 검사 시간", "아직 검사되지 않음")

    with col2:
        try:
            scheduler = get_scheduler()
            if scheduler and hasattr(scheduler, 'check_interval'):
                next_check = datetime.now() + timedelta(hours=scheduler.check_interval)
                st.metric("다음 검사 예정", next_check.strftime("%Y-%m-%d %H:%M"))
            else:
                st.metric("다음 검사 예정", "24시간 주기")
        except:
            st.metric("다음 검사 예정", "24시간 주기")

st.divider()

# ==================== 4. 최근 개정 법률 목록 ====================
st.header("4️⃣ 최근 개정 법률")

if recent_revisions:
    revision_data = []
    for rev in recent_revisions[:10]:  # 최근 10건만 표시
        revision_data.append({
            "법률 ID": rev.get('law_id', 'N/A')[:20],
            "이전 버전": rev.get('prev_version', 'N/A'),
            "새 버전": rev.get('new_version', 'N/A'),
            "개정 날짜": rev.get('revision_date', 'N/A'),
            "감지 시간": rev.get('detection_time', 'N/A'),
            "상태": "재검증 중" if not rev.get('processed') else "완료"
        })

    df_revisions = pd.DataFrame(revision_data)
    st.dataframe(df_revisions, use_container_width=True, hide_index=True)
else:
    st.info("📌 최근 개정 정보가 없습니다.")

st.divider()

# ==================== 5. 개정 전후 법률 조항 비교 ====================
st.header("5️⃣ 개정 전후 비교")

if recent_revisions:
    selected_revision = st.selectbox(
        "비교할 개정안을 선택하세요",
        options=recent_revisions[:10],
        format_func=lambda x: f"{x.get('law_id', 'N/A')[:20]} - {x.get('revision_date', 'N/A')}",
        key="revision_select"
    )

    if selected_revision:
        col1, col2 = st.columns(2)

        with col1:
            st.subheader("📋 개정 전 조항")
            prev_content = selected_revision.get('prev_content', 'N/A')
            if prev_content and prev_content != 'N/A':
                st.text_area(
                    "Previous Content",
                    value=prev_content[:500],
                    height=200,
                    disabled=True,
                    label_visibility="collapsed"
                )
            else:
                st.info("개정 전 내용 없음")

        with col2:
            st.subheader("✏️ 개정 후 조항")
            new_content = selected_revision.get('new_content', 'N/A')
            if new_content and new_content != 'N/A':
                st.text_area(
                    "New Content",
                    value=new_content[:500],
                    height=200,
                    disabled=True,
                    label_visibility="collapsed"
                )
            else:
                st.info("개정 후 내용 없음")

        # 변경 사항 요약
        changed_articles = selected_revision.get('changed_articles', 'N/A')
        if changed_articles and changed_articles != 'N/A':
            st.subheader("🔄 변경된 조항")
            st.write(changed_articles)
else:
    st.info("📌 비교할 개정안이 없습니다.")

st.divider()

# ==================== 6. 현행/시행예정 법률 구분 ====================
st.header("6️⃣ 현행 및 시행 예정 법률")

if target_laws:
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("📄 현행 법률")
        current_laws = [l for l in target_laws if l.get('status') == 'current']
        if current_laws:
            for law in current_laws:
                st.write(f"• {law.get('law_name', 'N/A')}")
                st.caption(f"시행일: {law.get('enactment_date', 'N/A')}")
        else:
            st.info("현행 법률이 없습니다.")

    with col2:
        st.subheader("⏳ 시행 예정 법률")
        pending_laws = [l for l in target_laws if l.get('status') == 'pending']
        if pending_laws:
            for law in pending_laws:
                st.write(f"• {law.get('law_name', 'N/A')}")
                st.caption(f"시행 예정일: {law.get('enactment_date', 'N/A')}")
        else:
            st.info("시행 예정 법률이 없습니다.")

st.divider()

# ==================== 7. 영향받는 계약서 목록 ====================
st.header("7️⃣ 영향받는 계약서")

all_contracts = get_all_contracts()
if impacts and all_contracts:
    impact_data = []
    for impact in impacts[:20]:  # 최근 20건
        contract = next(
            (c for c in all_contracts if c.get('contract_id') == impact.get('contract_id')),
            None
        )
        if contract:
            impact_data.append({
                "계약서명": contract.get('file_name', 'N/A')[:30],
                "영향도": impact.get('impact_level', 'N/A'),
                "영향받은 조항": impact.get('affected_clauses', 'N/A')[:30],
                "설명": impact.get('description', 'N/A')[:50],
                "권장사항": impact.get('recommendation', 'N/A')[:50],
                "생성일": impact.get('created_at', 'N/A')
            })

    if impact_data:
        df_impacts = pd.DataFrame(impact_data)
        st.dataframe(df_impacts, use_container_width=True, hide_index=True)
    else:
        st.info("📌 영향받는 계약서가 없습니다.")
elif all_contracts:
    st.info("📌 현재 영향받는 계약서가 없습니다.")
else:
    st.info("📌 등록된 계약서가 없습니다.")

st.divider()

# ==================== 8. 영향 관계 그래프 ====================
st.header("8️⃣ 법률-계약서 영향 관계 그래프")

if impacts and all_contracts and recent_revisions:
    try:
        import plotly.graph_objects as go

        fig = go.Figure()

        # 노드 준비
        node_labels = []
        node_colors = []
        node_sizes = []

        # 법률 노드
        law_names = []
        for rev in recent_revisions[:5]:
            law_name = rev.get('law_id', 'Unknown')[:15]
            if law_name not in law_names:
                law_names.append(law_name)
                node_labels.append(law_name)
                node_colors.append('rgba(255, 100, 100, 0.8)')
                node_sizes.append(30)

        # 계약서 노드
        contract_ids = set([i.get('contract_id') for i in impacts])
        for contract_id in list(contract_ids)[:5]:
            contract = next(
                (c for c in all_contracts if c.get('contract_id') == contract_id),
                None
            )
            if contract:
                node_labels.append(contract.get('file_name', 'Unknown')[:20])
                node_colors.append('rgba(100, 150, 255, 0.8)')
                node_sizes.append(25)

        # 엣지 준비
        x_edges = []
        y_edges = []

        for i, law_name in enumerate(law_names):
            for j, contract_label in enumerate(node_labels[len(law_names):], start=len(law_names)):
                x_edges.extend([i, j, None])
                y_edges.extend([i, j, None])

        st.warning("⚠️ 그래프 데이터 준비 중입니다. 실제 데이터 연결 시 완성됩니다.")
        st.info("법률 개정으로 인한 계약서 영향 관계를 시각화합니다:")
        st.markdown("- 🔴 빨간색 노드: 법률")
        st.markdown("- 🔵 파란색 노드: 계약서")
        st.markdown("- 연결선: 영향 관계")

    except Exception as e:
        st.error(f"❌ 그래프 생성 실패: {str(e)}")
else:
    st.info("📌 그래프를 그리기 위한 데이터가 부족합니다.")

st.divider()

# ==================== 9. 위험도 비교 ====================
st.header("9️⃣ 개정 전후 계약서 위험도 비교")

if impacts and all_contracts:
    comparison_data = []
    for impact in impacts[:10]:
        contract = next(
            (c for c in all_contracts if c.get('contract_id') == impact.get('contract_id')),
            None
        )
        if contract:
            # 실제 risk_score가 저장되지 않으므로 임시 데이터 표시
            comparison_data.append({
                "계약서명": contract.get('file_name', 'N/A')[:25],
                "개정 전 위험도": "분석 필요",
                "개정 후 위험도": "분석 중",
                "변화": "재검증 중",
                "영향도": impact.get('impact_level', 'N/A')
            })

    if comparison_data:
        df_comparison = pd.DataFrame(comparison_data)
        st.dataframe(df_comparison, use_container_width=True, hide_index=True)
        st.info("💡 위험도는 자동 재검증 완료 시 업데이트됩니다.")
    else:
        st.info("📌 비교할 데이터가 없습니다.")
else:
    st.info("📌 계약서가 없습니다.")

st.divider()

# ==================== 10. 자동 재검증 결과 ====================
st.header("🔟 자동 재검증 결과")

if recent_revisions:
    unprocessed_revisions = [r for r in recent_revisions if not r.get('processed')]
    processed_revisions = [r for r in recent_revisions if r.get('processed')]

    col1, col2 = st.columns(2)

    with col1:
        st.metric("재검증 대기 중", len(unprocessed_revisions))

    with col2:
        st.metric("재검증 완료", len(processed_revisions))

    if unprocessed_revisions:
        st.subheader("⏳ 재검증 진행 중")
        for rev in unprocessed_revisions[:5]:
            st.write(f"• {rev.get('law_id', 'Unknown')[:30]} - 감지: {rev.get('detection_time', 'N/A')}")
            st.progress(0.5, text="재검증 중...")

    if processed_revisions:
        st.subheader("✅ 재검증 완료")
        for rev in processed_revisions[:5]:
            status_text = rev.get('processing_status', '완료')
            st.write(f"• {rev.get('law_id', 'Unknown')[:30]} - {status_text}")

else:
    st.info("📌 재검증 이력이 없습니다.")

st.divider()

# ==================== 11. 사용자 알림 및 읽음 상태 관리 ====================
st.header("1️⃣1️⃣ 알림 (Notifications)")

notifications = get_notifications()

if notifications:
    # 읽지 않은 알림
    unread_notifs = [n for n in notifications if n.get('status') == 'unread']
    read_notifs = [n for n in notifications if n.get('status') == 'read']

    col1, col2 = st.columns(2)
    with col1:
        st.metric("읽지 않은 알림", len(unread_notifs))
    with col2:
        st.metric("읽은 알림", len(read_notifs))

    # 읽지 않은 알림 표시
    if unread_notifs:
        st.subheader("📢 읽지 않은 알림")
        for notif in unread_notifs[:10]:
            with st.container(border=True):
                col1, col2 = st.columns([4, 1])
                with col1:
                    st.write(f"**{notif.get('title', 'N/A')}**")
                    st.caption(notif.get('message', 'N/A'))
                    st.caption(f"시간: {notif.get('created_at', 'N/A')}")
                with col2:
                    if st.button("✓ 읽음", key=f"mark_read_{notif.get('notification_id')}"):
                        mark_notification_as_read(notif.get('notification_id'))
                        st.rerun()

    # 읽은 알림 표시 (전개 가능)
    if read_notifs:
        with st.expander(f"📋 읽은 알림 ({len(read_notifs)}건)"):
            for notif in read_notifs[:10]:
                st.write(f"• {notif.get('title', 'N/A')}")
                st.caption(f"시간: {notif.get('created_at', 'N/A')}")

else:
    st.info("📌 알림이 없습니다.")

st.divider()

# ==================== 12. 개정 이력 및 보고서 다운로드 ====================
st.header("1️⃣2️⃣ 개정 이력 및 보고서")

col1, col2 = st.columns(2)

with col1:
    if st.button("📥 개정 이력 CSV 다운로드", use_container_width=True):
        if recent_revisions:
            export_data = []
            for rev in recent_revisions:
                export_data.append({
                    "법률 ID": rev.get('law_id', 'N/A'),
                    "이전 버전": rev.get('prev_version', 'N/A'),
                    "새 버전": rev.get('new_version', 'N/A'),
                    "개정 날짜": rev.get('revision_date', 'N/A'),
                    "감지 시간": rev.get('detection_time', 'N/A'),
                    "재검증 여부": "완료" if rev.get('processed') else "대기 중"
                })

            df_export = pd.DataFrame(export_data)
            csv = df_export.to_csv(index=False, encoding='utf-8-sig')
            st.download_button(
                label="📥 다운로드",
                data=csv,
                file_name=f"law_revisions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv"
            )
        else:
            st.info("📌 다운로드할 데이터가 없습니다.")

with col2:
    if st.button("📄 영향 분석 보고서 PDF", use_container_width=True):
        st.info("💡 PDF 보고서 기능은 추후 추가됩니다.")

# 개정 이력 테이블
st.subheader("📊 개정 이력 테이블")

if recent_revisions:
    history_data = []
    for rev in recent_revisions:
        history_data.append({
            "법률 ID": rev.get('law_id', 'N/A')[:25],
            "버전": f"{rev.get('prev_version', 'N/A')} → {rev.get('new_version', 'N/A')}",
            "개정일": rev.get('revision_date', 'N/A'),
            "감지일": rev.get('detection_time', 'N/A'),
            "상태": "완료" if rev.get('processed') else "진행 중"
        })

    df_history = pd.DataFrame(history_data)
    st.dataframe(df_history, use_container_width=True, hide_index=True)
else:
    st.info("📌 개정 이력이 없습니다.")

st.divider()

# 하단 정보
st.markdown("""
---
**ℹ️ 정보**
- 자동 감시 주기: 24시간
- 감시 대상: 민법, 근로기준법, 저작권법, 약관규제법, 부정경쟁법
- 마지막 업데이트: """ + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
