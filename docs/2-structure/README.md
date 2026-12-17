# Лабораторна 2 — Structure and Data

## Предметна модель

```mermaid
classDiagram
    direction LR
    class Employee {
        name
        email
    }
    class SupportEngineer {
        name
        email
    }
    class Category {
        name
    }
    class ITService {
        name
        acceptingTickets
    }
    class Ticket {
        subject
        description
        submittedAt
        status : TicketStatus
        resolution
    }
    class TicketStatus {
        <<enumeration>>
        Submitted
        InProgress
        Resolved
        Closed
        Cancelled
    }
    Employee "1" -- "0..*" Ticket : submits
    SupportEngineer "0..1" -- "0..*" Ticket : handles
    ITService "1" -- "0..*" Ticket : receives
    Category "1" -- "0..*" ITService : groups
    Ticket ..> TicketStatus
```

- Один Employee подає 0 або більше Ticket; кожен Ticket має рівно одного автора Employee.
- Один SupportEngineer обробляє 0 або більше Ticket; один Ticket має 0 або 1 призначеного SupportEngineer. Після скасування призначення зберігається для історії.
- Один ITService отримує 0 або більше Ticket; кожен Ticket стосується рівно одного ITService.
- Одна Category групує 0 або більше ITService; кожен ITService належить рівно одній Category.

`resolution` необов’язковий до вирішення. Атрибутів id/FK у концептуальних класах немає. Composition не застосована: звернення повинні залишатися в історії; видалення людини або сервісу не повинно автоматично видаляти звернення. Наслідування не потрібне. Статичні кратності не виражають залежність обов’язковості призначення та resolution від стану — це BR-2 і BR-4.

## ERD

```mermaid
erDiagram
    employees ||--o{ tickets : submits
    support_engineers |o--o{ tickets : handles
    it_services ||--o{ tickets : receives
    categories ||--o{ it_services : groups
    employees {
        integer id PK
        text name
        text email UK
    }
    support_engineers {
        integer id PK
        text name
        text email UK
    }
    categories {
        integer id PK
        text name UK
    }
    it_services {
        integer id PK
        integer category_id FK
        text name UK
        integer accepting_tickets
    }
    tickets {
        integer id PK
        integer employee_id FK
        integer service_id FK
        integer engineer_id FK
        text subject
        text description
        text submitted_at
        text status
        text resolution
    }
    outbox {
        integer id PK
        text recipient
        text subject
        text created_at
        text sent_at
    }
```

`outbox` — технічна таблиця повідомлень, а не предметний клас; її наявність обґрунтовує ADR-001. Вона не має предметної асоціації. `engineer_id`, `resolution`, `sent_at` допускають NULL; інші звичайні поля — NOT NULL. Для accepting_tickets SQLite використовує INTEGER 0/1; дати — ISO 8601 UTC у TEXT. Зв’язків many-to-many у цій системі немає, тому проміжні таблиці не потрібні. Похідних значень не зберігаємо.

## Class Diagram → ERD

| У класах | У ERD | Правило перетворення |
|---|---|---|
| Employee, SupportEngineer, Category, ITService, Ticket | employees, support_engineers, categories, it_services, tickets | Кожен клас стає таблицею; множина, snake_case |
| Немає предметного id | id PK у кожній таблиці | Технічний ключ додається на рівні зберігання |
| Employee 1 — 0..* Ticket | tickets.employee_id NOT NULL FK | FK на стороні many, NOT NULL задає обов’язкового автора |
| SupportEngineer 0..1 — 0..* Ticket | tickets.engineer_id nullable FK | Optional one-to-many: NULL означає відсутність призначення |
| ITService 1 — 0..* Ticket | tickets.service_id NOT NULL FK | FK на стороні звернення; service_id — коротке позначення ITService |
| Category 1 — 0..* ITService | it_services.category_id NOT NULL FK | Кожен сервіс має одну категорію |
| submittedAt; acceptingTickets | submitted_at; accepting_tickets | camelCase переходить у snake_case |
| Ticket.status : TicketStatus | tickets.status TEXT + CHECK | Enumeration — обмежений набір текстових значень |
| resolution | nullable TEXT | Відсутність вирішення до події resolve |
| email, назви Category і ITService | UNIQUE | Унікальність у межах відповідної таблиці |
| Немає предметного класу листа | outbox | Технічне зберігання для ADR-001; це свідоме доповнення фізичної моделі |

### Правила понад PK/FK

BR-1 вимагає перевіряти accepting_tickets у `src/tickets.py:submit_ticket` у транзакції `BEGIN IMMEDIATE`: FK перевіряє існування сервісу, але не його доступність. BR-2 перевіряється `next_state` і CHECK для resolution у `src/db.py`; BR-3/BR-4/BR-6 — у `change_ticket`, оскільки ключі не знають поточного виконавця. BR-5 — у `clean_text` та CHECK схеми. BR-7 — транзакція, яка включає обидва INSERT.

Перевірено конкретні ситуації: Employee може мати два звернення; Ticket без сервісу неможливий; Submitted без інженера можливий; InProgress без інженера відхиляється CHECK і сервісом переходів.

[AI log](../ai-log.md)
