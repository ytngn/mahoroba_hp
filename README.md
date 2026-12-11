# 映画研究サークル『mahoroba』 ホームページ

FastAPI + Jinja2 + PostgreSQL で作成したサークルのホームページ。

## 必要なもの

- Python 3.12
- PostgreSQL（`localhost:5432` で起動しておく）

## 起動方法

コマンドはすべてプロジェクトのフォルダ（`main.py` がある場所）で実行する。

### 1. 仮想環境の作成と有効化

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

- `python -m venv venv` で venv の中身が作られない場合は、Microsoft Store の python が呼ばれている。Anaconda の python を直接指定する。
  `C:\Users\<ユーザー名>\anaconda3\python.exe -m venv venv`
- プロジェクトのフォルダを移動した場合は venv を作り直す（venv 内に元のパスが記録されており、`Fatal error in launcher` になる）。
- Git Bash の場合は `source venv/Scripts/activate`。
- PowerShell で「スクリプトの実行が無効」と表示される場合は `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` を実行する。

### 2. ライブラリのインストール

```powershell
pip install fastapi uvicorn "sqlalchemy<2.1" psycopg2-binary jinja2 python-multipart passlib "bcrypt==4.0.1"
```

以下のバージョン指定は必須。

- `sqlalchemy` は 2.0 系。2.1 以降は PostgreSQL の既定ドライバーが `psycopg`（v3）に変わり、`ModuleNotFoundError: No module named 'psycopg'` で起動できない。
- `bcrypt` は 4.0.1。5.x は passlib 1.7.4 と互換性がなく、`ValueError: password cannot be longer than 72 bytes` でログインと管理者作成が失敗する。

### 3. データベースの準備

- PostgreSQL にアプリ用のユーザーとデータベースを作成し、接続情報を `database.py` の `DATABASE_CONFIG` に設定する。
- 接続情報はメンバー内で共有しているものを使う。
- テーブルはアプリ起動時に自動で作成される。

### 4. サーバーの起動

```powershell
.\venv\Scripts\python -m uvicorn main:app --reload
```

- venv を有効化している場合（プロンプトに `(venv)` が表示されている場合）は `uvicorn main:app --reload` でもよい。
- `'uvicorn' は認識されていません` と表示される場合は venv が有効になっていないので、上のコマンドを使う。
- 起動後、http://127.0.0.1:8000 を開く。
- `--reload` を付けると、ファイル保存時に自動で再起動する。停止は `Ctrl + C`。

## データベースの管理

データは PostgreSQL 内に保存されている（プロジェクトのフォルダ内にはない）。編集方法は次の2つ。

### サイトの画面から編集する

ログインすると、映画・イベント・お知らせの各ページに追加・編集のリンクが表示される。画面から可能な操作は以下のとおり。

| | 追加 | 編集 | 削除 |
|---|---|---|---|
| 映画 | ○ | × | ○ |
| イベント | ○ | ○ | × |
| お知らせ | ○ | ○ | ○ |
| レビュー | ○（映画の詳細ページから） | ○（再投稿で上書き） | ○ |

画面でできない操作や、まとめて追加する場合は pgAdmin を使う。

### pgAdmin 4 で直接編集する

pgAdmin 4 は PostgreSQL に付属する管理ツールで、表形式でデータを編集できる。

1. スタートメニューから pgAdmin 4 を起動する
2. `Servers → PostgreSQL 17 → Databases → (アプリのデータベース) → Schemas → public → Tables` を開く
3. テーブルを右クリックし、View/Edit Data → All Rows を選ぶ
4. 編集する
   - 変更：セルをダブルクリックして書き換える
   - 追加：最下行の空行に入力する（`id` は空欄でよい。自動で採番される）
   - 削除：行を選択し、ツールバーの削除ボタンを押す
5. ツールバーの Save Data Changes（`F6`）で保存する。保存するまで反映されない

`postgres` ユーザーのパスワードが不明な場合は、`Servers` を右クリック → Register → Server... から、アプリ用ユーザー（`database.py` に設定したもの）で接続を登録する。サイトのテーブルはこのユーザーで作成されているため、そのまま編集できる。

### 注意

- `users` のパスワードは直接編集しない。ハッシュ化して保存しているため、書き換えるとログインできなくなる。ユーザーはサイトの新規登録画面から作成する。
- `reviews` の `movie_id` には、`movies` に存在する `id` を指定する。

## 技術構成

### 使用技術

| 役割 | 技術 |
|---|---|
| Web フレームワーク | [FastAPI](https://fastapi.tiangolo.com/)（Python） |
| サーバー | Uvicorn |
| HTML 生成 | Jinja2 テンプレート |
| データベース | PostgreSQL |
| データベース操作 | SQLAlchemy 2.0（ORM） |
| パスワード保存 | passlib + bcrypt（ハッシュ化） |

### フォルダ構成

```
Homepage/
├── main.py          # アプリ本体。URL ごとの処理（ルーティング）とログイン処理
├── database.py      # データベースの接続設定とテーブル定義
├── templates/       # ページの HTML（Jinja2 テンプレート）
│   ├── base.html    # 全ページ共通のヘッダー・メニュー・フッター
│   └── ...          # 各ページ（index.html, movies.html など）
└── static/          # CSS と画像（/static/... で配信）
    ├── css/style.css
    └── img/
```

### ページ表示の流れ

1. ブラウザが URL（例：`/movies`）にアクセスする
2. `main.py` の対応する関数が呼ばれる
3. SQLAlchemy で PostgreSQL からデータを取得する
4. 取得したデータを `templates/` のテンプレートに渡し、Jinja2 が HTML を生成する
5. 生成した HTML をブラウザに返す

各ページは `base.html` を継承しており（`{% extends "base.html" %}`）、ページ固有の内容だけを記述している。

### 主なページ

| URL | 内容 |
|---|---|
| `/` | トップページ（最新のイベント3件を表示） |
| `/activity` | 活動内容 |
| `/movies` | 映画一覧 |
| `/movies/{id}` | 映画の詳細とレビュー |
| `/events` | イベント一覧 |
| `/news` | お知らせ一覧 |
| `/contact` | お問い合わせ |
| `/register` | 新規登録 |
| `/menber` | メンバー専用ページ（要ログイン） |

### テーブル

定義は `database.py` にあり、アプリ起動時に自動で作成される。

| テーブル | 内容 |
|---|---|
| `movies` | 映画（タイトル、監督、公開年、ジャンル、あらすじ） |
| `events` | イベント（タイトル、日付、場所、説明） |
| `news` | お知らせ（タイトル、内容、日付） |
| `users` | ユーザー（ユーザー名、ハッシュ化したパスワード） |
| `reviews` | レビュー（映画、投稿ユーザー、星1〜5、内容） |

### ログイン

- パスワードは bcrypt でハッシュ化して保存しており、元のパスワードは保存しない。
- ログインすると Cookie が発行され、それによってログイン状態を判定する。

## 補足

- 管理者ユーザーは初回起動時に自動で作成される。ログイン情報はメンバー内で確認する。
- サーバーを再起動するとログアウトされる。
- お問い合わせの内容は現在ターミナルに表示されるだけで、保存やメール送信は行っていない。
