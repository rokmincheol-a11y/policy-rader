import json
import os
import re
import ssl
import urllib.request
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup
import requests

KST = timezone(timedelta(hours=9))
TODAY = datetime.now(KST).strftime("%Y-%m-%d")
REPO = os.environ.get("GITHUB_REPOSITORY", "rokmincheol-a11y/policy-rader")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

EXCLUDE_KEYWORDS = [
    "대학생", "대학(원)생", "대학원생", "학부생", "석사과정", "고등학생", "중학생", "초등학생",
    "청소년", "어린이", "유치원", "숏폼", "단편영화", "영상 광고", "영상제", "AI 영상",
    "디자인 공모", "캐릭터 공모", "베이커리", "실물 출품", "논문 공모", "창업경진대회",
    "채용연계", "국비지원", "부트캠프", "실무과정", "게임잼", "웹게임", "청년 콘텐츠",
    "굿즈 창업", "팝업"
]

CTX = ssl._create_unverified_context()


def fetch_html(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        },
    )
    with urllib.request.urlopen(req, timeout=15, context=CTX) as resp:
        return resp.read().decode("utf-8", "ignore")


def is_excluded(text: str) -> bool:
    return any(kw in text for kw in EXCLUDE_KEYWORDS)


def scrape_sungprofile():
    items = []
    try:
        html = fetch_html("https://sungprofile.cloud/cat/idea/")
        soup = BeautifulSoup(html, "html.parser")
        for a in soup.select("a[href^='/c/']"):
            href = a.get("href", "")
            full_url = f"https://sungprofile.cloud{href}"
            h3 = a.select_one("h3")
            title = " ".join(h3.get_text().split()) if h3 else " ".join(a.get_text().split())
            raw = " ".join(a.get_text(" ").split())
            if not title or is_excluded(raw):
                continue
            # extract prize & deadline hints
            prize_m = re.search(r"(1등\s*[\d,]+만원|총\s*[\d,]+만원|확인 필요)", raw)
            dday_m = re.search(r"(D-DAY|D-\d+)", raw)
            date_m = re.search(r"(\d{2}\.\d{2})", raw)
            prize = prize_m.group(1) if prize_m else "상금 확인"
            deadline = f"{date_m.group(1) if date_m else ''} ({dday_m.group(1) if dday_m else ''})".strip()
            items.append({
                "source": "아이디어·정책",
                "title": title,
                "url": full_url,
                "meta": f"{prize} · 마감 {deadline}".strip(" ·"),
            })
    except Exception as e:
        print(f"sungprofile error: {e}")
    return items


def scrape_wevity():
    items = []
    try:
        html = fetch_html("https://www.wevity.com/?c=find&s=1&gub=1&cidx=21")
        soup = BeautifulSoup(html, "html.parser")
        for li in soup.select("ul.list li"):
            a = li.select_one("div.tit a") or li.select_one("a")
            if not a:
                continue
            title = " ".join(a.get_text().split())
            raw = " ".join(li.get_text(" ").split())
            if not title or title == "공모전명" or is_excluded(raw):
                continue
            if "마감" in raw and "마감임박" not in raw and "D-" not in raw:
                continue
            href = a.get("href", "")
            full_url = f"https://www.wevity.com/{href.lstrip('/')}" if not href.startswith("http") else href
            day_el = li.select_one("div.day")
            day_txt = " ".join(day_el.get_text().split()) if day_el else ""
            if "D+" in day_txt:
                continue
            items.append({
                "source": "위비티 기획·아이디어",
                "title": title,
                "url": full_url,
                "meta": day_txt or "접수중",
            })
    except Exception as e:
        print(f"wevity error: {e}")
    return items


def scrape_daejeon():
    items = []
    try:
        html = fetch_html("https://www.daejeon.go.kr/seesaw/djaskList.do?menuSeq=5882")
        soup = BeautifulSoup(html, "html.parser")
        for a in soup.select("a[href*='djaskView.do']"):
            raw = " ".join(a.get_text(" ").split())
            period_m = re.search(r"토론기간\s*(\d{4}-\d{2}-\d{2})\s*~\s*(\d{4}-\d{2}-\d{2})", raw)
            if not period_m or period_m.group(2) < TODAY:
                continue
            tit_el = a.select_one("strong, .tit, h3, h4, p")
            title = " ".join(tit_el.get_text().split()) if tit_el else raw.split('"')[0].strip()
            title = re.sub(r"^진행중\s*", "", title).strip()[:80]
            href = a.get("href", "")
            full_url = f"https://www.daejeon.go.kr{href}" if href.startswith("/") else href
            items.append({
                "source": "대전시소",
                "title": title,
                "url": full_url,
                "meta": f"마감 {period_m.group(2)}",
            })
    except Exception as e:
        print(f"daejeon error: {e}")
    return items


def scrape_essays():
    items = []
    try:
        html = fetch_html("https://xn--ob0butqet42c6pmgpe.kr/g/essay/")
        soup = BeautifulSoup(html, "html.parser")
        for h in soup.select("h3"):
            a = h.select_one("a[href]")
            if not a:
                continue
            title = " ".join(h.get_text().split())
            raw = " ".join(h.parent.get_text(" ").split()) if h.parent else title
            if not title or ("대학생" in raw and "일반인" not in raw and "누구나" not in raw and "제한 없음" not in raw):
                continue
            if "우편으로만" in raw:
                continue
            href = a.get("href", "")
            full_url = f"https://xn--ob0butqet42c6pmgpe.kr{href}" if href.startswith("/") else href
            date_m = re.search(r"(\d{4}년\s*\d{1,2}월\s*\d{1,2}일[^·\n]*?마감)", raw)
            prize_m = re.search(r"상금\s*([^\n·]+?)(?:\s|$)", raw)
            meta_parts = []
            if prize_m:
                meta_parts.append(prize_m.group(1).strip())
            if date_m:
                meta_parts.append(date_m.group(1).strip())
            items.append({
                "source": "수필·에세이",
                "title": title,
                "url": full_url,
                "meta": " · ".join(meta_parts) or "접수중",
            })
    except Exception as e:
        print(f"essays error: {e}")
    return items


def load_seen() -> set:
    if os.path.exists("seen.json"):
        try:
            with open("seen.json", "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            pass
    return set()


def save_seen(seen: set):
    with open("seen.json", "w", encoding="utf-8") as f:
        json.dump(sorted(seen), f, ensure_ascii=False, indent=2)


def upsert_issue(new_items):
    if not TOKEN:
        print("No GITHUB_TOKEN; printing items only:")
        for it in new_items:
            print(it)
        return

    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
    }
    api_base = f"https://api.github.com/repos/{REPO}"
    issue_title = f"🏛️ 새 정책제안·아이디어 공모 · {TODAY}"

    r = requests.get(f"{api_base}/issues?state=open&per_page=30", headers=headers, timeout=15)
    r.raise_for_status()
    existing = next((iss for iss in r.json() if iss["title"] == issue_title), None)

    now_str = datetime.now(KST).strftime("%H:%M")
    lines = [f"### ⏰ {now_str} KST 수집 ({len(new_items)}건)", ""]
    for idx, it in enumerate(new_items, 1):
        lines.append(f"{idx}. **[{it['source']}] [{it['title']}]({it['url']})** — {it['meta']}")
    block = "\n".join(lines)

    if existing:
        new_body = existing["body"] + "\n\n---\n\n" + block
        requests.patch(
            f"{api_base}/issues/{existing['number']}",
            headers=headers,
            json={"body": new_body},
            timeout=15,
        ).raise_for_status()
        print(f"Updated issue #{existing['number']} with {len(new_items)} items.")
    else:
        header = (
            f"📅 **{TODAY}** 정책제안 · 아이디어 공모 자동 수집 결과입니다.\n"
            f"- 상시 창구: [국민신문고 국민제안](https://www.epeople.go.kr) · [건보공단 국민제안](https://www.nhis.or.kr) · [대전시소](https://www.daejeon.go.kr/seesaw)\n\n---\n\n"
        )
        res = requests.post(
            f"{api_base}/issues",
            headers=headers,
            json={"title": issue_title, "body": header + block},
            timeout=15,
        )
        res.raise_for_status()
        print(f"Created issue #{res.json()['number']} with {len(new_items)} items.")


def main():
    seen = load_seen()
    all_items = scrape_sungprofile() + scrape_wevity() + scrape_daejeon() + scrape_essays()

    # deduplicate by url and title
    unique = []
    seen_titles = set()
    for it in all_items:
        key = it["url"]
        if key in seen or it["title"] in seen_titles:
            continue
        seen_titles.add(it["title"])
        unique.append(it)

    if not unique:
        print("No new policy/idea items found.")
        return

    upsert_issue(unique)
    for it in unique:
        seen.add(it["url"])
    save_seen(seen)


if __name__ == "__main__":
    main()
