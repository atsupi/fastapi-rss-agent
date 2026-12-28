import feedparser
from strands import tool

from src.config import get_settings


@tool
def fetch_rss_feed(url: str, limit: int = 5) -> str:
    """指定されたURLのRSS/Atomフィードを取得し、最新のエントリ一覧を返します。"""
    settings = get_settings()
    clamped_limit = max(1, min(limit, settings.max_feed_entries))

    feed = feedparser.parse(url)
    if feed.bozo and not feed.entries:
        return f"エラー: RSSフィードの取得に失敗しました (URL: {url})"

    entries = feed.entries[:clamped_limit]
    if not entries:
        return "フィード内に記事が見つかりませんでした。"

    feed_title = str(feed.feed.get("title", "RSS Feed"))
    results = [f"【{feed_title}】最新{len(entries)}件:\n"]
    for i, entry in enumerate(entries, 1):
        title = str(entry.get("title", "タイトルなし"))
        link = str(entry.get("link", "#"))
        published = str(entry.get("published", entry.get("updated", "日時不明")))
        summary = str(entry.get("summary", ""))[: settings.max_summary_chars]
        results.append(
            f"{i}. {title}\n"
            f"   - リンク: {link}\n"
            f"   - 公開日: {published}\n"
            f"   - 概要: {summary}...\n"
        )
    return "\n".join(results)
