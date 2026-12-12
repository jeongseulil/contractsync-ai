"""계약 충돌 관계도 시각화

기업을 노드로, 계약을 엣지로 표현하고 충돌 관계를 색상으로 구분한다.
"""
from typing import Dict, List, Tuple
import plotly.graph_objects as go
import networkx as nx


class ContractConflictGraph:
    """계약 충돌 관계도 생성 엔진"""

    # 색상 정의
    COLORS = {
        'normal_contract': '#888888',      # 회색 (일반 계약)
        'high_conflict': '#EF553B',        # 빨간색 (높은 위험)
        'medium_conflict': '#FFA15A',      # 주황색 (중간 위험)
        'low_conflict': '#FFD700',         # 노란색 (낮은 위험)
        'company_node': '#4472C4',         # 파란색 (기업 노드)
        'supplier_node': '#70AD47',        # 녹색 (공급사)
        'customer_node': '#FFC000',        # 황색 (고객)
    }

    def __init__(self):
        self.G = nx.DiGraph()
        self.contracts = {}
        self.conflicts = {}
        self.companies = {}

    def build_graph(self, contracts: Dict, conflicts: List[Dict]) -> go.Figure:
        """
        계약과 충돌 정보로 그래프 생성

        Args:
            contracts: {contract_id: contract_data}
            conflicts: 충돌 목록

        Returns:
            Plotly Figure 객체
        """
        self.contracts = contracts
        self.conflicts = {c.get('conflict_id'): c for c in conflicts}

        if not contracts:
            return self._create_empty_figure("등록된 계약서가 없습니다")

        if len(contracts) == 1:
            return self._create_single_contract_figure(contracts)

        # 그래프 구성
        self._build_nodes()
        self._build_edges()

        # 레이아웃 계산
        pos = self._calculate_layout()

        # Plotly 그래프 생성
        fig = self._create_plotly_figure(pos)

        return fig

    def _build_nodes(self):
        """기업 노드 추가"""
        companies_set = set()

        for contract_id, contract in self.contracts.items():
            party = contract.get('party_name', 'Unknown')
            companies_set.add(party)

        for company in companies_set:
            contract_count = sum(
                1 for c in self.contracts.values()
                if c.get('party_name') == company
            )
            self.G.add_node(
                company,
                type='company',
                contract_count=contract_count
            )
            self.companies[company] = {
                'contracts': contract_count,
                'node_type': 'company'
            }

    def _build_edges(self):
        """
        계약 엣지 추가 (거래 대상 기반)

        각 기업 간의 거래를 화살표로 표현한다.
        """
        for contract_id, contract in self.contracts.items():
            party = contract.get('party_name', 'Unknown')
            target = contract.get('payment_direction', {}).get('recipient', party)

            # 엣지 속성
            edge_attrs = {
                'contract_id': contract_id,
                'contract_type': contract.get('contract_type', 'Unknown'),
                'amount': contract.get('amount', 0),
                'conflicts': self._get_contract_conflicts(contract_id),
                'type': 'normal'
            }

            self.G.add_edge(party, target if target != party else party, **edge_attrs)

    def _get_contract_conflicts(self, contract_id: str) -> List[Dict]:
        """계약서와 관련된 충돌 목록"""
        related = []
        for conflict_id, conflict in self.conflicts.items():
            # 충돌의 detail에서 contract 정보 추출
            detail = conflict.get('detail', {})
            # 간단한 매칭 (실제로는 더 정교한 로직 필요)
            related.append(conflict)

        return related

    def _calculate_layout(self) -> Dict[str, Tuple[float, float]]:
        """
        노드 레이아웃 계산

        공급사를 상단에, 고객을 하단에 배치한다.
        """
        if len(self.G.nodes) == 0:
            return {}

        if len(self.G.nodes) == 1:
            # 단일 노드
            company = list(self.G.nodes)[0]
            return {company: (0, 0)}

        if len(self.G.nodes) == 2:
            # 2개 노드: 왼쪽과 오른쪽
            nodes = list(self.G.nodes)
            return {
                nodes[0]: (-1, 0),
                nodes[1]: (1, 0)
            }

        # 3개 이상 노드: 계층적 레이아웃
        # In-degree, Out-degree 기반 레이아웃
        pos = {}
        suppliers = []  # In-degree가 0 (공급사)
        customers = []  # Out-degree가 0 (고객)
        intermediates = []  # 중간

        for node in self.G.nodes:
            in_degree = self.G.in_degree(node)
            out_degree = self.G.out_degree(node)

            if in_degree == 0 and out_degree > 0:
                suppliers.append(node)
            elif out_degree == 0 and in_degree > 0:
                customers.append(node)
            else:
                intermediates.append(node)

        # 배치
        y_top = 1
        x_offset = -1 * (len(suppliers) - 1) / 2

        for i, node in enumerate(suppliers):
            pos[node] = (x_offset + i, y_top)

        x_offset = -1 * (len(customers) - 1) / 2
        for i, node in enumerate(customers):
            pos[node] = (x_offset + i, -1)

        x_offset = -1 * (len(intermediates) - 1) / 2
        for i, node in enumerate(intermediates):
            pos[node] = (x_offset + i, 0)

        return pos

    def _create_plotly_figure(self, pos: Dict) -> go.Figure:
        """Plotly 그래프 생성"""
        fig = go.Figure()

        # 엣지 그리기
        edge_x = []
        edge_y = []
        edge_colors = []
        edge_width = []
        edge_dash = []

        for start, end, attrs in self.G.edges(data=True):
            x0, y0 = pos.get(start, (0, 0))
            x1, y1 = pos.get(end, (0, 0))

            edge_x.extend([x0, x1, None])
            edge_y.extend([y0, y1, None])

            # 충돌 여부에 따른 색상 결정
            conflicts = attrs.get('conflicts', [])
            if conflicts:
                # 최고 심각도 충돌 선택
                max_severity = max(
                    (c.get('severity') for c in conflicts),
                    default='info'
                )
                if max_severity == 'error':
                    color = self.COLORS['high_conflict']
                    dash = 'dash'
                    width = 3
                elif max_severity == 'warning':
                    color = self.COLORS['medium_conflict']
                    dash = 'dash'
                    width = 2
                else:
                    color = self.COLORS['low_conflict']
                    dash = 'dot'
                    width = 2
            else:
                color = self.COLORS['normal_contract']
                dash = 'solid'
                width = 1

            edge_colors.append(color)
            edge_width.append(width)
            edge_dash.append(dash)

        # 엣지 추가 (여러 개 선형으로 추가)
        for i in range(len(set(edge_colors))):
            mask = [j // 3 for j in range(len(edge_x))]
            filtered_x = [edge_x[j] for j in range(len(edge_x)) if mask[j] == i]
            filtered_y = [edge_y[j] for j in range(len(edge_y)) if mask[j] == i]
            filtered_color = edge_colors[i * 3 // 3] if i * 3 // 3 < len(edge_colors) else self.COLORS['normal_contract']

            fig.add_trace(go.Scatter(
                x=filtered_x, y=filtered_y,
                mode='lines',
                line=dict(width=1, color=filtered_color, dash='solid'),
                hoverinfo='none',
                showlegend=False
            ))

        # 노드 그리기
        node_x = []
        node_y = []
        node_text = []
        node_colors = []
        node_sizes = []

        for node in self.G.nodes:
            x, y = pos.get(node, (0, 0))
            node_x.append(x)
            node_y.append(y)

            info = self.companies.get(node, {})
            contract_count = info.get('contract_count', 0)
            node_text.append(
                f"<b>{node}</b><br>계약: {contract_count}건"
            )
            node_colors.append(self.COLORS['company_node'])
            node_sizes.append(max(30, 20 + contract_count * 5))

        fig.add_trace(go.Scatter(
            x=node_x, y=node_y,
            mode='markers+text',
            marker=dict(
                size=node_sizes,
                color=node_colors,
                line=dict(width=2, color='white')
            ),
            text=[n for n in self.G.nodes],
            textposition='middle center',
            textfont=dict(size=12, color='white', family='Arial Black'),
            hovertext=node_text,
            hoverinfo='text',
            showlegend=False
        ))

        # 레이아웃 설정
        fig.update_layout(
            title="계약 충돌 관계도",
            showlegend=False,
            hovermode='closest',
            margin=dict(b=20, l=5, r=5, t=40),
            annotations=[],
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            plot_bgcolor='#f8f9fa',
            paper_bgcolor='white',
            height=500,
            xaxis_range=[-2, 2],
            yaxis_range=[-1.5, 1.5]
        )

        return fig

    def _create_single_contract_figure(self, contracts: Dict) -> go.Figure:
        """단일 계약서에 대한 그래프"""
        contract = list(contracts.values())[0]
        party = contract.get('party_name', 'Unknown')

        fig = go.Figure()

        # 단일 노드
        fig.add_trace(go.Scatter(
            x=[0], y=[0],
            mode='markers+text',
            marker=dict(size=50, color=self.COLORS['company_node']),
            text=[party],
            textposition='middle center',
            textfont=dict(size=14, color='white', family='Arial Black'),
            showlegend=False,
            hovertext=f"<b>{party}</b><br>계약: 1건",
            hoverinfo='text'
        ))

        fig.update_layout(
            title="단일 계약서 (관계 미발생)",
            showlegend=False,
            hovermode='closest',
            margin=dict(b=20, l=5, r=5, t=40),
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            plot_bgcolor='#f8f9fa',
            paper_bgcolor='white',
            height=300,
            xaxis_range=[-1, 1],
            yaxis_range=[-1, 1]
        )

        return fig

    def _create_empty_figure(self, message: str) -> go.Figure:
        """빈 그래프"""
        fig = go.Figure()
        fig.add_annotation(text=message, showarrow=False)
        fig.update_layout(
            title="관계도",
            height=300,
            xaxis_visible=False,
            yaxis_visible=False
        )
        return fig
