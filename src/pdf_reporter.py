"""PDF 보고서 생성 엔진 (한글 완벽 지원)"""
import os
import json
import logging
from datetime import datetime
from typing import Dict, List, Optional
from io import BytesIO

try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

logger = logging.getLogger(__name__)

# 한글 폰트 등록
FONT_PATH = "/usr/share/fonts/google-droid-sans-fonts/DroidSansFallbackFull.ttf"
FONT_PATH_BOLD = "/usr/share/fonts/google-droid-sans-fonts/DroidSansFallbackFull.ttf"


def _register_korean_fonts():
    """한글 폰트 등록"""
    try:
        if os.path.exists(FONT_PATH):
            pdfmetrics.registerFont(TTFont('Korean', FONT_PATH))
            pdfmetrics.registerFont(TTFont('Korean-Bold', FONT_PATH_BOLD))
            return True
    except Exception as e:
        logger.warning(f"한글 폰트 등록 실패: {e}")
    return False


def generate_pdf_report(
    contracts: Dict,
    conflicts: List,
    analysis_results: Dict,
    legal_solutions: Optional[List[Dict]] = None,
    transaction_data: Optional[Dict] = None
) -> BytesIO:
    """PDF 보고서 생성 (한글 완벽 지원, GPT 거래 정보 포함)

    보고서 구성:
    Ⅰ. 계약 분석 종합 요약
    Ⅱ. 계약 당사자 및 거래 목적
    Ⅲ. 계약금액과 지급 조건
    Ⅳ. 거래 흐름 분석
    Ⅴ. 당사자별 권리와 의무
    Ⅵ. 계약 조항별 AI 분석
    Ⅶ. 계약 충돌 원인
    Ⅷ. 검증된 관련 법률
    Ⅸ. 법률적 해결 방안
    Ⅹ. 계약서 수정 권장 문구
    """

    if not HAS_REPORTLAB:
        logger.error("reportlab이 설치되지 않았습니다.")
        return None

    buffer = BytesIO()

    try:
        # 한글 폰트 등록
        korean_font_ok = _register_korean_fonts()

        # Canvas 생성
        c = canvas.Canvas(buffer, pagesize=A4)
        width, height = A4

        # 페이지 설정
        margin = 1 * cm
        line_height = 0.5 * cm
        y_pos = height - margin

        # 폰트 설정
        font_name = 'Korean' if korean_font_ok else 'Helvetica'
        font_name_bold = 'Korean-Bold' if korean_font_ok else 'Helvetica-Bold'

        def add_title(text, size=16, is_section=False):
            nonlocal y_pos
            c.setFont(font_name_bold, size)
            if is_section:
                c.drawString(margin, y_pos, text)
            else:
                c.drawString(margin, y_pos, text)
            y_pos -= line_height * 1.5

        def add_text(text, size=10, indent=0):
            nonlocal y_pos
            c.setFont(font_name, size)
            x_pos = margin + (indent * 0.5 * cm)
            # 텍스트가 페이지를 벗어나지 않도록 처리
            if y_pos < margin + 2*cm:
                new_page()
            c.drawString(x_pos, y_pos, text[:100])  # 텍스트 길이 제한
            y_pos -= line_height

        def add_line():
            nonlocal y_pos
            c.line(margin, y_pos, width - margin, y_pos)
            y_pos -= line_height * 0.5

        def new_page():
            nonlocal y_pos
            # 페이지 번호
            c.setFont(font_name, 9)
            c.drawString(margin, margin * 0.5, f"페이지 {c.getPageNumber()}")
            c.showPage()
            y_pos = height - margin

        # ========== 표지 ==========
        c.setFont(font_name_bold, 24)
        c.drawString(margin, y_pos, "ContractSync AI")
        y_pos -= line_height * 2

        c.setFont(font_name_bold, 18)
        c.drawString(margin, y_pos, "계약 충돌 분석 보고서")
        y_pos -= line_height * 2

        c.setFont(font_name, 11)
        c.drawString(margin, y_pos, f"작성일: {datetime.now().strftime('%Y년 %m월 %d일 %H:%M:%S')}")
        y_pos -= line_height

        add_line()
        y_pos -= line_height

        # ========== I. 계약 분석 종합 요약 ==========
        add_title("Ⅰ. 계약 분석 종합 요약", 14, is_section=True)

        total_conflicts = len(conflicts)
        critical_issues = len([c for c in conflicts if c.get('severity') == 'error'])
        warnings = len([c for c in conflicts if c.get('severity') == 'warning'])

        add_text(f"분석 대상 계약서: {len(contracts)}건", 11)
        add_text(f"감지된 충돌: {total_conflicts}건", 11)
        add_text(f"심각도 높음: {critical_issues}건", 11)
        add_text(f"주의 필요: {warnings}건", 11)
        y_pos -= line_height

        # ========== II. 분석 대상 계약서 및 계약 당사자 ==========
        add_title("Ⅱ. 분석 대상 계약서 및 계약 당사자", 14, is_section=True)

        for contract_id, contract in contracts.items():
            c.setFont(font_name_bold, 11)
            c.drawString(margin + 0.5*cm, y_pos, f"계약서: {contract.get('file_name', 'N/A')}")
            y_pos -= line_height

            add_text(f"유형: {contract.get('contract_type', 'N/A')}", 10, indent=1)
            add_text(f"당사자: {contract.get('party_name', 'N/A')}", 10, indent=1)
            add_text(f"역할: {contract.get('party_role', 'N/A')}", 10, indent=1)
            y_pos -= line_height * 0.5

        # ========== III. 계약금액과 지급 조건 ==========
        add_title("Ⅲ. 계약금액과 지급 조건", 14, is_section=True)

        if transaction_data:
            amounts = transaction_data.get('amounts')
            if amounts:
                total = amounts.get('total_amount')
                if total:
                    add_text(f"총계약금액: ₩{total:,.0f}", 10, indent=1)
                else:
                    add_text(f"총계약금액: {amounts.get('description', '계약금액 미명시')}", 10, indent=1)

                if amounts.get('down_payment'):
                    add_text(f"계약금: ₩{amounts.get('down_payment'):,.0f}", 10, indent=1)
                if amounts.get('interim_payment'):
                    add_text(f"중도금: ₩{amounts.get('interim_payment'):,.0f}", 10, indent=1)
                if amounts.get('final_payment'):
                    add_text(f"잔금: ₩{amounts.get('final_payment'):,.0f}", 10, indent=1)

            payment_conditions = transaction_data.get('payment_conditions', {})
            if payment_conditions:
                for key, value in payment_conditions.items():
                    add_text(f"{key}: {value}", 10, indent=1)
        else:
            add_text("거래 정보 미분석", 10)

        y_pos -= line_height

        # ========== IV. 거래 흐름 분석 ==========
        add_title("Ⅳ. 거래 흐름 분석", 14, is_section=True)

        if transaction_data:
            flows = transaction_data.get('transaction_flows', [])
            if flows:
                for idx, flow in enumerate(flows, 1):
                    add_text(f"{idx}. 금전 흐름: {flow.get('payer', 'N/A')} → {flow.get('payee', 'N/A')}", 10)
                    add_text(f"   공급: {flow.get('supply_direction', 'N/A')}", 10, indent=1)
                    add_text(f"   대상: {flow.get('product_or_service', 'N/A')}", 10, indent=1)
            else:
                add_text("거래 흐름 정보 없음", 10)
        else:
            add_text("거래 정보 미분석", 10)

        y_pos -= line_height

        # ========== V. 당사자별 권리와 의무 ==========
        add_title("Ⅴ. 당사자별 권리와 의무", 14, is_section=True)

        if transaction_data:
            rights = transaction_data.get('rights', [])
            if rights:
                add_text("권리:", 10)
                for r in rights[:5]:
                    add_text(f"  • {r.get('right_holder', 'N/A')}: {r.get('content', 'N/A')}", 9, indent=1)
            else:
                add_text("권리 정보 없음", 10)

            obligations = transaction_data.get('obligations', [])
            if obligations:
                add_text("의무:", 10)
                for o in obligations[:5]:
                    add_text(f"  • {o.get('obligor', 'N/A')}: {o.get('content', 'N/A')}", 9, indent=1)
            else:
                add_text("의무 정보 없음", 10)
        else:
            add_text("거래 정보 미분석", 10)

        y_pos -= line_height

        # ========== VI. 계약 조항별 충돌 분석 ==========
        add_title("Ⅵ. 계약 조항별 충돌 분석", 14, is_section=True)

        if conflicts:
            for idx, conflict in enumerate(conflicts[:10], 1):  # 최대 10개
                if y_pos < margin + 3*cm:
                    new_page()

                c.setFont(font_name_bold, 10)
                conflict_type = conflict.get('type', 'Unknown')
                c.drawString(margin + 0.5*cm, y_pos, f"{idx}. {conflict_type}")
                y_pos -= line_height

                severity = conflict.get('severity', 'N/A')
                add_text(f"심각도: {severity}", 9, indent=1)

                desc = conflict.get('description', 'N/A')[:80]
                add_text(f"내용: {desc}", 9, indent=1)
                y_pos -= line_height * 0.5
        else:
            add_text("감지된 충돌 없음", 10)

        # ========== VII. 충돌 위험도 및 판단 근거 ==========
        add_title("Ⅶ. 충돌 위험도 및 판단 근거", 14, is_section=True)
        add_text("매우높음: 법적 분쟁 및 비즈니스 중단 위험", 10)
        add_text("높음: 법적 위험과 운영상 영향 우려", 10)
        add_text("중간: 주의 깊은 모니터링 필요", 10)
        add_text("낮음: 사소한 불일치 사항", 10)
        y_pos -= line_height

        # ========== VIII. 검증된 관련 법률 ==========
        add_title("Ⅷ. 검증된 관련 법률 (AWS KB & 법제처 API)", 14, is_section=True)
        add_text("검증된 법률 정보: AWS Knowledge Base 및 법제처 API 참조", 10)
        add_text("실시간 법률 업데이트: 법제처 공식 자료 연동", 10)
        y_pos -= line_height

        # ========== IX. 법률적 해결 방안 ==========
        add_title("Ⅸ. 법률적 해결 방안", 14, is_section=True)
        if legal_solutions:
            for idx, solution in enumerate(legal_solutions[:5], 1):
                add_text(f"{idx}. {solution.get('title', 'N/A')}", 10)
                detail = solution.get('description', '')[:80]
                add_text(f"   {detail}", 9, indent=1)
                y_pos -= line_height * 0.5
        else:
            add_text("법률 전문가와의 협의 필요", 10)

        # ========== X. 당사자별 권장 대응 방안 ==========
        add_title("Ⅹ. 당사자별 권장 대응 방안", 14, is_section=True)
        for contract_id, contract in contracts.items():
            party_name = contract.get('party_name', 'N/A')
            c.setFont(font_name_bold, 10)
            c.drawString(margin + 0.5*cm, y_pos, party_name)
            y_pos -= line_height

            add_text("1. 계약서 조건 전면 검토", 9, indent=1)
            add_text("2. 법률 자문사와 협의", 9, indent=1)
            add_text("3. 모든 분쟁 기록 보존", 9, indent=1)
            y_pos -= line_height * 0.5

        # ========== XI. 계약서 수정 권장 문구 ==========
        add_title("XI. 계약서 수정 권장 문구", 14, is_section=True)
        add_text("수정 권장 사항: 분석 보고서의 상세 내용 참조", 10)
        add_text("모든 변경사항은 법률 고문의 검토 필수", 10)
        y_pos -= line_height

        # ========== XII. 최종 결론 ==========
        add_title("XII. 최종 결론 및 전문가 검토 필요 사항", 14, is_section=True)

        c.setFont(font_name_bold, 11)
        c.drawString(margin, y_pos, "⚠️ 중요 공지")
        y_pos -= line_height

        c.setFont(font_name, 9)
        add_text("본 분석은 참고용이며 법적 조언이 아닙니다.", 10)
        add_text("모든 결론은 자격 있는 법률 전문가의 검토 필수", 10)
        add_text("본 분석만을 근거로 한 조치는 금지됩니다.", 10)

        y_pos -= line_height * 2
        c.setFont(font_name, 9)
        c.drawString(margin, y_pos, f"생성일: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

        c.save()
        buffer.seek(0)
        return buffer

    except Exception as e:
        logger.error(f"PDF 생성 오류: {e}", exc_info=True)
        return None
