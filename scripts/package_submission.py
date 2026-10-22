"""제출용 zip 만들기: AI코어프로젝트2_[주제명]_지역_반_성명.zip

포함: 소스코드(crate, apps, evaluation, tests, scripts), 설정, 앨범 메타데이터, 문서(docs, README, SOURCES), run.ps1
     + 빠른 실행 재료: 수집 캐시(data/cache 의 위키 본문 · MusicBrainz · 미리듣기 · 커버) · 수집 기록(chroma_db/collect_log.json)
       → 평가자는 run.ps1 한 번으로 외부 수집 없이 색인을 복원한다(임베딩만, scripts/bootstrap.py)
제외: .env(API 키, NF2003), .venv, __pycache__, 벡터 DB 본체(chroma_db 의 색인 파일 — 수백 MB, 캐시로 다시 만든다),
     테스트용 DB · 작업 진행 기록, 명세서 PDF(대외비)

만든 뒤 zip 안의 모든 텍스트 파일에서 API 키 값과 키 형태의 문자열을 찾아, 하나라도 있으면 실패로 끝낸다.
키 값은 화면에 출력하지 않는다.

실행:
  python -m scripts.package_submission --topic 외국힙합RAG --region 서울 --klass 6반 --name 홍길동
"""
import argparse
import os
import re
import sys
import zipfile
from pathlib import Path

from crate.core.config import ROOT

INCLUDE = [
    "crate", "apps", "evaluation", "tests", "scripts", "config", "docs",
    "data/albums.json", "data/SOURCES.md",
    "data/cache/wiki", "data/cache/musicbrainz", "data/cache/previews", "data/cache/covers.json",
    "chroma_db/collect_log.json",
    ".streamlit/config.toml", ".env.example", ".gitignore", "requirements.txt", "README.md", "run.ps1",
]
EXCLUDE_DIRS = {"__pycache__", ".venv", ".git", ".pytest_cache", "test_chroma", "jobs"}
EXCLUDE_NAMES = {".env"}
EXCLUDE_SUFFIXES = {".pyc", ".pdf", ".zip", ".lock", ".tmp"}
TEXT_SUFFIXES = {".py", ".js", ".css", ".html", ".md", ".json", ".toml", ".txt", ".example", ".gitignore", ".svg", ".ps1"}
# 키 형태: OpenAI 형식(sk-…, 앞에 다른 글자가 붙지 않고 숫자가 섞임) · SSAFY GMS 형식(S16P06… ).
# "ask-yourself-…" 같은 URL 속 단어가 걸리지 않도록 앞뒤 조건을 둔다. 실제 키 값 일치 검사는 따로 한다.
KEY_LIKE = re.compile(r"((?<![A-Za-z0-9])sk-(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{20,}|S\d{2}P\d{2}[A-Z0-9]{2,}[-_][A-Za-z0-9_-]{16,})")


def files() -> list[Path]:
    out = []
    for entry in INCLUDE:
        p = ROOT / entry
        if p.is_file():
            out.append(p)
            continue
        for f in sorted(p.rglob("*")) if p.is_dir() else []:
            rel = f.relative_to(ROOT)
            if f.is_dir() or EXCLUDE_DIRS & set(rel.parts[:-1]) or f.name in EXCLUDE_NAMES or f.suffix in EXCLUDE_SUFFIXES:
                continue
            out.append(f)
    return out


def scan(zip_path: Path) -> list[str]:
    """zip 안에서 .env 파일, 실제 키 값, 키 형태 문자열을 찾는다. 반환값은 문제가 된 파일 이름만."""
    secret = os.getenv("OPENAI_API_KEY", "").strip()
    problems = []
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            if Path(name).name == ".env":
                problems.append(f"{name} (.env 파일)")
                continue
            if Path(name).suffix not in TEXT_SUFFIXES and Path(name).name not in {".gitignore"}:
                continue
            text = z.read(name).decode("utf-8", errors="ignore")
            if (secret and secret in text) or KEY_LIKE.search(text):
                problems.append(f"{name} (키 형태 문자열)")
    return problems


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="제출용 zip 만들기")
    ap.add_argument("--topic", default="외국힙합RAG")
    ap.add_argument("--region", required=True)
    ap.add_argument("--klass", required=True, help="반 (예: 6반)")
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", default=str(ROOT.parent))
    args = ap.parse_args()

    zip_path = Path(args.out) / f"AI코어프로젝트2_[{args.topic}]_{args.region}_{args.klass}_{args.name}.zip"
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    top = zip_path.stem
    fs = files()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in fs:
            z.write(f, f"{top}/{f.relative_to(ROOT).as_posix()}")
    problems = scan(zip_path)
    if problems:
        zip_path.unlink()
        print("제출물에서 키가 의심되는 내용을 찾아 zip 을 지웠습니다:")
        for p in problems:
            print(" -", p)
        sys.exit(1)
    print(f"{zip_path}  ({len(fs)}개 파일, {zip_path.stat().st_size / 1e6:.1f}MB) — .env · 키 없음 확인")


if __name__ == "__main__":
    main()
