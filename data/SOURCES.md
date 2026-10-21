# 데이터 출처와 이용 조건 (NF2007)

| 데이터 | 출처 | 이용 조건 | 사용처 |
|---|---|---|---|
| 앨범 메타데이터 (아티스트, 발매일, 장르, 레이블, 프로듀서, 수상) | Wikidata (https://www.wikidata.org), SPARQL · wbgetentities API | CC0 1.0 (저작권 포기) | `data/albums.json`, 메타데이터 컬렉션 |
| 앨범 요약 (위키백과 문서 도입부) | 한국어/영어 위키백과 (https://ko.wikipedia.org, https://en.wikipedia.org) | CC BY-SA 4.0 (출처 표시, 동일조건 변경허락) | `data/albums.json` 의 `summary_ko`, `summary_en` |
| 외부 문서 (질문마다 수집하는 위키 문서 본문) | 한국어/영어 위키백과 API | CC BY-SA 4.0 | 문서 컬렉션, 근거 표시에 제목 · 원문 URL 동반 |
| 아티스트 · 프로듀서 문서 (인물 위키 문서 본문) | 한국어/영어 위키백과 API (문서 제목은 Wikidata sitelinks 로 찾음) | CC BY-SA 4.0 | 문서 컬렉션 (`item_id` = `E:<인물 QID>`), 해당 인물이 참여한 앨범 질문에서 함께 검색, 근거에 "위키백과 (인물)" 로 표시 |
| 수록곡 · 곡별 크레딧 · 샘플 관계 | MusicBrainz API (https://musicbrainz.org) | 핵심 데이터 CC0 1.0 (태그 · 평점 등 CC BY-NC-SA 보조 데이터는 사용하지 않음) | 문서 컬렉션 (출처 종류 `musicbrainz`) |
| 앨범 커버 이미지 | Cover Art Archive (https://coverartarchive.org, MusicBrainz release group 기준) | 커버 저작권은 각 아티스트 · 레이블에 있음. 앨범 식별용 썸네일로만 표시하고 이미지를 저장 · 가공하지 않으며 브라우저가 Cover Art Archive 에서 직접 불러온다. 화면에 출처 표시 | 화면의 앨범 슬리브 · 턴테이블 라벨 (RAG 근거로는 쓰지 않음) |
| 수록곡 30초 미리듣기 | iTunes Search API (https://itunes.apple.com/search) | Apple 이 제공하는 미리듣기를 홍보 목적 범위에서 재생. 음원 파일은 저장 · 재배포하지 않고 URL 만 쓰며, 화면에 "미리듣기 제공: Apple Music" 과 곡 · 앨범 링크를 표시 | 화면의 미리듣기 플레이어 (RAG 근거로는 쓰지 않음) |

## 수집 기준
- 힙합(Q11401) 하위 장르 중 록 · 메탈 계열을 제외한 핵심 힙합 장르가 달린 앨범 · 스튜디오 앨범 · 믹스테이프 · EP
- 영어 위키백과 문서가 있고, 위키 언어판 수(sitelinks)가 많은 순 (인지도 기준)
- 제외: 한국 아티스트, 래퍼(개인) 또는 힙합 그룹이 아닌 아티스트, various artists
- 규모: 앨범 2,000장. 인물 문서는 앨범 아티스트 전원 + 2장 이상에 참여한 프로듀서
- SNS · 리뷰 사이트 · 가사 사이트는 쓰지 않는다 (이용약관상 수집 · 재배포가 허용되지 않음)

## 이용 시 지키는 것
- 위키백과에서 가져온 텍스트는 근거로 표시할 때 문서 제목과 원문 URL 을 함께 보여준다 (CC BY-SA 출처 표시).
- 가사 전문은 수집 · 색인하지 않는다 (저작권).
- Wikimedia API 는 재시도 · 최소 호출 간격 · 연락처가 들어간 User-Agent 를 지켜 호출한다 (`crate/core/http.py`, NF2006).
- MusicBrainz API 는 초당 1회 이하로 호출하고(최소 간격 1.1초), 같은 User-Agent 를 쓴다.
