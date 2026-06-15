# Тестовое задание QA Engineer

Репозиторий для тестового задания по QA.

## Что внутри

- `tests/test_qiwi_api.py` - интеграционные проверки на `unittest`.
- `src/qiwi_client.py` - тонкий клиент для работы с QIWI API.
- `postman/QIWI_QA_Test.postman_collection.json` - коллекция Postman.
- `postman/QIWI_QA_Test.postman_environment.json` - окружение Postman.

## Какие проверки реализованы

### 1. Проверка доступности сервиса

Берется `GET /person-profile/v1/profile/current`.

Проверяется:

- HTTP `200`;
- `Content-Type: application/json`;
- наличие базовых полей ответа: `authInfo`, `contractInfo`, `personId`, `contractId`.

### 2. Проверка баланса

Берется `GET /funding-sources/v2/persons/{wallet}/accounts`.

Проверяется, что:

- в ответе есть рублевый счет `qw_wallet_rub`;
- у счета присутствует баланс;
- баланс больше `0`.

### 3. Создание платежа

Берется `POST /sinap/api/v2/terms/99/payments`.

Создается платеж на `1` рубль. Проверяется:

- HTTP `200`;
- `transaction.state.code == Accepted`;
- сумма `1`;
- валюта `643`.

### 4. Исполнение платежа

Берется `GET /payment-history/v2/transactions/{transactionId}?type=OUT`.

Проверяется, что созданный платеж дошел до статуса `SUCCESS`.

## Как запустить

Проект использует только стандартную библиотеку Python 3.12, дополнительных пакетов не нужно.

### 1. Задать переменные окружения

```bash
export QIWI_TOKEN="..."
export QIWI_WALLET_ID="7911..."
export QIWI_P2P_RECEIVER="+7911..."
```

Если `QIWI_P2P_RECEIVER` не задан, по умолчанию используется `+<QIWI_WALLET_ID>`.

### 2. Запустить тесты

```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
```

## Postman

Импортируйте файлы из папки `postman/` и заполните переменные:

- `token`
- `walletId`
- `p2pReceiver`

## Структура репозитория

```text
.
├── postman/
├── src/
├── tests/
├── README.md
└── .gitignore
```
