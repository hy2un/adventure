"""북플래닛 | 숏폼 브레이커. 책의 반격: 숏폼 방어 게임."""
from __future__ import annotations

from pathlib import Path
import random

import streamlit as st
from PIL import Image, ImageDraw, ImageFont
from bookplanet_db import reset_legacy_session

st.set_page_config(page_title="북플래닛 | 숏폼 브레이커", page_icon="🎮", layout="wide", initial_sidebar_state="expanded")
ROOT = Path(__file__).resolve().parent.parent
HERO_PATH = ROOT / "book_guardian.png"
DEMON_PATH = ROOT / "shortform_demon.png"
GOAL = 12
MAX_FOCUS = 3
LANES = 3
BOARD_W = 1400
BOARD_H = 760
LANE_Y = (314, 453, 592)
DEFENSE_X = 371

# 모든 화면의 공통 디자인: 단색 배경, 높은 명도 대비, 웹 글꼴
# 각 페이지에 독립적으로 포함되어 별도의 모듈 설치가 필요하지 않다.
def apply_space_theme():
    st.markdown('''<style>
    @import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard-dynamic-subset.css');
    @font-face {font-family:GmarketSans;src:url('https://cdn.jsdelivr.net/gh/projectnoonnu/noonfonts_2001@1.1/GmarketSansBold.woff') format('woff');font-weight:700;font-display:swap;}
    .stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"] {background:#F8FAFC!important;background-image:none!important;color:#111827!important;}
    .stApp,p,label,input,textarea,button,select {font-family:Pretendard,'Malgun Gothic',sans-serif!important;}
    [data-testid="stMain"] :is(h1,h2,h3,h4) {font-family:GmarketSans,Pretendard,'Malgun Gothic',sans-serif!important;color:#111827!important;letter-spacing:-.5px;}
    [data-testid="stMain"] :is(p,label,li) {color:#182230;}
    [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {color:#374151!important;}
    [data-testid="stHeader"] {background:#F8FAFC!important;}
    [data-testid="stMainBlockContainer"] {max-width:1350px;padding-top:2rem;padding-bottom:3rem;}
    [data-testid="stSidebar"] {background:#111827!important;background-image:none!important;border-right:1px solid #263246;}
    [data-testid="stSidebar"] :is(h1,h2,h3,h4,label,a,p,li) {color:#F8FAFC!important;}
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {color:#E2E8F0!important;}
    [data-testid="stSidebar"] a:hover {background:#273449;border-radius:10px;}
    [data-testid="stSidebar"] [role="tab"] {color:#F8FAFC!important;background:transparent!important;}
    [data-testid="stSidebar"] [data-testid="stAlert"] {background:#E8F0FA!important;border-radius:12px;}
    [data-testid="stSidebar"] [data-testid="stAlert"] :is(p,li) {color:#132239!important;}
    [data-testid="stSidebar"] [data-testid="stForm"] {background:#1C283A!important;border:1px solid #46566B!important;}
    [data-testid="stSidebar"] button p {color:inherit!important;}
    [data-testid="stSidebar"] button:not([role="tab"]) {color:#111827;}
    [data-baseweb="input"],[data-baseweb="textarea"],[data-baseweb="select"] > div {background:#FFFFFF!important;color:#111827!important;border-color:#A9B6C6!important;}
    input,textarea {color:#111827!important;background:#FFFFFF!important;}
    input::placeholder,textarea::placeholder {color:#596579!important;opacity:1;}
    [data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"], [data-testid="stMain"] [data-testid="stForm"], [data-testid="stMain"] [data-testid="stExpander"] {background:#FFFFFF!important;border-radius:16px!important;border-color:#CBD5E1!important;}
    [data-testid="stMain"] [data-testid="stMetricValue"] {color:#111827!important;}
    [data-testid="stMain"] [data-testid="stMetricLabel"] p {color:#263246!important;font-weight:600;}
    .stButton button,.stDownloadButton button,.stFormSubmitButton button {border-radius:10px!important;font-weight:650;min-height:42px;}
    button[kind="primary"],button[kind="primaryFormSubmit"],button[data-testid="stBaseButton-primary"],button[data-testid="stBaseButton-primaryFormSubmit"] {background:#17263D!important;color:#FFFFFF!important;border:1px solid #17263D!important;}
    button[kind="primary"] p,button[kind="primaryFormSubmit"] p,button[data-testid="stBaseButton-primary"] p,button[data-testid="stBaseButton-primaryFormSubmit"] p {color:#FFFFFF!important;}
    button[kind="primary"]:hover,button[kind="primaryFormSubmit"]:hover {background:#30465F!important;}
    button[kind="secondary"],button[kind="secondaryFormSubmit"] {color:#111827!important;background:#FFFFFF!important;border:1px solid #A9B6C6!important;}
    .stButton button:disabled {background:#E2E8F0!important;color:#334155!important;border:1px solid #CBD5E1!important;opacity:1!important;}
    .stButton button:disabled p {color:#334155!important;}
    button:focus-visible,a:focus-visible {outline:3px solid #3976B8!important;outline-offset:2px;}
    [data-testid="stProgress"] [role="progressbar"] > div > div {background:#233B59!important;}
    [data-testid="stImage"] img {border-radius:12px;}
    .bp-banner {position:relative;overflow:hidden;border-radius:20px;padding:32px 34px;margin-bottom:20px;min-height:182px;background:#101827!important;background-image:none!important;box-shadow:none!important;}
    .bp-banner:before {content:none!important;}
    .bp-banner-title {position:relative;z-index:2;color:#FFFFFF!important;font-family:GmarketSans,Pretendard,sans-serif;font-size:clamp(25px,4vw,42px);font-weight:700;letter-spacing:1.5px;margin:8px 0;}
    .bp-banner-label {position:relative;color:#DBEAFE!important;font-size:13px;font-weight:700;letter-spacing:2px;}
    .bp-banner-sub {position:relative;z-index:2;max-width:76%;color:#F1F5F9!important;font-size:16px;line-height:1.7;}
    .bp-planet {position:absolute;right:10%;top:37px;width:110px;height:110px;border-radius:50%;background:#7690AE;border:1px solid #A7BCD3;}
    .bp-orbit {position:absolute;right:calc(10% - 30px);top:72px;width:170px;height:39px;border:6px solid #CEDCE9;border-radius:50%;transform:rotate(-25deg);}
    .bp-card-title {text-align:center;color:#111827;font-family:GmarketSans,Pretendard,sans-serif;font-weight:700;font-size:20px;padding:8px 0;}
    .bp-card-desc {text-align:center;color:#334155;font-size:15px;min-height:48px;padding:3px 4px 10px;line-height:1.6;}
    .bp-card-label {color:#334155;font-size:12px;text-align:center;font-weight:700;letter-spacing:1px;padding-top:9px;}
    @media(max-width:600px){.bp-banner{padding:24px 18px;}.bp-planet,.bp-orbit{display:none;}.bp-banner-sub{font-size:15px;max-width:100%;}}
    </style>''', unsafe_allow_html=True)


def show_space_banner(subtitle='북플래닛, 나만의 독서 행성', description='오늘도 새로운 독서 여행을 시작하세요.'):
    # 배경은 무지로 유지하고 행성 하나로 우주 콘셉트를 표현한다.
    st.markdown(f'''<div class="bp-banner"><div class="bp-planet"></div><div class="bp-orbit"></div><div class="bp-banner-label">YOUR READING UNIVERSE</div><div class="bp-banner-title">BOOK PLANET</div><div class="bp-banner-sub">{subtitle}<br>{description}</div></div>''', unsafe_allow_html=True)


# 숏폼 악마 생성: 통로마다 초기 거리와 색상을 무작위로 정한다.
def new_enemy():
    return {"distance": random.randint(4, 6), "color": random.choice(("pink", "purple", "orange"))}

# 게임 초기 상태
def new_game():
    return {
        "status": "ready", "score": 0, "focus": MAX_FOCUS, "turn": 0,
        "enemies": [new_enemy() for _ in range(LANES)], "last_hit": None,
        "message": "게임 시작을 누르면 숏폼이 책을 향해 다가옵니다.",
    }

# 게임 시작
def start_game(game):
    game.clear()
    game.update(new_game())
    game["status"] = "playing"
    game["message"] = "가장 가까이 다가온 숏폼이 있는 통로부터 막아 보세요."

# 선택한 통로 공격: 공격한 통로는 새 적을 생성하고 나머지 통로만 이동한다.
def attack(game, lane):
    if game["status"] != "playing" or lane not in range(LANES):
        return
    game["turn"] += 1
    old_distance = game["enemies"][lane]["distance"]
    game["last_hit"] = (lane, old_distance)
    game["score"] += 1
    game["enemies"][lane] = new_enemy()
    reached = 0
    # 나머지 통로의 숏폼 악마 이동
    for index, enemy in enumerate(game["enemies"]):
        if index == lane:
            continue
        enemy["distance"] -= 1
        if enemy["distance"] <= 0:
            reached += 1
            game["focus"] = max(0, game["focus"] - 1)
            game["enemies"][index] = new_enemy()
    # 패배 조건을 우선 확인하고 승리 조건을 판정한다.
    if game["focus"] == 0:
        game["status"] = "lost"
        game["message"] = "숏폼이 독서 공간에 3번 도착했습니다. 다시 도전해 보세요!"
    elif game["score"] >= GOAL:
        game["status"] = "won"
        game["message"] = "승리! 책이 숏폼 12개를 막고 독서 공간을 지켰습니다!"
    elif reached:
        game["message"] = f"숏폼 {reached}개가 방어선을 넘었습니다. 집중력 {game['focus']}/{MAX_FOCUS}"
    else:
        game["message"] = f"{lane + 1}번 통로 방어 성공! 나머지 숏폼은 한 칸 가까워졌습니다."

# 한글 글꼴: 시스템에서 사용 가능한 글꼴을 순서대로 찾는다.
def font(size, bold=False):
    candidates = [
        ROOT / "fonts" / ("NanumGothicBold.ttf" if bold else "NanumGothic.ttf"),
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf" if bold else "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        "C:/Windows/Fonts/malgunbd.ttf" if bold else "C:/Windows/Fonts/malgun.ttf",
        "/System/Library/Fonts/AppleSDGothicNeo.ttc",
        ROOT / "fonts" / "NanumGothic.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()

# 둥근 사각형 그리기: 반복되는 그림 코드를 함수로 분리한다.
def pill(draw, coords, fill, outline=None, width=2, radius=20):
    draw.rounded_rectangle(coords, radius=radius, fill=fill, outline=outline, width=width)

# 캐릭터 이미지 불러오기: 원본 이미지가 없거나 손상되면 기본 그림을 사용한다.
def load_sprite(path, max_width, max_height):
    if not path.is_file():
        return None
    try:
        with Image.open(path) as original:
            sprite = original.convert("RGBA")
            sprite.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
            return sprite
    except (OSError, ValueError):
        return None

# 숏폼 악마 그리기
def draw_enemy(background, x, y, color):
    draw = ImageDraw.Draw(background)
    glow = {"pink": "#FF759A", "purple": "#B08AFF", "orange": "#FFBF7D"}[color]
    draw.ellipse((x - 52, y - 51, x + 52, y + 51), fill=glow)
    sprite = load_sprite(DEMON_PATH, 106, 102)
    if sprite is not None:
        background.alpha_composite(sprite, (x - sprite.width // 2, y - sprite.height // 2))
    else:
        draw.rounded_rectangle((x - 39, y - 43, x + 39, y + 43), radius=17, fill="#F6488C")
        draw.polygon(((x - 10, y - 17), (x - 10, y + 17), (x + 21, y)), fill="white")
    for index, length in enumerate((16, 23, 13)):
        line_y = y - 16 + index * 16
        draw.line((x + 58, line_y, x + 58 + length, line_y), fill="#ADC6EA", width=4)

# 책의 수호자 그리기
def draw_book_hero(background):
    draw = ImageDraw.Draw(background)
    center_x = 185
    draw.ellipse((100, 563, 272, 581), fill="#101827")
    sprite = load_sprite(HERO_PATH, 237, 292)
    if sprite is not None:
        left = center_x - sprite.width // 2
        top = 559 - sprite.height
        background.alpha_composite(sprite, (left, top))
    else:
        draw.rounded_rectangle((120, 337, 249, 559), radius=25, fill="white", outline="#1684CF", width=7)
        draw.ellipse((156, 423, 167, 434), fill="#243E65")
        draw.ellipse((201, 423, 212, 434), fill="#243E65")
    draw.rounded_rectangle((68, 585, 302, 635), radius=18, fill="#FFF1B3", outline="#F6C75A", width=3)
    draw.text((99, 592), "책의 수호자", font=font(29, True), fill="#17263D")

# 전체 게임 화면 구성
def draw_board(game):
    # 전체 앱의 공통 테마와 일치하도록 배경을 짙은 단색 남색으로 설정한다.
    image = Image.new("RGBA", (BOARD_W, BOARD_H), "#101827")
    draw = ImageDraw.Draw(image)
    pill(draw, (17, 17, 1383, 742), None, "#52677F", 3, 28)

    # 양쪽 책장
    for shelf_x in (35, 1295):
        pill(draw, (shelf_x, 194, shelf_x + 70, 670), "#1E2B3D", "#52677F", radius=12)
        for row in range(6):
            for column in range(4):
                x = shelf_x + 9 + column * 14
                book_y = 225 + row * 70
                color = ("#DDBF85", "#72A8BA", "#C594A9", "#91BD9E")[(column + row) % 4]
                draw.rectangle((x, book_y, x + 11, book_y + 38), fill=color)
            draw.line((shelf_x + 6, book_y + 43, shelf_x + 64, book_y + 43), fill="#B58B69", width=6)

    # 게임 제목 및 이동 방향
    draw.text((56, 42), "BOOK  VS  SHORTS", font=font(54, True), fill="#FFFFFF")
    draw.text((59, 115), "책의 반격! 다가오는 숏폼을 막아 독서 공간을 지켜요", font=font(28), fill="#E5EDF7")
    pill(draw, (905, 39, 1342, 115), "#F2F8FF", radius=24)
    draw.text((930, 56), "숏폼 이동 방향   ← ← ←", font=font(26, True), fill="#17263D")

    # 책의 수호자 영역
    pill(draw, (54, 209, 313, 669), "#1D3048", "#5C7898", radius=32)
    draw_book_hero(image)
    draw = ImageDraw.Draw(image)

    # 노란 방어선: 이 위치에 적이 도착하면 집중력이 감소한다.
    draw.line((DEFENSE_X, 224, DEFENSE_X, 670), fill="#FFCE55", width=12)
    for y in (228, 332, 436, 540, 640):
        draw.ellipse((DEFENSE_X - 15, y - 15, DEFENSE_X + 15, y + 15), fill="#FFF3A7")
    pill(draw, (53, 683, 519, 734), "#FFF0BE", "#EDCD64", radius=20)
    draw.text((78, 693), "여기 도착하면 집중력 -1", font=font(25, True), fill="#62362C")

    # 세 개의 공격 통로
    for lane, y in enumerate(LANE_Y):
        pill(draw, (411, y - 53, 1290, y + 53), "#243952", "#6586AA", 3, 28)
        draw.ellipse((426, y - 32, 490, y + 32), fill="#DCEEFF")
        draw.text((446, y - 25), str(lane + 1), font=font(36, True), fill="#17263D")
        # 이동 방향 화살표
        for x in range(562, 1220, 96):
            draw.line((x + 24, y, x - 15, y), fill="#91AAC6", width=5)
            draw.polygon(((x - 23, y), (x - 8, y - 10), (x - 8, y + 10)), fill="#91AAC6")
        enemy = game["enemies"][lane]
        enemy_x = 410 + enemy["distance"] * 135
        draw_enemy(image, enemy_x, y, enemy["color"])
        draw = ImageDraw.Draw(image)
        # 방어선에 가까운 숏폼 위험 표시
        if enemy["distance"] == 1:
            pill(draw, (enemy_x - 51, y - 57, enemy_x + 51, y + 53), None, "#FFBD68", 5, 19)
            draw.text((enemy_x - 43, y - 88), "위험!", font=font(23, True), fill="#FFDD98")

    # 최근 공격한 통로와 공격 효과 표시
    if game["last_hit"] is not None:
        lane, distance = game["last_hit"]
        hit_x = 410 + distance * 135
        y = LANE_Y[lane]
        draw.line((DEFENSE_X + 7, y, hit_x - 58, y), fill="#FFE06B", width=10)
        draw.polygon(((hit_x - 60, y), (hit_x - 81, y - 16), (hit_x - 81, y + 16)), fill="#FFF8C7")
        pill(draw, (hit_x - 33, y - 78, hit_x + 47, y - 44), "#FFF4B2", radius=12)
        draw.text((hit_x - 20, y - 74), "HIT!", font=font(23, True), fill="#8D382C")
    return image.convert("RGB")

# 사이드바 및 로그인 상태
def show_sidebar():
    with st.sidebar:
        st.title("🪐 북플래닛")
        links = [
            ("main.py", "📖 도서 활동"),
            ("pages/0_독서_성장_기록.py", "📊 독서 성장 기록"),
            ("pages/1_독서_집중실.py", "⏱️ 독서 집중실"),
            ("pages/2_숏폼_브레이커.py", "🎮 숏폼 브레이커"),
        ]
        for path, label in links:
            if (ROOT / path).is_file():
                st.page_link(path, label=label, use_container_width=True)
        st.divider()
        st.markdown("#### 👤 내 계정")
        if st.session_state.get("bm_user_id") is not None:
            username = st.session_state.get("bm_username") or "사용자"
            st.success(f"{username}님 로그인 중")
        else:
            st.info("도서 활동에서 로그인할 수 있습니다.")

# 메인 화면
def main():
    apply_space_theme()
    reset_legacy_session()
    show_sidebar()
    show_space_banner("숏폼 브레이커", "책의 수호자와 함께 독서 공간을 지켜 보세요.")
    # 페이지가 재실행되어도 세션에 게임 상태를 유지한다.
    if ("shortform_game" not in st.session_state
            or not isinstance(st.session_state.shortform_game, dict)
            or "focus" not in st.session_state.shortform_game):
        st.session_state.shortform_game = new_game()
    game = st.session_state.shortform_game
    st.title("🎮 숏폼 브레이커 | 책의 반격")
    st.caption("책은 왼쪽 독서 공간을 지키고, 숏폼은 오른쪽에서 왼쪽으로 다가옵니다.")
    # 게임 상태 표시
    score_col, focus_col, turn_col = st.columns(3)
    score_col.metric("🛡️ 막아낸 숏폼", f"{game['score']} / {GOAL}")
    focus_col.metric("❤️ 독서 집중력", f"{game['focus']} / {MAX_FOCUS}")
    turn_col.metric("🎮 진행 턴", str(game["turn"]))
    st.progress(min(game["score"] / GOAL, 1.0))
    st.image(draw_board(game), use_container_width=True)
    # 게임 시작 화면
    if game["status"] == "ready":
        st.info("📌 게임 방법: 오른쪽에서 출발하는 숏폼 악마가 매 턴 왼쪽으로 이동합니다. 1·2·3번 통로 중 하나를 공격하세요. 숏폼 12개를 막으면 승리, 왼쪽 노란 방어선에 숏폼이 3번 닿으면 패배합니다.")
        if st.button("▶ 게임 시작", type="primary", use_container_width=True):
            start_game(game)
            st.rerun()
    # 게임 진행 화면
    elif game["status"] == "playing":
        st.info(game["message"])
        st.markdown("**어느 통로에 책장 공격을 할까요?**")
        columns = st.columns(3)
        for lane, column in enumerate(columns):
            if column.button(f"📖 {lane + 1}번 통로 공격", key=f"bm_sf_hit_{lane}", use_container_width=True):
                attack(game, lane)
                st.rerun()
        st.caption("한 번 공격할 때 다른 두 통로의 숏폼만 한 칸씩 왼쪽으로 이동합니다. 실시간으로 자동 이동하지 않습니다.")
    # 승리 또는 패배 화면
    elif game["status"] == "won":
        st.success("🏆 " + game["message"])
    else:
        st.error("💔 " + game["message"])
    # 게임 다시 시작
    if game["status"] != "ready":
        if st.button("↻ 처음부터 다시 시작", use_container_width=True):
            start_game(game)
            st.rerun()

if __name__ == "__main__":
    main()
