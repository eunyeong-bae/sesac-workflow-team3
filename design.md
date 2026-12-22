# 설계 한 장

칸마다 괄호 안 안내를 지우고 우리 팀의 내용으로 채웁니다. 1번 기획부터 차례로 채우고, 6번 시스템 구조도와 7번 그래프 설계를 마친 뒤 8번 역할을 나눕니다.

## 1. 기획
- 대상 사용자: (누가 쓰는가)
- 해결할 문제: (그 사람이 지금 무엇 때문에 힘든가)
- 핵심 기능 1: (무엇을 넣으면 무엇을 보여 주는가, 한 문장)
- 핵심 기능 2: (무엇을 넣으면 무엇을 보여 주는가, 한 문장)

## 2. 문서

2026-12-22에 [법제처 찾기 쉬운 생활법령](https://www.easylaw.go.kr)의 ‘현재 페이지 PDF 저장’으로 주제별 원본 8개(33쪽)를 받았습니다. 각 문서 2쪽의 정보 기준일은 2026-11-15입니다. 파일 이름만 바꿨습니다. 전체 책자와 쪽 번호가 다르며, 인용은 저장된 주제별 PDF의 표지부터 1로 셉니다.

| 저장한 원본 | 법제처 내려받기 | 전체 쪽 수 | 본문 쪽 / 구간 수 |
|---|---|---:|---|
| [contract.pdf](data/docs/contract.pdf) | [단시간근로자 · 근로계약서의 작성](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=1347&itrfldNo=3&itritmNo=1&itrrlNo=1) | 3 | 2~3쪽 / 4개 |
| [rest.pdf](data/docs/rest.pdf) | [기간제근로자 · 휴게·휴가·휴직 등](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=1347&itrfldNo=2&itritmNo=2&itrrlNo=1) | 4 | 2~4쪽 / 7개 |
| [weekly.pdf](data/docs/weekly.pdf) | [단시간근로자 · 근로기준법 적용의 특례](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=1347&itrfldNo=3&itritmNo=2&itrrlNo=1) | 3 | 2~3쪽 / 5개 |
| [youth.pdf](data/docs/youth.pdf) | [근로청소년 · 임금 및 주휴수당](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=1381&itrfldNo=4&itritmNo=1&itrrlNo=1) | 5 | 2~5쪽 / 12개 |
| [minimum_wage.pdf](data/docs/minimum_wage.pdf) | [임금 · 최저임금](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=1694&itrfldNo=1&itritmNo=2&itrrlNo=3) | 6 | 2~6쪽 / 18개 |
| [unpaid.pdf](data/docs/unpaid.pdf) | [임금체불 · 지방고용노동관서 진정 또는 고소](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=1694&itrfldNo=3&itritmNo=4&itrrlNo=1) | 4 | 2~4쪽 / 7개 |
| [severance.pdf](data/docs/severance.pdf) | [퇴직급여제도 · 계속근로기간 확인](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=999&itrfldNo=3&itritmNo=1&itrrlNo=2) | 4 | 2~4쪽 / 10개 |
| [retirement_pay.pdf](data/docs/retirement_pay.pdf) | [퇴직급여제도 · 퇴직금 지급](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=999&itrfldNo=3&itritmNo=2&itrrlNo=1) | 4 | 2~4쪽 / 8개 |

### 원문 대조와 범위

- pypdf로 PDF 8개 33쪽을 모두 읽습니다. 표지 8쪽, 각 2쪽의 공통 이용 안내, 머리말과 쪽 번호를 제외한 본문 25쪽의 모든 텍스트 줄을 주제별 71개 구간에 배정합니다. 이미지로만 들어간 내용(예를 들어 임금체불 3쪽의 처리 절차도)은 원본에서 확인합니다. 표의 글자는 검색하지만 셀 서식이나 그림은 복원하지 않습니다.
- [목록](data/docs/sources.json)의 각 `lines` 항목은 [PDF 쪽, pypdf 시작 줄, 끝 줄]입니다. 모두 1부터 세고 끝 줄을 포함합니다. 예외 조항은 관련 구간에 중복될 수 있습니다. `keywords`와 `heading`이 표시된 첫 제목 블록은 검색에만 씁니다. 원문 인용은 공백과 줄바꿈만 정리합니다. 원본이 개정되면 범위와 수치, 예외를 확인한 뒤 파일과 구간의 SHA-256 및 이 표를 갱신합니다.
- 단시간근로자 특례 2쪽 ‘유급휴일’에 일급 통상임금 산식이 있습니다. 4주 동안의 소정근로시간을 그 기간 통상근로자의 총 소정근로일 수로 나눈 뒤 시간급을 곱합니다. 같은 쪽의 연차휴가 산식과 구별합니다. 주 15시간 미만 예외와 개근 요건도 확인합니다. 근로청소년의 개근 조건은 해당 문서 5쪽입니다.
- 최저임금 3쪽에 2026년 시간급 10,320원, 4쪽에 주 40시간과 유급주휴 8시간인 경우 월 2,156,880원 예시가 있습니다. 퇴직금 지급 2쪽에 퇴직금 산식이 있습니다. 상담처는 계속근로기간 확인 4쪽을 참고합니다.
- 출처는 법제처 찾기 쉬운 생활법령입니다. 각 PDF 2쪽의 상당 부분 이용 시 통지 안내와 제3자 저작물 예외를 공개 전 확인합니다. [저작권 정책](https://www.easylaw.go.kr/CSP/csp0/introPolicy/getCopyright.do)을 참고하세요. 기관 링크는 개정될 수 있으므로 쪽 대조에는 위의 저장된 PDF를 사용합니다.

### 적재와 그래프 연결

1. Python 3.12에서 `uv run --frozen python ingest.py`로 원본과 구간 해시, 쪽 수, 본문 줄 누락을 검사합니다. 기본 실행은 API나 DB에 연결하지 않습니다.
2. 문서 분석만 시험하려면 `uv run --frozen python ingest.py --parse`를 실행합니다. `UPSTAGE_API_KEY`가 필요합니다. UpstageDocumentParseLoader가 8개 PDF를 전송합니다. 추출된 33쪽의 번호와 텍스트를 pypdf와 대조합니다. 공백 및 반복 머리말과 쪽 번호 위치를 제외한 차이는 검토 대상입니다. 이미지 인식이나 표 읽기 순서만 달라도 중단될 수 있습니다. 실패 시 표시된 파일과 쪽을 먼저 대조합니다.
3. 팀 DB와 권한을 확인한 뒤 `uv run --frozen python ingest.py --upload`를 실행합니다. 두 옵션 모두 문서 분석을 호출하며 결과를 저장해 재사용하지 않습니다. 연달아 실행하면 분석 비용이 두 번 발생할 수 있습니다. 적재는 추가로 `SUPABASE_DB_URL`, vector 확장과 테이블 생성 권한이 필요합니다. 원문 검증 후 71개 구간을 임베딩하고 저장 결과를 대조합니다. 같은 목록과 모델로 재실행하면 같은 행을 갱신합니다. 목록이나 모델이 달라지면 새 테이블을 사용합니다. 앱과 적재 버전 및 RLS 조회 권한을 맞춥니다.
4. law 경로에서 팀 State를 받는 `rag_node(state: State) -> dict`를 연결합니다. 벡터와 키워드로 후보를 최대 3개 찾습니다. 모델은 한 구간 또는 근거 없음만 선택합니다. 본문과 출처는 코드가 채웁니다. 같은 답을 answer와 새 AIMessage 한 건에 넣고 sources에는 실제 인용한 문서와 쪽을 중복 없이 담습니다. 예를 들어 주휴시간 산정 방법의 근거는 `[{"doc": "단시간근로자 · 근로기준법 적용의 특례", "page": 2}]`입니다. 근거 부족과 조회 오류는 서로 다른 안내 및 빈 sources를 반환합니다.

### 확인한 범위

- 이전 버전은 실제 Upstage로 33쪽을 추출하고 9쪽의 지정 구간을 대조했습니다. 이번 71개 구간 버전은 로컬에서 pypdf와 Poppler의 원문 순서 추출 결과를 대조했습니다. Upstage 로더의 서비스 응답을 Poppler로 대체한 시험에서 쪽 누락·중복, 금액 오류와 예외 조항 누락은 저장 전에 중단됐습니다.
- 로컬 PostgreSQL 17과 pgvector에 두 번 적재한 뒤 71건을 확인했습니다. 시험용 임베딩과 첫 후보를 고르는 모의 모델로 질문 17개의 문서명과 쪽을 확인했습니다. PR #5 사본에서 분류를 law로 고정하고 퇴직금과 휴게시간 후속 질문, 대화 기록, 이전 도구 초기화를 확인했습니다.
- 새 버전의 실제 Upstage 전체 대조, 팀 Supabase 적재, 실제 모델과 앱 검증은 남아 있습니다. 앱에서 check_log.md 1번(계약서 3쪽), 2번(단시간근로자 특례 2쪽), 후속 질문과 근거 없는 질문을 확인합니다. 실제 앱 결과만 기록합니다.

## 3. 질문 유형

(질문을 유형으로 나눈다면 팀이 정한 만큼 줄을 채웁니다. 나누지 않으면 비워 둡니다)

| 유형 이름 | 어떤 질문 | 답하는 방법(문서 검색, 팀 도구) | 예시 질문 |
|---|---|---|---|
| | | | |
| | | | |

## 4. 도구(1개 이상)

(도구마다 아래 칸을 채웁니다)

- 이름:
- 받는 값: (이름, 종류, 받을 수 있는 범위)
- 돌려주는 글:
- 결과를 대조하는 방법: (직접 계산하거나 원문과 견주는 방법)

## 5. 문서 밖 질문 안내
- 문서에 없는 질문의 예 둘:
- 문서 밖 질문으로 판단하는 방법:
- 사용자에게 보여 줄 안내(찾지 못했다는 말과 확인할 곳):

## 6. 전체 시스템 구조도
- 그림: (사용자 화면부터 그래프, 문서 검색, 팀 도구, 모델, 배포까지 무엇이 무엇을 부르는지. 그림 파일을 저장소에 올렸으면 그 파일 이름)

## 7. 에이전트 그래프 설계
- 노드(이름: 하는 일):
- 엣지(조건 분기는 무엇으로 나누는지도):
- 이 구조를 고른 까닭(한 줄):
- 그래프 구조도 그림:

## 8. 역할

| GitHub 사용자 이름 | 맡은 기능 | 브랜치 이름 | 만드는 파일 |
|---|---|---|---|
| | | | |
| | | | |
| | | | |
