"""그래프의 노드끼리 주고받는 State 를 정의합니다."""

from typing import Annotated, Literal, TypedDict

from langgraph.graph.message import add_messages

Route = Literal["law", "calc", "out_of_scope"]


class State(TypedDict):
    """노드는 이 가운데 바뀐 키만 dict 로 돌려줍니다."""

    messages: Annotated[list, add_messages]  # 대화 기록. 돌려준 메시지는 덮어쓰지 않고 뒤에 더해집니다
    route: Route  # classify 가 채웁니다
    question: str  # classify 가 채웁니다: 앞 대화 없이도 뜻이 통하게 다시 쓴 마지막 질문
    sources: list[dict]  # rag 가 채웁니다: [{"doc": "문서 이름", "page": 12}]
    tools: list[str]  # 도구를 쓴 노드가 채웁니다: 이번 질문에서 실제로 호출한 도구 이름
    answer: str  # 화면에 보여 줄 이번 질문의 최종 답
