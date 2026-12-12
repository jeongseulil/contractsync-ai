import os
import json
from typing import Dict, List, Optional
import boto3
from botocore.exceptions import BotoCoreError, ClientError
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# AWS 설정
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
KB_ID = os.getenv("KNOWLEDGE_BASE_ID", "JZQZFVCCR1")
DATA_SOURCE_ID = os.getenv("DATA_SOURCE_ID", "4KBE4SL0LJ")
S3_BUCKET = os.getenv("S3_BUCKET", "gachon-genai-07")
S3_PREFIX = os.getenv("S3_PREFIX", "contractsync-ai/")
KB_S3_PREFIX = os.getenv("KB_S3_PREFIX", "laws/")
KB_ENABLED = os.getenv("KB_ENABLED", "true").lower() == "true"

# Streamlit 의존성 제거 (선택적)
try:
    import streamlit as st
    HAS_STREAMLIT = True
except ImportError:
    HAS_STREAMLIT = False

class AWSKnowledgeBase:
    """AWS Knowledge Base 통합"""

    def __init__(self):
        self.kb_id = KB_ID
        self.region = AWS_REGION
        self.s3_bucket = S3_BUCKET
        self.s3_prefix = S3_PREFIX
        self.client = None
        self.s3_client = None
        self.kendra_client = None
        self._initialize()

    def _initialize(self):
        """AWS 클라이언트 초기화"""
        try:
            self.s3_client = boto3.client('s3', region_name=self.region)
            self.kendra_client = boto3.client('kendra', region_name=self.region)
            print("✓ AWS 클라이언트 초기화 완료")
        except Exception as e:
            print(f"⚠️ AWS 클라이언트 초기화 실패: {e}")

    def test_connection(self) -> Dict:
        """AWS 연결 테스트"""
        result = {
            's3_connection': False,
            'kb_connection': False,
            'errors': []
        }

        # S3 테스트
        try:
            self.s3_client.head_bucket(Bucket=self.s3_bucket)
            result['s3_connection'] = True
        except ClientError as e:
            result['errors'].append(f"S3 연결 실패: {str(e)}")
        except Exception as e:
            result['errors'].append(f"S3 연결 오류: {str(e)}")

        # Kendra (KB) 테스트 - Bedrock Agents Runtime 사용
        try:
            bedrock_runtime = boto3.client('bedrock-agent-runtime', region_name=self.region)
            # 간단한 테스트 쿼리로 KB 연결 확인
            test_response = bedrock_runtime.retrieve(
                knowledgeBaseId=self.kb_id,
                retrievalQuery={'text': '테스트'},
                retrievalConfiguration={
                    'vectorSearchConfiguration': {
                        'numberOfResults': 1
                    }
                }
            )
            result['kb_connection'] = True
        except ClientError as e:
            result['errors'].append(f"Knowledge Base 연결 실패: {str(e)}")
        except Exception as e:
            result['errors'].append(f"Knowledge Base 연결 오류: {str(e)}")

        return result

    def search_knowledge_base(self, query: str, top_k: int = 5) -> List[Dict]:
        """Knowledge Base 검색 (Kendra Query)"""
        if not self.kendra_client:
            return [{
                'title': 'KB 검색 불가',
                'content': 'AWS 클라이언트가 초기화되지 않았습니다.',
                'source': 'error',
                'score': 0.0
            }]

        try:
            response = self.kendra_client.query(
                IndexId=self.kb_id,
                QueryText=query,
                PageSize=top_k,
                PageNumber=1
            )

            results = []
            for item in response.get('ResultItems', []):
                result = {
                    'title': item.get('DocumentTitle', '제목 없음'),
                    'content': item.get('DocumentExcerpt', {}).get('Text', '내용 없음'),
                    'source': item.get('DocumentURI', 'unknown'),
                    'score': item.get('ScoreAttributes', {}).get('ScoreConfidence', 0.0),
                    'relevance': item.get('Type', 'DOCUMENT')
                }
                results.append(result)

            return results if results else [{
                'title': '검색 결과 없음',
                'content': f'"{query}"에 대한 검색 결과가 없습니다.',
                'source': 'info',
                'score': 0.0
            }]

        except ClientError as e:
            logger.error(f"Kendra 검색 실패: {str(e)}")
            return [{
                'title': 'KB 검색 오류',
                'content': f'검색 중 오류 발생: {str(e)}',
                'source': 'error',
                'score': 0.0
            }]

    def retrieve_knowledge_base(self, query: str, top_k: int = 5) -> Dict:
        """Knowledge Base 검색 (Bedrock Retrieve API)"""
        result = {
            'success': False,
            'query': query,
            'results': [],
            'error': None,
            'total_retrieved': 0,
            'timestamp': None
        }

        if not KB_ENABLED:
            result['error'] = "Knowledge Base가 비활성화되었습니다."
            return result

        try:
            # Bedrock Agents Runtime 클라이언트
            bedrock_runtime = boto3.client('bedrock-agent-runtime', region_name=self.region)

            logger.info(f"KB 검색 시작: query='{query}', KB_ID={self.kb_id}")

            # Retrieve API 호출
            response = bedrock_runtime.retrieve(
                knowledgeBaseId=self.kb_id,
                retrievalQuery={'text': query},
                retrievalConfiguration={
                    'vectorSearchConfiguration': {
                        'numberOfResults': top_k
                    }
                }
            )

            # 결과 처리
            retrieved_items = response.get('retrievalResults', [])
            result['total_retrieved'] = len(retrieved_items)

            logger.info(f"KB 검색 결과: {len(retrieved_items)}건")

            for idx, item in enumerate(retrieved_items, 1):
                try:
                    metadata = item.get('metadata', {})
                    content_obj = item.get('content', {})

                    # 콘텐츠 추출
                    if isinstance(content_obj, dict):
                        content_text = content_obj.get('text', '')
                    else:
                        content_text = str(content_obj)

                    # 첫 번째 항목 (가장 높은 신뢰도)에 대해 조항 번호 추출
                    article_num = self._extract_article_number(query, content_text)

                    law_item = {
                        'title': self._extract_law_title(content_text),
                        'article': article_num,
                        'content': content_text[:1000],  # 첫 1000자
                        'full_content': content_text,
                        'source': 'AWS Knowledge Base',
                        's3_path': metadata.get('source_uri', metadata.get('source', 'N/A')),
                        'score': item.get('score', 0.0),
                        'relevance': 'RETRIEVED',
                        'retrieved_at': __import__('datetime').datetime.now().isoformat()
                    }
                    result['results'].append(law_item)

                    logger.info(f"  [{idx}] {law_item['title']} (신뢰도: {law_item['score']:.4f})")

                except Exception as e:
                    logger.error(f"항목 처리 오류 (인덱스 {idx}): {e}")
                    continue

            result['success'] = True
            result['timestamp'] = __import__('datetime').datetime.now().isoformat()

        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', 'UNKNOWN')
            error_msg = e.response.get('Error', {}).get('Message', str(e))
            logger.error(f"Bedrock Retrieve API 오류: [{error_code}] {error_msg}")
            result['error'] = f"[{error_code}] {error_msg}"

        except Exception as e:
            logger.error(f"Knowledge Base 검색 오류: {str(e)}")
            result['error'] = f"검색 중 오류 발생: {str(e)}"

        return result

    def _extract_law_title(self, content: str) -> str:
        """콘텐츠에서 법률명 추출"""
        # 첫 줄에서 법률명 찾기
        first_line = content.split('\n')[0] if content else ''

        # 패턴: "민법", "근로기준법" 등
        import re
        match = re.search(r'(민법|근로기준법|저작권법|약관규제법|부정경쟁방지법|[가-힣]+법)', first_line)
        if match:
            return match.group(1)

        return "법률 자료"

    def _extract_article_number(self, query: str, content: str) -> str:
        """쿼리와 콘텐츠에서 조항 번호 추출"""
        import re

        # 쿼리에서 제XX조 패턴 찾기
        match = re.search(r'제(\d+)조', query)
        if match:
            article_num = f"제{match.group(1)}조"
            # 콘텐츠에서 해당 조항 존재 확인
            if article_num in content:
                return article_num

        return ""

    def upload_to_s3(self, file_name: str, content: str, s3_key: str = None) -> bool:
        """S3에 파일 업로드"""
        if not s3_key:
            s3_key = f"{self.s3_prefix}laws/{file_name}"

        try:
            self.s3_client.put_object(
                Bucket=self.s3_bucket,
                Key=s3_key,
                Body=content.encode('utf-8'),
                ContentType='text/plain; charset=utf-8'
            )
            print(f"✓ S3 업로드 완료: {s3_key}")
            return True
        except Exception as e:
            print(f"❌ S3 업로드 실패: {str(e)}")
            return False

    def sync_knowledge_base(self) -> Dict:
        """Knowledge Base 동기화"""
        # Bedrock Knowledge Base는 자동 인덱싱을 지원하므로 별도 동기화 불필요
        # 여기서는 상태 확인만 수행 (retrieve API 호출로 상태 확인)
        try:
            bedrock_runtime = boto3.client('bedrock-agent-runtime', region_name=self.region)
            # 간단한 쿼리로 KB 상태 확인
            response = bedrock_runtime.retrieve(
                knowledgeBaseId=self.kb_id,
                retrievalQuery={'text': 'test'},
                retrievalConfiguration={
                    'vectorSearchConfiguration': {
                        'numberOfResults': 1
                    }
                }
            )
            return {
                'status': 'active',
                'documents': len(response.get('retrievalResults', [])),
                'available': True
            }
        except Exception as e:
            return {
                'error': str(e),
                'status': 'unknown',
                'available': False
            }

    def list_s3_files(self, prefix: str = None) -> List[Dict]:
        """S3 파일 목록 조회"""
        if not prefix:
            prefix = f"{self.s3_prefix}laws/"

        try:
            response = self.s3_client.list_objects_v2(
                Bucket=self.s3_bucket,
                Prefix=prefix
            )

            files = []
            for obj in response.get('Contents', []):
                files.append({
                    'key': obj['Key'],
                    'size': obj['Size'],
                    'last_modified': obj['LastModified'].isoformat()
                })

            return files
        except Exception as e:
            print(f"❌ S3 파일 목록 조회 실패: {e}")
            return []


# 싱글톤 인스턴스
_kb_instance = None

def get_knowledge_base() -> AWSKnowledgeBase:
    """Knowledge Base 싱글톤 인스턴스 반환"""
    global _kb_instance
    if _kb_instance is None:
        _kb_instance = AWSKnowledgeBase()
    return _kb_instance


# Streamlit 캐시 (Streamlit이 사용 가능한 경우만)
if HAS_STREAMLIT:
    @st.cache_resource
    def get_kb_cached():
        """캐시된 Knowledge Base 인스턴스"""
        return get_knowledge_base()
else:
    def get_kb_cached():
        """일반 Knowledge Base 인스턴스"""
        return get_knowledge_base()
