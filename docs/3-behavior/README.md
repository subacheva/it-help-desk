# Лабораторна 3 — Behavior

## Sequence Diagram — UC1 Submit Ticket

```mermaid
sequenceDiagram
    actor Employee
    participant Web as Web App
    participant API
    participant DB as Database
    participant Mail as Email Service
    Note over Employee,Web: Каталог ITService з Category уже доступний (передумова)
    Employee->>Web: Submit Ticket(service, subject, description)
    Web->>API: POST /tickets
    alt 2a — invalid subject or description
        API-->>Web: 400 with validation error
        Web-->>Employee: Explain correction, return to step 1
    else valid text
        API->>DB: BEGIN IMMEDIATE, read Employee and ITService
        DB-->>API: Rows or missing record
        alt 2c — Employee or ITService missing
            API->>DB: ROLLBACK
            DB-->>API: Rolled back
            API-->>Web: 404 with reason
            Web-->>Employee: Explain failure
        else 2b — acceptingTickets is false
            API->>DB: ROLLBACK
            DB-->>API: Rolled back
            API-->>Web: 409 with reason
            Web-->>Employee: Explain refusal
        else allowed
            API->>DB: INSERT Ticket Submitted, INSERT outbox, COMMIT
            alt 4b — storage failure
                DB-->>API: Failure, transaction rolled back
                API-->>Web: 503, no Ticket created
                Web-->>Employee: Explain retry
            else saved
                DB-->>API: Committed Ticket and notification
                API-->>Web: 201 with Ticket
                Web-->>Employee: Show number and Submitted
            end
        end
    end
    Note over API,Mail: Після успішного commit, поза запитом: цільова інтеграція
    opt pending notification exists
        API->>Mail: Deliver notification
        alt 4a — Email Service unavailable
            Mail-->>API: Delivery failed, keep pending outbox
        else delivered
            Mail-->>API: Accepted
            API->>DB: Mark outbox sent_at
            DB-->>API: Saved
        end
    end
```

Web App, API, Database — контейнери лабораторної 4; Email Service — зовнішня система. У лабораторній 5 Web App замінюється термінальним клієнтом, а останній opt не реалізований: outbox є явною симуляцією доставки. Це absence, а не обіцянка фактичного надсилання. Кожен синхронний запит має відповідь у кожній гілці. API не викликає Email Service до commit.

| Use case | Повідомлення |
|---|---|
| Крок 1 | Submit Ticket → POST /tickets |
| Крок 2 | Перевірка тексту, BEGIN IMMEDIATE і читання Employee/ITService |
| 2a | Перша гілка alt, 400, повернення до кроку 1 |
| 2b | ROLLBACK, 409, завершення |
| 2c | ROLLBACK, 404, завершення |
| Кроки 3–4 | INSERT Ticket та outbox, COMMIT |
| 4b | Помилка запису, rollback, 503 |
| Крок 5 | 201, показ номера та стану |
| 4a | Пізніший opt: відмова доставки залишає outbox pending |

## State Machine — Ticket

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Submitted : submit / queue notification
    Submitted --> InProgress : assign [engineer exists] / set engineer
    InProgress --> Resolved : resolve [assigned engineer and nonempty resolution] / store resolution
    Resolved --> Closed : confirm [requester]
    Submitted --> Cancelled : cancel [requester]
    InProgress --> Cancelled : cancel [requester]
    Closed --> [*] : lifecycle complete
    Cancelled --> [*] : lifecycle complete
```

П’ять станів точно відповідають TicketStatus. `requester` означає автора Ticket; `assigned engineer` — призначеного SupportEngineer. `lifecycle complete` — позначення завершення, не API-подія та не зміна поля status. Submit створює новий об’єкт, тому його немає в матриці подій наявного Ticket. Усі стани досяжні; Submitted має assign/cancel, InProgress — resolve/cancel, Resolved — confirm. Повторне відкриття не входить у вимоги.

## State-event table

Відсутні переходи означають reject (409), а не ignore. Неправильний виконавець дозволеної події отримує 403. Усі перелічені події можуть надійти навіть із застарілого клієнта, тому n/a не використовується.

Спочатку перевіряється, чи дозволена пара стан–подія, потім — її guard. Тому повторний assign для InProgress повертає 409 навіть тоді, коли переданий інженер не існує. Жодна відмова не змінює стан, виконавця або опис вирішення.

| Причина відмови | Код | Приклад |
|---|---|---|
| Подія заборонена в поточному стані | 409 | resolve для Cancelled |
| Виконавець не має права на дозволену подію | 403 | confirm для Resolved від іншого Employee |
| Порожній опис вирішення | 400 | resolve для InProgress від призначеного інженера без resolution |
| Інженера не існує | 404 | assign для Submitted з невідомим SupportEngineer |

| State / Event | assign | resolve | confirm | cancel |
|---|---|---|---|---|
| Submitted | → InProgress [engineer exists] / set engineer; else reject | reject | reject | → Cancelled [requester]; else reject |
| InProgress | reject | → Resolved [assigned engineer and nonempty resolution] / store resolution; else reject | reject | → Cancelled [requester]; else reject |
| Resolved | reject | reject | → Closed [requester]; else reject | reject |
| Closed | reject | reject | reject | reject |
| Cancelled | reject | reject | reject | reject |

## Findings

| ID | Клітинка / місце | Реально виявлено | Рішення та зміна |
|---|---|---|---|
| F1 | Submitted × assign; діаграма цілей початкової чернетки | Чернетка мала InProgress і Resolve Ticket, але не визначала, як потрапити до InProgress або хто стає виконавцем. | Додано assign з guard engineer exists, ефект set engineer, BR-4 та optional зв’язок SupportEngineer–Ticket. |
| F2 | Cancelled × resolve | Запит інженера може надійти після скасування автором. | Reject; change_ticket перечитує стан після BEGIN IMMEDIATE. Додано явну клітинку reject і TC5; це аналіз можливого сценарію, не вигаданий виробничий інцидент. |

### Тестові сценарії

| ID | Дії | Очікування |
|---|---|---|
| TC1 | submit до доступного сервісу | Submitted та одне pending outbox |
| TC2 | submit із порожньою темою | 400, без записів |
| TC3 | submit до недоступного сервісу | 409, без записів |
| TC4 | submit → assign → resolve → confirm автором | Closed; resolution збережено |
| TC5 | submit → assign → cancel автором → resolve | resolve відхилено; Cancelled не змінюється |
| TC6 | submit → assign → resolve із порожнім resolution | Відмова, залишається InProgress |
| TC7 | submit → assign → resolve → confirm іншою Employee | 403, залишається Resolved |
| TC8 | submit, зупинка та запуск API, GET Ticket | Ті самі збережені дані |
| TC9 | submit з примусовим збоєм INSERT outbox | Вся транзакція відкочується |
| TC10 | submit → assign інженером 1 → повторний assign інженером 2 | 409; InProgress і перший призначений інженер зберігаються |
| TC11 | submit → assign невідомим інженером | 404; залишається Submitted без призначення |
| TC12 | submit → assign інженером 1 → resolve інженером 2 | 403; InProgress і resolution не змінюються |

### Порядок конкурентних подій

BEGIN IMMEDIATE серіалізує операції запису. Перевірка стану відбувається після отримання блокування, тому застарілий стан клієнта не визначає результат.

| Початковий стан | Першою завершилась | Наступна подія | Результат |
|---|---|---|---|
| InProgress | cancel → Cancelled | resolve | 409; залишається Cancelled |
| InProgress | resolve → Resolved | cancel | 409; залишається Resolved, автор може виконати confirm |
| Submitted | assign → InProgress | повторний assign | 409; призначення не перезаписується |

Це очікування моделі для різного порядку подій, а не твердження про проведений навантажувальний тест. TC10–TC12 деталізують уже наявні правила й не додають нових переходів.

| Уточнений сценарій | Наявна автоматизована перевірка в tests/test_helpdesk.py |
|---|---|
| TC10 | test_two_connections_cannot_assign_same_ticket_twice |
| TC11 | test_unknown_engineer_assignment_keeps_submitted |
| TC12 | test_only_assigned_engineer_can_resolve |

[AI log](../ai-log.md)
