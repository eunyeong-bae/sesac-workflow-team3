"""문서로 답할 근거가 없을 때 정해 둔 안내 문장을 돌려주는 노드입니다."""

from langchain_core.messages import AIMessage

from state import State

# design.md 5번에서 팀이 정한 문장입니다. 모델을 부르지 않고 그대로 보여 줍니다
FALLBACK_MESSAGE = (
    "수집한 문서에서 질문에 답할 근거를 찾지 못했습니다. "
    "법률 자문이 아닌 일반 안내입니다. "
    "정확한 판단은 고용노동부 고객상담센터에 문의하세요."
)


def fallback_node(state: State) -> dict:
    """근거를 찾지 못했다는 안내를 answer 와 messages 에 넣고 tools 와 sources 는 비웁니다."""
    # 도구를 부르지 않았고 찾은 출처도 없으므로 앞 질문의 값이 남지 않게 빈 목록으로 돌려줍니다
    return {
        "messages": [AIMessage(FALLBACK_MESSAGE)],
        "answer": FALLBACK_MESSAGE,
        "tools": [],
        "sources": [],
    }
