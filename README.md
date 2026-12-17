# IT Help Desk

IT Help Desk — невелика система внутрішньої IT-підтримки компанії. Працівники подають звернення щодо IT-сервісів і відстежують їхній стан. Інженери підтримки беруть звернення в роботу та фіксують вирішення, яке підтверджує автор звернення. Система замінює розрізнені чати й листування, у яких звернення губляться, а відповідальність і результат залишаються незрозумілими.

| Характеристика | Значення |
|---|---|
| Студентка | Субачева Уляна Андріївна |
| Група | ІПЗ-33 |
| Спеціальність | Інженерія програмного забезпечення |
| GitHub | [subacheva](https://github.com/subacheva) |
| Людські ролі | Employee, Support Engineer |
| Головний use case | UC1 Submit Ticket |
| Життєвий цикл | Ticket: Submitted → InProgress → Resolved → Closed; Submitted або InProgress → Cancelled |
| Зовнішня система | Email Service; у лабораторній 5 симуляція через SQLite outbox |
| Реалізація | Python 3.10+, SQLite, стандартна бібліотека |

| Лабораторна | Результат |
|---|---|
| [1 — Requirements](docs/1-requirements/README.md) | Актори, цілі та специфікація Submit Ticket |
| [2 — Structure and Data](docs/2-structure/README.md) | Предметні класи, ERD, перетворення |
| [3 — Behavior](docs/3-behavior/README.md) | Послідовність, життєвий цикл, таблиця подій |
| [4 — Architecture](docs/4-architecture/README.md) | C4 Context, Containers, ADR-001 |
| [5 — Build and Check](docs/5-build/README.md) | API, SQLite, тести, порівняння з моделями |

[AI log](docs/ai-log.md) · [Походження чернетки](docs/initial-draft.md) · [Аудит](docs/verification.md) · [Пояснення для захисту](docs/defense.md) · [Посилання для здачі](docs/submission.md)

## Бізнес-правила

| ID | Правило |
|---|---|
| BR-1 | Submit Ticket дозволений лише для ITService, у якого acceptingTickets = true. |
| BR-2 | resolve переводить лише InProgress у Resolved; непорожній resolution обов’язковий. |
| BR-3 | confirm переводить лише Resolved у Closed; виконавець — Employee, який подав Ticket. |
| BR-4 | assign переводить Submitted у InProgress та призначає наявного SupportEngineer; resolve може виконати лише призначений інженер. |
| BR-5 | Тема після обрізання пробілів має 1–120 символів, опис — 1–2000; порушення відхиляється без запису Ticket або outbox. |
| BR-6 | cancel дозволений автору Ticket лише у Submitted або InProgress; Closed і Cancelled термінальні. |
| BR-7 | Ticket та повідомлення outbox створюються однією транзакцією: обидва або жодного. Збій Email Service не скасовує збереженого звернення. |

## Запуск у Windows PowerShell

З кореня репозиторію, Python 3.10+; сторонні Python-пакети не потрібні:

```powershell
py -3 src/api.py
```

В іншому терміналі:

```powershell
py -3 -m unittest discover -s tests -v
```

Якщо Python зареєстровано як `python`, замініть `py -3` на `python`. Повні приклади — у лабораторній 5. Це навчальна реалізація: ідентифікатори користувачів передаються клієнтом, автентифікація не реалізована.

## Академічний статус

Моделі й код підготовлені з прямою допомогою AI за проханням студентки; початкову AI-чернетку вона прийняла у розмові. Вимога методички про самостійну початкову версію лабораторних 1–4 не виконана. Початкову таблицю порівняння також готує AI; вона потребує власного опрацювання студенткою. Це відображено в AI log, тому максимальна оцінка не заявляється. Унікальність теми в таблиці викладача ще не підтверджена через відсутність доступу.
