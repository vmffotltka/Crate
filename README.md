# CRATE — 근거로 말하는 외국 힙합 아카이브

> AI 코어 프로젝트 2회차 · RAG 기반 도메인 지식 서비스 · 도메인: **외국 힙합 앨범**

외국 힙합 앨범 2,000장의 메타데이터와 위키백과(한 · 영) · MusicBrainz 문서를 근거로 질문에 답하는 서비스입니다.
모든 답에는 `[근거 N]` 번호와 원문 링크가 붙고, 문서로 확인되지 않는 내용은 "확인되지 않는다"고 답합니다.

| 화면 | 주소 | 설명 |
|---|---|---|
| 웹 프론트 (F2013) | http://localhost:8600 | HTML · CSS · JS 직접 구현. 스트리밍 답변, 근거 미리보기, 30초 미리듣기, 컬렉션 대시보드 |
| Streamlit | http://localhost:8501 | 필수 UI. 같은 서비스 계층을 사용 |
| API 문서 | http://localhost:8600/docs | FastAPI 자동 문서 (요청 · 응답 스키마) |

### 실행 화면

| | |
|---|---|
| <img src="docs/screenshots/01_home.png" width="420" alt="첫 화면 — 크레이트 · 대화 목록 · 모드 소개"> | <img src="docs/screenshots/41_crate.png" width="420" alt="오늘의 크레이트 — 판에 마우스를 올리면 꺼내짐"> |
| 첫 화면 — 크레이트 · 대화 목록 · 모드 소개 | 오늘의 크레이트 — 판에 마우스를 올리면 꺼내짐 |
| <img src="docs/screenshots/04_qa_answer.png" width="420" alt="질의응답 — `[근거 N]` 번호 · 라이너 노트에 인용 근거"> | <img src="docs/screenshots/05_cite_hover.png" width="420" alt="근거 번호에 마우스를 올리면 원문 미리보기"> |
| 질의응답 — `[근거 N]` 번호 · 라이너 노트에 인용 근거 | 근거 번호에 마우스를 올리면 원문 미리보기 |
| <img src="docs/screenshots/10_guide.png" width="420" alt="청취 가이드 (도메인 특화 F2010)"> | <img src="docs/screenshots/11_factcheck.png" width="420" alt="사실 판정 (도메인 특화 F2010)"> |
| 청취 가이드 (도메인 특화 F2010) | 사실 판정 (도메인 특화 F2010) |
| <img src="docs/screenshots/12_explore.png" width="420" alt="디깅 — 자연어 조건 탐색 (F2011)"> | <img src="docs/screenshots/25_lineage.png" width="420" alt="샘플 계보 — 수록곡 → 원곡 → 같은 원곡을 쓴 앨범"> |
| 디깅 — 자연어 조건 탐색 (F2011) | 샘플 계보 — 수록곡 → 원곡 → 같은 원곡을 쓴 앨범 |
| <img src="docs/screenshots/29_compare_answer.png" width="420" alt="두 앨범 비교 — 항목별 비교표"> | <img src="docs/screenshots/36_verify.png" width="420" alt="근거 검증 — 문장마다 인용 근거와 대조"> |
| 두 앨범 비교 — 항목별 비교표 | 근거 검증 — 문장마다 인용 근거와 대조 |
| <img src="docs/screenshots/32_person_answer.png" width="420" alt="아티스트 페이지 — 인물에 대한 질문"> | <img src="docs/screenshots/14_collection.png" width="420" alt="컬렉션 현황 — 색인 · 출처 구성 · 수집 작업"> |
| 아티스트 페이지 — 인물에 대한 질문 | 컬렉션 현황 — 색인 · 출처 구성 · 수집 작업 |
| <img src="docs/screenshots/22_streamlit_answer.png" width="420" alt="Streamlit 화면 (필수 UI)"> | <img src="docs/screenshots/39_mobile_answer.png" width="420" alt="휴대폰 화면"> |
| Streamlit 화면 (필수 UI) | 휴대폰 화면 |

더 많은 화면(진행 상태 · 키 없음 · 색인 없음 안내 등)은 [`docs/screenshots/`](docs/screenshots/)와 [검증 결과](docs/03_검증_결과.md)에 있습니다.

---

## 1. 실행 방법

### 1-0. 빠른 실행 (평가자용, Windows)
제출 zip 에는 벡터 DB 대신 **다시 만들 재료**(수집 캐시 · 수집 기록)가 들어 있어, 외부 수집 없이 임베딩만으로 색인을 복원합니다.
```powershell
python -m venv .venv ; .\.venv\Scripts\pip install -r requirements.txt
copy .env.example .env          # OPENAI_API_KEY · OPENAI_BASE_URL · WIKI_CONTACT 를 채운다
.\run.ps1                       # Chroma 서버 → 색인 확인 · 복원 → 웹 서버(http://localhost:8600)
.\run.ps1 -Streamlit            # Streamlit(http://localhost:8501)도 함께
```
- 처음 한 번은 색인 복원에 **약 3 ~ 10분**이 걸립니다(앨범 메타데이터 2,000건 + 문서 6,869개 · 청크 52,069개를 임베딩만 다시 계산, 외부 수집 없음. SSAFY GMS 기준 실측 3.3분 · 게이트웨이가 붐빌 때 약 10분). 이후 실행은 바로 뜹니다.
- 임베딩 서버가 일시적으로 응답하지 않으면 잠깐 쉬고 다시 시도하며, 그래도 실패한 부분은 `.\run.ps1` 을 다시 실행하면 **이어서** 채웁니다.
- 아래 1-1 ~ 1-3 은 같은 일을 단계별로 직접 하는 방법입니다.

### 1-1. 준비
```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # 그리고 .env 에 값을 채운다
```

`.env` (소스코드 · 제출물에 넣지 않음, NF2003)

| 키 | 설명 |
|---|---|
| `OPENAI_API_KEY` | SSAFY GMS 키 |
| `OPENAI_BASE_URL` | `https://gms.ssafy.io/gmsapi/api.openai.com/v1` |
| `CHROMA_HOST`, `CHROMA_PORT` | Chroma 서버 모드 (`localhost`, `8001`). 비우면 `chroma_db/` 를 직접 연다 |
| `WIKI_CONTACT` | Wikimedia · MusicBrainz User-Agent 에 넣을 연락처 (NF2006) |

### 1-2. 실행 순서
```powershell
# ① 벡터 DB 서버 (앱 서버와 수집기가 함께 DB 를 쓰므로 서버 모드로 띄운다)
chroma run --path chroma_db --port 8001

# ② 웹 프론트 + API
python -m uvicorn crate.api.server:app --port 8600

# ③ Streamlit (선택)
python -m streamlit run apps/streamlit/streamlit_app.py --server.port 8501
```

색인이 비어 있거나 키가 없으면 화면 상단에 어떤 명령을 실행하면 되는지 안내가 나옵니다 (F2012).

### 1-3. 데이터 준비 · 색인 (처음 한 번)
```powershell
python -m crate.data_prep.collect_albums --limit 2000 --min-sitelinks 3   # 앨범 메타데이터 → data/albums.json
python -m crate.vectorstore.index_meta                                    # 메타데이터 색인 (RAG 1) — 다시 실행해도 덮어쓰기만
python -m crate.collect.bulk_ingest --sources wikipedia                   # 앨범 자체 위키 문서 (선택: 미리 수집)
python -m crate.collect.bulk_ingest --sources musicbrainz                 # 수록곡 · 크레딧 · 샘플 (선택)
python -m crate.collect.ingest_entities                                   # 아티스트 · 프로듀서 위키 문서 (선택)
python -m crate.data_prep.collect_covers                                  # 커버 이미지 확인 (화면용)
python -m crate.data_prep.collect_previews                                # 30초 미리듣기 매칭 (화면용)
```
- 일괄 수집은 모두 이어하기가 됩니다. 중간에 끊겨도 같은 명령을 다시 실행하면 이미 한 것은 건너뜁니다.
- 진행 상황은 웹 **컬렉션** 탭과 Streamlit **컬렉션 현황** 페이지에 5초마다 갱신됩니다.
- 미리 수집하지 않아도 질문할 때마다 그 앨범의 문서를 먼저 확보한 뒤 질문에 필요한 문서를 추가로 모읍니다.
- 청크 크기를 바꿨다면 `python -m crate.collect.reindex --reset` 으로 캐시된 문서를 새 설정으로 다시 색인합니다.

### 1-4. 테스트 · 평가
```powershell
python -m tests.smoke_offline          # 키 없이: 청킹 · 병합 · 인용 추출 · 그래프 구조 · 설정
python -m tests.ui_apptest             # Streamlit AppTest: 화면 흐름 · 안내 문구 · 키 없음/색인 없음
python -m tests.api_test               # FastAPI: 스키마 · SSE · 오류 응답 · 정적 파일
python -m evaluation.compare_retrieval # F2014 유사도 vs MMR, Top-k 비교 → docs/eval/retrieval_comparison.md
python -m evaluation.benchmark_retrieval  # 검색 벤치마크: 답이 든 청크의 Hit@k · MRR, 검색 구성 6가지 → docs/eval/retrieval_benchmark.md
python -m evaluation.compare_rag --judge   # F2015 RAG 전후 비교 + 문장별 근거 검증 → docs/eval/rag_comparison.md
```

---

## 2. 기능

### 필수 (F2001 ~ F2012)
| 번호 | 기능 | 구현 |
|---|---|---|
| F2001 | 항목 메타데이터 적재 | Wikidata 앨범 2,000장. 앨범 1장 → 제목 · 아티스트(영/한) · 발매일 · 연대 · 장르(영/한) · 레이블 · 프로듀서 · 수상 · 위키 요약(한/영)을 묶은 색인 텍스트 1개 (`crate/data_prep/domain.py: item_text`) |
| F2002 | 메타데이터 색인 | `album_meta` 컬렉션, 앨범당 1청크, 청크 ID = Wikidata QID → 재색인해도 덮어쓰기 |
| F2003 | 검색어 추출 (프롬프트 1) | "외국 힙합 큐레이터" 역할, JSON 객체 `{rewrite_en, queries[]}` 출력. 앨범 자체 문서는 항상 포함 |
| F2004 | 외부 문서 수집 (프롬프트 2) | 위키백과 검색 후보의 제목 · 요약만 보고 선별 → 선별된 문서만 본문 수집. 앨범 자체 문서는 선별 · 길이 규칙보다 우선 |
| F2005 | 외부 문서 색인 | `album_docs` 컬렉션, 섹션 단위 분할 후 1,000자/200자 중복, 청크 ID `범위:문서ID:순번` |
| F2006 | 근거 검색 · 병합 | 메타데이터 청크는 항상 근거 1번, 문서 청크는 앨범(+참여 인물) 범위로 검색, 한국어 질문 + 영어 검색문 두 갈래 의미 검색 + 고유명사 어휘 검색(하이브리드), 인물 문서 거리 보정, ID · 본문 중복 제거, Top-k 설정 |
| F2007 | 근거 기반 답변 (프롬프트 3) | LangGraph `retrieve → generate` 2노드. 근거에 출처 유형(앨범 메타데이터/위키백과/MusicBrainz) 표시, 근거 없으면 "확인되지 않습니다" |
| F2008 | 근거 표시 | 본문의 `[근거 N]` 을 찾아 실제 인용된 근거만 제목 · 원문 링크와 함께 표시. 인용이 없으면 안내 |
| F2009 | 항목 선택 · 질의응답 | 앨범 목록 · 검색에서 선택, 앨범별 대화 기록 분리 |
| F2010 | 도메인 특화 기능 | **청취 가이드**(처음 듣는 사람을 위한 5개 소제목 가이드), **사실 판정**(소문 · 기록 · 수상 주장을 사실/거짓/일부 사실/확인 불가로 판정), **샘플 계보**(수록곡 → 샘플 원곡 → 같은 원곡을 쓴 크레이트 속 다른 앨범, MusicBrainz 근거) — 모두 근거 · 원문 링크 포함 |
| F2011 | 조건 기반 탐색 ("디깅") | 자연어 조건 → LLM 구조화(연도 · 장르 · 인물 · 레이블 · 키워드) → 메타데이터 필터 ∪ 벡터 후보 → LLM 검증 → 카드, 카드에서 바로 그 앨범 대화로 |
| F2012 | 진행 상태 · 안내 | 수집 · 생성 단계별 진행 표시, 색인 없음 · 키 누락 · DB 꺼짐 · 결과 없음 안내. 외국 힙합은 위험 도메인이 아니므로 면책 문구는 두지 않음 |

### 심화 (F2013 ~ F2016)
| 번호 | 기능 | 구현 |
|---|---|---|
| F2013 | 프론트엔드 직접 구현 | `apps/web` (HTML/CSS/JS) + `crate/api` (FastAPI, pydantic 스키마, SSE 스트리밍) |
| F2014 | MMR 검색 | `search_type: "mmr"`, `fetch_k 30 → top_k`, `lambda 0.5`. 화면에서 유사도/MMR 전환, 비교 리포트 `docs/eval/retrieval_comparison.md`, 검색 벤치마크(Hit@k · MRR) `docs/eval/retrieval_benchmark.md` |
| F2015 | RAG 전후 비교 | 대표 질문 7개를 RAG 없이/있이 답하게 해 사실 정확성 · 근거 제시 · 모름 인정 3기준 + RAG 답변의 문장별 근거 검증 비교 → `docs/eval/rag_comparison.md` |
| F2016 | 여러 문서 출처 결합 | 위키백과(서술형) + MusicBrainz(수록곡 · 크레딧 · 샘플, 구조형) + 인물 위키 문서. 출처마다 청킹 방식이 다르고 근거에 출처 종류 표시 |

### 그 밖의 화면 기능
- **두 앨범 비교**: "앨범 비교" 모드에서 다른 앨범을 고르면 두 앨범의 문서를 따로 검색해 항목별 비교표(발매 · 프로듀서 · 사운드 · 주제 · 평가 · 영향)와 공통점 · 차이를 근거 번호와 함께 답합니다
- **근거 검증**: 답변이 끝나면 근거 번호가 붙은 문장마다 인용 근거가 실제로 뒷받침하는지 다시 판정해 "검증 · 지지 7 · 부분 1" 배지와 문장별 이유를 보여줍니다
- **아티스트 · 프로듀서 페이지**: 디스코그래피 타임라인 · 프로듀서 참여작 · 자주 함께한 사람 · 인물 문서, 인물에 대한 질문(인물 문서 + 참여 앨범 문서 근거)
- **샘플 원곡 페이지**: 한 원곡을 샘플링한 크레이트 속 곡을 발매 순으로 보고, 그 샘플을 어떻게 썼는지 질문
- **이 앨범이 좋았다면**: 같은 프로듀서 · 같은 샘플 원곡 · 같은 스타일로 고른 다른 아티스트의 앨범 6장과 고른 이유(출처 표시)
- **오늘의 크레이트**: 첫 화면에서 그날의 앨범 12장이 비바람에 바랜 나무 크레이트(녹청 낀 황동 · 바랜 라벨 카드)에 꽂혀 있고, 판에 마우스를 올리면 위로 꺼내지며(LP 가 재킷에서 빠져나옴) 정보가 보이고, 누르면 그 앨범으로 이동합니다
- **대화 목록**: 왼쪽 목록의 ‘대화’ 탭에 앨범 · 인물 · 샘플 원곡별로 저장된 대화(마지막 질문 · 질문 수 · 시각)를 최근 순으로 보여주고, 누르면 그 대화로 돌아가 이어서 묻습니다
- **같은 질문 답변 캐시**: 이전 대화 없이 같은 질문을 같은 설정 · 같은 문서로 다시 하면 저장된 답변을 즉시 돌려줍니다(“저장된 답변” 표시, ‘새로 생성’ 가능). 설정 `cache.answers`
- **이어서 물어보기 칩**: 답변 아래에 답변 · 근거에 나온 대상으로 만든 후속 질문 3개
- **크레이트 정렬 · 분류**: 인기 · 최신 · 오래된 · 제목 순, 연대, 스타일(갱스터 · 트랩 · 재즈 · 컨셔스 …) · 지역(동부 · 서부 · 남부 …)
- **이어지는 질문**: "그 사람이 만든 다른 곡은?"처럼 앞 대화를 가리키는 질문을, 같은 앨범의 최근 대화로 풀어 완결된 질문으로 바꾼 뒤 검색 · 답변 (바꾼 질문을 답변 위에 표시)
- **샘플 계보**: 앨범의 수록곡별 샘플 원곡을 선으로 잇고, 같은 원곡을 쓴 크레이트 속 다른 앨범으로 이동 · 그 샘플에 대해 바로 질문. 컬렉션 화면에 "가장 많이 샘플링된 원곡"
- 답변을 생성되는 대로 표시(스트리밍), `[근거 N]` 에 마우스를 올리면 근거 원문 미리보기
- 모드별 색 구분(질의응답 · 청취 가이드 · 사실 판정)
- 휴대폰 · 태블릿 폭 대응: 한 줄 상단 바 · 모드 탭(가로 스크롤), 서랍형 크레이트 · 라이너 노트, 터치 화면에서는 근거 번호를 누르면 라이너 노트가 그 근거를 펼침
- 30초 미리듣기(iTunes) — 페이지를 옮겨도 계속 재생, 음량 조절, 턴테이블 애니메이션
- 실제 앨범 커버(Cover Art Archive), 컬렉션 대시보드(수집 작업 진행률 · 출처별 구성 · 연대 · 장르)

---

## 3. 데이터와 출처 (NF2007)

| 데이터 | 출처 | 이용 조건 |
|---|---|---|
| 앨범 메타데이터 2,000장 | Wikidata | CC0 1.0 |
| 앨범 · 인물 문서, 요약 | 한국어/영어 위키백과 | CC BY-SA 4.0 — 근거에 제목 · 원문 URL 표시 |
| 수록곡 · 크레딧 · 샘플 | MusicBrainz | 핵심 데이터 CC0 1.0 |
| 앨범 커버 | Cover Art Archive | 저작권은 권리자에게. 저장 · 가공 없이 URL 로만 표시, 출처 표시 |
| 30초 미리듣기 | iTunes Search API | 음원 저장 · 재배포 없이 URL 재생, "미리듣기 제공: Apple Music" 표시 |

자세한 수집 기준과 지키는 규칙은 [data/SOURCES.md](data/SOURCES.md). 가사 전문, SNS, 리뷰 사이트는 수집하지 않습니다.

---

## 4. 폴더 구조 (NF2005)

```
config/settings.json        모델 · 경로 · 청킹 · 검색 · 수집 설정 (코드 수정 없이 조정)
data/albums.json            앨범 메타데이터 (Wikidata)          data/SOURCES.md  출처 · 이용 조건
crate/
  core/                     설정 · LLM/임베딩 · 외부 API 세션(재시도 · 호출 간격 · User-Agent) · 작업 진행 기록
  data_prep/                ★ 도메인에 묶인 부분: 앨범 수집, 색인 텍스트, 프롬프트, 커버 · 미리듣기
  vectorstore/              Chroma 컬렉션 생성 · 조회, 메타데이터 색인
  collect/                  외부 문서 수집(위키백과 · MusicBrainz) · 청킹 · 색인 · 일괄 수집
  rag/                      검색 · 병합 · 근거 번호, LangGraph(retrieve → generate)
  service/                  질의응답 · 특화 기능 · 조건 탐색 · 샘플 계보 · 통계 (UI 공통)
  api/                      FastAPI 서버 · 요청/응답 스키마
apps/web/                   HTML · CSS · JS 프론트엔드
apps/streamlit/             Streamlit 앱
evaluation/                 F2014 · F2015 비교 스크립트, 대표 질문
tests/                      자동 테스트
docs/                       요구사항 정의서 · RAG 파이프라인 설계문서 · 검증 결과
```

다른 도메인으로 바꾸려면 `crate/data_prep/` 와 `config/settings.json` 만 고치면 됩니다.

## 5. 문서
- [요구사항 정의서](docs/01_요구사항_정의서.md)
- [RAG 파이프라인 설계문서](docs/02_RAG_파이프라인_설계문서.md)
- [검증 결과](docs/03_검증_결과.md)
