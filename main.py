"""북플래닛 | 도서 활동 및 Neon PostgreSQL 로그인."""

from __future__ import annotations

import hashlib
import html
import json
import hmac
import os
import re
import math
import unicodedata
import socket
import ssl

from datetime import date, timedelta, datetime
from zoneinfo import ZoneInfo
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, HTTPRedirectHandler, build_opener

import psycopg
import streamlit as st

from PIL import Image, ImageDraw, ImageFont

from bookplanet_db import (
    connect as db_connect,
    check_database,
    reset_legacy_session,
)


st.set_page_config(
    page_title="북플래닛 | 도서 활동",
    page_icon="🪐",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROOT = Path(__file__).resolve().parent
CHARACTER_PATH = ROOT / "reader_character.png"

ZONES = ["한줄평", "독후감", "책갈피"]
EMOJIS = ["💬", "📝", "🔖"]

PALETTES = {
    "크림": ("#FFF4E4", "#91644C", "#49372C"),
    "민트": ("#E2F4EC", "#3D8577", "#29473E"),
    "라벤더": ("#F1E9FA", "#7862A6", "#4C3D62"),
    "밤하늘": ("#1C2B49", "#D9BB83", "#F6EDD6"),
    "벚꽃": ("#FFF0F4", "#C47791", "#724359"),
    "바다": ("#E7F4FA", "#3685A3", "#264D67"),
}


# 세션 초기화
def init_state():
    defaults = {
        "bm_pos": 0,
        "bm_zone": None,
        "bm_user_id": None,
        "bm_username": None,
        "bm_books": {},
        "bm_selected": None,
        "bm_library_books": {},
        "bm_reviews": {},
        "bm_reports": {},
        "bm_bookmarks": {},
        "bm_png": None,
        "bm_png_key": None,
        "bm_search_results": None,
        "bm_last_query": "",
        "bm_popular_results": None,
        "bm_popular_dates": None,
        "bm_catalog_error": None,
        "bm_search_mode": "제목",
        "rg_events": [],
        "rg_progress": {},
        "rg_goals": {},
    }

    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def record_id(title, author):
    return (
        title.strip().casefold()
        + "|"
        + author.strip().casefold()
    )


def reset_session():
    st.session_state.clear()
    st.session_state["bm_neon_session_v1"] = True


# 비밀번호 해시
def password_hash(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        200_000,
    )


# 회원가입
def register_user(username, password):

    if not re.fullmatch(
        r"[A-Za-z0-9_]{3,20}", username
    ):
        return (
            "아이디는 영문·숫자·밑줄로 "
            "3~20자 입력해 주세요."
        )

    if len(password) < 8:
        return "비밀번호는 8자 이상 입력해 주세요."

    if len(password) > 128:
        return "비밀번호는 128자 이하로 입력해 주세요."

    salt = os.urandom(16)

    try:
        with db_connect() as db:
            db.execute(
                "INSERT INTO users "
                "(username,salt,pw_hash) "
                "VALUES(?,?,?)",
                (
                    username,
                    salt,
                    password_hash(password, salt),
                ),
            )

        return None

    except psycopg.errors.UniqueViolation:
        return "이미 사용 중인 아이디입니다."

    except (OSError, psycopg.Error):
        return "계정 저장소에 연결하지 못했습니다."


# 로그인 인증
def authenticate(username, password):

    try:
        with db_connect() as db:
            row = db.execute(
                "SELECT id,salt,pw_hash "
                "FROM users WHERE username=?",
                (username,),
            ).fetchone()

        if row and hmac.compare_digest(
            password_hash(password, bytes(row[1])),
            bytes(row[2]),
        ):
            return row[0]

    except (OSError, psycopg.Error):
        return None

    return None


# 사용자별 독서 기록 불러오기
def load_records(user_id):

    try:
        with db_connect() as db:

            book_rows = db.execute(
                "SELECT book_key,title,author "
                "FROM books WHERE user_id=?",
                (user_id,),
            ).fetchall()

            review_rows = db.execute(
                "SELECT book_key,rating,content "
                "FROM reviews WHERE user_id=?",
                (user_id,),
            ).fetchall()

            report_rows = db.execute(
                "SELECT book_key,reason,scene,thought "
                "FROM reports WHERE user_id=?",
                (user_id,),
            ).fetchall()

            bookmark_rows = db.execute(
                "SELECT book_key,quote,palette,design_json "
                "FROM bookmarks WHERE user_id=?",
                (user_id,),
            ).fetchall()

            library_rows = db.execute(
                "SELECT book_key,title,author,publisher,image_url "
                "FROM library_books WHERE user_id=?",
                (user_id,),
            ).fetchall()

    except (OSError, psycopg.Error):
        return False

    st.session_state.bm_books = {
        key: {
            "title": title,
            "author": author,
        }
        for key, title, author in book_rows
    }

    st.session_state.bm_reviews = {
        key: {
            "rating": rating,
            "text": content,
        }
        for key, rating, content in review_rows
    }

    st.session_state.bm_reports = {
        key: {
            "reason": reason,
            "scene": scene,
            "thought": thought,
        }
        for key, reason, scene, thought in report_rows
    }

    st.session_state.bm_bookmarks = {}

    for key, quote, palette, design_json in bookmark_rows:

        try:
            options = json.loads(design_json or "{}")

            if not isinstance(options, dict):
                options = {}

        except (ValueError, TypeError):
            options = {}

        st.session_state.bm_bookmarks[key] = {
            "quote": quote,
            "palette": palette,
            "layout": options.get("layout", "클래식 세로"),
            "motif": options.get("motif", "별"),
            "signature": options.get("signature", ""),
        }

    st.session_state.bm_library_books = {
        key: {
            "title": title,
            "author": author,
            "publisher": publisher,
            "image_url": image_url,
        }
        for key, title, author, publisher, image_url in library_rows
    }

    # 로그인 후 이전 활동 도서를 자동 선택하지 않음
    # 새로운 검색 또는 직접 입력을 통해 활동 도서 선택
    st.session_state.bm_selected = None

    st.session_state.bm_png = None
    st.session_state.bm_png_key = None

    return True


TABLES = {
    "bookmoa_books": (
        "books",
        ("title", "author"),
    ),

    "bookmoa_reviews": (
        "reviews",
        ("rating", "content"),
    ),

    "bookmoa_reports": (
        "reports",
        ("reason", "scene", "thought"),
    ),

    "bookmoa_bookmarks": (
        "bookmarks",
        ("quote", "palette"),
    ),
}


# 독서 활동 날짜 기록
def make_event(key, kind):
    now = datetime.now(ZoneInfo("Asia/Seoul"))

    return {
        "book_key": key,
        "kind": kind,
        "event_date": now.date().isoformat(),
        "created_at": now.isoformat(timespec="seconds"),
    }


def insert_event(db, uid, event):
    db.execute(
        "INSERT INTO reading_events "
        "(user_id,book_key,kind,event_date,created_at) "
        "VALUES(?,?,?,?,?)",
        (
            uid,
            event["book_key"],
            event["kind"],
            event["event_date"],
            event["created_at"],
        ),
    )


# 독서 활동 저장
def save_record(table, data, key):

    if table not in TABLES:
        return False

    uid = st.session_state.bm_user_id

    event_type = {
        "book맞아. 회원가입을 시도하기 전에 입력 조건을 알려주는 게 사용자 편의성 측면에서 더 좋아.

회원가입 탭을 열면 입력창 위에 다음 안내가 먼저 표시되도록 하자.

<card gap={3}>
  <segmented-control options={[{"label":"로그인","value":"login"},{"label":"회원가입","value":"signup"}]} value="signup" disabled={true}/>
  <box background="#E8F2FC" radius="md" padding={3} theme="light" gap={1}>
    **회원가입 안내**

    - 아이디: 영문, 숫자, 밑줄(_) 3~20자
    - 비밀번호: 8~128자
    - 비밀번호 확인: 동일하게 입력
  </box>
  <label>새 아이디</label>
  <input placeholder="예: book123" disabled={true}/>
  <label>새 비밀번호</label>
  <input inputType="password" placeholder="8~128자 입력" disabled={true}/>
  <label>비밀번호 확인</label>
  <input inputType="password" placeholder="비밀번호 다시 입력" disabled={true}/>
  <button block disabled={true}>회원가입</button>
  <caption>수정 후 화면 예시</caption>
</card>

### MAIN에 추가 반영할 코드

```python
        with signup_tab:
            st.info(
                "**회원가입 안내**\n\n"
                "- 아이디: 영문·숫자·밑줄(_) 3~20자\n"
                "- 비밀번호: 8~128자\n"
                "- 비밀번호 확인: 동일하게 입력"
            )

            with st.form("signup_form", clear_on_submit=True):
                new_username = st.text_input(
                    "새 아이디",
                    placeholder="예: book123",
                )

                new_password = st.text_input(
                    "새 비밀번호",
                    type="password",
                    placeholder="8~128자 입력",
                )

                confirm = st.text_input(
                    "비밀번호 확인",
                    type="password",
                    placeholder="비밀번호 다시 입력",
                )

                submitted = st.form_submit_button("회원가입")

            if submitted:
                if new_password != confirm:
                    st.error("비밀번호가 일치하지 않습니다.")

                else:
                    error = register_user(
                        new_username.strip(), new_password
                    )

                    if error:
                        st.error(error)
                    else:
                        st.success(
                            "가입되었습니다. "
                            "로그인 탭에서 로그인해 주세요."
                        )
