from __future__ import annotations

import json
import os
import random
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional
from urllib import error, parse, request


DEFAULT_BASE_URL = "https://edge.qiwi.com"
DEFAULT_RUB_CURRENCY = "643"
DEFAULT_P2P_TERMS_ID = "99"


class QiwiApiError(RuntimeError):
    pass


def _required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(f"Не задана переменная окружения {name}")
    return value


def _build_url(base_url: str, path: str, params: Optional[Dict[str, Any]] = None) -> str:
    url = f"{base_url.rstrip('/')}/{path.lstrip('/')}"
    if params:
        query = parse.urlencode(params, doseq=True)
        url = f"{url}?{query}"
    return url


def _json_request(
    method: str,
    url: str,
    token: str,
    payload: Optional[Dict[str, Any]] = None,
    timeout: int = 20,
) -> tuple[int, Dict[str, str], Any]:
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
    }
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    req = request.Request(url=url, data=data, headers=headers, method=method.upper())

    try:
        with request.urlopen(req, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            return response.status, dict(response.headers.items()), json.loads(body) if body else None
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8")
        try:
            parsed = json.loads(body) if body else None
        except json.JSONDecodeError:
            parsed = body
        raise QiwiApiError(f"HTTP {exc.code} при запросе {method} {url}: {parsed}") from exc
    except error.URLError as exc:
        raise QiwiApiError(f"Ошибка сети для {method} {url}: {exc.reason}") from exc


@dataclass(slots=True)
class QiwiClient:
    token: str
    wallet_id: str
    base_url: str = DEFAULT_BASE_URL
    p2p_receiver: Optional[str] = None

    @classmethod
    def from_env(cls) -> "QiwiClient":
        token = _required_env("QIWI_TOKEN")
        wallet_id = _required_env("QIWI_WALLET_ID")
        base_url = os.getenv("QIWI_BASE_URL", DEFAULT_BASE_URL).strip() or DEFAULT_BASE_URL
        p2p_receiver = os.getenv("QIWI_P2P_RECEIVER", "").strip() or f"+{wallet_id}"
        return cls(token=token, wallet_id=wallet_id, base_url=base_url, p2p_receiver=p2p_receiver)

    def get_profile(self) -> tuple[int, Dict[str, str], Any]:
        url = _build_url(
            self.base_url,
            "/person-profile/v1/profile/current",
            {
                "authInfoEnabled": "true",
                "contractInfoEnabled": "true",
                "userInfoEnabled": "true",
            },
        )
        return _json_request("GET", url, self.token)

    def get_wallet_accounts(self, alias: str = "qw_wallet_rub", timeout_ms: int = 1000) -> tuple[int, Dict[str, str], Any]:
        url = _build_url(
            self.base_url,
            f"/funding-sources/v2/persons/{self.wallet_id}/accounts",
            {
                "alias": alias,
                "timeout": timeout_ms,
            },
        )
        return _json_request("GET", url, self.token)

    def create_payment(self, amount: float = 1.0, receiver: Optional[str] = None, comment: str = "Тестовый платеж") -> tuple[int, Dict[str, str], Any]:
        payment_id = str(int(time.time() * 1000)) + str(random.randint(100, 999))
        payload = {
            "id": payment_id,
            "sum": {
                "amount": amount,
                "currency": DEFAULT_RUB_CURRENCY,
            },
            "paymentMethod": {
                "type": "Account",
                "accountId": DEFAULT_RUB_CURRENCY,
            },
            "comment": comment,
            "fields": {
                "account": receiver or self.p2p_receiver or f"+{self.wallet_id}",
            },
        }
        url = _build_url(self.base_url, f"/sinap/api/v2/terms/{DEFAULT_P2P_TERMS_ID}/payments")
        return _json_request("POST", url, self.token, payload=payload)

    def get_transaction(self, transaction_id: str | int) -> tuple[int, Dict[str, str], Any]:
        url = _build_url(
            self.base_url,
            f"/payment-history/v2/transactions/{transaction_id}",
            {"type": "OUT"},
        )
        return _json_request("GET", url, self.token)

    def wait_for_transaction_status(
        self,
        transaction_id: str | int,
        *,
        attempts: int = 10,
        pause_seconds: float = 3.0,
    ) -> Any:
        last_body = None
        for _ in range(attempts):
            _, _, last_body = self.get_transaction(transaction_id)
            if isinstance(last_body, dict) and last_body.get("status") in {"SUCCESS", "ERROR"}:
                return last_body
            time.sleep(pause_seconds)
        return last_body
