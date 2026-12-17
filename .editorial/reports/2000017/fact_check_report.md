# Fact-check report: 2000017

- **Дата проверки:** 16.11.2026
- **Чекер:** fact-checker (независимый, read-only; текст статьи не менялся)
- **Объект:** `articles_2026/2000017/draft.md` (после EDITING) + research brief + контрольные значения оркестратора (GitHub Releases API, 16.11.2026)
- **Вердикт: NEEDS_REVISION** (1 обязательная правка, 2 опциональные; после правки — PASS)

## Сводка проверки фактов (28 позиций)

CONFIRMED (выборка ключевых): RFC 9250 (DoQ, май 2022, порт UDP/853, non-goal маскировки, DoH поверх HTTP/3 в §1); RFC 8484 (DoH); RFC 9460 (ноябрь 2023, `ech=`/`alpn` в HTTPS-записях); AGH DoH/DoT/DoQ client+server + DNSCrypt (KB encryption); AGH per-domain upstream `[/domain/]upstream` (KB configuration); Unbound DoQ downstream с 1.22.0 (libngtcp2, OpenSSL ≥ 3.5.0, до 1.24.0 форк openssl+quic); Unbound апстрим только DoT (`forward-tls-upstream`, DoH-апстрима нет — manpage); `forward-zone`/`stub-zone`/`views` в unbound.conf(5); sing-box типы `local`/`https`/`quic`/`h3` все с 1.12.0 (docs); предупреждение sing-box про macOS `reverse_mapping`; Private DNS Android 9+ DoT-only (developers.google.com/speed/public-dns/docs/using); Private Relay: два релея, QUIC/443/TLS 1.3, DNS+Safari+нешифрованный HTTP (support.apple.com HT212614, developer.apple.com); NXDOMAIN-блокировка `mask.icloud.com`/`mask-h2.icloud.com` (developer.apple.com); egress CSV `mask-api.icloud.com/egress-ip-ranges.csv` (живой URL); AGH v0.107.80 (03.11.2026): Go 1.27.3, CVE-2026-98432 MPTCP, macOS 13 убрана; Unbound 1.26.2 (21.10.2026): CVE-2026-35501/50106/96405/97206 (UAF DoQ path-migration)/109125 (cache poisoning side-channel) — дословное совпадение с контролем оркестратора; «два из пяти фиксов касаются DoQ и DNSSEC» — допустимая интерпретация; DoQ-блокировка подана как «по нашим наблюдениям» (правила серии соблюдены).

MISMATCH: см. Проблемы №1.
UNVERIFIABLE (корректно помечено в статье): семантика режима «авто» Private DNS поверх VPN (страница source.android.com/docs/core/connect/dns-over-tls отдаёт 404 на 16.11.2026).

## Проблемы

1. **MISMATCH (обязательная).** Таблица «Кто что умеет», строка «Обслуживать клиентов: DoH», ячейка Unbound: «нет». Фактически Unbound умеет downstream DoH с версии 1.12.0 (unbound.docs.nlnetlabs.nl, DNS-over-HTTPS, HTTP/2, nghttp2). Правка: «да (downstream, 1.12+, nghttp2)». Сопутствующий текст про отсутствие DoH-АПСТРИМА (транспорты, раздел Unbound) — верный, не менять.
2. **Опциональная.** Стр. 117: ссылка на source.android.com/docs/core/connect/dns-over-tls — 404. Заменить на формулировку без прямого пути либо на developers.google.com/speed/public-dns/docs/using (живая страница).
3. **Опциональная.** Строка DoQ таблицы транспортов: добавить упоминание libngtcp2/OpenSSL ≥ 3.5.0 для единообразия с текстом.

## Проверка внутренних ссылок (9 позиций — все CONFIRMED)

594877 (установка AGH, тесты утечек), 2000001 (Xray VLESS REALITY), 2000002 (`DNS = 10.8.0.1` в AWG), 2000006 (dns remote/local geosite-ru), 2000007 (Private DNS стр. 128, Тест 3. DNS стр. 233, Relay), 2000010 (VPS), 2000011 (железо/DoH на роутере), 2000014 (draft ECH), 2000015 (draft бенчмарк). Примечание: 2000021 упомянут только в брифе — разрешённое сокращение.

## Соответствие правилам серии

Выдуманных замеров/процентов нет; качественные оценки помечены «по нашим наблюдениям»; версии/CVE не выдуманы; чек-лист и вердикт присутствуют; front matter по шаблону. Противоречий с корпусом нет; TL;DR согласован с телом.

## Итог

NEEDS_REVISION: исправить проблему №1 (обязательно), №2–3 по желанию. После правки — PASS при ре-чеке.
