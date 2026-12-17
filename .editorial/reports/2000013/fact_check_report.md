# Fact-check report: 2000013

Дата: 2026-11-16. VERDICT: NEEDS_REVISION — одна исправимая фактическая неточность в таблице «Модель отказов» (строка «UDP целиком»), противоречащая собственному описанию DERP в этой же статье. Остальные ~35 конкретных утверждений подтверждены брифом, первоисточниками и корпусом.

Дата обращения к первоисточникам: 2026-11-16. Проверено 5 первоисточников через webfetch: Tailscale Pricing, Tailscale Custom DERP servers (`/docs/reference/derp-servers/custom-derp-servers`), Headscale DERP reference (`headscale.net/stable/ref/derp/`), Headscale Requirements (`headscale.net/stable/setup/requirements/`), NetBird selfhosted-guide (`docs.netbird.io/selfhosted/selfhosted-guide`). Атрибуции к корпусу сверены grep'ом по `articles_2026/<ID>/article_2026.md` (267841, 317354, 94894, 599623, 1055412, 1095724, 2000002, 2000006, 2000010, 2000011).

## Ключевые подтверждения (полная таблица из 40 пунктов — в рабочем логе ревьюера)

| # | Утверждение (draft) | Источник | Результат |
|---|---|---|---|
| 1 | Tailscale Personal: $0 «free forever», до 6 пользователей, unlimited user devices, 3 ACL-группы, 50 tagged-ресурсов | tailscale.com/pricing, 2026-11-16 | ✅ Дословно |
| 2 | Standard $8/user, Premium $18, seat-based модель | pricing | ✅ Дословно |
| 3 | Subnet routers, exit nodes, MagicDNS, базовые ACL — на всех тарифах | pricing, Compare plans | ✅ |
| 4 | Регистрация с кастомным доменом = 14-дневный Enterprise trial; с Gmail/Apple/GitHub = Personal | pricing FAQ + бриф | ✅ |
| 5 | Дефолтная DERP-карта: `controlplane.tailscale.com/derpmap/default` | custom-derp-servers | ✅ Дословно |
| 6 | Кастомный DERP — alpha, порты 80/443/3478, нельзя за NAT/firewall/LB | custom-derp-servers | ✅ Дословно |
| 7 | Регионы 900–999; `OmitDefaultRegions` | custom-derp-servers | ✅ |
| 8 | «no visibility into the data exchanged between devices» | custom-derp-servers | ✅ Дословно |
| 9 | Peer Relays — новая альтернатива, «не проверяли — следим» | custom-derp-servers + бриф п.3 | ✅ Осторожная формулировка соответствует брифу |
| 10 | Headscale «narrow scope», один tailnet | headscale.net/stable | ✅ |
| 11 | Клиенты: Linux/BSD/Windows/macOS/iOS/tvOS/Android, последние 10 релизов | бриф (about/clients, 200) | ✅ |
| 12 | Требования Headscale: dual-stack, 443, systemd, SQLite, config.yaml, /var/lib/headscale | requirements | ✅ Дословно, включая сноску про 443 |
| 13 | Порты tcp/80, tcp/443, udp/3478, tcp/50443, tcp/9090 (не публиковать) | requirements, Ports in use | ✅ Дословно |
| 14 | Встроенный DERP выключен по умолчанию; `derp.server.enabled: true` | ref/derp | ✅ Дословно |
| 15 | `urls: []`; предупреждение «single point of failure» | ref/derp | ✅ Дословно |
| 16 | `verify_clients: true` включён по умолчанию у встроенного DERP | ref/derp («Client verification is enabled by default») | ✅ |
| 17 | Компромисс: встроенный DERP добавляется к загружаемым картам | ref/derp | ✅ |
| 18 | Ограничения встроенного DERP (generate_204, throughput) | ref/derp, Limitations | ✅ Дословно |
| 19 | derp.yaml, регионы 900+ | ref/derp | ✅ |
| 20 | NetBird: Management, Dashboard, Signal, Relay, Coturn + IdP | selfhosted-guide | ✅ |
| 21 | Quickstart (единый контейнер + embedded IdP) vs Advanced (внешний OIDC) | selfhosted-guide | ✅ Дословно |
| 22 | Порты NetBird v0.29: 80/443/3478 за прокси; 33073/10000/33080 без | selfhosted-guide, Port requirements | ✅ Дословно |
| 23 | Грабли Hetzner/OCI (udp/3478) | selfhosted-guide | ✅ Дословно |
| 24 | Бэкап: конфиги + БД management | selfhosted-guide, Backup | ✅ |
| 25 | Managed-версия app.netbird.io | selfhosted-guide | ✅ |
| 26 | Версии v1.104.x/v0.29/v0.83.x, мягкая привязка | бриф (GitHub API 2026-11-16) + selfhosted-guide («Since version 0.29…») | ✅ |
| 27 | 100.64.0.0/10, DERP = Designated Encrypted Relay for Packets | ref/derp + custom-derp-servers | ✅ |
| 28 | Риск-модель блокировок без «уже заблокировано» | явная оговорка draft + бриф п.1 | ✅ Требование брифа выполнено |
| 29 | Время жизни туннелей без control plane — без конкретных цифр | бриф п.2 | ✅ |
| 30 | ТСПУ детектирует WireGuard (2000002, 2000004) | 2000002 строки 35–36 | ✅ |
| 31 | 267841/317354/94894 — «корпоративный remote access» | строки 32/154 корпусов | ✅ с нюансом R4 |
| 32 | 599623 — zeroconf-альтернатива | 599623 строка 64 | ✅ |
| 33 | Цитата 1055412 «мощно, но избыточно…» | 1055412 строка 109 | ✅ смысл точен, нюанс R3 |
| 34 | 1095724 — L×Box, exit node, 100.64.0.0/10, пресеты | 1095724 строки 119/149/151 | ✅ Дословно |
| 35 | 2000010 — вторая нода, Шаг 7 | 2000010 | ✅ с нюансом R2 |
| 36 | 2000011 — OpenWrt/GL.iNet/Keenetic | 2000011 | ✅ |
| 37 | 2000006/2000007/2000002/2000012 атрибуции | корпус + бриф | ✅ |
| 38 | Внешние URL /docs, /stable, docs.netbird.io | таблица источников брифа | ✅ |
| 39 | «Полноценной статьи не было» | бриф | ✅ |
| 40 | Логика urls: [] vs компромисс | draft строки 115/121 | ✅ противоречия нет |

Неподтверждённых утверждений нет; прямых противоречий с корпусом нет.

## Противоречия (внутри статьи)

1. **R1 (обязательная правка).** Строка таблицы «Модель отказов»: «| UDP целиком | mesh мёртв: data plane WireGuard ходит по UDP | — |». Неточно: DERP — HTTPS-релей поверх TCP/443 (статья сама пишет «HTTPS-релей запасного пути», docs Tailscale называют DERP «a fallback mechanism when direct connections aren't possible»). При полной UDP-блокировке mesh деградирует до релейного пути через DERP, а не умирает. Строка противоречит собственному определению DERP из той же статьи. **Правка**: «| UDP целиком | прямые P2P-соединения умирают; остаётся путь через DERP (HTTPS/TCP) — работает, но медленно | релейный путь через DERP |».

## Рекомендации

- **R1 (обязательно)**: см. «Противоречия» п.1 — правка одной строки таблицы.
- **R2 (желательно)**: «с теми же ответами: запасной домен, вторая нода» — в 2000010 «запасной домен» не встречается (там «запасной туннель», «вторая нода в другом ДЦ»). Заменить на «запасной туннель, вторая нода».
- **R3 (косметика)**: цитата 1055412 в вступлении склеена из двух фрагментов оригинала без многоточия; добавить «[…]» или переформулировать в пересказ.
- **R4 (косметика)**: в 94894 «корпоративный remote access» упомянут только Headscale, без Tailscale; для точности: «Headscale (267841, 317354, 94894) и Tailscale (267841, 317354)».

## Финальный вердикт

**NEEDS_REVISION.** Одна фактическая правка R1 + некритичные R2–R4. После правки R1 статья фактическую проверку проходит. Текст статьи не менялся — отчёт read-only.
