# Підсумковий аудит — 18.12.2026

Це технічна перевірка, не виставлення оцінки. Повторно прочитано чеклісти й критерії PDF на с.18, 29–30, 39–40, 52–53, 65–66. Всі 16 оцінюваних пунктів разом мають максимум 100 балів, але набраний бал визначає викладач.

## Критерії оцінювання

| ID | Максимум | Файли / місце | Результат технічної перевірки |
|---|---:|---|---|
| 1.1 Repository and system description | 3 | [README](../README.md), docs/ | Структура starter; ПІБ і група; опис із 4 речень; ролі, UC1, 5 станів, пошта; 7 правил; усі посилання. Репозиторій Public |
| 1.2 Use Case Diagram | 9 | [PlantUML](1-requirements/use-case-diagram.puml), [SVG](1-requirements/use-case-diagram.svg), [сторінка](1-requirements/README.md) | Справжня генерація й візуальна перевірка: межа IT Help Desk, 2 людини зліва, пошта справа, 5 цілей Verb + Noun, асоціації; без include/extend та технічних псевдоцілей |
| 1.3 Use Case Specification | 8 | [Лаб.1](1-requirements/README.md) | Актори, primary actor, user goal, передумова й результат; 5 кроків; 5 пронумерованих extensions із причиною, реакцією та завершенням/поверненням; ім’я UC1 узгоджене |
| 2.1 Class Diagram | 10 | [Лаб.2](2-structure/README.md) | 5 предметних класів з атрибутами, без id/FK; усі 4 асоціації з іменами й двома кратностями, пояснення в обидва боки; enum з 5 станів; без необґрунтованого composition/inheritance |
| 2.2 ERD | 8 | [Лаб.2](2-structure/README.md), [SCHEMA](../src/db.py) | Кожен клас має таблицю, PK і типи; FK на стороні many, engineer_id nullable; 6 таблиць разом із технічним outbox. M:N немає; похідні атрибути не збережені |
| 2.3 Mapping | 2 | [Лаб.2](2-structure/README.md) | 11 змістовних рядків; правила PK, FK, enum, nullable, назв та outbox; BR-1 понад ключі з місцем забезпечення submit_ticket |
| 3.1 Sequence Diagram | 8 | [Лаб.3](3-behavior/README.md) | UC1, людина та 3 внутрішні учасники, пошта; порядок кроків, відповіді для синхронних повідомлень, alt/opt, всі extensions і mapping. 4 Mermaid-блоки лабораторних 2–3 успішно згенеровані CLI |
| 3.2 State Machine | 7 | [Лаб.3](3-behavior/README.md) | Початкова подія, 5 станів як enum, події й guards; 5 предметних переходів; усі стани досяжні, всі нетермінальні мають вихід; Closed/Cancelled завершуються |
| 3.3 State-event table and finding | 5 | [Лаб.3](3-behavior/README.md) | Матриця 5×4 без порожніх клітинок; 5 дозволених і 15 reject; guards і effects узгоджені; F1 показує реальну прогалину початкової AI-чернетки й доданий assign; F2 та TC1–TC9 |
| 4.1 System Context | 6 | [DSL](4-architecture/workspace.dsl), [SVG](4-architecture/context.svg), [Лаб.4](4-architecture/README.md) | validate успішний; актори як у Лаб.1, система одним блоком, зовнішня пошта; описи елементів і підписи зв’язків; SVG із DSL |
| 4.2 Container view | 9 | [DSL](4-architecture/workspace.dsl), [SVG](4-architecture/containers.svg), [Лаб.4](4-architecture/README.md) | Той самий DSL; Web App/API/Database з технологіями й відповідальністю; таблиця; усі внутрішні учасники Sequence мають контейнери й потрібні зв’язки. При візуальному огляді виправлено колір заголовка Boundary у DSL і повторно згенеровано SVG |
| 4.3 ADR-001 | 5 | [Лаб.4](4-architecture/README.md) | Title, Status, Context, Decision, Consequences; переваги, недоліки, технічні альтернативи; рішення видно в outbox, Sequence та транзакції коду |
| 5.1 Main use case works | 8 | [API](../src/api.py), [правила](../src/tickets.py), [схема](../src/db.py), [HTTP evidence](evidence/http-smoke.json) | HTTP 201 → Ticket і outbox, 400/409/404 без записів; 503 при помилці сховища з rollback; окремий новий процес читає той самий Ticket; BR-1…BR-7 |
| 5.2 State Machine in one place | 4 | [next_state / TRANSITIONS](../src/tickets.py), [тести](../tests/test_helpdesk.py), [Лаб.5](5-build/README.md) | Централізовані переходи та guards; snippet із 7 рядків; тести всіх дозволених і заборонених пар та actor/guard перевірок |
| 5.3 How to Run | 2 | [Лаб.5](5-build/README.md), [PowerShell evidence](evidence/powershell-requests.txt), [чисті тести](evidence/clean-copy-tests.txt) | Python 3.10+, без пакетів; точні команди Windows; фактичні запит/відповідь 201 та 409; перевірено Python 3.14.7 і Windows PowerShell 5.1; чисте клонування, тести та перезапуск |
| 5.4 Code Against the Models | 6 | [Лаб.5](5-build/README.md) | 13 рядків з конкретними файлами/функціями, охоплено Лаб.1–4; convergence, divergence, absence; причини прийняття відмінностей; висновок із 3 речень. Таблицю склав AI, самостійна початкова таблиця студентки відсутня |

## Наскрізні перевірки

| Перевірка | Результат |
|---|---|
| Одна система в усіх лабораторних | IT Help Desk, UC1 Submit Ticket, Ticket; Support Engineer — роль, SupportEngineer — клас |
| Діаграми з коду | 3 SVG: PlantUML та Structurizr; 4 Mermaid-блоки: CLI 12.2.0. SVG вручну не редагувалися |
| Порожні шаблони | Демонстраційні назви та незаповнені маркери замінено; усі 5 README заповнені |
| Тести | 26 тестів, OK; покривають TC1–TC9, HTTP, guards, FK/CHECK, rollback і persistence |
| Windows-команди | Перевірено реальні WebClient-запити. Після виявлення втрати Content-Type між запитами README виправлено та приклад повторено |
| Чиста копія | Незалежний git clone без ігнорованих файлів; unittest і tools/smoke_check.py успішні, протоколи в evidence |
| Секрети та службові файли | У відстежуваних файлах немає баз, кешів, venv, node_modules, паролів чи токенів; .gitignore додано |
| AI log | П’ять фактичних секцій; AI-авторство, прийняття початкової основи, відсутність окремих рішень і процедурні прогалини зазначені |
| Історія Git | Реальні послідовні коміти, без зміни дат або вигаданого самостійного авторства |
| Доступ GitHub та Mermaid на GitHub | Анонімний Chromium відкрив корінь і всі 5 папок: HTTP 200, README присутні. Три SVG завантажені з ненульовим naturalWidth; усі 4 Mermaid відобразили SVG й текст моделей у GitHub iframe без помилок. Протокол: [github-check.json](evidence/github-check.json) |
| Здача через таблицю | Не виконана: HTTP 401. Готові значення у [submission.md](submission.md); дані інших студентів не змінені |
| Унікальність теми | Не встановлена через відсутність доступу до таблиці |
| Самостійна перша версія Лаб.1–4 | Не виконана: на прохання студентки чернетку й моделі створив AI; це не приховується |
| Самостійна таблиця перед AI-рев’ю Лаб.5 | Не виконана: таблицю створив AI |
| Вміння студентки пояснити роботу | Не підтверджено автоматично; підготовлено [пояснення](defense.md) та запитання для самоперевірки |

Технічні результати підготовлені до перегляду. Заявляти повну відповідність усім вимогам або гарантовані 100 балів неможливо через наведені процедурні й доступові обмеження.
