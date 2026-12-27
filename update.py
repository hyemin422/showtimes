"""KOBIS 상영스케줄을 받아 site/data.json 을 만듭니다. 표준 라이브러리만 사용합니다."""
import datetime as dt, html, http.cookiejar, json, os, re, sys, time, urllib.parse, urllib.request

BASE = "https://www.kobis.or.kr/kobis/business/mast/"
THEATERS = [  # (KOBIS 코드, 이름, 독립영화관 여부)
    ("001112", "메가박스 목동", 0), ("001158", "CGV 영등포 (타임스퀘어)", 0),
    ("001104", "롯데시네마 영등포", 0), ("001248", "씨네큐 신도림", 0),
    ("001034", "CGV 여의도", 0), ("001217", "롯데시네마 신도림", 0),
    ("001222", "CGV 홍대", 0), ("001272", "메가박스 홍대", 0),
    ("001146", "KT&G 상상마당 시네마", 1), ("001193", "인디스페이스", 1),
    ("001282", "라이카시네마", 1), ("001148", "아트하우스 모모", 1),
    ("001149", "필름포럼", 1),
]
FORMAT = re.compile(r"\((DOLBYCINEMA|4D|ScreenX|IMAX|디지털 더빙)\)$")
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
opener.addheaders = [("User-Agent", "personal-showtime-page")]
token = ""

def request(path, data=None):
    url = BASE + path + ("?CSRFToken=" + token if token else "")
    body = urllib.parse.urlencode(data).encode() if data else None
    for attempt in range(5):
        try:
            with opener.open(url, body, timeout=30) as r:
                time.sleep(0.3)
                return r.read().decode("utf-8", "replace")
        except OSError:
            if attempt == 4:
                raise
            time.sleep(5 * (attempt + 1))

def previous_posters():
    """지난번에 배포한 포스터 주소를 다시 씁니다."""
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if "/" not in repo:
        return {}
    owner, name = repo.split("/")
    try:
        with urllib.request.urlopen(f"https://{owner}.github.io/{name}/data.json", timeout=20) as r:
            return json.load(r)["posters"]
    except (OSError, ValueError, KeyError):
        return {}

def main():
    global token
    token = re.search(r'name="CSRFToken"\s+value="([^"]+)"', request("thea/findTheaterSchedule.do")).group(1)
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
    days = [(now + dt.timedelta(n)).strftime("%Y%m%d") for n in range(7)]
    codes, theaters, total = {}, [], 0
    for code, name, indie in THEATERS:
        schedule = []
        for day in days:
            movies = {}
            for s in json.loads(request("thea/findSchedule.do", {"theaCd": code, "showDt": day})).get("schedule") or []:
                title = html.unescape(html.unescape(s["movieNm"])).replace("(디지털)", "").strip()
                codes.setdefault(FORMAT.sub("", title).strip(), s["movieCd"])
                movies.setdefault(title, set()).update(t for t in s["showTm"].split(",") if t)
            schedule.append([{"m": m, "t": sorted(t)} for m, t in movies.items()])
            total += len(movies)
        theaters.append({"name": name, "indie": indie, "days": schedule})
    if not total:
        sys.exit("상영 정보를 하나도 받지 못했습니다. 기존 사이트를 유지합니다.")
    posters = previous_posters()
    failures = 0
    for title, code in codes.items():
        if title in posters:
            continue
        try:
            page = request("mvie/searchMovieDtl.do", {"code": code, "titleYN": "Y", "isOuterReq": "false"})
        except OSError as e:  # 포스터는 없어도 되므로 계속 진행합니다
            print("포스터 실패:", title, e)
            failures += 1
            if failures >= 3:
                break
            continue
        m = re.search(r"/common/mast/movie/\d{4}/\d\d/thumb_x192/thn_[0-9a-f]+\.\w+", page)
        if m:
            posters[title] = "https://www.kobis.or.kr" + m.group(0)
    with open("site/data.json", "w", encoding="utf-8") as f:
        json.dump({"updated": now.strftime("%Y-%m-%d %H:%M"), "days": days,
                   "theaters": theaters, "posters": posters}, f, ensure_ascii=False)
    print(f"영화 {len(codes)}편, 포스터 {len(posters)}개 저장")

if __name__ == "__main__":
    main()
