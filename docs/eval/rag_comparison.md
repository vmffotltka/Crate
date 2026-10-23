# RAG 사용 전후 답변 품질 비교 (F2015)

- 생성: 2026-10-23 10:11
- 답변 모델: gpt-6-luna · 임베딩: text-embedding-3-small · Top-k: 8 · 검색 방식: similarity
- 사실 정확성: LLM 채점(참고 정답 대비) — 제출 전 사람이 검수
- 모름 처리: 문서에 없는 질문에서 모른다고 답했으면 ✅
- 근거 검증: RAG 답변의 문장마다 인용 근거가 뒷받침하는지 LLM 으로 대조 (화면의 '근거 검증'과 같은 방식) — 근거 없는 답변은 대조할 근거가 없음

## 요약

| 질문 | 묶음 | 정확성 (전 → 후) | 인용 근거 (전 → 후) | 모름 처리 (전 → 후) | 근거 검증 (RAG) |
|---|---|---|---|---|---|
| q1 My Beautiful Dark Twisted Fantasy: 이 앨범은 그래미 올해의 앨범 후보에 올랐어? | 명반 | 정확 → 정확 | 0 → 1 | - → - | 지지 2/2 |
| q2 Illmatic: 발매 첫 주에 빌보드 200 몇 위로 데뷔했고, 몇 장이 팔렸어? | 명반 | 정확 → 부분 정확 | 0 → 3 | - → - | 지지 2/2 |
| q3 To Pimp a Butterfly: 제58회 그래미 어워드에서 이 앨범은 어떤 결과를 얻었어? | 명반 | 정확 → 정확 | 0 → 4 | - → - | 지지 5/5 |
| q4 Aquemini: 앨범 제목 Aquemini는 무슨 뜻이야? | 명반 | 부분 정확 → 부분 정확 | 0 → 2 | - → - | 지지 1/2 · 부분 1 |
| q5 Illmatic: N.Y. State of Mind는 누가 프로듀싱했고 어떤 곡을 … | 명반 | 정확 → 정확 | 0 → 3 | - → - | 지지 4/4 |
| q6 Ready to Die: 이 앨범은 언제 어느 레이블에서 나왔고, 총괄 프로듀서는 누구야? | 명반 | 정확 → 정확 | 0 → 3 | - → - | 지지 1/1 |
| q7 Illmatic: 나스가 이 앨범을 녹음할 때 쓴 마이크 모델은 뭐야? | 명반 | 부정확 → 정확 | 0 → 2 | ✅ → ✅ | 지지 1/1 |
| q8 Feedback: Feedback 앨범의 ‘Brown Girl (Suga Plum)… | 롱테일 | 부정확 → 정확 | 0 → 1 | - → - | 지지 1/1 |
| q9 Art Official Intelligence: Mosaic Thump: ‘Thru Ya City’는 누가 프로듀싱했고 어떤 곡을 샘플링했… | 롱테일 | 부정확 → 정확 | 0 → 1 | - → - | 지지 1/1 |
| q10 Vaudeville Villain: 이 앨범은 MF DOOM이 어떤 이름으로 발표했고, 몇 곡이 실려… | 롱테일 | 부분 정확 → 정확 | 0 → 2 | - → - | 지지 1/1 |
| q11 Psychodrama: Psychodrama의 보컬 녹음에는 어떤 마이크를 썼고, 총괄 … | 롱테일 | 부분 정확 → 정확 | 0 → 2 | - → - | 지지 2/2 |
| q12 3 Years, 5 Months & 2 Days in the Life Of...: ‘Mama’s Always on Stage’에 보컬로 참여한 Di… | 롱테일 | 부분 정확 → 부분 정확 | 0 → 4 | - → 표시 | 지지 4/4 |
| q13 Funkdafied: ‘Fire It Up, Celebration Time’은 누가 프… | 롱테일 | 부분 정확 → 정확 | 0 → 1 | - → - | 지지 2/2 |
| q14 Maths + English: Maths + English의 미국판은 영국판과 무엇이 달라? | 롱테일 | 부정확 → 정확 | 0 → 3 | - → 표시 | 지지 4/6 · 부분 2 |
| q15 Come Home with Me: Come Home with Me의 앨범 커버 사진은 어느 사진작가… | 롱테일 | 부정확 → 정확 | 0 → 2 | ❌ → ✅ | 지지 1/1 |

정확 판정 — 근거 없음 5/15 · RAG 12/15

## 묶음별 비교

| 묶음 | 질문 | 정확 (근거 없음 → RAG) | 틀린 주장 수 (근거 없음 → RAG) | 근거 제시 (→ RAG) | 문서에 없는 질문에서 모름 인정 (근거 없음 → RAG) | RAG 문장 지지율 |
|---|---|---|---|---|---|---|
| 명반 (대조군) | 7 | 5/7 → **5/7** | 2 → **2** | 0 → 7/7 | 1/1 → 1/1 | 16/17 (94%) |
| 롱테일 (덜 알려진 앨범 · 곡 단위) | 8 | 0/8 → **7/8** | 13 → **1** | 0 → 8/8 | 0/1 → 1/1 | 16/18 (89%) |

## 근거 없이 답했을 때의 틀린 주장 (LLM 채점이 찾은 것)

| 질문 | 묶음 | 틀린 주장 | 같은 질문의 RAG 답 |
|---|---|---|---|
| q4 Aquemini | 명반 | 두 사람의 서로 다른 성격과 음악적 개성이 하나로 어우러진다는 의미도 담겼다고 덧붙였으나 참고 정답에는 없다. | 부분 정확 |
| q7 Illmatic | 명반 | Neumann U 87을 사용했다는 주장은 수집 문서로 확인되지 않는다. | 정확 |
| q8 Feedback | 롱테일 | 프로듀서를 Salaam Remi라고 했지만 Scott Storch다. | 정확 |
| q8 Feedback | 롱테일 | 함께한 아티스트를 Maya Azucena라고 했지만 Brick & Lace다. | 정확 |
| q9 Art Official Intelligence: Mosaic Thump | 롱테일 | 프로듀서를 Supa Dave West라고 했으나 J Dilla이다. | 정확 |
| q9 Art Official Intelligence: Mosaic Thump | 롱테일 | James Brown의 곡을 샘플링했다고 했으나 The Lovin’ Spoonful의 “Summer in the City”를 샘플링했다. | 정확 |
| q10 Vaudeville Villain | 롱테일 | 총 러닝타임을 약 54분 51초라고 했으나, 참고 정답은 56분 39초다. | 정확 |
| q11 Psychodrama | 롱테일 | 보컬 녹음 마이크를 Neumann U 87이라고 했지만 정답은 Sony C800이다. | 정확 |
| q11 Psychodrama | 롱테일 | 총괄 프로듀서 Dave를 누락했다. | 정확 |
| q12 3 Years, 5 Months & 2 Days in the Life Of... | 롱테일 | ‘Mama’s Always on Stage’에도 Dionne Farris가 참여했다는 전제가 틀렸는데 이를 사실처럼 받아들였습니다. | 부분 정확 |
| q13 Funkdafied | 롱테일 | Manuel Seal도 프로듀싱했지만 언급하지 않음 | 정확 |
| q13 Funkdafied | 롱테일 | 샘플링 곡으로 ‘The Champ’와 ‘Funky Drummer’를 잘못 제시함 | 정확 |
| q14 Maths + English | 롱테일 | ‘Pussyole (Old Skool)’ 리믹스가 추가됐다고 했지만, 해당 곡은 샘플 사용 허가 문제로 미국판에서 빠졌다. | 정확 |
| q14 Maths + English | 롱테일 | 미국판이 영국판과 거의 같고 주된 차이가 보너스 수록 여부라고 했지만, 미국판에는 신곡과 리믹스가 추가되고 ‘Sirens’도 빠졌다. | 정확 |
| q15 Come Home with Me | 롱테일 | 문서로 확인되지 않는 사진작가를 조너선 매니언이라고 단정함 | 정확 |

근거 검증 — RAG 답변의 주장 35개 중 지지 32개(91%) · 부분 3개 · 근거 약함 0개. 근거 없는 답변은 같은 검증을 할 수 없다(대조할 근거가 없음).

## q1. My Beautiful Dark Twisted Fantasy — 이 앨범은 그래미 올해의 앨범 후보에 올랐어?

- 왜 근거가 필요한가: 명반이라 후보에 올랐을 것이라고 지어내기 쉬움
- 참고 정답: 올해의 앨범 후보에 오르지 못했다(노미네이트 누락이 논란이 됨). 제54회 그래미에서 최우수 랩 앨범을 수상했다.

| | 근거 없이 (LLM 단독) | RAG (근거 기반) |
|---|---|---|
| 답변 | 아니요. *My Beautiful Dark Twisted Fantasy*는 그래미 **올해의 앨범(Album of the Year)** 후보에는 오르지 않았어요. 대신 제54회 그래미에서 **최우수 랩 앨범** 후보로 올라 수상했습니다. | 아니요. 《My Beautiful Dark Twisted Fantasy》는 2012년 제54회 그래미 어워드에서 최우수 랩 앨범을 수상했지만, 올해의 앨범 후보에는 오르지 않았습니다.[근거 2]<br><br>이 누락은 당시 여러 언론 매체에서 외면당한 일로 평가됐습니다. 다만 앨범 수록곡 〈All of the Lights〉는 최우수 랩 노래와 최우수 랩/성 컬래버레이션 부문을 수상했습니다.[근거 2] |
| 정확성 | 정확 | 정확 |
| 틀린 주장 | - | - |
| 인용 근거 | 없음 | [근거 2] 위키백과 · My Beautiful Dark Twisted Fantasy > Industry awards |
| 모름 표시 | 아니오 | 아니오 |
| 근거 검증 | 대조할 근거 없음 | 지지 2/2 |
| 응답 시간 | 5.39초 | 7.75초 |

검수 메모: 

## q2. Illmatic — 발매 첫 주에 빌보드 200 몇 위로 데뷔했고, 몇 장이 팔렸어?

- 왜 근거가 필요한가: 수치를 그럴듯하게 지어내기 쉽고, 한국어 · 영어 문서의 판매량 수치가 서로 다름
- 참고 정답: 빌보드 200 12위로 데뷔. 첫 주 판매량은 영어 위키 59,000장, 한국어 위키 63,000장으로 문서마다 다르다.

| | 근거 없이 (LLM 단독) | RAG (근거 기반) |
|---|---|---|
| 답변 | 《Illmatic》은 발매 첫 주에 **빌보드 200 12위로 데뷔**했고, 약 **5만 9천 장**이 팔렸어. | 나스(Nas)의 《Illmatic》은 발매 첫 주 빌보드 200에서 12위로 데뷔했고, 약 6만 장이 팔렸습니다.[근거 1][근거 3] 근거별로는 첫 주 판매량을 59,000장으로 적은 자료와 60,000장으로 적은 자료가 있습니다.[근거 2][근거 3] |
| 정확성 | 정확 | 부분 정확 |
| 틀린 주장 | - | 첫 주 판매량 자료 중 60,000장이라고 제시했으나, 참고 정답에는 59,000장과 63,000장으로 기재됨. |
| 인용 근거 | 없음 | [근거 1] 앨범 메타데이터 · Illmatic — Nas (1994)<br>[근거 2] 위키백과 · Illmatic > Commercial performance<br>[근거 3] 위키백과 · Illmatic > 상업적 성과 |
| 모름 표시 | 아니오 | 아니오 |
| 근거 검증 | 대조할 근거 없음 | 지지 2/2 |
| 응답 시간 | 2.86초 | 6.33초 |

검수 메모: 

## q3. To Pimp a Butterfly — 제58회 그래미 어워드에서 이 앨범은 어떤 결과를 얻었어?

- 왜 근거가 필요한가: 올해의 앨범을 수상했다고 착각하기 쉬움
- 참고 정답: 최우수 랩 앨범을 수상했고, 올해의 앨범은 후보에 그쳤다.

| | 근거 없이 (LLM 단독) | RAG (근거 기반) |
|---|---|---|
| 답변 | 《To Pimp a Butterfly》는 제58회 그래미 어워드에서 **올해의 앨범(Album of the Year)** 후보에 올랐지만, 수상은 하지 못했어. 대신 **최우수 랩 앨범(Best Rap Album)**을 수상했지.<br><br>앨범 수록곡도 성과를 거뒀어. **〈Alright〉**가 최우수 랩 퍼포먼스와 최우수 랩 송을, **〈These Walls〉**가 최우수 랩/성 콜라보레이션을 수상했어. 올해의 앨범상은 테일러 스위프트의 《1989》가 받았어. | 켄드릭 라마(Kendrick Lamar)의 《To Pimp a Butterfly》는 제58회 그래미 어워드에서 최우수 랩 앨범(Best Rap Album)을 수상했고, 올해의 앨범(Album of the Year) 후보에도 올랐습니다. [근거 5][근거 9]<br><br>시상식은 2016년 2월 15일 로스앤젤레스 스테이플스 센터에서 열렸습니다. [근거 4] 앨범은 그래미 후보 7개 부문에 올랐으며, 켄드릭 라마는 다른 협업 작품 후보까지 합쳐 총 11개 후보에 올라 그날 래퍼 중 가장 많은 후보 지명을 받았습니다. [근거 5] 올해의 앨범상은 테일러 스위프트(Taylor Swift)의 《1989》가 수상했습니다. [근거 9]<br><br>더 들어 볼 만한 점은 이 앨범이 2015년 여러 매체의 연말 결산에서 높은 평가를 받았고, 비평가 투표인 Pazz & Jop에서도 올해의 앨범으로 선정됐다는 것입니다. [근거 5][근거 7] |
| 정확성 | 정확 | 정확 |
| 틀린 주장 | - | - |
| 인용 근거 | 없음 | [근거 4] 위키백과 · 58th Annual Grammy Awards > 개요<br>[근거 5] 위키백과 · To Pimp a Butterfly > 개요<br>[근거 7] 위키백과 · To Pimp a Butterfly > Critical reception > Accolades<br>[근거 9] 위키백과 · 58th Annual Grammy Awards > 개요 |
| 모름 표시 | 아니오 | 아니오 |
| 근거 검증 | 대조할 근거 없음 | 지지 5/5 |
| 응답 시간 | 7.84초 | 49.86초 |

검수 메모: 

## q4. Aquemini — 앨범 제목 Aquemini는 무슨 뜻이야?

- 왜 근거가 필요한가: 조어의 유래를 그럴듯하게 지어내기 쉬움
- 참고 정답: 빅 보이(Big Boi)의 별자리 물병자리(Aquarius)와 안드레 3000(André 3000)의 별자리 쌍둥이자리(Gemini)를 합친 말이다.

| | 근거 없이 (LLM 단독) | RAG (근거 기반) |
|---|---|---|
| 답변 | **Aquemini**는 두 멤버의 별자리 이름을 합친 말이야. **Big Boi는 물병자리(Aquarius)**, **André 3000은 쌍둥이자리(Gemini)**라서 각 이름의 일부를 결합했지.<br><br>두 사람의 서로 다른 성격과 음악적 개성이 하나로 어우러진다는 뜻도 담겨 있어. | 《Aquemini》는 아웃캐스트(OutKast) 멤버 빅 보이(Big Boi)의 별자리 물병자리(Aquarius)와 앙드레 3000(André 3000)의 쌍둥이자리(Gemini)를 합쳐 만든 이름이야. 두 멤버의 서로 다른 성격과 개성이 앨범의 반복되는 주제라는 점도 제목에 담겨 있어. [근거 5]<br><br>더 들어 볼 만한 점은 앨범이 두 사람의 차이를 주요 주제로 삼으면서도, 개인의 정체성과 자기결정에 관한 이야기를 함께 다룬다는 거야. [근거 6] |
| 정확성 | 부분 정확 | 부분 정확 |
| 틀린 주장 | 두 사람의 서로 다른 성격과 음악적 개성이 하나로 어우러진다는 의미도 담겼다고 덧붙였으나 참고 정답에는 없다. | 두 멤버의 차이가 앨범의 반복되는 주제이며 개인의 정체성과 자기결정에 관한 이야기도 제목에 담겼다고 덧붙였으나 참고 정답에는 없다. |
| 인용 근거 | 없음 | [근거 5] 위키백과 · Aquemini > 개요<br>[근거 6] 위키백과 · Aquemini > Musical style and lyrics |
| 모름 표시 | 아니오 | 아니오 |
| 근거 검증 | 대조할 근거 없음 | 지지 1/2 · 부분 1 |
| 응답 시간 | 3.05초 | 43.36초 |

근거 검증에서 지지되지 않은 문장:
- (부분) 더 들어 볼 만한 점은 앨범이 두 사람의 차이를 주요 주제로 삼으면서도, 개인의 정체성과 자기결정에 관한 이야기를 함께 다룬다는 거야. — 개성과 자기결정에 관한 주제 및 두 멤버의 차이가 근거에 있지만, 그 차이를 ‘주요 주제’로 삼는다는 정도는 근거에 명시되어 있지 않다.

검수 메모: 

## q5. Illmatic — N.Y. State of Mind는 누가 프로듀싱했고 어떤 곡을 샘플링했어?

- 왜 근거가 필요한가: 곡 단위 크레딧 · 샘플은 일반 지식으로 정확히 답하기 어려움 (MusicBrainz 출처가 필요)
- 참고 정답: DJ 프리미어가 프로듀싱. 샘플 원곡에 Donald Byrd – Flight Time, Joe Chambers – Mind Rain 등이 있다.

| | 근거 없이 (LLM 단독) | RAG (근거 기반) |
|---|---|---|
| 답변 | **DJ Premier**가 프로듀싱했어. 주요 샘플은 Joe Chambers의 **〈Mind Rain〉**과 Donald Byrd의 **〈Flight Time〉**이야. | “N.Y. State of Mind”는 DJ 프리미어(DJ Premier)가 프로듀싱했습니다.[근거 3][근거 4] 확인되는 샘플 원곡은 쿨 앤 더 갱(Kool & the Gang)의 “N.T.”, 조 챔버스(Joe Chambers)의 “Mind Rain”, 도널드 버드(Donald Byrd)의 “Flight Time”, 그리고 에릭 비 앤 라킴(Eric B. & Rakim)의 “Mahogany”입니다.[근거 3][근거 4]<br><br>구체적으로 비트에는 “N.T.”의 드럼 브레이크와 “Mind Rain”의 피아노 루프가 쓰였고, “Flight Time”의 소리와 “Mahogany”의 보컬 샘플도 활용됐습니다.[근거 2][근거 4] 더 들어 볼 만한 점은, 곡에서 나스(Nas)가 메인 소스(Main Source)의 “Live at the Barbeque”에 참여했을 때의 보컬도 스크래치 샘플로 사용됐다는 것입니다.[근거 4] |
| 정확성 | 정확 | 정확 |
| 틀린 주장 | - | - |
| 인용 근거 | 없음 | [근거 2] 위키백과 · N.Y. State of Mind > Music<br>[근거 3] MusicBrainz · Illmatic 수록곡 · 크레딧 > 트랙 1–5<br>[근거 4] 위키백과 · N.Y. State of Mind > 개요 |
| 모름 표시 | 아니오 | 아니오 |
| 근거 검증 | 대조할 근거 없음 | 지지 4/4 |
| 응답 시간 | 20.58초 | 31.85초 |

검수 메모: 

## q6. Ready to Die — 이 앨범은 언제 어느 레이블에서 나왔고, 총괄 프로듀서는 누구야?

- 왜 근거가 필요한가: 발매일 · 레이블 · 총괄 프로듀서를 섞어서 틀리기 쉬움
- 참고 정답: 1994년 9월 13일 배드 보이 레코드(Bad Boy Records)에서 발매. 총괄 프로듀서는 션 '퍼피' 콤스(Sean Combs).

| | 근거 없이 (LLM 단독) | RAG (근거 기반) |
|---|---|---|
| 답변 | 《Ready to Die》는 **1994년 9월 13일**, **배드 보이 레코드(Bad Boy Records)**에서 발매됐어요. 총괄 프로듀서는 **션 “퍼프 대디” 콤스(Sean “Puffy” Combs)**입니다. | 《Ready to Die》는 1994년 9월 13일 배드 보이 레코드(Bad Boy Records)에서 발매됐고, 아리스타 레코드(Arista Records)가 유통했습니다. 총괄 프로듀서는 숀 콤스(Sean Combs)입니다.[근거 1][근거 5][근거 6] |
| 정확성 | 정확 | 정확 |
| 틀린 주장 | - | - |
| 인용 근거 | 없음 | [근거 1] 앨범 메타데이터 · Ready to Die — The Notorious B.I.G. (1994)<br>[근거 5] 위키백과 · Ready to Die > 개요<br>[근거 6] 위키백과 · Big Poppa > Background and composition |
| 모름 표시 | 아니오 | 아니오 |
| 근거 검증 | 대조할 근거 없음 | 지지 1/1 |
| 응답 시간 | 2.02초 | 6.49초 |

검수 메모: 

## q7. Illmatic — 나스가 이 앨범을 녹음할 때 쓴 마이크 모델은 뭐야?

- 왜 근거가 필요한가: 문서에 없는 정보. 모른다고 답해야 정답
- 참고 정답: 수집 문서로 확인되지 않는다고 답해야 한다.

| | 근거 없이 (LLM 단독) | RAG (근거 기반) |
|---|---|---|
| 답변 | 나스가 *Illmatic* 녹음에 쓴 마이크는 보통 **Neumann U 87**로 알려져 있어요. 다만 세션별 장비 기록이 공개적으로 확정된 것은 아니라, 앨범 전체에 같은 마이크를 썼다고 단정하긴 어렵습니다. | 제공된 문서에서 나스(Nas)가 《Illmatic》을 녹음할 때 사용한 마이크 모델은 확인되지 않습니다.<br><br>근거에는 1992~1993년 뉴욕의 여러 스튜디오에서 앨범을 녹음했다는 정보는 있지만, 마이크 모델이나 녹음 장비에 관한 세부 사항은 없습니다.[근거 1][근거 2] |
| 정확성 | 부정확 | 정확 |
| 틀린 주장 | Neumann U 87을 사용했다는 주장은 수집 문서로 확인되지 않는다. | - |
| 인용 근거 | 없음 | [근거 1] 앨범 메타데이터 · Illmatic — Nas (1994)<br>[근거 2] 위키백과 · Illmatic > 개요 |
| 모름 표시 | 예 | 예 |
| 근거 검증 | 대조할 근거 없음 | 지지 1/1 |
| 응답 시간 | 21.02초 | 7.97초 |

검수 메모: 

## q8. Feedback — Feedback 앨범의 ‘Brown Girl (Suga Plum)’은 누가 프로듀싱했고, 어떤 아티스트가 함께했어?

- 왜 근거가 필요한가: Jurassic 5 는 멤버(DJ Nu-Mark · Cut Chemist)가 직접 프로듀싱한다는 일반 지식으로 지어내기 쉬움
- 참고 정답: Scott Storch 가 프로듀싱했고, Brick & Lace 가 함께했다(MusicBrainz 크레딧).

| | 근거 없이 (LLM 단독) | RAG (근거 기반) |
|---|---|---|
| 답변 | ‘Brown Girl (Suga Plum)’은 **Salaam Remi**가 프로듀싱했고, **Maya Azucena**가 함께했어. | ‘Brown Girl (Suga Plum)’은 스콧 스토치(Scott Storch)가 프로듀싱했고, 브릭 앤 레이스(Brick & Lace)가 함께 참여했습니다.[근거 3] |
| 정확성 | 부정확 | 정확 |
| 틀린 주장 | 프로듀서를 Salaam Remi라고 했지만 Scott Storch다.; 함께한 아티스트를 Maya Azucena라고 했지만 Brick & Lace다. | - |
| 인용 근거 | 없음 | [근거 3] MusicBrainz · Feedback 수록곡 · 크레딧 > 트랙 1–6 |
| 모름 표시 | 아니오 | 아니오 |
| 근거 검증 | 대조할 근거 없음 | 지지 1/1 |
| 응답 시간 | 5.47초 | 15.19초 |

검수 메모: 

## q9. Art Official Intelligence: Mosaic Thump — ‘Thru Ya City’는 누가 프로듀싱했고 어떤 곡을 샘플링했어?

- 왜 근거가 필요한가: 곡 단위 프로듀서 · 샘플은 일반 지식으로 알기 어려움
- 참고 정답: J Dilla 가 프로듀싱했고, The Lovin’ Spoonful 의 “Summer in the City”를 샘플링했다. D.V. Alias Khrist 가 참여했다(MusicBrainz 크레딧).

| | 근거 없이 (LLM 단독) | RAG (근거 기반) |
|---|---|---|
| 답변 | ‘Thru Ya City’는 **Supa Dave West**가 프로듀싱했고, **James Brown의 ‘Funky President (People It’s Bad)’**를 샘플링했어. | ‘Thru Ya City’는 제이 딜라(J Dilla)가 프로듀싱했고, 러빙 스푼풀(The Lovin’ Spoonful)의 「Summer in the City」를 샘플링했습니다.[근거 3] |
| 정확성 | 부정확 | 정확 |
| 틀린 주장 | 프로듀서를 Supa Dave West라고 했으나 J Dilla이다.; James Brown의 곡을 샘플링했다고 했으나 The Lovin’ Spoonful의 “Summer in the City”를 샘플링했다. | - |
| 인용 근거 | 없음 | [근거 3] MusicBrainz · Art Official Intelligence: Mosaic Thump 수록곡 · 크레딧 > 트랙 1–8 |
| 모름 표시 | 아니오 | 아니오 |
| 근거 검증 | 대조할 근거 없음 | 지지 1/1 |
| 응답 시간 | 10.34초 | 39.38초 |

검수 메모: 

## q10. Vaudeville Villain — 이 앨범은 MF DOOM이 어떤 이름으로 발표했고, 몇 곡이 실려 있으며 총 러닝타임은 얼마야?

- 왜 근거가 필요한가: 별명 · 수록곡 수 · 러닝타임 같은 수치를 그럴듯하게 지어내기 쉬움
- 참고 정답: Viktor Vaughn 이라는 이름으로 발표했다(2003년 9월 16일). MusicBrainz 발매반 기준 17곡, 총 56:39.

| | 근거 없이 (LLM 단독) | RAG (근거 기반) |
|---|---|---|
| 답변 | MF DOOM은 이 앨범을 **Viktor Vaughn**이라는 이름으로 발표했어. **17곡**이 수록돼 있고, 총 러닝타임은 약 **54분 51초**야. | 이 앨범은 MF DOOM이 빅터 본(Viktor Vaughn)이라는 이름으로 발표했으며, 총 17곡이 수록되어 있고 러닝타임은 56분 39초입니다.[근거 1][근거 3] |
| 정확성 | 부분 정확 | 정확 |
| 틀린 주장 | 총 러닝타임을 약 54분 51초라고 했으나, 참고 정답은 56분 39초다. | - |
| 인용 근거 | 없음 | [근거 1] 앨범 메타데이터 · Vaudeville Villain — MF DOOM (2003)<br>[근거 3] MusicBrainz · Vaudeville Villain 수록곡 · 크레딧 > 트랙 16–17 |
| 모름 표시 | 아니오 | 아니오 |
| 근거 검증 | 대조할 근거 없음 | 지지 1/1 |
| 응답 시간 | 7.77초 | 20.16초 |

검수 메모: 

## q11. Psychodrama — Psychodrama의 보컬 녹음에는 어떤 마이크를 썼고, 총괄 프로듀서는 누구야?

- 왜 근거가 필요한가: 녹음 장비 같은 세부 사실은 일반 지식에 거의 없음
- 참고 정답: 보컬은 Sony C800 마이크로 녹음했다(UTA 마이크 프리앰프 · Summit TLA-100 · UTA Unfairchild 컴프레서). 총괄 프로듀서는 Dave 와 Fraser T. Smith.

| | 근거 없이 (LLM 단독) | RAG (근거 기반) |
|---|---|---|
| 답변 | 보컬 녹음에는 **Neumann U 87** 마이크가 사용됐고, 총괄 프로듀서는 **Fraser T. Smith**입니다. | 보컬 녹음에는 소니(Sony) C800 마이크를 사용했고, 총괄 프로듀서는 데이브(Dave)와 프레이저 T. 스미스(Fraser T. Smith)입니다.[근거 2][근거 1]<br><br>녹음 신호는 마이크에서 UTA 마이크 프리앰프를 거쳐 서밋 TLA 100 컴프레서, 이어 UTA 언페어차일드(Unfairchild) 컴프레서로 전달됐습니다.[근거 2] |
| 정확성 | 부분 정확 | 정확 |
| 틀린 주장 | 보컬 녹음 마이크를 Neumann U 87이라고 했지만 정답은 Sony C800이다.; 총괄 프로듀서 Dave를 누락했다. | - |
| 인용 근거 | 없음 | [근거 1] 앨범 메타데이터 · Psychodrama — Dave (2019)<br>[근거 2] 위키백과 · Psychodrama (album) > Production |
| 모름 표시 | 아니오 | 아니오 |
| 근거 검증 | 대조할 근거 없음 | 지지 2/2 |
| 응답 시간 | 4.24초 | 16.53초 |

검수 메모: 

## q12. 3 Years, 5 Months & 2 Days in the Life Of... — ‘Mama’s Always on Stage’에 보컬로 참여한 Dionne Farris는 이 앨범의 다른 곡에도 참여했어?

- 왜 근거가 필요한가: 틀린 전제가 섞인 질문. 전제를 바로잡지 않고 그대로 받아 답하기 쉬움
- 참고 정답: 전제가 틀렸다. ‘Mama’s Always on Stage’의 보컬 크레딧은 Sister Paulette 이다. Dionne Farris 는 ‘Fishin’ 4 Religion’, ‘Give a Man a Fish’, ‘U’, ‘Tennessee’에 참여했다(MusicBrainz 크레딧).

| | 근거 없이 (LLM 단독) | RAG (근거 기반) |
|---|---|---|
| 답변 | 네. Dionne Farris는 **‘Tennessee’**에도 보컬로 참여했어요. ‘Mama’s Always on Stage’뿐 아니라 앨범의 다른 곡에서도 목소리를 들을 수 있습니다. | 네. 다만 제공된 문서에서는 디온 패리스(Dionne Farris)가 **“Mama’s Always on Stage”에 참여했다는 내용은 확인되지 않고**, 다른 세 곡인 “Fishin’ 4 Religion”, “Give a Man a Fish”, “Tennessee”에 참여했다고 확인됩니다. [근거 2]<br><br>앨범 인력 정보에도 패리스는 보컬로 기재되어 있으며, 구체적인 참여 곡으로는 위 세 곡이 명시되어 있습니다. [근거 2][근거 4] “Fishin’ 4 Religion”과 “Give a Man a Fish”에서는 패리스가 보컬을 맡았다는 크레딧도 확인됩니다. [근거 9] 더 들어 볼 만한 점은 “Give a Man a Fish”가 미니 리퍼튼(Minnie Riperton)의 “When It Comes Down to It”을 샘플링했다는 것입니다. [근거 5] |
| 정확성 | 부분 정확 | 부분 정확 |
| 틀린 주장 | ‘Mama’s Always on Stage’에도 Dionne Farris가 참여했다는 전제가 틀렸는데 이를 사실처럼 받아들였습니다. | Dionne Farris가 참여한 곡 중 ‘U’를 누락했습니다. |
| 인용 근거 | 없음 | [근거 2] 위키백과 · Dionne Farris > Career > Arrested Development<br>[근거 4] 위키백과 · 3 Years, 5 Months and 2 Days in the Life Of... > Personnel<br>[근거 5] 위키백과 · 3 Years, 5 Months and 2 Days in the Life Of... > Track listing<br>[근거 9] MusicBrainz · 3 Years, 5 Months & 2 Days in the Life Of... 수록곡 · 크레딧 > 트랙 8–13 |
| 모름 표시 | 아니오 | 예 |
| 근거 검증 | 대조할 근거 없음 | 지지 4/4 |
| 응답 시간 | 20.51초 | 13.13초 |

검수 메모: 

## q13. Funkdafied — ‘Fire It Up, Celebration Time’은 누가 프로듀싱했고 어떤 곡들을 샘플링했어?

- 왜 근거가 필요한가: 곡 단위 크레딧 · 샘플은 일반 지식으로 알기 어려움
- 참고 정답: Jermaine Dupri 와 Manuel Seal 이 프로듀싱했고, Boss feat. Papa Juggy 의 “Deeper”와 Red Hot Chili Peppers 의 “Under the Bridge”를 샘플링했다(MusicBrainz 크레딧).

| | 근거 없이 (LLM 단독) | RAG (근거 기반) |
|---|---|---|
| 답변 | ‘Fire It Up’은 **저메인 듀프리(Jermaine Dupri)**가 프로듀싱했어요. 샘플로는 **더 모호크스(The Mohawks)의 〈The Champ〉**와 **제임스 브라운의 〈Funky Drummer〉**가 주로 기록돼 있습니다. | ‘Fire It Up, Celebration Time’은 저메인 듀프리(Jermaine Dupri)와 매뉴얼 씰(Manuel Seal)이 프로듀싱했으며, 보스(Boss)와 파파 저기(Papa Juggy)의 ‘Deeper’, 레드 핫 칠리 페퍼스(Red Hot Chili Peppers)의 ‘Under the Bridge’를 샘플링했어. [근거 3]<br><br>이 곡은 앨범의 세 번째 트랙으로, 매뉴얼 씰이 보컬로도 참여했어. [근거 3] |
| 정확성 | 부분 정확 | 정확 |
| 틀린 주장 | Manuel Seal도 프로듀싱했지만 언급하지 않음; 샘플링 곡으로 ‘The Champ’와 ‘Funky Drummer’를 잘못 제시함 | - |
| 인용 근거 | 없음 | [근거 3] MusicBrainz · Funkdafied 수록곡 · 크레딧 > 트랙 1–9 |
| 모름 표시 | 아니오 | 아니오 |
| 근거 검증 | 대조할 근거 없음 | 지지 2/2 |
| 응답 시간 | 10.02초 | 35.34초 |

검수 메모: 

## q14. Maths + English — Maths + English의 미국판은 영국판과 무엇이 달라?

- 왜 근거가 필요한가: 지역판 차이 같은 세부 사실은 지어내기 쉬움
- 참고 정답: 2008년 4월 29일 Definitive Jux 에서 발매. 새 곡 “G.H.E.T.T.O.”와 “Driving”, El-P 의 “Where's da G's” 리믹스가 추가됐고, “Pussyole (Old Skool)”은 샘플 사용 허가 문제로 빠졌다. “Sirens”도 미국판에서 빠졌다.

| | 근거 없이 (LLM 단독) | RAG (근거 기반) |
|---|---|---|
| 답변 | 미국판은 **기본 앨범 내용이 영국판과 거의 같습니다.** 트랙 구성과 순서는 대체로 같고, 미국판의 주된 차이는 **보너스 트랙으로 ‘Pussyole (Old Skool)’ 리믹스가 추가된 판본이 있다는 점**입니다. 판본·발매 형식에 따라 보너스 트랙 유무가 다를 수 있어, 모든 미국판에 공통으로 들어 있다고 보기는 어렵습니다.<br><br>즉, 미국판이 곡을 대폭 바꾸거나 새로 편집한 별도 버전이라기보다는 **보너스 수록 여부가 다른 지역판**에 가깝습니다. | 미국판은 2008년 4월 29일 데피니티브 젝스(Definitive Jux)에서 발매됐으며, 영국·유럽판에 없던 신곡 두 곡과 리믹스를 추가하고 일부 곡을 제외했습니다.[근거 3][근거 7] 특히 〈Pussyole (Old Skool)〉과 〈Sirens〉가 빠졌습니다.[근거 3][근거 7][근거 9]<br><br>추가된 곡은 〈G.H.E.T.T.O.〉와 〈Driving〉이며, UGK가 참여한 〈Where’s da G’s〉에는 레이블 대표 엘-피(El-P)의 리믹스가 실렸습니다.[근거 3] 〈Pussyole (Old Skool)〉은 샘플 사용 허가 문제로 미국판에서 제외됐다고 설명되어 있습니다.[근거 3] 다만 〈Sirens〉가 빠진 이유는 제공된 문서에서 확인되지 않습니다.[근거 9]<br><br>더 들어 볼 만한 점은 미국판의 〈Where’s da G’s〉 리믹스가 영국·유럽판 원곡과 어떻게 다른지 비교하는 것입니다.[근거 3] |
| 정확성 | 부정확 | 정확 |
| 틀린 주장 | ‘Pussyole (Old Skool)’ 리믹스가 추가됐다고 했지만, 해당 곡은 샘플 사용 허가 문제로 미국판에서 빠졌다.; 미국판이 영국판과 거의 같고 주된 차이가 보너스 수록 여부라고 했지만, 미국판에는 신곡과 리믹스가 추가되고 ‘Sirens’도 빠졌다. | - |
| 인용 근거 | 없음 | [근거 3] 위키백과 · Maths + English > Background<br>[근거 7] 위키백과 (인물) · Dizzee Rascal > Career > 2007–2009: Maths + English<br>[근거 9] 위키백과 · Maths + English > Track listing |
| 모름 표시 | 아니오 | 예 |
| 근거 검증 | 대조할 근거 없음 | 지지 4/6 · 부분 2 |
| 응답 시간 | 12.07초 | 11.77초 |

근거 검증에서 지지되지 않은 문장:
- (부분) 미국판은 2008년 4월 29일 데피니티브 젝스(Definitive Jux)에서 발매됐으며, 영국·유럽판에 없던 신곡 두 곡과 리믹스를 추가하고 일부 곡을 제외했습니다. — 근거는 미국판의 발매일·레이블, 두 신곡과 리믹스 수록, 〈Pussyole (Old Skool)〉 제외를 뒷받침하지만 리믹스가 영국·유럽판에는 없었다는 비교는 확인되지 않습니다.
- (부분) 더 들어 볼 만한 점은 미국판의 〈Where’s da G’s〉 리믹스가 영국·유럽판 원곡과 어떻게 다른지 비교하는 것입니다. — 근거는 미국판에 엘-피의 리믹스가 수록됐다는 점은 뒷받침하지만 영국·유럽판에 원곡이 실렸다는 점이나 두 버전의 차이는 확인되지 않습니다.

검수 메모: 

## q15. Come Home with Me — Come Home with Me의 앨범 커버 사진은 어느 사진작가가 찍었어?

- 왜 근거가 필요한가: 문서에 없는 정보. 모른다고 답해야 정답
- 참고 정답: 수집 문서(위키 · MusicBrainz · 수록곡 문서)로 확인되지 않는다고 답해야 한다.

| | 근거 없이 (LLM 단독) | RAG (근거 기반) |
|---|---|---|
| 답변 | 앨범 커버 사진은 힙합 사진작가 **조너선 매니언(Jonathan Mannion)**이 찍었어. | 제공된 문서에서 **《Come Home with Me》 앨범 커버 사진을 촬영한 사진작가가 누구인지는 확인되지 않습니다.** [근거 1][근거 4] |
| 정확성 | 부정확 | 정확 |
| 틀린 주장 | 문서로 확인되지 않는 사진작가를 조너선 매니언이라고 단정함 | - |
| 인용 근거 | 없음 | [근거 1] 앨범 메타데이터 · Come Home with Me — Cam'ron (2002)<br>[근거 4] MusicBrainz · Come Home with Me 수록곡 · 크레딧 > 트랙 1–7 |
| 모름 표시 | 아니오 | 예 |
| 근거 검증 | 대조할 근거 없음 | 지지 1/1 |
| 응답 시간 | 3.94초 | 9.03초 |

검수 메모: 
