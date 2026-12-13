# database.py

from sqlalchemy import create_engine, Column, Integer, String, ForeignKey
from sqlalchemy.orm import sessionmaker, declarative_base, relationship
from sqlalchemy.engine import URL
import os
from dotenv import load_dotenv

# プロジェクト直下の .env ファイルから環境変数を読み込む（すでに設定済みの環境変数は上書きしない）
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# 必須の環境変数が設定されていない場合は、わかりやすいメッセージで起動を止める
_missing = [name for name in ("DB_USER", "DB_PASSWORD") if not os.environ.get(name)]
if _missing:
    raise RuntimeError(
        f"環境変数 {', '.join(_missing)} が設定されていません。"
        "プロジェクト直下の .env ファイルに記入してください（.env.example を参照）。"
    )

# --- データベース接続情報 ---
# user=your_username, password=your_password, host=localhost, port=5432, database=your_database
DATABASE_CONFIG = {
    "drivername": "postgresql",
    "username": os.environ.get("DB_USER"),
    "password": os.environ.get("DB_PASSWORD"),
    "host": os.environ.get("DB_HOST", "localhost"),
    "port": int(os.environ.get("DB_PORT", 5432)),
    "database": os.environ.get("DB_NAME", "mahoroba_db"),
}

# 接続URLの作成
DATABASE_URL = URL.create(**DATABASE_CONFIG)

# データベースエンジンを作成
# echo=True でSQLクエリがログに出力される
# pool_recycle=3600 は、PostgreSQLのデフォルト接続タイムアウト（8時間）に対応
engine = create_engine(DATABASE_URL, echo=True, pool_recycle=3600)

# モデル定義のベースクラス
Base = declarative_base()

# --- データベースモデルの定義 ---

# Movieテーブルの定義
class Movie(Base):
    __tablename__ = "movies" # テーブル名

    id = Column(Integer, primary_key=True, autoincrement=True, index=True) # 主キー、自動インクリメント、インデックス
    title = Column(String, index=True, nullable=False) # タイトル、NOT NULL
    director = Column(String, nullable=False) # 監督
    year = Column(Integer, nullable=False) # 公開年
    genre = Column(String, nullable=False) # ジャンル
    synopsis = Column(String) # あらすじ

# Eventテーブルの定義
class Event(Base):
    __tablename__ = "events" # テーブル名

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    title = Column(String, index=True, nullable=False)
    date = Column(String, nullable=False) # 日付は文字列として扱う
    place = Column(String, nullable=True)
    description = Column(String, nullable=False)

# Userテーブルの定義
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    
    # Reviewモデルとのリレーションシップ
    reviews = relationship("Review", back_populates="user")

# Newsテーブルの定義
class News(Base):
    __tablename__ = "news"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    title = Column(String, nullable=False)
    content = Column(String) 
    date = Column(String, nullable=False) 

# Reviewテーブルの定義
class Review(Base):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    movie_id = Column(Integer, nullable=False)  # 映画ID
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)   # ユーザーID（外部キー）
    star = Column(Integer, nullable=False)      # 評価（1-5）
    content = Column(String, nullable=False)    # レビュー内容
    
    # Userモデルとのリレーションシップ
    user = relationship("User", back_populates="reviews")
    

# データベーステーブルを作成する関数
def create_db_tables():
    print("データベーステーブルを作成中...")
    Base.metadata.create_all(engine)
    print("データベーステーブルの作成が完了しました。")

# データベースセッションを生成する関数
# FastAPIのDependsで使用するためにyieldを使う
def get_db():
    db = sessionmaker(autocommit=False, autoflush=False, bind=engine)()
    try:
        yield db
    finally:
        db.close()