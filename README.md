# まほろば ホームページ

FastAPI + Jinja2 + PostgreSQL で作ったサークルのホームページです。

## 必要なもの

- Python 3.12
- PostgreSQL（ローカルの `localhost:5432` で動いていること）

## 起動の仕方

以下のコマンドはプロジェクトのフォルダ（`main.py` がある場所）で実行します。

### 1. 仮想環境を作って有効にする

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

> `python -m venv venv` を実行しても `venv` フォルダの中身ができない場合は、
> Microsoft Store の仮の python が呼ばれています。Anaconda の Python を直接指定してください。
> `C:\Users\<ユーザー名>\anaconda3\python.exe -m venv venv`
>
> プロジェクトのフォルダを移動したら、venv は作り直してください（中に古い場所が書き込まれているため）。

> Git Bash の場合は `source venv/Scripts/activate` です。
> PowerShell で「スクリプトの実行が無効」と出たら、先に
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` を実行してください。

### 2. ライブラリをインストールする

```powershell
pip install fastapi uvicorn "sqlalchemy<2.1" psycopg2-binary jinja2 python-multipart passlib "bcrypt==4.0.1"
```

> `sqlalchemy` は **2.0 系にしてください**。2.1 以降は PostgreSQL の既定ドライバーが `psycopg`（v3）に変わり、
> `ModuleNotFoundError: No module named 'psycopg'` で起動できません。
>
> `bcrypt` は **4.0.1 にしてください**。bcrypt 5.x は passlib 1.7.4 と組み合わせると
> `ValueError: password cannot be longer than 72 bytes` が出て、ログインや起動時の管理者作成が失敗します。

### 3. データベースを用意する

`database.py` の `DATABASE_CONFIG` に書かれたユーザーとデータベースを PostgreSQL に作ります。

```powershell
psql -U postgres
```

```sql
CREATE USER bradpitt WITH PASSWORD 'joeblack';
CREATE DATABASE mahoroba_db OWNER bradpitt;
```

別のユーザー名・パスワード・DB名を使う場合は、`database.py` の `DATABASE_CONFIG` を書き換えてください。
テーブルはアプリの起動時に自動で作られます。

### 4. サーバーを起動する

```powershell
.\venv\Scripts\python -m uvicorn main:app --reload
```

> venv を有効にしている場合（プロンプトの先頭に `(venv)` が出ている場合）は
> `uvicorn main:app --reload` だけでも起動できます。
> `'uvicorn' は認識されていません` と出るときは、venv が有効になっていません。
> 上のコマンドを使ってください。

ブラウザで http://127.0.0.1:8000 を開くとトップページが表示されます。
`--reload` を付けると、ファイルを保存するたびに自動で再起動します。止めるときは `Ctrl + C`。

## 管理者ログイン

初回起動時に管理者ユーザーが自動で作られます。

- ログインページ: http://127.0.0.1:8000/mahologin
- ユーザー名: `admin`
- パスワード: `password`

パスワードは `main.py` の `on_startup()` で変更できます（作成済みの場合は DB のユーザーを消してから再起動）。

## 補足

- ログイン状態はメモリ上で管理しているため、サーバーを再起動するとログアウトされます。
- `database.py` の `echo=True` により、実行された SQL がターミナルに表示されます。
