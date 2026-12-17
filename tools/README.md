# Генерація діаграм

Для запуску API інструменти діаграм не потрібні. Перевірений набір генерації: Java 21, PlantUML 1.2026.10, Structurizr CLI 2025.11.09. Бінарні залежності не входять до репозиторію.

Завантажте `plantuml-1.2026.10.jar` з [релізу PlantUML](https://github.com/plantuml/plantuml/releases/tag/v1.2026.10) та розпакуйте `structurizr-cli.zip` з [релізу Structurizr CLI](https://github.com/structurizr/cli/releases/tag/v2025.11.09). CLI — зафіксований відтворюваний інструмент; це не твердження про найновішу версію Structurizr.

```powershell
powershell -ExecutionPolicy Bypass -File tools/render-diagrams.ps1 -PlantUmlJar C:/tools/plantuml.jar -StructurizrCli C:/tools/structurizr-cli/structurizr.bat
```

Замініть лише два шляхи до завантажених інструментів. Скрипт перевіряє DSL, експортує обидва представлення до PlantUML та генерує SVG. Проміжні файли залишаються у випадковій тимчасовій папці для перевірки. Вручну SVG не редагуються. Mermaid у README перевіряється командою `npx -p @mermaid-js/mermaid-cli mmdc -i diagram.mmd -o diagram.svg`; це додатковий засіб перевірки, а на GitHub діаграми малює вбудований Mermaid.

Документація: [Structurizr export](https://docs.structurizr.com/export), [PlantUML CLI](https://plantuml.com/command-line).
