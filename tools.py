"""계산 노드가 쓰는 팀 도구를 모아 둔 파일입니다."""

from decimal import Decimal
from fractions import Fraction
from math import floor, isfinite
from pathlib import Path
from typing import Annotated

from langchain_core.tools import tool
from pydantic import Field

PROMPT_DIR = Path(__file__).parent / "prompts"
# 모델이 도구를 고를 때 읽는 설명은 프롬프트 글이라 prompts 폴더의 .md 파일에서 읽는다
WEEKLY_TOOL_DESCRIPTION = (PROMPT_DIR / "weekly_tool.md").read_text(encoding="utf-8").strip()
SEVERANCE_TOOL_DESCRIPTION = (PROMPT_DIR / "severance_tool.md").read_text(encoding="utf-8").strip()

WEEKLY_TOOL_NAME = "weekly_holiday_pay"
SEVERANCE_TOOL_NAME = "severance_pay"
TOOL_NAMES = (WEEKLY_TOOL_NAME, SEVERANCE_TOOL_NAME)
CALC_PREFIX = "[도구]"  # 답을 만드는 노드가 이 표시를 보고 "도구 결과"임을 밝힌다
MIN_WAGE_2026 = 10_320  # 2026년 적용 최저임금 시간급(원). 해마다 바뀌므로 연도가 바뀌면 고치고 고시와 대조한다
MAX_HOLIDAY_HOURS = 8  # 주휴시간(시간)의 상한. 주 40시간 이상 일해도 8시간까지만 인정한다
FULL_WEEK_HOURS = 40  # 주휴시간 식 (주 근무시간 ÷ 40) × 8 의 기준 주 근무시간. 고용노동부 안내의 식이다
MIN_WEEKLY_HOURS = 15  # 이 미만이면 안내 기준상 주휴수당 대상이 아니다
MAX_WEEK_HOURS = 168  # 1주일의 시간 수. 넘으면 입력 오류로 본다
THREE_MONTH_DAYS = range(89, 93)  # 이어진 3개월의 달력상 총 일수(89~92일). 벗어나면 입력 오류로 본다
SEVERANCE_BASE_DAYS = 30  # 퇴직금 식의 30일분. severance.pdf 1쪽 계산 예제의 기본식
YEAR_DAYS = 365
MONTH_DAYS = 30  # 재직기간을 년·개월로 말했을 때 1개월을 바꾸는 일수. 문서에 없는 가정이라 답에 밝힌다
MONTHS_PER_YEAR = 12  # 개월로만 말한 재직기간을 년으로 묶는 단위. 묶지 않으면 12개월이 360일이 되어 1년 미만으로 걸린다
ASSUMED_PERIOD_DAYS = 90  # 월급만 말했을 때 가정하는 3개월의 일수
CONSULT_NOTE = "정확한 판단은 고용노동부 고객상담센터에 문의하세요."
WEEKLY_NOTE = "정한 날을 모두 출근했다고 가정한 계산이며, 금액만 구할 뿐 개인별 자격은 판단하지 않습니다. " + CONSULT_NOTE
SEVERANCE_NOTE = "이 계산은 금액만 구하며, 개인별 자격과 산입 항목은 판단하지 않습니다. " + CONSULT_NOTE
MIN_SERVICE_DAYS = 365  # 퇴직금은 계속근로기간이 1년 이상일 때 대상이라는 안내 기준


def format_won(amount: int) -> str:
    """원 단위 금액을 천 단위 쉼표를 넣어 글로 만듭니다."""
    return f"{amount:,}원"


def format_number(value: Decimal) -> str:
    """시간 같은 소수를 불필요한 0 없이 글로 만듭니다."""
    return format(value.normalize(), "f")


def format_daily(daily: Fraction) -> str:
    """1일 임금을 원 단위로 쓰고, 나누어떨어지지 않으면 소수 둘째 자리까지 약값으로 씁니다."""
    if daily.denominator == 1:
        return format_won(int(daily))
    return f"약 {Decimal(daily.numerator) / Decimal(daily.denominator):,.2f}원"


def ask_for_inputs(missing: list[str]) -> str:
    """계산하지 않고 필요한 값을 다시 묻는 글을 만듭니다."""
    return "계산하지 않았습니다. 다음 값을 알려 주세요: " + " / ".join(missing)


def is_bad_number(value: float | int, low: float, high: float, low_open: bool = False) -> bool:
    """숫자가 아니거나 범위를 벗어났는지 알려 줍니다(low_open 이면 low 는 포함하지 않습니다)."""
    if isinstance(value, bool) or not isfinite(value):
        return True
    return not (low < value if low_open else low <= value) or value > high


@tool(description=WEEKLY_TOOL_DESCRIPTION)
def weekly_holiday_pay(
    hourly_wage: Annotated[
        int | None, Field(description="시급(원, 양의 정수). 사용자가 말하지 않았으면 비워 둔다")
    ] = None,
    weekly_hours: Annotated[
        float | None,
        Field(description="주 근무시간(시간, 1주일에 일하기로 정한 시간). 사용자가 말하지 않았으면 비워 둔다"),
    ] = None,
    holiday_hours: Annotated[
        float | None,
        Field(description="주휴시간(시간, 0 이상 8 이하). 사용자가 직접 말했을 때만 넣고, 주 근무시간에서 짐작하지 않는다"),
    ] = None,
    use_min_wage_2026: Annotated[
        bool,
        Field(description="시급을 따로 말하지 않고 2026년 최저임금 기준 계산을 분명히 요청했을 때만 true"),
    ] = False,
) -> str:
    """시급과 주 근무시간 또는 주휴시간으로 주휴수당 금액을 계산하며 주 15시간 미만이면 계산하지 않고 안내만 합니다."""
    missing: list[str] = []
    used_min_wage = False

    if hourly_wage is None and use_min_wage_2026:
        hourly_wage = MIN_WAGE_2026
        used_min_wage = True
    if hourly_wage is None:
        missing.append("시급(원). 2026년 최저임금 기준으로 계산하려면 그렇게 말씀해 주세요")
    elif isinstance(hourly_wage, bool) or hourly_wage <= 0:
        missing.append("시급(원)은 0보다 큰 정수여야 합니다")

    if weekly_hours is None and holiday_hours is None:
        missing.append(f"주 근무시간(1주일에 일하기로 정한 시간) 또는 주휴시간(0~{MAX_HOLIDAY_HOURS}시간)")
    if weekly_hours is not None and is_bad_number(weekly_hours, 0, MAX_WEEK_HOURS, low_open=True):
        missing.append(f"주 근무시간은 0보다 크고 {MAX_WEEK_HOURS}시간 이하여야 합니다")
    if holiday_hours is not None and is_bad_number(holiday_hours, 0, MAX_HOLIDAY_HOURS):
        missing.append(f"주휴시간은 0~{MAX_HOLIDAY_HOURS}시간 사이여야 합니다")
    if missing:
        return ask_for_inputs(missing)

    lines: list[str] = []
    capped = False
    if weekly_hours is not None:
        if weekly_hours < MIN_WEEKLY_HOURS:
            return (
                f"{CALC_PREFIX} 계산하지 않았습니다. 고용노동부 안내 기준으로는 주 평균 {MIN_WEEKLY_HOURS}시간 이상 일해야 "
                f"주휴수당 대상인데 주 근무시간이 {format_number(Decimal(str(weekly_hours)))}시간이라 "
                f"안내 기준상 대상이 아닙니다. 개인별 자격은 판단하지 않는 일반 안내입니다. {CONSULT_NOTE}"
            )
        # float 로 계산하면 오차가 생기므로 입력 글자 그대로 Decimal 로 계산한다. 40으로 나누어도 소수가 끝나므로 정확하다
        raw = Decimal(str(weekly_hours)) * MAX_HOLIDAY_HOURS / FULL_WEEK_HOURS
        hours = min(raw, Decimal(MAX_HOLIDAY_HOURS))
        capped = raw > MAX_HOLIDAY_HOURS
        if holiday_hours is not None and Decimal(str(holiday_hours)) != hours:
            return ask_for_inputs([
                f"주 근무시간 {format_number(Decimal(str(weekly_hours)))}시간이면 주휴시간은 {format_number(hours)}시간인데 "
                f"말씀하신 주휴시간 {format_number(Decimal(str(holiday_hours)))}시간과 다릅니다. 어느 쪽이 맞는지 알려 주세요"
            ])
        lines.append(
            f"- 주 근무시간 {format_number(Decimal(str(weekly_hours)))}시간을 (주 근무시간 ÷ {FULL_WEEK_HOURS}) × "
            f"{MAX_HOLIDAY_HOURS}시간으로 바꿔 주휴시간 {format_number(hours)}시간으로 계산했습니다"
            + (f"({MAX_HOLIDAY_HOURS}시간을 넘어 {MAX_HOLIDAY_HOURS}시간으로 했습니다)" if capped else "")
        )
    else:
        hours = Decimal(str(holiday_hours))
        lines.append(f"- 주휴시간만 말씀하셔서 주 {MIN_WEEKLY_HOURS}시간 이상인지는 확인하지 못했습니다")

    exact = Decimal(hourly_wage) * hours
    amount = int(exact)  # 양수이므로 int 로 바꾸면 원 미만이 버려진다
    head = [
        f"{CALC_PREFIX} 주휴수당 {format_won(amount)}",
        f"- 계산식: 시급 {format_won(hourly_wage)} × 주휴시간 {format_number(hours)}시간",
    ]
    if used_min_wage:
        head.append(f"- 기준: 시급을 따로 받지 않아 2026년 최저임금 시간급 {format_won(MIN_WAGE_2026)}을 적용했습니다")
    if exact != amount:
        lines.append("- 원 미만은 버렸습니다")
    lines.append(f"- {WEEKLY_NOTE}")
    return "\n".join(head + lines)


@tool(description=SEVERANCE_TOOL_DESCRIPTION)
def severance_pay(
    three_month_wage: Annotated[
        int | None,
        Field(description="퇴직일 이전 3개월간 받은 임금 총액(원, 양의 정수). 사용자가 총액을 말했을 때만 넣고 월급에서 짐작하지 않는다"),
    ] = None,
    period_days: Annotated[
        int | None,
        Field(description="그 3개월의 총 일수(일, 89 이상 92 이하). 사용자가 말했을 때만 넣는다"),
    ] = None,
    monthly_wage: Annotated[
        int | None,
        Field(description="월급(원, 양의 정수). 3개월 임금 총액을 말하지 않고 월급만 말했을 때 넣는다"),
    ] = None,
    service_days: Annotated[
        int | None, Field(description="재직일수(일, 양의 정수). 사용자가 일수로 말했을 때만 넣는다")
    ] = None,
    service_years: Annotated[
        int | None, Field(description="재직 년수. \"2년\", \"1년 6개월\"처럼 년으로 말한 만큼만 넣는다(각각 2, 1). 개월로만 말했으면 비워 둔다. 일수로 바꾸지 않는다")
    ] = None,
    service_months: Annotated[
        int | None, Field(description="재직 개월수. 년과 함께 말했으면 년을 뺀 나머지 개월수(\"1년 6개월\"이면 6), 개월로만 말했으면 그 개월수(\"18개월\"이면 18)를 넣는다. \"2년\"처럼 년만 말했으면 비워 둔다. 년을 개월로 바꿔 넣지 않는다")
    ] = None,
    daily_ordinary_wage: Annotated[
        int | None, Field(description="1일 통상임금(원). 사용자가 말했을 때만 넣는다")
    ] = None,
) -> str:
    """임금과 재직기간으로 퇴직금 금액을 계산하며 재직기간이 1년 미만이면 계산하지 않고 안내만 합니다."""
    missing: list[str] = []
    for name, value in (
        ("3개월 임금 총액(원)", three_month_wage),
        ("월급(원)", monthly_wage),
        ("재직일수(일)", service_days),
        ("1일 통상임금(원)", daily_ordinary_wage),
    ):
        if value is not None and (isinstance(value, bool) or value <= 0):
            missing.append(f"{name}은 0보다 큰 정수여야 합니다")
    for name, value in (("재직 년수", service_years), ("재직 개월수", service_months)):
        if value is not None and (isinstance(value, bool) or value < 0):
            missing.append(f"{name}는 0 이상이어야 합니다")
    if period_days is not None and (isinstance(period_days, bool) or period_days not in THREE_MONTH_DAYS):
        missing.append(f"3개월의 총 일수는 {THREE_MONTH_DAYS.start}~{THREE_MONTH_DAYS.stop - 1}일이어야 합니다")

    # 임금: 총액을 말했으면 그 값을 쓰고, 월급만 말했을 때만 월급 × 3, 90일로 가정한다
    assumptions: list[str] = []
    wage_total = three_month_wage
    days_in_period = period_days
    if three_month_wage is not None:
        if period_days is None:
            missing.append(f"그 3개월의 총 일수({THREE_MONTH_DAYS.start}~{THREE_MONTH_DAYS.stop - 1}일)")
    elif monthly_wage is not None:
        if not missing:
            wage_total = monthly_wage * 3
            days_in_period = period_days or ASSUMED_PERIOD_DAYS
            assumptions.append(
                f"월급 {format_won(monthly_wage)}으로 3개월 임금 총액을 {format_won(monthly_wage)} × 3 = "
                f"{format_won(wage_total)}, 그 기간을 {days_in_period}일로 가정했습니다"
            )
    else:
        missing.append("월급(원) 또는 퇴직일 이전 3개월간 받은 임금 총액(원)과 그 기간 일수")

    # 재직기간: 일수로 말했으면 그대로, 년·개월로 말했으면 1년 365일, 1개월 30일로 바꾼다
    has_period = service_years is not None or service_months is not None
    period_years, period_months = service_years or 0, service_months or 0
    bundled_months = 0  # 개월로만 말해 년으로 묶은 원래 개월수
    period_overlaps = False
    if period_months >= MONTHS_PER_YEAR:
        if period_years:
            # 년과 함께 말했는데 개월이 12 이상이면 "2년"을 년과 개월에 두 번 넣었을 수 있어 계산하지 않는다
            period_overlaps = True
            missing.append(
                f"재직기간 {period_years}년 {period_months}개월은 년과 개월이 겹쳤을 수 있습니다. "
                f"재직기간을 년과 개월(개월은 0~{MONTHS_PER_YEAR - 1})로 다시 알려 주세요"
            )
        else:
            bundled_months = period_months
            period_years, period_months = divmod(period_months, MONTHS_PER_YEAR)
    days_from_period = period_years * YEAR_DAYS + period_months * MONTH_DAYS
    if service_days is None and not has_period:
        missing.append("재직일수(일) 또는 재직기간(년, 개월)")
    elif service_days is not None and has_period and not period_overlaps and service_days != days_from_period:
        missing.append(
            f"재직기간 {period_years}년 {period_months}개월은 {days_from_period}일인데 "
            f"말씀하신 재직일수 {service_days}일과 다릅니다. 어느 쪽이 맞는지 알려 주세요"
        )
    if missing:
        return ask_for_inputs(missing)

    if service_days is None:
        service_days = days_from_period
        if service_days <= 0:
            return ask_for_inputs(["재직기간은 0보다 길어야 합니다"])
        if bundled_months:
            assumptions.append(f"재직기간 {bundled_months}개월을 {MONTHS_PER_YEAR}개월마다 1년으로 묶어 {period_years}년 {period_months}개월로 봤습니다")
        assumptions.append(
            f"재직기간 {period_years}년 {period_months}개월을 1년 {YEAR_DAYS}일, 1개월 {MONTH_DAYS}일로 "
            f"바꿔 {service_days}일로 가정했습니다"
        )

    if service_days < MIN_SERVICE_DAYS:
        return (
            f"{CALC_PREFIX} 계산하지 않았습니다. 퇴직금은 계속근로기간이 1년({MIN_SERVICE_DAYS}일) 이상일 때 대상이라 "
            f"재직일수 {service_days}일은 안내 기준상 대상이 아닙니다. 개인별 자격은 판단하지 않는 일반 안내입니다. {CONSULT_NOTE}"
        )

    # 나눗셈 오차로 정확히 떨어지는 금액이 1원 모자라지 않게 분수로 끝까지 계산하고 마지막에 버린다
    average = Fraction(wage_total, days_in_period)
    use_ordinary = daily_ordinary_wage is not None and daily_ordinary_wage > average
    daily = Fraction(daily_ordinary_wage) if use_ordinary else average
    exact = daily * SEVERANCE_BASE_DAYS * service_days / YEAR_DAYS
    amount = floor(exact)

    lines = [
        f"{CALC_PREFIX} 퇴직금 {format_won(amount)}",
        f"- 1일 평균임금: 3개월 임금 총액 {format_won(wage_total)} ÷ {days_in_period}일 = {format_daily(average)}",
    ]
    if daily_ordinary_wage is not None:
        if use_ordinary:
            lines.append(f"- 1일 통상임금 {format_won(daily_ordinary_wage)}이 더 커서 통상임금을 기준으로 했습니다")
        else:
            lines.append(f"- 1일 통상임금 {format_won(daily_ordinary_wage)}보다 평균임금이 크거나 같아 평균임금을 기준으로 했습니다")
    lines.append(f"- 계산식: 1일 기준임금 {format_daily(daily)} × {SEVERANCE_BASE_DAYS} × 재직일수 {service_days}일 ÷ {YEAR_DAYS}")
    lines += [f"- {text}" for text in assumptions]
    if monthly_wage is not None and three_month_wage is None:
        lines.append("- 월급으로 가정해 구한 예상 금액이라 실제 금액과 차이가 있을 수 있습니다")
        lines.append("- 실제 퇴직 전 3개월 임금 총액(상여금, 수당 포함)과 일수로 다시 계산해 보세요")
    if exact != amount:
        lines.append("- 평균임금은 반올림하지 않고 정확한 값으로 계산했고, 마지막 퇴직금에서 원 미만을 버렸습니다")
    lines.append(f"- {SEVERANCE_NOTE}")
    return "\n".join(lines)
