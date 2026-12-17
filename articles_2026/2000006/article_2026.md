---
id: "2000006"
title: "sing-box в 2026: универсальный клиент-сервер, который заменяет всё"
topic: wireguard
original_author: "habrforever"
original_url:
original_year: 2026
original_status: ЖИВА
wayback:
updated: 2026-11
bespoke: true
---

# sing-box в 2026: универсальный клиент-сервер, который заменяет всё

> **Оригинальная статья архива.** В архиве 8 статей по WireGuard, 24 по
> VLESS, 10 по DPI — и все они используют разные клиенты: v2rayN, Nekoray,
> Hiddify, AmneziaVPN, штатные клиенты протоколов. sing-box объединяет
> всё: один бинарник, один конфиг JSON, поддержка 10+ протоколов,
> TUN-режим для «всего устройства». Редакция habrforever, ноябрь 2026.

## TL;DR

sing-box — «швейцарский нож» прокси-протоколов: клиент и сервер в одном
бинарнике. Поддерживает VLESS+REALITY, Hysteria2, Shadowsocks-2022,
Trojan, WireGuard/AmneziaWG, VMess, TUIC. Ключевая фича — **TUN-режим**:
перехватывает **весь** трафик устройства (как VPN), с гибкой маршрутизацией
по доменам/IP/гео. Работает на Windows/macOS/Linux/Android/iOS.
GUI-клиенты (Hiddify, SFA/SFI, NekoBox) — это обёртки над sing-box.

## Почему sing-box, а не Xray/v2ray-core

| | Xray-core | sing-box |
| --- | --- | --- |
| Протоколы | VLESS/VMess/Trojan/SS (+REALITY) | + Hysteria2, TUIC, WireGuard, SSH |
| TUN-режим | нет (нужен tun2socks) | встроен |
| Маршрутизация | geoip/geosite | rule-set (srs), домены, IP, гео, порт, протокол |
| Платформы | Linux/Windows/macOS | + Android (SFA), iOS (SFI) |
| Конфиг | JSON | JSON (строже валидируется) |
| Производительность | высокая | сопоставимая, местами выше |

Xray-ядро остаётся **эталоном для VLESS+REALITY** (см. 2000001) — новые
фичи REALITY появляются там первыми. sing-box — **лучший клиент**, потому
что один конфиг работает на всех устройствах и всех протоколах.

## Установка

```bash
# Debian/Ubuntu (официальный репозиторий)
bash <(curl -fsSL https://sing-box.app/deb-install.sh)
# или скачать с GitHub Releases и распаковать
```

GUI-клиенты на базе sing-box: **Hiddify** (кросс, проще всего), **SFA**
(Android), **SFI** (iOS), **NekoBox** (Android, более гибкий).

## Сервер: VLESS+REALITY (аналог 2000001)

`/etc/sing-box/config.json`:

```json
{
  "log": { "level": "warn" },
  "inbounds": [{
    "type": "vless",
    "tag": "vless-in",
    "listen": "::",
    "listen_port": 443,
    "users": [{
      "uuid": "<UUID>",
      "flow": "xtls-rprx-vision"
    }],
    "tls": {
      "enabled": true,
      "server_name": "www.microsoft.com",
      "reality": {
        "enabled": true,
        "handshake": { "server": "www.microsoft.com", "server_port": 443 },
        "private_key": "<X25519 PRIVATE>",
        "short_id": ["<SHORTID>"]
      }
    }
  }],
  "outbounds": [
    { "type": "direct", "tag": "direct" },
    { "type": "block", "tag": "block" }
  ],
  "route": {
    "rules": [{ "ip_is_private": true, "outbound": "block" }]
  }
}
```

```bash
sing-box check -c /etc/sing-box/config.json   # валидация
systemctl enable --now sing-box
```

Генерация ключей:

```bash
sing-box generate uuid
sing-box generate reality-keypair
sing-box generate rand --hex 8     # shortId
```

## Клиент: TUN + маршрутизация

Главная сила sing-box. Конфиг клиента:

```json
{
  "log": { "level": "warn" },
  "dns": {
    "servers": [
      { "tag": "remote", "address": "https://1.1.1.1/dns-query", "detour": "proxy" },
      { "tag": "local", "address": "local", "detour": "direct" }
    ],
    "rules": [
      { "rule_set": ["geosite-ru"], "server": "local" }
    ]
  },
  "inbounds": [{
    "type": "tun",
    "tag": "tun-in",
    "address": ["172.19.0.1/30"],
    "auto_route": true,
    "strict_route": true,
    "stack": "mixed"
  }],
  "outbounds": [
    { "type": "vless", "tag": "proxy", "server": "<VPS>", "server_port": 443,
      "uuid": "<UUID>", "flow": "xtls-rprx-vision",
      "tls": { "enabled": true, "server_name": "www.microsoft.com",
               "utls": { "enabled": true, "fingerprint": "chrome" },
               "reality": { "enabled": true, "public_key": "<PUB>",
                            "short_id": "<SID>" } } },
    { "type": "direct", "tag": "direct" }
  ],
  "route": {
    "auto_detect_interface": true,
    "rules": [
      { "rule_set": ["geosite-ru", "geoip-ru"], "outbound": "direct" },
      { "rule_set": ["geosite-category-ads"], "outbound": "block" }
    ],
    "rule_set": [
      { "tag": "geosite-ru", "type": "remote", "format": "binary",
        "url": "https://raw.githubusercontent.com/SagerNet/sing-geosite/rule-set/geosite/geosite-ru.srs",
        "download_detour": "direct" },
      { "tag": "geoip-ru", "type": "remote", "format": "binary",
        "url": "https://raw.githubusercontent.com/SagerNet/sing-geoip/rule-set/geoip/geoip-ru.srs",
        "download_detour": "direct" },
      { "tag": "geosite-category-ads", "type": "remote", "format": "binary",
        "url": "https://raw.githubusercontent.com/SagerNet/sing-geosite/rule-set/geosite/geosite-category-ads-all.srs",
        "download_detour": "direct" }
    ],
    "final": "proxy"
  }
}
```

Что делает:

- **TUN-режим** — весь трафик устройства идёт через sing-box (как VPN);
- **rule-set `.srs`** — бинарные списки доменов/IP, обновляются автоматически;
- **российские домены/IP** → напрямую (не тратим трафик VPS);
- **реклама** → блокируется;
- **всё остальное** → через VLESS+REALITY;
- **DNS** — российские домены через локальный DNS, зарубежные — через
  DoH в туннеле (без утечек).

Это уже **почти готовый «прозрачный обход»** из статьи 270657, только
без OpenWrt — просто на ноутбуке/телефоне.

## Клиент на Android: SFA / NekoBox

Приложение импортирует тот же JSON-конфиг (или подписку с 3x-ui).
Кнопка «TUN» поднимает VPN-интерфейс. Отличие от «голого прокси»:
весь трафик устройства (включая приложения без поддержки прокси)
идёт через туннель.

## Клиент на iOS: SFI

То же самое, но требует App Store и, как обычно, зарубежного Apple ID
(см. статью 1016186).

## Hysteria2 в том же конфиге

sing-box поддерживает Hysteria2 как outbound — можно держать оба
протокола на одном VPS и переключаться:

```json
{ "type": "hysteria2", "tag": "hy2", "server": "<VPS>", "server_port": 8443,
  "password": "<пароль>",
  "tls": { "enabled": true, "server_name": "www.microsoft.com" } }
```

И правило маршрутизации: «на мобильной сети — через hy2, на Wi-Fi — через
vless» (по `wifi_ssid`):

```json
{ "wifi_ssid": ["HomeWiFi"], "outbound": "proxy" },
{ "network": "udp", "outbound": "hy2" }
```

## Что ломается чаще всего

1. **`auto_route` не работает на Windows** — запустите от администратора,
   или включите `strict_route: true`;
2. **DNS-утечки** — если `dns.rules` нет, все запросы идут в первый
   сервер; обязательно разделите «ru»/«не-ru»;
3. **MTU** — TUN по умолчанию 9000, на плохих каналах ставьте `mtu: 1400`;
4. **rule-set не скачивается** — `download_detour: direct` требует,
   чтобы GitHub был доступен напрямую; на «белых списках» меняйте
   на `proxy`;
5. **SFA/SFI не видит подписку** — URL подписки должен начинаться с
   `https://`, не `http://`.

## Чек-лист

- [ ] sing-box 1.1x из официального репозитория
- [ ] сервер: REALITY настроен, `sing-box check` валиден
- [ ] клиент: TUN-режим включён, `auto_route: true`
- [ ] rule-set geosite-ru/geoip-ru подключены (не гоняем RU через VPS)
- [ ] DNS разделён (ru локально, не-ru через туннель, DoH)
- [ ] MTU 1400 на плохих каналах
- [ ] конфиг один на все устройства (или подписка с 3x-ui)

## Вердикт

sing-box — это «универсальный адаптер» 2026 года: один конфиг работает
на ноутбуке, телефоне, роутере. Для одиночных протоколов (VLESS) Xray
остаётся эталоном сервера, но клиентом в 2026-м разумно держать именно
sing-box — он же даёт TUN-режим, rule-set и Hysteria2 в одном флаконе.
GUI-обёртки (Hiddify, SFA/SFI) делают его доступным даже тем, кто не
хочет читать JSON.

---
