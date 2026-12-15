"""북플래닛 PAGE 0 | 독서 성장 기록."""

from __future__ import annotations

import calendar
import html
import json
import re
import unicodedata

from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, HTTPRedirectHandler, build_opener

import psycopg
import streamlit as st

from bookplanet_db import connect, reset_legacy_session


st.set_page_config(
    page_title="북플래닛 | 독서 성장 기록",
    page_icon="📊",
    layout="wide",
)

ROOT = Path(__file__).resolve().parent.parent
TODAY = datetime.now(ZoneInfo("Asia/Seoul")).date()
MONTH = TODAY.strftime("%Y-%m")

MIN_YEAR = 2000
MAX_YEAR = 2100


# 사용자별 기록 불러오기
def load_data():
    uid = st.session_state.get("bm_user_id")

    if uid is None:
        return {
            "books": dict(st.session_state.setdefault("bm_books", {})),
            "reviews": dict(st.session_state.setdefault("bm_reviews", {})),
            "reports": dict(st.session_state.setdefault("bm_reports", {})),
            "bookmarks": dict(st.session_state.setdefault("bm_bookmarks", {})),
            "progress": dict(st.session_state.setdefault("rg_progress", {})),
            "goals": dict(st.session_state.setdefault("rg_goals", {})),
            "events": list(st.session_state.setdefault("rg_events", [])),
        }

    with connect() as db:
        books = db.execute(
            "SELECT book_key,title,author "
            "FROM books WHERE user_id=?",
            (uid,),
        ).fetchall()

        reviews = db.execute(
            "SELECT book_key,rating,content "
            "FROM reviews WHERE user_id=?",
            (uid,),
        ).fetchall()

        reports = db.execute(
            "SELECT book_key,reason,scene,thought "
            "FROM reports WHERE user_id=?",
            (uid,),
        ).fetchall()

        bookmarks = db.execute(
            "SELECT book_key,quote,palette "
            "FROM bookmarks WHERE user_id=?",
            (uid,),
        ).fetchall()

        progress = db.execute(
            "SELECT book_key,title,author,total_pages,"
            "current_page,status,completed_on,updated_on "
            "FROM reading_progress WHERE user_id=?",
            (uid,),
        ).fetchall()

        goals = db.execute(
            "SELECT month,target_books "
            "FROM reading_goals WHERE user_id=?",
            (uid,),
        ).fetchall()

        # 과거 활동 기록까지 모두 조회
        events = db.execute(
            "SELECT book_key,kind,event_date,created_at "
            "FROM reading_events WHERE user_id=? "
            "ORDER BY id DESC",
            (uid,),
        ).fetchall()

    return {
        "books": {
            key: {"title": title, "author": author}
            for key, title, author in books
        },

        "reviews": {
            key: {"rating": rating, "text": text}
            for key, rating, text in reviews
        },

        "reports": {
            key: {
                "reason": reason,
                "scene": scene,
                "thought": thought,
            }
            for key, reason, scene, thought in reports
        },

        "bookmarks": {
            key: {"quote": quote, "palette": palette}
            for key, quote, palette in bookmarks
        },

        "progress": {
            key: {
                "title": title,
                "author": author,
                "total_pages": total,
                "current_page": current,
                "status": status,
                "completed_on": completed,
                "updated_on": updated,
            }
            for (
                key, title, author, total,
                current, status, completed, updated
            ) in progress
        },

        "goals": {
            month: target
            for month, target in goals
        },

        "events": [
            {
                "book_key": key,
                "kind": kind,
                "event_date": day,
                "created_at": created,
            }
            for key, kind, day, created in events
        ],
    }


# 월간 독서 목표 저장
def save_goal(target):
    uid = st.session_state.get("bm_user_id")

    if uid is None:
        st.session_state.setdefault("rg_goals", {})[MONTH] = target
        return True

    try:
        with connect() as db:
            db.execute(
                "INSERT INTO reading_goals "
                "(user_id,month,target_books) "
                "VALUES(?,?,?) "
                "ON CONFLICT (user_id,month) "
                "DO UPDATE SET target_books=EXCLUDED.target_books",
                (uid, MONTH, target),
            )

        return True

    except (psycopg.Error, OSError):
        st.error("목표 저장에 실패했습니다.")
        return False


# 정보나루 API 연결
class ProgressApiError(Exception):
    pass


class ProgressHTTPSRedirect(HTTPRedirectHandler):

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.lower().startswith("https://"):
            raise URLError("HTTPS 연결만 허용합니다.")

        return super().redirect_request(
            req, fp, code, msg, headers, newurl
        )


PROGRESS_OPENER = build_opener(ProgressHTTPSRedirect)

PROGRESS_API_BASES = (
    "https://data4library.kr/api",
    "https://www.data4library.kr/api",
)


def progress_api_key():
    try:
        return str(
            st.secrets.get("DATA4LIBRARY_API_KEY", "")
        ).strip()

    except (FileNotFoundError, KeyError, OSError):
        return ""


# 도서별 고유 식별값
def progress_book_key(book):
    return (
        book["title"].strip().casefold()
        + "|"
        + book.get("author", "").strip().casefold()
    )


# 검색 정확도 향상을 위한 제목 정규화
def progress_normalized_title(value):
    value = unicodedata.normalize(
        "NFKC", str(value)
    ).casefold()

    return "".join(c for c in value if c.isalnum())


def progress_clean_text(value, limit=160):
    plain = re.sub(
        r"<[^>]*>",
        "",
        html.unescape(str(value or ""))
    )

    return re.sub(r"\s+", " ", plain).strip()[:limit]


# API 응답 캐싱 및 예외 처리
@st.cache_data(ttl=600, show_spinner=False)
def progress_api_page(keyword, api_key, page):

    params = urlencode({
        "authKey": api_key,
        "format": "json",
        "keyword": keyword,
        "pageNo": page,
        "pageSize": 30,
    })

    for base in PROGRESS_API_BASES:

        try:
            req = Request(
                base + "/srchBooks?" + params,
                headers={
                    "Accept": "application/json",
                    "User-Agent": "BookPlanet/1.0",
                },
            )

            with PROGRESS_OPENER.open(
                req, timeout=8
            ) as response:
                raw = response.read(1_500_001)

            if len(raw) > 1_500_000:
                continue

            parsed = json.loads(raw.decode("utf-8-sig"))

            body = (
                parsed.get("response")
                if isinstance(parsed, dict)
                else None
            )

            if not isinstance(body, dict):
                continue

            if any(
                body.get(k)
                for k in ("error", "errorMsg", "errorMessage")
            ):
                continue

            docs = body.get("docs", [])

            if isinstance(docs, dict):
                docs = [docs]

            if not isinstance(docs, list):
                continue

            books = []

            for entry in docs:
                if not isinstance(entry, dict):
                    continue

                doc = entry.get("doc", entry)

                if not isinstance(doc, dict):
                    continue

                title = progress_clean_text(
                    doc.get("bookname") or doc.get("title"),
                    110,
                )

                if not title:
                    continue

                image = str(
                    doc.get("bookImageURL") or ""
                ).strip()

                books.append({
                    "title": title,
                    "author": progress_clean_text(
                        doc.get("authors") or doc.get("author"),
                        100,
                    ),
                    "publisher": progress_clean_text(
                        doc.get("publisher"), 70
                    ),
                    "image_url": (
                        image
                        if image.startswith(("https://", "http://"))
                        else ""
                    ),
                })

            return books, len(docs)

        except (
            HTTPError,
            URLError,
            OSError,
            ValueError,
        ):
            continue

    raise ProgressApiError(
        "정보나루 API 연결에 실패했습니다. "
        "인증키 또는 네트워크를 확인해 주세요."
    )


# 도서 제목 검색 및 결과 정렬
def search_progress_books(keyword, api_key):
    term = progress_normalized_title(keyword)

    if not term:
        return []

    matches = {}

    for page in (1, 2, 3):
        books, count = progress_api_page(
            keyword, api_key, page
        )

        for book in books:
            title = progress_normalized_title(book["title"])

            if term in title:
                matches.setdefault(
                    progress_book_key(book), book
                )

        if len(matches) >= 9 or count < 30:
            break

    def priority(book):
        title = progress_normalized_title(book["title"])

        return (
            0 if title == term
            else 1 if title.startswith(term)
            else 2,
            title,
        )

    return sorted(
        matches.values(), key=priority
    )[:9]


# 신규 도서 등록 및 기존 독서 진도 수정
def save_progress(
    key, book, total, current, status, old=None
):

    # 잘못된 쪽수 입력 제한
    if total < 1 or current < 0 or current > total:
        st.warning(
            "전체 쪽수와 현재 읽은 쪽수를 확인하세요."
        )
        return

    is_new = old is None
    previous = old or {}

    if status == "완독":
        current = total

    completed_on = (
        previous.get("completed_on") or TODAY.isoformat()
        if status == "완독"
        else None
    )

    value = {
        "title": book["title"],
        "author": book.get("author", ""),
        "total_pages": total,
        "current_page": current,
        "status": status,
        "completed_on": completed_on,
        "updated_on": TODAY.isoformat(),
    }

    if status == "완독" and previous.get("status") != "완독":
        kind = "완독"
    else:
        kind = "독서 진도 등록" if is_new else "독서 진도"

    moment = datetime.now(ZoneInfo("Asia/Seoul"))

    event = {
        "book_key": key,
        "kind": kind,
        "event_date": moment.date().isoformat(),
        "created_at": moment.isoformat(timespec="seconds"),
    }

    uid = st.session_state.get("bm_user_id")

    try:

        # 비로그인 사용자의 임시 기록
        if uid is None:
            records = st.session_state.setdefault(
                "rg_progress", {}
            )

            if is_new and key in records:
                st.warning("이미 등록된 도서입니다.")
                return

            if not is_new and key not in records:
                st.warning("수정할 독서 기록을 찾을 수 없습니다.")
                return

            records[key] = value

            st.session_state.setdefault(
                "rg_events", []
            ).append(event)

        # 로그인 사용자의 외부 DB 기록
        else:
            with connect() as db:

                # 신규 등록: INSERT
                if is_new:
                    cursor = db.execute(
                        "INSERT INTO reading_progress "
                        "(user_id,book_key,title,author,"
                        "total_pages,current_page,status,"
                        "completed_on,updated_on) "
                        "VALUES(?,?,?,?,?,?,?,?,?) "
                        "ON CONFLICT (user_id,book_key) "
                        "DO NOTHING",
                        (
                            uid,
                            key,
                            value["title"],
                            value["author"],
                            total,
                            current,
                            status,
                            completed_on,
                            value["updated_on"],
                        ),
                    )

                    if cursor.rowcount == 0:
                        st.warning("이미 등록된 도서입니다.")
                        return

                # 기존 진도 수정: UPDATE
                else:
                    cursor = db.execute(
                        "UPDATE reading_progress SET "
                        "total_pages=?,current_page=?,"
                        "status=?,completed_on=?,updated_on=? "
                        "WHERE user_id=? AND book_key=?",
                        (
                            total,
                            current,
                            status,
                            completed_on,
                            value["updated_on"],
                            uid,
                            key,
                        ),
                    )

                    if cursor.rowcount == 0:
                        st.warning(
                            "수정할 독서 기록을 찾을 수 없습니다."
                        )
                        return

                # 독서 활동 달력에 기록
                db.execute(
                    "INSERT INTO reading_events "
                    "(user_id,book_key,kind,event_date,created_at) "
                    "VALUES(?,?,?,?,?)",
                    (
                        uid,
                        key,
                        kind,
                        event["event_date"],
                        event["created_at"],
                    ),
                )

        if is_new:
            st.session_state["rg_register_book"] = None

        st.session_state["rg_progress_notice"] = (
            "독서 진도를 등록했습니다."
            if is_new
            else "독서 진도를 수정했습니다."
        )

        st.rerun()

    except (psycopg.Error, OSError):
        st.error("독서 진도 저장에 실패했습니다.")


# 독서 진도 입력 양식
def progress_form(key, book, old=None):
    previous = old or {}

    total_default = max(
        1,
        min(100000, int(previous.get("total_pages", 1))),
    )

    current_default = max(
        0,
        min(100000, int(previous.get("current_page", 0))),
    )

    status_index = (
        1 if previous.get("status") == "완독" else 0
    )

    prefix = "new" if old is None else "edit"

    form_key = (
        f"rg_{prefix}_{key}_{total_default}_"
        f"{current_default}_{status_index}"
    )

    with st.form(form_key):
        left, right = st.columns(2)

        total = left.number_input(
            "전체 쪽수",
            min_value=1,
            max_value=100000,
            value=total_default,
        )

        current = right.number_input(
            "현재 읽은 쪽수",
            min_value=0,
            max_value=100000,
            value=current_default,
        )

        status = st.radio(
            "상태",
            ("읽는 중", "완독"),
            horizontal=True,
            index=status_index,
        )

        clicked = st.form_submit_button(
            "독서 진도 등록"
            if old is None
            else "독서 진도 수정",
            type="primary",
        )

    if clicked:
        save_progress(
            key,
            book,
            int(total),
            int(current),
            status,
            old,
        )


# 독립적인 도서 검색 및 독서 진도 관리
def show_progress_manager(progress):

    st.markdown("### 📖 책별 독서 진도")

    notice = st.session_state.pop(
        "rg_progress_notice", None
    )

    if notice:
        st.success(notice)

    st.caption(
        "정보나루에서 책을 검색하여 등록하고 "
        "독서 진도를 관리하세요."
    )

    with st.form("rg_progress_search"):
        keyword = st.text_input(
            "도서 제목",
            max_chars=100,
        )

        submitted = st.form_submit_button(
            "🔍 도서 검색",
            type="primary",
        )

    if submitted:
        st.session_state["rg_register_book"] = None
        st.session_state["rg_progress_search_results"] = None

        if not keyword.strip():
            st.warning("도서 제목을 입력해 주세요.")

        else:
            api_key = progress_api_key()

            if not api_key:
                st.warning(
                    "정보나루 API 인증키를 확인해 주세요."
                )

            else:
                try:
                    with st.spinner("도서를 검색하고 있습니다."):
                        st.session_state[
                            "rg_progress_search_results"
                        ] = search_progress_books(
                            keyword.strip(),
                            api_key,
                        )

                except ProgressApiError as exc:
                    st.error(str(exc))

    results = st.session_state.get(
        "rg_progress_search_results"
    )

    # 검색 결과
    if results is not None:

        if not results:
            st.info("검색 결과가 없습니다.")

        for i, book in enumerate(results):
            key = progress_book_key(book)

            with st.container(border=True):
                cover, detail = st.columns([1, 4])

                if book.get("image_url"):
                    cover.image(
                        book["image_url"],
                        width=75,
                    )

                with detail:
                    st.markdown(f"**{book['title']}**")

                    st.caption(
                        " · ".join(
                            x for x in (
                                book.get("author"),
                                book.get("publisher"),
                            )
                            if x
                        )
                    )

                    if key in progress:
                        st.caption("이미 등록된 도서")

                    elif st.button(
                        "이 책 등록",
                        key=f"rg_select_{i}_{key}",
                    ):
                        st.session_state[
                            "rg_register_book"
                        ] = book

                        st.rerun()

        if st.button(
            "검색 결과 닫기",
            key="rg_close_search",
        ):
            st.session_state[
                "rg_progress_search_results"
            ] = None

            st.rerun()

    # 신규 도서 등록
    selected = st.session_state.get("rg_register_book")

    if selected:
        key = progress_book_key(selected)

        if key in progress:
            st.info(
                "이미 등록된 도서입니다. "
                "아래 목록에서 수정하세요."
            )

        else:
            with st.container(border=True):
                st.markdown(f"#### 📘 {selected['title']}")
                st.caption(selected.get("author", ""))

                progress_form(key, selected)

        if st.button(
            "등록 취소",
            key="rg_cancel_register",
        ):
            st.session_state["rg_register_book"] = None
            st.rerun()

    # 등록한 도서의 진도 목록
    st.markdown("#### 등록한 도서")

    if not progress:
        st.info("아직 등록한 도서가 없습니다.")
        return

    ordered = sorted(
        progress.items(),
        key=lambda pair: (
            str(pair[1].get("updated_on") or ""),
            pair[1]["title"],
        ),
        reverse=True,
    )

    for key, item in ordered:

        with st.container(border=True):
            st.markdown(f"**📘 {item['title']}**")

            if item.get("author"):
                st.caption(item["author"])

            total = max(1, int(item["total_pages"]))
            current = int(item["current_page"])

            ratio = max(
                0.0,
                min(1.0, current / total),
            )

            st.progress(ratio)

            st.caption(
                f"{current} / {total}쪽 · "
                f"{ratio:.0%} · {item['status']}"
            )

            if item.get("completed_on"):
                st.caption(f"완독일: {item['completed_on']}")

            if item.get("updated_on"):
                st.caption(f"최근 수정일: {item['updated_on']}")

            with st.expander("독서 진도 수정"):
                progress_form(key, item, item)


# 공통 사이드바
def sidebar():
    with st.sidebar:
        st.title("🪐 북플래닛")

        links = [
            ("main.py", "📖 도서 활동"),
            (
                "pages/0_독서_성장_기록.py",
                "📊 독서 성장 기록",
            ),
            (
                "pages/1_독서_집중실.py",
                "⏱️ 독서 집중실",
            ),
            (
                "pages/2_숏폼_브레이커.py",
                "🎮 숏폼 브레이커",
            ),
        ]

        for path, label in links:
            if (ROOT / path).is_file():
                st.page_link(
                    path,
                    label=label,
                    use_container_width=True,
                )

        st.divider()
        st.markdown("#### 👤 내 계정")

        uid = st.session_state.get("bm_user_id")

        if uid is not None:
            username = (
                st.session_state.get("bm_username")
                or "사용자"
            )

            st.success(f"{username}님 로그인 중")

        else:
            st.info(
                "도서 활동에서 로그인할 수 있습니다."
            )


# 달력 초기 설정
def init_calendar():
    st.session_state.setdefault(
        "rg_calendar_date",
        TODAY,
    )


# 선택 날짜 변경
def set_calendar_date(selected):
    st.session_state["rg_calendar_date"] = selected
    st.session_state["rg_calendar_year"] = selected.year
    st.session_state["rg_calendar_month"] = selected.month


# 이전 달 및 다음 달 이동
def move_calendar_month(direction):
    selected = st.session_state.get(
        "rg_calendar_date", TODAY
    )

    year = selected.year
    month = selected.month + direction

    if month < 1:
        year -= 1
        month = 12

    elif month > 12:
        year += 1
        month = 1

    if not MIN_YEAR <= year <= MAX_YEAR:
        return

    last_day = calendar.monthrange(year, month)[1]
    day = min(selected.day, last_day)

    set_calendar_date(date(year, month, day))


# 연도 및 월 직접 선택
def change_calendar_month():
    selected = st.session_state.get(
        "rg_calendar_date", TODAY
    )

    year = int(st.session_state["rg_calendar_year"])
    month = int(st.session_state["rg_calendar_month"])

    last_day = calendar.monthrange(year, month)[1]
    day = min(selected.day, last_day)

    set_calendar_date(date(year, month, day))


# 이번 달로 이동
def return_to_today():
    set_calendar_date(TODAY)


# 선택한 날짜의 활동 기록 확인
def show_daily_events(selected, events, books):
    selected_text = selected.isoformat()

    daily_events = [
        event
        for event in events
        if str(event["event_date"]) == selected_text
    ]

    st.markdown(
        f"#### 📅 {selected.year}년 "
        f"{selected.month}월 {selected.day}일 활동 기록"
    )

    if not daily_events:
        st.info(
            "선택한 날짜에 기록된 독서 활동이 없습니다."
        )
        return

    st.caption(f"총 {len(daily_events)}개의 독서 활동")

    icons = {
        "독후감": "📝",
        "한줄평": "💬",
        "책갈피": "🔖",
        "독서 진도 등록": "📖",
        "독서 진도": "📖",
        "완독": "🏆",
    }

    daily_events.sort(
        key=lambda event: str(event.get("created_at", "")),
        reverse=True,
    )

    for event in daily_events:
        key = event["book_key"]

        book = books.get(
            key,
            {
                "title": key.split("|")[0],
                "author": "",
            },
        )

        kind = event["kind"]
        icon = icons.get(kind, "📚")

        created = str(event.get("created_at", ""))

        try:
            timestamp = datetime.fromisoformat(created)

            if timestamp.tzinfo is not None:
                timestamp = timestamp.astimezone(
                    ZoneInfo("Asia/Seoul")
                )

            activity_time = timestamp.strftime("%H:%M")

        except (ValueError, TypeError):
            activity_time = ""

        with st.container(border=True):
            st.markdown(f"**📘 {book['title']}**")

            if book.get("author"):
                st.caption(book["author"])

            st.write(f"{icon} {kind}")

            if activity_time:
                st.caption(f"기록 시간: {activity_time}")


# 독서 활동 달력
def activity_calendar(events, books):
    init_calendar()

    selected = st.session_state["rg_calendar_date"]

    st.markdown("### 🗓️ 독서 활동 달력")

    st.session_state["rg_calendar_year"] = selected.year
    st.session_state["rg_calendar_month"] = selected.month

    left, middle, right = st.columns(3)

    with left:
        st.button(
            "◀ 이전 달",
            key="rg_previous_month",
            use_container_width=True,
            on_click=move_calendar_month,
            args=(-1,),
            disabled=(
                selected.year == MIN_YEAR
                and selected.month == 1
            ),
        )

    with middle:
        st.button(
            "이번 달",
            key="rg_today_month",
            use_container_width=True,
            on_click=return_to_today,
        )

    with right:
        st.button(
            "다음 달 ▶",
            key="rg_next_month",
            use_container_width=True,
            on_click=move_calendar_month,
            args=(1,),
            disabled=(
                selected.year == MAX_YEAR
                and selected.month == 12
            ),
        )

    year_col, month_col = st.columns(2)

    with year_col:
        st.selectbox(
            "연도 선택",
            list(range(MIN_YEAR, MAX_YEAR + 1)),
            format_func=lambda y: f"{y}년",
            key="rg_calendar_year",
            on_change=change_calendar_month,
        )

    with month_col:
        st.selectbox(
            "월 선택",
            list(range(1, 13)),
            format_func=lambda m: f"{m}월",
            key="rg_calendar_month",
            on_change=change_calendar_month,
        )

    selected = st.session_state["rg_calendar_date"]

    year = selected.year
    month = selected.month

    displayed_month = f"{year:04d}-{month:02d}"

    active_days = {
        str(event["event_date"])
        for event in events
        if str(event["event_date"]).startswith(displayed_month)
    }

    st.markdown(
        f"""
        <div style="
            text-align:center;
            font-size:26px;
            font-weight:700;
            color:#397B57;
            padding:16px 0;
        ">
            {year}년 {month}월
        </div>
        """,
        unsafe_allow_html=True,
    )

    weekdays = (
        "월", "화", "수", "목", "금", "토", "일",
    )

    for index, (col, name) in enumerate(
        zip(st.columns(7), weekdays)
    ):
        color = (
            "#D65A5A"
            if index == 6
            else "#4683C5"
            if index == 5
            else "#668173"
        )

        col.markdown(
            f"""
            <div style="
                text-align:center;
                font-weight:700;
                color:{color};
            ">
                {name}
            </div>
            """,
            unsafe_allow_html=True,
        )

    weeks = calendar.Calendar(
        firstweekday=0
    ).monthdayscalendar(year, month)

    for week in weeks:
        columns = st.columns(7)

        for col, day in zip(columns, week):

            if day == 0:
                col.write(" ")
                continue

            current_date = date(year, month, day)
            date_text = current_date.isoformat()

            has_activity = date_text in active_days
            is_selected = current_date == selected

            label = (
                f"🟢 {day}"
                if has_activity
                else str(day)
            )

            with col:
                st.button(
                    label,
                    key=f"rg_day_{date_text}",
                    use_container_width=True,
                    type=(
                        "primary"
                        if is_selected
                        else "secondary"
                    ),
                    on_click=set_calendar_date,
                    args=(current_date,),
                    help=(
                        "독서 활동 기록 보기"
                        if has_activity
                        else "날짜 선택"
                    ),
                )

    st.caption(
        "🟢 독서 활동 기록이 있는 날짜입니다. "
        "날짜를 클릭하면 활동 내용을 확인할 수 있습니다."
    )

    st.caption(
        f"{month}월 독서 활동일: {len(active_days)}일"
    )

    st.divider()

    show_daily_events(selected, events, books)


# 저장된 독후감 열람
def show_report(report):
    st.markdown("**📝 독후감**")

    fields = [
        ("1. 읽게 된 이유", "reason"),
        ("2. 기억에 남는 내용", "scene"),
        ("3. 읽은 뒤의 생각과 배운 점", "thought"),
    ]

    for title, field in fields:
        st.markdown(f"**{title}**")
        st.write(report.get(field, ""))

    st.caption("저장된 독후감은 열람만 가능합니다.")


# 한줄평 및 책갈피 수정 화면 이동
def open_activity(key, book, zone):

    if zone not in (0, 2):
        return

    st.session_state.setdefault("bm_books", {})[key] = book

    st.session_state.bm_selected = key
    st.session_state.bm_zone = zone

    st.switch_page("main.py")


# 메인 화면
def main():
    reset_legacy_session()

    sidebar()

    st.title("📊 독서 성장 기록")

    st.caption(
        "독후감과 독서 활동을 확인하고 "
        "목표와 진도를 관리하는 공간입니다."
    )

    if st.session_state.get("bm_user_id") is None:
        st.info(
            "로그인하면 독서 기록과 목표를 "
            "외부 데이터베이스에 저장할 수 있습니다."
        )

    try:
        data = load_data()

    except (psycopg.Error, OSError):
        st.error("독서 기록을 불러올 수 없습니다.")
        return

    books = data["books"]
    reviews = data["reviews"]
    reports = data["reports"]
    bookmarks = data["bookmarks"]
    progress = data["progress"]
    goals = data["goals"]
    events = data["events"]

    # 직접 등록한 도서도 달력에서 제목을 표시
    for key, item in progress.items():
        books.setdefault(
            key,
            {
                "title": item["title"],
                "author": item["author"],
            },
        )

    completed = sum(
        item["status"] == "완독"
        for item in progress.values()
    )

    monthly = sum(
        item["status"] == "완독"
        and str(
            item["completed_on"] or ""
        ).startswith(MONTH)
        for item in progress.values()
    )

    active_days = len({
        event["event_date"]
        for event in events
        if str(event["event_date"]).startswith(MONTH)
    })

    # 독서 활동 요약
    labels = [
        "완독한 책",
        "이번 달 완독",
        "작성한 독후감",
        "이번 달 활동일",
    ]

    values = [
        f"{completed}권",
        f"{monthly}권",
        f"{len(reports)}편",
        f"{active_days}일",
    ]

    for col, label, value in zip(
        st.columns(4), labels, values
    ):
        col.metric(label, value)

    st.divider()

    # 월간 독서 목표
    st.markdown("### 🎯 이번 달 독서 목표")

    target = int(goals.get(MONTH, 4))

    left, right = st.columns([2, 1])

    with left:
        with st.form("rg_goal"):
            requested = st.number_input(
                "이번 달 완독 목표(권)",
                min_value=1,
                max_value=30,
                value=max(1, min(30, target)),
            )

            clicked = st.form_submit_button(
                "목표 저장",
                type="primary",
            )

        if clicked and save_goal(int(requested)):
            st.rerun()

    with right:
        st.metric(
            "달성률",
            f"{monthly / max(target, 1):.0%}",
        )

        st.caption(f"{monthly} / {target}권 완독")

    st.progress(
        min(1.0, monthly / max(target, 1))
    )

    st.divider()

    # 독립적인 도서 검색, 등록 및 진도 관리
    show_progress_manager(progress)

    st.divider()

    # 날짜별 독서 활동 달력
    activity_calendar(events, books)

    st.divider()

    # 작성한 독서 활동 확인
    st.markdown("### 📝 작성한 독서 활동 확인")

    st.caption(
        "독후감은 도서 활동에서 작성하며, "
        "저장된 독후감은 이곳에서 열람만 가능합니다."
    )

    keys = list(
        dict.fromkeys([
            *reports,
            *reviews,
            *bookmarks,
        ])
    )

    if not keys:
        st.info("아직 작성한 기록이 없습니다.")

    for key in keys:

        book = books.get(
            key,
            {
                "title": key.split("|")[0],
                "author": "",
            },
        )

        labels = [
            label
            for label, source in (
                ("독후감", reports),
                ("한줄평", reviews),
                ("책갈피", bookmarks),
            )
            if key in source
        ]

        with st.expander(
            f"📘 {book['title']} · "
            f"{' · '.join(labels)}"
        ):

            # 독후감은 열람만 가능
            if key in reports:
                show_report(reports[key])

            # 한줄평 수정
            if key in reviews:
                st.divider()

                st.markdown("**💬 한줄평**")

                st.write(
                    "⭐" * int(reviews[key]["rating"]),
                    reviews[key]["text"],
                )

                if st.button(
                    "한줄평 수정하기",
                    key=f"rg_review_{key}",
                ):
                    open_activity(key, book, 0)

            # 책갈피 수정
            if key in bookmarks:
                st.divider()

                st.markdown("**🔖 책갈피 문장**")

                st.write(
                    bookmarks[key].get("quote", "")
                )

                if st.button(
                    "책갈피 수정하기",
                    key=f"rg_bookmark_{key}",
                ):
                    open_activity(key, book, 2)

    st.caption(
        "로그인한 사용자의 독서 목표와 진도, "
        "활동 기록은 Neon 외부 데이터베이스에 저장됩니다."
    )


if __name__ == "__main__":
    main()
