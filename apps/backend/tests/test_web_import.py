from unittest.mock import MagicMock, patch

import pytest

from sourcethread.web_import import ImportProblem, fetch_page, page_url


def test_html_snapshot_uses_final_url_and_visible_text() -> None:
    redirect = MagicMock(status=302, headers={"Location": "/guide"})
    page = MagicMock(status=200, headers={"Content-Type": "text/html; charset=utf-8"})
    page.read.return_value = b"<head><title>Hidden</title></head><p>A &amp; B</p><p>Next</p>"
    with (
        patch(
            "sourcethread.web_import.socket.getaddrinfo",
            return_value=[(0, 0, 0, "", ("8.8.8.8", 0))],
        ),
        patch("sourcethread.web_import.urllib3.HTTPSConnectionPool") as pool,
    ):
        pool.return_value.urlopen.side_effect = [redirect, page]
        assert fetch_page("https://example.org/") == ("https://example.org/guide", "A & B\nNext")
        assert pool.call_count == 2
        assert pool.call_args.kwargs["assert_hostname"] == "example.org"


def test_destination_checked_before_network_connection() -> None:
    with pytest.raises(ImportProblem):
        page_url("file:///guide.txt")
    with (
        patch(
            "sourcethread.web_import.socket.getaddrinfo",
            return_value=[(0, 0, 0, "", ("127.0.0.1", 0))],
        ),
        patch("sourcethread.web_import.urllib3.HTTPSConnectionPool") as pool,
        pytest.raises(ImportProblem),
    ):
        fetch_page("https://example.org/")
    pool.assert_not_called()
