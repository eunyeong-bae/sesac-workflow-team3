"""알바 근로 권리 도우미의 Streamlit 채팅 화면입니다."""

import base64
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import streamlit as st
from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph

from graph import build_graph

ERROR_ANSWER = "답을 만드는 중 문제가 생겼습니다. 잠시 후 다시 질문해 주세요."
ASSET_DIR = Path(__file__).parent / "assets"
# 근도 표정 프로필. 표정마다 쓰임이 정해져 있어(프로필 시트) 상황에 맞는 것만 연결한다
FACE_BASIC = str(ASSET_DIR / "geundo_basic.png")  # 기본형: 상담을 시작할 때(인사말), 답을 기다릴 때
FACE_ASK = str(ASSET_DIR / "geundo_ask.png")  # 물음표: 더 물어볼 때, 근거를 못 찾았을 때
FACE_IDEA = str(ASSET_DIR / "geundo_idea.png")  # 전구: 근거를 찾았을 때
FACE_TALK = str(ASSET_DIR / "geundo_talk.png")  # 말하기: 답을 설명할 때
FACE_OOPS = str(ASSET_DIR / "geundo_oops.png")  # 당황: 오류가 생겼을 때
USER_AVATAR = str(ASSET_DIR / "worker.svg")  # 묻는 쪽(오른쪽) 노동자 프로필
TAB_ICON = str(ASSET_DIR / "Geundo_face.png")  # 브라우저 탭 아이콘. 작게 보여도 알아보도록 얼굴만 자른 그림
# 시연 질문: 문서 2, 계산 2, 도구로 계산할 수 없는 금액 1, 문서에 없는 질문 1
EXAMPLES = [
    "근로계약서 사본 받을 수 있어?",
    "알바도 주휴수당을 받을 수 있나요?",
    "시급 1만 2천 원에 주 20시간이면 주휴수당 얼마야?",
    "월급 200만 원 받고 2년 일했는데 퇴직금 얼마야?",
    "연차수당은 얼마야?",
    "우리 사장님 신고하면 이길까?",
]
KST = timezone(timedelta(hours=9))  # 배포한 서버는 UTC 라서 한국 시각으로 맞춘다
# 대화가 없는 첫 화면은 Streamlit 이 채팅 화면처럼 맨 아래로 내려 버려 제목이 가려지므로 맨 위로 되돌린다
SCROLL_TOP_SCRIPT = """<script>
(() => {
    const doc = window.parent.document;
    const box = doc.querySelector('[data-testid="stAppScrollToBottomContainer"]');
    // Streamlit 이 내용이 바뀔 때마다 아래로 내리므로, 사용자가 손대기 전까지 계속 맨 위로 되돌린다
    // 화면을 다시 그릴 때 같은 변수 이름이 겹치지 않게 함수 안에 가둔다
    const timer = setInterval(() => box && box.scrollTo(0, 0), 50);
    const stop = () => clearInterval(timer);
    for (const name of ['wheel', 'touchstart', 'keydown', 'mousedown']) doc.addEventListener(name, stop, { once: true });
})();
</script>"""
INPUT_HINT = "예) 시급 1만 2천 원에 주 20시간이면 주휴수당 얼마야?"


# 고용노동부 안내 페이지처럼 파란 띠 머리, 흰 카드, 회색 안내 상자 모양으로 바꾸는 스타일입니다
PAGE_STYLE = """
<style>
/* 제목용 G마켓 산스 굵은체(누구나 상업적으로 쓸 수 있는 글꼴). 불러오지 못하면 기본 글꼴로 바뀐다 */
@font-face {
    font-family: 'GmarketSansBold'; font-weight: 700; font-display: swap;
    src: url('https://cdn.jsdelivr.net/gh/projectnoonnu/noonfonts_2001@1.1/GmarketSansBold.woff') format('woff');
}
.app-band .brand { font-family: 'GmarketSansBold', sans-serif; font-size: 1.2rem; font-weight: 700; letter-spacing: 0; }
[data-testid="stAppViewContainer"], [data-testid="stApp"] { background: #eef1ff; }
[data-testid="stHeader"] { display: none; }
/* 입력창 뒤를 불투명한 띠로 두지 않고, 위쪽으로 갈수록 투명해지는 그라데이션으로 두어 글이 부드럽게 사라지게 한다 */
[data-testid="stBottom"] > div { background: transparent; position: relative; }
[data-testid="stBottom"] > div::before {
    content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 8.5rem; z-index: -1; pointer-events: none;
    background: linear-gradient(to top, #eef1ff 0%, #eef1ff 42%, rgba(238, 241, 255, 0) 100%);
}
[data-testid="stMainBlockContainer"] {
    max-width: 760px; margin: 1.5rem auto 8rem; padding: 0 2rem 3rem; position: relative;
    background: #fff; border-radius: 16px; overflow: clip; flex-shrink: 0; box-shadow: 0 6px 28px rgba(40, 70, 190, .10);
}
/* 머리 고정: overflow 가 hidden 이면 고정이 풀려서 clip 으로 모서리만 자른다 */
/* 고정은 키 상자를 감싼 바깥 요소에 걸어야 먹는다(안쪽 상자는 바깥 요소 높이 안에서만 움직인다) */
[data-testid="stLayoutWrapper"]:has(> .st-key-top) { position: sticky; top: 0; z-index: 60; margin: 0 -2rem; padding: 0 2rem; width: calc(100% + 4rem); max-width: none; box-sizing: border-box; background: #fff; }
.st-key-top { gap: 0; position: relative; }
/* 마크다운 요소의 기본 음수 아래 여백이 제목 아래 16px 를 고정 상자 밖으로 밀어내 글이 비쳐 보이므로 없앤다 */
.st-key-top [data-testid="stMarkdownContainer"], .st-key-top [data-testid="stElementContainer"] { margin-bottom: 0; }
.st-key-top .section-title { margin-bottom: 0; padding-bottom: 0.9rem; }
.app-band {
    margin: 0 -2rem 0.6rem; padding: 0 2rem; height: 3.6rem; display: flex; align-items: center; color: #fff;
    font-size: 1rem; font-weight: 700; letter-spacing: -0.01em; background: linear-gradient(90deg, #2a4fc7, #3c63da);
}
/* 맨 앞 아이콘, 오른쪽에 이름(크게)과 부제(작은 회색)를 위아래로 쌓는다 */
.title-icon { width: 2.8rem; height: 2.8rem; flex-shrink: 0; }
.title-text { display: flex; flex-direction: column; line-height: 1.25; }
.title-name { font-size: 1.35rem; font-weight: 800; color: #1b2335; }
.title-sub { font-size: 0.82rem; font-weight: 500; color: #7b8394; margin-top: 0.15rem; }
.section-title { display: flex; align-items: center; gap: 0.8rem; margin: 0.6rem 0 1.2rem; padding-bottom: 0.7rem; border-bottom: 1px solid #d9dde8; font-size: 1.3rem; font-weight: 800; color: #1b2335; }
[data-testid="stChatMessage"] {
    width: 100%; max-width: 100%; margin: 0 0 0.4rem 0; padding: 0.4rem 0; gap: 0.8rem; align-items: flex-start; background: transparent;
}
[data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li { font-size: 0.95rem; line-height: 1.75; color: #2b3345; }
/* 근도 표정이 작게 보이지 않도록 프로필 이미지를 키운다 */
[data-testid="stChatMessage"] img { border-radius: 50%; }
[data-testid="stChatMessageAvatarImage"] { width: 2.7rem; height: 2.7rem; }
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) {
    width: fit-content; max-width: 85%; margin: 0.4rem 0 0 auto; padding: 0.7rem 1.2rem 0.7rem 1rem;
    flex-direction: row-reverse; background: #eef1fb; border-radius: 22px; align-items: center;
}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) p { color: #1b2335; margin: 0; }
.msg-time { margin: 0.25rem 0.3rem 1.2rem 0; text-align: right; font-size: 0.72rem; color: #8a93a6; }
.day-divider { margin: 0.4rem 0 0.8rem; text-align: center; font-size: 0.72rem; color: #8a93a6; }
.stButton > button { border: 0; color: #2a4fc7; background: #eef2ff; border-radius: 10px; font-weight: 600; padding: 0.55rem 1rem; transition: background .15s, color .15s; }
.stButton > button:hover, .stButton > button:focus-visible { background: #2a4fc7; color: #fff; }
.stButton > button:active { background: #1f3da0; color: #fff; }
.stButton > button:focus:not(:active) { border-color: #2a4fc7; box-shadow: 0 0 0 2px rgba(42, 79, 199, .25); }
.st-key-examples .stButton > button {
    width: 100%; justify-content: flex-start; text-align: left; background: #eef1fb; color: #1b2335; font-weight: 500;
    border: 0; border-radius: 22px; padding: 0.75rem 0.9rem; margin-bottom: 0.3rem;
}
/* 가장 긴 추천 질문이 760px 카드의 한 칸(340px) 안에 한 줄로 들어가도록 글자와 안쪽 여백을 줄인다 */
.st-key-examples .stButton > button p { white-space: normal; overflow: visible; text-overflow: clip; line-height: 1.4; font-size: 0.86rem; }
.st-key-examples .stButton > button:hover { background: #2a4fc7; color: #fff; }
.st-key-examples .stButton > button:active { background: #1f3da0; color: #fff; }
.st-key-examples .stButton > button > div, .st-key-examples .stButton > button [data-testid="stMarkdownContainer"] { justify-content: flex-start; text-align: left; width: 100%; }
[data-testid="stBottomBlockContainer"] { max-width: 760px; padding: 0 2rem 1.6rem; }
[data-testid="stChatInput"] { border: 0; border-radius: 999px; background: transparent; box-shadow: none; }
[data-testid="stChatInput"] > div {
    background: #fff; border: 1px solid #d5dbec; border-radius: 999px; padding: 0.55rem 0.6rem 0.55rem 1.5rem;
    box-shadow: 0 6px 22px rgba(42, 79, 199, .12); transition: border-color .15s, box-shadow .15s;
}
[data-testid="stChatInput"] > div:focus-within { border-color: #2a4fc7; box-shadow: 0 6px 22px rgba(42, 79, 199, .2), 0 0 0 3px rgba(42, 79, 199, .12); }
[data-testid="stChatInput"] textarea { font-size: 0.95rem; color: #1b2335; background: transparent; }
[data-testid="stChatInput"] textarea::placeholder { color: #98a1b5; }
[data-testid="stChatInput"] button { background: #2a4fc7; color: #fff; border-radius: 50%; width: 2.4rem; height: 2.4rem; }
[data-testid="stChatInput"] button:hover { background: #1f3da0; }
[data-testid="stChatInput"] button:disabled { background: #c9d2ef; color: #fff; }
[data-testid="stSpinner"] i, [data-testid="stSpinner"] svg { color: #2a4fc7; border-top-color: #2a4fc7; }
::selection { background: rgba(42, 79, 199, .22); }
[data-testid="stCaptionContainer"] { color: #7b8394; font-size: 0.8rem; }
.notes { margin-bottom: 0.6rem; }  /* 마크다운 요소의 기본 아래쪽 -1rem 을 상쇄하고 11px 안팎으로 맞춘다 */
.notes p { margin: 0; font-size: 0.8rem; line-height: 1.5; color: #7b8394; }
.notes p + p { margin-top: 0.5rem; }
/* 띠와 같은 높이의 줄을 만들어 버튼을 세로 가운데에 둔다 */
.st-key-new_chat { position: absolute; top: 0; right: 1.4rem; height: 3.6rem; width: auto; z-index: 100; display: flex; align-items: center; }
.st-key-new_chat button { background: transparent; color: #fff; border: 1.5px solid #fff; box-shadow: none; border-radius: 999px; padding: 0.25rem 0.9rem 0.25rem 0.7rem; min-height: 0; height: 2.1rem; font-size: 0.82rem; font-weight: 600; gap: 0.2rem; }
.st-key-new_chat button:hover, .st-key-new_chat button:focus-visible { background: #fff; color: #2a4fc7; border-color: #fff; }
.st-key-new_chat button:active { background: #dfe6ff; color: #1f3da0; border-color: #dfe6ff; }
[data-testid="stBottomBlockContainer"]::after { content: "__NOTICE__"; display: block; margin-top: 0.55rem; text-align: center; font-size: 0.72rem; color: #8a93a6; }
</style>
"""
HEADER_HTML = '<div class="app-band"><span class="brand">근도 AI</span></div>'
# 제목 옆에 넣는 근도 기본 표정. 글 속에는 파일 경로를 쓸 수 없어 이미지를 글자로 바꿔 직접 넣는다
FACE_DATA = base64.b64encode((ASSET_DIR / "geundo_basic.png").read_bytes()).decode()
TITLE_HTML = (
    f'<div class="section-title"><img class="title-icon" src="data:image/png;base64,{FACE_DATA}" alt="">'
    '<div class="title-text"><span class="title-name">근도</span>'
    '<span class="title-sub">AI 근로 권리 도우미</span></div></div>'
)
SOURCES_LINE = "근거 문서: 근로계약서, 휴게 휴가, 단시간근로자, 근로청소년, 최저임금, 임금체불, 계속근로기간, 퇴직금, 주휴수당(고용노동부)"
NOTICE_LINE = "※ 법률 자문이 아닌 일반 안내이며 정확한 판단은 고용노동부 고객상담센터에 문의하세요."
NEW_CHAT_LABEL = "새 상담"
EXAMPLE_ICON = ":material/help:"
# 공식 챗봇처럼 봇이 먼저 하는 말입니다. 할 수 있는 일과 하지 않는 일을 함께 밝힌다
GREETING = (
    "안녕하세요. 알바 근로 권리 도우미 근도예요!\n\n"
    "근로계약서, 최저임금, 휴게 휴가 같은 근로 조건은 수집한 문서에서 찾아 안내하고,  \n"  # 줄 끝 공백 둘은 마크다운 줄바꿈
    "주휴수당과 퇴직금은 금액을 계산해 드려요.  \n"
    "개인 사건의 결과나 수급 자격은 판단하지 않아요.\n\n"
    "아래 질문으로 시작해 보세요."
)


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


def show_question(question: str, asked_at: datetime, previous: datetime | None) -> None:
    """질문을 오른쪽 말풍선으로 보여 주고 그 아래에 물은 시각을 적습니다. 앞 질문과 날짜가 다르면 위에 날짜 구분선을 넣습니다."""
    if previous is not None and previous.date() != asked_at.date():
        st.markdown(f'<div class="day-divider">{date_text(asked_at)}</div>', unsafe_allow_html=True)
    with st.chat_message("user", avatar=USER_AVATAR):
        st.markdown(question)
    st.markdown(f'<div class="msg-time">{time_text(asked_at)}</div>', unsafe_allow_html=True)


def time_text(moment: datetime) -> str:
    """시각을 '오전 10:13' 모양의 글로 만듭니다."""
    return f"{'오전' if moment.hour < 12 else '오후'} {moment.hour % 12 or 12}:{moment.minute:02d}"


def date_text(moment: datetime) -> str:
    """날짜를 '2026년 12월 24일 목요일' 모양의 글로 만듭니다."""
    weekday = "월화수목금토일"[moment.weekday()]
    return f"{moment.year}년 {moment.month}월 {moment.day}일 {weekday}요일"


def face_for(result: dict) -> str:
    """답의 종류에 맞는 근도 표정 이미지 경로를 고릅니다."""
    answer, path = result["answer"], result["path"]
    if answer == ERROR_ANSWER or "오류가 발생" in answer:
        return FACE_OOPS
    if "fallback" in path:
        return FACE_ASK
    if "calc" in path:
        # 금액이 나온 답은 설명하는 표정, 값을 더 물어보는 답은 물음표
        return FACE_TALK if "[도구]" in answer else FACE_ASK
    return FACE_IDEA if result["sources"] else FACE_TALK


def show_result(result: dict) -> None:
    """답과 그 아래에 근거 목록, 지난 노드, 호출한 도구를 보여 줍니다."""
    # 한 묶음으로 그리면 다음 실행에서 이 자리가 질문 말풍선으로 바뀔 때 앞 답의 줄들이 같이 사라집니다.
    # 묶지 않으면 답을 기다리는 동안 앞 답의 지난 노드 줄이 새 질문 말풍선 안에 흐리게 남습니다
    with st.container():
        # "15~20시간"처럼 물결표가 두 번 나오면 마크다운이 취소선으로 바꿉니다
        st.markdown(result["answer"].replace("~", r"\~"))
        if result["sources"]:
            lines = [f"- 근거: {source['doc']} [쪽 {source['page']}]" for source in result["sources"]]
            st.markdown("\n".join(lines))
        st.caption(f"지난 노드: {' → '.join(result['path']) or '없음'}")
        st.caption(f"호출한 도구: {', '.join(result['tools']) or '없음'}")


def main() -> None:
    """채팅 화면을 그리고 새 질문을 처리합니다."""
    st.set_page_config(page_title="근도 AI", page_icon=TAB_ICON)
    if "thread_id" not in st.session_state:
        start_chat()

    # 띠, 제목, 새 상담 버튼을 한 상자에 담아 스크롤해도 맨 위에 고정한다
    with st.container(key="top"):
        st.markdown(PAGE_STYLE.replace("__NOTICE__", NOTICE_LINE) + HEADER_HTML + TITLE_HTML, unsafe_allow_html=True)
        st.button(NEW_CHAT_LABEL, on_click=start_chat, key="new_chat", icon=":material/add:")
    st.markdown(f'<div class="notes"><p>{SOURCES_LINE}</p></div>', unsafe_allow_html=True)
    question = st.chat_input(INPUT_HINT)
    with st.chat_message("assistant", avatar=FACE_BASIC):
        st.markdown(GREETING)
    # 자리를 먼저 잡아 두면 예시를 누른 뒤 답을 기다리는 동안 버튼을 지울 수 있습니다
    example_area = st.empty()
    if not st.session_state.turns and not question:
        with example_area.container(key="examples"):
            for left, right in zip(EXAMPLES[::2], EXAMPLES[1::2]):
                for column, example in zip(st.columns(2), (left, right)):
                    if column.button(example, icon=EXAMPLE_ICON, width="stretch"):
                        question = example
    if question:
        example_area.empty()

    if not st.session_state.turns and not question:
        st.html(SCROLL_TOP_SCRIPT, unsafe_allow_javascript=True)
    previous = None
    for turn in st.session_state.turns:
        show_question(turn["question"], turn["asked_at"], previous)
        previous = turn["asked_at"]
        with st.chat_message("assistant", avatar=face_for(turn["result"])):
            show_result(turn["result"])

    if question:
        asked_at = datetime.now(KST)
        show_question(question, asked_at, previous)
        waiting = st.empty()
        with waiting.container():
            with st.chat_message("assistant", avatar=FACE_BASIC):
                with st.spinner("답을 찾는 중입니다"):
                    result = ask_graph(question)
        waiting.empty()
        with st.chat_message("assistant", avatar=face_for(result)):
            show_result(result)
        st.session_state.turns.append({"question": question, "result": result, "asked_at": asked_at})


if __name__ == "__main__":
    main()
