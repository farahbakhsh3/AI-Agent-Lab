"""Safe model discovery for OpenAI-compatible provider endpoints."""
import ipaddress
import json
import socket
from urllib.parse import urlparse

import httpx


class ModelDiscoveryError(ValueError):
    """Raised when a provider model list cannot be retrieved safely."""


def validate_discovery_url(base_url: str) -> str:
    if not isinstance(base_url, str) or not base_url.strip():
        raise ModelDiscoveryError("Base URL را وارد کنید.")
    parsed = urlparse(base_url.strip())
    if parsed.scheme != "https" or not parsed.hostname:
        raise ModelDiscoveryError("آدرس Provider باید HTTPS و دارای hostname باشد.")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ModelDiscoveryError("Base URL نباید credential، query یا fragment داشته باشد.")
    if parsed.port not in (None, 443):
        raise ModelDiscoveryError("فقط پورت استاندارد HTTPS مجاز است.")
    host = parsed.hostname.rstrip(".").lower()
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".local", ".internal", ".localhost")):
        raise ModelDiscoveryError("آدرس‌های محلی مجاز نیستند.")
    try:
        addresses = {ipaddress.ip_address(host)}
    except ValueError:
        try:
            addresses = {ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
        except OSError as exc:
            raise ModelDiscoveryError("امکان resolve کردن hostname وجود ندارد.") from exc
    if not addresses or any(not address.is_global for address in addresses):
        raise ModelDiscoveryError("آدرس‌های خصوصی، محلی یا غیرعمومی مجاز نیستند.")
    return base_url.strip().rstrip("/")


def discover_openai_compatible_models(
    base_url: str, api_key: str = "", timeout_seconds: float = 15.0,
    client: httpx.Client | None = None,
) -> list[str]:
    safe_url = validate_discovery_url(base_url)
    if not isinstance(api_key, str) or len(api_key) > 4096:
        raise ModelDiscoveryError("کلید API نامعتبر است.")
    if not 1 <= timeout_seconds <= 30:
        raise ModelDiscoveryError("مهلت دریافت مدل باید بین ۱ تا ۳۰ ثانیه باشد.")
    headers = {"Accept": "application/json"}
    if api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"
    try:
        if client is not None:
            response = client.get(f"{safe_url}/models", headers=headers, timeout=timeout_seconds, follow_redirects=False)
        else:
            with httpx.Client(timeout=timeout_seconds, follow_redirects=False, trust_env=False) as session:
                response = session.get(f"{safe_url}/models", headers=headers)
    except httpx.TimeoutException as exc:
        raise ModelDiscoveryError("مهلت دریافت فهرست مدل‌ها تمام شد.") from exc
    except httpx.RequestError as exc:
        raise ModelDiscoveryError("اتصال به API برای دریافت مدل‌ها ناموفق بود.") from exc
    if response.is_redirect:
        raise ModelDiscoveryError("Redirect از طرف Provider پذیرفته نمی‌شود.")
    if response.status_code in (401, 403):
        raise ModelDiscoveryError("کلید API نامعتبر است یا اجازه مشاهده مدل‌ها را ندارد.")
    if response.status_code == 429:
        raise ModelDiscoveryError("محدودیت درخواست Provider برای دریافت مدل‌ها فعال شده است.")
    if response.is_error:
        raise ModelDiscoveryError(f"Provider فهرست مدل‌ها را نپذیرفت (HTTP {response.status_code}).")
    if len(response.content) > 1_000_000:
        raise ModelDiscoveryError("پاسخ فهرست مدل‌ها بیش از حد بزرگ است.")
    try:
        payload = response.json()
    except (ValueError, json.JSONDecodeError) as exc:
        raise ModelDiscoveryError("پاسخ Provider JSON معتبر نیست.") from exc
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list):
        raise ModelDiscoveryError("ساختار پاسخ با قالب استاندارد GET /models سازگار نیست.")
    models = sorted({item["id"].strip() for item in data
                     if isinstance(item, dict) and isinstance(item.get("id"), str)
                     and item["id"].strip() and len(item["id"].strip()) <= 200})
    if not models:
        raise ModelDiscoveryError("Provider هیچ مدل قابل استفاده‌ای برنگرداند.")
    if len(models) > 500:
        raise ModelDiscoveryError("تعداد مدل‌های برگشتی بیش از حد مجاز است.")
    return models
