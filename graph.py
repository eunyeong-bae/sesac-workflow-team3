"""질문을 분류해 알맞은 노드로 보내는 그래프를 조립합니다."""

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import AnyMessage, HumanMessage, SystemMessage
from langchain_upstage import ChatUpstage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel, Field

from calc_node import calc_node
from fallback_node import fallback_node
from rag_node import rag_node
from state import Route, State

BASE_DIR = Path(__file__).parent
ENV_PATH = BASE_DIR / ".env"
# 배포한 앱에는 .env 가 없고 Streamlit Secrets 가 환경 변수를 채웁니다
if ENV_PATH.exists():
    load_dotenv(ENV_PATH)

CLASSIFY_PROMPT = (BASE_DIR / "prompts" / "classify.md").read_text(encoding="utf-8")
HISTORY_COUNT = 7  # 분류할 때 읽는 최근 메시지 수. 지금 질문 하나와 앞의 질문, 답 세 쌍입니다
NODE_BY_ROUTE = {"law": "rag", "calc": "calc", "out_of_scope": "fallback"}


class RouteDecision(BaseModel):
    """마지막 질문을 다시 쓴 글과 분류 결과입니다."""

    # 뜻을 먼저 풀어 쓴 다음 유형을 고르도록 question 을 앞에 둡니다
    question: str = Field(description="앞 대화 없이도 뜻이 통하게 다시 쓴 마지막 사용자 질문")
    route: Route = Field(description="마지막 사용자 질문의 유형")


def read_question(messages: list[AnyMessage]) -> RouteDecision:
    """최근 대화를 읽고 마지막 질문을 다시 쓰고 유형을 모델로 고릅니다."""
    llm = ChatUpstage(
        model="solar-mini-4-5",
        base_url="https://api.upstage.ai/v1",
        api_key=os.environ["UPSTAGE_API_KEY"],
        temperature=0,
    )
    decision = llm.with_structured_output(RouteDecision).invoke(
        [SystemMessage(CLASSIFY_PROMPT), *messages[-HISTORY_COUNT:]]
    )
    # 모델이 정한 꼴로 답하지 않으면 None 이 옵니다. 지어낸 답 대신 안내로 보냅니다
    return decision or RouteDecision(question=messages[-1].content, route="out_of_scope")


def classify_node(state: State) -> dict:
    """질문 유형과 다시 쓴 질문을 넣고 앞 질문의 근거, 도구, 답을 비웁니다."""
    decision = read_question(state["messages"])
    # 체크포인터가 앞 질문의 값을 남겨 두므로, 비우지 않으면 이번 답에 지난 근거와 도구가 붙습니다
    return {
        "route": decision.route,
        # 다시 쓴 질문이 비어 있으면 사용자가 쓴 질문을 그대로 씁니다
        "question": decision.question.strip() or state["messages"][-1].content,
        "sources": [],
        "tools": [],
        "answer": "",
    }


def route_by_type(state: State) -> Route:
    """classify 가 정한 유형을 조건부 엣지에 알려 줍니다."""
    return state["route"]


def search_node(state: State) -> dict:
    """다시 쓴 질문 하나로 먼저 찾고, 근거가 없으면 원래 대화로 한 번 더 찾습니다."""
    # "수습이면 깎아도 돼?"처럼 짧은 질문은 그대로 검색하면 주제가 빠져 근거를 찾지 못합니다
    result = rag_node({**state, "messages": [HumanMessage(state["question"])]})
    # 다시 쓰면서 "최저임금" 같은 주제가 빠질 때가 있어, 그때는 사용자가 쓴 질문이 더 잘 찾습니다
    return result if result["sources"] else rag_node(state)


def build_graph() -> CompiledStateGraph:
    """노드와 엣지를 잇고 대화를 기억하는 그래프를 만듭니다."""
    builder = StateGraph(State)
    builder.add_node("classify", classify_node)
    builder.add_node("rag", search_node)
    builder.add_node("calc", calc_node)
    builder.add_node("fallback", fallback_node)

    builder.add_edge(START, "classify")
    builder.add_conditional_edges("classify", route_by_type, NODE_BY_ROUTE)
    for node in NODE_BY_ROUTE.values():
        builder.add_edge(node, END)

    # 메모리에만 저장하므로 앱을 다시 시작하면 대화가 사라집니다
    return builder.compile(checkpointer=InMemorySaver())


def main() -> None:
    """유형별 예시 질문을 실제 모델로 분류해 지난 노드를 출력합니다."""
    graph = build_graph()
    questions = [
        "주휴수당 받을 수 있어?",
        "시급 1만 2천 원에 주 20시간이면 주휴수당 얼마야?",
        "그럼 주 25시간이면?",
        "우리 사장님 신고하면 이길까?",
    ]
    config = {"configurable": {"thread_id": "graph-check"}}
    for question in questions:
        updates = graph.stream(
            {"messages": [HumanMessage(question)]}, config, stream_mode="updates"
        )
        path = [node for update in updates for node in update]
        print(f"{question} | {' -> '.join(path)}")


if __name__ == "__main__":
    main()
