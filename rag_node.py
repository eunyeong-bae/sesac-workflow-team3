"""한국어 키워드와 벡터로 후보를 찾고 선택된 문서의 본문을 인용한다."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from langchain_postgres import PGVectorStore
from langchain_upstage import ChatUpstage, UpstageEmbeddings

from ingest import (
    BOOKS, CHUNK_COUNT, MODEL, REQUIRED, ROOT, SECTIONS, UPSTAGE_BASE_URL,
    WEB_KEY, WEEKLY_KEY, open_store, weekly_example,
)
from state import State

CHAT_MODEL = "solar-mini-4-5"
PROMPT = ROOT / "prompts" / "rag.md"
NOTICE = "법률 자문이 아닌 일반 안내입니다. 정확한 판단은 고용노동부 고객상담센터에 문의하세요."
MISSING = "수집한 문서에서 질문에 답할 근거를 찾지 못했습니다."
UNAVAILABLE = "자료 조회 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."
ALIASES = {"최저시급": "최저임금", "쉬는시간": "휴게시간", "쉬어": "휴게시간",
           "알바비": "임금체불", "복사본": "사본", "미지급": "임금체불", "주휴일": "주휴수당"}
# 실제 임베딩 검증 전에 사용하는 초기 기준이다.
MIN_SIMILARITY = 0.58
MIN_KEYWORD = 0.13


def grams(text: str) -> set[str]:
    """띄어쓰기와 조사 차이에 덜 민감하도록 두 글자 단위로 나눈다."""
    text = re.sub(r"[^가-힣a-z0-9]", "", text.lower())
    for word, alias in ALIASES.items():
        text = text.replace(word, alias)
    return {text[i:i+2] for i in range(len(text)-1)}


def section_for(doc: Document) -> dict:
    """DB의 문서명, 첫 쪽, 구간 번호와 본문을 검토한 원본 목록에 대조한다."""
    filename = doc.metadata.get("file")
    page = doc.metadata.get("page")
    index = doc.metadata.get("chunk")
    if type(index) is not int or (filename, index) not in SECTIONS:
        raise ValueError("알 수 없는 문서 또는 구간입니다.")
    section = SECTIONS[filename, index]
    if (doc.metadata.get("doc") != BOOKS[filename]["title"]
            or type(page) is not int or page != section["lines"][0][0]):
        raise ValueError("문서 이름 또는 쪽 번호가 적재 목록과 다릅니다.")
    if hashlib.sha256(doc.page_content.encode()).hexdigest() != section["text_sha256"]:
        raise ValueError("저장된 인용문이 원본과 다릅니다.")
    return section


def wants_weekly_method(query: str) -> bool:
    """주휴수당 조건 질문과 산식·예시 요청을 구분한다."""
    compact = re.sub(r"\s+", "", query)
    return "주휴" in compact and bool(re.search(
        r"계산|산정|산출|구하|구해|구할|공식|산식|예시|예제|주휴시간|고용노동부|40시간|비례", compact
    ))


def search(query: str, store: PGVectorStore) -> list[Document]:
    """작은 자료 전체에 대해 코사인 유사도와 키워드 일치도를 합산한다."""
    keys = grams(query)
    if not keys:
        return []
    # 구어체 질문에 문서 용어를 보태 임베딩과 키워드가 같은 주제를 찾게 한다.
    terms = [term for word, term in ALIASES.items() if word in query and term not in query]
    expanded = " ".join([query, *terms])
    rows = store.similarity_search_with_score(expanded, k=CHUNK_COUNT)
    records = {(d.metadata["file"], d.metadata["chunk"]): (d, dist) for d, dist in rows}
    if len(rows) != CHUNK_COUNT or records.keys() != REQUIRED:
        raise RuntimeError("일부 문서만 적재되었습니다.")
    # 웹 문단은 독립적으로 검색하되 법제처 조항과 한 후보로 묶어 조건이 떨어지지 않게 한다.
    web, web_distance = records.pop(WEB_KEY)
    expected = weekly_example()
    if (web.page_content != expected.page_content or web.metadata != expected.metadata
            or type(web.metadata.get("paragraph")) is not int
            or type(web.metadata.get("chunk")) is not int):
        raise ValueError("고용노동부 웹 근거가 원문과 다릅니다.")
    ranked = []
    weekly_method = wants_weekly_method(query)
    for key, (doc, distance) in records.items():
        section = section_for(doc)
        filename = doc.metadata["file"]
        if filename == "youth.pdf" and not re.search(r"청소년|미성년|고등학생|고딩|중학생|19세 미만", query):
            continue
        title = section["keywords"]
        body = doc.page_content
        if key == WEEKLY_KEY and weekly_method:
            distance = min(distance, web_distance)
            title += " " + web.metadata["keywords"]
            body += " " + web.page_content
        overlap = keys & grams(title + doc.metadata["doc"] + body)
        lexical = (len(overlap) + len(keys & grams(title))) / (2 * len(keys))
        similarity = 1 - distance
        if similarity >= MIN_SIMILARITY or (len(overlap) >= 2 and lexical >= MIN_KEYWORD):
            score = 0.55 * lexical + 0.45 * similarity
            # “받을 수 있나요” 같은 공통 어구보다 질문에 명시한 급여 항목을 우선한다.
            if any(term in query and term in title for term in ("주휴수당", "주휴시간", "퇴직금")):
                score += 0.15
            ranked.append((score, doc))
    return [doc for _, doc in sorted(ranked, key=lambda pair: pair[0], reverse=True)[:3]]


def choose(question: str, previous: str, candidates: list[Document]) -> Document | None:
    """모델은 근거 번호만 선택하고 인용할 문장과 출처는 코드가 결정한다."""
    data = {"현재 질문": question, "이전 질문": previous,
            "후보": {str(i): {"문서": d.metadata["doc"], "본문": d.page_content} for i, d in enumerate(candidates, 1)}}
    if wants_weekly_method(previous + " " + question):
        for i, candidate in enumerate(candidates, 1):
            if (candidate.metadata["file"], candidate.metadata["chunk"]) == WEEKLY_KEY:
                data["후보"][str(i)]["고용노동부 계산 예시"] = weekly_example().page_content
    model = ChatUpstage(model=CHAT_MODEL, base_url=UPSTAGE_BASE_URL,
                        temperature=0, max_retries=1, timeout=30)
    response = model.invoke([("system", PROMPT.read_text(encoding="utf-8")),
                             ("human", json.dumps(data, ensure_ascii=False))])
    value = str(response.content).strip()
    if value in {str(i) for i in range(1, len(candidates)+1)}:
        return candidates[int(value)-1]
    return None


def questions(messages: list[Any]) -> list[str]:
    """대화에서 사용자 질문만 시간 순으로 읽는다."""
    items = []
    for msg in messages:
        if isinstance(msg, dict):
            role, text = msg.get("role", msg.get("type")), msg.get("content")
        elif isinstance(msg, tuple) and len(msg) == 2:
            role, text = msg
        else:
            role, text = getattr(msg, "type", None), getattr(msg, "content", None)
        if role in ("user", "human") and isinstance(text, str):
            items.append(text.strip())
    return items


def rag_response(answer: str, sources: list[dict[str, str | int]] | None = None) -> dict[str, Any]:
    """화면 답변과 동일한 새 메시지 한 건을 반환하고 이전 출처를 교체한다."""
    return {"messages": [AIMessage(content=answer)], "answer": answer, "sources": sources or []}


def prior_context(history: list[str]) -> str:
    """주제가 생략된 후속 질문에만 최근 두 질문에서 이어지는 맥락을 붙인다."""
    topic = r"퇴직금|주휴|최저|수습|근로계약|계약서|휴게|체불|알바비"
    follow = r"^(그럼|그러면|그런데|그 경우|그건|이때|만약|계산식|계산법|계산 방법|공식은|[0-9]+\s*(?:년|개월|시간|일))"
    if re.search(topic, history[-1]) or not re.match(follow, history[-1]):
        return ""
    earlier = []
    for text in reversed(history[:-1][-2:]):
        earlier.append(text)
        if re.search(topic, text) or not re.match(follow, text):
            break
    return " ".join(reversed(earlier))


def quote(doc: Document, query: str = "") -> dict:
    """원문 구간마다 실제 쪽을 붙이고 동일 문서의 같은 쪽은 출처에 한 번만 넣는다."""
    section = section_for(doc)
    filename = doc.metadata["file"]
    title = BOOKS[filename]["title"]
    url = BOOKS[filename]["url"]
    blocks = doc.page_content.split("\n\n")
    parts = []
    pages = []
    # 제목만 있는 첫 구간은 검색에만 쓰고 실제 인용한 쪽만 출처에 남긴다.
    start = 1 if section.get("heading") else 0
    for block, (page, _, _) in zip(blocks[start:], section["lines"][start:], strict=True):
        parts.append(f"{block} [쪽 {page}]")
        if page not in pages:
            pages.append(page)
    if filename == "weekly.pdf" and "유급휴일" in doc.page_content:
        parts.append("개근 요건도 [근로기준법 시행령 제30조](https://www.law.go.kr/법령/근로기준법시행령/제30조)에서 확인하세요.")
    links = " · ".join(f"[{title}]({url}#page={page}) [쪽 {page}]" for page in pages)
    parts.append("출처 · 법제처 찾기 쉬운 생활법령 " + links)
    # 팀 화면은 sources에 무조건 [쪽 N]을 붙이므로 웹은 답변 본문에서 문단으로 인용한다.
    if (filename, doc.metadata["chunk"]) == WEEKLY_KEY and wants_weekly_method(query):
        example = weekly_example()
        meta = example.metadata
        label = f"[{meta['doc']}]({meta['url']}) · {meta['heading']} [문단 {meta['paragraph']}]"
        parts = [label, example.page_content, *parts]
    parts.append(NOTICE)
    return rag_response("\n\n".join(parts), [{"doc": title, "page": page} for page in pages])


def rag_node(state: State) -> dict:
    """대화 기록에 답을 추가하고 근거 부재와 서비스 장애를 구분한다."""
    history = questions(state.get("messages", []))
    if not history or not history[-1]:
        return rag_response(MISSING + " " + NOTICE)
    question = history[-1]
    previous = prior_context(history)
    if re.search(r"신고결과|결과예측|승소확률|처벌받을", re.sub(r"\s+", "", question)):
        return rag_response(MISSING + " " + NOTICE)
    try:
        store = open_store(UpstageEmbeddings(model=MODEL, base_url=UPSTAGE_BASE_URL))
        query = (previous + " " + question).strip()
        hits = search(query, store)
        doc = choose(question, previous, hits) if hits else None
        if doc is None:
            return rag_response(MISSING + " " + NOTICE)
        return quote(doc, query)
    except Exception:
        # 접속 주소나 요청 내용이 포함될 수 있는 예외를 화면에 내보내지 않는다.
        return rag_response(UNAVAILABLE + " " + NOTICE)
