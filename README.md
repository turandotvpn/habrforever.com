<div align="center">

<img src="assets/readme/hero.svg" alt="habrforever — архив, который не умирает" width="100%">

<br>

[![site](https://img.shields.io/badge/site-habrforever.com-f5a623?style=for-the-badge&labelColor=0a0a0f)](https://habrforever.com)
![python](https://img.shields.io/badge/python-3.12-43b580?style=for-the-badge&labelColor=0a0a0f&logo=python&logoColor=white)
![astro](https://img.shields.io/badge/astro-5.18-f0565b?style=for-the-badge&labelColor=0a0a0f&logo=astro&logoColor=white)
![lighthouse](https://img.shields.io/badge/lighthouse-100%2F100%2F100%2F100-f5a623?style=for-the-badge&labelColor=0a0a0f)
![docker](https://img.shields.io/badge/docker-compose-2496ED?style=for-the-badge&labelColor=0a0a0f&logo=docker&logoColor=white)
![sqlite](https://img.shields.io/badge/sqlite-state-003B57?style=for-the-badge&labelColor=0a0a0f&logo=sqlite&logoColor=white)

**Статьи, которые Habr скрыл, удалил или забыл, — возвращаются, актуализируются и работают.**

[🌐 Сайт](https://habrforever.com) · [🗺 План 2027](.editorial/PLAN_VPN_2027.md) · [🤖 Редакция](.opencode/agents/) · [⚙️ Скрипты](#-скрипты)

</div>

---

## 🧭 Зачем это

Хабр годами скрывал и удалял статьи про VPN, обход блокировок и сетевую свободу — по решениям судов, требованиям РКН и просто по «редакционной политике». Знания, на которые ссылались тысячи людей, исчезали из индексов: оставались 403-страницы, битые картинки и пустые комментарии.

**habrforever** возвращает этот корпус: находит снимки в Wayback, вытаскивает тексты и иллюстрации, а затем **переписывает каждую статью под 2026 год** — актуальный стек, рабочие команды, честное «что изменилось». Плюс ведёт собственный редакционный конвейер с агентами, факт-чекингом и QA, чтобы новые гайды были не хуже архивных.

> [!NOTE]
> Это не копипаста. Каждая архивная статья получает блок «актуализация 2026», проверенные команды и ссылки на первоисточник. Полный текст оригинала сохраняется в конце — без купюр, как в архиве.

---

## 📊 Корпус в цифрах

| Показатель | Значение |
| --- | --- |
| 🗂 **Реестр** | **116** статей: 81 жива, 34 скрыты (403), 1 восстановлена |
| 📚 **Опубликовано** | **127** статей — 110 архивных + 17 редакционных серии 2026 |
| ✍️ **Объём** | **269 335** слов (по разметке Markdown) |
| 🖼 **Иллюстрации** | **439** файлов, при сборке — WebP с width/height (CLS ≈ 0) |
| 🛠 **Bespoke** | **14** ручных ремейков, защищённых от перезаписи |
| ⚡ **Lighthouse** | **100 / 100 / 100 / 100** — LCP 0.76s, CLS 0.001, TBT 12ms |
| 📦 **Сборка** | **~42 МБ** статики + **128** OG-картинок 1200×630 |
| 🧪 **Конвейер** | **10** стадий, **9** ролей, состояние в SQLite |

### Тематика и возраст корпуса

<img src="assets/readme/topics.svg" alt="Тематика корпуса: 127 статей по 10 направлениям" width="100%">

<img src="assets/readme/years.svg" alt="Эра оригинала: распределение статей по годам первой публикации" width="100%">

---

## 🗺 Как это работает

Два независимых пути: **архивный** (реестр → выгрузка → актуализация) и **редакционный** (план → исследование → публикация). Оба сходятся в `articles_2026/`, из которого собирается сайт.

```mermaid
flowchart LR
    REG["Реестр<br/>116 статей"] --> EXT["extract_articles.py<br/>выгрузка + картинки"]
    CC["cc_search.py<br/>Common Crawl"] -. 6 пропавших .-> EXT
    EXT --> ORIG["articles/<br/>оригиналы + images"]
    ORIG --> RW["rewrite_2026.py<br/>актуализация 2026"]
    RW --> A26["articles_2026/<br/>127 статей"]
    A26 --> BC["build_content.py"]
    BC --> BUILD["Astro build"]
    OG["gen-og.mjs<br/>128 OG"] --> BUILD
    BUILD --> DIST["dist/ ~42 МБ"]
    DIST --> DEP["deploy.sh<br/>rsync → прод"]
```

**Ключевые свойства пайплайна:**

- 🔁 **Возобновляемость** — повторный запуск докачивает только недостающее; `Ctrl+C` сохраняет манифест.
- 🧱 **Ничего не теряется** — оригиналы (`articles/`) и актуализации (`articles_2026/`) лежат отдельно.
- 🛡 **Bespoke-защита** — id из `articles_2026/BESPOKE.txt` никогда не перезаписываются генератором.
- 📉 **Честные лимиты** — Wayback 5 запросов/мин, Habr 0.8с/запрос, картинки 0.3с.

---

## 🎬 Редакционный конвейер

Новые статьи (серия `2000001+`, план 2027) идут не «вручную», а по стадиям — с разделением ролей и обязательным human approval.

```mermaid
flowchart LR
    NEW([NEW]) --> R[RESEARCH]
    R --> EA[EDITORIAL_APPROVAL]
    EA --> W[WRITING]
    W --> E[EDITING]
    E --> F[FACT_CHECK]
    F --> S[SEO_REVIEW]
    S --> FA[FINAL_APPROVAL]
    FA --> P[PUBLISHING]
    P --> QA[QA_VERIFICATION]
    QA --> C([COMPLETED])

    classDef human fill:#3a2a14,stroke:#f5a623,color:#ffd28a;
    classDef pipe fill:#12241c,stroke:#43b580,color:#a7e8c8;
    class EA,FA human;
    class R,W,E,F,S,QA pipe;
```

| Стадия | Кто | Деливерабл |
| --- | --- | --- |
| `RESEARCH` | researcher | `research_brief.md` — источники, факты, риски |
| `EDITORIAL_APPROVAL` | orchestrator + человек | решение по брифу |
| `WRITING` | writer | `draft.md` по эталонному стилю серии |
| `EDITING` | senior-editor | структура, ясность, логика без потери фактов |
| `FACT_CHECK` | fact-checker | `fact_check_report.md` — независимая проверка |
| `SEO_REVIEW` | seo-specialist | `seo_report.md` — метаданные, каннибализация |
| `FINAL_APPROVAL` | **человек** | `approval=approved` в state DB |
| `PUBLISHING` | publisher | `article_2026.md` + сборка сайта |
| `QA_VERIFICATION` | qa-verifier | `qa_final.md` — финальная приёмка |

**Правила конвейера:**

- Состояние — **только** в SQLite (`.editorial/state.sqlite`), не в истории диалога.
- Одновременно активны **3 слота из 4** (1 резервный), каждый агент захватывает слот через `acquire`.
- Публикация в прод — **только человек**: `deploy.sh` и `rsync` агентам запрещены.
- Каждый переход валидируется CLI: `python3 scripts/editorial_state.py`.

---

## 🧱 Структура репозитория

```text
habrforever.com/
├── articles/                  # сырые выгрузки (gitignored, ~90 МБ)
├── articles_2026/             # публикуемый корпус: 127 статей + images/
│   ├── BESPOKE.txt            # id ручных ремейков — не перезаписывать
│   └── 2000001…/              # редакционная серия 2026
├── site/                      # Astro SSG: страницы, тема «архив», OG
│   ├── build_content.py       # articles_2026 → src/content/articles
│   ├── scripts/gen-og.mjs     # 128 OG-картинок через sharp
│   └── scripts/deploy.sh      # rsync с целью из .deploy.env
├── admin/                     # админка конвейера: stdlib HTTP + SQLite
├── .editorial/                # план 2027, runtime-состояние, отчёты
├── .opencode/agents/          # 9 ролей редакции (промпты и права)
├── scripts/editorial_state.py # CLI состояния конвейера
├── z-i-master/                # дампы реестра РКН (gitignored, ~260 МБ)
├── extract_articles.py …      # пайплайн выгрузки и актуализации
├── docker-compose.yml         # админка (порт 8090)
├── .gitignore                 # датасеты, логи, секреты — вне git
└── README.md
```

---

## ⚡ Быстрый старт

Нужны: **Python 3** (только stdlib, никаких `pip install`), **Node.js 22+**, опционально **Docker**.

```bash
# корпус → сайт
cd site
python3 build_content.py      # регенерация контента из articles_2026
npm ci
npm run build                 # gen-og (128 картинок) + Astro build
npm run preview               # локальный просмотр → http://localhost:4321

# деплой (только вручную; цель — в site/.deploy.env)
cp .deploy.env.example .deploy.env   # один раз, указать свой сервер
npm run deploy
```

### Сценарий А — продолжить выгрузку

```bash
python3 extract_articles.py 2>&1 | tee extract.log   # пропустит готовые
python3 rewrite_2026.py                              # актуализация нового
python3 -c "
import csv; from collections import Counter
rows = list(csv.DictReader(open('articles/manifest.csv', encoding='utf-8')))
print(dict(Counter(r['state'] for r in rows)))
"
```

### Сценарий Б — добавить статьи

```bash
# найти id удалённых статей через CDX (~2 мин)
python3 wayback_habr.py --keywords 'VPN,ВПН,WireGuard,Xray,Shadowsocks'
# дописать строку в habr_vpn_FINAL_registry.csv, затем:
python3 extract_articles.py --only 123456
python3 rewrite_2026.py --only 123456
cd site && python3 build_content.py && npm run deploy
```

### Сценарий В — проверить живость

```bash
python3 recheck_status.py          # → status.csv: 200 / 404 / 451
python3 recheck_status.py --only 869340
```

### Сценарий Г — ручной bespoke-ремейк

```bash
echo 869340 >> articles_2026/BESPOKE.txt
# правим articles_2026/869340/article_2026.md руками
python3 rewrite_2026.py            # остальное не тронется
```

### Сценарий Д — пропавшие в Common Crawl

```bash
python3 -u cc_search.py            # индексный API часто 504 — это норма
cat cc_found.json                  # ссылки на WARC-записи
```

---

## ⚙️ Скрипты

| Скрипт | Что делает | Пример |
| --- | --- | --- |
| `find_habr_links.py` | ссылки habr.com и зеркал в дампах `z-i` (CP1251, `;`) | `--all-habr` |
| `wayback_habr.py` | CDX-поиск удалённых, скачивание кэша, фильтр по VPN-ключам | `--keywords VPN,ВПН` |
| `extract_articles.py` | выгрузка статей + картинок; Wayback-фолбэк для 403 | `--only 555768` |
| `kb_2026.py` | база знаний 2026: темы, стек, команды, чек-листы | — |
| `rewrite_2026.py` | актуализация под 2026, защита bespoke, детект темы | `--include-original no` |
| `cc_search.py` | 7 форм URL по индексам CC 2020–2026 | `-u` (без буфера) |
| `recheck_status.py` | HEAD-проверка живости реестра | `--only 869340` |
| `scripts/editorial_state.py` | состояние конвейера: `create-task`, `acquire`, `set-stage`, `approve` | `status` |
| `site/build_content.py` | `articles_2026/` → контент Astro с локальными картинками | — |
| `site/scripts/gen-og.mjs` | OG-картинки 1200×630 через sharp/librsvg | — |
| `site/scripts/deploy.sh` | rsync-деплой, цель из `site/.deploy.env` | `npm run deploy` |
| `admin/app.py` | read-only админка: `/api/plan`, `/api/tasks`, `/api/summary` | `:8090` |

<details>
<summary>🏗 Внутренности <code>extract_articles.py</code> и <code>rewrite_2026.py</code></summary>

<br>

**Выгрузка (`extract_articles.py`)**

- `СКРЫТА (403)` → снимок из колонки `wayback_snapshot`; если пусто — CDX по 6 вариантам URL (`/ru/articles`, `/ru/post`, `habrahabr.ru/post`…).
- `ЖИВА` → habr.com напрямую, при ошибке — фолбэк в архив.
- HTML парсится в обоих форматах (новый и старый Хабр) → `original.md`, `original.html`, `images/`.
- Сжатые ответы Wayback (gzip/deflate) распаковываются; у живых статей берётся оригинал без ресайзера `/r/wNNN/`.
- Манифест `articles/manifest.csv` — единственный источник статусов.

**Актуализация (`rewrite_2026.py` + `kb_2026.py`)**

- Тема определяется по заголовку/телу; секции варьируются по id, чтобы статьи одной темы не были клонами.
- «Что изменилось» дополняется сканом устаревших упоминаний (Kebrum, PPTP, Ubuntu 16.04, python2…).
- Год публикации оценивается по id (хабр-айди последовательные), заголовок берётся из реестра.
- `articles_2026/BESPOKE.txt` — жёсткая защита ручных версий.

</details>

---

## 🚀 Сайт: качество и SEO

```text
Performance      ████████████████████  100
Accessibility    ████████████████████  100
Best Practices   ████████████████████  100
SEO              ████████████████████  100

LCP 0.76s · CLS 0.001 · TBT 12ms (mobile throttling)
```

- JSON-LD `@graph`: `Article` + `BreadcrumbList` + `WebSite (SearchAction)` + `Organization`, `isBasedOn` → Wayback.
- 128 уникальных OG-картинок, `og:image:*` и `twitter:card=summary_large_image` на каждой странице.
- Meta description из TL;DR + уникальный хвост — ноль дублей.
- Sitemap с lastmod, canonical везде совпадает, robots.txt без запретов.
- `www → не-www 301` и кэш-заголовки через `public/.htaccess` (mod_rewrite + mod_headers, без root).
- Самохостинг шрифтов, инлайн CSS, WebP + `loading=lazy`, чек-листы псевдоэлементом.
- Осталось: Google Search Console и Яндекс.Вебмастер.

---

## 🖥 Админка

Read-only панель конвейера: план, задачи, стадии, события. Никаких зависимостей, кроме stdlib.

```bash
docker compose up -d --build
# UI  → http://localhost:8090
# API → /api/health /api/summary /api/plan /api/tasks /api/statuses /api/events /api/articles
```

Переменные: `DATA_DIR`, `PLAN_FILE`, `STATE_DB`, `ARTICLES_DIR`, `DIST_DIR`. Порт `8090`, healthcheck каждые 30с.

---

## 🗓 Роадмап 2027

Редакционный план — **54 статьи + 20 дополнительных тем, 7 кластеров, 1 pillar**. Четыре категории причин (A/B/C/D) не смешиваются, статусы сервисов даны с уровнем уверенности.

1. **Волна 1** — фундамент и Tier 1 (10 статей).
2. **Волна 2** — соцсети, ИИ, разработка.
3. **Волна 3** — новости, развлечения, платежи.
4. **Фундамент** — `2000018` (карта протоколов), `2000019` (диагностика), `2000020` (белые списки).

Полный текст — [`.editorial/PLAN_VPN_2027.md`](.editorial/PLAN_VPN_2027.md).

---

## 🧾 Эксплуатация и ограничения

- **Wayback 5 запросов/мин** (скользящее окно 60с) — общий лимит для CDX и снимков, настраивается `--archive-rate`.
- Habr — пауза 0.8с, картинки Habrastorage — 0.3с.
- Выгрузка новой скрытой статьи: ~12–24с (CDX + снимок + картинки).
- archive.org капризничает (429, «Temporarily Offline», gzip) — всё покрыто ретраями.
- Индексный API Common Crawl регулярно отвечает 504 — `cc_search.py` это переживает.
- `matchType=prefix` не комбинируется с `*` в CDX — wildcard понимается сам.
- `Ctrl+C` в любом скрипте сохраняет накопленный отчёт/манифест.

## 🔐 Приватность

- `.gitignore` исключает датасеты (`z-i-master/`, `articles/`), логи, runtime-SQLite и **все** секреты.
- Адрес продакшена и логин живут только в `site/.deploy.env` — он в `.gitignore`; образец без данных — `.deploy.env.example`.
- Публикуются только тексты, иллюстрации и код; конфигурация инфраструктуры — нет.

---

## ⚖️ Дисклеймер

Проект — **некоммерческий архив и учебный справочник**. Тексты принадлежат их авторам и Habr; каждая статья содержит ссылку на первоисточник. Иллюстрации сохранены для атрибуции и контекста. По запросу правообладателя материал удаляется из публикации. Цель — сохранение знаний о сетевой свободе и приватности, а не перепубликация ради трафика.

<div align="center">

**habrforever.com** · архив, который не умирает

`python3` · `astro` · `sqlite` · `docker` · `sharp`

</div>

---

## Админка редакции (Docker, read-only)

Локальный пульт: план 2027, конвейер state-базы, готовые статьи и матрица
статусов сервисов. Ничего не пишет — монтирует данные только на чтение.

```bash
docker compose up --build -d
open http://localhost:8090
```

- план: `.editorial/PLAN_VPN_2027.md` (54 статьи + 33 дополнительные темы + 10 технических);
- конвейер: `.editorial/state.sqlite` (стадии, approval, QA, прод);
- статьи: `articles_2026/` (127 файлов `article_2026.md`);
- сервисы: 50 строк статусной матрицы;
- API: `/api/health`, `/api/summary`, `/api/plan`, `/api/statuses`,
  `/api/tasks`, `/api/articles`, `/api/events`.

Контейнер: `admin/`, образ `python:3.12-alpine`, без зависимостей,
порт привязан к `127.0.0.1:8090`, rootfs read-only.
