"""질문을 분류해 알맞은 노드로 보내는 그래프를 조립합니다."""

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage
from langchain_upstage import ChatUpstage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel, Field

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
    """질문 분류 결과입니다."""

    route: Route = Field(description="마지막 사용자 질문의 유형")


def pick_route(messages: list[AnyMessage]) -> Route:
    """최근 대화를 읽고 마지막 질문의 유형을 모델로 고릅니다."""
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
    return decision.route if decision else "out_of_scope"


def classify_node(state: State) -> dict:
    """질문 유형을 route 에 넣고 앞 질문의 근거, 도구, 답을 비웁니다."""
    # 체크포인터가 앞 질문의 값을 남겨 두므로, 비우지 않으면 이번 답에 지난 근거와 도구가 붙습니다
    return {
        "route": pick_route(state["messages"]),
        "sources": [],
        "tools": [],
        "answer": "",
    }


def route_by_type(state: State) -> Route:
    """classify 가 정한 유형을 조건부 엣지에 알려 줍니다."""
    return state["route"]


# 아래 세 함수는 임시 노드입니다. 팀원의 노드가 main 에 합쳐지면 지우고 import 로 바꿉니다
def rag_node(state: State) -> dict:
    """문서 검색 답 대신 정해 둔 문장과 예시 근거를 돌려줍니다."""
    answer = "(임시 답) 문서에서 찾은 내용으로 답할 자리입니다. [예시 문서] [쪽 12]"
    return {
        "messages": [AIMessage(answer)],
        "sources": [{"doc": "예시 문서", "page": 12}],
        "answer": answer,
    }


def calc_node(state: State) -> dict:
    """계산 결과 대신 정해 둔 문장을 돌려줍니다."""
    answer = "(임시 답) 주휴수당이나 퇴직금을 계산해 설명할 자리입니다. [도구]"
    return {
        "messages": [AIMessage(answer)],
        "tools": ["예시_계산_도구"],
        "answer": answer,
    }


def fallback_node(state: State) -> dict:
    """문서 밖 질문 안내 대신 정해 둔 문장을 돌려줍니다."""
    answer = "(임시 답) 문서에서 찾지 못했다는 말과 상담처를 안내할 자리입니다."
    return {"messages": [AIMessage(answer)], "answer": answer}


def build_graph() -> CompiledStateGraph:
    """노드와 엣지를 잇고 대화를 기억하는 그래프를 만듭니다."""
    builder = StateGraph(State)
    builder.add_node("classify", classify_node)
    builder.add_node("rag", rag_node)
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
