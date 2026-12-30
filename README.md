# FastAPI RSS Agent

[![CI](https://github.com/atsupi/fastapi-rss-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/atsupi/fastapi-rss-agent/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.161%2B-009688?logo=fastapi&logoColor=white)
![uv](https://img.shields.io/badge/uv-managed-DE5FE9)
![Ruff](https://img.shields.io/badge/Lint-Ruff-D7FF64?logo=ruff&logoColor=black)
![mypy](https://img.shields.io/badge/Types-mypy%20strict-2A6DB2)

**FastAPI**・**Strands Agents**・**Amazon Bedrock** で構築した LLM RSS 要約 API バックエンドです。  
依存性注入（DI）によるリクエスト単位のエージェント分離、SSRF / LFI 対策付きの RSS 取得ツール、外部通信ゼロで完結する単体テスト、および `uv` ベースのマルチステージ Docker ビルドを備えています。

---

## Key Features

- **Request-Scoped Agent via DI**: FastAPI の `Depends` と `AgentRunner` Protocol により、モジュール import 時の AWS 認証依存とリクエスト間の状態混線を排除
- **SSRF / LFI Protection**: `http` / `https` 限定、DNS 解決先 IP のプライベート／リンクローカル／メタデータ領域（`169.254.169.254` 等）遮断、最大 3 ホップのリダイレクト先再検証、HTTP タイムアウト制御を実装
- **Deterministic Offline Testing**: `app.dependency_overrides` と `httpx.MockTransport` を用い、AWS 認証・外部通信なしでユニットテストを実行（カバレッジ 80% 下限を CI で強制）
- **Automated Quality Pipeline**: GitHub Actions で Ruff（Lint / Format）・`mypy --strict`・Python 3.12 / 3.13 マトリクス・Docker ビルド＆ `/health` スモークテストを並列実行
- **Production-Oriented Container**: `uv sync --locked --no-dev` によるマルチステージビルド、非 root ユーザー実行、`HEALTHCHECK` を定義

---

## Architecture

```mermaid
flowchart LR
    Client(["Client / curl"]) --> API["FastAPI Server<br/>(src/app.py)"]
    API --> Health["GET /health"]
    API --> Schema["Pydantic Schemas<br/>(src/schemas.py)"]
    Schema --> DI["Depends(get_agent)<br/>(src/agent.py)"]
    DI --> Config["pydantic-settings<br/>(src/config.py)"]
    DI --> Agent["Strands Agent<br/>(Amazon Bedrock)"]
    Agent --> Tool["fetch_rss_feed Tool<br/>(src/tools/rss.py)"]
    Tool --> Guard["SSRF / Redirect Guard<br/>(httpx + ipaddress)"]
    Guard --> RSS(["Public RSS / Atom Feed"])
```

---

## Project Structure

```text
.
├── .github/workflows/ci.yml   # Lint, Format, mypy strict, Python 3.12/3.13 tests, Docker smoke test
├── src/
│   ├── app.py                 # FastAPI アプリ本体・ルーティング (/health, /invocations)・DI
│   ├── agent.py               # AgentRunner Protocol・Strands Agent ファクトリ
│   ├── config.py              # pydantic-settings による環境変数・デフォルト値管理
│   ├── schemas.py             # 入出力 Pydantic モデル・空入力バリデーション
│   └── tools/
│       └── rss.py             # SSRF 対策・リダイレクト検証付き RSS 取得ツール
├── tests/
│   ├── unit/                  # オフライン単体テスト (API / Config / RSS Tool & SSRF)
│   └── integration/           # 実 Bedrock / RSS を使う E2E テスト (明示実行のみ)
├── Dockerfile                 # uv マルチステージビルド (非 root ユーザー / HEALTHCHECK)
├── pyproject.toml             # 依存管理 (dev / agentcore 分離)・Ruff・mypy・pytest 設定
└── .env.example               # 環境変数テンプレート
```

---

## Getting Started

### Prerequisites

- Python 3.12+ および [uv](https://docs.astral.sh/uv/)（または Docker）
- Amazon Bedrock へのアクセス権限を持つ AWS 認証情報（実推論実行時）

### 1. Run Locally with `uv`

```bash
# 依存パッケージの同期
uv sync --dev

# 環境変数の設定
cp .env.example .env

# 開発サーバーの起動
uv run uvicorn src.app:app --reload
```

### 2. Run with Docker

```bash
# イメージビルド（本番依存のみ）
docker build -t fastapi-rss-agent:local .

# コンテナ起動（実推論時は AWS 認証情報も環境変数またはプロファイルで渡す）
docker run --rm -p 8000:8000 --env-file .env fastapi-rss-agent:local
```

### 3. API Usage

```bash
# ヘルスチェック
curl [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

# RSS 要約リクエスト（prompt または message を指定）
curl -X POST [http://127.0.0.1:8000/invocations](http://127.0.0.1:8000/invocations) \
  -H "Content-Type: application/json" \
  -d '{"prompt": "[https://aws.amazon.com/jp/blogs/news/feed/](https://aws.amazon.com/jp/blogs/news/feed/) の最新記事を3件要約してください。"}'
```

---

## Quality Checks & Testing

```bash
# Lint & Format チェック
uv run ruff check .
uv run ruff format --check .

# 静的型チェック (strict)
uv run mypy src

# 単体テスト + カバレッジ計測 (AWS 認証・外部通信不要)
uv run pytest -m "not integration"

# 実 Bedrock / RSS を使う結合テスト（任意・要 AWS 認証情報）
RUN_INTEGRATION_TESTS=1 uv run pytest -m integration
```

---

## Related Articles

- [FastAPI × Strands Agents で作る LLM RSS 要約 API の設計と実践知見 (Zenn)](https://zenn.dev/atsupi/articles/63849471d489ec)
