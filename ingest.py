"""법제처 원본 PDF의 쪽별 근거를 검증하고 Supabase에 적재한다."""

import argparse
import hashlib
import os
import json
from functools import lru_cache
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_postgres import PGEngine, PGVectorStore
from langchain_upstage import UpstageEmbeddings
from pypdf import PdfReader
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "data" / "docs"
MODEL = "solar-embedding-1-large"
BOOKS = json.loads((DOCS / "sources.json").read_text(encoding="utf-8"))
PAGE_COUNT = sum(len(book["sections"]) for book in BOOKS.values())
if (ROOT / ".env").is_file():
    load_dotenv(ROOT / ".env")


def read_pages() -> list[Document]:
    """원본 파일과 인용 구간을 대조하고 검토한 쪽의 본문만 읽는다."""
    documents = []
    for filename, book in BOOKS.items():
        path = DOCS / filename
        if hashlib.sha256(path.read_bytes()).hexdigest() != book["sha256"]:
            raise ValueError(f"{filename} 원본이 바뀌었습니다. 다시 대조하세요.")
        pages = PdfReader(path).pages
        if len(pages) != book["pages"]:
            raise ValueError(f"{filename} 쪽 수를 확인하세요.")
        for section in book["sections"]:
            number = section["page"]
            if type(number) is not int or not 1 <= number <= len(pages):
                raise ValueError(f"{filename} 인용 쪽 번호를 확인하세요.")
            lines = pages[number - 1].extract_text().splitlines()
            # 파일과 pypdf 버전을 고정하고 표지부터 1로 센다. 예외 조항도 같은 쪽에 묶는다.
            blocks = []
            for start, end in section["lines"]:
                if not 1 <= start <= end <= len(lines):
                    raise ValueError(f"{filename} {number}쪽 범위가 잘못되었습니다.")
                blocks.append(" ".join(" ".join(lines[start - 1:end]).split()))
            body = "\n\n".join(blocks)
            if not body or hashlib.sha256(body.encode()).hexdigest() != section["text_sha256"]:
                raise ValueError(f"{filename} {number}쪽 인용문이 검토한 원문과 다릅니다.")
            documents.append(Document(page_content=body, metadata={
                "doc": book["title"], "page": number, "file": filename,
            }))
    return documents


@lru_cache(maxsize=1)
def table_name() -> str:
    """자료나 모델이 바뀌면 이전 자료가 함께 검색되지 않도록 표를 분리한다."""
    digest = hashlib.sha256(MODEL.encode())
    digest.update(json.dumps(BOOKS, sort_keys=True).encode())
    return "team3_labor_" + digest.hexdigest()[:16]


def open_store(embedding: Embeddings, initialize: bool = False) -> PGVectorStore:
    """적재할 때만 새 벡터 표를 만들고 기존 표는 보존한다."""
    url = make_url(os.environ["SUPABASE_DB_URL"]).set(drivername="postgresql+psycopg")
    if url.host and "sslmode" not in url.query:
        url = url.update_query_dict({"sslmode": "require"})
    options = {"prepare_threshold": None, "connect_timeout": 10}
    engine = PGEngine.from_connection_string(url, poolclass=NullPool, connect_args=options)
    table = table_name()
    if initialize:
        with create_engine(url, poolclass=NullPool, connect_args=options).connect() as conn:
            exists = inspect(conn).has_table(table, schema="public")
        if not exists:
            dimension = len(embedding.embed_query("근로계약"))
            engine.init_vectorstore_table(table_name=table, vector_size=dimension)
        # Supabase 공개 스키마에서 API 사용자가 근거를 바꾸지 못하게 제한한다.
        with create_engine(url, poolclass=NullPool, connect_args=options).begin() as conn:
            conn.execute(text(f'ALTER TABLE public."{table}" ENABLE ROW LEVEL SECURITY'))
    return PGVectorStore.create_sync(engine=engine, table_name=table, embedding_service=embedding)


def upload(documents: list[Document], embedding: Embeddings) -> None:
    """같은 쪽을 두 번 올려도 중복되지 않게 저장하고 전체 쪽을 대조한다."""
    ids = [str(uuid5(NAMESPACE_URL, f"{table_name()}/{d.metadata['file']}/{d.metadata['page']}"))
           for d in documents]
    if len(set(ids)) != PAGE_COUNT or len(ids) != PAGE_COUNT:
        raise ValueError("쪽이 중복되거나 빠졌습니다.")
    store = open_store(embedding, initialize=True)
    store.add_documents(documents, ids=ids)
    saved = store.get_by_ids(ids)
    expected = {key: (d.page_content, d.metadata) for key, d in zip(ids, documents)}
    if {d.id: (d.page_content, d.metadata) for d in saved} != expected:
        raise RuntimeError("저장된 자료가 입력과 일치하지 않습니다.")


def main() -> None:
    """기본 실행은 로컬 점검만 하고 명시적으로 요청할 때 외부 서비스를 사용한다."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload", action="store_true", help="검증한 인용문 임베딩 후 DB 적재")
    args = parser.parse_args()
    if args.upload and not all(os.getenv(k) for k in ("UPSTAGE_API_KEY", "SUPABASE_DB_URL")):
        raise SystemExit("Upstage와 Supabase 연결 설정이 필요합니다.")
    pages = read_pages()
    for doc in pages:
        print(doc.metadata["doc"], doc.metadata["page"], "쪽", len(doc.page_content), "자")
    if args.upload:
        try:
            upload(pages, UpstageEmbeddings(model=MODEL))
        except Exception as error:
            raise SystemExit(f"적재 실패 ({type(error).__name__}). DB 설정과 권한을 확인하세요.") from None
        print("적재 및 대조 완료", len(pages), "쪽")


if __name__ == "__main__":
    main()
