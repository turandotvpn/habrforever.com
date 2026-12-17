---
id: "990330"
title: "How to access Claude (web/api) from Russia in 2024? — актуализация 2026"
topic: vless
original_author: ""
original_url: https://habr.com/ru/articles/990330/
original_year: 2026
original_status: ЖИВА
wayback: 
updated: 2026-11
---

# How to access Claude (web/api) from Russia in 2024?

> **Архивное переиздание с актуализацией.** Оригинал опубликован на Habr (2026), автор — неизвестен. оригинал доступен на Habr по состоянию на ноябрь 2026. Ниже — редакция ноября 2026: что работает сейчас, что изменилось и как правильно повторить рецепт сегодня. Полный текст оригинала — в конце, без купюр.

## TL;DR — версия 2026

VLESS+REALITY (Xray) в 2026 — главный рекомендованный способ: маскировка под TLS к чужому крупному сайту, активное зондирование не проходит, домен и сертификат не нужны.

Оригинал попал в первую волну статей о VLESS+Reality — и с тех пор подход не просто выжил, а стал стандартом: фактическим стандартом антицензурного туннелирования в 2026 стал VLESS + REALITY (Xray-core): он маскируется под обычный HTTPS-трафик к крупному сайту и не требует собственного домена и сертификата; по данным РКН, за 2025 год в России заблокировано 258 VPN-сервисов, и почти все выжившие сервисы сидят именно на Xray. Что изменилось с публикации: пару-тройку версий Xray-ядра, новые клиенты, панели 3x-ui/Marzban с автонастройкой Reality, и — увы — статья о том, как это ставить, стала легальной мишенью (российские сайты и сами хабр-авторы начали массово удалять статьи о VPN (статьи отдают HTTP 451 «удалена по юридическим причинам») — именно поэтому появляются проекты-архивы вроде этого).

## Статус оригинала

- URL: https://habr.com/ru/articles/990330/
- Статус на Habr: **ЖИВА**
- Картинки: 12/12 сохранено локально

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

## Иллюстрации из оригинала

![](images/img_01_374403d2.png)
![](images/img_02_bc60f405.png)
![](images/img_03_f2f05a79.png)
![](images/img_04_9f304949.png)
![](images/img_05_949947e4.png)
![](images/img_06_3ba6d083.png)
![](images/img_07_a9ee598e.png)
![Главное меню API Anthropic](images/img_08_47e0e4e2.png)
![Панель вашего баланса на API Anthropic](images/img_09_30489bf3.png)
![](images/img_10_9bae34a4.png)
![Пример поиска посредников для оплаты подписки на plati.ru](images/img_11_f3795f3e.png)
![Пример поиска посредников для оплаты подписки на avito.ru](images/img_12_6aa5229c.png)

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

#### Introduction

Accessing Claude from Russia might seem like a daunting task due to the service's regional restrictions. In this article, I will explain in detail how to register for the web version and API of Claude, what tools are needed to bypass the restrictions, and how to use the service safely in the future. This guide is based on personal experience and includes registration methods that are current as of late 2024 and have been tested in practice.

After searching Russian-language resources, I realized that there is very little practically useful information, or it might not account for changes in the service's operation. Ordinary users have to gather information piece by piece—from various YouTube videos, forums, or superficial articles.

Therefore, I decided to create an up-to-date guide based on my personal experience and knowledge, taking into account all the pitfalls that an inexperienced Claude user might encounter.

#### Why Claude and not ChatGPT?

For those who stumbled upon this article by chance, or who want to switch from using ChatGPT to Claude, it's perfectly normal to ask, why switch? Well... to be frank, it's hard to call Claude a "ChatGPT killer," as many bloggers or information sources claim. It's more of a magnificent competitor/analogue that has carved out a niche where ChatGPT has weaknesses or performs somewhat worse.

But for clarity, I'd like to highlight the general points on why Claude is a good language model:

-

**Context Memory Size:**Claude can hold 200K tokens of information in its dialogue memory (approximately ~150,000 words). This allows you to upload entire books, documentation, or large code snippets from your project.

-

**High-Quality Russian Language:**From personal experience, I've noticed that Claude understands and responds in Russian very naturally, unlike ChatGPT (whose text sometimes resembles a machine translation).

-

**Advanced Programming:**Claude demonstrates a high level of proficiency in writing code using various programming languages and frameworks, significantly outperforming ChatGPT-4 in benchmarks. Thanks to its developed creative abilities, it is particularly good at frontend development tasks.

-

**Emotional Intelligence:**Claude is surprisingly insightful in its communication with the user. It not only generates emotionally rich and deep responses but is also capable of reading the user's mood during a dialogue and taking it into account in its answers. It feels like communicating with a person, not a machine.

-

**Creative Abilities:**Claude possesses impressive creative capabilities. It is effective not only in technical tasks but also in creative ones: it helps with application design, generating unconventional ideas, and their critical analysis. For example, one Twitter user is experimenting with using neural networks for construction in Minecraft, and the latest versions of Claude show visually stunning results compared to other models.

-

**Artifacts System:**Artifacts in Claude are a kind of code interpreter provided in a separate pop-up window on the website. This allows you to create prototypes of functions or applications and immediately see the results of their work. The functionality also extends to creating diagrams, graphs, images, animations, and formatted text.

-

**Flexible User Limits:**Unlike ChatGPT with its fixed limits (e.g., 25–30 requests per certain period), Claude uses a dynamic system to determine the available number of messages. It considers both the overall system load and the intensity of your work, which usually depends on the amount of context memory used.

Of course, many more distinctive points could be added here... but I don't want to clutter the article too much. I'm sure you've grasped the general concept of Claude's strengths.

---

#### Preparing for Registration

To start working with Claude, you need to create an account on the claude.ai website. However, the registration process has some nuances. Here's what you'll need:

1.

**VPN.**To use Claude, you need to connect from one of the "allowed countries." The easiest way to bypass this restriction is to use a VPN service.

1.

**Gmail account.**During registration, you can only specify an email address in the Gmail.com domain. Other services (Mail.ru, Yandex, less-known foreign email providers) will not work. If you don't have a suitable email, you'll have to create a new one.

1.

**Virtual foreign number.**To confirm your registration, you need to enter a phone number. Russian numbers will not work, so use any foreign virtual number. You will only need it once.

UPD: Some services have become available for Claude over time. Considering the issues with Google accounts (duplicate accounts are blocked in Russia), I recommend using "protonmail"—it's free, available for Claude, and not subject to blocking.

#### Security Recommendations

However, there is a chance that while using your account, you might unexpectedly face the unpleasant situation of being blocked for "suspicious activity." Moreover, this can happen abruptly, without any apparent reason or warning.

Therefore, to reduce the risk of your account being blocked, I advise following a few rules:

1.

**Use a reliable VPN.**Try to ensure that all requests to the chatbot's website come from the same IP address. For this, it's better to use a paid VPN service (ideally a personal one) rather than free public proxies.

1.

**Don't forget the VPN.**Every time you visit the chatbot's website, check that the VPN is enabled. Even a single connection from a Russian IP address can lead to a block later on.

1.

**Work in a separate browser.**To avoid data leaks that could identify you (cookies/cache, etc.), dedicate a separate browser for working with Claude and use it only for this purpose. The most convenient option is Chrome, as it allows you to save multiple different profiles.

1.

**Be careful with your prompts.**Try not to overload Claude with overly provocative or unethical prompts. Despite the bot's high tolerance, excessive abuse can lead to a block after some time.

---

### Getting Access to the Claude Web Version

It is assumed that you already have a Google account and a working VPN. Otherwise, I recommend you look for articles from other users about the latter.

#### Step-by-step instructions

#### 1. Website Authorization

1.

Go to the website [claude.ai](https://claude.ai)

1.

Click the "Continue with Google" button

1.

Confirm authorization through your Google account

![](images/img_01_374403d2.png)

After this, the site will require you to enter your details: phone number (for SMS confirmation), date of birth, and agreement to the user terms.

By the way, Claude itself is quite picky, so some services that provide virtual numbers may simply not work.

Please do not consider the option I'm suggesting as an advertisement. It has been tested through personal experience and has stood the test of time. Other services either didn't work perfectly, had high rates, or were rejected by Claude with the reason "this number is not suitable for verification."

#### 2. Preparing a Virtual Number

1.

Register on the 365sms service

1.

Top up your balance with the required amount

1.

On the main page, select one of the recommended countries: England, France, Canada.

1.

In the service's search bar, enter "Claude"

1.

Select and pay for a suitable number (cost is about 24 rubles)

*Note: These countries have shown the best results during registration, and they work.*

![](images/img_02_bc60f405.png)

#### 3. Claude Account Registration

1.

Fill out the registration form: - Enter the virtual phone number you received - Specify your date of birth (it is advisable to indicate an age of at least 21) - Accept the license agreement

1.

Click "Send verification code"

1.

Wait for the SMS with the confirmation code (it may take a few minutes)

1.

Enter the received code into the form on the Claude website

![](images/img_03_f2f05a79.png)

![](images/img_04_9f304949.png)

If you did everything correctly, your registration will be approved after entering the confirmation code. Next, you will only be asked to enter your name and promise to use the provided capabilities "responsibly."

![](images/img_05_949947e4.png)

This is approximately what the website page will look like after your registration.

![](images/img_06_3ba6d083.png)

A prompt for the model to tell more about itself, for users who are just starting their journey with AI.

![](images/img_07_a9ee598e.png)

#### Important Notes

-

Anthropic carefully checks phone numbers. Not all virtual numbers are suitable for registration

-

The 365sms.ru service is recommended based on successful personal experience

-

When choosing a country for a virtual number, Western European and North American regions are preferred

-

The waiting time for the SMS with the code can vary, but it usually does not exceed a few minutes

---

### Getting Access to the Claude API Version

Now let's try to get access to the API version of Claude.

>

**Please note:**Claude Web and Claude API (Anthropic) accounts are essentially independent services. Registration and payments made on one platform do not apply to the other.

#### Step-by-step instructions

#### 1. Creating an Anthropic Account

1.

Go to the website [console.anthropic.com](https://console.anthropic.com/)

1.

Click "Continue with Google"

1.

Confirm authorization through your Google account

#### 2. Setting up the Organization

1.

On the "Create your organization" page:

  -

Enter the organization name (can be anything)

  -

In the "Industry" field, select a suitable category (e.g., "Other")

1.

Click "Create Account"

As a result, the basic authorized account will look like this.

![Главное меню API Anthropic](images/img_08_47e0e4e2.png)

*Anthropic API Main Menu*

![Панель вашего баланса на API Anthropic](images/img_09_30489bf3.png)

*Your Anthropic API balance panel*

#### 3. Account Verification

To start using the API version of Claude, you will need to top up your balance and verify your account via SMS confirmation with a foreign phone number.

To top up your balance, I strongly recommend contacting trusted intermediaries. Anthropic accepts a limited list of cards for payment, and many payments may be declined. Intermediaries have significant experience working with the platform and can ensure a successful payment, as well as help with setting up access.

If there are changes on the Anthropic website in the future (requiring confirmation of a virtual phone number via SMS), 365sms.ru may not be suitable in this situation. Unfortunately, it does not have the "Anthropic" service (although it did until recently).

Therefore, I recommend you use another service—[onlinesim.io](https://onlinesim.io/). In the bottom item among all services, you can select "other," and consequently request confirmation from other sites.

As a rule, for verification with Anthropic, I recommend choosing phone numbers from the USA or Canada. In any case, only those worked for me.

![](images/img_10_9bae34a4.png)

---

### Purchasing Claude Subscriptions

If the current functionality of Claude is not enough for you: request limits, limited dialogue memory, and other features—then you should consider purchasing a subscription. The standard functionality of Claude can be expanded with the PRO version for $20 per month for the web version.

A paid subscription provides the following benefits:

-

**Access to the full family of models:**Claude 3.5 Sonnet, Claude 3 Opus, and Claude 3 Haiku

-

**Increased context:**full 200K tokens (free users have less than 60 KB of plain text)

-

**Increased request limits:**an increase of about 5 times, allowing for more than 30 requests with proper use (each model has its own counter)

-

**Additional features:**ability to create projects with uploaded texts and instructions (similar to GPTs), access to alpha features

-

**Priority service:**during high load, paid accounts are less subject to restrictions

The payment process for Claude is significantly different from the ChatGPT experience. Payment is made directly on the Anthropic website (not in Stripe), which creates certain difficulties due to the use of a VPN. In addition, the service accepts a limited list of payment cards for unknown reasons.

My attempts to use other payment methods through Telegram channels (intermediaries for foreign payments) or virtual US cards from Telegram bots turned out to be simply unworkable for Anthropic services. Therefore, I do not recommend experimenting with payment on your own if you are not confident in the reliability of your method.

The most reliable payment method is to contact specialized intermediaries, who can be found on marketplaces like plati.ru and avito.ru. Simply search for "Anthropic," "Claude AI," or "Claude API."

When choosing an offer, pay attention to the description to ensure that you are purchasing a personal subscription to claude.ai, and not access to a shared account or a third-party service with a set of AI models.

*Note: these intermediaries also help with topping up the balance of Anthropic API accounts.*

![Пример поиска посредников для оплаты подписки на plati.ru](images/img_11_f3795f3e.png)

*Example of searching for intermediaries to pay for a subscription on plati.ru*

Example of searching for intermediaries to pay for a subscription on plati.ru

![Пример поиска посредников для оплаты подписки на avito.ru](images/img_12_6aa5229c.png)

*Example of searching for intermediaries to pay for a subscription on avito.ru*

Example of searching for intermediaries to pay for a subscription on avito.ru

#### Important Recommendations

1.

When purchasing a subscription, the intermediary will get temporary access to your account via a code or authorization link. Keep in mind that this access can last for about two weeks (if the seller chooses not to log out), as Claude does not have a "log out from all devices" function.

1.

It is preferable to work with sellers who offer remote activation via remote desktop access. This allows you to:

  -

Maintain full control over the account

  -

Avoid suspicious logins from other IP addresses

1.

If the auto-renewal function is not disabled by the seller after activating the subscription, Anthropic will try to make a payment from the now-invalid card for 10 days. During this time, the subscription will remain on your account. (Not all sellers do this).

1.

If you wish to renew your subscription, it is recommended to create a new account. Advantages:

  -

No accumulated restrictions in the censorship filters

  -

Increased model performance (possibly a way to attract new customers)

  -

Prevention of possible account blocks (which can be spread out over time)

### Conclusion

Over the past few months, I have tried various ways to access Claude and its API, experimenting with subscriptions and payment methods. Based on this experience, I have tried to create a detailed and informative guide that will help you avoid common mistakes and save time and money.

It's important to understand that the Anthropic ecosystem is constantly evolving. What worked yesterday may not work tomorrow. Therefore, I recommend always having a backup plan—alternative access and payment methods, spare accounts, and reliable contacts for intermediaries.

I want to separately note that despite some difficulties in gaining access, Claude is truly worth the effort. It is one of the most powerful and flexible artificial intelligence tools available today, especially if you work with texts, analytics, or programming.

I hope this article helps you successfully start working with Claude and use its capabilities as effectively as possible. If you have any questions or find inaccuracies in this article, please write in the comments; I'm ready to discuss.

