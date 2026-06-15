from __future__ import annotations

import os
import unittest

from src.qiwi_client import QiwiApiError, QiwiClient


class QiwiApiIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        missing = [name for name in ("QIWI_TOKEN", "QIWI_WALLET_ID") if not os.getenv(name)]
        if missing:
            raise unittest.SkipTest(
                "Интеграционные проверки пропущены: не заданы переменные окружения "
                + ", ".join(missing)
            )

        cls.client = QiwiClient.from_env()
        cls._created_payment_id = None

    def _ensure_created_payment(self) -> str:
        if self.__class__._created_payment_id:
            return self.__class__._created_payment_id

        status, _, body = self.client.create_payment(amount=1)
        self.assertEqual(status, 200)
        self.assertIsInstance(body, dict)
        self.assertEqual(body["transaction"]["state"]["code"], "Accepted")

        self.__class__._created_payment_id = body["transaction"]["id"]
        return self.__class__._created_payment_id

    def test_01_service_availability(self) -> None:
        status, headers, body = self.client.get_profile()

        self.assertEqual(status, 200)
        self.assertIn("application/json", headers.get("Content-Type", headers.get("content-type", "")))
        self.assertIsInstance(body, dict)
        self.assertIn("authInfo", body)
        self.assertIn("contractInfo", body)
        self.assertIn("personId", body["authInfo"])
        self.assertIn("contractId", body["contractInfo"])
        self.assertIsInstance(body["contractInfo"].get("identificationInfo"), list)

    def test_02_balance_is_positive(self) -> None:
        status, _, body = self.client.get_wallet_accounts()

        self.assertEqual(status, 200)
        self.assertIsInstance(body, dict)
        self.assertIn("accounts", body)
        self.assertIsInstance(body["accounts"], list)

        rub_account = next((item for item in body["accounts"] if item.get("alias") == "qw_wallet_rub"), None)
        self.assertIsNotNone(rub_account, "В ответе должен быть рублевый счет qw_wallet_rub")
        self.assertTrue(rub_account["hasBalance"])
        self.assertIsNotNone(rub_account["balance"])
        self.assertGreater(float(rub_account["balance"]["amount"]), 0)

    def test_03_create_payment_one_ruble(self) -> None:
        status, _, body = self.client.create_payment(amount=1)

        self.assertEqual(status, 200)
        self.assertIsInstance(body, dict)
        self.assertIn("transaction", body)
        self.assertEqual(body["terms"], "99")
        self.assertEqual(body["sum"]["amount"], 1)
        self.assertEqual(body["sum"]["currency"], "643")
        self.assertEqual(body["transaction"]["state"]["code"], "Accepted")

        self.__class__._created_payment_id = body["transaction"]["id"]

    def test_04_payment_execution(self) -> None:
        payment_id = self._ensure_created_payment()

        try:
            body = self.client.wait_for_transaction_status(payment_id)
        except QiwiApiError as exc:
            self.fail(f"Не удалось проверить исполнение платежа: {exc}")

        self.assertIsInstance(body, dict)
        self.assertEqual(str(body["txnId"]), str(self.__class__._created_payment_id))
        self.assertEqual(body["sum"]["amount"], 1)
        self.assertEqual(body["sum"]["currency"], 643)
        self.assertIn(body["status"], {"SUCCESS", "WAITING", "ERROR"})

        if body["status"] == "ERROR":
            self.fail(
                f"Платеж не исполнился: errorCode={body.get('errorCode')}, error={body.get('error')}"
            )

        self.assertEqual(body["status"], "SUCCESS")


if __name__ == "__main__":
    unittest.main(verbosity=2)
