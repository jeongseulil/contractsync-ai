import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime
from typing import Dict, List
import pandas as pd
from conflict_types import normalize_conflict_type, filter_real_conflicts, is_info_only_conflict

COLORS = {
    'conflict': '#EF553B',      # 빨간색
    'warning': '#FFA15A',       # 주황색
    'normal': '#00CC96',        # 초록색
    'info': '#AB63FA',          # 보라색
    'missing': '#B3B3B3'        # 회색
}


def create_contract_period_chart(contracts: Dict) -> go.Figure:
    """그래프 3: 계약기간 타임라인"""
    if not contracts:
        return go.Figure().add_annotation(text="데이터 없음")

    data = []
    for contract_id, contract_data in contracts.items():
        start = contract_data.get('start_date')
        end = contract_data.get('end_date')
        if start and end:
            data.append({
                'contract': contract_id,
                'start': start,
                'end': end
            })

    if not data:
        return go.Figure().add_annotation(text="데이터 없음")

    df = pd.DataFrame(data)

    fig = go.Figure()

    for idx, row in df.iterrows():
        fig.add_trace(go.Scatter(
            x=[row['start'], row['end']],
            y=[row['contract'], row['contract']],
            mode='lines+markers',
            line=dict(width=15, color=COLORS['normal']),
            name=row['contract'],
            hovertemplate=f"{row['contract']}<br>시작: {row['start']}<br>종료: {row['end']}<extra></extra>"
        ))

    fig.update_layout(
        title="계약기간 타임라인",
        xaxis_title="날짜",
        yaxis_title="계약서",
        height=250,
        hovermode='closest'
    )

    return fig

def create_conflict_type_chart(conflicts: List[Dict]) -> go.Figure:
    """그래프 4: 충돌 유형별 통계"""
    if not conflicts:
        return go.Figure().add_annotation(text="데이터 없음")

    conflict_types = {}
    for conflict in conflicts:
        ctype = conflict.get('type', '기타')
        conflict_types[ctype] = conflict_types.get(ctype, 0) + 1

    df = pd.DataFrame(list(conflict_types.items()), columns=['유형', '건수'])

    fig = go.Figure(
        data=[go.Bar(
            y=df['유형'],
            x=df['건수'],
            orientation='h',
            marker_color=COLORS['warning'],
            text=df['건수'],
            textposition='auto'
        )]
    )

    fig.update_layout(
        title="충돌 유형별 통계",
        xaxis_title="건수",
        height=250,
        showlegend=False
    )

    return fig

def create_comparison_chart(before: Dict, after: Dict) -> go.Figure:
    """그래프 5: 수정 전후 비교"""
    categories = ['기간 중복', '업무시간', '지식재산권', '비밀유지']

    before_values = [
        before.get('period_conflicts', 0),
        before.get('hours_conflicts', 0),
        before.get('ip_conflicts', 0),
        before.get('security_conflicts', 0)
    ]

    after_values = [
        after.get('period_conflicts', 0),
        after.get('hours_conflicts', 0),
        after.get('ip_conflicts', 0),
        after.get('security_conflicts', 0)
    ]

    fig = go.Figure(
        data=[
            go.Bar(name='수정 전', x=categories, y=before_values, marker_color=COLORS['conflict']),
            go.Bar(name='수정 후', x=categories, y=after_values, marker_color=COLORS['normal'])
        ]
    )

    fig.update_layout(
        title="계약 수정 전후 비교",
        barmode='group',
        xaxis_title="항목",
        yaxis_title="충돌 건수",
        height=300
    )

    return fig

def create_legal_history_chart(history: List[Dict]) -> go.Figure:
    """그래프 6: 법률 개정 및 재검증 이력"""
    if not history:
        fig = go.Figure()
        fig.add_annotation(
            text="데이터 없음<br>(아직 법률 개정이 발생하지 않았습니다)",
            showarrow=False,
            xref="paper",
            yref="paper",
            x=0.5,
            y=0.5
        )
        fig.update_layout(height=250)
        return fig

    df = pd.DataFrame(history)

    fig = go.Figure(
        data=[go.Scatter(
            x=df['date'],
            y=df['event'],
            mode='markers+lines',
            marker=dict(size=10, color=COLORS['info']),
            text=df['description'],
            hovertemplate='%{x}<br>%{text}<extra></extra>'
        )]
    )

    fig.update_layout(
        title="법률 개정 및 재검증 이력",
        xaxis_title="날짜",
        yaxis_title="이벤트",
        height=250
    )

    return fig

def create_conflict_severity_chart(conflicts: List[Dict]) -> go.Figure:
    """그래프: 충돌 심각도 분포 (Pie Chart)"""
    if not conflicts:
        fig = go.Figure()
        fig.add_annotation(text="충돌 없음")
        return fig

    severity_counts = {'error': 0, 'warning': 0, 'info': 0}
    for conflict in conflicts:
        severity = conflict.get('severity', 'info')
        if severity in severity_counts:
            severity_counts[severity] += 1

    labels = []
    values = []
    colors = []

    severity_map = {
        'error': (COLORS['conflict'], '🔴 오류'),
        'warning': (COLORS['warning'], '🟠 경고'),
        'info': (COLORS['info'], '🟡 정보')
    }

    for severity, (color, label) in severity_map.items():
        if severity_counts[severity] > 0:
            labels.append(label)
            values.append(severity_counts[severity])
            colors.append(color)

    fig = go.Figure(
        data=[go.Pie(
            labels=labels,
            values=values,
            marker=dict(colors=colors),
            textposition='inside',
            textinfo='label+value'
        )]
    )

    fig.update_layout(
        title="충돌 심각도 분포",
        height=300,
        showlegend=False
    )

    return fig

def create_conflict_type_chart(conflicts: List[Dict]) -> go.Figure:
    """그래프: 충돌 유형별 통계 (참고 정보 제외)"""
    if not conflicts:
        fig = go.Figure()
        fig.add_annotation(text="충돌 없음")
        return fig

    # 실제 충돌만 필터링 (참고 정보 제외)
    real_conflicts = filter_real_conflicts(conflicts)

    type_counts = {}
    for conflict in real_conflicts:
        raw_type = conflict.get('type') or conflict.get('conflict_type', '')
        type_key, conflict_name = normalize_conflict_type(raw_type)
        type_counts[conflict_name] = type_counts.get(conflict_name, 0) + 1

    types = list(type_counts.keys())
    counts = list(type_counts.values())

    fig = go.Figure(
        data=[go.Bar(
            x=types,
            y=counts,
            marker_color=COLORS['warning'],
            text=counts,
            textposition='auto'
        )]
    )

    fig.update_layout(
        title="충돌 유형별 현황",
        xaxis_title="충돌 유형",
        yaxis_title="건수",
        height=300,
        xaxis_tickangle=-45,
        showlegend=False
    )

    return fig

def create_risk_assessment_chart(conflicts: List[Dict]) -> Dict:
    """위험도 산정 기준 및 결과 (참고 정보 제외)"""
    risk_scores = {
        'error': 100,      # 치명적 오류
        'warning': 50,     # 경고 수준
        'info': 10         # 정보 수준
    }

    # 실제 충돌만 필터링
    real_conflicts = filter_real_conflicts(conflicts)

    total_risk = 0
    details = []

    for conflict in real_conflicts:
        severity = conflict.get('severity', 'info')
        rule = conflict.get('rule', 0)
        raw_type = conflict.get('type') or conflict.get('conflict_type', '')
        type_key, conflict_name = normalize_conflict_type(raw_type)
        score = risk_scores.get(severity, 10)

        total_risk += score

        details.append({
            'rule': f"규칙 {rule}",
            'type': conflict_name,
            'severity': severity,
            'score': score,
            'description': conflict.get('description', '')
        })

    # 최종 위험도 평가
    if total_risk == 0:
        risk_level = "안전"
        color = COLORS['normal']
    elif total_risk <= 50:
        risk_level = "낮음"
        color = COLORS['normal']
    elif total_risk <= 150:
        risk_level = "중간"
        color = COLORS['warning']
    else:
        risk_level = "높음"
        color = COLORS['conflict']

    return {
        'total_score': total_risk,
        'risk_level': risk_level,
        'color': color,
        'details': details,
        'scoring_basis': {
            'error': risk_scores['error'],
            'warning': risk_scores['warning'],
            'info': risk_scores['info']
        }
    }


