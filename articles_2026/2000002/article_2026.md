---
id: "2000002"
title: "AmneziaWG в 2026: WireGuard, который не блокируют — полный практический гайд"
topic: wireguard
original_author: "habrforever"
original_url:
original_year: 2026
original_status: ЖИВА
wayback:
updated: 2026-11
bespoke: true
---

# AmneziaWG в 2026: WireGuard, который не блокируют — полный практический гайд

> **Оригинальная статья архива.** Про WireGuard у нас 8 статей, и почти
> все они заканчиваются одинаково: «в России WireGuard блокируется, нужен
> обход». Про сам обход в архиве есть только упоминания. Это первый
> полноценный гайд по AmneziaWG — форку WireGuard с обфускацией.
> Редакция habrforever, ноябрь 2026.

## TL;DR

AmneziaWG — форк WireGuard, в котором пакеты выглядят как «мусор»: нет
фиксированного хендшейка, есть мусорные пакеты (junk packets), случайные
заголовки, нестандартные размеры. Для DPI это не WireGuard. Цена —
совместимость только с AmneziaWG-клиентами (не с ванильным WireGuard) и
чуть больше CPU. Ставится за 10 минут на VPS, клиенты — Amnezia VPN
(все платформы) или ядро `amneziawg-go` + `awg-quick`.

## Почему ванильный WireGuard в 2026 не работает

WireGuard — гениально простой протокол: 4 типа сообщений, фиксированные
размеры, узнаваемый `msg_type` в первых байтах, handshake 148 байт.
Именно эта простота — подарок для DPI. ТСПУ (см. наш разбор 1095490)
детектит WireGuard по трём признакам:

1. **первый пакет** — 148 байт с `msg_type=1` в младших битах;
2. **фиксированный размер** handshake;
3. **отсутствие TLS-заголовков** там, где они ожидаются (443-й порт
   без TLS — подозрительно).

Все три признака легко проверяются в потоке. Отсюда «WireGuard режут
по хендшейку» — не миф, а инженерное следствие дизайна.

## Что делает AmneziaWG

AmneziaWG добавляет к WireGuard четыре обфускационных параметра:

| Параметр | Что делает | Значение по умолчанию |
| --- | --- | --- |
| `Jc` | число junk-пакетов перед handshake | 4–6 |
| `Jmin`/`Jmax` | размер junk-пакетов | 50 / 1000 |
| `S1`/`S2` | сдвиг заголовков init/response | 30 / 100 |
| `H1`–`H4` | маскировка типов сообщений (подмена `msg_type`) | 1, 2, 3, 4 → случайные |

Плюс случайное выравнивание пакетов. В итоге DPI видит поток случайных
пакетов, который не совпадает ни с одним известным протоколом. ТСПУ
такой трафик обычно пропускает: блокировать всё «непонятное» — значит
положить пол-интернета.

## Шаг 1. Сервер

```bash
# Debian 13 / Ubuntu 24.04
apt update && apt install -y curl gnupg2

# официальный репозиторий AmneziaWG
curl -fsSL https://repo.amnezia.org/amneziawg.gpg | gpg --dearmor -o /usr/share/keyrings/amneziawg.gpg
echo "deb [signed-by=/usr/share/keyrings/amneziawg.gpg] https://repo.amnezia.org/debian any main" \
  > /etc/apt/sources.list.d/amneziawg.list
apt update && apt install -y amneziawg

# включаем форвардинг
echo 'net.ipv4.ip_forward=1' >> /etc/sysctl.d/99-amneziawg.conf
sysctl -p /etc/sysctl.d/99-amneziawg.conf
```

## Шаг 2. Ключи

```bash
wg genkey | tee server.key | wg pubkey > server.pub
wg genkey | tee client.key | wg pubkey > client.pub
```

## Шаг 3. Конфиг сервера

`/etc/amnezia/amneziawg/awg0.conf`:

```ini
[Interface]
Address = 10.8.0.1/24
ListenPort = 51820
PrivateKey = <server.key>

# обфускация — эти четыре строки и есть весь AmneziaWG
Jc = 5
Jmin = 50
Jmax = 1000
S1 = 30
S2 = 100
H1 = 1234567
H2 = 2345678
H3 = 3456789
H4 = 4567890

PostUp = iptables -A FORWARD -i awg0 -j ACCEPT; \
         iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE
PostDown = iptables -D FORWARD -i awg0 -j ACCEPT; \
           iptables -t nat -D POSTROUTING -o eth0 -j MASQUERADE

[Peer]
PublicKey = <client.pub>
AllowedIPs = 10.8.0.2/32
```

```bash
systemctl enable --now awg-quick@awg0
```

## Шаг 4. Клиент

**Вариант А — Amnezia VPN (рекомендую новичкам).** Официальный клиент
для Windows/macOS/Linux/Android/iOS. Импортирует конфиг, сам поднимает
ядро. В App Store клиент живёт под иностранным Apple ID — российский
аккаунт его не видит (см. нашу статью 1016186 про удаления).

**Вариант Б — `amneziawg-go` + `awg-quick` (для роутеров/Linux).**
Тот же конфиг, что сервер, но `[Peer]` — сервер:

```ini
[Interface]
PrivateKey = <client.key>
Address = 10.8.0.2/32
DNS = 10.8.0.1

Jc = 5
Jmin = 50
Jmax = 1000
S1 = 30
S2 = 100
H1 = 1234567
H2 = 2345678
H3 = 3456789
H4 = 4567890

[Peer]
PublicKey = <server.pub>
Endpoint = <VPS-IP>:51820
AllowedIPs = 0.0.0.0/0, ::/0
PersistentKeepalive = 25
```

**Важно:** параметры `Jc/Jmin/Jmax/S1/S2/H1–H4` должны совпадать на
обеих сторонах. Это не секреты, но расхождение = «коннекта нет».

## Шаг 5. Проверка

```bash
# на сервере
awg show                # handshake есть, transfer растёт
# на клиенте
ping 10.8.0.1
curl -s https://ifconfig.me   # должен вернуть IP VPS
```

Если handshake есть, но трафик не идёт — почти всегда `iptables`/
`nftables`: MASQUERADE не применён или `ip_forward` выключен.

## AmneziaWG vs WireGuard vs VLESS

| | WireGuard | AmneziaWG | VLESS+REALITY |
| --- | --- | --- | --- |
| DPI-устойчивость в РФ | ✗ режется | ✓ проходит | ✓✓ лучшая |
| Скорость | ✓✓ максимум | ✓ почти максимум | ✓ |
| CPU | минимум | +10–20% | +30–50% |
| Клиенты | все | AmneziaWG-совместимые | Xray-совместимые |
| Настройка | 5 мин | 10 мин | 15 мин |
| Маскировка | нет | обфускация | полноценный TLS |

Практический вывод 2026: **AmneziaWG — для «просто чтобы работало
дома и в поездке», VLESS+REALITY — когда провайдер злой и режет всё
подряд**. Держать оба на одном VPS — норма (разные порты, разные
systemd-юниты).

## Что ломается чаще всего

1. **Расхождение параметров обфускации** — конфиги клиента и сервера
   должны быть скопированы с одного образца.
2. **`H1`–`H4` пересекаются с реальными типами WireGuard** — берите
   большие случайные числа, не 1–4.
3. **MTU** — при обфускации пакет растёт на 20–60 байт; ставьте
   `MTU = 1280` в `[Interface]` клиента, если TLS-сайты «висят».
4. **App Store** — российский Apple ID не показывает Amnezia VPN;
   нужен иностранный (или Android APK с GitHub).
5. **VPS с «грязным» IP** — та же история, что с REALITY: проверяйте
   IP перед покупкой.

## Чек-лист

- [ ] установлен `amneziawg` из официального репозитория
- [ ] `Jc/Jmin/Jmax/S1/S2/H1–H4` одинаковые на сервере и клиенте
- [ ] `ip_forward=1` и MASQUERADE настроены
- [ ] MTU 1280 на клиенте (если сайты «висят»)
- [ ] клиент Amnezia VPN установлен из зарубежного стора
- [ ] проверено: `curl ifconfig.me` возвращает IP VPS

## Вердикт

AmneziaWG — это «WireGuard для 2026 года»: та же скорость и простота,
но с обфускацией, которая делает его невидимым для ТСПУ. Это не
серебряная пуля — при целенаправленной охоте за вашим IP его тоже
найдут, — но для домашнего VPN, поездок и «чтобы не резали WireGuard
по хендшейку» это лучший вариант из существующих. 8 статей архива про
WireGuard теперь наконец имеют практическое продолжение.

---
