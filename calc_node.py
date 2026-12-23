"""질문에서 값을 뽑아 계산 도구를 부르고 결과를 설명하는 노드입니다."""

import re
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, AnyMessage, ToolMessage
from langchain_upstage import ChatUpstage
from langgraph.graph.state import CompiledStateGraph

from state import State
from tools import CALC_PREFIX, MIN_WAGE_2026, TOOL_NAMES, format_won, severance_pay, weekly_holiday_pay

BASE_DIR = Path(__file__).parent
ENV_PATH = BASE_DIR / ".env"
# 배포한 앱에는 .env 가 없고 Streamlit Secrets 가 환경 변수를 채웁니다
if ENV_PATH.exists():
    load_dotenv(ENV_PATH)

CALC_PROMPT = (BASE_DIR / "prompts" / "calc.md").read_text(encoding="utf-8")
DONE_MESSAGE = (BASE_DIR / "prompts" / "calc_done.md").read_text(encoding="utf-8").strip()  # 앞 계산 답 대신 모델에 보여 주는 글
CALC_MODEL = "solar-mini-4-5"  # 분류 노드(graph.py)와 같은 모델이라 비용과 속도가 가볍다. 도구 호출 품질은 실제 질문으로 확인한다. solar-pro3 는 지원이 끝났다
UPSTAGE_BASE_URL = "https://api.upstage.ai/v1"  # graph.py 가 이 모델로 실제 분류를 확인한 주소와 같게 맞춘다
HISTORY_COUNT = 7  # 이어 묻는 질문("그럼 시급이 ...이면?")을 읽도록 넘기는 최근 메시지 수
MAX_STEPS = 10  # recursion_limit 값. 모델 호출과 도구 실행이 각각 한 단계로 세어지고, 넘으면 오류로 보고 안내한다
ERROR_MESSAGE = "계산 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."
TOOL_ERROR_MESSAGE = "계산하지 않았습니다. 입력한 값을 이해하지 못했습니다. 시급, 시간, 금액을 숫자로 다시 알려 주세요."
AMOUNT_PATTERN = re.compile(r"(?:주휴수당|퇴직금) ([\d,]+원)")
MIN_WAGE_BASIS = "2026년 최저임금"  # 도구가 최저임금을 적용했을 때 결과에 적는 기준 문구
NO_ELIGIBILITY_PHRASE = "판단하지 않"  # 도구 결과의 "…자격은 판단하지 않습니다" 에서 따온 확인용 문구
UNTOOLED_MESSAGE = "금액은 계산 도구로만 구합니다. 시급(또는 월급)과 근무시간(또는 재직기간)을 한 번에 다시 알려 주세요."
AMOUNT_CLAIM = re.compile(r"(?:주휴수당|퇴직금)[^\n]{0,15}?\d[\d,]*\s*원")  # 도구 없이 금액을 말하는 문장 모양
ASSUMPTION_PHRASE = "가정"  # 도구가 월급 × 3, 90일, 1년 365일 같은 값을 가정했을 때 답에 남아야 하는 말
ATTENDANCE_PHRASE ="출근했다고 가정"  # 주휴수당 결과의 "정한 날을 모두 출근했다고 가정" 에서 따온 확인용 문구


def build_calc_agent() -> CompiledStateGraph:
    """계산 도구를 붙인 에이전트를 만듭니다."""
    llm = ChatUpstage(model=CALC_MODEL, base_url=UPSTAGE_BASE_URL, temperature=0, max_retries=1, timeout=30)
    return create_agent(llm, tools=[weekly_holiday_pay, severance_pay], system_prompt=CALC_PROMPT)


def called_tool_names(new_messages: list[AnyMessage]) -> list[str]:
    """이번 질문에서 모델이 요청해 실제로 실행된 도구 이름을 부른 순서대로 모읍니다."""
    # 요청만 하고 실행되지 않은 도구는 ToolMessage 가 없고, 인자 형식 오류(status 가 error)도 도구가 돌지 않았으므로 뺀다
    names = [m.name for m in new_messages if isinstance(m, ToolMessage) and m.name and m.status != "error"]
    return list(dict.fromkeys(names))


def collect_results(new_messages: list[AnyMessage]) -> list[tuple[str, str]]:
    """도구 결과를 (도구 이름, 글) 로 부른 순서대로 모으고 오류 결과는 고정 안내로 바꿉니다."""
    results: list[tuple[str, str]] = []
    for m in new_messages:
        if isinstance(m, ToolMessage) and m.name in TOOL_NAMES:
            # 인자 형식 오류는 영어 오류 글이 오므로 화면에 그대로 내보내지 않는다
            ok = m.status != "error" and isinstance(m.content, str)
            results.append((m.name, m.content if ok else TOOL_ERROR_MESSAGE))
    return results


def is_success(result: str) -> bool:
    """도구가 금액을 계산한 결과인지 알려 줍니다(되묻기와 15시간 미만 안내는 아닙니다)."""
    return result.startswith(CALC_PREFIX) and AMOUNT_PATTERN.search(result) is not None


def answer_keeps_result(answer: str, result: str) -> bool:
    """모델 답이 도구 결과의 금액, 적용한 기준, 가정을 모두 담았는지 알려 줍니다."""
    match = AMOUNT_PATTERN.search(result)
    # 앞이 숫자나 쉼표이면 다른 금액의 끝부분이다("0원"이 "10,320원" 안에 들어 있는 경우)
    has_amount = bool(match) and re.search(rf"(?<![\d,]){re.escape(match.group(1))}", answer) is not None
    has_basis = MIN_WAGE_BASIS not in result or (MIN_WAGE_BASIS in answer and format_won(MIN_WAGE_2026) in answer)
    has_notes = all(phrase in answer for phrase in required_phrases(result))
    return has_amount and has_basis and has_notes


def keep_tool_result(answer: str, new_messages: list[AnyMessage]) -> str:
    """모든 도구 결과가 답에 제대로 담겼을 때만 모델 설명을 쓰고 아니면 도구 결과를 씁니다."""
    # 숫자는 코드가 계산하므로 모델이 금액을 바꾸거나 기준과 가정을 빼먹은 답은 내보내지 않습니다
    results = collect_results(new_messages)
    if not results:
        # 앞 답을 흉내 내 도구 없이 금액이나 [도구] 표시를 쓴 답은 계산 근거가 없으므로 내보내지 않는다
        if CALC_PREFIX in answer or AMOUNT_CLAIM.search(answer):
            return UNTOOLED_MESSAGE
        return answer  # 도구를 부르지 않았으면 모델이 값을 묻거나 안내한 글이다
    successes = [text for _, text in results if is_success(text)]
    done_names = {name for name, text in results if is_success(text)}
    # 값을 다시 물은 뒤 같은 도구가 성공했으면 앞의 되묻기는 버리고, 끝내 성공하지 못한 도구는 마지막 결과를 쓴다
    last_failed = {name: text for name, text in results if not is_success(text)}
    failures = [text for name, text in last_failed.items() if name not in done_names]
    if not failures and all(answer_keeps_result(answer, r) for r in successes):
        # 금액, 기준, 가정이 맞는데 [도구] 표시만 빠졌으면 모델 설명을 버리지 않고 표시만 앞에 붙인다
        return answer if CALC_PREFIX in answer else f"{CALC_PREFIX} {answer}"
    return "\n\n".join(successes + failures)


def required_phrases(result: str) -> list[str]:
    """도구 결과에 따라 답에 반드시 남아야 하는 문구를 돌려줍니다."""
    phrases = [NO_ELIGIBILITY_PHRASE]  # 자격은 판단하지 않는다는 말
    if "주휴수당" in result:
        phrases.append(ATTENDANCE_PHRASE)  # 개근을 가정했다는 말
    if "가정했습니다" in result:
        phrases.append(ASSUMPTION_PHRASE)  # 월급이나 재직기간을 바꿔 가정한 값을 썼다는 말
    return phrases


def history_for_agent(messages: list[AnyMessage]) -> list[AnyMessage]:
    """앞의 계산 답(도구 결과를 옮긴 AI 글)을 '이미 답했다'는 글로 바꿔 모델에 보낼 대화를 만듭니다."""
    # 앞 계산 답이 그대로 보이면 모델이 그 모양을 따라 도구를 부르지 않고 금액을 직접 쓴다. 시급 같은 값은 사용자 글에 남아 있다
    # 답을 통째로 빼면 사용자 질문만 남아 모델이 앞 질문까지 다시 계산하므로, 답한 자리는 남기고 내용만 바꾼다
    return [
        AIMessage(DONE_MESSAGE)
        if isinstance(m, AIMessage) and isinstance(m.content, str) and (CALC_PREFIX in m.content or AMOUNT_CLAIM.search(m.content))
        else m
        for m in messages
    ]


def calc_node(state: State) -> dict:
    """계산 도구를 부른 결과를 설명해 answer 와 messages 에 넣고 부른 도구 이름을 tools 에 넣습니다."""
    history = history_for_agent(state["messages"][-HISTORY_COUNT:])
    try:
        result = build_calc_agent().invoke(
            {"messages": history}, {"recursion_limit": MAX_STEPS}
        )
    except Exception:
        # 접속 주소나 요청 내용이 포함될 수 있는 예외를 화면에 내보내지 않는다
        return {
            "messages": [AIMessage(ERROR_MESSAGE)],
            "answer": ERROR_MESSAGE,
            "tools": [],
            "sources": [],
        }

    new_messages = result["messages"][len(history):]
    content = new_messages[-1].content if new_messages else ""
    answer = keep_tool_result(content, new_messages) if isinstance(content, str) else ""
    answer = answer.strip() or ERROR_MESSAGE
    return {
        "messages": [AIMessage(answer)],
        "answer": answer,
        "tools": called_tool_names(new_messages),
        "sources": [],  # 계산 결과는 문서 출처가 아니라 [도구] 로 표시한다
    }
