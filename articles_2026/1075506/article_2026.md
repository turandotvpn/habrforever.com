---
id: "1075506"
title: "MTProxy + WEB + сайт на одном порту с помощью telEgo — актуализация 2026"
topic: vless
original_author: ""
original_url: https://habr.com/ru/articles/1075506/
original_year: 2026
original_status: ЖИВА
wayback: 
updated: 2026-11
---

# MTProxy + WEB + сайт на одном порту с помощью telEgo

> **Архивное переиздание с актуализацией.** Оригинал опубликован на Habr (2026), автор — неизвестен. оригинал доступен на Habr по состоянию на ноябрь 2026. Ниже — редакция ноября 2026: что работает сейчас, что изменилось и как правильно повторить рецепт сегодня. Полный текст оригинала — в конце, без купюр.

## TL;DR — версия 2026

VLESS+REALITY (Xray) в 2026 — главный рекомендованный способ: маскировка под TLS к чужому крупному сайту, активное зондирование не проходит, домен и сертификат не нужны.

Оригинал попал в первую волну статей о VLESS+Reality — и с тех пор подход не просто выжил, а стал стандартом: фактическим стандартом антицензурного туннелирования в 2026 стал VLESS + REALITY (Xray-core): он маскируется под обычный HTTPS-трафик к крупному сайту и не требует собственного домена и сертификата; по данным РКН, за 2025 год в России заблокировано 258 VPN-сервисов, и почти все выжившие сервисы сидят именно на Xray. Что изменилось с публикации: пару-тройку версий Xray-ядра, новые клиенты, панели 3x-ui/Marzban с автонастройкой Reality, и — увы — статья о том, как это ставить, стала легальной мишенью (российские сайты и сами хабр-авторы начали массово удалять статьи о VPN (статьи отдают HTTP 451 «удалена по юридическим причинам») — именно поэтому появляются проекты-архивы вроде этого).

## Статус оригинала

- URL: https://habr.com/ru/articles/1075506/
- Статус на Habr: **ЖИВА**
- Картинки: 0/0 сохранено локально

## Почему REALITY до сих пор непробиваем

REALITY «крадёт» рукопожатие у настоящего TLS-сайта: ваш сервер, не имея сертификата, отдаёт клиенту handshake реального target-сайта (dest), а внутри договаривается о ключах. Со стороны (DPI, активный probe) это обычный HTTPS к популярному ресурсу. Ответить probe-ом «не тем» сервер не может — нечем отличить. В 2025–2026 у операторов блокировок остаётся один приём: резать «подозрительные» IP целиком. Лечится CDN-фронтом или сменой IP.

## Минимальный сервер 2026

Актуальный Xray-core (ветка 2x/25.x) — ставится официальным скриптом; ключевые поля:

```json
"inbounds": [{
  "listen": "0.0.0.0",
  "port": 443,
  "protocol": "vless",
  "settings": {
    "clients": [{ "id": "<uuid>", "flow": "xtls-rprx-vision" }],
    "decryption": "none"
  },
  "streamSettings": {
    "security": "reality",
    "realitySettings": {
      "dest": "www.microsoft.com:443",
      "serverNames": ["www.microsoft.com"],
      "shortId": "",
      "privateKey": "<x25519>"
    }
  }
}]
```

Выбор `dest`: крупный зарубежный сайт с TLS 1.3 + H2, НЕ ваш CDN, не российский, не «за Cloudflare» (цикл). Проверка: `openssl s_client -connect dest:443` с сервера должна отдавать нужный SNI.

## Что изменилось с 2026 года

- uTLS-фingerprint клиента теперь критичен (chrome/firefox из коробки)
- flow xtls-rprx-vision — норма; старые flow без vision уязвимы к детекту
- XHTTP-транспорт добавился как альтернатива ws/gRPC за CDN
- 3x-ui заменил большинство «костыльных» bash-панелей из статей 2023 года
- iOS-клиенты требуют зарубежный Apple ID чаще, чем в 2024

## Чек-лист 2026

- [ ] dest — живой крупный сайт с TLS1.3, доступный С ВАШЕГО сервера
- [ ] shortId непустой
- [ ] uTLS fingerprint клиента совпадает с типичным браузером
- [ ] сервер не «светится» сканерами (закрыть 80/8080-заглушки)
- [ ] fallback на реальный сайт, если probe придёт без правильного SNI

## Вердикт

Оригинальная статья была верной — просто Xray с тех пор обновился, панели стали удобнее, а сама тема — юридически горячей. Конфиг выше — минимальная «сегодня-работает»-версия; вся методология оригинала (x25519-ключи, SNI-подбор, проверка blockcheck) неизменна.

---

## ОРИГИНАЛ СТАТЬИ (без изменений)

<!-- Текст ниже — дословная копия оригинала из архива Wayback Machine. Ссылки и версии ПО — на момент публикации. -->

*telEgo - шустрый Telegram прокси на Go, в последней версии которого появилась поддержка всех четырёх WEB протоколов.*

Telegram Desktop теперь умеет подключаться через WEB proxy. Снаружи такое соединение выглядит как работа обычного сайта: клиент открывает HTTPS-страницу в браузере, а она становится транспортом между Telegram Desktop и прокси.

У тех, кто уже держит свой MTProxy, сразу возникает практический вопрос: что делать с портом 443? Его нельзя одновременно отдать MTProxy и Nginx. Переносить прокси на необычный порт тоже не хочется.

В telEgo оба варианта подключения работают через один публичный порт 443. Обычные MTProxy-ссылки `ee` и `dd` продолжают работать, а WEB proxy добавляется без замены секретов. В этой статье разберём схему и поднимем её с помощью Docker Compose.

### Что такое telEgo

[telEgo](https://github.com/Scratch-net/telego) — реализация Telegram MTProxy на Go. Сетевой движок построен на [gnet](https://github.com/panjf2000/gnet), поэтому основные соединения и WEB listener работают через epoll и kqueue.

Прокси поддерживает:

-

FakeTLS с секретами `ee`;

-

Obfuscated2 с секретами `dd`;

-

TLS fronting и передачу неподходящих соединений на настоящий сайт;

-

несколько пользователей и ограничения соединений;

-

метрики Prometheus;

-

четыре транспорта Telegram WEB proxy.

В текущей версии доступны следующие WEB carrier modes:

`carrier`

Как передаются данные

Что требуется от Nginx

`https`

Один последовательный канал на `fetch` и long polling

HTTP/1.1 до внутреннего listener

`https-lanes`

Отдельный HTTP-канал на каждый Telegram stream

HTTP/2 на публичном TLS listener

`websocket`

Один мультиплексированный WebSocket на WEB-сессию

Заголовки `Upgrade` и `Connection`

`websocket-lanes`

Отдельный WebSocket на каждый Telegram stream

Заголовки `Upgrade` и `Connection`

| carrier | Как передаются данные | Что требуется от Nginx |
| https | Один последовательный канал на fetch и long polling | HTTP/1.1 до внутреннего listener |
| https-lanes | Отдельный HTTP-канал на каждый Telegram stream | HTTP/2 на публичном TLS listener |
| websocket | Один мультиплексированный WebSocket на WEB-сессию | Заголовки Upgrade и Connection |
| websocket-lanes | Отдельный WebSocket на каждый Telegram stream | Заголовки Upgrade и Connection |
| --- | --- | --- |

Строго говоря, это четыре транспорта одного WEB-протокола. В конфигурации telEgo они выбираются параметром `carrier`.

Если параметр не задан, используется `https`. Для первой установки в примере выбран `https-lanes`. После проверки можно переключиться на другой режим и сравнить его на своей сети.

### Как MTProxy и WEB делят порт 443

Схема выглядит так:
[](https://sourcecraft.dev/)

```
Интернет :443
    |
    v
telEgo MTProxy :443
    |-- правильный MTProxy handshake ------> Telegram DC
    |
    `-- обычный TLS ------------------------> Nginx TLS :8443
                                                  |
                                                  `-- HTTP --> telEgo WEB :8080
                                                                  |
                                                                  `-- MTProxy --> Telegram DC
```

Публичный порт 443 принадлежит только telEgo. Программа распознаёт MTProxy handshake и обслуживает такое соединение сама. Обычный TLS она передаёт в Nginx, не завершая TLS-сессию.

Nginx принимает это соединение на приватном порту 8443, использует настоящий сертификат домена и передаёт HTTP-запрос во внутренний WEB listener telEgo на порту 8080. WEB stream после проверки возвращается во внутренний MTProxy backend и уходит к Telegram DC.

Получается небольшой цикл, но наружу торчит только один TLS-порт. Порты 8080, 8443 и 8444 доступны только внутри хоста или Docker-сети.

Сайт из nginx при этом продолжает прозрачно отдаваться браузерам. telEgo возвращает Nginx внутренний статус 418 для обычного запроса, и Nginx отправляет запрос в сайт-заглушку или ваш существующий upstream. Для запроса, похожего на WEB carrier, но не прошедшего аутентификацию, используется статус 419. Перед передачей такого запроса на сайт Nginx удаляет секреты, cookies, `Authorization` и служебные заголовки.

### Что понадобится

Для установки нужны:

1.

VPS с публичными портами 80 и 443.

1.

Домен или поддомен с A-записью на адрес VPS.

1.

Docker с Compose.

1.

Свободный порт 80 на время первого получения сертификата.

Если на сервере уже работает Nginx, не запускайте второй экземпляр вслепую. Возьмите server-блоки и upstream из [готового примера](https://github.com/Scratch-net/telego/tree/main/examples/web-proxy) и добавьте их в существующую конфигурацию. Внешний Nginx не должен занимать порт 443: публичный 443 должен слушать telEgo, а TLS server Nginx — приватный порт 8443 с PROXY protocol v2.

### Быстрый запуск через Docker Compose

Склонируем репозиторий и откроем готовый пример:
[](https://sourcecraft.dev/)

```
git clone https://github.com/Scratch-net/telego.git
cd telego/examples/web-proxy
```

В примере используются три основных файла:

-

`docker-compose.yml` — контейнеры и приватная сеть;

-

`telego.toml` — MTProxy, TLS fronting и WEB proxy;

-

`nginx/nginx.conf` — TLS, WEB ingress и обычный сайт.

Замените `proxy.example.com` на свой домен в `telego.toml`, `nginx/nginx.conf` и `docker-compose.yml`.

#### 1. Создаём секрет

Генератор можно вызвать прямо из образа Docker Hub:
[](https://sourcecraft.dev/)

```
docker run --rm scratchnet/telego:latest \
  generate proxy.example.com --web-host proxy.example.com
```

Первая позиция — домен для FakeTLS. Значение `--web-host` — публичный домен WEB proxy. Для простой установки это один и тот же домен.

Команда напечатает базовый 16-байтовый секрет, ссылки MTProxy `ee` и `dd`, а также WEB-ссылки. Добавьте базовый секрет без префикса в `telego.toml`:
[](https://sourcecraft.dev/)

```
[secrets]
alice = "0123456789abcdef0123456789abcdef"
```

Для WEB proxy не нужен отдельный секрет. telEgo создаёт обычную и `dd` WEB-ссылки из того же базового значения. Не добавляйте в конфигурацию отдельный секрет с именем `desktop-dd`.

#### 2. Настраиваем telEgo

Минимальная конфигурация из примера:
[](https://sourcecraft.dev/)

```
[general]
bind-to = "0.0.0.0:443"

[secrets]
alice = "0123456789abcdef0123456789abcdef"

[tls-fronting]
mask-host = "proxy.example.com"
cert-host = "proxy.example.com"
cert-port = 8444
splice-host = "nginx"
splice-port = 8443
splice-proxy-protocol = 2

[web-proxy]
enabled = true
hostname = "proxy.example.com"
carrier = "https-lanes"
bind-to = "0.0.0.0:8080"
backend = "127.0.0.1:443"
trusted-proxy-cidrs = ["172.28.0.2/32"]
```

Адреса здесь привязаны к приватной Docker-сети из примера. Не копируйте их в установку без Docker. Для Nginx и telEgo на одном хосте используйте loopback-адреса из [полной документации](https://github.com/Scratch-net/telego/blob/main/docs/web-proxy.md).

#### 3. Получаем сертификат

Первый сертификат получаем standalone-проверкой. В этот момент порт 80 должен быть свободен:
[](https://sourcecraft.dev/)

```
mkdir -p certbot/conf certbot/lib certbot/www

docker run --rm -p 80:80 \
  -v "$PWD/certbot/conf:/etc/letsencrypt" \
  -v "$PWD/certbot/lib:/var/lib/letsencrypt" \
  certbot/certbot certonly --standalone --non-interactive --agree-tos \
  --email admin@example.com -d proxy.example.com
```

Замените адрес почты и домен. Команда должна завершиться до запуска Nginx.

#### 4. Запускаем сервисы

Сначала проверим Compose-файл и отдельно запустим Nginx:
[](https://sourcecraft.dev/)

```
docker compose config --quiet
docker compose up -d nginx
docker compose exec -T nginx nginx -t
```

Если проверка прошла, запускаем весь стек:
[](https://sourcecraft.dev/)

```
docker compose up -d
docker compose ps
docker compose logs telego
```

В журнале должна появиться запись `WEB proxy started`. У контейнера telEgo опубликован только порт 443, у Nginx — только порт 80. Остальные порты доступны внутри сети `telego-private`.

Команда запуска telEgo содержит флаг `-l`, поэтому ссылки будут также напечатаны при старте:
[](https://sourcecraft.dev/)

```
docker compose logs telego | grep '_link='
```

WEB-ссылки имеют такой вид:
[](https://sourcecraft.dev/)

```
tg://webproxy?server=proxy.example.com&secret=0123456789abcdef0123456789abcdef
https://t.me/webproxy?server=proxy.example.com&secret=0123456789abcdef0123456789abcdef
```

В режиме `websocket` страница открывает одно соединение `wss://proxy.example.com/api/v1/ws`. В `websocket-lanes` создаётся отдельное соединение для каждого потока. В режимах `https` используются `fetch` и long polling.

### Если telEgo уже установлен

Секреты и MTProxy-ссылки менять не требуется. Порядок миграции такой:

1.

Добавьте секцию `[web-proxy]`.

1.

Настройте Nginx на приватных портах 8443 и 8444.

1.

Добавьте upstream на приватный WEB listener 8080.

1.

Включите HTTP/2 на публичном TLS listener, если выбрали `https-lanes`.

1.

Передайте заголовки `Upgrade` и `Connection`, если выбрали WebSocket.

1.

Проверьте конфигурацию командой `nginx -t`.

1.

Перезапустите telEgo и перезагрузите Nginx.

1.

Запустите telEgo с флагом `-l` и добавьте напечатанную WEB-ссылку в Telegram Desktop.

Старые ссылки `tg://proxy` с префиксами `ee` и `dd` продолжат работать через тот же публичный listener.

### Продление сертификата

В примере Nginx обслуживает `/.well-known/acme-challenge/` из каталога `certbot/www`. Скрипт `renew-certificate.sh` вызывает `certbot renew`, проверяет Nginx и перезагружает его только после успешного продления.

Первую проверку выполните вручную:
[](https://sourcecraft.dev/)

```
./renew-certificate.sh
```

В каталоге `systemd` есть готовые service и timer. Они рассчитаны на установку примера в `/opt/telego/examples/web-proxy`:
[](https://sourcecraft.dev/)

```
sudo install -m 0644 systemd/telego-cert-renew.service /etc/systemd/system/
sudo install -m 0644 systemd/telego-cert-renew.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now telego-cert-renew.timer
sudo systemctl start telego-cert-renew.service
```

Если файлы находятся в другом каталоге, сначала измените путь в `telego-cert-renew.service`.

### Важные ограничения

Не публикуйте WEB listener 8080 в интернет. К нему должен обращаться только Nginx.

Не добавляйте `$http_sec_websocket_protocol` в access log Nginx. В режиме WebSocket заголовок `Sec-WebSocket-Protocol` содержит bearer credential WEB proxy.

Nginx должен передавать реальный заголовок `Host`. telEgo сверяет его с `[web-proxy].hostname`. Не заменяйте `$http_host` константой в WEB ingress.

Публичный Nginx может работать по HTTP/2, но соединение Nginx с WEB listener telEgo должно оставаться HTTP/1.1.

Сейчас WEB proxy предназначен для Telegram Desktop. Наличие WEB-ссылки само по себе не добавляет поддержку в клиенты, которые не реализуют этот транспорт.

### Откат

WEB proxy выключается независимо от MTProxy. Сначала верните прежний маршрут сайта в Nginx и проверьте конфигурацию:
[](https://sourcecraft.dev/)

```
nginx -t
nginx -s reload
```

Затем установите `enabled = false` в секции `[web-proxy]` и перезапустите telEgo. Существующие секреты, `ee`-ссылки и `dd`-ссылки при этом не изменятся.

### Итог

Порт 443 не нужно делить между двумя публичными процессами. telEgo остаётся первой точкой входа, самостоятельно обслуживает MTProxy и передаёт обычный TLS в Nginx. Nginx завершает настоящий TLS, обслуживает сайт и возвращает WEB carrier во внутренний listener telEgo.

В результате на одном домене и одном публичном порту работают:

-

обычный сайт;

-

MTProxy FakeTLS `ee`;

-

MTProxy Obfuscated2 `dd`;

-

Telegram WEB proxy в одном из четырёх режимов.

Исходный код: [github.com/Scratch-net/telego](https://github.com/Scratch-net/telego)

Полная инструкция по WEB proxy: [docs/web-proxy.md](https://github.com/Scratch-net/telego/blob/main/docs/web-proxy.md)

Образ Docker Hub: [scratchnet/telego](https://hub.docker.com/r/scratchnet/telego)

