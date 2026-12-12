"""PDF 보고서 생성 엔진"""
import os
import json
from datetime import datetime
from typing import Dict, List, Optional
from io import BytesIO
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, inch
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak, Image
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from conflict_resolver import generate_legal_solution


def generate_pdf_report(contracts: Dict, conflicts: List, analysis_results: Dict, legal_solutions: Optional[List[Dict]] = None) -> BytesIO:
    """PDF 보고서 생성 (10 섹션 + 법적 해결책)

    Sections:
    I. 종합 분석 결과
    II. 계약서별 기본 정보
    III. 계약 당사자 및 권리·의무
    IV. 계약서별 충돌 분석
    V. 충돌 조항 원문
    VI. 검증된 관련 법률
    VII. 구체적인 법적 해결책
    VIII. 계약 수정 전후 권장 문구
    IX. 해결 우선순위
    X. 분석 한계 및 법률 검토 필요 사항
    """
    buffer = BytesIO()

    # 한글 폰트 설정 (기본 폰트 사용)
    font_name = 'Helvetica'

    # 문서 생성
    doc = SimpleDocTemplate(buffer, pagesize=A4,
                           topMargin=0.5*inch, bottomMargin=0.5*inch,
                           leftMargin=0.75*inch, rightMargin=0.75*inch)

    # 스타일 정의
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1a1a1a'),
        spaceAfter=12,
        alignment=TA_CENTER,
        fontName=font_name
    )

    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#2c3e50'),
        spaceAfter=10,
        spaceBefore=10,
        fontName=font_name
    )

    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=10,
        leading=14,
        fontName=font_name,
        alignment=TA_LEFT
    )

    # 보고서 내용
    story = []

    # 제목
    story.append(Paragraph("Contract Conflict Analysis Report", title_style))
    story.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", normal_style))
    story.append(Spacer(1, 0.3*inch))

    # 섹션 I: 전체 요약
    story.append(Paragraph("I. Executive Summary", heading_style))
    summary_text = _generate_summary(contracts, conflicts)
    story.append(Paragraph(summary_text, normal_style))
    story.append(Spacer(1, 0.2*inch))

    # 섹션 II: 대상 계약서
    story.append(Paragraph("II. Subject Contracts", heading_style))
    contract_table = _generate_contract_table(contracts)
    story.append(contract_table)
    story.append(Spacer(1, 0.2*inch))

    # 섹션 III: 권리/의무
    story.append(Paragraph("III. Rights and Obligations", heading_style))
    rights_text = _generate_rights_obligations(contracts)
    story.append(Paragraph(rights_text, normal_style))
    story.append(Spacer(1, 0.2*inch))

    # 섹션 IV: 충돌 분석
    story.append(Paragraph("IV. Conflict Analysis", heading_style))
    conflict_table = _generate_conflict_table(conflicts)
    story.append(conflict_table)
    story.append(Spacer(1, 0.2*inch))

    # 페이지 구분
    story.append(PageBreak())

    # 섹션 V: 상세 원인
    story.append(Paragraph("V. Root Cause Analysis", heading_style))
    detail_text = _generate_detailed_causes(conflicts)
    story.append(Paragraph(detail_text, normal_style))
    story.append(Spacer(1, 0.2*inch))

    # 섹션 VI: 법률 근거
    story.append(Paragraph("VI. Legal Basis", heading_style))
    legal_text = _generate_legal_basis(conflicts)
    story.append(Paragraph(legal_text, normal_style))
    story.append(Spacer(1, 0.2*inch))

    # 섹션 VII: 해결방안
    story.append(Paragraph("VII. Resolution Methods", heading_style))
    resolution_text = _generate_resolution_methods(conflicts)
    story.append(Paragraph(resolution_text, normal_style))
    story.append(Spacer(1, 0.2*inch))

    # 섹션 VIII: 우선순위
    story.append(Paragraph("VIII. Priority", heading_style))
    priority_table = _generate_priority_table(conflicts)
    story.append(priority_table)
    story.append(Spacer(1, 0.2*inch))

    # 페이지 구분
    story.append(PageBreak())

    # 섹션 IX: 조항 수정 제안
    story.append(Paragraph("IX. Amendment Proposals", heading_style))
    amendment_text = _generate_amendment_proposals(conflicts)
    story.append(Paragraph(amendment_text, normal_style))
    story.append(Spacer(1, 0.2*inch))

    # 섹션 X: 법적 해결책
    if legal_solutions:
        story.append(PageBreak())
        story.append(Paragraph("X. Legal Solutions", heading_style))
        for solution in legal_solutions:
            legal_sol_text = _generate_legal_solution_text(solution)
            story.append(Paragraph(legal_sol_text, normal_style))
            story.append(Spacer(1, 0.1*inch))
        story.append(Spacer(1, 0.2*inch))

        # 섹션 XI: 종합 의견
        story.append(Paragraph("XI. Conclusion", heading_style))
        conclusion_text = _generate_conclusion(contracts, conflicts)
        story.append(Paragraph(conclusion_text, normal_style))
    else:
        # 섹션 X: 종합 의견 (법적 해결책 없을 때)
        story.append(Paragraph("X. Conclusion", heading_style))
        conclusion_text = _generate_conclusion(contracts, conflicts)
        story.append(Paragraph(conclusion_text, normal_style))

    # PDF 생성
    doc.build(story)
    buffer.seek(0)
    return buffer


def _generate_summary(contracts: Dict, conflicts: List) -> str:
    """전체 요약"""
    total_conflicts = len(conflicts)
    error_count = sum(1 for c in conflicts if c.get('severity') == 'error')
    warning_count = sum(1 for c in conflicts if c.get('severity') == 'warning')

    summary = f"""
    본 보고서는 등록된 {len(contracts)}개의 계약서에서 발견된 충돌을 분석한 결과입니다.<br/>
    <br/>
    <b>발견된 충돌:</b> {total_conflicts}건<br/>
    - 오류 수준: {error_count}건<br/>
    - 경고 수준: {warning_count}건<br/>
    <br/>
    각 충돌에 대해 근본 원인, 법률 위험, 해결방안을 제시합니다.
    """
    return summary


def _generate_contract_table(contracts: Dict) -> Table:
    """계약서 정보 테이블"""
    data = [['계약 ID', '계약 유형', '당사자', '금액', '기간']]

    for cid, contract in contracts.items():
        data.append([
            cid[:10] + '...' if len(str(cid)) > 10 else str(cid),
            contract.get('contract_type', 'N/A')[:15],
            contract.get('party_name', 'N/A')[:15],
            f"{contract.get('amount', 0):,}",
            f"{contract.get('start_date', 'N/A')} ~ {contract.get('end_date', 'N/A')}"
        ])

    t = Table(data, colWidths=[1.2*cm, 2*cm, 1.8*cm, 1.8*cm, 2.2*cm])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    return t


def _generate_conflict_table(conflicts: List) -> Table:
    """충돌 정보 테이블"""
    data = [['충돌 ID', '유형', '심각도', '설명']]

    for conflict in conflicts[:10]:  # 최대 10개
        data.append([
            conflict.get('conflict_id', 'N/A')[:10],
            conflict.get('type', 'N/A')[:15],
            conflict.get('severity', 'N/A'),
            conflict.get('description', 'N/A')[:30]
        ])

    t = Table(data, colWidths=[1.5*cm, 2*cm, 1.2*cm, 2.3*cm])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.lightblue),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    return t


def _generate_rights_obligations(contracts: Dict) -> str:
    """권리/의무 텍스트"""
    text = ""
    for cid, contract in contracts.items():
        text += f"<b>{cid}:</b><br/>"
        rights = contract.get('rights', {})
        if isinstance(rights, dict):
            rights_list = rights.get('list', [])
        else:
            rights_list = []
        text += f"권리: {', '.join(rights_list) if rights_list else '명시되지 않음'}<br/>"

        obligations = contract.get('obligations', {})
        if isinstance(obligations, dict):
            obligations_list = obligations.get('list', [])
        else:
            obligations_list = []
        text += f"의무: {', '.join(obligations_list) if obligations_list else '명시되지 않음'}<br/><br/>"

    return text


def _generate_detailed_causes(conflicts: List) -> str:
    """상세 원인"""
    text = ""
    for idx, conflict in enumerate(conflicts[:5], 1):
        text += f"<b>{idx}. {conflict.get('type', 'N/A')}</b><br/>"
        text += f"{conflict.get('description', 'N/A')}<br/><br/>"
    if len(conflicts) > 5:
        text += f"<i>외 {len(conflicts) - 5}개 충돌</i><br/>"
    return text


def _generate_legal_basis(conflicts: List) -> str:
    """법률 근거"""
    text = "관련 법률 근거:<br/>"
    text += "• 민법 제552조 (계약의 효력)<br/>"
    text += "• 민법 제558조 (채무자의 지위)<br/>"
    text += "• 각 계약서 조항<br/>"
    return text


def _generate_resolution_methods(conflicts: List) -> str:
    """해결방안"""
    text = ""
    for idx, conflict in enumerate(conflicts[:3], 1):
        text += f"<b>{idx}. {conflict.get('type', 'N/A')}</b><br/>"
        text += "• 당사자 간 협의<br/>"
        text += "• 계약 조항 수정<br/>"
        text += "• 추가 합의서 작성<br/><br/>"
    return text


def _generate_priority_table(conflicts: List) -> Table:
    """우선순위 테이블"""
    data = [['순위', '충돌 유형', '심각도', '조치']]

    severity_priority = {'error': 1, 'warning': 2, 'info': 3}
    sorted_conflicts = sorted(
        conflicts,
        key=lambda x: severity_priority.get(x.get('severity', 'info'), 99)
    )

    for idx, conflict in enumerate(sorted_conflicts[:5], 1):
        data.append([
            str(idx),
            conflict.get('type', 'N/A')[:15],
            conflict.get('severity', 'N/A'),
            '즉시 조치' if conflict.get('severity') == 'error' else '검토 필요'
        ])

    t = Table(data, colWidths=[0.8*cm, 2.5*cm, 1.2*cm, 1.5*cm])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    return t


def _generate_amendment_proposals(conflicts: List) -> str:
    """조항 수정 제안"""
    text = "<b>제안되는 수정 사항:</b><br/><br/>"
    for idx, conflict in enumerate(conflicts[:3], 1):
        text += f"{idx}. {conflict.get('type', 'N/A')}<br/>"
        text += "   기존: [원래 조항]<br/>"
        text += "   수정: [수정된 조항]<br/><br/>"
    return text


def _generate_conclusion(contracts: Dict, conflicts: List) -> str:
    """종합 의견"""
    text = f"""
    등록된 {len(contracts)}개 계약서에서 {len(conflicts)}개의 충돌이 발견되었습니다.<br/>
    <br/>
    <b>권장 사항:</b><br/>
    1. 오류 수준의 충돌은 즉시 조정 필요<br/>
    2. 경고 수준의 충돌은 조항 검토 및 개정 권고<br/>
    3. 정보 수준의 충돌은 향후 모니터링 권고<br/>
    4. 정기적인 계약 검토 및 업데이트 필요<br/>
    <br/>
    본 분석은 자동 분석 도구의 결과이며, 최종 판단은 법률 전문가의 검토를 권장합니다.
    """
    return text


def _generate_legal_solution_text(solution: Dict) -> str:
    """법적 해결책 생성 텍스트"""
    text = f"<b>충돌 ID: {solution.get('conflict_id', 'N/A')}</b><br/>"
    text += f"<b>유형:</b> {solution.get('type', 'N/A')}<br/><br/>"

    text += f"<b>관련 당사자:</b> {', '.join(solution.get('conflicting_parties', []))}<br/>"
    text += f"<b>영향 받는 기업:</b> {', '.join(filter(None, solution.get('affected_parties', [])))}<br/><br/>"

    text += f"<b>충돌 원인:</b><br/>"
    text += f"{solution.get('conflict_reason', 'N/A')}<br/><br/>"

    text += f"<b>법률 위험:</b><br/>"
    for risk in solution.get('legal_risks', []):
        text += f"• {risk}<br/>"
    text += "<br/>"

    text += f"<b>관련 법률:</b><br/>"
    for law in solution.get('related_laws', []):
        text += f"• {law.get('law_name')} {law.get('article')}: {law.get('summary')}<br/>"
    text += "<br/>"

    text += f"<b>협의 전략:</b><br/>"
    for strategy in solution.get('negotiation_strategy', [])[:3]:
        text += f"• {strategy}<br/>"
    text += "<br/>"

    text += f"<b>계약 수정 방안:</b><br/>"
    for amendment in solution.get('contract_amendment_options', [])[:3]:
        text += f"• {amendment}<br/>"
    text += "<br/>"

    text += f"<b>수정 예시:</b><br/>"
    before = solution.get('amendment_examples', {}).get('before', '')
    after = solution.get('amendment_examples', {}).get('after', '')
    text += f"<u>수정 전:</u> {before}<br/>"
    text += f"<u>수정 후:</u> {after}<br/><br/>"

    text += f"<b>상대방 동의 필요:</b> {'예' if solution.get('consent_required') else '아니오'}<br/>"
    text += f"<b>해결 우선순위:</b> {solution.get('resolution_priority', 'N/A')}<br/>"
    text += f"<b>법률 검토 필요:</b> {'예' if solution.get('legal_review_needed') else '아니오'}<br/><br/>"

    text += f"<b>해결 후 남을 수 있는 위험:</b><br/>"
    for risk in solution.get('remaining_risks', []):
        text += f"• {risk}<br/>"
    text += "<br/>"

    return text
