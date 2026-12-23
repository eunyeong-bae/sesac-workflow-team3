"""법제처 원본 PDF와 고용노동부 웹 문단을 검증하고 Supabase에 적재한다."""

import argparse
import asyncio
import hashlib
import json
import os
import sys
from functools import lru_cache
from pathlib import Path
from threading import Thread
from uuid import NAMESPACE_URL, uuid5

from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_postgres import PGEngine, PGVectorStore
from langchain_upstage import UpstageDocumentParseLoader, UpstageEmbeddings
from pypdf import PdfReader
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "data" / "docs"
UPSTAGE_BASE_URL = "https://api.upstage.ai/v1"
# UpstageEmbeddings가 검색에는 -query, 문서에는 -passage를 붙인다.
MODEL = "solar-embedding-2"
BOOKS = json.loads((DOCS / "sources.json").read_text(encoding="utf-8"))
REVIEW = json.loads((DOCS / "parse_review.json").read_text(encoding="utf-8"))
SAVED_LOADER = "langchain-upstage 0.7.7 / document-parse / auto / page / text / coordinates=false"
SECTIONS = {
    (filename, index): part
    for filename, book in BOOKS.items()
    for index, part in enumerate(book["sections"], 1)
}
WEEKLY_KEY = ("weekly.pdf", 1)
EXAMPLE = SECTIONS[WEEKLY_KEY]["example"]
WEB_KEY = (EXAMPLE["file"], 1)
REQUIRED = set(SECTIONS) | {WEB_KEY}
CHUNK_COUNT = len(REQUIRED)
TOTAL_PAGES = sum(book["pages"] for book in BOOKS.values())
if (ROOT / ".env").is_file():
    load_dotenv(ROOT / ".env")


def read_pages() -> dict[tuple[str, int], list[str]]:
    """파일 해시와 쪽 수를 확인한 뒤 표지를 포함한 모든 쪽을 줄 단위로 읽는다."""
    originals = {}
    for filename, book in BOOKS.items():
        path = DOCS / filename
        if hashlib.sha256(path.read_bytes()).hexdigest() != book["sha256"]:
            raise ValueError(f"{filename} 원본이 바뀌었습니다. 다시 대조하세요.")
        pages = PdfReader(path).pages
        if len(pages) != book["pages"]:
            raise ValueError(f"{filename} 쪽 수를 확인하세요.")
        for number, page in enumerate(pages, 1):
            lines = page.extract_text().splitlines()
            if not any(line.strip() for line in lines):
                raise ValueError(f"{filename} {number}쪽 원문이 비었습니다.")
            if number > 1 and lines[-2:] != ["찾기 쉬운 생활법령", f"{number} / {len(pages)}"]:
                raise ValueError(f"{filename} {number}쪽 머리말과 쪽 번호를 확인하세요.")
            originals[filename, number] = lines
    return originals


def body_lines(number: int, lines: list[str]) -> range:
    """고정된 원본에서 표지, 2쪽 공통 이용 안내 및 반복되는 머리말과 쪽 번호를 제외한다."""
    if number == 1:
        return range(0)
    return range(14 if number == 2 else 1, len(lines) - 1)


def weekly_example() -> Document:
    """검토한 웹 문단과 출처를 함께 검증하고 PDF 쪽과 구분해 반환한다."""
    # Windows 체크아웃의 줄바꿈 차이만 허용한다.
    raw = (DOCS / EXAMPLE["file"]).read_text(encoding="utf-8")
    if hashlib.sha256(raw.encode()).hexdigest() != EXAMPLE["sha256"]:
        raise ValueError("고용노동부 주휴수당 예시와 출처를 다시 대조하세요.")
    source = json.loads(raw)
    return Document(page_content=source["text"], metadata={
        "file": WEB_KEY[0], "chunk": WEB_KEY[1], "doc": source["title"],
        "url": source["url"], "paragraph": source["paragraph"],
        "heading": source["heading"], "keywords": source["keywords"],
    })


def read_chunks(originals: dict[tuple[str, int], list[str]]) -> list[Document]:
    """쪽 경계를 넘는 조항을 묶고 본문 줄 누락과 인용문 변경을 검사한다."""
    documents = []
    for filename, book in BOOKS.items():
        expected = {(page, line) for page in range(2, book["pages"] + 1)
                    for line in body_lines(page, originals[filename, page])}
        covered = set()
        for index, section in enumerate(book["sections"], 1):
            blocks = []
            for page, start, end in section["lines"]:
                if (any(type(v) is not int for v in (page, start, end)) or start > end
                        or (page, start) not in expected or (page, end) not in expected):
                    raise ValueError(f"{filename} {index}번 인용 범위를 확인하세요.")
                lines = originals[filename, page][start - 1:end]
                blocks.append(" ".join(" ".join(lines).split()))
                covered.update((page, n) for n in range(start, end + 1))
            body = "\n\n".join(blocks)
            if not body or hashlib.sha256(body.encode()).hexdigest() != section["text_sha256"]:
                raise ValueError(f"{filename} {index}번 인용문이 검토한 원문과 다릅니다.")
            documents.append(Document(page_content=body, metadata={
                "doc": book["title"], "page": section["lines"][0][0],
                "file": filename, "chunk": index,
            }))
        if expected != covered:
            raise ValueError(f"{filename} 본문 누락 (쪽, 줄) {sorted(expected - covered)[:3]}")
    documents.append(weekly_example())
    return documents


def check_pages(filename: str, rows: list[dict]) -> dict[int, str]:
    """새 응답과 보관한 응답 모두 원본의 쪽 수, 번호, 중복과 빈 쪽을 확인한다."""
    count = BOOKS[filename]["pages"]
    parsed = {}
    for row in rows:
        number, body = row.get("page"), row.get("text")
        if type(number) is not int or not 1 <= number <= count or number in parsed:
            raise ValueError(f"{filename} Document Parse 쪽 번호가 잘못되었거나 중복되었습니다.")
        if not isinstance(body, str) or not body.strip():
            raise ValueError(f"{filename} {number}쪽 추출 결과가 비었습니다.")
        parsed[number] = body
    missing = sorted(set(range(1, count + 1)) - parsed.keys())
    if missing:
        raise ValueError(f"{filename} Document Parse 누락 쪽 {missing}")
    return parsed


def parse_pdf(filename: str) -> dict[int, str]:
    """원본을 Document Parse로 한 번 분석하고 쪽별로 연결한다."""
    try:
        loader = UpstageDocumentParseLoader(
            str(DOCS / filename), split="page", output_format="text", coordinates=False
        )
        pages = loader.load()
    except Exception as error:
        # 서비스 예외에 요청 정보가 포함될 수 있어 종류와 파일명만 표시한다.
        raise RuntimeError(f"{filename} Document Parse 호출 실패 ({type(error).__name__})") from None
    return check_pages(filename, [{"page": d.metadata.get("page"), "text": d.page_content} for d in pages])


def saved_pages(folder: Path, filename: str) -> dict[int, str]:
    """기존 추출 결과의 원본과 해시를 확인하고 손상이나 누락 시 재호출 없이 멈춘다."""
    path = folder / (filename + ".json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        record = data["record"]
        raw = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        if (record["file"] != filename or record["pdf_sha256"] != BOOKS[filename]["sha256"]
                or record["loader"] != SAVED_LOADER
                or hashlib.sha256(raw.encode()).hexdigest() != data["sha256"]):
            raise ValueError("보관 정보 불일치")
        rows = record["pages"]
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ValueError("쪽별 데이터 형식 오류")
    except (OSError, KeyError, TypeError, ValueError):
        raise ValueError(f"{filename} 보관 결과를 확인하세요. 자동 재분석하지 않습니다.") from None
    return check_pages(filename, rows)


def without_reviewed_marks(filename: str, number: int, text: str) -> str:
    """쪽 전체가 검토한 추출문과 정확히 같을 때만 그림 인식 결과와 표 구분자를 뺀다."""
    item = REVIEW.get(filename, {}).get(str(number))
    if not item or hashlib.sha256(text.encode()).hexdigest() != item["sha256"]:
        return text
    # start는 추가 표시가 없는 PDF 원문에서 공백을 빼고 센 위치다.
    # 추출문에서 앞의 표시를 먼저 지워야 다음 표시가 기록된 위치에 온다.
    for start, length in item["spans"]:
        text = text[:start] + text[start + length:]
    return text


def verify_parsed_pages(originals: dict[tuple[str, int], list[str]], folder: Path | None = None) -> None:
    """쪽마다 검토한 표시만 구분한 뒤 제목과 본문을 원본의 모든 글자와 대조한다."""
    for filename, book in BOOKS.items():
        pages = parse_pdf(filename) if folder is None else saved_pages(folder, filename)
        for number, parsed in pages.items():
            lines = originals[filename, number]
            actual = "".join(parsed.split())
            if number > 1:
                # pypdf는 시각적 머리말을 쪽 끝에 붙이고 다른 추출기는 처음에 붙이기도 한다.
                actual = actual.removesuffix(f"{number}/{book['pages']}")
                actual = actual.removeprefix("찾기쉬운생활법령").removesuffix("찾기쉬운생활법령")
                lines = lines[:-2]
            expected = "".join("".join(lines).split())
            if actual != expected and without_reviewed_marks(filename, number, actual) != expected:
                raise ValueError(f"{filename} {number}쪽 추출 결과를 원본과 대조하세요.")
        print(filename, len(pages), "쪽 추출 및 대조 완료")


@lru_cache(maxsize=1)
def table_name() -> str:
    """자료나 모델이 바뀌면 이전 자료가 함께 검색되지 않도록 표를 분리한다."""
    digest = hashlib.sha256(MODEL.encode())
    digest.update(json.dumps(BOOKS, sort_keys=True).encode())
    return "team3_labor_" + digest.hexdigest()[:16]


@lru_cache(maxsize=1)
def windows_db_loop() -> asyncio.AbstractEventLoop:
    """Windows에서 psycopg와 호환되는 루프를 벡터 DB 연결에만 사용한다."""
    # 앱 전체의 이벤트 루프 정책은 바꾸지 않는다.
    loop = asyncio.SelectorEventLoop()
    Thread(target=loop.run_forever, name="rag-db", daemon=True).start()
    return loop


async def probe_connection(pool: AsyncEngine) -> None:
    """유료 임베딩을 요청하기 전에 벡터 저장소와 같은 비동기 연결로 조회한다."""
    async with pool.connect() as conn:
        await conn.execute(text("SELECT 1"))


def vector_engine(url: URL, options: dict, initialize: bool) -> PGEngine:
    """Windows 기본 Proactor 루프를 지원하지 않는 psycopg에 전용 루프를 연결한다."""
    if sys.platform != "win32":
        return PGEngine.from_connection_string(url, poolclass=NullPool, connect_args=options)
    loop = windows_db_loop()
    pool = create_async_engine(url, poolclass=NullPool, connect_args=options)
    if initialize:
        asyncio.run_coroutine_threadsafe(probe_connection(pool), loop).result(timeout=20)
        print("Windows 벡터 DB 비동기 연결 확인 완료 · 임베딩 호출 전", flush=True)
    return PGEngine.from_engine(pool, loop=loop)


def open_store(embedding: Embeddings, initialize: bool = False) -> PGVectorStore:
    """적재할 때만 새 벡터 표를 만들고 기존 표는 보존한다."""
    url = make_url(os.environ["SUPABASE_DB_URL"]).set(drivername="postgresql+psycopg")
    if url.host and "sslmode" not in url.query:
        url = url.update_query_dict({"sslmode": "require"})
    options = {"prepare_threshold": None, "connect_timeout": 10}
    engine = vector_engine(url, options, initialize)
    table = table_name()
    if initialize:
        with create_engine(url, poolclass=NullPool, connect_args=options).connect() as conn:
            exists = inspect(conn).has_table(table, schema="public")
        if not exists:
            dimension = len(embedding.embed_query("근로계약"))
            print("임베딩 차원 확인 완료 · 벡터 테이블 생성 시작", flush=True)
            engine.init_vectorstore_table(table_name=table, vector_size=dimension)
        # Supabase 공개 스키마에서 API 사용자가 근거를 바꾸지 못하게 제한한다.
        with create_engine(url, poolclass=NullPool, connect_args=options).begin() as conn:
            conn.execute(text(f'ALTER TABLE public."{table}" ENABLE ROW LEVEL SECURITY'))
    return PGVectorStore.create_sync(engine=engine, table_name=table, embedding_service=embedding)


def upload(documents: list[Document], embedding: Embeddings) -> None:
    """같은 문서의 같은 구간은 재실행해도 한 행만 남기고 저장 결과를 대조한다."""
    keys = [(d.metadata["file"], d.metadata["chunk"]) for d in documents]
    if len(keys) != CHUNK_COUNT or set(keys) != REQUIRED:
        raise ValueError("인용 구간이 중복되거나 빠졌습니다.")
    ids = [str(uuid5(NAMESPACE_URL, f"{table_name()}/{name}/{i}")) for name, i in keys]
    store = open_store(embedding, initialize=True)
    print("벡터 테이블 준비 완료 · 문서 임베딩 및 저장 시작", flush=True)
    store.add_documents(documents, ids=ids)
    print("문서 저장 완료 · 저장된 원문과 출처 대조 시작", flush=True)
    saved = store.get_by_ids(ids)
    expected = {key: (d.page_content, d.metadata) for key, d in zip(ids, documents)}
    if {d.id: (d.page_content, d.metadata) for d in saved} != expected:
        raise RuntimeError("저장된 자료가 입력과 일치하지 않습니다.")


def main() -> None:
    """기본 실행은 로컬 점검만 하고 명시적으로 요청할 때 외부 서비스를 사용한다."""
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--parse", action="store_true", help="Upstage 추출과 원문 대조만 실행")
    mode.add_argument("--upload", action="store_true", help="Upstage 대조 후 임베딩 및 DB 적재")
    parser.add_argument("--parse-dir", type=Path, help="보관한 8개 분석 결과만 사용하며 재분석하지 않음")
    args = parser.parse_args()
    if args.parse_dir is not None and not (args.parse or args.upload):
        parser.error("--parse-dir에는 --parse 또는 --upload가 필요합니다.")
    if (args.upload or (args.parse and args.parse_dir is None)) and not os.getenv("UPSTAGE_API_KEY", "").strip():
        raise SystemExit("UPSTAGE_API_KEY 설정이 필요합니다.")
    if args.upload and not os.getenv("SUPABASE_DB_URL", "").strip():
        raise SystemExit("SUPABASE_DB_URL 설정이 필요합니다.")
    try:
        pages = read_pages()
        chunks = read_chunks(pages)
        for name, book in BOOKS.items():
            print(name, book["pages"], "쪽", len(book["sections"]), "개 구간")
        print(f"PDF {len(BOOKS)}개 · 전체 {len(pages)}쪽 · 본문 {len(pages)-len(BOOKS)}쪽")
        print(f"PDF {len(SECTIONS)}개 구간 + 고용노동부 웹 1개 구간 · 검색 구간 {len(chunks)}개")
        if args.parse or args.upload:
            if args.parse_dir is not None:
                print("보관한 Document Parse 응답 사용 · 문서 분석 재호출 없음")
            verify_parsed_pages(pages, args.parse_dir)
            print(f"Document Parse 완료 · 원본 {TOTAL_PAGES}쪽 대조")
    except (ValueError, RuntimeError) as error:
        raise SystemExit(f"문서 검증 중단 · {error}") from None
    if args.upload:
        try:
            upload(chunks, UpstageEmbeddings(model=MODEL, base_url=UPSTAGE_BASE_URL))
        except Exception as error:
            raise SystemExit(f"적재 실패 ({type(error).__name__}) · 재실행 전에 마지막 완료 단계와 DB 상태를 확인하세요.") from None
        print("적재 및 대조 완료", len(chunks), "개 구간")


if __name__ == "__main__":
    main()
