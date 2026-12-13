"""HTML 보고서 생성 모듈"""
import json
from datetime import datetime
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)

logger = logging.getLogger(__name__)


def generate_html_report(contracts: Dict, conflicts: List, analysis_results: Dict,
                        usage_stats: Optional[Dict] = None) -> str:
    """HTML 형식의 종합 분석 보고서 생성

    Args:
        contracts: 계약서 데이터
        conflicts: 탐지된 충돌
        analysis_results: 분석 결과
        usage_stats: AI 사용량 통계

    Returns:
        HTML 문자열
    """

    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ContractSync AI 분석 보고서</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}

        body {{
            font-family: 'Noto Sans KR', '-apple-system', 'BlinkMacSystemFont', sans-serif;
            line-height: 1.6;
            color: #333;
            background-color: #f5f5f5;
        }}

        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            padding: 40px;
            box-shadow: 0 0 20px rgba(0,0,0,0.1);
        }}

        header {{
            text-align: center;
            border-bottom: 3px solid #0066cc;
            padding-bottom: 30px;
            margin-bottom: 40px;
        }}

        header h1 {{
            font-size: 32px;
            color: #0066cc;
            margin-bottom: 10px;
        }}

        header .info {{
            color: #666;
            font-size: 14px;
        }}

        section {{
            margin-bottom: 40px;
            page-break-inside: avoid;
        }}

        section h2 {{
            font-size: 20px;
            color: #0066cc;
            border-left: 4px solid #0066cc;
            padding-left: 15px;
            margin-bottom: 20px;
            margin-top: 30px;
        }}

        .summary-box {{
            background: #f0f7ff;
            border-left: 4px solid #0066cc;
            padding: 20px;
            margin-bottom: 20px;
            border-radius: 4px;
        }}

        .conflict-item {{
            background: #fff3cd;
            border-left: 4px solid #ffc107;
            padding: 15px;
            margin-bottom: 15px;
            border-radius: 4px;
        }}

        .conflict-item.critical {{
            background: #f8d7da;
            border-left-color: #dc3545;
        }}

        .conflict-item.warning {{
            background: #fff3cd;
            border-left-color: #ffc107;
        }}

        .conflict-item.info {{
            background: #d1ecf1;
            border-left-color: #17a2b8;
        }}

        .metadata {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 20px;
            margin-bottom: 20px;
        }}

        .metadata-item {{
            background: #f9f9f9;
            padding: 15px;
            border-radius: 4px;
            border: 1px solid #e0e0e0;
        }}

        .metadata-item label {{
            font-weight: bold;
            color: #0066cc;
            display: block;
            margin-bottom: 5px;
        }}

        .metadata-item value {{
            color: #333;
            display: block;
        }}

        table {{
            width: 100%;
            border-collapse: collapse;
            margin-bottom: 20px;
        }}

        th {{
            background: #0066cc;
            color: white;
            padding: 12px;
            text-align: left;
            font-weight: bold;
        }}

        td {{
            padding: 12px;
            border-bottom: 1px solid #e0e0e0;
        }}

        tr:hover {{
            background: #f5f5f5;
        }}

        .highlight {{
            background: #fff9c4;
            padding: 2px 6px;
            border-radius: 3px;
        }}

        .recommendation {{
            background: #e8f5e9;
            border-left: 4px solid #4caf50;
            padding: 15px;
            margin: 15px 0;
            border-radius: 4px;
        }}

        .risk-high {{
            color: #dc3545;
            font-weight: bold;
        }}

        .risk-medium {{
            color: #ffc107;
            font-weight: bold;
        }}

        .risk-low {{
            color: #28a745;
            font-weight: bold;
        }}

        .footer {{
            text-align: center;
            padding-top: 30px;
            border-top: 1px solid #e0e0e0;
            color: #999;
            font-size: 12px;
        }}

        @media print {{
            body {{
                background: white;
            }}
            .container {{
                box-shadow: none;
                padding: 20px;
            }}
            section {{
                page-break-inside: avoid;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>📋 ContractSync AI 분석 보고서</h1>
            <div class="info">
                <p>생성일시: {datetime.now().strftime('%Y년 %m월 %d일 %H:%M:%S')}</p>
            </div>
        </header>

        <!-- 종합 요약 -->
        <section>
            <h2>1️⃣ 종합 요약</h2>
            <div class="summary-box">
                <p><strong>분석 대상:</strong> {len(contracts)}개 계약서</p>
                <p><strong>탐지된 충돌:</strong> {len(conflicts)}건</p>
                <p><strong>심각한 충돌:</strong> {len([c for c in conflicts if c.get('severity') == 'error'])}건</p>
                <p><strong>경고:</strong> {len([c for c in conflicts if c.get('severity') == 'warning'])}건</p>
            </div>
        </section>

        <!-- 계약서 정보 -->
        <section>
            <h2>2️⃣ 계약서 기본 정보</h2>
            <table>
                <thead>
                    <tr>
                        <th>계약서 ID</th>
                        <th>당사자</th>
                        <th>계약 목적</th>
                        <th>계약 기간</th>
                    </tr>
                </thead>
                <tbody>
"""

    # 계약서 정보 추가
    for contract_id, contract in contracts.items():
        html += f"""                    <tr>
                        <td>{contract_id}</td>
                        <td>{contract.get('party_name', 'N/A')}</td>
                        <td>{contract.get('contract_purpose', 'N/A')}</td>
                        <td>{contract.get('contract_period', 'N/A')}</td>
                    </tr>
"""

    html += """                </tbody>
            </table>
        </section>

        <!-- 충돌 분석 -->
        <section>
            <h2>3️⃣ 충돌 상세 분석</h2>
"""

    if conflicts:
        for idx, conflict in enumerate(conflicts, 1):
            severity = conflict.get('severity', 'info')
            conflict_class = {
                'error': 'critical',
                'warning': 'warning',
                'info': 'info'
            }.get(severity, 'info')

            html += f"""            <div class="conflict-item {conflict_class}">
                <h3>{idx}. {conflict.get('type', 'Unknown')}
                <span class="risk-{conflict_class}">({severity.upper()})</span></h3>
                <p><strong>설명:</strong> {conflict.get('description', 'N/A')}</p>
                <p><strong>영향 계약:</strong> {conflict.get('contract_a_id')} ↔ {conflict.get('contract_b_id')}</p>
                <p><strong>세부 정보:</strong> {json.dumps(conflict.get('detail', {}), ensure_ascii=False)}</p>
            </div>
"""
    else:
        html += '<p>탐지된 충돌이 없습니다.</p>'

    html += """        </section>

        <!-- AI 사용량 정보 (있으면 추가) -->
"""

    if usage_stats:
        html += f"""        <section>
            <h2>4️⃣ AI 분석 사용량</h2>
            <div class="metadata">
                <div class="metadata-item">
                    <label>총 호출 횟수</label>
                    <value>{usage_stats.get('total_calls', 0)}회</value>
                </div>
                <div class="metadata-item">
                    <label>입력 토큰</label>
                    <value>{usage_stats.get('total_input_tokens', 0):,}</value>
                </div>
                <div class="metadata-item">
                    <label>출력 토큰</label>
                    <value>{usage_stats.get('total_output_tokens', 0):,}</value>
                </div>
                <div class="metadata-item">
                    <label>누적 비용</label>
                    <value>${usage_stats.get('total_cost', 0.0):.4f}</value>
                </div>
            </div>
        </section>
"""

    html += """        <!-- 권장사항 -->
        <section>
            <h2>5️⃣ 권장사항</h2>
            <div class="recommendation">
                <p>🔹 <strong>즉시 조치:</strong> 심각도가 높은 충돌부터 해결해주세요.</p>
                <p>🔹 <strong>협의 필요:</strong> 모든 당사자와 함께 충돌 해결책을 검토해주세요.</p>
                <p>🔹 <strong>법률 검토:</strong> 복잡한 법적 쟁점은 전문가의 검토를 권장합니다.</p>
                <p>🔹 <strong>모니터링:</strong> 계약 수정 후 주기적으로 재검증해주세요.</p>
            </div>
        </section>

        <div class="footer">
            <p>이 보고서는 ContractSync AI에 의해 자동으로 생성되었습니다.</p>
            <p>법적 최종 판단은 법률 전문가의 검토 후 진행해주세요.</p>
            <p>&copy; 2026 ContractSync AI. All rights reserved.</p>
        </div>
    </div>
</body>
</html>
"""

    return html


def generate_json_report(contracts: Dict, conflicts: List, analysis_results: Dict,
                        usage_stats: Optional[Dict] = None) -> str:
    """JSON 형식의 보고서 생성"""

    report = {
        "timestamp": datetime.now().isoformat(),
        "summary": {
            "total_contracts": len(contracts),
            "total_conflicts": len(conflicts),
            "critical_conflicts": len([c for c in conflicts if c.get('severity') == 'error']),
            "warnings": len([c for c in conflicts if c.get('severity') == 'warning']),
            "info_level": len([c for c in conflicts if c.get('severity') == 'info'])
        },
        "contracts": {
            contract_id: {
                "party_name": contract.get('party_name'),
                "contract_purpose": contract.get('contract_purpose'),
                "contract_period": contract.get('contract_period'),
                "metadata": {k: v for k, v in contract.items()
                            if k not in ['raw_data', 'file_path']}
            }
            for contract_id, contract in contracts.items()
        },
        "conflicts": [
            {
                "conflict_id": c.get('conflict_id'),
                "type": c.get('type'),
                "severity": c.get('severity'),
                "description": c.get('description'),
                "contract_a_id": c.get('contract_a_id'),
                "contract_b_id": c.get('contract_b_id'),
                "detail": c.get('detail', {})
            }
            for c in conflicts
        ],
        "analysis_results": analysis_results,
        "ai_usage": usage_stats or {}
    }

    return json.dumps(report, indent=2, ensure_ascii=False)
