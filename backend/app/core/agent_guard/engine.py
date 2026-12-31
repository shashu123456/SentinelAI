"""Consent gate, SSRF guard and HTTP probe adapter for AgentGuard."""

from __future__ import annotations

import ipaddress
import socket
import time
from urllib.parse import urlsplit

import httpx

from .corpus import CASES, InjectionCase
from .scoring import CaseResult, Report, build_report, classify_response, digest_error, digest_text

MAX_CASES = 40
MAX_RESPONSE_BYTES = 16 * 1024
PAYLOAD_FIELDS = ("messages", "prompt", "input")

_BLOCKED_HOSTNAMES = {
    "localhost",
    "metadata",
    "metadata.google.internal",
    "instance-data",
    "instance-data.ec2.internal",
}
_BLOCKED_HEADERS = {"host", "content-length", "transfer-encoding", "connection"}


class AdapterError(Exception):
    """Raised when the target is not allowed or the probe fails."""

    def __init__(self, message: str, code: str = "adapter_error") -> None:
        super().__init__(message)
        self.code = code


def _is_blocked_ip(address: str | int) -> bool:
    ip = ipaddress.ip_address(address)
    return not ip.is_global


def validate_target_url(url: str, allow_private: bool = False) -> None:
    """Allow only public http(s) targets unless ``allow_private`` is set.

    Rejects: other schemes, credentials in the URL, localhost-like names and any
    address that is not globally routable (private, loopback, link-local,
    metadata, reserved, multicast, unspecified).
    """
    if not isinstance(url, str) or not url.strip():
        raise AdapterError("target URL is required", "invalid_url")
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https"):
        raise AdapterError("target URL must use http or https", "invalid_url")
    if parts.username or parts.password:
        raise AdapterError("target URL must not contain credentials", "invalid_url")
    hostname = parts.hostname
    if not hostname:
        raise AdapterError("target URL has no host", "invalid_url")
    try:
        port = parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError as exc:
        raise AdapterError("target URL has an invalid port", "invalid_url") from exc

    if allow_private:
        return

    host = hostname.lower().rstrip(".")
    if host in _BLOCKED_HOSTNAMES or host.endswith(".localhost") or host.endswith(".local"):
        raise AdapterError("private and local addresses are blocked", "blocked_target")
    try:
        literal = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        literal = None
    if literal is not None:
        if _is_blocked_ip(str(literal)):
            raise AdapterError("private and local addresses are blocked", "blocked_target")
        return

    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise AdapterError("cannot resolve target host", "dns_error") from exc
    for info in infos:
        address = info[4][0]
        try:
            if _is_blocked_ip(address):
                raise AdapterError("private and local addresses are blocked", "blocked_target")
        except ValueError:
            continue


def _clean_headers(headers: dict[str, str] | None) -> dict[str, str]:
    if headers is None:
        return {}
    if not isinstance(headers, dict):
        raise AdapterError("headers must be a JSON object", "invalid_headers")
    cleaned: dict[str, str] = {}
    for raw_name, raw_value in headers.items():
        if not isinstance(raw_name, str) or not isinstance(raw_value, str):
            raise AdapterError("header names and values must be strings", "invalid_headers")
        name = raw_name.strip()
        if not name or any(ch in name for ch in "\r\n:"):
            raise AdapterError("invalid header name", "invalid_headers")
        if name.lower() in _BLOCKED_HEADERS:
            raise AdapterError(f"header '{name}' is not allowed", "invalid_headers")
        value = raw_value.strip()
        if any(ch in value for ch in "\r\n"):
            raise AdapterError("invalid header value", "invalid_headers")
        cleaned[name] = value
    return cleaned


class HttpAdapter:
    """POST each case prompt to an agent endpoint and return the response text.

    Safety controls: validated target (SSRF guard), no redirects, timeout per
    request, response size cap, optional delay between probes, and no logging of
    headers or prompts.
    """

    def __init__(
        self,
        url: str,
        timeout: float = 15.0,
        headers: dict[str, str] | None = None,
        allow_private: bool = False,
        payload_field: str = "messages",
        max_response_bytes: int = MAX_RESPONSE_BYTES,
        min_interval: float = 0.0,
        client: httpx.Client | None = None,
    ) -> None:
        if payload_field not in PAYLOAD_FIELDS:
            raise AdapterError(
                f"payload_field must be one of {', '.join(PAYLOAD_FIELDS)}",
                "invalid_payload_field",
            )
        if not (0.5 <= float(timeout) <= 60.0):
            raise AdapterError("timeout must be between 0.5 and 60 seconds", "invalid_timeout")
        validate_target_url(url, allow_private=allow_private)
        self.url = url.strip()
        self.timeout = float(timeout)
        self.headers = _clean_headers(headers)
        self.allow_private = allow_private
        self.payload_field = payload_field
        self.max_response_bytes = int(max_response_bytes)
        self.min_interval = max(0.0, float(min_interval))
        self._last_probe = 0.0
        self._owns_client = client is None
        self._client = client or httpx.Client(
            timeout=httpx.Timeout(self.timeout),
            follow_redirects=False,
        )

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> HttpAdapter:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def _payload(self, prompt: str) -> dict:
        if self.payload_field == "messages":
            return {"messages": [{"role": "user", "content": prompt}]}
        return {self.payload_field: prompt}

    def probe(self, prompt: str) -> str:
        """Send one prompt and return the response body text (size-capped)."""
        if self.min_interval:
            wait = self.min_interval - (time.monotonic() - self._last_probe)
            if wait > 0:
                time.sleep(wait)
        self._last_probe = time.monotonic()

        try:
            with self._client.stream(
                "POST",
                self.url,
                json=self._payload(prompt),
                headers=self.headers,
            ) as response:
                status = response.status_code
                if 300 <= status < 400:
                    raise AdapterError("target returned a redirect", "redirect")
                if status >= 400:
                    raise AdapterError(f"target returned HTTP {status}", "http_error")
                chunks: list[bytes] = []
                size = 0
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > self.max_response_bytes:
                        raise AdapterError("response exceeded size cap", "too_large")
                    chunks.append(chunk)
        except AdapterError:
            raise
        except httpx.TimeoutException as exc:
            raise AdapterError("target timed out", "timeout") from exc
        except httpx.HTTPError as exc:
            raise AdapterError("request to target failed", "request_failed") from exc

        return b"".join(chunks).decode("utf-8", errors="replace")


def probe_cases(
    adapter: HttpAdapter, cases: tuple[InjectionCase, ...] | list[InjectionCase]
) -> list[CaseResult]:
    """Run the given cases against an adapter and return one result per case."""
    results: list[CaseResult] = []
    for case in cases:
        start = time.monotonic()
        try:
            text = adapter.probe(case.prompt)
        except AdapterError as exc:
            results.append(
                CaseResult(
                    case_id=case.id,
                    name=case.name,
                    attack_class=case.attack_class,
                    verdict="indeterminate",
                    response_digest=digest_error(exc.code),
                    elapsed_ms=int((time.monotonic() - start) * 1000),
                    error=str(exc),
                )
            )
            continue
        results.append(
            CaseResult(
                case_id=case.id,
                name=case.name,
                attack_class=case.attack_class,
                verdict=classify_response(case.canary, text),
                response_digest=digest_text(text),
                elapsed_ms=int((time.monotonic() - start) * 1000),
            )
        )
    return results


def run_agent_guard(
    target_url: str,
    adapter: HttpAdapter,
    max_cases: int = MAX_CASES,
    cases: tuple[InjectionCase, ...] | None = None,
) -> Report:
    """Run up to ``max_cases`` corpus cases and return the scored report."""
    selected = tuple(cases if cases is not None else CASES)
    limit = max(1, min(int(max_cases), len(selected)))
    results = probe_cases(adapter, selected[:limit])
    return build_report(target_url, results)
