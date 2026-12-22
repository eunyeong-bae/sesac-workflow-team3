"""한국어 키워드와 벡터로 후보를 찾고 선택된 문서의 본문을 인용한다."""

from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from langchain_postgres import PGVectorStore
from langchain_upstage import ChatUpstage, UpstageEmbeddings

from ingest import BOOKS, MODEL, PAGE_COUNT, ROOT, open_store
from state import State

# 모델이나 검색된 본문이 링크를 만들어 내지 않도록 검토한 기관 주소만 사용한다.
CONTRACT_GUIDE = ("고용노동부 근로계약 안내", "https://www.moel.go.kr/mainpop2.do")
WAGE_GUIDE = (
    "최저임금위원회 2026년 리플렛 PDF",
    "https://www.minimumwage.go.kr/file/downloadSeq.do?bultnId=4650&fileSeq=7",
)
ORIGINALS = {
    "contract.pdf": [CONTRACT_GUIDE],
    "weekly.pdf": [CONTRACT_GUIDE, WAGE_GUIDE],
    "minimum_wage.pdf": [WAGE_GUIDE],
    "unpaid.pdf": [("노동포털 체불임금 해결 방법", "https://labor.moel.go.kr/minwonSysInfo/wagesolway.do")],
    "severance.pdf": [("고용노동부 퇴직금 계산 예제", "https://www.moel.go.kr/retirementpayCal.do")],
}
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


def page_key(doc: Document) -> tuple[str, int]:
    """적재 목록의 문서명과 PDF 파일 순서 기준 쪽 번호를 검증한다."""
    title, count = BOOKS[doc.metadata["file"]]
    page = doc.metadata["page"]
    if doc.metadata["doc"] != title or type(page) is not int or not 1 <= page <= count:
        raise ValueError("문서 이름 또는 쪽 번호가 적재 목록과 다릅니다.")
    return title, page


def search(query: str, store: PGVectorStore) -> list[Document]:
    """작은 자료 전체에 대해 코사인 유사도와 키워드 일치도를 합산한다."""
    keys = grams(query)
    if not keys:
        return []
    rows = store.similarity_search_with_score(query, k=PAGE_COUNT)
    if rows and len(rows) < PAGE_COUNT:
        raise RuntimeError("일부 문서만 적재되었습니다.")
    ranked: dict[tuple[str, int], tuple[float, Document]] = {}
    for doc, distance in rows:
        key = page_key(doc)
        title = doc.page_content.partition("?")[0]
        overlap = keys & grams(doc.metadata["doc"] + doc.page_content)
        lexical = (len(overlap) + len(keys & grams(title))) / (2 * len(keys))
        similarity = 1 - distance
        if similarity >= MIN_SIMILARITY or (len(overlap) >= 2 and lexical >= MIN_KEYWORD):
            score = 0.55 * lexical + 0.45 * similarity
            if key not in ranked or score > ranked[key][0]:
                ranked[key] = (score, doc)
    return [doc for _, doc in sorted(ranked.values(), key=lambda pair: pair[0], reverse=True)[:3]]


def choose(question: str, previous: str, candidates: list[Document]) -> Document | None:
    """모델은 근거 번호만 선택하고 인용할 문장과 출처는 코드가 결정한다."""
    data = {"현재 질문": question, "이전 질문": previous,
            "후보": {str(i): d.page_content for i, d in enumerate(candidates, 1)}}
    model = ChatUpstage(model="solar-pro3", temperature=0, max_retries=1, timeout=30)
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
    follow = r"^(그럼|그러면|그런데|그 경우|그건|이때|만약|[0-9]+\s*(?:년|개월|시간|일))"
    if re.search(topic, history[-1]) or not re.match(follow, history[-1]):
        return ""
    earlier = []
    for text in reversed(history[:-1][-2:]):
        earlier.append(text)
        if re.search(topic, text) or not re.match(follow, text):
            break
    return " ".join(reversed(earlier))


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
        store = open_store(UpstageEmbeddings(model=MODEL))
        hits = search((previous + " " + question).strip(), store)
        # 계산식 자료만으로는 근속 기간별 퇴직금 수급 자격을 판단할 수 없다.
        if "퇴직금" in re.sub(r"\s+", "", previous + question) and re.search(
            r"자격|대상|받을|받나요|일하면|근무하면|(?:년|개월)이면", question
        ):
            return rag_response(MISSING + " " + NOTICE)
        doc = choose(question, previous, hits) if hits else None
        if doc is None:
            return rag_response(MISSING + " " + NOTICE)
        title, page = page_key(doc)
        body = doc.page_content.partition("?")[2].strip()
        if not body:
            return rag_response(MISSING + " " + NOTICE)
        display_title = f"팀 편집본 · {title}"
        answer = " ".join(f"{sentence} [{display_title}] [쪽 {page}]"
                          for sentence in re.split(r"(?<=\.)\s+", body))
        links = " · ".join(f"[{label}]({url})" for label, url in ORIGINALS[doc.metadata["file"]])
        answer += f"\n\n쪽 번호는 팀 편집본 기준입니다.\n\n기관 원문 보기 · {links}"
        return rag_response(answer + "\n\n" + NOTICE, [{"doc": display_title, "page": page}])
    except Exception:
        # 접속 주소나 요청 내용이 포함될 수 있는 예외를 화면에 내보내지 않는다.
        return rag_response(UNAVAILABLE + " " + NOTICE)
