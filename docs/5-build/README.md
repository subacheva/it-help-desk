# Лабораторна 5 — Build and Check

Реалізовано UC1 Submit Ticket: HTTP-запит → перевірка правил → атомарний запис Ticket і outbox у SQLite → відповідь. Додаткові операції assign/resolve/confirm/cancel демонструють повний життєвий цикл.

| Файл | Призначення | Модель |
|---|---|---|
| [src/api.py](../../src/api.py) | HTTP-маршрути й помилки | UC1, Sequence, API у C4 |
| [src/tickets.py](../../src/tickets.py) | submit_ticket, change_ticket, next_state | BR-1…BR-7, State Machine |
| [src/db.py](../../src/db.py) | Схема, FK, CHECK, demo data | ERD і mapping |
| [tests/test_helpdesk.py](../../tests/test_helpdesk.py) | 26 автоматизованих тестів | TC1–TC9, матриця подій |
| [tools/smoke_check.py](../../tools/smoke_check.py) | Запуск окремих процесів і перевірка після перезапуску | UC1 та стійкість |

## How to Run — Windows PowerShell

Потрібен Python **3.10 або новіший**. Перевірено Python **3.14.7** у Windows. Сторонніх залежностей програми немає, `pip install` не потрібний. Git потрібний лише для клонування. Усі команди нижче виконуються з кореня репозиторію; використовуйте нову базу для відтворення номера Ticket = 1.

```powershell
git clone https://github.com/subacheva/it-help-desk.git
cd it-help-desk
py -3 --version
py -3 src/api.py
```

API створює `helpdesk.db` у поточній папці, слухає лише `127.0.0.1:8000`. Зупинка — Ctrl+C, повторний запуск тією самою командою з тієї самої папки зберігає дані. Demo Employee 1 і 2 та SupportEngineer 1 і 2 вигадані. ITService 1 (Company VPN) приймає звернення; 2 (Retired Build Server) — ні. Якщо launcher `py` не встановлений, усюди використовуйте `python` замість `py -3`.

В іншому PowerShell:

```powershell
py -3 -m unittest discover -s tests -v
```

Фактичний результат: **26 tests, OK**. Повний протокол чистої копії — [clean-copy-tests.txt](../evidence/clean-copy-tests.txt); протокол HTTP та нового процесу — [http-smoke.json](../evidence/http-smoke.json). Час у JSON — UTC; локальна дата перевірки 18.12.2026, Europe/Kiev.

### Успішний запит

Використовуємо .NET WebClient, щоб показати також HTTP-тіло відмови у Windows PowerShell 5.1. Він створюється лише в терміналі прикладу; програма написана на Python.

```powershell
$client = New-Object System.Net.WebClient
$client.Headers['Content-Type'] = 'application/json'
$body = '{"employeeId":1,"serviceId":1,"subject":"VPN unavailable","description":"VPN connection fails from the office laptop."}'
$client.UploadString('http://127.0.0.1:8000/tickets', $body)
```

Фактична HTTP-відповідь — **201 Created**:

```json
{
  "id": 1,
  "employeeId": 1,
  "serviceId": 1,
  "engineerId": null,
  "subject": "VPN unavailable",
  "description": "VPN connection fails from the office laptop.",
  "submittedAt": "2026-12-17T23:13:40.852860+00:00",
  "status": "Submitted",
  "resolution": null
}
```

Час створення та номер у новому запуску можуть відрізнятися. Код HTTP і JSON вище отримано під час перевірки HTTP, а не вигадано. Окремо приклади PowerShell перевіряються протоколом [powershell-requests.txt](../evidence/powershell-requests.txt).

### Відхилений запит

```powershell
$body = '{"employeeId":1,"serviceId":2,"subject":"VPN unavailable","description":"VPN connection fails from the office laptop."}'
$client.Headers['Content-Type'] = 'application/json'
try {
    $client.UploadString('http://127.0.0.1:8000/tickets', $body)
} catch [System.Net.WebException] {
    $response = $_.Exception.Response
    [int]$response.StatusCode
    $reader = New-Object System.IO.StreamReader($response.GetResponseStream())
    $reader.ReadToEnd()
    $reader.Dispose()
    $response.Dispose()
}
$client.Dispose()
```

Фактично: **409 Conflict**, `{"error":"ITService is not accepting tickets"}`. Порожня тема: 400, `{"error":"Subject must contain 1-120 characters after trimming"}`. Після успіху та обох відмов у базі рівно один Ticket і один outbox. Зовнішня пошта не викликається; pending outbox — свідома симуляція.

Після перезапуску API:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/tickets/1
```

### Інші операції

`GET /services` повертає каталог. `GET /tickets/{id}` — збережений Ticket. `POST /tickets/{id}/assign`, `/resolve`, `/confirm`, `/cancel` приймають `actorId`; resolve також приймає `resolution`. Для assign/resolve actorId позначає SupportEngineer, для confirm/cancel — Employee. Приклад тіла resolve: `{"actorId":1,"resolution":"Reset VPN configuration"}`. Це вибір демонстраційної особи, **не автентифікація**.

## State Machine у коді

Єдина таблиця допустимих переходів у [src/tickets.py](../../src/tickets.py), а всі guards централізовані в `next_state` цього ж файлу:

```python
TRANSITIONS = {
    ('Submitted', 'assign'): 'InProgress',
    ('InProgress', 'resolve'): 'Resolved',
    ('Resolved', 'confirm'): 'Closed',
    ('Submitted', 'cancel'): 'Cancelled',
    ('InProgress', 'cancel'): 'Cancelled',
}
```

`next_state` відхиляє відсутню пару з 409, відсутнього інженера з 404, неправильного виконавця з 403 і порожнє вирішення з 400. `change_ticket` застосовує ефекти та зміну стану під BEGIN IMMEDIATE. Створення Submitted — початкова подія submit, а не перехід між уже наявними станами. Тести незалежно задають усі 5 дозволених і 15 заборонених пар, перевіряють guards та відсутність змін при відмові.

## Code Against the Models

Цю початкову таблицю склав AI. Власної початкової таблиці студентки та окремих рішень щодо кожного рядка ще немає; це процедурна невідповідність с.65 методички. Технічні висновки нижче перевірено за фактичними файлами та тестами, але не видано за самостійну роботу студентки.

| # | In the models | In the code | Verdict | Decision |
|---|---|---|---|---|
| 1 | Лаб.1 UC1 кроки 2–5: перевірка, Submitted, outbox, результат | src/tickets.py `submit_ticket`; src/api.py POST /tickets; test_TC1 | convergence | Зберегти: HTTP 201 та обидва записи перевірені |
| 2 | Лаб.1 2a, BR-5: межі теми/опису | `clean_text`; `test_TC2_invalid_text_does_not_write`, `test_text_boundaries_and_trimming` | convergence | Зберегти: 400, жодного нового Ticket/outbox |
| 3 | Лаб.1 2b, BR-1: сервіс не приймає звернення | `submit_ticket` перевіряє accepting_tickets; HTTP-тест 409 | convergence | Зберегти: відмова до INSERT |
| 4 | Лаб.2 ERD: 5 предметних таблиць та outbox, PK/FK/nullable | src/db.py SCHEMA; `test_schema_constraints_and_foreign_keys` | convergence | Зберегти: FK увімкнено для кожного connect; optional engineer_id відповідає 0..1 |
| 5 | Лаб.2 mapping: submittedAt → submitted_at, enum → CHECK | `serialize`, SCHEMA status CHECK; HTTP JSON submittedAt | convergence | Зберегти: snake_case усередині БД, camelCase у Ticket API |
| 6 | Лаб.3 матриця: п’ять переходів і решта reject | `TRANSITIONS`, `next_state`; StateMachineTests | convergence | Зберегти: перевірено 5 дозволених та 15 заборонених пар |
| 7 | Лаб.3 guard assigned engineer / requester; BR-2…BR-4 | `next_state`, `change_ticket`; TC4, TC6, TC7 та тести чужого виконавця | convergence | Зберегти: відмова не змінює стан і resolution |
| 8 | Лаб.3 F2: Cancelled × resolve = reject | `change_ticket` перечитує стан у транзакції; TC5 | convergence | Зберегти: застаріле вирішення не воскресить скасоване звернення |
| 9 | Лаб.4 ADR-001, Лаб.1 4b: Ticket та outbox атомарні | `transaction`, два INSERT у submit_ticket; TC9 та HTTP 503 | convergence | Зберегти: збій другого INSERT відкочує перший |
| 10 | Лаб.4 контейнер Web App; Лаб.3 учасник Web App | HTML/JavaScript клієнт відсутній; PowerShell і тести викликають API | absence | Прийнято як межу навчального вертикального зрізу; модель цільової системи збережено. Користувачу потрібен термінал |
| 11 | Лаб.4 API → Email Service SMTP; Лаб.3 opt доставки й sent_at | outbox створюється, sent_at залишається NULL; SMTP/dispatcher відсутні | absence | Прийнято як дозволену симуляцію. Реальні листи не надсилаються; для експлуатації потрібні dispatcher, повтори й моніторинг |
| 12 | Лаб.1 precondition: Employee ідентифікований | API довіряє employeeId/actorId; справжнього входу немає | absence | Прийнято лише для лабораторної; перевірка власника не доводить особу. Перед реальним використанням потрібна автентифікація |
| 13 | Лаб.3 Sequence моделює лише Submit Ticket | API додатково має GET /services, GET Ticket та чотири події життєвого циклу | divergence | Прийнято: додаткові маршрути випливають із інших цілей і State Machine; одна sequence не повинна моделювати всю систему |

Тут «прийнято» означає технічне рішення AI у межах делегованої реалізації, а не вигадане окреме рішення студентки.

**Висновок.** Код і моделі узгоджені щодо даних, правил подання й переходів станів; атомарність та збереження після нового процесу підтверджені перевірками. Web App, справжня ідентифікація й SMTP-доставка залишаються явними межами реалізації, а не видаляються з моделей. Студентці потрібно самостійно опрацювати таблицю й моделі для виконання процедурних вимог методички та захисту.

[AI log](../ai-log.md)
