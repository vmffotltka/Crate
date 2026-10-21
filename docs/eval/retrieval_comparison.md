# 검색 방식 비교: 유사도 vs MMR (F2014)

- 생성: 2026-10-21 17:25
- 근거 수(Top-k): 8 · MMR 후보(fetch_k): 30 · λ(관련성 가중치): 0.5
- 임베딩: text-embedding-3-small · 청크: 1000/200자
- 중복도 = 고른 청크끼리의 평균 코사인 유사도 (낮을수록 서로 다른 내용을 담음)

## 요약

| 질문 | 앨범 | 유사도: 문서 / 섹션 / 중복도 | MMR: 문서 / 섹션 / 중복도 | 공통 청크 |
|---|---|---|---|---|
| q1 이 앨범은 그래미 올해의 앨범 후보에 올랐어? | My Beautiful Dark Twisted Fantasy | 4 / 8 / 0.497 | 5 / 8 / 0.381 | 4/8 |
| q2 발매 첫 주에 빌보드 200 몇 위로 데뷔했고, 몇 장이 팔렸어? | Illmatic | 3 / 7 / 0.497 | 3 / 7 / 0.464 | 3/8 |
| q3 제58회 그래미 어워드에서 이 앨범은 어떤 결과를 얻었어? | To Pimp a Butterfly | 2 / 6 / 0.531 | 4 / 8 / 0.357 | 2/8 |
| q4 앨범 제목 Aquemini는 무슨 뜻이야? | Aquemini | 3 / 5 / 0.66 | 3 / 6 / 0.576 | 4/8 |
| q5 N.Y. State of Mind는 누가 프로듀싱했고 어떤 곡을 샘플링했… | Illmatic | 2 / 5 / 0.738 | 3 / 6 / 0.524 | 5/8 |
| q6 이 앨범은 언제 어느 레이블에서 나왔고, 총괄 프로듀서는 누구야? | Ready to Die | 3 / 8 / 0.68 | 8 / 8 / 0.409 | 3/8 |

평균 — 유사도: 문서 2.833 · 섹션 6.5 · 중복도 0.6 / MMR: 문서 4.333 · 섹션 7.167 · 중복도 0.452

## Top-k 변화 (유사도 검색)

| 질문 | k=3 문서/섹션/중복도 | k=6 | k=10 |
|---|---|---|---|
| q1 | 3/3/0.338 | 4/6/0.43 | 4/10/0.52 |
| q2 | 2/3/0.512 | 3/6/0.498 | 3/8/0.495 |
| q3 | 2/3/0.466 | 2/5/0.51 | 2/8/0.533 |
| q4 | 2/2/0.684 | 2/4/0.683 | 3/7/0.651 |
| q5 | 1/2/0.761 | 1/4/0.751 | 2/6/0.689 |
| q6 | 2/3/0.677 | 2/6/0.798 | 4/10/0.642 |

## q1. My Beautiful Dark Twisted Fantasy — 이 앨범은 그래미 올해의 앨범 후보에 올랐어?

수집 문서 5건

| 순위 | 유사도 검색 | MMR |
|---|---|---|
| 1 | My Beautiful Dark Twisted Fantasy > 제작 배경 (wikipedia) | My Beautiful Dark Twisted Fantasy > 제작 배경 (wikipedia) |
| 2 | My Beautiful Dark Twisted Fantasy 수록곡 · 크레딧 > 트랙 6–7 (musicbrainz) | Grammy Award for Album of the Year > 개요 (wikipedia) |
| 3 | Grammy Award for Album of the Year > 개요 (wikipedia) | 칸예 웨스트 > 커리어 > 2016–2017: The Life of Pablo와 투어 취소 (wikipedia) |
| 4 | My Beautiful Dark Twisted Fantasy > 평가 (wikipedia) | My Beautiful Dark Twisted Fantasy 수록곡 · 크레딧 > 트랙 6–7 (musicbrainz) |
| 5 | 칸예 웨스트 > 커리어 > 2016–2017: The Life of Pablo와 투어 취소 (wikipedia) | Grammy Award for Album of the Year > Achievements (wikipedia) |
| 6 | My Beautiful Dark Twisted Fantasy 수록곡 · 크레딧 > 트랙 8–9 (musicbrainz) | My Beautiful Dark Twisted Fantasy > 개요 (wikipedia) |
| 7 | My Beautiful Dark Twisted Fantasy 수록곡 · 크레딧 > 트랙 10–11 (musicbrainz) | 53rd Annual Grammy Awards > 개요 (wikipedia) |
| 8 | My Beautiful Dark Twisted Fantasy 수록곡 · 크레딧 > 트랙 3–4 (musicbrainz) | 53rd Annual Grammy Awards > Awards > General (wikipedia) |

## q2. Illmatic — 발매 첫 주에 빌보드 200 몇 위로 데뷔했고, 몇 장이 팔렸어?

수집 문서 17건

| 순위 | 유사도 검색 | MMR |
|---|---|---|
| 1 | Illmatic > 상업적 성과 (wikipedia) | Illmatic > 상업적 성과 (wikipedia) |
| 2 | Illmatic > 개요 (wikipedia) | Billboard 200 > History > Bubbling Under the Top LPs (wikipedia) |
| 3 | Billboard 200 > 개요 (wikipedia) | Billboard 200 > Additional milestones (wikipedia) |
| 4 | Billboard 200 > Additional milestones (wikipedia) | Good Kid, M.A.A.D City > Marketing and sales (wikipedia) |
| 5 | Illmatic > 개요 (wikipedia) | Billboard 200 > 개요 (wikipedia) |
| 6 | Billboard 200 > Album milestones > Largest jumps to number one (wikipedia) | Billboard 200 > Additional milestones (wikipedia) |
| 7 | Billboard 200 > Additional milestones (wikipedia) | Billboard 200 > Album milestones > Largest jumps to number one (wikipedia) |
| 8 | Billboard 200 > History (wikipedia) | Billboard 200 > History > Catalog albums (wikipedia) |

## q3. To Pimp a Butterfly — 제58회 그래미 어워드에서 이 앨범은 어떤 결과를 얻었어?

수집 문서 10건

| 순위 | 유사도 검색 | MMR |
|---|---|---|
| 1 | 58th Annual Grammy Awards > Nominees and winners (wikipedia) | 58th Annual Grammy Awards > Nominees and winners (wikipedia) |
| 2 | 58th Annual Grammy Awards > Nominees and winners > General (wikipedia) | To Pimp a Butterfly > 평가 (wikipedia) |
| 3 | To Pimp a Butterfly > 수상 이력 (wikipedia) | 퍼렐 윌리엄스 > 일생 > 독자적인 활동 (wikipedia) |
| 4 | 58th Annual Grammy Awards > 개요 (wikipedia) | 58th Annual Grammy Awards > Nominees and winners > Dance/Electronic (wikipedia) |
| 5 | 58th Annual Grammy Awards > 개요 (wikipedia) | 58th Annual Grammy Awards > Nominees and winners > Music for Visual Media (wikipedia) |
| 6 | 58th Annual Grammy Awards > Nominees and winners > Dance/Electronic (wikipedia) | To Pimp a Butterfly 수록곡 · 크레딧 > 트랙 15–16 (musicbrainz) |
| 7 | 58th Annual Grammy Awards > Nominees and winners > Musical Theatre (wikipedia) | 58th Annual Grammy Awards > 개요 (wikipedia) |
| 8 | 58th Annual Grammy Awards > Nominees and winners > General (wikipedia) | 58th Annual Grammy Awards > Nominees and winners > Packaging (wikipedia) |

## q4. Aquemini — 앨범 제목 Aquemini는 무슨 뜻이야?

수집 문서 3건

| 순위 | 유사도 검색 | MMR |
|---|---|---|
| 1 | Aquemini > 개요 (wikipedia) | Aquemini > 개요 (wikipedia) |
| 2 | Aquemini > 개요 (wikipedia) | Aquemini > 개요 (wikipedia) |
| 3 | Aquemini > 개요 (wikipedia) | Aquemini 수록곡 · 크레딧 > 트랙 12–14 (musicbrainz) |
| 4 | Aquemini > 개요 (wikipedia) | Aquemini > Personnel (wikipedia) |
| 5 | Aquemini > Musical style and lyrics (wikipedia) | Aquemini > Legacy (wikipedia) |
| 6 | Aquemini > Release (wikipedia) | Aquemini > 개요 (wikipedia) |
| 7 | Aquemini > Musical style and lyrics (wikipedia) | Aquemini > 개요 (wikipedia) |
| 8 | Aquemini 수록곡 · 크레딧 > 트랙 1–3 (musicbrainz) | Aquemini > Musical style and lyrics (wikipedia) |

## q5. Illmatic — N.Y. State of Mind는 누가 프로듀싱했고 어떤 곡을 샘플링했어?

수집 문서 17건

| 순위 | 유사도 검색 | MMR |
|---|---|---|
| 1 | N.Y. State of Mind > Music (wikipedia) | N.Y. State of Mind > Music (wikipedia) |
| 2 | N.Y. State of Mind > 개요 (wikipedia) | N.Y. State of Mind > 개요 (wikipedia) |
| 3 | N.Y. State of Mind > 개요 (wikipedia) | Chung King Studios > 개요 (wikipedia) |
| 4 | N.Y. State of Mind > Recording (wikipedia) | N.Y. State of Mind > Legacy (wikipedia) |
| 5 | N.Y. State of Mind > Legacy (wikipedia) | N.Y. State of Mind > Legacy (wikipedia) |
| 6 | N.Y. State of Mind > Legacy (wikipedia) | N.Y. State of Mind > Recording (wikipedia) |
| 7 | Illmatic > Songs (wikipedia) | Pete Rock > Biography > Early life (wikipedia) |
| 8 | N.Y. State of Mind > Legacy (wikipedia) | N.Y. State of Mind > Legacy (wikipedia) |

## q6. Ready to Die — 이 앨범은 언제 어느 레이블에서 나왔고, 총괄 프로듀서는 누구야?

수집 문서 4건

| 순위 | 유사도 검색 | MMR |
|---|---|---|
| 1 | Ready to Die 수록곡 · 크레딧 > 트랙 B4–C2 (musicbrainz) | Ready to Die 수록곡 · 크레딧 > 트랙 B4–C2 (musicbrainz) |
| 2 | Ready to Die 수록곡 · 크레딧 > 트랙 A1–A3 (musicbrainz) | Pete Rock > Affiliates > Proteges (wikipedia) |
| 3 | 노토리어스 B.I.G. > 성공 (wikipedia) | Trackmasters > History > 1995−2000: Commercial success and Trackmasters label (wikipedia) |
| 4 | Ready to Die 수록곡 · 크레딧 > 트랙 D2–D4 (musicbrainz) | Sean Combs > Career > 2018–2024: Love, Love Records and The Love Album: Off the Grid (wikipedia) |
| 5 | Ready to Die 수록곡 · 크레딧 > 트랙 A4–A5 (musicbrainz) | Easy Mo Bee > Biography > Early career (wikipedia) |
| 6 | Ready to Die 수록곡 · 크레딧 > 트랙 C3–D1 (musicbrainz) | 노토리어스 B.I.G. > 출생과 데뷔 (wikipedia) |
| 7 | Ready to Die > 상업 실적 (wikipedia) | Ready to Die > 상업 실적 (wikipedia) |
| 8 | 노토리어스 B.I.G. > 출생과 데뷔 (wikipedia) | Ready to Die > Singles (wikipedia) |
