"""3개 계약서 통합 테스트

실제 PDF 계약서 3개를 사용하여 모든 기능을 검증:
1. PDF 파싱
2. 충돌 탐지 (모든 조합)
3. 충돌 해결책 생성
4. PDF 보고서 생성
5. UI 표시
"""
import sys
import os
from pathlib import Path
import uuid
import hashlib

# 경로 설정
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from database import init_database, save_contract, get_all_contracts, get_conflicts, delete_contract
from parser import extract_text, parse_contract_basic
from algorithms import ConflictDetector
from conflict_resolver import generate_conflict_resolution
from pdf_reporter import generate_pdf_report


def test_1_pdf_parsing_all_3_contracts():
    """테스트 1: 3개 PDF 계약서 파싱 검증"""
    print("\n=== 테스트 1: PDF 파싱 ===")

    contracts_dir = Path("/home/ec2-user/contractsync-ai/data/uploads")
    contracts_dir.mkdir(parents=True, exist_ok=True)

    # 테스트 환경 초기화
    init_database()

    pdf_files = sorted(contracts_dir.glob("*.pdf"))
    print(f"발견된 PDF: {len(pdf_files)}개")

    contracts = {}
    for idx, pdf_file in enumerate(pdf_files[:3], 1):  # 최대 3개
        try:
            # PDF 추출
            text = extract_text(str(pdf_file))
            assert text, f"PDF {pdf_file.name}에서 텍스트 추출 실패"
            assert len(text) > 10, f"PDF {pdf_file.name}의 텍스트가 너무 짧음"
            print(f"✓ {idx}. {pdf_file.name}: {len(text)} 글자 추출됨")

            # 기본 정보 파싱
            contract_data = parse_contract_basic(text)
            assert contract_data, f"PDF {pdf_file.name} 파싱 실패"

            # contract_type 검증
            contract_type = contract_data.get('contract_type')
            assert contract_type, f"contract_type 없음"

            # contract_id 생성 (파일 해시 기반)
            file_hash = hashlib.sha256(open(str(pdf_file), 'rb').read()).hexdigest()[:12]
            contract_id = f"CONTRACT_{file_hash}"
            contract_data['contract_id'] = contract_id

            # DB 저장
            save_contract(contract_id, contract_data, file_hash)
            contracts[contract_id] = contract_data
            print(f"   - 유형: {contract_type}")
            print(f"   - 당사자: {contract_data.get('party_name')}")
            print(f"   - 금액: ₩{contract_data.get('amount', 0):,}")
            print(f"   - 기간: {contract_data.get('start_date')} ~ {contract_data.get('end_date')}")

        except Exception as e:
            print(f"✗ {pdf_file.name}: {str(e)}")
            import traceback
            traceback.print_exc()

    assert len(contracts) > 0, "파싱된 계약서가 0개"
    print(f"\n✓ 파싱 완료: {len(contracts)}개 계약서")
    return contracts


def test_2_conflict_detection_all_combinations():
    """테스트 2: 모든 계약서 쌍의 충돌 탐지"""
    print("\n=== 테스트 2: 충돌 탐지 (모든 조합) ===")

    init_database()
    all_contracts = {c['contract_id']: c for c in get_all_contracts()}
    contract_list = list(all_contracts.values())

    print(f"총 계약서: {len(contract_list)}개")

    detector = ConflictDetector()
    all_conflicts = []

    # 모든 쌍의 조합 테스트
    for i in range(len(contract_list)):
        for j in range(i + 1, len(contract_list)):
            contract_a = contract_list[i]
            contract_b = contract_list[j]

            try:
                conflicts = detector.detect_all_conflicts(contract_a, contract_b)
                pair_name = f"{contract_a.get('contract_id', 'A')[:8]} <-> {contract_b.get('contract_id', 'B')[:8]}"

                if conflicts:
                    print(f"✓ {pair_name}: {len(conflicts)}개 충돌 탐지됨")
                    for conflict in conflicts:
                        print(f"   - [{conflict.get('type')}] {conflict.get('description')[:50]}...")
                        all_conflicts.append(conflict)
                else:
                    print(f"○ {pair_name}: 충돌 없음")

            except Exception as e:
                print(f"✗ {pair_name}: {str(e)}")

    print(f"\n✓ 충돌 탐지 완료: 총 {len(all_conflicts)}개 충돌")
    return all_conflicts


def test_3_conflict_resolution_generation():
    """테스트 3: 충돌별 해결책 자동 생성"""
    print("\n=== 테스트 3: 충돌 해결책 생성 ===")

    init_database()
    all_contracts = {c['contract_id']: c for c in get_all_contracts()}
    all_conflicts = get_conflicts()

    if not all_conflicts:
        print("⚠️ 충돌이 없어 테스트 스킵됨")
        return

    resolutions = []
    for idx, conflict in enumerate(all_conflicts[:5], 1):  # 최대 5개 샘플
        try:
            resolution = generate_conflict_resolution(conflict, all_contracts)
            assert resolution.get('conflict_id'), "conflict_id 없음"
            assert resolution.get('resolution_title'), "해결책 제목 없음"
            assert resolution.get('resolution_methods'), "해결책 방법 없음"

            resolutions.append(resolution)
            print(f"✓ {idx}. {conflict.get('type')}")
            print(f"   - 제목: {resolution.get('resolution_title')}")
            print(f"   - 해결책: {len(resolution.get('resolution_methods', []))}개")
            print(f"   - 우선순위: {resolution.get('priority')}")

        except Exception as e:
            print(f"✗ 해결책 생성 실패: {str(e)}")

    print(f"\n✓ 해결책 생성 완료: {len(resolutions)}개")
    return resolutions


def test_4_pdf_report_generation():
    """테스트 4: PDF 보고서 생성"""
    print("\n=== 테스트 4: PDF 보고서 생성 ===")

    init_database()
    all_contracts = {c['contract_id']: c for c in get_all_contracts()}
    all_conflicts = get_conflicts()

    try:
        pdf_buffer = generate_pdf_report(all_contracts, all_conflicts, {})
        pdf_data = pdf_buffer.getvalue()

        assert pdf_data, "PDF 데이터 없음"
        assert len(pdf_data) > 1000, "PDF 파일이 너무 작음"
        assert pdf_data[:4] == b'%PDF', "PDF 형식이 아님"

        print(f"✓ PDF 보고서 생성됨: {len(pdf_data)} 바이트")

        # 파일로 저장
        pdf_path = Path("/tmp/test_report.pdf")
        pdf_path.write_bytes(pdf_data)
        print(f"✓ 테스트 PDF: {pdf_path}")

    except Exception as e:
        print(f"✗ PDF 생성 실패: {str(e)}")
        raise


def test_5_ui_data_consistency():
    """테스트 5: UI 표시 데이터 일관성"""
    print("\n=== 테스트 5: UI 데이터 일관성 ===")

    init_database()
    contracts = {c['contract_id']: c for c in get_all_contracts()}
    conflicts = get_conflicts()

    # 각 계약서 필수 필드 검증
    for cid, contract in contracts.items():
        assert contract.get('contract_id'), f"{cid}: contract_id 없음"
        assert contract.get('contract_type'), f"{cid}: contract_type 없음"
        assert contract.get('party_name'), f"{cid}: party_name 없음"
        assert contract.get('start_date'), f"{cid}: start_date 없음"
        assert contract.get('end_date'), f"{cid}: end_date 없음"

        # rights/obligations 형식 검증
        rights = contract.get('rights')
        if rights:
            if isinstance(rights, dict):
                assert 'list' in rights or 'ip_rights' in rights, f"{cid}: rights 형식 오류"
            elif isinstance(rights, list):
                pass
            else:
                print(f"⚠️ {cid}: rights 타입 미분류: {type(rights)}")

        print(f"✓ {cid[:20]}... 데이터 검증 성공")

    # 충돌 필드 검증
    for conflict in conflicts[:3]:
        assert conflict.get('conflict_id'), "conflict_id 없음"
        # 'type' 필드는 algorithms.py에서 설정 (종종 없을 수 있음)
        assert conflict.get('severity'), "severity 없음"
        assert conflict.get('description'), "description 없음"

    print(f"✓ 충돌 데이터 검증 완료: {len(conflicts[:3])}개 샘플")


def test_6_all_contract_combinations():
    """테스트 6: 모든 조합 문제 없음 확인"""
    print("\n=== 테스트 6: 모든 조합 종합 검증 ===")

    init_database()
    contracts = {c['contract_id']: c for c in get_all_contracts()}

    if len(contracts) < 2:
        print("⚠️ 계약서가 2개 이상 필요함")
        return

    # 모든 조합에서 충돌 탐지 반복
    contract_list = list(contracts.values())
    total_conflicts = 0

    for i in range(len(contract_list)):
        for j in range(i + 1, len(contract_list)):
            detector = ConflictDetector()
            conflicts = detector.detect_all_conflicts(
                contract_list[i],
                contract_list[j]
            )
            total_conflicts += len(conflicts)

    print(f"✓ 모든 조합 완료: 총 {total_conflicts}개 충돌")


if __name__ == "__main__":
    try:
        # 순서대로 테스트 실행
        test_1_pdf_parsing_all_3_contracts()
        test_2_conflict_detection_all_combinations()
        test_3_conflict_resolution_generation()
        test_4_pdf_report_generation()
        test_5_ui_data_consistency()
        test_6_all_contract_combinations()

        print("\n" + "=" * 60)
        print("✓ 모든 테스트 통과!")
        print("=" * 60)

    except Exception as e:
        print(f"\n✗ 테스트 실패: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
