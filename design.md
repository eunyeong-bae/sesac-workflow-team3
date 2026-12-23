# 설계 한 장

칸마다 괄호 안 안내를 지우고 우리 팀의 내용으로 채웁니다. 1번 기획부터 차례로 채우고, 6번 시스템 구조도와 7번 그래프 설계를 마친 뒤 8번 역할을 나눕니다.

## 1. 기획
- 대상 사용자: 아르바이트나 첫 직장을 시작한 청년
- 해결할 문제: 주휴수당, 근로계약서, 휴게시간 같은 근로 조건이 궁금해도 공식 자료가 여러 곳에 나뉘어 있고 용어가 어려워, 내 상황에 맞는 내용과 받을 금액을 스스로 확인하기 어렵습니다.
- 핵심 기능 1: 근로 조건을 질문하면 공식 문서에서 찾은 답을 문서 이름, 쪽 번호와 함께 보여 줍니다.
- 핵심 기능 2: 시급, 근무시간, 임금 총액 같은 숫자를 넣어 물으면 코드로 계산한 주휴수당이나 퇴직금과 계산 과정을 보여 줍니다.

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

### 계산 도구와 대조할 원문

| RAG에 물어볼 질문 | 인용 위치 | 대조할 내용 |
|---|---|---|
| 주휴수당은 어떻게 계산해? | [고용노동부 주휴수당 받고계신가요?](https://www.moel.go.kr/mainpop2.do) [문단 4] 및 [단시간근로자 특례](data/docs/weekly.pdf) [쪽 2] | “만약 1주일에 20시간 일하는 사람이 개근했다면?” → 주휴수당=(20시간/40시간) x 8시간 x 시급 |
| 퇴직금은 어떻게 계산해? | [퇴직급여제도 · 퇴직금 지급](data/docs/retirement_pay.pdf) [쪽 2] | 퇴직금 = 1일 평균임금 × 30일 × (재직일수 ÷ 365) |

- 2026-12-23에 고용노동부 안내의 ‘주휴수당 받고계신가요?’ 제목 아래에서 다음 제목 전까지 본문 `<p>`를 1부터 셌습니다. 네 번째 문단은 ‘Tip 01. 주휴수당 계산법은?’입니다. [보관한 문단](data/docs/moel_weekly.json)에 원문, 링크, 문단 번호를 저장했습니다. 페이지가 바뀌면 원문을 대조하고 `sources.json`의 해당 구간 `example.sha256`을 갱신합니다.
- 주 20시간 개근 예시의 주휴시간은 4시간입니다. 최대 8시간 제한은 이 웹 문단에 명시되어 있지 않습니다. 퇴직금의 평균임금은 퇴직 전 3개월 임금 총액과 그 기간의 실제 총일수로 구합니다. 90일은 계산 도구에서 별도로 밝힐 가정입니다.
- 웹은 독립적으로 임베딩하고, 주휴수당 산식을 물으면 관련 PDF와 한 후보로 묶습니다. 웹 문단과 링크는 답변 본문에서 표시합니다. 팀 화면이 `sources` 항목에 일괄적으로 쪽 번호를 붙이므로 여기에는 실제 인용한 PDF만 넣습니다. 개인별 금액 계산은 calc가 담당합니다.

### 적재와 그래프 연결

- Supabase의 Connect에서 Session pooler 연결 문자열을 사용합니다. 각자 저장소 최상위의 `.env`에 `SUPABASE_DB_URL`과 `UPSTAGE_API_KEY`를 설정합니다. 배포 시에는 Streamlit Secrets에서 같은 이름을 사용합니다. 접속 정보는 커밋이나 공개 대화에 포함하지 않습니다.
- `UpstageEmbeddings`에 `solar-embedding-2`를 지정합니다. 문서와 질문에는 각각 `-passage`, `-query`가 자동으로 붙습니다. `solar-mini-4-5`는 근거 번호만 선택하며 답에는 원문을 표시합니다.

1. Python 3.12에서 `uv run --frozen python ingest.py`로 원본과 구간 해시, 쪽 수, 본문 줄 누락을 검사합니다. 기본 실행은 API나 DB에 연결하지 않습니다.
2. 문서 분석만 시험하려면 `uv run --frozen python ingest.py --parse`를 실행합니다. `UPSTAGE_API_KEY`가 필요합니다. UpstageDocumentParseLoader가 8개 PDF를 전송합니다. 추출된 33쪽의 번호와 텍스트를 pypdf와 대조합니다. 공백 및 반복 머리말과 쪽 번호 위치를 제외한 차이는 검토 대상입니다. 이미지 인식이나 표 읽기 순서만 달라도 중단될 수 있습니다. 실패 시 표시된 파일과 쪽을 먼저 대조합니다.
3. 팀 DB와 권한을 확인한 뒤 `uv run --frozen python ingest.py --upload`를 실행합니다. 두 옵션 모두 문서 분석을 호출하며 결과를 저장해 재사용하지 않습니다. 연달아 실행하면 분석 비용이 두 번 발생할 수 있습니다. 적재는 추가로 `SUPABASE_DB_URL`, vector 확장과 테이블 생성 권한이 필요합니다. PDF 71개 구간과 고용노동부 웹 문단 1개를 검증한 뒤 총 72개 구간을 임베딩하고 저장 결과를 대조합니다. 같은 목록과 모델로 재실행하면 같은 행을 갱신합니다. 목록이나 모델이 달라지면 새 테이블을 사용합니다. 앱과 적재 버전 및 RLS 조회 권한을 맞춥니다.
4. law 경로에서 팀 State를 받는 `rag_node(state: State) -> dict`를 연결합니다. 벡터와 키워드로 후보를 최대 3개 찾습니다. 모델은 후보 하나 또는 근거 없음만 선택합니다. 본문과 출처는 코드가 채웁니다. 같은 답을 answer와 새 AIMessage 한 건에 넣고 sources에는 실제 인용한 문서와 쪽을 중복 없이 담습니다. 예를 들어 주휴시간 산정 방법의 근거는 `[{"doc": "단시간근로자 · 근로기준법 적용의 특례", "page": 2}]`입니다. 근거 부족과 조회 오류는 서로 다른 안내 및 빈 sources를 반환합니다.

### 확인한 범위

- 이전 버전은 실제 Upstage로 33쪽을 추출하고 9쪽의 지정 구간을 대조했습니다. PDF 71개 구간은 로컬에서 pypdf와 Poppler의 원문 순서 추출 결과를 대조했습니다. Upstage 로더의 서비스 응답을 Poppler로 대체한 시험에서 쪽 누락·중복, 금액 오류와 예외 조항 누락은 저장 전에 중단됐습니다.
- 로컬 PostgreSQL 17과 pgvector에 두 번 적재한 뒤 72건을 확인했습니다. 시험용 임베딩과 첫 후보를 고르는 모의 모델로 질문 17개의 문서명과 쪽을 확인했습니다. PR #5가 병합된 그래프에서 임시 검색 노드를 시험 중에만 실제 노드로 교체하고 분류를 law로 고정하고 퇴직금과 휴게시간 후속 질문, 대화 기록, 이전 도구 초기화를 확인했습니다.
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
- 그림: 실선은 질문할 때 부르는 차례이고, 점선은 문서를 미리 적재하는 차례입니다.

```mermaid
flowchart TD
    user["사용자"] --> app["Streamlit 화면<br/>app.py"]
    subgraph cloud["Streamlit Community Cloud"]
        app --> graph_app["LangGraph 그래프<br/>graph.py"]
        graph_app --> classify["classify 노드"]
        graph_app --> rag["rag 노드"]
        graph_app --> calc["calc 노드"]
        graph_app --> fallback["fallback 노드"]
        calc --> tool["계산 도구<br/>weekly_holiday_pay<br/>severance_pay"]
        graph_app <--> memory["체크포인터<br/>대화 기록"]
    end
    classify --> solar["Upstage Solar"]
    rag --> solar
    calc --> solar
    rag --> embedding["Upstage 임베딩"]
    rag --> db[("Supabase<br/>벡터 DB")]
    docs["공식 PDF<br/>data/docs"] -.-> ingest["적재 코드<br/>ingest.py"]
    ingest -.-> parse["Upstage Document Parse"]
    ingest -.-> embedding
    ingest -.-> db
```

- 판정과 계산은 코드가 하고, 설명은 Solar 가 합니다.
- 키와 DB 접속 주소는 내 컴퓨터에서는 `.env`, 배포한 앱에서는 Streamlit Secrets 에서 읽습니다.

## 7. 에이전트 그래프 설계
- 노드(이름: 하는 일):
  - `classify`: 최근 대화를 읽고 마지막 질문의 유형을 구조화 출력으로 `route` 에 넣습니다. 앞 질문의 `sources`, `tools`, `answer` 는 비웁니다.
  - `rag`: 문서를 검색해 근거를 붙여 답하고 `sources` 를 채웁니다. 근거가 없으면 5번의 안내를 돌려줍니다.
  - `calc`: 질문에서 숫자를 찾아 계산 도구를 부르고 결과를 설명합니다. 부른 도구 이름을 `tools` 에 넣습니다.
  - `fallback`: 모델을 부르지 않고 5번의 안내 문장을 돌려줍니다.
- 엣지(조건 분기는 무엇으로 나누는지도):
  - START → `classify` → (조건 분기) → `rag`, `calc`, `fallback` 가운데 하나 → END
  - 조건 분기는 `classify` 가 채운 `route` 로 나눕니다. `law` 는 `rag`, `calc` 는 `calc`, `out_of_scope` 는 `fallback` 으로 갑니다.
- 노드끼리 주고받는 값(`state.py`):

| 키 | 채우는 곳 | 쓰는 곳 |
|---|---|---|
| `messages` | 화면(질문), `rag`, `calc`, `fallback`(답) | 이어지는 질문을 이해할 때 |
| `route` | `classify` | 조건 분기 |
| `sources` | `rag` | 화면의 근거 목록 |
| `tools` | `calc` | 화면의 호출한 도구 |
| `answer` | `rag`, `calc`, `fallback` | 화면의 답 |

- 대화 기억: 브라우저 세션마다 `thread_id` 를 하나씩 주어 "그럼 주 25시간이면?" 같은 이어지는 질문을 처리합니다. 기록은 메모리에만 두므로 앱을 다시 시작하면 사라집니다.
- 이 구조를 고른 까닭(한 줄): 질문마다 답하는 방법(문서 검색, 계산, 안내)이 하나로 정해져, 한 번 분류해 맡은 노드로 보내는 Router 패턴이 단순하고 지난 길을 확인하기 쉽습니다.
- 그래프 구조도 그림:

```mermaid
flowchart TD
    start_node([START]) --> classify["classify<br/>질문 분류"]
    classify -->|law| rag["rag<br/>문서 검색과 근거 답변"]
    classify -->|calc| calc["calc<br/>계산 도구와 설명"]
    classify -->|out_of_scope| fallback["fallback<br/>찾지 못함 안내"]
    rag --> end_node([END])
    calc --> end_node
    fallback --> end_node
```

## 8. 역할

| GitHub 사용자 이름 | 맡은 기능 | 브랜치 이름 | 만드는 파일 |
|---|---|---|---|
| eunyeong-bae | State 정의, 질문 분류, 그래프 조립, 채팅 화면 | feat/state, feat/graph-ui | state.py, graph.py, app.py, prompts/classify.md |
| ej3342 | 문서 수집과 적재, 문서 검색과 근거 답변 | feat/rag | ingest.py, rag_node.py, prompts/rag.md, data/docs/ |
| codenamesong | 계산 도구, 계산 답변, 문서 밖 질문 안내 | feat/calc-tool | tools.py, calc_node.py, fallback_node.py |
