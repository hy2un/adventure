"""북플래닛 | Book Planet — 도서 활동 및 Neon PostgreSQL 로그인."""
from __future__ import annotations
import hashlib, html, json, hmac, os, re, math, unicodedata, socket, ssl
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
from bookplanet_db import connect as db_connect, check_database, reset_legacy_session

st.set_page_config(page_title='북플래닛 | 도서 활동', page_icon='🪐', layout='wide', initial_sidebar_state='expanded')
ROOT = Path(__file__).resolve().parent
ZONES = ['한줄평', '독후감', '책갈피']
EMOJIS = ['💬', '📝', '🔖']
ACTIVITY_DESCRIPTIONS = ['별점과 짧은 감상을 남겨 보세요.', '책을 읽고 생각과 배움을 기록해 보세요.', '기억하고 싶은 문장으로 책갈피를 만들어 보세요.']
ACTIVITY_ENGLISH = ['BOOK REVIEW', 'READING JOURNAL', 'BOOKMARK STUDIO']
PALETTES = {
    '크림': ('#FFF4E4', '#91644C', '#49372C'),
    '민트': ('#E2F4EC', '#3D8577', '#29473E'),
    '라벤더': ('#F1E9FA', '#7862A6', '#4C3D62'),
    '밤하늘': ('#1C2B49', '#D9BB83', '#F6EDD6'),
    '벚꽃': ('#FFF0F4', '#C47791', '#724359'),
    '바다': ('#E7F4FA', '#3685A3', '#264D67'),
}

# 공통 우주 테마와 글꼴

def apply_space_theme():
    st.markdown('''<style>
    @import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard-dynamic-subset.css');
    @font-face {font-family:GmarketSans;src:url('https://cdn.jsdelivr.net/gh/projectnoonnu/noonfonts_2001@1.1/GmarketSansBold.woff') format('woff');font-weight:700;font-display:swap;}
    .stApp {color:#39334E;background-color:#F6F4FC;background-image:radial-gradient(ellipse at 10% 10%,#E7DFF7,transparent 35%),radial-gradient(ellipse at 90% 35%,#DFEDF9,transparent 35%),radial-gradient(ellipse at 30% 90%,#F2E4F3,transparent 35%),radial-gradient(circle,#CFC4E8 1px,transparent 1.5px);background-size:auto,auto,auto,32px 32px;}
    .stApp,p,label,input,textarea,button {font-family:Pretendard,'Malgun Gothic',sans-serif!important;}
    h1,h2,h3,h4 {font-family:GmarketSans,Pretendard,sans-serif!important;color:#40365E;letter-spacing:-.5px;}
    [data-testid="stHeader"] {background:rgba(246,244,252,.9);}
    [data-testid="stMainBlockContainer"] {max-width:1350px;padding-top:2rem;padding-bottom:3rem;}
    [data-testid="stSidebar"] {background:linear-gradient(155deg,#25223F,#40365F,#594B78);border-right:1px solid #655983;}
    [data-testid="stSidebar"] :is(h1,h2,h3,h4,label,a,p) {color:#F4EFFF!important;}
    [data-testid="stSidebar"] input {background:#FAF8FF!important;color:#39334E!important;}
    [data-testid="stSidebar"] [data-baseweb="input"] {background:#FAF8FF!important;}
    [data-testid="stSidebar"] [role="tab"] {color:#F4EFFF!important;background:transparent;}
    [data-testid="stSidebar"] a:hover {background:#FFFFFF20;border-radius:12px;}
    [data-testid="stSidebar"] [data-testid="stAlert"] {background:#F4EEFF;}
    [data-testid="stSidebar"] [data-testid="stAlert"] :is(p,li) {color:#39334E!important;}
    [data-testid="stSidebar"] button p {color:inherit!important;}
    [data-testid="stSidebar"] button:not([role="tab"]) {color:#45375E;}
    .stButton button,.stDownloadButton button,.stFormSubmitButton button {border-radius:13px!important;font-weight:600;min-height:43px;transition:all .2s ease;}
    button[kind="primary"],button[kind="primaryFormSubmit"],button[data-testid="stBaseButton-primary"],button[data-testid="stBaseButton-primaryFormSubmit"] {background:linear-gradient(120deg,#8872C4,#7056AB)!important;color:white!important;border:none!important;box-shadow:0 3px 10px #BFB0E480;}
    button[kind="primary"]:hover,button[kind="primaryFormSubmit"]:hover {background:#67509E!important;}
    .stButton button:disabled {background:#E5DDF4!important;color:#675487!important;border:1px solid #C9B9E3!important;opacity:1;}
    [data-testid="stVerticalBlockBorderWrapper"] {border-radius:21px!important;border-color:#DED6EC!important;background:#FFFFFFB0;}
    [data-testid="stExpander"],[data-testid="stForm"] {background:#FFFFFFCC;border-radius:16px;}
    [data-testid="stSidebar"] [data-testid="stForm"] {background:#FFFFFF10;}
    [data-testid="stImage"] img {border-radius:15px;}
    .bp-banner {position:relative;overflow:hidden;border-radius:26px;padding:36px 30px;margin-bottom:22px;min-height:185px;background:radial-gradient(circle at 72% 28%,#8772B6,transparent 48%),linear-gradient(120deg,#292540,#514373,#74619F);box-shadow:0 8px 24px #6B599C35;}
    .bp-banner:before {content:"";position:absolute;inset:0;background-image:radial-gradient(circle,#fff 1px,transparent 1.6px),radial-gradient(circle,#e7d9ff 1.3px,transparent 2px);background-size:43px 43px,79px 79px;background-position:5px 12px,25px 30px;opacity:.55;}
    .bp-banner-title {position:relative;z-index:2;color:#fff;font-family:GmarketSans,Pretendard,sans-serif;font-size:clamp(24px,4vw,42px);font-weight:700;letter-spacing:2px;margin:8px 0;}
    .bp-banner-label {position:relative;color:#CFC2F2;font-size:12px;font-weight:700;letter-spacing:3px;}
    .bp-banner-sub {position:relative;z-index:2;max-width:70%;color:#EFE7FF;font-size:16px;line-height:1.7;}
    .bp-planet {position:absolute;right:9%;top:28px;width:125px;height:125px;border-radius:50%;background:radial-gradient(circle at 30% 25%,#F3E7FF,#B39DDE 48%,#7E64B4);box-shadow:inset -13px -7px 20px #5F499C55,0 0 45px #E1CAFF40;}
    .bp-orbit {position:absolute;right:calc(9% - 35px);top:69px;width:195px;height:44px;border:7px solid #E7D7FF;border-radius:50%;transform:rotate(-25deg);}
    .bp-card-title {text-align:center;color:#40365E;font-family:GmarketSans,Pretendard,sans-serif;font-weight:700;font-size:20px;padding:8px 0;}
    .bp-card-desc {text-align:center;color:#665D7A;font-size:14px;min-height:48px;padding:3px 4px 10px;line-height:1.6;}
    .bp-card-label {color:#7965A3;font-size:11px;text-align:center;font-weight:700;letter-spacing:2px;padding-top:9px;}
    @media(max-width:600px){.bp-banner{padding:25px 18px;}.bp-planet{width:76px;height:76px;right:7%;top:30px;opacity:.45;}.bp-orbit{width:110px;height:30px;right:1%;top:50px;border-width:5px;opacity:.45;}.bp-banner-sub{font-size:13px;max-width:90%;}}
    </style>''', unsafe_allow_html=True)


def show_space_banner():
    st.markdown('''<div class="bp-banner"><div class="bp-planet"></div><div class="bp-orbit"></div><div class="bp-banner-label">YOUR READING UNIVERSE</div><div class="bp-banner-title">BOOK PLANET</div><div class="bp-banner-sub">북플래닛, 나만의 독서 행성<br>오늘도 새로운 독서 여행을 시작하세요.</div></div>''', unsafe_allow_html=True)


# 사용자 세션 및 계정

def init_state():
    defaults = dict(bm_pos=0,bm_zone=None,bm_user_id=None,bm_username=None,bm_books={},bm_selected=None,bm_library_books={},bm_reviews={},bm_reports={},bm_bookmarks={},bm_png=None,bm_png_key=None,bm_search_results=None,bm_last_query='',bm_popular_results=None,bm_popular_dates=None,bm_catalog_error=None,bm_search_mode='제목',rg_events=[],rg_progress={},rg_goals={})
    for key,value in defaults.items():
        st.session_state.setdefault(key,value)


def record_id(title, author):
    return title.strip().casefold()+'|'+author.strip().casefold()


def reset_session():
    st.session_state.clear()
    st.session_state['bm_neon_session_v1']=True


def password_hash(password,salt):
    return hashlib.pbkdf2_hmac('sha256',password.encode('utf-8'),salt,200_000)


def register_user(username,password):
    if not re.fullmatch(r'[A-Za-z0-9_]{3,20}',username):
        return '아이디는 3~20자여야 합니다. 영문 대소문자, 숫자, 밑줄(_)만 사용할 수 있으며 문자를 반드시 혼합할 필요는 없습니다.'
    if len(password)<8:
        return '비밀번호는 8자 이상 입력해 주세요.'
    if len(password)>128:
        return '비밀번호는 128자 이하로 입력해 주세요.'
    salt=os.urandom(16)
    try:
        with db_connect() as db:
            db.execute('INSERT INTO users (username,salt,pw_hash) VALUES(?,?,?)',(username,salt,password_hash(password,salt)))
        return None
    except psycopg.errors.UniqueViolation:
        return '이미 사용 중인 아이디입니다.'
    except (OSError,psycopg.Error):
        return '계정 저장소에 연결하지 못했습니다.'


def authenticate(username,password):
    try:
        with db_connect() as db:
            row=db.execute('SELECT id,salt,pw_hash FROM users WHERE username=?',(username,)).fetchone()
        if row and hmac.compare_digest(password_hash(password,bytes(row[1])),bytes(row[2])):
            return row[0]
    except (OSError,psycopg.Error):
        return None
    return None


def load_records(user_id):
    try:
        with db_connect() as db:
            book_rows=db.execute('SELECT book_key,title,author FROM books WHERE user_id=?',(user_id,)).fetchall()
            review_rows=db.execute('SELECT book_key,rating,content FROM reviews WHERE user_id=?',(user_id,)).fetchall()
            report_rows=db.execute('SELECT book_key,reason,scene,thought FROM reports WHERE user_id=?',(user_id,)).fetchall()
            bookmark_rows=db.execute('SELECT book_key,quote,palette,design_json FROM bookmarks WHERE user_id=?',(user_id,)).fetchall()
            library_rows=db.execute('SELECT book_key,title,author,publisher,image_url FROM library_books WHERE user_id=?',(user_id,)).fetchall()
    except (OSError,psycopg.Error):
        return False
    st.session_state.bm_books={k:dict(title=t,author=a) for k,t,a in book_rows}
    st.session_state.bm_reviews={k:dict(rating=r,text=c) for k,r,c in review_rows}
    st.session_state.bm_reports={k:dict(reason=r,scene=s,thought=t) for k,r,s,t in report_rows}
    st.session_state.bm_bookmarks={}
    for key,quote,palette,design_json in bookmark_rows:
        try:
            options=json.loads(design_json or '{}')
            if not isinstance(options,dict):
                options={}
        except (ValueError,TypeError):
            options={}
        st.session_state.bm_bookmarks[key]=dict(quote=quote,palette=palette,layout=options.get('layout','클래식 세로'),motif=options.get('motif','별'),signature=options.get('signature',''))
    st.session_state.bm_library_books={k:dict(title=t,author=a,publisher=p,image_url=u) for k,t,a,p,u in library_rows}
    # 로그인 후 기존 활동 도서를 자동 선택하지 않는다.
    st.session_state.bm_selected=None
    st.session_state.bm_png=None
    st.session_state.bm_png_key=None
    return True


TABLES={'bookmoa_books':('books',('title','author')),'bookmoa_reviews':('reviews',('rating','content')),'bookmoa_reports':('reports',('reason','scene','thought')),'bookmoa_bookmarks':('bookmarks',('quote','palette'))}


def make_event(key,kind):
    now=datetime.now(ZoneInfo('Asia/Seoul'))
    return dict(book_key=key,kind=kind,event_date=now.date().isoformat(),created_at=now.isoformat(timespec='seconds'))


def insert_event(db,uid,event):
    db.execute('INSERT INTO reading_events (user_id,book_key,kind,event_date,created_at) VALUES(?,?,?,?,?)',(uid,event['book_key'],event['kind'],event['event_date'],event['created_at']))


def save_record(table,data,key):
    if table not in TABLES:
        return False
    uid=st.session_state.bm_user_id
    event_type={'bookmoa_reviews':'한줄평','bookmoa_reports':'독후감'}.get(table)
    event=make_event(key,event_type)
    if table=='bookmoa_reports' and key in st.session_state.bm_reports:
        st.warning('이미 저장된 독후감은 열람만 가능합니다.')
        return False
    if uid is None:
        if event_type:
            st.session_state.rg_events.append(event)
        return True
    sql_table,fields=TABLES[table]
    columns=','.join(('user_id','book_key',*fields))
    placeholders=','.join('?' for _ in range(len(fields)+2))
    values=(uid,key,*(data[field] for field in fields))
    try:
        with db_connect() as db:
            # 독후감은 최초 저장 이후 덮어쓰지 않는다.
            if table=='bookmoa_reports':
                cursor=db.execute(f'INSERT INTO {sql_table} ({columns}) VALUES ({placeholders}) ON CONFLICT (user_id,book_key) DO NOTHING',values)
                if cursor.rowcount==0:
                    row=db.execute('SELECT reason,scene,thought FROM reports WHERE user_id=? AND book_key=?',(uid,key)).fetchone()
                    if row:
                        st.session_state.bm_reports[key]=dict(reason=row[0],scene=row[1],thought=row[2])
                    st.warning('이미 저장된 독후감은 열람만 가능합니다.')
                    return False
            else:
                db.execute(f'INSERT OR REPLACE INTO {sql_table} ({columns}) VALUES ({placeholders})',values)
            if event_type:
                insert_event(db,uid,event)
        return True
    except (OSError,psycopg.Error):
        st.error('기록을 저장하지 못했습니다.')
        return False


def delete_record(table,key):
    if table!='bookmoa_reviews':
        return False
    uid=st.session_state.bm_user_id
    if uid is None:
        return True
    try:
        with db_connect() as db:
            db.execute('DELETE FROM reviews WHERE user_id=? AND book_key=?',(uid,key))
        return True
    except (OSError,psycopg.Error):
        st.error('한줄평을 삭제하지 못했습니다.')
        return False


def choose_activity_book(book):
    title=str(book.get('title','')).strip()
    author=str(book.get('author','')).strip()
    if not title:
        st.warning('책 제목을 확인해 주세요.')
        return
    key=record_id(title,author)
    data=dict(title=title,author=author)
    if save_record('bookmoa_books',data,key):
        st.session_state.bm_books[key]=data
        st.session_state.bm_selected=key
        st.session_state.bm_png=None
        st.session_state.bm_png_key=None
        st.rerun()


def save_bookmark_design(key,quote,palette,layout,motif,signature):
    uid=st.session_state.bm_user_id
    options=json.dumps(dict(layout=layout,motif=motif,signature=signature),ensure_ascii=False)
    event=make_event(key,'책갈피')
    if uid is not None:
        try:
            with db_connect() as db:
                db.execute('INSERT OR REPLACE INTO bookmarks (user_id,book_key,quote,palette,design_json) VALUES(?,?,?,?,?)',(uid,key,quote,palette,options))
                insert_event(db,uid,event)
        except (OSError,psycopg.Error):
            st.error('책갈피를 저장하지 못했습니다.')
            return False
    else:
        st.session_state.rg_events.append(event)
    st.session_state.bm_bookmarks[key]=dict(quote=quote,palette=palette,layout=layout,motif=motif,signature=signature)
    return True


# 활동별 일러스트와 우주인
def star(d, x, y, r, fill):
    pts = []
    for n in range(10):
        a = math.radians(n * 36 - 90)
        rr = r if n % 2 == 0 else r * .44
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    d.polygon(pts, fill=fill)

@st.cache_data(show_spinner=False)
def astronaut_image():
    im = Image.new('RGBA', (180, 210))
    d = ImageDraw.Draw(im)
    ink = '#8078A5'; white = '#FFFCF7'; purple = '#ADA2DE'
    d.ellipse((36,184,146,199), fill='#DCD3EF')
    d.rounded_rectangle((44,98,136,169), 20, fill=purple, outline=ink, width=3)
    for x in (39,107):
        d.rounded_rectangle((x,113,x+33,163), 14, fill=white, outline=ink, width=3)
    for x in (57,94):
        d.rounded_rectangle((x,151,x+29,190), 11, fill=white, outline=ink, width=3)
        d.rounded_rectangle((x-4,179,x+33,192), 7, fill=purple, outline=ink, width=2)
    d.rounded_rectangle((54,98,126,174), 19, fill=white, outline=ink, width=3)
    for x in (19,136):
        d.rounded_rectangle((x,45,x+25,88), 12, fill=purple, outline=ink, width=3)
    d.ellipse((25,8,155,135), fill=white, outline=ink, width=3)
    d.ellipse((37,20,143,123), fill='#D9EDF9', outline='#9FBBD3', width=2)
    d.ellipse((49,30,131,114), fill='#63536D')
    d.ellipse((56,48,124,113), fill='#FFE5D3')
    d.polygon([(53,64),(57,46),(74,37),(101,37),(123,49),(129,65),(110,54),(98,67),(85,53),(73,64),(64,54)],fill='#63536D')
    for x in (73,103):
        d.ellipse((x,73,x+8,83),fill='#514458')
        d.ellipse((x+2,74,x+4,76),fill='white')
    for x in (63,109):
        d.ellipse((x,87,x+11,93),fill='#F4B7BC')
    d.arc((85,84,96,96),0,180,fill='#87586B',width=2)
    d.arc((42,24,137,119),200,270,fill='white',width=5)
    d.rounded_rectangle((65,123,115,134),5,fill=purple,outline=ink,width=2)
    d.rounded_rectangle((50,142,130,174),6,fill='#8878C6',outline=ink,width=2)
    d.rounded_rectangle((54,137,126,168),4,fill='#FFF8EC',outline='#A79AC6',width=2)
    d.line((90,138,90,167),fill='#B6A8D5',width=2)
    for y in (146,153,160):
        d.line((60,y,83,y),fill='#C9BDE0',width=2)
        d.line((97,y,120,y),fill='#C9BDE0',width=2)
    for x in (41,123):
        d.ellipse((x,151,x+15,166),fill=white,outline=ink,width=2)
    star(d,140,16,12,'#F4CE76')
    return im

@st.cache_data(show_spinner=False)
def activity_image(index, character_here, zone_selected):
    w,h=480,320
    colors=[('#FFF4E9','#F5DFD0','#BD8B75','#A57368'),('#EEF9F5','#D6ECE5','#78B6A2','#498A7C'),('#F6F0FD','#E3D8F8','#A78BD5','#8265B6')]
    bg, soft, mid, dark=colors[index]
    im=Image.new('RGBA',(w,h),bg); d=ImageDraw.Draw(im)
    d.ellipse((88,25,350,287),fill=soft)
    d.arc((39,79,408,251),0,360,fill=mid,width=2)
    d.ellipse((354,83,372,101),fill=mid)
    for x,y,r in [(42,46,8),(397,44,10),(65,259,5),(422,150,5),(314,33,4),(37,153,4)]:
        star(d,x,y,r,mid)
    d.ellipse((102,253,326,272),fill=soft)
    if index==0:
        d.rounded_rectangle((104,65,321,247),24,fill=mid)
        d.rounded_rectangle((96,56,313,238),24,fill='#FFFCF8',outline=dark,width=2)
        for n in range(5):
            star(d,125+n*39,94,15,'#E9B64E' if n<4 else '#E6D8D5')
        d.rounded_rectangle((118,123,289,195),18,fill=soft)
        d.polygon([(137,186),(137,214),(165,191)],fill=soft)
        for y,end in [(140,270),(157,254),(174,235)]:
            d.rounded_rectangle((135,y,end,y+5),2,fill=dark)
    elif index==1:
        d.rounded_rectangle((123,46,295,249),18,fill=mid)
        d.rounded_rectangle((114,39,286,241),18,fill='#FFFFFA',outline=dark,width=2)
        d.rounded_rectangle((114,39,140,241),12,fill=soft)
        for y in (65,99,133,167,201):
            d.rounded_rectangle((104,y-3,138,y+3),3,fill=mid)
        d.rounded_rectangle((154,66,252,75),4,fill=dark)
        for y,end in [(98,264),(117,258),(136,264),(161,257),(180,264),(199,247)]:
            d.rounded_rectangle((154,y,end,y+4),2,fill=mid)
        pencil=Image.new('RGBA',(30,168)); p=ImageDraw.Draw(pencil)
        p.rounded_rectangle((3,0,27,139),6,fill='#E7B65E',outline='#BC914D',width=2)
        p.rounded_rectangle((3,0,27,20),6,fill='#E6A1A9')
        p.rectangle((3,19,27,26),fill='#D3D7D8')
        p.line((10,31,10,134),fill='#FBE0A1',width=3)
        p.polygon([(3,139),(27,139),(15,166)],fill='#E8CAA3')
        p.polygon([(10,155),(20,155),(15,166)],fill='#5C6070')
        im.alpha_composite(pencil.rotate(-32,expand=True,resample=Image.Resampling.BICUBIC),(238,78))
    else:
        d.rounded_rectangle((76,84,332,243),17,fill=dark)
        d.rounded_rectangle((82,75,326,232),15,fill='#FFFCFF')
        d.line((204,78,204,230),fill=mid,width=3)
        for y in (102,121,140,159,178,197):
            d.rounded_rectangle((96,y,190,y+4),2,fill=soft)
            d.rounded_rectangle((219,y,312,y+4),2,fill=soft)
        d.polygon([(238,48),(291,48),(291,224),(265,207),(238,224)],fill=mid,outline=dark,width=2)
        star(d,265,83,16,'#F9E1A0')
        for y in (118,132,146):
            d.rounded_rectangle((248,y,282,y+4),2,fill='#F5EFFF')
    if character_here:
        mascot=astronaut_image().copy(); mascot.thumbnail((126,147),Image.Resampling.LANCZOS)
        im.alpha_composite(mascot,(344,160))
    if zone_selected:
        d.rounded_rectangle((4,4,w-5,h-5),23,outline='#8C72C8',width=5)
        d.ellipse((430,15,465,50),fill='#8C72C8')
        d.line((438,32,446,39,458,25),fill='white',width=4,joint='curve')
    return im.convert('RGB')

# 책갈피 제작

def ko_font(size):
    candidates=[ROOT/'fonts'/'NanumGothic.ttf','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc','/usr/share/fonts/truetype/nanum/NanumGothic.ttf','C:/Windows/Fonts/malgun.ttf','/System/Library/Fonts/AppleSDGothicNeo.ttc']
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(str(path),size)
    raise RuntimeError('책갈피에 사용할 한글 글꼴이 없습니다.')


def word_lines(draw,text,font,max_width):
    result=[]
    current=''
    for char in text:
        if char=='\n':
            result.append(current)
            current=''
            continue
        if draw.textbbox((0,0),current+char,font=font)[2]<=max_width:
            current+=char
        else:
            result.append(current)
            current=char
    if current:
        result.append(current)
    return result


def draw_motif(draw,motif,cx,cy,color,scale=1.0):
    r=int(27*scale)
    if motif=='별':
        star(draw,cx,cy,r,color)
    elif motif=='달':
        draw.ellipse((cx-r,cy-r,cx+r,cy+r),fill=color)
        draw.arc((cx-r*.15,cy-r,cx+r*1.3,cy+r),75,285,fill=color,width=4)
    elif motif=='꽃':
        for dx,dy in ((-r//2,0),(r//2,0),(0,-r//2),(0,r//2)):
            draw.ellipse((cx+dx-r//2,cy+dy-r//2,cx+dx+r//2,cy+dy+r//2),fill=color)
        draw.ellipse((cx-r//3,cy-r//3,cx+r//3,cy+r//3),fill='#FFF7EB')
    else:
        draw.rounded_rectangle((cx-r,cy-r//2,cx,cy+r//2),5,outline=color,width=4)
        draw.rounded_rectangle((cx,cy-r//2,cx+r,cy+r//2),5,outline=color,width=4)
        draw.line((cx,cy-r//2,cx,cy+r//2),fill=color,width=3)


def make_bookmark(title,author,quote,palette,layout='클래식 세로',motif='별',signature=''):
    if layout=='가로 문장 카드':
        w,h=1000,600
    elif layout=='미니 책갈피':
        w,h=520,850
    else:
        w,h=640,1060
    bg,accent,ink=PALETTES[palette]
    image=Image.new('RGB',(w,h),bg)
    d=ImageDraw.Draw(image)
    pad=int(w*.06)
    d.rounded_rectangle((pad,pad,w-pad,h-pad),24,outline=accent,width=5)
    d.rounded_rectangle((pad+12,pad+12,w-pad-12,h-pad-12),20,outline=accent,width=1)
    cx=w//2
    draw_motif(d,motif,cx,int(h*.16),accent,1.2)
    label_font=ko_font(21 if w<700 else 24)
    title_font=ko_font(29 if w<700 else 34)
    d.text((cx,int(h*.25)),'책 속의 한 문장',font=label_font,fill=accent,anchor='mm')
    for i,line in enumerate(word_lines(d,title,title_font,w-2*pad-60)[:2]):
        d.text((cx,int(h*.32)+i*35),line,font=title_font,fill=ink,anchor='mm')
    horizontal=layout=='가로 문장 카드'
    if author:
        d.text((cx,int(h*(.43 if horizontal else .41))),author[:36],font=label_font,fill=accent,anchor='mm')
    area_top=int(h*(.44 if horizontal else .48))
    area_bottom=int(h*(.73 if horizontal else .79))
    for fontsize in (42,38,34,30,27,24,21,18):
        f=ko_font(fontsize)
        lines=word_lines(d,quote.strip(),f,w-2*pad-80)
        line_h=int(fontsize*1.5)
        if len(lines)*line_h<=area_bottom-area_top:
            break
    else:
        raise ValueError('문장이 너무 길어요. 조금 줄여주세요.')
    if not lines:
        raise ValueError('책갈피에 넣을 문장을 입력해 주세요.')
    first_y=(area_top+area_bottom-len(lines)*line_h)//2+line_h//2
    for i,line in enumerate(lines):
        d.text((cx,first_y+i*line_h),line,font=f,fill=ink,anchor='mm')
    divider_y=int(h*(.78 if horizontal else .85))
    d.line((int(w*.24),divider_y,int(w*.76),divider_y),fill=accent,width=3)
    d.text((cx,int(h*(.835 if horizontal else .91))),signature.strip()[:30] or '북플래닛',font=label_font,fill=accent,anchor='mm')
    output=BytesIO()
    image.save(output,'PNG')
    return output.getvalue()


# 정보나루 API
API_BASES=(('기본 주소','https://data4library.kr/api'),('www 주소','https://www.data4library.kr/api'))

class BookApiError(Exception):
    pass


def api_key_from_secrets():
    try:
        return str(st.secrets.get('DATA4LIBRARY_API_KEY','')).strip()
    except (FileNotFoundError,KeyError,OSError):
        return ''


def clean_api_text(value,limit=160):
    if value is None:
        return ''
    return re.sub(r'\s+',' ',re.sub(r'<[^>]*>','',html.unescape(str(value)))).strip()[:limit]


def api_book_from_doc(raw):
    if not isinstance(raw,dict):
        return None
    doc=raw.get('doc',raw)
    if not isinstance(doc,dict):
        return None
    title=clean_api_text(doc.get('bookname') or doc.get('title'),110)
    if not title:
        return None
    image_url=str(doc.get('bookImageURL') or '').strip()
    if not image_url.startswith(('https://','http://')):
        image_url=''
    return dict(title=title,author=clean_api_text(doc.get('authors') or doc.get('author'),100),publisher=clean_api_text(doc.get('publisher'),70),isbn=clean_api_text(doc.get('isbn13') or doc.get('isbn'),25),image_url=image_url,ranking=clean_api_text(doc.get('ranking'),10),loan_count=clean_api_text(doc.get('loan_count'),20))


def network_reason(exc):
    reason=exc.reason if isinstance(exc,URLError) else exc
    if isinstance(reason,(ssl.SSLError,ssl.CertificateError)):
        return 'SSL/TLS 인증서 오류'
    if isinstance(reason,socket.gaierror):
        return 'DNS 주소 확인 실패'
    if isinstance(reason,(TimeoutError,socket.timeout)):
        return '응답 시간 초과'
    return '네트워크 연결 오류'


class HTTPSOnlyRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not newurl.lower().startswith('https://'):
            raise URLError('insecure redirect blocked')
        return super().redirect_request(req,fp,code,msg,headers,newurl)


API_OPENER=build_opener(HTTPSOnlyRedirect)

@st.cache_data(ttl=3600,show_spinner=False)
def request_book_api(endpoint,parameters,api_key):
    query=dict(parameters)
    query.update(authKey=api_key,format='json')
    issues=[]
    for host_label,base in API_BASES:
        url=base+'/'+endpoint+'?'+urlencode(query)
        request=Request(url,headers={'Accept':'application/json, */*;q=0.7','User-Agent':'Mozilla/5.0 (BookPlanet/1.0)'})
        try:
            with API_OPENER.open(request,timeout=8) as response:
                payload=response.read(1_500_001)
        except HTTPError as exc:
            issues.append(f'{host_label}: HTTP {exc.code}')
            continue
        except (URLError,TimeoutError,OSError) as exc:
            issues.append(f'{host_label}: {network_reason(exc)}')
            continue
        if len(payload)>1_500_000:
            issues.append(f'{host_label}: 응답 크기 초과')
            continue
        try:
            parsed=json.loads(payload.decode('utf-8-sig'))
        except (ValueError,UnicodeDecodeError):
            issues.append(f'{host_label}: JSON 응답 오류')
            continue
        body=parsed.get('response') if isinstance(parsed,dict) else None
        if not isinstance(body,dict):
            issues.append(f'{host_label}: 응답 구조 오류')
            continue
        if any(body.get(k) for k in ('error','errorMsg','errorMessage')):
            issues.append(f'{host_label}: API 인증 또는 요청 조건 오류')
            continue
        docs=body.get('docs',[])
        if isinstance(docs,dict):
            docs=[docs]
        if not isinstance(docs,list):
            docs=[]
        books=[]
        for entry in docs:
            book=api_book_from_doc(entry)
            if book:
                books.append(book)
        return books
    raise BookApiError('도서관 정보나루 API 요청이 실패했습니다. '+' / '.join(issues)+' · Secrets 인증키를 확인해 주세요.')


def normalized_title(text):
    return ''.join(c for c in unicodedata.normalize('NFKC',str(text)).casefold() if c.isalnum())


def find_books(keyword,api_key,mode='제목'):
    if mode=='주제·키워드':
        return request_book_api('srchBooks',dict(keyword=keyword,pageNo=1,pageSize=9),api_key)
    term=normalized_title(keyword)
    if not term:
        return []
    matches=[]
    seen=set()
    for page in (1,2,3):
        chunk=request_book_api('srchBooks',dict(keyword=keyword,pageNo=page,pageSize=30),api_key)
        for book in chunk:
            title=normalized_title(book['title'])
            marker=(title,normalized_title(book.get('author','')),book.get('isbn',''))
            if term in title and marker not in seen:
                seen.add(marker)
                matches.append(book)
        if len(matches)>=9 or len(chunk)<30:
            break
    def priority(book):
        title=normalized_title(book['title'])
        return (0 if title==term else 1 if title.startswith(term) else 2,title)
    return sorted(matches,key=priority)[:9]


def find_popular_books(api_key):
    end=date.today()-timedelta(days=7)
    start=end-timedelta(days=89)
    books=request_book_api('loanItemSrch',dict(startDt=start.isoformat(),endDt=end.isoformat(),pageNo=1,pageSize=5),api_key)
    return books,(start.isoformat(),end.isoformat())


def display_catalog_books(books,prefix,columns=3):
    if not books:
        st.info('검색 결과가 없습니다. 다른 키워드를 입력하세요.')
        return
    for i in range(0,len(books),columns):
        group=st.columns(columns,gap='small')
        for j,book in enumerate(books[i:i+columns]):
            index=i+j
            key=record_id(book['title'],book.get('author',''))
            selected=st.session_state.bm_selected==key
            with group[j]:
                with st.container(border=True):
                    image_url=book.get('image_url','')
                    if image_url:
                        try:
                            st.image(image_url,width=100)
                        except Exception:
                            st.caption('📖 표지 없음')
                    else:
                        st.caption('📖 표지 없음')
                    st.markdown('**'+book['title']+'**')
                    details=' · '.join(v for v in (book.get('author',''),book.get('publisher','')) if v)
                    if details:
                        st.caption(details)
                    if prefix=='popular':
                        rank=book.get('ranking') or index+1
                        st.caption(f'대출 순위 {rank}위')
                    if st.button('✅ 활동 도서 선택됨' if selected else '📖 이 책으로 활동',key=f'choose_{prefix}_{index}',disabled=selected,use_container_width=True,type='secondary' if selected else 'primary'):
                        choose_activity_book(book)


def show_book_catalog():
    st.markdown('#### 🔎 책 검색과 인기 도서 추천')
    st.caption('도서관 정보나루의 실제 도서·대출 정보를 활용합니다.')
    api_key=api_key_from_secrets()
    if not api_key:
        st.info('Streamlit Secrets에 DATA4LIBRARY_API_KEY를 등록하면 도서 검색을 이용할 수 있습니다.')
        return
    tab_search,tab_popular=st.tabs(['🔎 책 검색','🏆 인기 대출도서 5권'])
    with tab_search:
        with st.form('bm_book_search_form'):
            mode=st.radio('검색 방식',('제목','주제·키워드'),horizontal=True,index=0 if st.session_state.bm_search_mode=='제목' else 1)
            keyword=st.text_input('책 제목 또는 키워드',placeholder='예: 변신, 어린 왕자',max_chars=70)
            submitted=st.form_submit_button('도서 검색',type='primary')
        if submitted:
            if not keyword.strip():
                st.warning('검색어를 입력해 주세요.')
            else:
                try:
                    st.session_state.bm_search_results=find_books(keyword.strip(),api_key,mode)
                    st.session_state.bm_last_query=keyword
                    st.session_state.bm_search_mode=mode
                    st.session_state.bm_catalog_error=None
                except BookApiError as exc:
                    st.session_state.bm_catalog_error=str(exc)
                    st.session_state.bm_search_results=None
        if st.session_state.bm_catalog_error:
            st.warning(st.session_state.bm_catalog_error)
        if st.session_state.bm_search_results is not None:
            st.caption(f"'{st.session_state.bm_last_query}' · {st.session_state.bm_search_mode} 검색 결과")
            display_catalog_books(st.session_state.bm_search_results,'search')
    with tab_popular:
        st.caption('전국 공공도서관 대출 통계를 바탕으로 선정한 도서입니다.')
        if st.button('🏆 인기 도서 5권 불러오기',use_container_width=True):
            try:
                results,dates=find_popular_books(api_key)
                st.session_state.bm_popular_results=results
                st.session_state.bm_popular_dates=dates
                st.session_state.bm_popular_error=None
            except BookApiError as exc:
                st.session_state.bm_popular_results=None
                st.session_state.bm_popular_error=str(exc)
        if st.session_state.get('bm_popular_error'):
            st.warning(st.session_state.bm_popular_error)
        if st.session_state.bm_popular_results is not None:
            dates=st.session_state.bm_popular_dates
            if dates:
                st.caption(f'집계 요청 기간: {dates[0]} ~ {dates[1]}')
            display_catalog_books(st.session_state.bm_popular_results,'popular',columns=3)


# 화면 시작
apply_space_theme()
reset_legacy_session()
init_state()
db_ready=check_database()

with st.sidebar:
    st.title('🪐 북플래닛')
    st.caption('YOUR READING UNIVERSE')
    links=[('main.py','📖 도서 활동'),('pages/0_독서_성장_기록.py','📊 독서 성장 기록'),('pages/1_독서_집중실.py','⏱️ 독서 집중실'),('pages/2_숏폼_브레이커.py','🎮 숏폼 브레이커')]
    for path,label in links:
        if (ROOT/path).is_file():
            st.page_link(path,label=label,use_container_width=True)
    st.divider()
    st.markdown('#### 👤 내 계정')
    if st.session_state.bm_user_id is not None:
        st.success(f'{st.session_state.bm_username}님 로그인 중')
        if st.button('로그아웃',use_container_width=True):
            reset_session()
            st.rerun()
    elif not db_ready:
        st.warning('로그인 저장소에 연결하지 못했습니다. 현재는 체험만 가능합니다.')
    else:
        login_tab,signup_tab=st.tabs(['로그인','회원가입'])
        with login_tab:
            with st.form('login_form',clear_on_submit=True):
                username=st.text_input('아이디',key='login_username')
                password=st.text_input('비밀번호',type='password',key='login_password')
                submitted=st.form_submit_button('로그인')
            if submitted:
                uid=authenticate(username.strip(),password)
                if uid is None:
                    st.error('아이디 또는 비밀번호를 확인해 주세요.')
                else:
                    reset_session()
                    init_state()
                    if load_records(uid):
                        st.session_state.bm_user_id=uid
                        st.session_state.bm_username=username.strip()
                        st.rerun()
                    else:
                        st.error('계정 기록을 불러올 수 없습니다.')
        with signup_tab:
            st.info('**회원가입 안내**\n\n- 아이디 길이: 3~20자\n- 사용 가능 문자: 영문 대소문자, 숫자, 밑줄(_)\n- 영문, 숫자, 밑줄을 반드시 혼합할 필요는 없습니다.\n- 비밀번호: 8~128자\n- 비밀번호 확인: 동일하게 입력')
            with st.form('signup_form',clear_on_submit=True):
                new_username=st.text_input('새 아이디',placeholder='예: bookplanet, book123')
                new_password=st.text_input('새 비밀번호',type='password',placeholder='8~128자 입력')
                confirm=st.text_input('비밀번호 확인',type='password',placeholder='비밀번호 다시 입력')
                submitted=st.form_submit_button('회원가입')
            if submitted:
                if new_password!=confirm:
                    st.error('비밀번호가 일치하지 않습니다.')
                else:
                    error=register_user(new_username.strip(),new_password)
                    if error:
                        st.error(error)
                    else:
                        st.success('가입되었습니다. 로그인 탭에서 로그인해 주세요.')
    st.caption('로그인한 사용자의 독서 기록은 외부 데이터베이스에 저장됩니다.')

show_space_banner()
st.header('📖 도서 활동')
st.caption('책을 선택하고 한줄평·독후감·책갈피 활동을 시작해 보세요.')
current_key=st.session_state.bm_selected
current_book=st.session_state.bm_books.get(current_key)
if current_book:
    current_text=f"📖 지금 활동할 책: **{current_book['title']}**"
    if current_book.get('author'):
        current_text+=f" · {current_book['author']}"
    st.success(current_text)
else:
    st.info('아직 활동할 책이 없습니다. 아래에서 검색하거나 책 제목을 입력하세요.')

st.markdown('### ① 활동할 책 고르기')
with st.expander('🔎 책 검색·인기 도서·직접 입력',expanded=not current_book):
    show_book_catalog()
    st.markdown('#### ✏️ 검색되지 않는 책은 직접 입력')
    with st.form('manual_activity_book',clear_on_submit=True):
        title_col,author_col=st.columns([2,1])
        title=title_col.text_input('책 제목 *',max_chars=100)
        author=author_col.text_input('저자 (선택)',max_chars=70)
        submitted=st.form_submit_button('📖 이 책으로 바로 활동',type='primary')
    if submitted:
        if not title.strip():
            st.warning('책 제목을 입력해 주세요.')
        else:
            choose_activity_book(dict(title=title,author=author))
    # 이전 활동 도서 목록 및 재선택 버튼은 제공하지 않는다.

st.markdown('### ② 원하는 활동 바로 시작')
for i,col in enumerate(st.columns(3,gap='small')):
    with col:
        with st.container(border=True):
            is_selected=st.session_state.bm_zone==i
            st.image(activity_image(i,is_selected,is_selected),use_container_width=True)
            st.markdown(f'<div class="bp-card-label">PLANET 0{i+1} · {ACTIVITY_ENGLISH[i]}</div><div class="bp-card-title">{EMOJIS[i]} {ZONES[i]}</div><div class="bp-card-desc">{ACTIVITY_DESCRIPTIONS[i]}</div>',unsafe_allow_html=True)
            if st.button(f'✅ {ZONES[i]} 선택됨' if is_selected else f'{ZONES[i]} 시작하기',key=f'bm_direct_zone_{i}',use_container_width=True,disabled=is_selected,type='secondary' if is_selected else 'primary'):
                st.session_state.bm_zone=i
                st.rerun()

if not current_book:
    st.caption('활동 종류는 미리 선택할 수 있습니다. 책을 고르면 곧바로 작성할 수 있어요.')
zone=st.session_state.bm_zone

# 독서 활동 실행
if current_book and zone is not None:
    st.markdown(f"### ✍️ {current_book['title']} · {ZONES[zone]}")
    key=current_key
    book=current_book
    if zone==0:
        saved=st.session_state.bm_reviews.get(key,{})
        with st.form(f'review_{key}'):
            rating=st.slider('별점',1,5,int(saved.get('rating',3)))
            content=st.text_area('나의 한줄평',value=saved.get('text',''),max_chars=150,placeholder='책을 읽고 어떤 생각이 들었나요?')
            submitted=st.form_submit_button('💾 한줄평 저장',type='primary')
        if submitted:
            if len(content.strip())<5:
                st.warning('한줄평을 5자 이상 적어 주세요.')
            elif save_record('bookmoa_reviews',dict(rating=rating,content=content.strip()),key):
                st.session_state.bm_reviews[key]=dict(rating=rating,text=content.strip())
                st.rerun()
        if saved:
            st.success(f"{'⭐'*saved['rating']} {saved['text']}")
            if st.button('한줄평 삭제',key=f'delete_review_{key}'):
                if delete_record('bookmoa_reviews',key):
                    st.session_state.bm_reviews.pop(key,None)
                    st.rerun()
    elif zone==1:
        saved=st.session_state.bm_reports.get(key)
        if saved:
            st.success('저장된 독후감입니다.')
            with st.container(border=True):
                st.markdown('#### 1. 이 책을 읽게 된 이유')
                st.write(saved['reason'])
                st.divider()
                st.markdown('#### 2. 기억에 남는 장면이나 내용')
                st.write(saved['scene'])
                st.divider()
                st.markdown('#### 3. 읽은 뒤의 생각과 배운 점')
                st.write(saved['thought'])
            st.caption('저장된 독후감은 독서 성장 기록에서도 열람할 수 있습니다. 수정 및 삭제는 불가능합니다.')
        else:
            st.info('독후감을 저장하면 이후에는 수정하거나 삭제할 수 없습니다.')
            with st.form(f'report_{key}'):
                reason=st.text_area('1. 이 책을 읽게 된 이유')
                scene=st.text_area('2. 기억에 남는 장면이나 내용')
                thought=st.text_area('3. 읽은 뒤의 생각과 배운 점')
                confirmed=st.checkbox('작성한 내용을 확인했으며 독후감을 저장합니다.')
                submitted=st.form_submit_button('💾 독후감 저장',type='primary')
            if submitted:
                if not all(v.strip() for v in (reason,scene,thought)):
                    st.warning('세 항목을 모두 작성해 주세요.')
                elif not confirmed:
                    st.warning('저장 확인 항목을 체크해 주세요.')
                else:
                    report=dict(reason=reason.strip(),scene=scene.strip(),thought=thought.strip())
                    if save_record('bookmoa_reports',report,key):
                        st.session_state.bm_reports[key]=report
                        st.rerun()
    else:
        saved=st.session_state.bm_bookmarks.get(key,{})
        default_quote=saved.get('quote') or st.session_state.bm_reviews.get(key,{}).get('text','')
        st.caption('문장·디자인·장식을 골라 나만의 책갈피를 만들고 PNG로 저장하세요.')
        quote=st.text_area('책갈피에 넣을 문장',value=default_quote,max_chars=200,key=f'bm_q_{key}',placeholder='기억하고 싶은 문장이나 직접 쓴 감상')
        design_cols=st.columns(3)
        layouts=['클래식 세로','미니 책갈피','가로 문장 카드']
        motifs=['별','달','꽃','책']
        palettes=list(PALETTES)
        def option_index(options,value):
            return options.index(value) if value in options else 0
        with design_cols[0]:
            palette=st.selectbox('배경 색상',palettes,index=option_index(palettes,saved.get('palette','크림')),key=f'bm_pal_{key}')
        with design_cols[1]:
            layout=st.selectbox('책갈피 크기',layouts,index=option_index(layouts,saved.get('layout','클래식 세로')),key=f'bm_layout_{key}')
        with design_cols[2]:
            motif=st.selectbox('장식',motifs,index=option_index(motifs,saved.get('motif','별')),key=f'bm_motif_{key}')
        signature=st.text_input('하단에 넣을 이름 또는 문구 (선택)',value=saved.get('signature',''),max_chars=30,key=f'bm_sign_{key}')
        if quote.strip():
            try:
                png=make_bookmark(book['title'],book.get('author',''),quote,palette,layout,motif,signature)
            except (ValueError,RuntimeError) as exc:
                st.warning(str(exc))
                png=None
            if png:
                with st.container(border=True):
                    st.markdown('**🖼️ 미리보기**')
                    st.image(png,width=350)
                save_col,download_col=st.columns(2)
                with save_col:
                    if st.button('💾 내 책갈피 저장',type='primary',use_container_width=True):
                        if save_bookmark_design(key,quote.strip(),palette,layout,motif,signature):
                            st.success('책갈피의 문장과 디자인을 저장했어요.')
                with download_col:
                    st.download_button('📥 PNG 다운로드',png,file_name='bookplanet_bookmark.png',mime='image/png',use_container_width=True)
        else:
            st.info('문장을 입력하면 책갈피 미리보기가 나타납니다.')
else:
    if zone is None:
        st.caption('위의 세 활동 가운데 원하는 것을 누르세요.')
    elif current_book is None:
        st.caption('책을 선택하면 작성 화면이 열립니다.')

st.divider()
st.caption('이곳에서 한줄평·독후감·책갈피를 작성하고, 독서 성장 기록에서 내용을 확인할 수 있습니다.')
st.caption('로그인한 사용자의 기록은 Neon 외부 데이터베이스에 저장됩니다. 비로그인 체험 기록은 임시로 유지됩니다.')
