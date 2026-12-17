# Research brief: 2000013 — Mesh VPN: Tailscale / Headscale / NetBird для семьи и удалённой работы

**Рабочее название:** «Mesh VPN в 2026: Tailscale, Headscale и NetBird — своя сеть между своими устройствами»
**Тема сайта (topic):** `basics` (как у 2000010 и 2000012)
**Статус:** research brief, стадия RESEARCH. Дата среза источников: **2026-11-16**.

## Search intent

- «tailscale что это как работает», «tailscale russia работает ли», «tailscale заблокировали»
- «headscale установка свой сервер», «headscale tailscale разница», «headscale свой derp»
- «netbird self-hosted установка», «tailscale vs netbird vs wireguard»
- «vpn между своими устройствами», «доступ к домашнему компьютеру из outside», «vpn для семьи свой сервер»
- «tailscale subnet router домашняя сеть», «exit node tailscale настройка», «tailscale acl правила»
- «site to site vpn wireguard без белого ip», «два роутера vpn между собой», «rdp по vpn с работы домой»
- Интент двоякий: половина читателей ищет «удобный VPN между своими устройствами» (семья, NAS, домашний сервер, рабочий ноут), вторая половина приходит из контекста блокировок с вопросом «а это не заблокируют, как и всё?». Статья обязана закрыть вторую половину честно: mesh VPN — **не** инструмент обхода блокировок, и его инфраструктура (control plane, DERP) — отдельная точка отказа, у которой нужен план B.

## Аудитория и уровень

Читатель серии 2000001–2000012: у него есть VPS с VLESS/AWG (2000001–2000003), возможно второй узел (2000010), мониторинг (2000012), домашний роутер с OpenWrt (2000011). Он знает, что такое WireGuard, но mesh-слой для него «магия»: NAT-traversal без проброса портов, MagicDNS, «установил — увидел все устройства». Уровень: уверенный пользователь Linux (systemd, docker), без требований к k8s.

Обещание читателю: «за вечер поднимете сеть, где телефон видит NAS, рабочий ноут — домашний сервер, а бабушкин телевизор — медиатеку; поймёте, что именно сломается, если координационный сервер или DERP окажутся недоступны, и будете иметь план B на этот случай». Явное обещание-ограничитель: это **не** замена VLESS/обходу — mesh VPN решает «свой трафик между своими устройствами», а не «доступ к заблокированным сайтам» (разграничение — отдельная секция статьи).

## Ключевые вопросы читателя (10)

1. **Что такое mesh VPN и чем он отличается от «обычного» VPN**: клиент→сервер vs сеть равноправных узлов; WireGuard-база, координационный сервер (control plane) и релеи (data plane fallback) — кто что делает и почему это не «ещё один VPN-сервис».
2. **Control plane vs data plane: что именно ломается при блокировке?** Координационный сервер нужен для discovery/логина/раздачи ключей; сами WireGuard-пакеты между пирами идут напрямую (P2P) или через DERP. Если заблокировали controlplane.tailscale.com — уже установленные соединения какое-то время живут, но новые узлы не подключатся, ключи не обновятся. Если заблокировали DERP — ломаются только связи, где прямой путь не установился (обе стороны за строгим NAT/CGNAT). В статье — явная таблица «заблокирован X → что видит пользователь».
3. **Tailscale vs Headscale vs NetBird: что выбрать в 2026?** Сравнение по модели (SaaS control plane vs self-hosted реализация Tailscale-протокола vs self-hosted платформа с полным стеком), по требованиям к инфраструктуре, по лицензиям, по клиентам.
4. **Self-hosted Headscale: как поднять?** Свой домен, VPS с публичным IP, HTTPS на 443, SQLite, регистрация узлов, подключение клиента через `--login-server`. Плюс ограничения: один tailnet, «narrow scope» — проект для персонального/малогруппового использования (заявлено самими авторами).
5. **Свой DERP: когда нужен и как?** Встроенный DERP в Headscale (по умолчанию выключен, требует 443 + STUN 3478), кастомный derper в чистом Tailscale (alpha, порты 80/443/3478, нельзя за NAT/LB), region ID 900–999, отключение дефолтных DERP (`OmitDefaultRegions` / `urls: []`). Предупреждение документации: единственный свой DERP — single point of failure.
6. **План B при блокировке.** Каскад: (а) свой Headscale на своём VPS — control plane уже свой; (б) свой DERP на том же/втором VPS; (в) если control plane умер — что остаётся: ручные static peers/чистый WireGuard как деградация до «обычного VPN», ручные endpoints. Честный ответ: полностью без control plane mesh-фичи не работают, и это надо проговаривать в статье заранее.
7. **Site-to-site: подсеть за роутером.** Subnet router на домашнем роутере/OpenWrt (2000011 — там уже есть подходящее железо): доступ ко всей домашней подсети без установки клиента на каждое устройство; маршруты, `--advertise-routes`, route approval.
8. **ACL и access control.** Разделение «семья / работа / гости»: ACL-политики, теги, кто кому что видит; лимиты бесплатного тарифа Tailscale (3 ACL-группы) vs безлимит self-hosted.
9. **Exit node: когда оправдан и как относится к основному VLESS-обходу.** Exit node на своём VPS = «весь трафик устройства через домашний/VPS-узел». Прямое разграничение: exit node через Tailscale — неудобная замена обфусцированного обхода: нет маскировки от DPI, UDP WireGuard-паттерн легко детектится (см. 2000002/2000004), координация через чужой/заблокируемый control plane. Правильное место mesh VPN — вторая, параллельная сеть: «свои устройства», а обход — через VLESS/Hysteria2 (2000001/2000003).
10. **Как это сочетается с существующим стеком читателя.** Tailscale/NetBird клиент поверх sing-box-маршрутизации (2000006), клиенты с нативной поддержкой Tailscale (корпус 1095724 — клиент L×Box с exit node и маршрутом 100.64.0.0/10), исключение 100.64.0.0/10 из proxy-маршрутов, чтобы mesh не заворачивался в VLESS; резервность: mesh для своих задач не зависит от того, жив ли обход-стек, и наоборот.

## Источники (проверенные, дата обращения 2026-11-16)

| Источник | URL | Статус |
| --- | --- | --- |
| Headscale docs (Welcome, design goal: self-hosted реализация Tailscale control server, single tailnet) | https://headscale.net/stable/ | 200, жив |
| Headscale: Requirements and Assumptions (порты 80/443/3478/50443/9090, SQLite, /etc/headscale) | https://headscale.net/stable/setup/requirements/ | 200, жив |
| Headscale: DERP reference (встроенный DERP, urls: [], кастомные регионы, verify_clients) | https://headscale.net/stable/ref/derp/ | 200, жив |
| Headscale: Configuration reference | https://headscale.net/stable/ref/configuration/ | 200, жив |
| Headscale: Clients (поддержка: Linux, BSD, Windows, macOS, iOS, tvOS, Android; last 10 releases Tailscale client) | https://headscale.net/stable/about/clients/ | 200, жив |
| Headscale GitHub (релиз v0.29.7, 2026-10-30) | https://github.com/juanfont/headscale | 200, жив |
| Tailscale docs (портал; старые /kb/* URL редиректят на /docs/*) | https://tailscale.com/kb → https://tailscale.com/docs | 200, жив |
| Tailscale: Custom DERP servers (alpha, derper, порты 80/443/3478, no NAT/LB, OmitDefaultRegions, region 900+, --verify-clients, derpprobe; «Peer Relays» как новая альтернатива) | https://tailscale.com/docs/reference/derp-servers/custom-derp-servers | 200, жив |
| Tailscale: DERP servers reference (дефолтная карта: `https://controlplane.tailscale.com/derpmap/default`) | https://tailscale.com/docs/reference/derp-servers | 200, жив |
| Tailscale: Subnet routers | https://tailscale.com/docs/features/subnet-routers (старый URL https://tailscale.com/kb/1019/subnets — 200, редирект) | 200, жив |
| Tailscale: ACLs | https://tailscale.com/docs/features/access-control/acls (старый https://tailscale.com/kb/1018/acls — 200, редирект) | 200, жив |
| Tailscale: MagicDNS | https://tailscale.com/docs/features/magicdns (старый https://tailscale.com/kb/1081/magicdns — 200, редирект) | 200, жив |
| Tailscale Pricing (Personal: $0, до 6 users, unlimited devices, 3 ACL groups, 50 tagged resources; Standard $8/user; Premium $18; Mullvad add-on $5/5 devices) | https://tailscale.com/pricing | 200, жив |
| Tailscale GitHub (релиз v1.104.7, 2026-11-12) | https://github.com/tailscale/tailscale | 200, жив |
| NetBird self-hosted guide (компоненты: Management, Dashboard, Signal, Relay, Coturn, IdP; порты с v0.29: 80/443 + UDP 3478; Quickstart с embedded IdP) | https://docs.netbird.io/selfhosted/selfhosted-guide | 200, жив |
| NetBird docs (главная) | https://docs.netbird.io | 200, жив |
| NetBird GitHub (релиз v0.83.1, 2026-11-13) | https://github.com/netbirdio/netbird | 200, жив |
| Firezone GitHub (релиз headless-client 1.5.16, 2026-11-10; альтернатива для упоминания) | https://github.com/firezone/firezone | 200, жив |

Примечание: у Tailscale идёт миграция KB (/kb/NNNN) на новую структуру /docs; старые ссылки работают через редиректы, но в статье лучше ставить новые /docs-URL, чтобы не зависеть от редиректов.

## Факты для статьи

**Версии на дату среза (GitHub API, проверено 2026-11-16):**

| Проект | Версия | Дата релиза |
| --- | --- | --- |
| Tailscale (клиент/сервер) | v1.104.7 | 2026-11-12 |
| Headscale (control server) | v0.29.7 | 2026-10-30 |
| NetBird | v0.83.1 | 2026-11-13 |
| Firezone (headless client) | 1.5.16 | 2026-11-10 |

В статье привязываться к версиям мягко: «актуально на 2026-11», деловые рекомендации не должны зависеть от мажора.

**Архитектура mesh VPN (по документации Tailscale/Headscale):**
- Каждый узел — WireGuard-пир; координационный сервер (control plane) раздаёт ключи, узлы-пиров, DERP-карту и политики; трафик идёт напрямую P2P, а если прямой путь не установился (строгий NAT с обеих сторон, CGNAT) — через DERP-релей.
- DERP (Designated Encrypted Relay for Packets) — HTTPS-релей зашифрованного трафика: «no visibility into the data exchanged between devices» — релей не видит содержимое (формулировка docs Tailscale).
- Контрольный пример для статьи: координационный сервер нужен при подключении нового узла, обновлении ключей и политик; живые туннели после его смерти продолжают работать до истечения сессий — но точное время жизни сессий без control plane **требует проверки на стенде**, в статье не утверждать конкретных цифр.

**Headscale (проверено по docs):**
- Self-hosted реализация Tailscale control server; «narrow scope, a single Tailscale network (tailnet), suitable for a personal use, or a small open-source organisation» — прямо заявленная позиция проекта: не для мульитайнет-корпоративных сценариев.
- Требования: сервер с публичным IP (рекомендован dual-stack), HTTPS на 443 (Tailscale-клиент местами предполагает именно 443), systemd-сервис под выделенным пользователем, SQLite по умолчанию, конфиг /etc/headscale/config.yaml, данные в /var/lib/headscale.
- Порты: tcp/80 (Let's Encrypt HTTP-01), tcp/443 (HTTPS; обязателен при встроенном DERP), udp/3478 (STUN, при встроенном DERP), tcp/50443 (gRPC, опционально), tcp/9090 (метрики, не публиковать).
- Клиенты: Linux, FreeBSD, OpenBSD, Windows, macOS, iOS, tvOS, Android; цель — поддержка последних 10 релизов официального Tailscale-клиента. Windows/Apple/Android требуют дополнительной настройки (спецстраницы /windows, /apple на своём headscale) — в статье дать ссылку на docs, детали не пересказывать без проверки.
- Встроенный DERP: по умолчанию **выключен**; включается `derp.server.enabled: true` с указанием публичных IPv4/IPv6; требует 443 + STUN 3478. Отключить чужие DERP: `derp.urls: []`. Свои DERP-карты — через derp.yaml (регионы 900+ свободны для кастомных). `verify_clients: true` (по умолчанию включен у встроенного) — доступ только членам tailnet.
- Ограничения встроенного DERP (из docs): нет `/generate_204` для captive-portal проверок, нет speed/throughput оптимизаций — «assist in node connectivity», не производительность.
- Предупреждение docs: удаление Tailscale DERP → единственный свой DERP = single point of failure.

**Tailscale (проверено по docs/pricing):**
- Кастомный DERP: статус **alpha**; сборка `go install tailscale.com/cmd/derper@latest`, обновлять при обновлении клиентов; порты HTTP 80 / HTTPS 443 / STUN 3478 (HTTP менять нельзя); сервер должен иметь прямой доступ в интернет — **нельзя за NAT/firewall/load balancer** (ломается идентификация и HTTP upgrade); требуется ICMP.
- Кастомные DERP-регионы — ID 900–999; `OmitDefaultRegions: true` — только свои релеи; дефолтная DERP-карта публична: `https://controlplane.tailscale.com/derpmap/default`.
- Ограничения кастомных DERP: нет device sharing и cross-tailnet фич; Mullvad exit nodes не работают; regional routing не работает; мониторы — `cmd/derpprobe`.
- В docs появился термин **Tailscale Peer Relays** («lower latency… run within your own network or infrastructure») как рекомендуемая альтернатива кастомным DERP — новая фича, детали и доступность на Personal-тарифе **требуют проверки**; в статье упомянуть осторожно или не упоминать.
- Тарифы (страница pricing, 2026-11-16): **Personal — $0 «free forever»**: до 6 пользователей, unlimited user devices, до 3 ACL-групп, 50 tagged resources, 1000 мин/мес ephemeral; Standard $8/user/мес (unlimited users, 10 ACL-групп, SCIM), Premium $18/user/мес. Seat-based модель. Signup с кастомным доменом = 14-дневный Enterprise trial; с Gmail/Apple/GitHub = сразу Personal. Subnet routers & exit nodes, MagicDNS, базовые ACL — на всех тарифах. Mullvad exit nodes как аддон $5/мес за 5 устройств.
- Для сценария «семья»: 6 пользователей Personal закрывает типовую семью; больше — Headscale/NetBird self-hosted без лимитов.

**NetBird (проверено по selfhosted-guide):**
- Open source (GitHub), self-hosted: компоненты Management, Dashboard (UI), Signal, Relay, Coturn (STUN/TURN, сторонний OSS) + IdP. Два пути установки: **Quickstart** — единый контейнер `netbird-server` + config.yaml со встроенным IdP (проще всего из трёх вариантов self-hosted); **Advanced** — мульти-контейнерный compose с внешним OIDC (Zitadel, Keycloak, Authentik, PocketID; managed: Entra ID, Okta, Auth0…).
- Порты с v0.29 (консолидированные): за реверс-прокси — tcp/80, tcp/443, **udp/3478**; без прокси — плюс tcp/33073 (mgmt gRPC), tcp/10000 (signal gRPC), tcp/33080 (relay). Пре-v0.29 клиенты требуют legacy-порты — учесть при смешанном парке.
- Отмеченные грабли из docs: Hetzner stateless firewall (открыть локальный UDP-диапазон), OCI блокирует udp/3478 по умолчанию (iptables-правило). Бэкап: конфиги + БД management-контейнера.
- Managed-версия у вендора существует (app.netbird.io) — в статье упомянуть как «нулевой вариант», но фокус по GAP-анализу — self-hosted.

**Сценарии (для разделов статьи, логика + docs):**
- Семья: 2–6 пользователей, телефоны/ноуты/ТВ-приставки, общий NAS/медиасервер; MagicDNS — имена вместо 100.x.x.x; ACL — «дети не видят рабочий ноут».
- Удалённая работа: RDP/SSH к рабочей машине, доступ к внутренним сервисам компании через self-hosted (Headscale/NetBird), без проброса портов.
- Site-to-site: subnet router на роутере (OpenWrt/Keenetic из 2000011) — домашняя подсеть доступна из любой точки; зеркально — подсеть на другом конце (дача/офис).
- Exit node: отдельный сценарий «всё устройство через один узел»; на Personal доступен; НЕ путать с обходом — без маскировки, UDP-паттерн WireGuard детектится ТСПУ (контекст 2000002, 2000004).

**Роль в стеке читателя (позиция редакции, не факт из docs):** mesh VPN — «вторая сеть» для своих устройств, параллельная обходному стеку. Рекомендуемая схема статьи: VLESS/Hysteria2 (2000001/2000003) — для интернета из РФ; mesh — для «телефон→NAS», «ноут→дом», «семья→свои сервисы»; исключать 100.64.0.0/10 и домены *.ts.net из proxy-маршрутов в sing-box-клиентах (пример маршрутизации — из 2000006; практика пресетов из корпуса 1095724).

## Пересечения с корпусом (опираться, не дублировать)

| ID | Что уже есть | Как использовать |
| --- | --- | --- |
| 2000001–2000006 | серверные гайды (Xray, AWG, Hysteria2, DPI, панели, sing-box) | «обычный» обход-стек; mesh-статья НЕ повторяет конфиги, ссылается |
| 2000007 | клиенты 2026 + аудит утечек | client-туннель vs mesh-туннель разграничение; kill switch тесты применимы и к mesh |
| 2000008 | Tor как последний резерв | каскад резервов; mesh в этот каскад не входит (другая задача) |
| 2000009 | iOS без App Store | где взять Tailscale-клиент на iOS (App Store) — ссылка, не пересказ |
| 2000010 | VPS: юрисдикция, IP-репутация, оплата | Headscale/NetBird ставятся на такой же VPS; юрисдикция control plane — новый угол той же темы |
| 2000011 | железо роутеров | subnet router на GL.iNet/Keenetic/x86; mesh-статья не выбирает железо |
| 2000012 | мониторинг/failover | мониторить доступность Headscale/DERP — применить паттерны; не дублировать |
| 267841, 317354, 94894 | таблички «корпоративный remote access = OpenVPN/TLS или Headscale/Tailscale» | цитировать как «мы это обещали — теперь раскрываем» |
| 599623, 1045706, 1055412, 1070352 | упоминания Tailscale/Headscale/NetBird поверх WG как zeroconf-альтернативы | опорная точка: «в корпусе — только строки в таблицах, полноценной статьи нет» |
| 1055412 | «сетевые платформы… мощно, но избыточно для личного использования, завязано на центральный узел» | прямая цитата-мост: статья отвечает на «когда это НЕ избыточно» |
| 1095724 | клиент L×Box: нативный Tailscale-узел, exit node на лету, маршрут 100.64.0.0/10, пресеты «Tailscale-сети закрыты» | пример клиента с mesh-поддержкой; ссылаться при разборе клиентской стороны |
| 1088980 | аудит утечек WireGuard-клиентов (Tailscale в списке «молчат») | контекст безопасности клиентов; не дублировать аудит |

Дублировать НЕ нужно: установку/конфиг VLESS-AWG-стека, выбор VPS и оплату (2000010), выбор железа (2000011), клиентские тесты утечек (2000007), мониторинг (2000012). Статья отвечает только на «как связать свои устройства в сеть и что делать, когда mesh-инфраструктуру давят».

## Неопределённости и что требует fact-check

1. **Блокируемость controlplane.tailscale.com и DERP-релеев из РФ в 2026** — НЕ проверено в ходе ресёрча (нет доступных инструментальных замеров из РФ; в статье формулировать как «риск-модель» (что случится, если), без утверждений «уже заблокировано» — это соответствует постановке GAP-анализа («сами по себе могут быть заблокированы»). Если у редакции есть живой стенд в РФ — прогнать `curl https://controlplane.tailscale.com/derpmap/default` и `tailscale debug derp` до публикации.
2. **Время жизни установленных туннелей при потере control plane** — точные интервалы (обновление ключей, expiry) зависят от версии клиента; проверяется только на стенде. В тексте — «живые сессии продолжают работать, пока не истекут ключи; новые узлы и изменения политик — нет».
3. **Tailscale Peer Relays** — новая сущность в docs (рекомендуются вместо кастомных DERP); доступность на free-тарифе, лимиты и зрелость не проверены. Упоминать с пометкой «новое, следим» либо опустить.
4. **Кастомные DERP в Tailscale — alpha** — статус может измениться; перед публикацией перепроверить страницу custom-derp-servers (на срезе помечена «Last validated Oct 7, 2026»).
5. **Особенности подключения официальных клиентов к Headscale** (Android/iOS/Windows требуют спецнастройки) — детали на страницах /android, /apple, /windows docs Headscale не вычитывались; в статье — общий путь + ссылка, без пошаговых инструкций, пока автор не пройдёт их на стенде.
6. **Состояние NetBird Quickstart (embedded IdP, единый контейнер)** — описан как рекомендуемый для новых деплоев, но пошагово не вычитывался; автору перед написанием раздела пройти quickstart на стенде (docs сам помечает advanced-гайд как legacy-архитектуру).
7. **Лицензии**: Headscale — open source (проверить точную лицензию в README перед публикацией), NetBird — open source с коммерческими компонентами (self-hosted free vs paid-фичи — проверить pricing-страницу netbird.io, не проверено в этом ресёрче).
8. **Mullvad exit nodes, Funnel, Tailnet Lock** — упомянуты в docs/pricing, но детали не проверены; в статью брать только то, что прошли по источникам.
9. Никаких выдуманных CVE, дат блокировок, цифр производительности DERP/P2P в статье быть не должно; скорости — только «по нашим наблюдениям на стенде» с методикой (правило серии из GAP-анализа).

## Рекомендуемая структура статьи (~15–17k знаков, в стиле 2000010/2000011)

- Front matter: `id: 2000013`, `topic: basics`, `original_author: habrforever`, `original_year: 2026`, `original_status: ЖИВА`, `bespoke: true`, `updated: 2026-11`.
- **Вступление-цитата** (0,4k): мост от корпуса — «в табличках архива Tailscale/Headscale упоминались 15 раз как "корпоративный remote access", но полноценной статьи не было» + обещание: сеть между своими устройствами за вечер и план Б на случай давления на инфраструктуру.
- `## TL;DR` (1,2k): дефолт 2026 для семьи — облачный Tailscale Personal (бесплатно, до 6 пользователей) как вход в тему; для параноиков и тех, кто читает этот сайт, — Headscale на своём VPS (тот самый из 2000010) со встроенным DERP; NetBird — если нужен богатый UI/политики и полный self-hosted стек. Mesh — вторая сеть для своих устройств, НЕ замена VLESS-обхода.
- `## Что такое mesh VPN и почему это не «ещё один VPN»` (1,5k): client-server vs peer-to-peer overlay; WireGuard как база; control plane (координатор) vs data plane (P2P-трафик + DERP как fallback); NAT-traversal без проброса портов — главная магия для читателя; адреса 100.64.0.0/10.
- `## Модель отказов: что ломается при блокировке` (1,8k): таблица «что заблокировали → что видит пользователь» (координатор / DERP-релеи / UDP целиком / домен VPS с Headscale); вывод: data plane живёт, пока ходит P2P; самое уязвимое — discovery и новые подключения; отсюда мотивация self-hosted control plane.
- `## Три инструмента 2026: Tailscale vs Headscale vs NetBird` (2k): таблица сравнения (модель, control plane, лимиты free, свой DERP, клиенты, UI, лицензия, кому подходит); подспекции с 2–3 абзацами на каждый: Tailscale (Personal $0/6 пользователей — семье хватает), Headscale (self-hosted контроль, single tailnet, «narrow scope»), NetBird (полный self-hosted стек: Management+Signal+Relay+Coturn+IdP, quickstart с embedded IdP).
- `## Практикум: Headscale на своём VPS` (2,5k): требования (публичный IP, домен, 443, порты 80/3478/50443), установка, конфиг, первый узел (`--login-server`), клиенты по ОС (ссылки на /android, /apple, /windows docs); встроенный DERP: включить `derp.server.enabled`, указать публичные IPv4/IPv6, решить — оставлять ли чужие релеи (`urls: []` = только свои, но single point of failure); `verify_clients`. Ссылки: VPS из 2000010, домен/TLS — по аналогии с 2000001.
- `## Site-to-site: подсеть за роутером` (1,5k): subnet router на OpenWrt-роутере (железо из 2000011) — вся домашняя сеть доступна без клиента на каждом устройстве; advertise-routes и approval; сценарий «дача↔квартира»; MagicDNS и ACL-минимум для семьи (3 группы на free хватает).
- `## Exit node и граница с обходом блокировок` (1,5k): что такое exit node и почему это НЕ замена VLESS/REALITY: нет маскировки, WireGuard-UDP-паттерн детектится ТСПУ (2000002, 2000004), зависимость от координатора. Правильная схема: mesh параллельно обходу; исключить 100.64.0.0/10 и *.ts.net из proxy-маршрутов sing-box (2000006); пример клиента с нативным Tailscale — 1095724.
- `## План Б: если инфраструктуру давят` (1,5k): каскад деградации — (1) свой Headscale уже не зависит от controlplane.tailscale.com; (2) свой DERP/второй регион; (3) статические пиры/ручные endpoints — деградация до чистого WireGuard (2000002); что заранее сохранить (конфиги, ключи, DERP-map); мониторинг доступности Headscale/DERP по рецептам 2000012.
- `## Чек-лист` (0,8k): домен + HTTPS на 443 для Headscale; встроенный DERP включён, STUN 3478 открыт; решён вопрос «свой DERP только свой или + дефолтные»; клиенты всех ОС семьи подключены и видят друг друга; 100.64.0.0/10 исключён из proxy; subnet router на роутере; ACL «дети/работа/гости»; бэкап /var/lib/headscale; сохранён «аварийный» конфиг чистого WireGuard на случай смерти control plane.
- `## Вердикт` (0,7k): семье — Tailscale Personal за 10 минут; читателю этой серии — Headscale на уже оплаченном VPS + встроенный DERP: control plane и релеи на своём железе, один вечер настройки. Mesh не заменяет обход — он закрывает третью задачу после «интернет из РФ» и «приватность»: «свои устройства — одна сеть». Формула: «P2P живёт, пока жив координатор; держите координатор у себя».

## Открытые риски

- Документация Tailscale мигрирует с /kb на /docs — в статье ставить только новые /docs-URL.
- Кастомные DERP в Tailscale — alpha, Peer Relays — новое и непроверенное; оба факта могут устареть до публикации, перепроверить день в день.
- Headscale — v0.x: конфиг-формат между минорными версиями менялся (0.2x→0.29); примеры конфигов писать по актуальному example config и помечать «актуально на 2026-11, v0.29».
- Не превращать статью в пересказ документации: минимум команд, максимум модели отказов и связей с серией (2000010, 2000011, 2000012, 1095724) — стиль 2000010/2000011.
