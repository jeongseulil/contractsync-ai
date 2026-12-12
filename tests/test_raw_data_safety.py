"""raw_data 안전성 처리 테스트"""
import pytest
import json
from src.algorithms import (
    safe_get_raw_data,
    safe_get_content,
    ContractTransactionAnalyzer,
    ConflictDetector,
    extract_contract_clauses,
    calculate_risk_score,
    suggest_contract_improvements,
    identify_affected_contracts,
)


class TestSafeRawDataHandling:
    """raw_data 타입 안전성 테스트"""

    def test_raw_data_as_dict(self):
        """raw_data가 dict인 경우"""
        contract = {
            'raw_data': {
                'content': 'test content',
                'ip_ownership': 'owner1'
            }
        }
        result = safe_get_raw_data(contract)
        assert isinstance(result, dict)
        assert result['content'] == 'test content'

    def test_raw_data_as_json_string(self):
        """raw_data가 JSON 문자열인 경우"""
        raw_dict = {'content': 'json content', 'ip_ownership': 'owner2'}
        contract = {
            'raw_data': json.dumps(raw_dict)
        }
        result = safe_get_raw_data(contract)
        assert isinstance(result, dict)
        assert result['content'] == 'json content'

    def test_raw_data_as_plain_string(self):
        """raw_data가 일반 문자열인 경우"""
        contract = {
            'raw_data': 'plain text content'
        }
        result = safe_get_raw_data(contract)
        assert isinstance(result, dict)
        assert result['content'] == 'plain text content'

    def test_raw_data_as_none(self):
        """raw_data가 None인 경우"""
        contract = {
            'raw_data': None
        }
        result = safe_get_raw_data(contract)
        assert isinstance(result, dict)
        assert len(result) == 0

    def test_raw_data_missing(self):
        """raw_data 필드가 없는 경우"""
        contract = {}
        result = safe_get_raw_data(contract)
        assert isinstance(result, dict)
        assert len(result) == 0

    def test_raw_data_empty_string(self):
        """raw_data가 빈 문자열인 경우"""
        contract = {
            'raw_data': ''
        }
        result = safe_get_raw_data(contract)
        assert isinstance(result, dict)
        assert len(result) == 0


class TestSafeContentExtraction:
    """content 안전 추출 테스트"""

    def test_content_from_dict(self):
        """dict에서 content 추출"""
        contract = {
            'raw_data': {
                'content': 'dict content'
            }
        }
        result = safe_get_content(contract)
        assert isinstance(result, str)
        assert result == 'dict content'

    def test_content_from_json_string(self):
        """JSON 문자열에서 content 추출"""
        contract = {
            'raw_data': json.dumps({'content': 'json content'})
        }
        result = safe_get_content(contract)
        assert isinstance(result, str)
        assert result == 'json content'

    def test_content_from_plain_string(self):
        """일반 문자열에서 content 추출"""
        contract = {
            'raw_data': 'plain string'
        }
        result = safe_get_content(contract)
        assert isinstance(result, str)
        assert result == 'plain string'

    def test_content_missing(self):
        """content가 없는 경우"""
        contract = {
            'raw_data': json.dumps({'other': 'value'})
        }
        result = safe_get_content(contract)
        assert isinstance(result, str)
        assert result == ''


class TestTransactionAnalyzerWithVariousRawData:
    """다양한 raw_data 형식에서의 거래 관계 분석 테스트"""

    def test_analyze_with_json_string_raw_data(self):
        """JSON 문자열 raw_data로 분석"""
        contract = {
            'contract_id': 'test1',
            'party_name': 'Company A',
            'party_role': 'Buyer',
            'contract_type': '소프트웨어 개발',
            'amount': 1000000,
            'start_date': '2024-01-01',
            'end_date': '2024-06-30',
            'raw_data': json.dumps({
                'content': '소프트웨어 개발 계약 내용',
                'ip_ownership': '발주사'
            })
        }
        analyzer = ContractTransactionAnalyzer()
        result = analyzer.analyze_transaction(contract)

        assert result['transaction_target']['purpose'] == '소프트웨어 개발'
        assert result['amount']['value'] == 1000000

    def test_analyze_with_dict_raw_data(self):
        """dict raw_data로 분석"""
        contract = {
            'contract_id': 'test2',
            'party_name': 'Company B',
            'party_role': 'Seller',
            'contract_type': '용역',
            'amount': 500000,
            'start_date': '2024-02-01',
            'end_date': '2024-05-31',
            'raw_data': {
                'content': '용역 계약 조건...',
                'ip_ownership': '수행사'
            }
        }
        analyzer = ContractTransactionAnalyzer()
        result = analyzer.analyze_transaction(contract)

        assert result['transaction_target']['purpose'] == '용역'
        assert result['amount']['value'] == 500000

    def test_analyze_with_missing_raw_data(self):
        """raw_data 없이 분석"""
        contract = {
            'contract_id': 'test3',
            'party_name': 'Company C',
            'party_role': 'Contractor',
            'contract_type': '컨설팅',
            'amount': 2000000,
            'start_date': '2024-03-01',
            'end_date': '2024-04-30',
        }
        analyzer = ContractTransactionAnalyzer()
        result = analyzer.analyze_transaction(contract)

        # 오류 없이 실행되어야 함
        assert result['contract_id'] == 'test3'


class TestConflictDetectorWithVariousRawData:
    """다양한 raw_data 형식에서의 충돌 탐지 테스트"""

    def test_detect_conflicts_with_mixed_raw_data(self):
        """혼합된 raw_data 형식으로 충돌 탐지"""
        contract_a = {
            'contract_id': 'a1',
            'party_name': 'Company A',
            'start_date': '2024-01-01',
            'end_date': '2024-06-30',
            'raw_data': json.dumps({  # JSON 문자열
                'content': 'Contract A content',
                'exclusivity_clause': True
            })
        }

        contract_b = {
            'contract_id': 'b1',
            'party_name': 'Company B',
            'start_date': '2024-04-01',
            'end_date': '2024-08-30',
            'raw_data': {  # dict
                'content': 'Contract B content',
                'exclusivity_clause': False
            }
        }

        detector = ConflictDetector()
        conflicts = detector.detect_all_conflicts(contract_a, contract_b)

        # 오류 없이 실행되어야 함
        assert isinstance(conflicts, list)
        # 계약기간 중복 충돌이 감지되어야 함
        assert any(c['type'] == 'period_overlap_info' for c in conflicts)


class TestExtractContractClausesWithRawData:
    """다양한 raw_data 형식에서의 조항 추출 테스트"""

    def test_extract_with_json_string_raw_data(self):
        """JSON 문자열 raw_data에서 조항 추출"""
        contract = {
            'party_name': 'Company A',
            'party_role': 'Buyer',
            'contract_type': '개발',
            'amount': 1000000,
            'start_date': '2024-01-01',
            'end_date': '2024-06-30',
            'exclusivity_clause': True,
            'non_compete_clause': False,
            'security_required': True,
            'vacation_days': 15,
            'raw_data': json.dumps({
                'ip_ownership': 'buyer',
                'confidentiality': True,
                'content': '계약 내용'
            })
        }

        clauses = extract_contract_clauses(contract)
        assert clauses['기본_정보']['금액'] == '₩1,000,000'
        assert clauses['권리']['IP소유권'] == 'buyer'
        assert clauses['의무']['비밀유지'] == '의무'


class TestRiskScoreWithRawData:
    """다양한 raw_data 형식에서의 위험도 계산 테스트"""

    def test_risk_score_with_json_string_raw_data(self):
        """JSON 문자열 raw_data로 위험도 계산"""
        contract = {
            'amount': 100000000,
            'start_date': '2024-01-01',
            'end_date': '2024-12-31',
            'exclusivity_clause': True,
            'raw_data': json.dumps({
                'ip_ownership': None,
                'content': 'High risk contract'
            })
        }

        risk = calculate_risk_score(contract, 2)
        assert risk['score'] > 0
        assert risk['level'] in ['🔴 높음', '🟠 중간', '🟡 낮음']
        assert 'IP 권리 미명시' in risk['factors']


class TestIdentifyAffectedContractsWithRawData:
    """법률 개정 시 영향받는 계약서 식별 테스트"""

    def test_identify_affected_with_mixed_raw_data(self):
        """혼합된 raw_data 형식으로 영향받는 계약서 식별"""
        contracts = [
            {
                'contract_id': 'c1',
                'raw_data': json.dumps({
                    'content': '민법에 따른 계약 조건',
                    'ip_ownership': 'owner1'
                })
            },
            {
                'contract_id': 'c2',
                'raw_data': {
                    'content': '근로기준법에 따른 고용계약',
                    'ip_ownership': 'owner2'
                }
            },
            {
                'contract_id': 'c3',
                'raw_data': '저작권법 관련 계약'
            }
        ]

        law_revision = {
            'law_id': 'law1',
            'law_name': '민법'
        }

        affected = identify_affected_contracts(law_revision, contracts)
        # c1이 반드시 포함되어야 함
        assert 'c1' in affected


class TestIntegrationWithAllFormats:
    """모든 형식을 사용한 통합 테스트"""

    def test_full_workflow_with_various_raw_data_formats(self):
        """다양한 raw_data 형식으로 전체 워크플로우 테스트"""
        # 계약서 1: JSON 문자열 raw_data
        contract1 = {
            'contract_id': 'int1',
            'party_name': 'Company A',
            'party_role': 'Buyer',
            'contract_type': '개발',
            'amount': 100000000,
            'start_date': '2024-01-01',
            'end_date': '2024-06-30',
            'working_hours_per_week': 40,
            'vacation_days': 15,
            'security_required': True,
            'ip_ownership': '발주사',
            'raw_data': json.dumps({
                'content': '소프트웨어 개발 계약',
                'ip_ownership': '발주사',
                'confidentiality': True
            })
        }

        # 계약서 2: dict raw_data
        contract2 = {
            'contract_id': 'int2',
            'party_name': 'Company B',
            'party_role': 'Seller',
            'contract_type': '용역',
            'amount': 50000000,
            'start_date': '2024-04-01',
            'end_date': '2024-08-30',
            'working_hours_per_week': 40,
            'vacation_days': 10,
            'security_required': True,
            'ip_ownership': '수행사',
            'raw_data': {
                'content': '기술용역 계약',
                'ip_ownership': '수행사',
                'confidentiality': True
            }
        }

        # 거래 관계 분석
        analyzer = ContractTransactionAnalyzer()
        analysis1 = analyzer.analyze_transaction(contract1)
        analysis2 = analyzer.analyze_transaction(contract2)

        assert analysis1['contract_id'] == 'int1'
        assert analysis2['contract_id'] == 'int2'

        # 충돌 탐지
        detector = ConflictDetector()
        conflicts = detector.detect_all_conflicts(contract1, contract2)
        assert len(conflicts) > 0

        # 조항 추출
        clauses1 = extract_contract_clauses(contract1)
        assert clauses1['기본_정보']['계약자'] == 'Company A'

        # 위험도 계산
        risk1 = calculate_risk_score(contract1, len(conflicts))
        assert risk1['score'] >= 0

        # 개선 제안
        suggestions1 = suggest_contract_improvements(contract1, conflicts)
        assert len(suggestions1) > 0

        print("✅ 모든 통합 테스트 통과")


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
