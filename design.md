# 설계 한 장

칸마다 괄호 안 안내를 지우고 우리 팀의 내용으로 채웁니다. 1번 기획부터 차례로 채우고, 6번 시스템 구조도와 7번 그래프 설계를 마친 뒤 8번 역할을 나눕니다.

## 1. 기획
- 대상 사용자: 아르바이트나 첫 직장을 시작한 청년
- 해결할 문제: 주휴수당, 근로계약서, 휴게시간 같은 근로 조건이 궁금해도 공식 자료가 여러 곳에 나뉘어 있고 용어가 어려워, 내 상황에 맞는 내용과 받을 금액을 스스로 확인하기 어렵습니다.
- 핵심 기능 1: 근로 조건을 질문하면 공식 문서에서 찾은 답을 문서 이름, 쪽 번호와 함께 보여 줍니다.
- 핵심 기능 2: 시급, 근무시간, 임금 총액 같은 숫자를 넣어 물으면 코드로 계산한 주휴수당이나 퇴직금과 계산 과정을 보여 줍니다.

## 2. 문서
- 이름:
- 출처 주소:
- 수집 방법: (누리집에서 내려받기, 공공데이터 API, 웹 크롤링 등 팀이 정한 방법)
- 수집일:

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
