# Редакционная команда habrforever.com

Мультиагентный редакционный конвейер на нативных агентах OpenCode v2
(`.opencode/agents/*.md`) с контролем параллелизма через SQLite-контроллер
(`scripts/editorial_state.py`).

## Агенты (8 ролей)

| Роль | Файл | Права | Слот |
|---|---|---|---|
| Orchestrator | `.opencode/agents/orchestrator.md` | coordination: state-скрипты, чтение; НЕ правит контент | управляет всеми |
| Researcher | `.opencode/agents/researcher.md` | webfetch + отчёты `.editorial/reports/**` | да |
| Writer | `.opencode/agents/writer.md` | edit/write ТОЛЬКО `articles_2026/*/draft.md` | да |
| Senior Editor | `.opencode/agents/senior-editor.md` | edit/write draft.md + отчёты | да |
| Fact Checker | `.opencode/agents/fact-checker.md` | read-only + отчёты; webfetch | да (параллельно с SEO) |
| SEO Specialist | `.opencode/agents/seo-specialist.md` | read-only + отчёты | да (параллельно с FC) |
| Publisher | `.opencode/agents/publisher.md` | article_2026.md + build-скрипты; deploy запрещён | да, стадия последовательная |
| QA Verifier | `.opencode/agents/qa-verifier.md` | read-only + отчёты; build-скрипты | да |

Плюс уже существовавший `editor.md` (приёмка по редполитике) — оставлен
без изменений как последний рубеж перед публикацией (`/editor-review <ID>`).

Модель всех агентов: `rate-cloud/glm-5.3` (сохранена из существующей конфигурации).

## Workflow (стадии)

```
RESEARCH → EDITORIAL_APPROVAL → WRITING → EDITING → FACT_CHECK
→ SEO_REVIEW → FINAL_APPROVAL → PUBLISHING → QA_VERIFICATION → COMPLETED
```

Стадии ведёт ТОЛЬКО orchestrator (или агент, держащий слот задачи).
Возврат на предыдущую стадию = доработка (максимум 2 ревизии на стадию,
затем FAILED и доклад человеку).

## Политика параллелизма

- **Активных слотов: максимум 3** (нормальная работа).
- **Всего слотов: максимум 4** (абсолютный потолок; 4-й = резерв).
- Резервный слот выдаётся ТОЛЬКО через `acquire --emergency` — для разблокировки
  заклинившего конвейера; в обычной работе не используется.
- Слота нет → задача ставится в очередь (`queue`), оркестратор возвращает её
  через `recover`, когда слот освободился.
- Параллельно разрешено: RESEARCH разных статей; FACT_CHECK + SEO_REVIEW
  одной статьи (оба read-only). WRITING/EDITING/PUBLISHING — строго последовательно.

## Запуск

```bash
cd /Users/artem/vpn/habrforever.com

# 1) инициализировать состояние (один раз)
python3 scripts/editorial_state.py init

# 2) запустить OpenCode в корне проекта; работа через сабагентов:
#    «оркестратор: запусти статью по теме X из GAP_ANALYSIS_2026.md»
opencode
```

Оркестратор сам вызывает специалистов как сабагентов (researcher → writer →
senior-editor → fact-checker + seo-specialist → publisher → qa-verifier).
Именованный вызов одного специалиста словами: «прогони приёмку статьи 2000012
агентом editor» или «агент writer: напиши draft для 2000012 по брифу …».

## Мониторинг

```bash
python3 scripts/editorial_state.py status    # слоты, очередь, статьи, события
python3 scripts/editorial_state.py slots     # только активные слоты
python3 scripts/editorial_state.py events --tail 20
python3 scripts/editorial_state.py list --stage PUBLISHING
```

Пример вывода `status`:

```
SLOTS: 2 / 4 (normal limit 3, reserved 1)
ACTIVE:
  - researcher: task 2000012
  - seo-specialist: task 2999999
QUEUED:
  - fact-checker: task 2999999
ARTICLES:
  - 2000012: stage=WRITING agent=writer approval=pending rev=0 err=0 qa=- url=-
```

## Остановка

Все агенты — дочерние процессы OpenCode-сессии: остановка сессии
(Ctrl-C / закрытие) останавливает их. Слоты, не отпущенные агентами,
освобождаются автоматически через 15 минут без heartbeat
(`recover` освобождает их немедленно). Аварийный останов:

```bash
python3 scripts/editorial_state.py slots        # кто держит слоты
python3 scripts/editorial_state.py release --agent <ROLE> --id <TASK_ID>
```

## Владение файлами

- `articles_2026/<ID>/draft.md` — writer (создание), senior-editor (правки).
  Одновременная правка исключена per-article lock'ом:
  `file-lock --id <ID> --owner <ROLE>` / `file-unlock`.
- `.editorial/reports/<ID>/*.md` — отчёты специалистов (research_brief,
  editor_report, fact_check_report, seo_report, qa_final).
- `articles_2026/<ID>/article_2026.md` — создаёт ТОЛЬКО publisher,
  при `approval=approved`.
- Деплой (`npm run deploy`, rsync на прод) выполняет только человек.

## Публикация (защита)

Publisher перед началом проверяет `approval` в state DB: pending/rejected
= отказ работать. Approval ставится человеком (или оркестратором после явного
подтверждения человека) через:

```bash
python3 scripts/editorial_state.py approve --id <ID> --approval approved
```

Дальше publisher: draft → article_2026.md → `python3 site/build_content.py`
→ `npm run build`. Публикация в прод — `npm run deploy` — вне агентов.

Одобрение технически защищено: команда `approve --approval approved`
выполняется только с переменной окружения `EDITORIAL_HUMAN_TOKEN`
(ожидаемое значение задаётся оператором в `EDITORIAL_HUMAN_EXPECTED`).
Без токена команда возвращает rc=9 — агенты физически не могут
одобрить публикацию сами:

```bash
EDITORIAL_HUMAN_TOKEN=<секрет> python3 scripts/editorial_state.py approve --id <ID> --approval approved
```

## Восстановление

Прерванная сессия/краш агента: слот остаётся в таблице slots, через 15 минут
считается протухшим. `python3 scripts/editorial_state.py recover` освобождает
протухшие слоты и поднимает задачи из очереди. Задача остаётся на своей стадии —
продолжайте с неё, не повторяя завершённые стадии. Состояние хранится в
`.editorial/state.sqlite` (WAL) — переживает рестарты OpenCode/OMO.

## Добавление нового агента

1. Создай `.opencode/agents/<role>.md` по образцу существующих:
   frontmatter (description, mode: subagent, model: rate-cloud/glm-5.3,
   permissions по least-privilege) + системный промпт.
2. Встрой в промпт протокол слотов (acquire/heartbeat/release, rc6=очередь)
   и правило per-article lock, если агент пишет в файл статьи.
3. Добавь роль в orchestrator.md (делегирование) и в этот README.
4. Проверь права: у агента не должно быть write на чужие ресурсы.

## Известные ограничения

- OpenCode v2 не имеет глобальной настройки параллелизма — лимит 3+1
  обеспечивается контроллером `editorial_state.py` и обязательным протоколом
  в промптах агентов; соблюдение зависит от оркестратора.
- oh-my-opencode-плагин несовместим с OpenCode v2 (см. EDITOR_README.md) —
  поэтому нативные markdown-агенты + собственный контроллер.
- Репозиторий не является git-репозиторием; «подготовка изменений для Git»
  не применяется. При инициализации git — publisher'у можно добавить
  `git add articles_2026/<ID>` в permission'ы.
- Тестовые статьи (id 2999xxx) работают в песочнице `.editorial/test-sandbox/`
  и тестовой БД (`EDITORIAL_STATE_DB=...`), не попадая на сайт.
