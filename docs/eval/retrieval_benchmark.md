# 검색 벤치마크: 답이 든 청크가 Top-k 에 들어오는가

- 생성: 2026-10-22 11:34
- 질문 10개 · Top-k 8 · 임베딩 text-embedding-3-small · 검색문 계획 모델 gpt-6-luna
- 정답 청크: 질문마다 정한 표현(answer_keys)이 들어 있는 청크 · 대소문자 무시
- Hit@k: 정답 청크가 Top-k 안에 있는 질문 비율 · MRR: 첫 정답 청크 순위의 역수 평균 · 정답 청크 수: Top-k 중 평균

## 요약

| 검색 구성 | Hit@3 | Hit@8 | MRR | 정답 청크 수 |
|---|---|---|---|---|
| 한국어 질문만 | 70% | 80% | 0.542 | 2.3 |
| + 영어 검색문 · min | 80% | 90% | 0.658 | 2.6 |
| + 영어 검색문 · RRF | 70% | 90% | 0.650 | 3.0 |
| + 영어 검색문 · 교차 | 80% | 90% | 0.658 | 3.0 |
| **하이브리드 (기본값)** | 80% | 100% | 0.683 | 3.4 |
| 하이브리드 + MMR | 70% | 80% | 0.620 | 2.4 |

## 질문별 첫 정답 청크 순위

| 질문 | 한국어 질문만 | + 영어 검색문 · min | + 영어 검색문 · RRF | + 영어 검색문 · 교차 | 하이브리드 (기본값) | 하이브리드 + MMR |
|---|---|---|---|---|---|---|
| r1 My Beautiful Dark Twisted Fantasy: 이 앨범은 그래미 올해의 앨범 후보에 올랐어? | 3위 (1개) | 1위 (4개) | 2위 (4개) | 1위 (4개) | 1위 (5개) | 1위 (5개) |
| r2 Illmatic: 발매 첫 주에 빌보드 200 몇 위로 데뷔했고, 몇 장… | 1위 (3개) | 1위 (2개) | 1위 (4개) | 1위 (4개) | 1위 (3개) | 1위 (3개) |
| r3 To Pimp a Butterfly: 제58회 그래미 어워드에서 이 앨범은 어떤 결과를 얻었… | 3위 (1개) | 2위 (2개) | 4위 (2개) | 3위 (3개) | 4위 (2개) | 5위 (2개) |
| r4 Aquemini: 앨범 제목 Aquemini는 무슨 뜻이야? | 4위 (1개) | 4위 (2개) | 4위 (2개) | 4위 (2개) | 4위 (2개) | 없음 |
| r5 Illmatic: N.Y. State of Mind는 누가 프로듀싱했고 … | 1위 (3개) | 1위 (3개) | 1위 (3개) | 1위 (3개) | 1위 (4개) | 1위 (2개) |
| r6 Ready to Die: 이 앨범은 언제 어느 레이블에서 나왔고, 총괄 프로듀서… | 없음 | 없음 | 없음 | 없음 | 3위 (3개) | 2위 (1개) |
| r7 To Pimp a Butterfly: 이 앨범에 참여한 재즈 뮤지션들과 그 역할을 알려줘 | 1위 (8개) | 2위 (3개) | 1위 (5개) | 2위 (4개) | 2위 (4개) | 2위 (4개) |
| r8 Good Kid, M.A.A.D City: 이 앨범의 콘셉트와 스토리텔링 구조를 설명해줘 | 없음 | 1위 (3개) | 2위 (3개) | 1위 (3개) | 1위 (4개) | 1위 (3개) |
| r9 Doggystyle: 이 앨범은 발매 첫 주에 몇 장 팔렸어? | 2위 (1개) | 3위 (1개) | 1위 (1개) | 2위 (1개) | 2위 (1개) | 없음 |
| r10 The Chronic: The Chronic이 G-funk에 어떤 영향을 줬어… | 1위 (5개) | 1위 (6개) | 1위 (6개) | 1위 (6개) | 1위 (6개) | 1위 (4개) |

## 질문별 검색 결과 (하이브리드 기본값)

### r1. My Beautiful Dark Twisted Fantasy — 이 앨범은 그래미 올해의 앨범 후보에 올랐어?

영어 검색문: Was Kanye West's My Beautiful Dark Twisted Fantasy nominated for the Grammy Award for Album of the Year? · 키워드: Grammy Award for Album of the Year · 정답 표현: Album of the Year

| 순위 | 청크 | 언어 | 정답 |
|---|---|---|---|
| 1 | None > Industry awards | en | ✅ |
| 2 | None > 제작 배경 | ko |  |
| 3 | None > 개요 | en | ✅ |
| 4 | None > Industry awards | en | ✅ |
| 5 | None > Process | en | ✅ |
| 6 | None > Industry awards | en |  |
| 7 | None > 트랙 6–7 | - |  |
| 8 | None > Achievements | en | ✅ |

### r2. Illmatic — 발매 첫 주에 빌보드 200 몇 위로 데뷔했고, 몇 장이 팔렸어?

영어 검색문: What position did Nas's Illmatic debut at on the Billboard 200, and how many copies did it sell in its first week? · 키워드: Billboard 200, first week · 정답 표현: number 12, 12위, 59,000

| 순위 | 청크 | 언어 | 정답 |
|---|---|---|---|
| 1 | None > 개요 | en | ✅ |
| 2 | None > Additional milestones | en |  |
| 3 | None > Commercial performance | en | ✅ |
| 4 | None > 상업적 성과 | ko | ✅ |
| 5 | None > Year-end charts | en |  |
| 6 | None > Commercial performance | en |  |
| 7 | None > Career > 1989–1994: Early career and Illmatic | en |  |
| 8 | None > Career > 1989–1994: Early career and Illmatic | en |  |

### r3. To Pimp a Butterfly — 제58회 그래미 어워드에서 이 앨범은 어떤 결과를 얻었어?

영어 검색문: What results did To Pimp a Butterfly achieve at the 58th Annual Grammy Awards? · 키워드: 58th Annual Grammy Awards · 정답 표현: Best Rap Album, 최고의 랩 음반

| 순위 | 청크 | 언어 | 정답 |
|---|---|---|---|
| 1 | None > Critical reception > Accolades | en |  |
| 2 | None > Nominees and winners | en |  |
| 3 | None > 개요 | en |  |
| 4 | None > 개요 | en | ✅ |
| 5 | None > 개요 | en | ✅ |
| 6 | None > Critical reception > Accolades | en |  |
| 7 | None > Nominees and winners > General | en |  |
| 8 | None > Nominees and winners > General | en |  |

### r4. Aquemini — 앨범 제목 Aquemini는 무슨 뜻이야?

영어 검색문: What does the album title Aquemini mean? · 키워드: - · 정답 표현: Aquarius, 물병자리

| 순위 | 청크 | 언어 | 정답 |
|---|---|---|---|
| 1 | None > 개요 | en |  |
| 2 | None > 개요 | en |  |
| 3 | None > Musical style and lyrics | en |  |
| 4 | None > 개요 | en | ✅ |
| 5 | None > Musical style and lyrics | en |  |
| 6 | None > Critical reception | en |  |
| 7 | None > History > 1996–1999: Breakthrough with ATLiens and Aquemini | en | ✅ |
| 8 | None > Critical reception | en |  |

### r5. Illmatic — N.Y. State of Mind는 누가 프로듀싱했고 어떤 곡을 샘플링했어?

영어 검색문: Who produced Nas's "N.Y. State of Mind," and which songs did it sample? · 키워드: N.Y. State of Mind · 정답 표현: Mind Rain

| 순위 | 청크 | 언어 | 정답 |
|---|---|---|---|
| 1 | None > 개요 | en | ✅ |
| 2 | None > 트랙 1–5 | - | ✅ |
| 3 | None > Songs | en | ✅ |
| 4 | None > Music | en | ✅ |
| 5 | None > Recording | en |  |
| 6 | None > Legacy | en |  |
| 7 | None > 개요 | en |  |
| 8 | None > Legacy | en |  |

### r6. Ready to Die — 이 앨범은 언제 어느 레이블에서 나왔고, 총괄 프로듀서는 누구야?

영어 검색문: When was Ready to Die released, on which record label, and who was its executive producer? · 키워드: release date, record label, executive producer · 정답 표현: executive producer

| 순위 | 청크 | 언어 | 정답 |
|---|---|---|---|
| 1 | None > Commercial performance | en |  |
| 2 | None > 상업 실적 | ko |  |
| 3 | None > Background and recording | en | ✅ |
| 4 | None > 개요 | en |  |
| 5 | None > 트랙 B4–C2 | - |  |
| 6 | None > Background and composition | en | ✅ |
| 7 | None > Legacy | en |  |
| 8 | None > 2015 > Pusha T – King Push – Darkest Before Dawn: The Prelude | en | ✅ |

### r7. To Pimp a Butterfly — 이 앨범에 참여한 재즈 뮤지션들과 그 역할을 알려줘

영어 검색문: Which jazz musicians contributed to To Pimp a Butterfly, and what roles did they have? · 키워드: jazz musicians, roles · 정답 표현: Kamasi, Glasper, Terrace Martin

| 순위 | 청크 | 언어 | 정답 |
|---|---|---|---|
| 1 | None > Personnel | en |  |
| 2 | None > 트랙 15–16 | - | ✅ |
| 3 | None > Career > Collaborations | en | ✅ |
| 4 | None > Musical style | en | ✅ |
| 5 | None > Credits and personnel | en |  |
| 6 | None > 트랙 13–14 | - | ✅ |
| 7 | None > Track listing | en |  |
| 8 | None > 개요 | en |  |

### r8. Good Kid, M.A.A.D City — 이 앨범의 콘셉트와 스토리텔링 구조를 설명해줘

영어 검색문: What are the concept and storytelling structure of Kendrick Lamar's Good Kid, M.A.A.D City? · 키워드: concept album, storytelling · 정답 표현: short film, concept album, narrative

| 순위 | 청크 | 언어 | 정답 |
|---|---|---|---|
| 1 | None > Music and lyrics | en | ✅ |
| 2 | None > 트랙 리스트 | ko |  |
| 3 | None > 개요 | en | ✅ |
| 4 | None > Music and lyrics | en | ✅ |
| 5 | None > Critical reception > Academic reception | en |  |
| 6 | None > 배경 | ko |  |
| 7 | None > 개요 | en | ✅ |
| 8 | None > Music and lyrics | en |  |

### r9. Doggystyle — 이 앨범은 발매 첫 주에 몇 장 팔렸어?

영어 검색문: How many copies did Snoop Dogg's Doggystyle sell in its first week? · 키워드: first week · 정답 표현: 806,858

| 순위 | 청크 | 언어 | 정답 |
|---|---|---|---|
| 1 | None > Commercial performance | en |  |
| 2 | None > 개요 | en | ✅ |
| 3 | None > Commercial performance | en |  |
| 4 | None > 개요 | en |  |
| 5 | None > 개요 | en |  |
| 6 | None > 개요 | en |  |
| 7 | None > 트랙 1–7 | - |  |
| 8 | None > Critical reception | en |  |

### r10. The Chronic — The Chronic이 G-funk에 어떤 영향을 줬어?

영어 검색문: What influence did The Chronic have on G-funk? · 키워드: G-funk · 정답 표현: G-funk

| 순위 | 청크 | 언어 | 정답 |
|---|---|---|---|
| 1 | None > Music > Production | en | ✅ |
| 2 | None > Music > Production | en | ✅ |
| 3 | None > Legacy | en | ✅ |
| 4 | None > Music > Production | en |  |
| 5 | None > 개요 | en | ✅ |
| 6 | None > Legacy | en | ✅ |
| 7 | None > Critical reception | en |  |
| 8 | None > Singles | en | ✅ |
