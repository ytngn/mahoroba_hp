#---- 1.import文 ----
#このアプリケーションで使う外部ライブラリや自作モジュールを読み込む

from fastapi import FastAPI, Request, Form, Depends, HTTPException, status   #FastAPIフレームワークの主要な機能をインポート
from fastapi.responses import HTMLResponse, RedirectResponse   #HTMLをレスポンスとして返すためのHTMLResponseと他のURLにリダイレクトするためのRedirectResponse
from fastapi.staticfiles import StaticFiles   #CSSやJavaScript、画像などの静的ファイルを扱うためのモジュール
from fastapi.templating import Jinja2Templates   #HTMLテンプレートを扱うためのJinja2エンジン
from starlette.status import HTTP_303_SEE_OTHER   #リダイレクト時のHTTPステータスコードを指定
from sqlalchemy.orm import Session   #SQLAlchemyのデータベースセッションを管理するためのクラス
from sqlalchemy import select, desc   #データベースからデータを取得するためのSQLクエリ（SELECT）を作成する関数
from passlib.context import CryptContext   #パスワードを安全にハッシュ化・検証するためのライブラリ
import os   #環境変数（パスワードなどの秘密情報）を読み込むためのライブラリ
import logging   #エラーの詳細を画面ではなくログに記録するためのライブラリ
import secrets   #セキュリティ上安全なトークン（セッションIDなど）を生成するためのライブラリ
from database import get_db, create_db_tables, Movie, Event, User, News, Review, engine   #自作したdatabase.py からデータベース操作用の関数やモデルをインポート
from typing import Optional

logger = logging.getLogger("mahoroba")   #エラーの詳細はこのロガーでターミナルに記録する


#---- 2.アプリケーションの初期設定 ----
app = FastAPI()   #FastAPIアプリケーションのインスタンスを作成。これがアプリケーションの中心となる。

# 静的ファイルのディレクトリをマウント
app.mount("/static", StaticFiles(directory="static"), name="static")   #staticディレクトリを /static というURLでアクセスできるように設定

# Jinja2テンプレートエンジンの設定
templates = Jinja2Templates(directory="templates")   #HTMLテンプレートファイルが格納されているtemplatesディレクトリを指定


#---- 3.パスワードと認証関連のヘルパー関数 ----
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")   #bcryptという安全なアルゴリズムを使ってパスワードをハッシュ化するためのコンテキストを作成

active_sessions = {}   #簡易的なセッション管理のために、メモリ上で一時的にセッショントークンとユーザーIDを紐づける辞書を定義 ※本来データベースを使用するべき

#パスワードをハッシュ化する関数
def get_password_hash(password):
    return pwd_context.hash(password)   

#入力されたパスワードと保存されているハッシュ値を比較し、一致するかどうかを検証する関数
def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

#ログイン状態を確認する関数
#ログインが必要なページにアクセスした際に、リクエストのクッキーからセッショントークンを読み取り、そのトークンが有効か（ログイン済みか）をチェックする関数。ログインしていない場合は、HTTP 401 Unauthorized エラーを返す。
async def get_current_user(request: Request, db: Session = Depends(get_db)):
    session_token = request.cookies.get("session_token")
    if not session_token or session_token not in active_sessions:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="ログインしてください",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user_id = active_sessions[session_token]
    if isinstance(user_id, dict): # もし辞書だったら
        user_id = user_id.get("id") # 中身を取り出すなどの対策
    user = db.execute(select(User).where(User.id == user_id)).scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="ユーザーが見つかりません")
    return user

async def get_current_user_optional(request: Request, db: Session = Depends(get_db)) -> Optional[User]:
    session_token = request.cookies.get("session_token")
    if not session_token or session_token not in active_sessions:
        return None
    
    user_id = active_sessions.get(session_token)
    if not user_id:
        return None
    user = db.execute(select(User).filter(User.id == user_id)).scalars().first()
    return user



#---- 4.アプリケーション起動時の処理 ----
#アプリケーション起動時に一度だけ実行する関数。データベーステーブルを作成し、初期データを投入
@app.on_event("startup")
def on_startup():
    create_db_tables()   #database.pyで定義されたすべてのテーブルをデータベースに作成

    with Session(engine) as session:  

        # 管理者ユーザーの確認と作成
        existing_user = session.execute(select(User).filter(User.username == "admin")).scalars().first()
        admin_password = os.environ.get("ADMIN_PASSWORD")   #管理者の初期パスワードは環境変数から読み込む
        if not existing_user and not admin_password:
            logger.warning("環境変数 ADMIN_PASSWORD が未設定のため、管理者ユーザーを作成しませんでした。")
        elif not existing_user:
            print("管理者ユーザーを作成中...")
            hashed_password = get_password_hash(admin_password)
            admin_user = User(username="admin", hashed_password=hashed_password)
            session.add(admin_user)
            session.commit()
            print("管理者ユーザー'admin'の作成が完了しました。")

#---- 5.ルーティング ----
# ここからは、ユーザーが特定のURLにアクセスしたときにどの関数を実行するかを定義

# index.htmlを返す
@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request, current_user: Optional[User] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    events = db.execute(
        select(Event)   #イベントテーブルから取得
        .order_by(desc(Event.id))   #IDの降順で並び替え
        .limit(3)   #最新3件に絞り込み
    ).scalars().all()
    return templates.TemplateResponse(request, "index.html", {"request": request, "title": "ホーム", "events": events, "current_user": current_user})

# activity.htmlを返す
@app.get("/activity", response_class=HTMLResponse)
async def activity_page_content(request: Request, current_user: Optional[User] = Depends(get_current_user_optional)):
    return templates.TemplateResponse(request, "activity.html", {"request": request, "title": "活動内容", "current_user": current_user})

# movie.htmlを返す。database.pyから映画データをすべて取得し、movies.htmlに渡して表示
@app.get("/movies", response_class=HTMLResponse)
async def movies_list(request: Request, current_user: Optional[User] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    movies = db.execute(select(Movie)).scalars().all()
    return templates.TemplateResponse(request, "movies.html", {"request": request, "title": "映画リスト", "movies": movies, "current_user": current_user})

## 映画追加フォームのadd_movie_form.htmlを返す
@app.get("/movies/new", response_class=HTMLResponse)
async def add_movie_form(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    movies = db.execute(select(Movie).order_by(Movie.title)).scalars().all()
    return templates.TemplateResponse(request, "add_movie_form.html", {"request": request, "title": "映画を追加", "movies": movies, "current_user": current_user})

## 映画データの追加処理
@app.post("/movies/new", response_class=HTMLResponse)
async def create_movie(
    request: Request,
    title: str = Form(...),
    director: str = Form(...),
    year: int = Form(...),
    genre: str = Form(...),
    synopsis: str = Form(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        new_movie = Movie(title=title, director=director, year=year, genre=genre, synopsis=synopsis)
        db.add(new_movie)
        db.commit()
        db.refresh(new_movie) # IDなど、データベースによって生成された情報を更新

        # 成功メッセージを表示するためにフォームページを再表示
        movies = db.execute(select(Movie).order_by(Movie.title)).scalars().all()
        return templates.TemplateResponse(request, "add_movie_form.html", {"request": request, "title": "映画を追加", "message": f"映画 '{new_movie.title}' が正常に追加されました！", "movies": movies, "current_user": current_user})
    except Exception:
        logger.exception("処理中にエラーが発生しました")   #詳しいエラー内容は画面に出さず、ログに残す
        db.rollback() # エラー時はロールバック
        movies = db.execute(select(Movie).order_by(Movie.title)).scalars().all()
        return templates.TemplateResponse(request, "add_movie_form.html", {"request": request, "title": "映画を追加", "error": "映画の追加中にエラーが発生しました。", "movies": movies, "current_user": current_user})

## 映画データの削除処理
@app.post("/movies/delete", response_class=HTMLResponse)
async def delete_movie(request: Request, movie_title: str = Form(...), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        movie = db.execute(select(Movie).filter(Movie.title == movie_title)).scalars().first()
        if not movie:
            movies = db.execute(select(Movie).order_by(Movie.title)).scalars().all()
            return templates.TemplateResponse(request, "add_movie_form.html", {"request": request, "title": "映画を削除", "error": "指定された映画は見つかりませんでした。", "movies": movies, "current_user": current_user})
        db.delete(movie)
        db.commit()

        # 成功メッセージを表示するためにフォームページを再表示
        movies = db.execute(select(Movie).order_by(Movie.title)).scalars().all()
        return templates.TemplateResponse(request, "add_movie_form.html", {"request": request, "title": "映画を削除", "message": f"映画 '{movie.title}' が正常に削除されました！", "movies": movies, "current_user": current_user})
    except Exception:
        logger.exception("処理中にエラーが発生しました")   #詳しいエラー内容は画面に出さず、ログに残す
        db.rollback()
        movies = db.execute(select(Movie).order_by(Movie.title)).scalars().all()
        return templates.TemplateResponse(request, "add_movie_form.html", {"request": request, "title": "映画を削除", "error": "映画の削除中にエラーが発生しました。", "movies": movies, "current_user": current_user})

## 特定の映画詳細ページ
@app.get("/movies/{movie_id}", response_class=HTMLResponse)
async def movie_detail(request: Request, movie_id: int, db: Session = Depends(get_db), current_user: Optional[User] = Depends(get_current_user_optional)):
    movie = db.execute(select(Movie).filter(Movie.id == movie_id)).scalars().first()
    if movie is None:
        raise HTTPException(status_code=404, detail="指定された映画は見つかりませんでした。")
    
    # 該当映画のレビューを取得（ユーザー情報も一緒に取得）
    reviews = db.execute(select(Review).filter(Review.movie_id == movie_id)).scalars().all()
    user_review = None
    if current_user is not None:
        for review in reviews:
            if review.user_id == current_user.id:
                user_review = review
                break
    return templates.TemplateResponse(request, "movie_detail.html", {"request": request, "title": movie.title, "movie": movie, "reviews": reviews, "current_user": current_user, "user_review": user_review})

# イベント情報ページ
@app.get("/events", response_class=HTMLResponse)
async def events_list(request: Request, current_user: Optional[User] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    events = db.execute(select(Event).order_by(desc(Event.id))).scalars().all()
    return templates.TemplateResponse(request, "events.html", {"request": request, "title": "イベント情報", "events": events, "current_user": current_user})

# イベント追加フォームの表示（GET）
@app.get("/events/new", response_class=HTMLResponse)
async def add_event_form(request: Request, current_user: User = Depends(get_current_user)):
    return templates.TemplateResponse(request, "add_event_form.html", {"request": request, "title": "イベントを追加", "current_user": current_user})

# イベント追加処理（POST）
@app.post("/events/new", response_class=HTMLResponse)
async def create_event(
    request: Request,
    title: str = Form(...),
    date: str = Form(...),
    place: str = Form(None),
    description: str = Form(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        new_event = Event(title=title, date=date, place=place, description=description)
        db.add(new_event)
        db.commit()
        db.refresh(new_event)
        
        # イベント一覧ページにリダイレクト
        return RedirectResponse("/events", status_code=HTTP_303_SEE_OTHER)
    except Exception:
        logger.exception("処理中にエラーが発生しました")   #詳しいエラー内容は画面に出さず、ログに残す
        db.rollback()
        return templates.TemplateResponse(request, "add_event_form.html", {"request": request, "title": "イベントを追加", "error": "イベントの追加中にエラーが発生しました。", "current_user": current_user})

# イベント編集フォームの表示（GET）
@app.get("/events/edit/{event_id}", response_class=HTMLResponse)
async def edit_event_form(request: Request, event_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    event = db.execute(select(Event).filter(Event.id == event_id)).scalars().first()
    if not event:
        raise HTTPException(status_code=404, detail="指定されたイベントは見つかりませんでした。")
    
    return templates.TemplateResponse(request, "edit_event_form.html", {
        "request": request, 
        "title": "イベントを編集", 
        "event": event, 
        "current_user": current_user
    })

# イベント編集処理（POST）
@app.post("/events/edit/{event_id}", response_class=HTMLResponse)
async def update_event(
    request: Request,
    event_id: int,
    title: str = Form(...),
    date: str = Form(...),
    place: str = Form(None),
    description: str = Form(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        event = db.execute(select(Event).filter(Event.id == event_id)).scalars().first()
        if not event:
            raise HTTPException(status_code=404, detail="指定されたイベントは見つかりませんでした。")
        
        event.title = title
        event.date = date
        event.place = place
        event.description = description
        db.commit()
        
        # イベント一覧ページにリダイレクト
        return RedirectResponse("/events", status_code=HTTP_303_SEE_OTHER)
    except Exception:
        logger.exception("処理中にエラーが発生しました")   #詳しいエラー内容は画面に出さず、ログに残す
        db.rollback()
        return templates.TemplateResponse(request, "edit_event_form.html", {
            "request": request, 
            "title": "イベントを編集", 
            "event": event, 
            "error": "イベントの更新中にエラーが発生しました。", 
            "current_user": current_user
        })

# お知らせページ
@app.get("/news", response_class=HTMLResponse)
async def news_page(request: Request, current_user: Optional[User] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    news = db.execute(select(News).order_by(desc(News.id))).scalars().all()
    return templates.TemplateResponse(request, "news.html", {"request": request, "title": "お知らせ", "news": news, "current_user": current_user})

# お知らせ追加フォームの表示（GET）
@app.get("/news/new", response_class=HTMLResponse)
async def add_news_form(request: Request, current_user: User = Depends(get_current_user)):
    return templates.TemplateResponse(request, "add_news_form.html", {"request": request, "title": "お知らせを追加", "current_user": current_user})

# お知らせ追加処理（POST）
@app.post("/news/new", response_class=HTMLResponse)
async def create_news(
    request: Request,
    title: str = Form(...),
    content: str = Form(...),
    date: str = Form(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        new_news = News(title=title, content=content, date=date)
        db.add(new_news)
        db.commit()
        db.refresh(new_news)
        
        # お知らせ一覧ページにリダイレクト
        return RedirectResponse("/news", status_code=HTTP_303_SEE_OTHER)
    except Exception:
        logger.exception("処理中にエラーが発生しました")   #詳しいエラー内容は画面に出さず、ログに残す
        db.rollback()
        return templates.TemplateResponse(request, "add_news_form.html", {"request": request, "title": "お知らせを追加", "error": "お知らせの追加中にエラーが発生しました。", "current_user": current_user})

# お知らせ編集フォームの表示（GET）
@app.get("/news/edit/{news_id}", response_class=HTMLResponse)
async def edit_news_form(request: Request, news_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    news = db.execute(select(News).filter(News.id == news_id)).scalars().first()
    if not news:
        raise HTTPException(status_code=404, detail="指定されたお知らせは見つかりませんでした。")
    
    return templates.TemplateResponse(request, "edit_news_form.html", {
        "request": request, 
        "title": "お知らせを編集", 
        "news": news, 
        "current_user": current_user
    })

# お知らせ編集処理（POST）
@app.post("/news/edit/{news_id}", response_class=HTMLResponse)
async def update_news(
    request: Request,
    news_id: int,
    title: str = Form(...),
    content: str = Form(...),
    date: str = Form(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        news = db.execute(select(News).filter(News.id == news_id)).scalars().first()
        if not news:
            raise HTTPException(status_code=404, detail="指定されたお知らせは見つかりませんでした。")
        
        news.title = title
        news.content = content
        news.date = date
        db.commit()
        
        # お知らせ一覧ページにリダイレクト
        return RedirectResponse("/news", status_code=HTTP_303_SEE_OTHER)
    except Exception:
        logger.exception("処理中にエラーが発生しました")   #詳しいエラー内容は画面に出さず、ログに残す
        db.rollback()
        return templates.TemplateResponse(request, "edit_news_form.html", {
            "request": request, 
            "title": "お知らせを編集", 
            "news": news, 
            "error": "お知らせの更新中にエラーが発生しました。", 
            "current_user": current_user
        })

# お知らせ削除処理（POST）
@app.post("/news/delete/{news_id}", response_class=HTMLResponse)
async def delete_news(
    request: Request,
    news_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        news = db.execute(select(News).filter(News.id == news_id)).scalars().first()
        if not news:
            raise HTTPException(status_code=404, detail="指定されたお知らせは見つかりませんでした。")
        
        db.delete(news)
        db.commit()
        
        # お知らせ一覧ページにリダイレクト
        return RedirectResponse("/news", status_code=HTTP_303_SEE_OTHER)
    except Exception:
        logger.exception("処理中にエラーが発生しました")   #詳しいエラー内容は画面に出さず、ログに残す
        db.rollback()
        raise HTTPException(status_code=500, detail="お知らせの削除中にエラーが発生しました。")

# お問い合わせページ (GET: フォーム表示)
@app.get("/contact", response_class=HTMLResponse)
async def contact_form(request: Request, current_user: Optional[User] = Depends(get_current_user_optional)):
    return templates.TemplateResponse(request, "contact.html", {"request": request, "title": "お問い合わせ", "current_user": current_user})

# お問い合わせページ (POST: フォーム送信処理)
@app.post("/contact", response_class=HTMLResponse)
async def submit_contact(request: Request, current_user: Optional[User] = Depends(get_current_user_optional), name: str = Form(...), email: str = Form(...), message: str = Form(...)):
    print(f"お問い合わせ受信: 名前={name}, メール={email}, メッセージ={message}")
    return templates.TemplateResponse(request, "contact_success.html", {"request": request, "title": "お問い合わせ完了", "name": name, "current_user": current_user})

# カスタムエラーハンドラ (HTTPException全般を捕捉)
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException, current_user: Optional[User] = Depends(get_current_user_optional)):
    return templates.TemplateResponse(
        request, "error.html",
        {"request": request, "title": f"エラー {exc.status_code}", "message": exc.detail, "current_user": current_user},
        status_code=exc.status_code
    )

# ログインページの表示（GET）
@app.get("/mahologin", response_class=HTMLResponse)
async def login_page(request: Request, current_user: Optional[User] = Depends(get_current_user_optional)):
    return templates.TemplateResponse(request, "login.html", {"request": request, "title": "ログイン", "current_user": current_user})

# ログイン処理（POST）
@app.post("/mahologin", response_class=HTMLResponse)
async def login_post(request: Request, current_user: Optional[User] = Depends(get_current_user_optional), username: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    user = db.execute(select(User).filter(User.username == username)).scalars().first()

    # ユーザーが存在しない、またはパスワードが一致しない場合
    if not user or not verify_password(password, user.hashed_password):
        return templates.TemplateResponse(
            request, "login.html",
            {"request": request, "title": "ログイン", "error": "ユーザー名またはパスワードが正しくありません。", "current_user": current_user}
        )
    
    # ログイン成功
    response = RedirectResponse("/member", status_code=HTTP_303_SEE_OTHER)
    
    # セッショントークンを生成し、ユーザーIDと紐付ける
    session_token = secrets.token_hex(16)
    active_sessions[session_token] = user.id
    
    # クッキーにセッショントークンをセット
    response.set_cookie(key="session_token", value=session_token, httponly=True)
    return response

# ログアウト処理
@app.get("/logout")
async def logout(request: Request):
    session_token = request.cookies.get("session_token")
    if session_token in active_sessions:
        del active_sessions[session_token]
        
    response = RedirectResponse("/", status_code=HTTP_303_SEE_OTHER)
    response.delete_cookie("session_token")
    return response

# メンバー専用ページの表示
@app.get("/member", response_class=HTMLResponse)
async def member_page(request: Request, current_user: User = Depends(get_current_user)):
    return templates.TemplateResponse(
        request, "member.html", 
        {"request": request, "title": "メンバー専用ページ", "username": current_user.username, "current_user": current_user}
    )

# 新規登録ページの表示
@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request, current_user: Optional[User] = Depends(get_current_user_optional)):
    return templates.TemplateResponse(request, "register.html", {"request": request, "title": "新規登録", "current_user": current_user})

# 新規登録処理
@app.post("/register", response_class=HTMLResponse)
async def register_post(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    invite_code: str = Form(...),
    db: Session = Depends(get_db),
):
    # 招待コードが正しいかチェック（サークルメンバーだけが登録できるようにする）
    expected_code = os.environ.get("MEMBER_INVITE_CODE", "")
    if not expected_code or not secrets.compare_digest(invite_code, expected_code):
        return templates.TemplateResponse(
            request, "register.html",
            {"request": request, "title": "新規登録", "error": "招待コードが正しくありません。"}
        )

    # パスワードと確認用パスワードが一致するかチェック
    if password != confirm_password:
        return templates.TemplateResponse(
            request, "register.html",
            {"request": request, "title": "新規登録", "error": "パスワードが一致しません。"}
        )

    # ユーザー名が既に存在するかチェック
    existing_user = db.execute(select(User).filter(User.username == username)).scalars().first()
    if existing_user:
        return templates.TemplateResponse(
            request, "register.html",
            {"request": request, "title": "新規登録", "error": "そのユーザー名は既に使用されています。"}
        )

    # 新しいユーザーをデータベースに追加
    try:
        hashed_password = get_password_hash(password)
        new_user = User(username=username, hashed_password=hashed_password)
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        
        # 成功したらログインページにリダイレクト
        return RedirectResponse("/mahologin?message=登録が完了しました。", status_code=HTTP_303_SEE_OTHER)

    except Exception:
        logger.exception("処理中にエラーが発生しました")   #詳しいエラー内容は画面に出さず、ログに残す
        db.rollback()
        return templates.TemplateResponse(
            request, "register.html",
            {"request": request, "title": "新規登録", "error": "登録中にエラーが発生しました。"}
        )

# レビュー投稿ページの表示（GET）
@app.get("/review/{movie_id}", response_class=HTMLResponse)
async def review_form(request: Request, movie_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # 映画の存在確認
    movie = db.execute(select(Movie).filter(Movie.id == movie_id)).scalars().first()
    if not movie:
        raise HTTPException(status_code=404, detail="指定された映画は見つかりませんでした。")
    # 既存レビューがあれば取得
    existing_review = db.execute(
        select(Review).filter(Review.movie_id == movie_id, Review.user_id == current_user.id)
    ).scalars().first()
    return templates.TemplateResponse(
        request, "review.html",
        {
            "request": request,
            "title": f"{movie.title}のレビュー投稿",
            "movie": movie,
            "current_user": current_user,
            "existing_review": existing_review
        }
    )

# レビュー投稿処理（POST）
@app.post("/review/{movie_id}", response_class=HTMLResponse)
async def submit_review(
    request: Request,
    movie_id: int,
    star: int = Form(...),
    content: str = Form(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        # 映画が存在するかチェック
        movie = db.execute(select(Movie).filter(Movie.id == movie_id)).scalars().first()
        if not movie:
            return templates.TemplateResponse(
                request, "review.html",
                {"request": request, "title": "レビュー投稿", "movie": None, "error": "指定された映画は見つかりませんでした。", "current_user": current_user}
            )
        
        # 評価の範囲チェック（1-5）
        if star < 1 or star > 5:
            return templates.TemplateResponse(
                request, "review.html",
                {"request": request, "title": f"{movie.title}のレビュー投稿", "movie": movie, "error": "評価は1から5の間で入力してください。", "current_user": current_user}
            )
        
        # 既存レビューがあるかチェック
        existing_review = db.execute(
            select(Review).filter(Review.movie_id == movie_id, Review.user_id == current_user.id)
        ).scalars().first()
        if existing_review:
            # 既存レビューを上書き
            existing_review.star = star
            existing_review.content = content
            db.commit()
            db.refresh(existing_review)
            message = "レビューを更新しました！"
        else:
            # 新しいレビューを作成
            new_review = Review(
                movie_id=movie_id,
                user_id=current_user.id,
                star=star,
                content=content
            )
            db.add(new_review)
            db.commit()
            db.refresh(new_review)
            message = "レビューが正常に投稿されました！"
        # 映画詳細ページにリダイレクト
        return RedirectResponse(f"/movies/{movie_id}", status_code=HTTP_303_SEE_OTHER)
        
    except Exception:
        logger.exception("処理中にエラーが発生しました")   #詳しいエラー内容は画面に出さず、ログに残す
        db.rollback()
        movie = db.execute(select(Movie).filter(Movie.id == movie_id)).scalars().first()
        return templates.TemplateResponse(
            request, "review.html",
            {"request": request, "title": f"{movie.title if movie else '映画'}のレビュー投稿", "movie": movie, "error": "レビューの投稿中にエラーが発生しました。", "current_user": current_user}
        )

# レビュー削除処理（POST）
@app.post("/review/delete/{movie_id}", response_class=HTMLResponse)
async def delete_review(
    request: Request,
    movie_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        # 映画が存在するかチェック
        movie = db.execute(select(Movie).filter(Movie.id == movie_id)).scalars().first()
        if not movie:
            raise HTTPException(status_code=404, detail="指定された映画は見つかりませんでした。")
        
        # ユーザーのレビューを検索
        review = db.execute(
            select(Review).filter(Review.movie_id == movie_id, Review.user_id == current_user.id)
        ).scalars().first()
        
        if not review:
            raise HTTPException(status_code=404, detail="削除するレビューが見つかりませんでした。")
        
        db.delete(review)
        db.commit()
        
        # 映画詳細ページにリダイレクト
        return RedirectResponse(f"/movies/{movie_id}", status_code=HTTP_303_SEE_OTHER)
        
    except Exception:
        logger.exception("処理中にエラーが発生しました")   #詳しいエラー内容は画面に出さず、ログに残す
        db.rollback()
        raise HTTPException(status_code=500, detail="レビューの削除中にエラーが発生しました。")