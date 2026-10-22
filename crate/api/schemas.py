"""요청 · 응답 형식 (F2013: 화면과 서버 분리). 이 스키마가 프론트엔드와의 계약이며 /docs 에 그대로 노출된다."""
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Mode = Literal["qa", "guide", "factcheck", "compare", "person", "sample"]
SearchType = Literal["similarity", "mmr"]


# ------------------------------------------------------------------ 요청
class HistoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(..., max_length=4000)


class AskRequest(BaseModel):
    item_id: str = Field(..., examples=["Q847541"], description="질문할 앨범 ID (Wikidata QID). person 모드는 인물 'E:<QID>'")
    question: str = Field("", max_length=500, examples=["이 앨범의 프로듀서들은 각각 어떤 역할을 했어?"],
                          description="질문. 청취 가이드 · 앨범 비교는 비워 두면 기본 요청을 쓴다")
    mode: Mode = Field("qa", description="qa=질의응답, guide=청취 가이드, factcheck=사실 판정, compare=두 앨범 비교")
    compare_with: str | None = Field(None, description="compare 모드: 비교할 두 번째 앨범 ID")
    top_k: int | None = Field(None, ge=2, le=12, description="외부 문서 근거 수. 비우면 settings.json 값")
    search_type: SearchType | None = Field(None, description="비우면 settings.json 값")
    history: list[HistoryTurn] = Field(default_factory=list, max_length=12,
                                       description="같은 앨범의 이전 대화(오래된 순). 질문 속 지시어를 풀어 검색하는 데만 쓴다")
    fresh: bool = Field(False, description="true 면 저장된 답변(같은 질문 캐시)을 쓰지 않고 새로 생성한다")

    @model_validator(mode="after")
    def _question_needed(self):
        if self.mode in ("qa", "factcheck") and not self.question.strip():
            raise ValueError("질문을 입력해 주세요.")
        return self


class FollowupRequest(BaseModel):
    item_id: str
    question: str = Field(..., min_length=1, max_length=500, description="방금 한 질문 (이어지는 질문이면 풀어 쓴 질문)")
    answer: str = Field(..., min_length=1, max_length=8000)
    evidence_titles: list[str] = Field(default_factory=list, max_length=12, description="인용된 근거의 '문서 제목 > 섹션'")


class FollowupResponse(BaseModel):
    followups: list[str] = Field(..., description="답변 아래에 띄울 후속 질문 (최대 3개, 없으면 빈 목록)")


class VerifyEvidence(BaseModel):
    n: int
    title: str = ""
    content: str = Field(..., max_length=6000)


class VerifyRequest(BaseModel):
    answer: str = Field(..., min_length=1, max_length=8000)
    evidence: list[VerifyEvidence] = Field(..., max_length=16, description="답변이 인용한 근거 (번호 · 제목 · 원문)")


class VerifiedClaim(BaseModel):
    text: str
    cited: list[int]
    verdict: Literal["supported", "partial", "unsupported"]
    reason: str


class VerifyResponse(BaseModel):
    claims: list[VerifiedClaim]
    summary: dict[str, int] = Field(..., description="판정별 문장 수: supported / partial / unsupported")


class ExploreRequest(BaseModel):
    condition: str = Field(..., min_length=1, max_length=200, examples=["90년대 이스트코스트 붐뱁 앨범"])


# ------------------------------------------------------------------ 응답
class ErrorResponse(BaseModel):
    error: str = Field(..., description="화면에 그대로 보여줄 안내 문구 (키 · 추적 정보 없음)")
    kind: str = Field("error", description="no_key / no_index / no_items / not_found / error")
    command: str | None = Field(None, description="해결에 필요한 명령 (있으면)")


class Blocking(BaseModel):
    kind: str
    message: str
    command: str | None = None


class StatusResponse(BaseModel):
    db_ok: bool = True
    items: int
    meta_indexed: int
    doc_chunks: int
    has_api_key: bool
    disclaimer: str | None
    blocking: Blocking | None


class ItemSummary(BaseModel):
    id: str
    title: str
    title_ko: str | None
    artists: list[str]
    year: int | None
    genres: list[str]
    cover: str | None = Field(None, description="앨범 커버 250px (Cover Art Archive). 없으면 화면이 생성 슬리브로 대체")
    cover_large: str | None = Field(None, description="앨범 커버 500px")
    tags: list[str] = Field(default_factory=list, description="크레이트 분류 (스타일 · 지역 키, /api/tags 참고)")


class CollectedDoc(BaseModel):
    doc_id: str
    title: str
    url: str
    lang: str
    source_type: str = "wikipedia"
    own: bool = False
    chunks: int
    query: str


class ItemDetail(ItemSummary):
    album_type: str
    labels: list[str]
    producers: list[str]
    artist_ids: list[str] = Field(default_factory=list, description="artists 와 같은 순서의 Wikidata QID (인물 페이지 링크)")
    producer_ids: list[str] = Field(default_factory=list, description="producers 와 같은 순서의 Wikidata QID")
    urls: dict[str, str | None]
    collected: list[CollectedDoc]
    suggestions: dict[str, list[str]]
    same_artist: list[ItemSummary]


class Evidence(BaseModel):
    n: int
    chunk_id: str
    source_type: str
    source_label: str
    title: str
    url: str
    content: str
    section: str = ""
    lang: str = ""


class AskResponse(BaseModel):
    item_id: str
    mode: Mode
    question: str
    answer: str
    verdict: str | None = Field(None, description="factcheck 모드의 판정: 사실 / 거짓 / 일부 사실 / 확인 불가")
    cited: list[Evidence] = Field(..., description="답변 본문에 실제로 인용된 근거만")
    evidence: list[Evidence] = Field(..., description="검색된 근거 전체")
    no_citation: bool
    collect: dict = Field(..., description="수집 과정: 검색어 · 후보 · 선별 · 폐기 · 새로 색인한 문서")
    collected_docs: int
    timing: dict[str, float]
    retrieval: dict
    cached: bool = Field(False, description="같은 질문 · 같은 설정 · 같은 문서여서 저장된 답변을 다시 쓴 경우")


class PreviewTrack(BaseModel):
    n: int | None
    disc: int = 1
    title: str
    artist: str = ""
    duration_ms: int | None = None
    preview_url: str = Field(..., description="Apple 이 제공하는 30초 미리듣기 URL (음원은 저장하지 않음)")
    url: str = Field("", description="Apple Music 곡 페이지")


class PreviewAlbum(BaseModel):
    name: str
    artist: str
    url: str
    match_score: float


class PreviewsResponse(BaseModel):
    available: bool
    album: PreviewAlbum | None
    tracks: list[PreviewTrack]
    attribution: str


class ExplorePick(BaseModel):
    item: ItemSummary
    reason: str


class ExploreResponse(BaseModel):
    condition: str
    candidates: int
    filter_hits: int = Field(0, description="구조화한 조건으로 메타데이터를 직접 거른 후보 수 (나머지는 유사도 검색 후보)")
    parsed: dict = Field(default_factory=dict, description="LLM 이 구조화한 조건: 연도 범위 · 장르 · 아티스트 · 프로듀서 · 레이블")
    picks: list[ExplorePick]
    elapsed: float


# ------------------------------------------------------------------ 샘플 계보
class SampleUse(BaseModel):
    item: ItemSummary = Field(..., description="같은 원곡을 샘플링한 크레이트 속 다른 앨범")
    track: str


class SampleOriginal(BaseModel):
    artist: str
    title: str
    key: str = Field(..., description="원곡 식별 키 (정규화한 '아티스트 – 제목')")
    shared: list[SampleUse] = Field(default_factory=list)
    shared_total: int = 0


class SongRef(BaseModel):
    artist: str
    title: str


class LineageTrack(BaseModel):
    number: str
    title: str
    producers: list[str]
    samples: list[SampleOriginal]
    sampled_by: list[SongRef] = Field(default_factory=list, description="이 곡을 샘플링한 곡 (MusicBrainz, 최대 3곡)")


class LineageResponse(BaseModel):
    item_id: str
    available: bool = Field(..., description="이 앨범의 MusicBrainz 수록곡 문서가 있는지")
    source_url: str = ""
    tracks: list[LineageTrack] = Field(default_factory=list)
    stats: dict[str, int] = Field(default_factory=dict)
    attribution: str = "샘플 관계: MusicBrainz (CC0)"


class TopOriginal(BaseModel):
    artist: str
    title: str
    key: str
    albums: int = Field(..., description="이 원곡을 샘플링한 크레이트 속 앨범 수")
    uses: list[SampleUse]


class TopOriginalsResponse(BaseModel):
    albums_indexed: int
    albums_with_samples: int
    originals: list[TopOriginal]


class TagInfo(BaseModel):
    key: str
    label: str
    group: str = Field(..., description="style | region")
    count: int


# ------------------------------------------------------------------ 아티스트 · 프로듀서
class PersonSummary(BaseModel):
    id: str
    name: str
    name_ko: str | None
    albums: int = Field(..., description="아티스트로 낸 앨범 수 (크레이트 안)")
    produced: int = Field(..., description="프로듀서로 참여한 다른 앨범 수")
    has_docs: bool = Field(..., description="인물 위키 문서가 색인되어 있는지")
    cover: str | None = None


class PersonRef(BaseModel):
    id: str
    name: str
    count: int


class PersonTag(BaseModel):
    key: str
    label: str
    count: int


class PersonDoc(BaseModel):
    title: str
    url: str
    lang: str
    chunks: int


class PersonProfile(BaseModel):
    id: str
    name: str
    name_ko: str | None
    years: list[int] | None
    as_artist: list[ItemSummary]
    as_producer: list[ItemSummary]
    collaborators: list[PersonRef]
    tags: list[PersonTag]
    documents: list[PersonDoc]
    suggestions: list[str]


class SampleOriginalUse(BaseModel):
    item: ItemSummary
    track: str
    producers: list[str]
    year: int | None


class SampleOriginalPage(BaseModel):
    artist: str
    title: str
    key: str
    albums: int
    years: list[int] | None
    uses: list[SampleOriginalUse]


# ------------------------------------------------------------------ 이 앨범이 좋았다면
class RecommendReason(BaseModel):
    kind: Literal["producer", "sample", "style", "era"]
    text: str
    source: str = Field(..., description="이유의 출처 (Wikidata · MusicBrainz)")


class Recommendation(BaseModel):
    item: ItemSummary
    score: float
    reasons: list[RecommendReason]
