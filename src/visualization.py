import plotly.graph_objects as go
import plotly.express as px
import networkx as nx
from datetime import datetime
from typing import Dict, List
import pandas as pd

COLORS = {
    'conflict': '#EF553B',      # 빨간색
    'warning': '#FFA15A',       # 주황색
    'normal': '#00CC96',        # 초록색
    'info': '#AB63FA',          # 보라색
    'missing': '#B3B3B3'        # 회색
}

def create_contract_relationship_graph(contracts: Dict, conflicts: List[Dict]) -> go.Figure:
    """그래프 1: 계약 관계 그래프 (NetworkX + Plotly)"""
    G = nx.Graph()

    # 노드 추가
    for contract_id, contract_data in contracts.items():
        G.add_node(contract_id, label=contract_id)

    # 엣지 추가 (충돌이 있는 경우)
    for conflict in conflicts:
        a = conflict.get('contract_a_id') or conflict.get('contract_a')
        b = conflict.get('contract_b_id') or conflict.get('contract_b')
        severity = conflict.get('severity', 'info')

        if a and b:
            G.add_edge(a, b, severity=severity)

    # 레이아웃 계산
    if len(G.nodes) > 0:
        pos = nx.spring_layout(G, k=2, iterations=50)
    else:
        pos = {}

    # Plotly 그래프 생성
    edge_traces = []
    edge_colors = []

    for edge in G.edges(data=True):
        x0, y0 = pos.get(edge[0], (0, 0))
        x1, y1 = pos.get(edge[1], (0, 0))
        severity = edge[2].get('severity', 'info')

        color_map = {
            'error': COLORS['conflict'],
            'warning': COLORS['warning'],
            'info': COLORS['info']
        }
        edge_color = color_map.get(severity, COLORS['missing'])

        edge_trace = go.Scatter(
            x=[x0, x1, None],
            y=[y0, y1, None],
            mode='lines',
            line=dict(width=2, color=edge_color),
            hoverinfo='none',
            showlegend=False
        )
        edge_traces.append(edge_trace)

    # 노드 추가
    node_x = []
    node_y = []
    node_text = []
    node_color = []

    for node in G.nodes():
        x, y = pos.get(node, (0, 0))
        node_x.append(x)
        node_y.append(y)
        node_text.append(node)

        # 노드 색상 (충돌 있으면 빨강, 없으면 녹색)
        has_conflict = any(
            (conflict.get('contract_a_id') or conflict.get('contract_a')) == node or
            (conflict.get('contract_b_id') or conflict.get('contract_b')) == node
            for conflict in conflicts
        )
        node_color.append(COLORS['conflict'] if has_conflict else COLORS['normal'])

    node_trace = go.Scatter(
        x=node_x,
        y=node_y,
        mode='markers+text',
        text=node_text,
        textposition='top center',
        hoverinfo='text',
        marker=dict(
            size=20,
            color=node_color,
            line=dict(width=2, color='white')
        ),
        showlegend=False
    )

    # 최종 그래프
    fig = go.Figure(data=edge_traces + [node_trace])

    fig.update_layout(
        title="계약 관계 그래프",
        hovermode='closest',
        margin=dict(b=20, l=5, r=5, t=40),
        annotations=[
            dict(
                text="충돌이 있는 계약서 간 연결",
                showarrow=False,
                xref="paper",
                yref="paper",
                x=0.5,
                y=-0.1
            )
        ],
        height=400,
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False)
    )

    return fig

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
    """그래프: 충돌 유형별 통계"""
    if not conflicts:
        fig = go.Figure()
        fig.add_annotation(text="충돌 없음")
        return fig

    type_counts = {}
    for conflict in conflicts:
        conflict_type = conflict.get('type', '미분류')
        type_counts[conflict_type] = type_counts.get(conflict_type, 0) + 1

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
    """위험도 산정 기준 및 결과"""
    risk_scores = {
        'error': 100,      # 치명적 오류
        'warning': 50,     # 경고 수준
        'info': 10         # 정보 수준
    }

    total_risk = 0
    details = []

    for conflict in conflicts:
        severity = conflict.get('severity', 'info')
        rule = conflict.get('rule', 0)
        conflict_type = conflict.get('type', '미분류')
        score = risk_scores.get(severity, 10)

        total_risk += score

        details.append({
            'rule': f"규칙 {rule}",
            'type': conflict_type,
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

def create_transaction_network_graph(contracts: Dict) -> go.Figure:
    """거래 당사자 간 거래 관계 네트워크 그래프"""
    if not contracts:
        fig = go.Figure()
        fig.add_annotation(text="데이터 없음", xref="paper", yref="paper",
                         x=0.5, y=0.5, showarrow=False)
        return fig

    G = nx.DiGraph()
    valid_parties = []

    # 노드 추가 (계약 당사자)
    for idx, (contract_id, contract_data) in enumerate(contracts.items()):
        party = contract_data.get('party_name')
        if not party or party == 'None':
            party = f"계약자_{idx+1}"

        valid_parties.append(party)
        G.add_node(party)

    # 엣지 추가 (거래 흐름: 금전)
    for i, (contract_id, contract_data) in enumerate(contracts.items()):
        if i < len(valid_parties):
            party = valid_parties[i]
            amount = contract_data.get('amount') or 0
            amount = int(amount) if amount else 0

            if amount > 0 and i + 1 < len(valid_parties):
                target = valid_parties[(i + 1) % len(valid_parties)]
                G.add_edge(party, target, weight=amount, label=f"₩{amount:,}")

    if not G.nodes():
        fig = go.Figure()
        fig.add_annotation(text="거래 관계 없음", xref="paper", yref="paper",
                         x=0.5, y=0.5, showarrow=False)
        return fig

    # 레이아웃
    pos = nx.spring_layout(G, k=2, iterations=50)

    # Plotly 그래프 생성
    edge_traces = []

    for edge in G.edges(data=True):
        if edge[0] in pos and edge[1] in pos:
            x0, y0 = pos[edge[0]]
            x1, y1 = pos[edge[1]]

            edge_trace = go.Scatter(
                x=[x0, x1, None],
                y=[y0, y1, None],
                mode='lines',
                line=dict(width=2, color=COLORS.get('normal', '#636EFA')),
                hoverinfo='text',
                hovertext=f"{edge[0]} → {edge[1]}<br>{edge[2].get('label', 'N/A')}",
                showlegend=False
            )
            edge_traces.append(edge_trace)

    # 노드 추가
    node_x = []
    node_y = []
    node_text = []

    for node in G.nodes():
        if node in pos:
            x, y = pos[node]
            node_x.append(x)
            node_y.append(y)
            node_text.append(node)

    node_trace = go.Scatter(
        x=node_x,
        y=node_y,
        mode='markers+text',
        text=node_text,
        textposition='top center',
        hoverinfo='text',
        marker=dict(size=20, color=COLORS.get('normal', '#636EFA'),
                   line=dict(width=2, color='white')),
        showlegend=False
    )

    fig = go.Figure(data=edge_traces + [node_trace])

    fig.update_layout(
        title="📊 계약 당사자 거래 관계 네트워크",
        hovermode='closest',
        margin=dict(b=20, l=5, r=5, t=40),
        height=400,
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False)
    )

    return fig

def create_cash_flow_chart(contracts: Dict) -> go.Figure:
    """금전 거래 흐름도 (Sankey)"""
    if not contracts:
        fig = go.Figure()
        fig.add_annotation(text="데이터 없음", xref="paper", yref="paper",
                         x=0.5, y=0.5, showarrow=False)
        return fig

    sources = []
    targets = []
    values = []
    colors_list = []
    all_nodes = set()

    for contract_id, contract_data in contracts.items():
        party = contract_data.get('party_name')
        if not party or party == 'None':
            party = f"계약자"

        amount = contract_data.get('amount') or 0
        amount = int(amount) if amount else 0
        role = contract_data.get('party_role', '')

        if amount > 0:
            all_nodes.add(party)
            if role in ['발주자', 'employer']:
                sources.append(party)
                targets.append('거래 대상')
                values.append(amount)
                colors_list.append('rgba(99, 110, 250, 0.4)')
            else:
                sources.append('거래 출처')
                targets.append(party)
                values.append(amount)
                colors_list.append('rgba(239, 85, 59, 0.4)')

    if not sources or not values:
        fig = go.Figure()
        fig.add_annotation(text="거래 데이터 없음", xref="paper", yref="paper",
                         x=0.5, y=0.5, showarrow=False)
        return fig

    # 노드 목록 구성
    unique_sources = list(set(sources))
    unique_targets = list(set(targets))
    all_labels = ['거래 출처'] + unique_sources + unique_targets + ['거래 대상']
    all_labels = list(dict.fromkeys(all_labels))  # 중복 제거

    # 소스/타겟 인덱스 맵핑
    source_indices = []
    target_indices = []

    for s, t in zip(sources, targets):
        s_idx = all_labels.index(s) if s in all_labels else 0
        t_idx = all_labels.index(t) if t in all_labels else len(all_labels) - 1
        source_indices.append(s_idx)
        target_indices.append(t_idx)

    fig = go.Figure(data=[go.Sankey(
        node=dict(pad=15, line=dict(color='black', width=0.5), label=all_labels),
        link=dict(source=source_indices,
                 target=target_indices,
                 value=[int(v) for v in values],
                 color=colors_list)
    )])

    fig.update_layout(
        title="💰 금전 거래 흐름도",
        font=dict(size=10),
        height=400
    )

    return fig

def create_rights_obligations_graph(contracts: Dict) -> go.Figure:
    """권리 및 의무 관계도"""
    if not contracts:
        fig = go.Figure()
        fig.add_annotation(text="데이터 없음", xref="paper", yref="paper",
                         x=0.5, y=0.5, showarrow=False)
        return fig

    G = nx.DiGraph()

    # 노드 추가 (계약당사자와 권리/의무)
    nodes_data = {}
    for idx, (cid, contract) in enumerate(contracts.items()):
        party = contract.get('party_name') or f"Party_{idx+1}"
        nodes_data[party] = {'type': 'party', 'contract': cid}

        # 권리 추가
        if contract.get('ip_ownership'):
            ip_node = f"{party}_IP_권리"
            G.add_node(ip_node, node_type='right', color=COLORS.get('normal', '#636EFA'))
            G.add_edge(party, ip_node, weight=1, label='IP권리')

        if contract.get('exclusivity_clause'):
            exc_node = f"{party}_독점권"
            G.add_node(exc_node, node_type='right', color=COLORS.get('normal', '#636EFA'))
            G.add_edge(party, exc_node, weight=1, label='독점')

        # 의무 추가
        conf_node = f"{party}_비밀유지"
        G.add_node(conf_node, node_type='obligation', color='#FFA15A')
        G.add_edge(party, conf_node, weight=1, label='의무')

        if contract.get('non_compete_clause'):
            nc_node = f"{party}_경업금지"
            G.add_node(nc_node, node_type='obligation', color='#FFA15A')
            G.add_edge(party, nc_node, weight=1, label='의무')

    # 모든 노드 추가
    for party in nodes_data:
        G.add_node(party, node_type='party', color=COLORS.get('conflict', '#EF553B'))

    if not G.nodes():
        fig = go.Figure()
        fig.add_annotation(text="권리/의무 데이터 없음", xref="paper", yref="paper",
                         x=0.5, y=0.5, showarrow=False)
        return fig

    # 레이아웃
    pos = nx.spring_layout(G, k=2, iterations=50)

    # 엣지
    edge_traces = []
    for edge in G.edges(data=True):
        if edge[0] in pos and edge[1] in pos:
            x0, y0 = pos[edge[0]]
            x1, y1 = pos[edge[1]]

            is_obligation = "의무" in str(edge[2].get('label', ''))
            color = '#FFA15A' if is_obligation else '#636EFA'

            edge_trace = go.Scatter(
                x=[x0, x1, None],
                y=[y0, y1, None],
                mode='lines',
                line=dict(width=2, color=color),
                hoverinfo='text',
                hovertext=f"{edge[0]} → {edge[1]}",
                showlegend=False
            )
            edge_traces.append(edge_trace)

    # 노드
    node_x = []
    node_y = []
    node_text = []
    node_color = []

    for node in G.nodes():
        if node in pos:
            x, y = pos[node]
            node_x.append(x)
            node_y.append(y)
            node_text.append(node.replace('_', ' '))

            if '의무' in node:
                node_color.append('#FFA15A')
            elif '권리' in node:
                node_color.append('#636EFA')
            else:
                node_color.append('#EF553B')

    node_trace = go.Scatter(
        x=node_x,
        y=node_y,
        mode='markers+text',
        text=node_text,
        textposition='top center',
        textfont=dict(size=8),
        hoverinfo='text',
        marker=dict(size=15, color=node_color, line=dict(width=2, color='white')),
        showlegend=False
    )

    fig = go.Figure(data=edge_traces + [node_trace])

    fig.update_layout(
        title="📋 권리 및 의무 관계도",
        hovermode='closest',
        margin=dict(b=20, l=5, r=5, t=40),
        height=400,
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False)
    )

    return fig

def create_conflict_relationship_graph(contracts: Dict, conflicts: List) -> go.Figure:
    """계약서 간 충돌 관계도"""
    if not contracts or not conflicts:
        fig = go.Figure()
        fig.add_annotation(text="충돌 데이터 없음", xref="paper", yref="paper",
                         x=0.5, y=0.5, showarrow=False)
        return fig

    G = nx.DiGraph()

    # 노드 추가
    for cid in contracts:
        fname = contracts[cid].get('file_name', cid)
        G.add_node(cid, label=fname[:20])

    # 충돌 엣지 추가
    for conflict in conflicts:
        a_id = conflict.get('contract_a_id')
        b_id = conflict.get('contract_b_id')
        severity = conflict.get('severity', 'info')

        if a_id in G.nodes() and b_id in G.nodes():
            G.add_edge(a_id, b_id, severity=severity,
                      label=conflict.get('conflict_type', 'Unknown'))

    if not G.edges():
        fig = go.Figure()
        fig.add_annotation(text="충돌 관계 없음", xref="paper", yref="paper",
                         x=0.5, y=0.5, showarrow=False)
        return fig

    pos = nx.spring_layout(G, k=2, iterations=50)

    # 엣지
    edge_traces = []
    severity_color = {'error': '#EF553B', 'warning': '#FFA15A', 'info': '#FED766'}

    for edge in G.edges(data=True):
        if edge[0] in pos and edge[1] in pos:
            x0, y0 = pos[edge[0]]
            x1, y1 = pos[edge[1]]

            severity = edge[2].get('severity', 'info')
            color = severity_color.get(severity, '#636EFA')

            edge_trace = go.Scatter(
                x=[x0, x1, None],
                y=[y0, y1, None],
                mode='lines',
                line=dict(width=3, color=color),
                hoverinfo='text',
                hovertext=f"{edge[2].get('label', 'Conflict')}<br>({severity})",
                showlegend=False
            )
            edge_traces.append(edge_trace)

    # 노드
    node_x = []
    node_y = []
    node_text = []

    for node in G.nodes():
        if node in pos:
            x, y = pos[node]
            node_x.append(x)
            node_y.append(y)
            node_text.append(contracts[node].get('file_name', node)[:15])

    node_trace = go.Scatter(
        x=node_x,
        y=node_y,
        mode='markers+text',
        text=node_text,
        textposition='top center',
        textfont=dict(size=9),
        hoverinfo='text',
        marker=dict(size=20, color='#636EFA', line=dict(width=2, color='white')),
        showlegend=False
    )

    fig = go.Figure(data=edge_traces + [node_trace])

    fig.update_layout(
        title="⚠️ 계약서 간 충돌 관계도",
        hovermode='closest',
        margin=dict(b=20, l=5, r=5, t=40),
        height=400,
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False)
    )

    return fig
