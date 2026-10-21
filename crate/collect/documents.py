"""출처 종류와 무관한 수집 문서 형식 (F2016). 위키백과 · MusicBrainz 가 모두 이 형식으로 돌려준다."""
from dataclasses import dataclass


@dataclass
class SourceDocument:
    doc_id: str          # 출처 안에서 유일: wiki-en-6533956, mb-<release-group MBID>
    title: str
    lang: str            # ko / en, 언어가 섞인 구조화 데이터는 ""
    url: str             # 원문 출처
    text: str
    fetched_at: str
    source_type: str     # wikipedia / musicbrainz
    pageid: int = 0      # 위키 캐시 조회용 (다른 출처는 0)
