# src/tools/rss.py
import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import feedparser
import httpx
from strands import tool

from src.config import get_settings

ALLOWED_SCHEMES = frozenset({"http", "https"})
MAX_REDIRECTS = 3


def validate_public_url(url: str) -> None:
    """URLのスキームと解決先IPを検証し、内部ネットワークやローカル参照を拒否する。"""
    parsed = urlparse(url)
    if parsed.scheme not in ALLOWED_SCHEMES or not parsed.hostname:
        msg = f"許可されていないURL形式です: {url}"
        raise ValueError(msg)

    try:
        addr_infos = socket.getaddrinfo(
            parsed.hostname,
            None,
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror as exc:
        msg = f"ホスト名を解決できませんでした: {parsed.hostname}"
        raise ValueError(msg) from exc

    if not addr_infos:
        msg = f"解決先のIPアドレスが見つかりませんでした: {parsed.hostname}"
        raise ValueError(msg)

    for addr_info in addr_infos:
        raw_ip = addr_info[4][0]
        if not isinstance(raw_ip, str):
            continue
        ip_obj = ipaddress.ip_address(raw_ip)
        is_unsafe = (
            not ip_obj.is_global
            or ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
            or ip_obj.is_multicast
        )
        if is_unsafe:
            msg = f"内部・予約済みIPへのアクセスは禁止されています: {raw_ip}"
            raise ValueError(msg)


def fetch_feed_bytes(
    url: str,
    timeout_sec: float,
    *,
    transport: httpx.BaseTransport | None = None,
) -> bytes:
    """リダイレクト先も都度検証しながらフィード本文を取得する。"""
    current_url = url
    with httpx.Client(
        timeout=timeout_sec,
        follow_redirects=False,
        transport=transport,
    ) as client:
        for _ in range(MAX_REDIRECTS + 1):
            validate_public_url(current_url)
            response = client.get(current_url)
            if response.is_redirect and "location" in response.headers:
                current_url = urljoin(current_url, response.headers["location"])
                continue
            response.raise_for_status()
            return response.content
    msg = f"リダイレクト回数が上限を超えました: {url}"
    raise ValueError(msg)


@tool
def fetch_rss_feed(url: str, limit: int = 5) -> str:
    """指定されたURLのRSS/Atomフィードを取得し、最新のエントリ一覧を返します。"""
    settings = get_settings()
    clamped_limit = max(1, min(limit, settings.max_feed_entries))

    try:
        raw_content = fetch_feed_bytes(url, timeout_sec=settings.request_timeout_sec)
    except (ValueError, httpx.HTTPError) as exc:
        return f"エラー: RSSフィードの取得に失敗しました ({exc})"

    feed = feedparser.parse(raw_content)
    if feed.bozo and not feed.entries:
        return f"エラー: RSSフィードの解析に失敗しました (URL: {url})"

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
