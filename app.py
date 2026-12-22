"""알바·근로 권리 도우미의 Streamlit 채팅 화면입니다."""

import logging
from uuid import uuid4

import streamlit as st
from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph

from graph import build_graph

ERROR_ANSWER = "답을 만드는 중 문제가 생겼습니다. 잠시 후 다시 질문해 주세요."
EXAMPLES = [
    "알바도 주휴수당을 받을 수 있어?",
    "시급 1만 2천 원에 주 20시간이면 주휴수당 얼마야?",
]


@st.cache_resource
def load_graph() -> CompiledStateGraph:
    """그래프를 한 번만 만들어 모든 세션이 함께 씁니다."""
    # 화면은 입력마다 다시 실행됩니다. 그때마다 새로 만들면 체크포인터의 대화가 사라집니다
    return build_graph()


def start_chat() -> None:
    """새 thread_id 를 만들고 화면의 대화를 비웁니다."""
    st.session_state.thread_id = str(uuid4())
    st.session_state.turns = []


def ask_graph(question: str) -> dict:
    """질문을 그래프에 넣고 답, 근거, 도구, 지난 노드를 모아 돌려줍니다."""
    graph = load_graph()
    config = {"configurable": {"thread_id": st.session_state.thread_id}}
    path = []
    try:
        # updates 방식은 노드가 끝날 때마다 노드 이름을 알려 주므로 실제로 지난 순서를 알 수 있습니다
        for update in graph.stream(
            {"messages": [HumanMessage(question)]}, config, stream_mode="updates"
        ):
            path.extend(update)
        values = graph.get_state(config).values
    except Exception:
        # 예외 글에 접속 주소 같은 값이 섞일 수 있어 화면에는 정해 둔 문장만 보여 줍니다
        logging.exception("그래프 실행 실패")
        return {"answer": ERROR_ANSWER, "sources": [], "tools": [], "path": path}
    return {
        "answer": values["answer"],
        "sources": values["sources"],
        "tools": values["tools"],
        "path": path,
    }


def show_result(result: dict) -> None:
    """답과 그 아래에 근거 목록, 지난 노드, 호출한 도구를 보여 줍니다."""
    # "15~20시간"처럼 물결표가 두 번 나오면 마크다운이 취소선으로 바꿉니다
    st.markdown(result["answer"].replace("~", r"\~"))
    if result["sources"]:
        lines = [f"- 근거: {source['doc']} [쪽 {source['page']}]" for source in result["sources"]]
        st.markdown("\n".join(lines))
    st.caption(f"지난 노드: {' → '.join(result['path']) or '없음'}")
    st.caption(f"호출한 도구: {', '.join(result['tools']) or '없음'}")


def main() -> None:
    """채팅 화면을 그리고 새 질문을 처리합니다."""
    st.set_page_config(page_title="알바·근로 권리 도우미", page_icon="💼")
    if "thread_id" not in st.session_state:
        start_chat()

    st.title("알바·근로 권리 도우미")
    st.caption("근로 조건을 문서에서 찾아 답하고 주휴수당과 퇴직금을 계산합니다. 법률 자문이 아닌 일반 안내입니다.")
    st.sidebar.button("새 대화 시작", on_click=start_chat, width="stretch")

    question = st.chat_input("근로 조건이나 수당을 물어보세요")
    # 자리를 먼저 잡아 두면 예시를 누른 뒤 답을 기다리는 동안 버튼을 지울 수 있습니다
    example_area = st.empty()
    if not st.session_state.turns and not question:
        with example_area.container():
            for example in EXAMPLES:
                if st.button(example):
                    question = example
    if question:
        example_area.empty()

    for turn in st.session_state.turns:
        with st.chat_message("user"):
            st.markdown(turn["question"])
        with st.chat_message("assistant"):
            show_result(turn["result"])

    if question:
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("답을 찾는 중입니다"):
                result = ask_graph(question)
            show_result(result)
        st.session_state.turns.append({"question": question, "result": result})


if __name__ == "__main__":
    main()
