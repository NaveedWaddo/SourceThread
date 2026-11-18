"""Fetch one bounded public page, checking and pinning each redirect destination."""

import ipaddress
import re
import socket
from email.message import Message
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit

import certifi
import urllib3

MAX_WEB_BYTES = 1024 * 1024


class ImportProblem(ValueError):
    """A source error suitable for display to its owner."""


def page_url(value: str) -> str:
    if (
        not value.isascii()
        or len(value) > 2048
        or "\\" in value
        or any(ord(char) <= 32 or ord(char) == 127 for char in value)
    ):
        raise ImportProblem("Enter an HTTP or HTTPS URL with an ASCII hostname and encoded path.")
    parts = urlsplit(value)
    host = parts.hostname or ""
    if (
        parts.scheme not in {"http", "https"}
        or parts.username is not None
        or parts.password is not None
        or parts.port not in {None, 443 if parts.scheme == "https" else 80}
        or not re.fullmatch(r"[a-z0-9.-]+", host)
        or "." not in host
        or host.endswith((".local", ".localhost", ".internal", "."))
    ):
        raise ImportProblem("Use a public HTTP or HTTPS page on its standard port.")
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        if not literal.is_global or literal.is_multicast:
            raise ImportProblem("Use a public web address.")
    return urlunsplit((parts.scheme, host, parts.path or "/", parts.query, ""))


class PageText(HTMLParser):
    hidden = {"script", "style", "noscript", "template", "head", "svg"}
    blocks = {
        "p",
        "article",
        "aside",
        "div",
        "section",
        "header",
        "footer",
        "tr",
        "li",
        "pre",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "br",
        "hr",
        "td",
        "th",
    }

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.hidden_tags: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.hidden:
            self.hidden_tags.append(tag)
        elif not self.hidden_tags and tag in self.blocks:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if self.hidden_tags:
            if self.hidden_tags[-1] == tag:
                self.hidden_tags.pop()
        elif tag in self.blocks:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.hidden_tags:
            self.parts.append(re.sub(r"\s+", " ", data))


def fetch_page(url: str) -> tuple[str, str]:
    for _ in range(4):
        url = page_url(url)
        parts = urlsplit(url)
        host = parts.hostname
        assert host is not None
        # Select a checked IPv4 address, then connect directly to it (no second DNS lookup).
        ips = [
            ipaddress.IPv4Address(str(a[4][0]))
            for a in socket.getaddrinfo(host, None, socket.AF_INET, socket.SOCK_STREAM)
        ]
        if not ips or any(not ip.is_global or ip.is_multicast or ip.is_reserved for ip in ips):
            raise ImportProblem("Use a publicly reachable page.")
        pool: urllib3.HTTPConnectionPool
        if parts.scheme == "https":
            pool = urllib3.HTTPSConnectionPool(
                str(ips[0]),
                server_hostname=host,
                assert_hostname=host,
                cert_reqs="CERT_REQUIRED",
                ca_certs=certifi.where(),
            )
        else:
            pool = urllib3.HTTPConnectionPool(str(ips[0]))
        with pool:
            response = pool.urlopen(
                "GET",
                urlunsplit(("", "", parts.path, parts.query, "")),
                headers={
                    "Host": host,
                    "Accept-Encoding": "identity",
                    "Accept": "text/html, text/plain",
                    "User-Agent": "SourceThread/1.0",
                },
                retries=False,
                redirect=False,
                preload_content=False,
                timeout=4.0,
            )
            try:
                if response.status in {301, 302, 303, 307, 308}:
                    location = response.headers.get("Location")
                    if not location:
                        raise ImportProblem("Page redirect has no destination.")
                    target = page_url(urljoin(url, location))
                    if parts.scheme == "https" and target.startswith("http:"):
                        raise ImportProblem("Page redirected to an insecure connection.")
                    url = target
                    continue
                media = Message()
                media["Content-Type"] = response.headers.get("Content-Type", "")
                mime = media.get_content_type()
                if (
                    response.status != 200
                    or not response.headers.get("Content-Type")
                    or mime not in {"text/plain", "text/html"}
                    or response.headers.get("Content-Encoding", "identity").lower() != "identity"
                ):
                    raise ImportProblem("The page must serve public HTML or plain text.")
                data = response.read(MAX_WEB_BYTES + 1, decode_content=False)
                if len(data) > MAX_WEB_BYTES:
                    raise ImportProblem("Web pages must be at most 1 MiB.")
            finally:
                response.close()
        body = data.decode(media.get_content_charset() or "utf-8-sig", errors="replace")
        if mime == "text/html":
            parser = PageText()
            parser.feed(body)
            parser.close()
            body = "\n".join(
                line.strip() for line in "".join(parser.parts).splitlines() if line.strip()
            )
        body = body.replace("\x00", "").strip()
        if not body or len(body.encode()) > MAX_WEB_BYTES:
            raise ImportProblem("The page must contain readable text within 1 MiB.")
        return url, body
    raise ImportProblem("The page redirected too many times.")
