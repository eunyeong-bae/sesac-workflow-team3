# 설계 한 장

칸마다 괄호 안 안내를 지우고 우리 팀의 내용으로 채웁니다. 1번 기획부터 차례로 채우고, 6번 시스템 구조도와 7번 그래프 설계를 마친 뒤 8번 역할을 나눕니다.

## 1. 기획
- 대상 사용자: (누가 쓰는가)
- 해결할 문제: (그 사람이 지금 무엇 때문에 힘든가)
- 핵심 기능 1: (무엇을 넣으면 무엇을 보여 주는가, 한 문장)
- 핵심 기능 2: (무엇을 넣으면 무엇을 보여 주는가, 한 문장)

## 2. 문서

2026-12-22에 [법제처 찾기 쉬운 생활법령](https://www.easylaw.go.kr)의 ‘현재 페이지 PDF 저장’으로 주제별 원본 8개(33쪽)를 받았습니다. 각 문서 2쪽의 정보 기준일은 2026-11-15입니다. 파일 이름만 바꿨습니다. 전체 책자와 쪽 번호가 다르며, 인용은 저장된 주제별 PDF의 표지부터 1로 셉니다.

| 저장한 원본 | 법제처 내려받기 | 전체 쪽 수 | 검색하는 쪽 |
|---|---|---:|---|
| [contract.pdf](data/docs/contract.pdf) | [단시간근로자 · 근로계약서의 작성](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=1347&itrfldNo=3&itritmNo=1&itrrlNo=1) | 3 | 3 |
| [rest.pdf](data/docs/rest.pdf) | [기간제근로자 · 휴게·휴가·휴직 등](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=1347&itrfldNo=2&itritmNo=2&itrrlNo=1) | 4 | 2 |
| [weekly.pdf](data/docs/weekly.pdf) | [단시간근로자 · 근로기준법 적용의 특례](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=1347&itrfldNo=3&itritmNo=2&itrrlNo=1) | 3 | 2 |
| [youth.pdf](data/docs/youth.pdf) | [근로청소년 · 임금 및 주휴수당](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=1381&itrfldNo=4&itritmNo=1&itrrlNo=1) | 5 | 5 |
| [minimum_wage.pdf](data/docs/minimum_wage.pdf) | [임금 · 최저임금](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=1694&itrfldNo=1&itritmNo=2&itrrlNo=3) | 6 | 3, 4 |
| [unpaid.pdf](data/docs/unpaid.pdf) | [임금체불 · 지방고용노동관서 진정 또는 고소](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=1694&itrfldNo=3&itritmNo=4&itrrlNo=1) | 4 | 2 |
| [severance.pdf](data/docs/severance.pdf) | [퇴직급여제도 · 계속근로기간 확인](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=999&itrfldNo=3&itritmNo=1&itrrlNo=2) | 4 | 2 |
| [retirement_pay.pdf](data/docs/retirement_pay.pdf) | [퇴직급여제도 · 퇴직금 지급](https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getCurrentPagePdf.do?csmfldSeq=999&itrfldNo=3&itritmNo=2&itrrlNo=1) | 4 | 2 |

### 원문 대조와 범위

- 그림으로 된 최저임금 리플렛이나 쪽을 확정하기 어려운 HWP 대신 글자 선택이 가능한 공식 PDF를 씁니다. 표는 원본에 남겨 두고, 검색에는 확인한 문장과 산식만 씁니다. 33쪽 전체가 검색되지는 않습니다.
- [목록](data/docs/sources.json)의 `page`와 `lines`는 각각 PDF 쪽과 pypdf 추출 줄을 1부터 셉니다. 줄 범위는 양 끝을 포함합니다. `keywords`는 검색 보조용이고 답에는 인용하지 않습니다. 공백을 정리한 인용문과 파일의 SHA-256을 각각 검사합니다. 개정 시 원본, 줄 범위, 예외 조항과 숫자를 확인하고 두 해시 및 이 표를 갱신한 뒤 다시 적재합니다. 기관 링크는 이후 개정될 수 있습니다.
- 각 PDF 2쪽에 출처 명시, 상당 부분 이용 시 법제처 통지 안내와 제3자 저작물 예외가 있습니다. [저작권 정책](https://www.easylaw.go.kr/CSP/csp0/introPolicy/getCopyright.do)을 참고하세요. 앱은 인용마다 기관과 주제별 원문을 표시합니다.
- 계산 담당은 최저임금 3쪽(2026년 시간급 10,320원), 4쪽(주 40시간과 유급주휴 8시간인 경우 월 2,156,880원), 퇴직금 지급 2쪽(산식)을 대조할 수 있습니다. 상담처는 계속근로기간 확인 4쪽에서 확인했습니다.

### 적재와 그래프 연결

1. Python 3.12에서 `uv sync --frozen` 후 `uv run --frozen python ingest.py`를 실행합니다. pypdf로 원본 파일 8개의 해시와 쪽 수, 9쪽에서 고른 인용문 17개를 검사합니다. 기본 실행은 API와 DB에 연결하지 않습니다.
2. **문서 분석만 시험할 때** `uv run --frozen python ingest.py --parse`를 실행합니다. `UPSTAGE_API_KEY`가 필요합니다. UpstageDocumentParseLoader가 원본 8개를 Upstage로 보내 쪽별 텍스트를 추출합니다. 33쪽 모두에 대해 쪽 번호 중복·누락과 빈 본문을 검사합니다. 9쪽의 인용 구간은 같은 쪽에서 공백을 제외하고 문구와 순서를 대조합니다. 불일치하면 해당 PDF와 쪽을 확인합니다. 표의 모양과 병합 셀은 이 텍스트 대조로 검증할 수 없습니다. 이 단계에서는 임베딩과 DB 저장을 하지 않습니다.
3. **적재할 때** 팀 DB의 vector 확장, 표 생성 권한과 자료 범위를 확인하고 `uv run --frozen python ingest.py --upload`를 실행합니다. `UPSTAGE_API_KEY`와 `SUPABASE_DB_URL`이 모두 필요합니다. 두 옵션은 각각 Document Parse를 호출하므로 둘 다 실행하면 분석 비용이 두 번 발생할 수 있습니다. 대조에 통과한 9건만 원본 띄어쓰기로 임베딩합니다. 저장 후 본문과 출처가 맞으면 ‘적재 및 대조 완료 9 쪽’이 나옵니다. 같은 목록으로 재실행하면 같은 행을 갱신합니다. 목록이나 모델이 바뀌면 새 표를 사용합니다. 앱과 적재 코드의 버전 및 RLS 조회 권한을 맞춥니다.
4. `from rag_node import rag_node`로 가져와 law 경로에 연결합니다. 팀 State에서 messages를 읽고 answer, 새 AIMessage 한 건, sources만 반환합니다. 예를 들어 2026년 최저시급의 근거는 `[{"doc": "임금 · 최저임금", "page": 3}]`입니다. 이전 도구와 출처는 classify가 초기화합니다.
5. 벡터 검색과 한국어 두 글자 일치도로 후보를 최대 3개 고릅니다. 모델이 한 쪽을 선택하면 검증한 발췌문을 그대로 표시합니다. 근거 부족과 조회 오류는 서로 다른 안내와 빈 sources를 반환합니다. check_log.md 질문 1은 계약서 3쪽, 질문 2는 단시간근로자 특례 2쪽을 확인합니다. 개근 조건은 시행령 제30조도 확인하며 청소년 자료로 성인 자격을 판단하지 않습니다.

### 확인한 범위

- 실제 Upstage 로더의 서비스 응답만 Poppler 추출문으로 대체해 33쪽을 처리했습니다. 쪽 누락·중복, 0과 불리언 쪽 번호, 빈 본문, 금액 오류, 수습 예외 누락, 다른 쪽 본문, 인용 순서 역전에서 모두 임베딩과 DB 저장 전에 중단했습니다.
- pypdf로 추출한 9쪽의 17개 구간을 Poppler의 pdftotext와 대조했습니다. 공백을 제외한 문장과 숫자가 모두 일치했습니다. 두 도구의 일치가 법적 판단을 보장하지는 않습니다.
- 로컬 PostgreSQL 17과 pgvector에 두 번 적재한 뒤 9건의 본문과 출처를 대조했습니다. 시험용 임베딩으로 11개 질문의 첫 후보가 예상 문서와 쪽에 맞았습니다. 첫 후보를 고르는 모의 모델을 사용했습니다.
- PR #5의 ce238ee 사본에서 분류를 law로 고정하고 임시 rag 자리에 실제 rag_node를 연결했습니다. 퇴직금 질문 뒤 “그럼 1년 일하면?”은 계속근로기간 확인 2쪽, 휴게시간 질문 뒤 “그럼 8시간이면?”은 휴게·휴가·휴직 등 2쪽을 찾았습니다. 답 한 건 추가와 이전 도구 초기화도 확인했습니다.
- 실제 Upstage, Supabase 및 배포 앱은 아직 확인하지 않았습니다. 통합 뒤에는 실제 모델로 위 두 질문과 check_log.md 1~2번을 먼저 확인합니다. 신고 결과 예측에는 근거가 붙지 않아야 합니다. 실행한 결과만 check_log.md에 기록합니다.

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
