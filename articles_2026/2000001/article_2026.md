---
id: "2000001"
title: "Xray в 2026: полный гайд по VLESS + REALITY без панелей и без ошибок"
topic: vless
original_author: "habrforever"
original_url:
original_year: 2026
original_status: ЖИВА
wayback:
updated: 2026-11
bespoke: true
---

# Xray в 2026: полный гайд по VLESS + REALITY без панелей и без ошибок

> **Оригинальная статья архива.** Это не переиздание: в архиве 24 материала
> по VLESS, но они либо старые (2023–2024, версии Xray без XHTTP и с
> уязвимостями), либо сильно завязаны на панели (3x-ui, Marzban), либо
> обрываются на «поставьте панель и там всё есть». Мы собрали сводный гайд
> ноября 2026 года: голый Xray на Debian 13, без панели, с XHTTP-транспортом,
> с реальными причинами, почему у вас «не коннектится». Автор — редакция
> habrforever, экспертная колонка.

## TL;DR — версия 2026

VLESS+REALITY на голом Xray за 15 минут: `apt install` → генерация ключей
`xray x25519` и UUID → конфиг с **XHTTP** транспортом (websocket в 2026
уже детектится активными зондами) → проверка через
`xray api statsquery`. Панель не нужна: одна статья = один systemd-юнит.
Если нужен multi-user с лимитами — тогда да, 3x-ui/Marzban, но это отдельная
история.

## Почему «голый Xray», а не панель

Наши ре-публикации гайдов 2023–2025 годов упираются в одну и ту же стену:

1. **Панели — главная точка взлома.** 3x-ui за 2024–2026 получил пару
   критических CVE, Marzban-инстансы массово сканировались, а «сертификат
   безопасности» от Минцифры (см. наши статьи 966896 и 968218) — как раз
   история о том, как доверять «кнопкам». Панель — это веб-интерфейс с
   логином, открытый наружу, на VPS, чей единственный смысл — быть
   незаметным. Голый Xray — это systemd-юнит без веб-интерфейса.
2. **Панели тормозят обновления.** Xray-ядро обновляется в среднем раз в
   месяц, и между версиями 25.x(XHTTP) и 24.x(ws) — разница между
   «работает» и «блокируется ТСПУ». Панели обновляют ядро через недели.
3. **Минимализм = меньше поверхности.** Если вам не нужны лимиты трафика
   на друзей и подписочные URL — панель избыточна.

## Шаг 1. VPS и базовая подготовка

- **гео**: Нидерланды, Финляндия, Германия — 20–40 мс из западной части РФ,
  страна должна быть вне экстерриториальных блокировок 2026 года (см. наш
  разбор «сибирской блокировки»);
- **OS**: Debian 12/13 или Ubuntu 24.04 (скрипты Xray сами ставят зависимости);
- **порт**: для REALITY это 443 (маскировка под HTTPS), другие порты
  детектируются сканерами IP-диапазонов VPS-хостеров;
- **соседство**: не ставьте на IP, где до вас крутили «прокси-продажу» —
  IP попадает в блочные списки ещё до вас. Проверка: IP не должен быть в
  спам-листах и должен иметь «чистую» историю в WHOIS.

## Шаг 2. Установка Xray и генерация ключей

Официальный скрипт (ветка 25.x):

```bash
bash -c "$(curl -L https://github.com/XTLS/Xray-install/raw/main/install-release.sh)" @ install
```

Генерируем пару REALITY-ключей и UUID:

```bash
xray x25519                    # → Private key / Public key
cat /proc/sys/kernel/random/uuid   # → UUID клиента
openssl rand -hex 8            # → shortId
```

Всё это нужно **сразу сохранить**: privateKey — только на сервер,
publicKey и shortId — в конфиг клиента.

## Шаг 3. Конфиг с XHTTP-транспортом

Ключевая новость 2025–2026: XHTTP заменил websocket в роли
«маскировки за CDN/фронтом». WS-потоки ТСПУ и активные зонды различают,
а XHTTP выглядит как обычный HTTP/2-стрим к «большому сайту».

`/usr/local/etc/xray/config.json`:

```json
{
  "log": { "loglevel": "warning" },
  "inbounds": [{
    "listen": "0.0.0.0",
    "port": 443,
    "protocol": "vless",
    "settings": {
      "clients": [{
        "id": "<UUID>",
        "flow": "xtls-rprx-vision",
        "email": "me@habrforever"
      }],
      "decryption": "none"
    },
    "streamSettings": {
      "network": "xhttp",
      "security": "reality",
      "realitySettings": {
        "dest": "www.microsoft.com:443",
        "serverNames": ["www.microsoft.com"],
        "privateKey": "<X25519 PRIVATE>",
        "shortId": ["<SHORTID>"]
      }
    }
  }],
  "outbounds": [
    { "protocol": "freedom", "tag": "direct" },
    { "protocol": "blackhole", "tag": "block" }
  ],
  "routing": {
    "rules": [
      { "ip": ["geoip:private"], "outboundTag": "block" },
      { "protocol": ["bittorrent"], "outboundTag": "block" }
    ]
  }
}
```

Критично:

- **dest** — реальный крупный сайт с TLS 1.3 + H2, доступный **с вашего
  сервера**. НЕ ваш домен, НЕ Cloudflare-домен, НЕ российский. Проверка:
  `curl -sI https://www.microsoft.com` с VPS должен отвечать 200;
- **flow: xtls-rprx-vision** — без него REALITY «гуляет» и детектится;
- **shortId** — не пустой, как в старых гайдах 2023-го.

```bash
systemctl restart xray && systemctl enable xray
xray run -test -c /usr/local/etc/xray/config.json   # проверка конфига
```

## Шаг 4. Клиент 2026

| Платформа | Клиент | Что вставить |
| --- | --- | --- |
| Windows | v2rayN / Nekoray | `vless://uuid@ip:443?security=reality&sni=www.microsoft.com&fp=chrome&pbk=<pub>&sid=<shortid>&type=xhttp&flow=xtls-rprx-vision` |
| Android | v2rayNG / Hiddify | то же, fingerprint `chrome` |
| iOS | Streisand / Shadowrocket | только зарубежный Apple ID |
| macOS | Hiddify / V2Box | `utls fingerprint: chrome` |
| Linux | sing-box / Xray | конфиг как сервер, но outbound |

uTLS fingerprint **обязательно** `chrome` (или `firefox`) — это то,
по чему активный зонд отличает «человека» от «бота». Старые клиенты с
fingerprint `random` или без uTLS — детектятся.

## Шаг 5. Проверка, что всё работает

```bash
# на сервере: xray слушает?
ss -tlnp | grep :443
# снаружи: TLS-рукопожатие выглядит как «сайт-маскировка»?
openssl s_client -connect <VPS-IP>:443 -servername www.microsoft.com </dev/null 2>/dev/null | head -8
# клиент: traceroute трафика
blockcheck <VPS-IP>          # от ValdikSS: показывает, что режет ТСПУ
```

Правильное поведение `openssl s_client`: вы должны увидеть **сертификат
www.microsoft.com**, а не свой. Это и есть маскировка REALITY: зонд,
который не знает ключей, видит «обычный Microsoft».

## Шаг 6. Что делать, когда «не коннектится»

Разбор из практики редакции, по частоте:

1. **dest недоступен с VPS** → REALITY не может «украсть» handshake;
   меняйте dest или хостера;
2. **serverNames ≠ SNI в dest** → handshake не совпадает, зонд режет;
3. **fingerprint клиента не uTLS-chrome** → активный зонд детектит;
4. **XHTTP не поддерживается старым клиентом** → обновляйтесь, в 2026-м
   «старый клиент» — это маркер «меня забанят»;
5. **IP в блочных списках** → меняйте VPS (проверка: `bgp.tools`,
   `abuseipdb.com`);
6. **порт 443 занят nginx'ом** → REALITY конфликтует с вашим сайтом;
   тогда XHTTP + ws за nginx, либо полностью убирайте веб-сервер.

## Что изменилось с 2023 (обзор 24 статей архива по VLESS)

- websocket-транспорт детектится → XHTTP;
- fingerprint `random` детектится → uTLS-chrome обязательно;
- «shortId пустой» из старых гайдов → теперь не пустой;
- панели уязвимы → голый Xray для 1–2 пользователей;
- провайдеры VPS массово «чистят» IP-диапазоны от прокси → проверка
  истории IP стала обязательным шагом;
- blockcheck из «опции» стал «шагом 0»: сначала проверить, что именно
  режет ваш провайдер.

## Чек-лист 2026

- [ ] Debian 13 / Ubuntu 24.04, Xray 25.x
- [ ] dest — реальный крупный сайт, доступный с VPS
- [ ] shortId непустой, privateKey не «светится»
- [ ] XHTTP (не ws), fingerprint chrome на клиенте
- [ ] блок private/bittorrent в routing
- [ ] blockcheck перед настройкой
- [ ] IP VPS чистый (не из «прокси-продажи»)
- [ ] никаких панелей, если не нужны multi-user/лимиты

## Вердикт

VLESS+REALITY в 2026 — самый живучий транспорт из всех, что мы видели в
116 статьях архива, но за три года он оброс обязательными требованиями,
о которых старые гайды молчат. Голый Xray с XHTTP — минимальный,
дешёвый и устойчивый вариант для 90% случаев. Панель — только если
вы правда раздаёте VPN семье и друзьям и понимаете, что берёте на
себя ещё один веб-сервис с уязвимостями.

---
