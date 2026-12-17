# Research brief: 2000012 — Мониторинг и failover личного VPN в 2026

**Рабочее название:** «Мониторинг и failover личного VPN в 2026: Uptime Kuma,
healthcheck и второй узел»
**Рабочая тема сайта (topic):** `basics` (как у 2000010; enum сайта: basics,
vless, dpi, router, wireguard, laws, misc — infra-тема про эксплуатацию
личного VPN ближе всего к «Основы»)
**Статус:** research brief, стадия RESEARCH. Дата среза источников: 2026-11-15.

## Search intent

- «uptime kuma настройка vpn», «мониторинг VPS vpn алерт telegram»
- «vless hysteria2 fallback переключение», «sing-box urltest два сервера»
- «xray observatory balancer leastPing», «second vps failover vpn»
- «как узнать что vpn сервер упал», «dead man switch healthchecks»
- Русскоязычный интент смешанный: half «поставить и забыть», half «настроить
  автопереключение». Статья должна закрыть оба: от «алерт в Telegram» до
  «urltest в конфиге sing-box».

## Аудитория и уровень

Читатель, который уже прошёл серию 2000001–2000011: сервер поднят, клиент
работает, но схема живёт по принципу «пока сам не заметил, что упало».
Уровень: уверенный пользователь Linux (systemd, docker на базовом уровне),
знает, что такое VLESS и Hysteria2. Обещание читателю: «узел умрёт — вы
узнаете за минуту, а не через три дня; переключение займёт секунды, а не
вечер». Не новичковая статья, но без k8s/Prometheus — уровень «личный VPS».

## Ключевые вопросы читателя (10)

1. Чем вообще «мониторинг» отличается от «пингнул вручную» — что ломается
   и как это детектировать (VPS лёг / процесс упал / IP заблокировали /
   протокол порезали ТСПУ)?
2. Как поставить Uptime Kuma и какие мониторы для VPN-стека настраивать
   (TCP 443, HTTP-проба маскировки, ICMP, Push)?
3. Как не остаться без мониторинга, если монитор стоит на том же VPS?
4. Что выбрать: Uptime Kuma vs Gatus vs Healthchecks vs Netdata — и что
   именно из этого нужно личному VPN?
5. Как сделать healthcheck протоколов, у которых нет HTTP-эндпоинта
   (WireGuard/AWG — UDP, Hysteria2 — QUIC)?
6. Как настроить автопереключение на клиенте: sing-box `urltest` /
   `selector`, Xray `balancer` + `observatory`?
7. Какой резервный протокол держать на том же VPS и на каких портах?
8. Когда второй VPS оправдан и как его держать «тёплым» (см. 2000010)?
9. Как настроить алерты в Telegram и не превратить их в спам?
10. Что мониторить кроме доступности: сертификаты, диск, RAM, логи?

## Источники (проверенные, дата обращения 2026-11-15)

| Источник | URL | Статус |
| --- | --- | --- |
| Uptime Kuma, GitHub README (фичи, install, docker) | https://github.com/louislam/uptime-kuma | 200, жив |
| Uptime Kuma wiki (Systemd Unit, Notifications, Docker Tags) | https://github.com/louislam/uptime-kuma/wiki | 200, жив |
| Uptime Kuma compose.yaml (image `louislam/uptime-kuma:2`, порт 3001) | https://raw.githubusercontent.com/louislam/uptime-kuma/master/compose.yaml | 200 |
| Gatus, README (endpoints, conditions, alerting, external endpoints) | https://github.com/TwiN/gatus | 200 |
| Healthchecks, GitHub README (ping-модель, Period/Grace, интеграции) | https://github.com/healthchecks/healthchecks | 200 |
| Healthchecks.io self-hosted docs | https://healthchecks.io/docs/self_hosted/ | 200 |
| sing-box docs: outbound URLTest | https://sing-box.sagernet.org/configuration/outbound/urltest/ | 200 |
| sing-box docs: outbound Selector | https://sing-box.sagernet.org/configuration/outbound/selector/ | 200 (в навигации) |
| Xray docs: Observatory | https://xtls.github.io/en/config/observatory.html | 200 |
| Xray docs: Routing/BalancerObject (raw) | https://raw.githubusercontent.com/XTLS/Xray-docs-next/main/docs/en/config/routing.md | 200 |
| Netdata docs | https://learn.netdata.cloud/ | 200 |
| Xray-core releases (текущий релиз v26.11.9, 2026-11-09) | https://github.com/XTLS/Xray-core/releases/latest | 200 |
| sing-box latest release v1.14.4 (2026-10-24) | https://api.github.com/repos/SagerNet/sing-box/releases/latest | 200 |
| Hysteria latest app/v2.14.0 (2026-11-15) | https://api.github.com/repos/apernet/hysteria/releases/latest | 200 |

## Факты для статьи

**Uptime Kuma (проверено по README/wiki):**
- self-hosted, MIT; мониторы: HTTP(s), TCP, HTTP keyword, JSON query,
  WebSocket, Ping (ICMP), DNS record, **Push**, Docker-контейнеры, Steam.
- интервал опроса до 20 секунд; уведомления: Telegram, Discord, Gotify,
  Slack, Pushover, SMTP и «90+ сервисов» (по заявлению README).
- статус-страницы, инфо о TLS-сертификате, proxy-поддержка, 2FA.
- установка: docker compose с image `louislam/uptime-kuma:2`, порт 3001,
  volume `./data:/app/data`; без docker — Node.js ≥ 20.4 + pm2.
- НЕ официальный сайт — uptimekuma.co (предупреждение в README); официальный
  — uptime.kuma.pet.
- имеет wiki-страницу Systemd Unit File — можно гонять без docker.
- масштаб: >209 млн docker-pull, ~93–94k звёзд (wiki-статистика 2026-11-01).

**Gatus (проверено по README):**
- Go, конфиг-как-код (`config/config.yaml`), endpoints с conditions:
  `[STATUS]`, `[RESPONSE_TIME]`, `[CERTIFICATE_EXPIRATION] > 48h`,
  `[BODY]` (JSONPath) — «healthcheck с утверждениями», а не просто пинг.
- типы: HTTP, ICMP, TCP, UDP, DNS, WebSocket, gRPC, SSH.
- alerting: Telegram, Slack, Discord, PagerDuty, Gotify, Ntfy, Matrix,
  email + custom provider.
- **external endpoints**: push-модель с bearer-токеном и heartbeat-интервалом
  (минимум 10s) — годится как dead-man's switch для скриптов на VPS.
- storage: memory/sqlite/postgres; docker: `ghcr.io/twin/gatus:stable`, порт 8080.

**Healthchecks (проверено по README/self-hosted docs):**
- модель обратная: сервис ждёт **ping** от вашего скрона; нет пинга в срок
  (Period + Grace Time) → алерт. Идеален как «сторож» для самого VPS
  (работает, даже когда VPS полностью умер).
- hosted на healthchecks.io + self-hosted (BSD-3, Python/Django, Postgres/MySQL).
- интеграции: Telegram-бот (`settelegramwebhook`), Signal, Pushover, Slack,
  email, **Shell Commands** (локальные команды на up/down, `SHELL_ENABLED`).
- лимит истории: 100 последних пингов на check (по умолчанию).

**Netdata (проверено по сайту/docs):**
- per-second метрики + ML-анормальности, 800+ интеграций, systemd journal,
  алерты из коробки, дашборд на :19999; заявка вендора ~5% CPU / 150 МБ RAM.
- это инструмент «метрики и диагностика», а не uptime-сторож; роль в статье —
  второй уровень («что происходило перед падением»), не замена Uptime Kuma.

**sing-box failover (проверено по docs, v1.14.4 актуален):**
- outbound `urltest`: поля `outbounds` (список тегов), `url` (по умолчанию
  `https://www.gstatic.com/generate_204`), `interval` (по умолчанию `3m`),
  `tolerance` (50 мс), `idle_timeout` (30m), `interrupt_exist_connections`.
- outbound `selector` — ручное переключение профиля (UI-клиенты это и показывают).
- это и есть штатный механизм «два узла / два протокола — автофейловер».

**Xray failover (проверено по docs):**
- `observatory` / `burstObservatory`: HTTPing-пробы выбранных outbound'ов
  (`subjectSelector`, `probeUrl`, `probeInterval`, `enableConcurrency`).
- `balancer`: стратегии `random` / `roundRobin` / `leastPing` / `leastLoad`,
  `fallbackTag` — outbound, если все наблюдаемые недоступны; leastPing/
  leastLoad требуют observatory.
- т.е. «автопереключение» есть и на чистом Xray-клиенте, без sing-box.

**Резервный протокол на том же VPS (из корпуса, проверено):**
- VLESS+REALITY (TCP 443) + Hysteria2 (UDP 8443/443) на одной машине —
  норма серии (2000003, 2000006); AWG (UDP 51820) — третий профиль.
- логика резерва: TCP-транспорт против «UDP порезали», QUIC против
  «TCP залипает на потерях», Tor-мосты как последний рубеж (2000008).

**Healthcheck протоколов без HTTP-эндпоинта (методология, «по нашим
наблюдениям» — в статье оформить как рецепт, а не факт):**
- Xray: TCP-монитор на 443 + HTTP-проба `https://dest-site` с VPS не годится
  для REALITY (ответ отдает dest, не сервер) → TCP + `xray api statsquery`
  по SSH (см. 2000001) + синтетика через клиента.
- WireGuard/AWG: только ICMP-ping хоста + контроль handshake (`wg show`
  latest handshake) по SSH/cron.
- Hysteria2: TCP-проба неприменима (QUIC/UDP) → ICMP + проба masquerade
  через HTTP (сервер на не-auth запрос отвечает как сайт-маскировка).
- универсальный паттерн: **Push-монитор** — cron на VPS раз в минуту бьёт
  в healthchecks.io/Uptime Kuma Push URL; нет пинга — алерт.

**Главная ловушка (логический вывод, факт-чек перед публикацией):**
мониторинг, установленный на том же VPS, умирает вместе с VPS и вместе
с «порезанным» IP. Минимальная правильная схема: Uptime Kuma **вне**
основного VPS (домашний мини-ПК/N100 из 2000011, бесплатный второй VPS)
**или** hosted healthchecks.io как внешний сторож с push-пингом от сервера.

## Пересечения с корпусом (опираться, не дублировать)

| ID | Что уже есть | Как использовать |
| --- | --- | --- |
| 2000001 | Xray-сервер, `xray api statsquery`, проверка `ss`/`openssl s_client` | ссылаться как на базу healthcheck сервера |
| 2000002 | AmneziaWG-сервер/клиент, UDP-транспорт | источник «AWG в резервной тройке» |
| 2000003 | Hysteria2, UDP-блокировки, fallback на TCP, таблица протоколов | «резервный протокол на том же VPS» — без повторения конфигов |
| 2000004 | DPI-инструменты, «белые списки» vs SNI-блокировки | контекст: почему failover — не роскошь |
| 2000005 | 3x-ui, подписочные URL, статистика | канал переключения клиентов через подписку |
| 2000006 | sing-box клиент, Hysteria2-outbound, правила `wifi_ssid` | база для urltest/selector-конфигов |
| 2000007 | 5 тестов клиента, kill switch тест | методика проверки после failover; не дублировать тесты |
| 2000008 | Tor-мосты как fallback-профиль | последний уровень каскада резервов |
| 2000009 | iOS-клиенты (SFI, Streisand) | заметка: где на iOS включать резерв |
| 2000010 | второй VPS, миграция конфига за 15 минут, юрисдикция | прямой продолжатель: «второй узел» тут — их шаг 7 |
| 2000011 | x86 мини-ПК как домашний сервер | куда поставить Uptime Kuma вне VPS |
| 977026 | базовая настройка Debian | ссылка для скриптов/cron |
| 270657 | OpenWrt 24.10, sing-box на роутере | вариант мониторинга с роутера |
| 1008164, 1027276, 1095490 | шатдауны, белые списки, сканы БС | мотивация: инфраструктура реально падает |

Дублировать НЕ нужно: конфиги серверов Xray/AWG/Hysteria2, клиентские тесты
2000007, выбор VPS (2000010), выбор железа (2000011). Статья отвечает только
на «как узнать, что упало» и «как переключиться».

## Неопределённости и что требует fact-check

1. **Free-tier лимиты hosted healthchecks.io** (число checks) — не проверено,
   в статье либо без цифр, либо проверить pricing-страницу.
2. **Точный список типов мониторов Uptime Kuma v2** — по README ветки master;
   между v1/v2/v3 отличия не проверены (wiki есть Migration v2→v3 beta).
   В статье не привязываться к номеру версии.
3. **Заявленные вендорские цифры Netdata** (~5% CPU, 150 МБ RAM) — маркетинг,
   писать «по данным вендора» или опустить.
4. **`uptimekuma.co` — фишинговый/неофициальный сайт** — факт из README,
   перепроверить перед публикацией, это готовый анти-паттерн для статьи.
5. Рецепты healthcheck для AWG (`wg show` latest handshake) и проба
   masquerade Hysteria2 — методология редакции, пометить «проверено на
   нашем стенде» только если реально проверить.
6. Поведение ТСПУ-портов по ICMP — не утверждать ничего про блокировку
   ICMP провайдерами без пруфа; не выдумывать.

## Рекомендуемая структура статьи (~14–16k знаков, в стиле 2000010/2000011)

- Front matter: `id: 2000012`, `topic: basics`, `bespoke: true`, `updated: 2026-11`
- Вступление-цитата (0,4k): «VPN без мониторинга — это отпуск, который
  заканчивается в момент, когда узел лёг» + отсылка к 2000010 (вторая нода
  уже рекомендована, теперь — как её использовать).
- `## TL;DR` (1,2k): три уровня — healthcheck на сервере, внешний сторож,
  failover на клиенте; дефолт 2026: Uptime Kuma вне VPS + urltest в клиенте
  + Hysteria2 как резервный протокол.
- `## Модель отказов: что именно ломается` (1,5k) — таблица «отказ → как
  выглядит → чем детектируется»: VPS умер / процесс упал / IP в блоке /
  протокол порезан ТСПУ / хостер умер. Ключевой вывод: один пинг не ловит
  всё, нужен каскад.
- `## Уровень 1. Healthcheck на самом сервере` (2k) — systemd/`systemctl
  status`, `ss -tlnp`, `xray api statsquery` (2000001), `wg show` для AWG,
  cron + curl в push-URL; тонкость QUIC/UDP-протоколов (таблица «протокол →
  чем проверять»).
- `## Уровень 2. Внешний мониторинг` (3k) — установка Uptime Kuma (docker
  compose, порт 3001, bind на 127.0.0.1 + SSH-туннель, мониторы TCP/HTTP/
  ICMP/Push, Telegram-уведомления); таблица сравнения Uptime Kuma vs Gatus
  vs Healthchecks vs Netdata (модель, конфиг, алерты, ресурс, когда брать);
  главная ловушка «монитор на том же VPS» и три рабочих архитектуры:
  (а) Uptime Kuma дома на мини-ПК (2000011), (б) hosted healthchecks.io как
  dead-man's switch, (в) второй дешёвый VPS (2000010).
- `## Уровень 3. Failover на клиенте` (3k) — sing-box `urltest` (готовый
  JSON-конфиг с двумя outbound: vless+reality и hysteria2 на одном VPS)
  и `selector` для ручного режима; Xray `balancer` + `observatory`
  (leastPing/leastLoad, fallbackTag) для тех, кто держит Xray-клиент;
  переключение через подписку 3x-ui (2000005); каскад резервов: VLESS →
  Hysteria2 → второй VPS → Tor (2000008); проверка после переключения —
  тесты из 2000007.
- `## Что ломается чаще всего` (1,5k) — 5–6 пунктов: «монитор зелёный, а
  VPN не работает» (проверяем порт, а не протокол — TCP 443 жив при
  сожжённом REALITY-фингере), «алерты замолчали» (переставили бот-токен),
  «urltest молотит по мёртвому» (interval/tolerance), «push перестал
  приходить, а алерта нет» (истёк Period+Grace), «монитор и сервер в одной
  могиле».
- `## Чек-лист` (0,8k): монитор вне VPS или hosted push; TCP+ICMP+HTTP
  мониторы на основной и резервный узлы; Telegram-алерт с retry;
  urltest/selector в клиенте; резервный протокол на другом транспорте;
  проверка failover раз в месяц; бэкап конфигов (2000010).
- `## Вердикт` (0,7k): мониторинг — это три дешёвых вещи ($0–90: мини-ПК
  уже есть из 2000011, Uptime Kuma бесплатен, healthchecks.io hosted —
  бесплатный сторож), а не Prometheus. Формула: «внешний сторож + urltest
  + второй транспорт на том же VPS» закрывает 90% сценариев; второй VPS —
  когда канал уже кормит семью.

## Открытые риски

- Устаревание скриншотов UI Uptime Kuma — в статье минимизировать UI-детали.
- Версионные примеры конфигов sing-box/xray писать без жёсткой привязки
  к версии (schema менялась в 1.11–1.14); помечать «актуально на 2026-11».
- Не превращать статью в DevOps-гайд: никакой Prometheus/Grafana — держать
  уровень «личный VPN» серии.
