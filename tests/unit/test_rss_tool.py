# tests/unit/test_rss_tool.py
import socket

import httpx
import pytest

from src.tools.rss import fetch_feed_bytes, fetch_rss_feed, validate_public_url

SAMPLE_RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Test Tech Blog</title>
    <item>
      <title>Entry 1</title>
      <link>https://example.com/1</link>
      <pubDate>Mon, 28 Dec 2026 00:00:00 GMT</pubDate>
      <description>Summary of entry 1</description>
    </item>
    <item>
      <title>Entry 2</title>
      <link>https://example.com/2</link>
      <pubDate>Sun, 27 Dec 2026 00:00:00 GMT</pubDate>
      <description>Summary of entry 2</description>
    </item>
  </channel>
</rss>
"""

EMPTY_RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Empty Feed</title>
  </channel>
</rss>
"""


def _mock_dns_resolver(
    mapping: dict[str, str],
) -> object:
    def fake_getaddrinfo(
        host: str,
        *_args: object,
        **_kwargs: object,
    ) -> list[tuple[object, ...]]:
        if host not in mapping:
            raise socket.gaierror("name resolution failed")
        ip = mapping[host]
        family = socket.AF_INET6 if ":" in ip else socket.AF_INET
        return [(family, socket.SOCK_STREAM, 6, "", (ip, 0))]

    return fake_getaddrinfo


@pytest.mark.parametrize(
    ("bad_url", "resolved_ip"),
    [
        ("file:///etc/passwd", None),
        ("ftp://example.com/feed.xml", None),
        ("not-a-url", None),
        ("http://127.0.0.1/admin", "127.0.0.1"),
        ("http://169.254.169.254/latest/meta-data/", "169.254.169.254"),
        ("http://10.0.0.1/internal", "10.0.0.1"),
        ("http://192.168.1.1/feed", "192.168.1.1"),
        ("http://[::1]/feed", "::1"),
        ("https://unresolvable.invalid/feed", None),
    ],
)
def test_validate_public_url_rejects_unsafe_targets(
    bad_url: str,
    resolved_ip: str | None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dns_map: dict[str, str] = {}
    if resolved_ip is not None:
        host = bad_url.split("//", maxsplit=1)[1].split("/", maxsplit=1)[0].strip("[]")
        dns_map[host] = resolved_ip
    monkeypatch.setattr(socket, "getaddrinfo", _mock_dns_resolver(dns_map))

    with pytest.raises(ValueError):
        validate_public_url(bad_url)


def test_validate_public_url_allows_public_ip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        _mock_dns_resolver({"example.com": "93.184.216.34"}),
    )

    validate_public_url("https://example.com/feed.xml")


def test_fetch_feed_bytes_follows_safe_redirect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        _mock_dns_resolver({"example.com": "93.184.216.34"}),
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/old":
            return httpx.Response(302, headers={"location": "/new"})
        return httpx.Response(200, content=SAMPLE_RSS)

    transport = httpx.MockTransport(handler)
    content = fetch_feed_bytes(
        "https://example.com/old",
        timeout_sec=5.0,
        transport=transport,
    )
    assert content == SAMPLE_RSS


def test_fetch_feed_bytes_blocks_redirect_to_private_ip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        _mock_dns_resolver(
            {
                "public.example": "93.184.216.34",
                "169.254.169.254": "169.254.169.254",
            }
        ),
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            302,
            headers={"location": "http://169.254.169.254/latest/meta-data/"},
        )

    transport = httpx.MockTransport(handler)
    with pytest.raises(ValueError, match="禁止"):
        fetch_feed_bytes(
            "https://public.example/redirect",
            timeout_sec=5.0,
            transport=transport,
        )


def test_fetch_feed_bytes_rejects_too_many_redirects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        _mock_dns_resolver({"example.com": "93.184.216.34"}),
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://example.com/loop"})

    transport = httpx.MockTransport(handler)
    with pytest.raises(ValueError, match="上限"):
        fetch_feed_bytes(
            "https://example.com/loop",
            timeout_sec=5.0,
            transport=transport,
        )


def test_fetch_rss_feed_success_and_limit_clamping(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "src.tools.rss.fetch_feed_bytes",
        lambda _url, timeout_sec: SAMPLE_RSS,
    )

    output = fetch_rss_feed(url="https://example.com/feed.xml", limit=1)
    assert "【Test Tech Blog】最新1件:" in output
    assert "1. Entry 1" in output
    assert "Entry 2" not in output

    clamped_low = fetch_rss_feed(url="https://example.com/feed.xml", limit=0)
    assert "最新1件:" in clamped_low


def test_fetch_rss_feed_handles_empty_feed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "src.tools.rss.fetch_feed_bytes",
        lambda _url, timeout_sec: EMPTY_RSS,
    )

    output = fetch_rss_feed(url="https://example.com/empty.xml")
    assert output == "フィード内に記事が見つかりませんでした。"


def test_fetch_rss_feed_handles_malformed_xml(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "src.tools.rss.fetch_feed_bytes",
        lambda _url, timeout_sec: b"<not-valid-xml",
    )

    output = fetch_rss_feed(url="https://example.com/broken.xml")
    assert output.startswith("エラー: RSSフィードの解析に失敗しました")


def test_fetch_rss_feed_handles_http_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def raise_timeout(_url: str, timeout_sec: float) -> bytes:
        msg = "timed out"
        raise httpx.ReadTimeout(msg)

    monkeypatch.setattr("src.tools.rss.fetch_feed_bytes", raise_timeout)

    output = fetch_rss_feed(url="https://example.com/slow.xml")
    assert "エラー: RSSフィードの取得に失敗しました" in output
