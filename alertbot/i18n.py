"""Languages and lari (₾) conversion. English and Georgian; add a language by adding a column to TEXT."""

LANGS = ("en", "ka")

# Names people actually type → Yahoo symbols. Keys are lowercase; Georgian works too.
# Georgian companies trade in London, where prices are in pence (GBp).
ALIASES = {
    "bgeo": "BGEO.L", "tbcg": "TBCG.L", "tbc": "TBCG.L",
    "apple": "AAPL", "appl": "AAPL", "nvidia": "NVDA", "tesla": "TSLA", "microsoft": "MSFT", "amazon": "AMZN",
    "google": "GOOGL", "meta": "META", "anthropic": "ANT", "lockheed": "LMT",
    "btc": "BTC-USD", "bitcoin": "BTC-USD", "ბიტკოინი": "BTC-USD",
    "eth": "ETH-USD", "ethereum": "ETH-USD", "ეთერიუმი": "ETH-USD",
    "sol": "SOL-USD", "solana": "SOL-USD",
    "doge": "DOGE-USD", "dogecoin": "DOGE-USD", "xrp": "XRP-USD", "ripple": "XRP-USD",
    "ada": "ADA-USD", "cardano": "ADA-USD", "bnb": "BNB-USD", "ltc": "LTC-USD", "litecoin": "LTC-USD",
    "ton": "TON11419-USD", "toncoin": "TON11419-USD", "trx": "TRX-USD", "tron": "TRX-USD",
    "avax": "AVAX-USD", "avalanche": "AVAX-USD", "dot": "DOT-USD", "polkadot": "DOT-USD",
    "link": "LINK-USD", "chainlink": "LINK-USD", "shib": "SHIB-USD", "pepe": "PEPE24478-USD",
    "gold": "GC=F", "ოქრო": "GC=F", "silver": "SI=F", "ვერცხლი": "SI=F",
    # Georgian spellings of popular companies
    "ეფლი": "AAPL", "ეპლი": "AAPL", "მაიკროსოფტი": "MSFT", "ნვიდია": "NVDA", "ტესლა": "TSLA",
    "ამაზონი": "AMZN", "გუგლი": "GOOGL", "მეტა": "META", "ნეტფლიქსი": "NFLX", "ანთროპიკი": "ANT",
    "ლოკჰიდი": "LMT", "ლოკჰიდ მარტინი": "LMT", "სოლანა": "SOL-USD",
    "საქართველოს ბანკი": "BGEO.L", "ლაიონ ფაინენსი": "BGEO.L", "თიბისი": "TBCG.L",
    # Lari exchange rates (National Bank of Georgia official rate)
    "დოლარი": "USD/GEL", "dollar": "USD/GEL", "usd": "USD/GEL", "usdgel": "USD/GEL", "usd/gel": "USD/GEL",
    "ევრო": "EUR/GEL", "euro": "EUR/GEL", "eur": "EUR/GEL", "eurgel": "EUR/GEL", "eur/gel": "EUR/GEL",
    "ფუნტი": "GBP/GEL", "ფუნტი სტერლინგი": "GBP/GEL", "pound": "GBP/GEL", "gbp": "GBP/GEL",
    "gbpgel": "GBP/GEL", "gbp/gel": "GBP/GEL", "sterling": "GBP/GEL",
}
USD_PRICED = {"GC=F", "SI=F"}                               # gold and silver futures, in dollars
# Lari per one unit of the currency. Rates are published to 4 decimals, so they are shown that way.
LARI_PAIRS = {"USD/GEL": ("USD", "დოლარი"), "EUR/GEL": ("EUR", "ევრო"), "GBP/GEL": ("GBP", "ფუნტი")}

TEXT = {
    "help": {
        "en": """🔔 Price & news alert bot

Price alerts
/add AAPL above 200 – tell me when AAPL is at or above 200
/add BTC-USD below 40000 – crypto works too
💡 Any stock or crypto: use its code, e.g. TSLA, ETH-USD, DOGE-USD, or its name: tesla, ethereum, dogecoin
/add TSLA move 5 – tell me when TSLA moves 5% in a day
Add the word repeat at the end to keep the alert after it fires.

/list – your alerts, with a button to remove each
/count – how many alerts you have
/feedback – tell the developer what to add
/whatif bitcoin 2022 500 – time machine: what if you had invested back then
/digest on – a morning summary every day at 09:00
/remove 3 – remove alert number 3
/price NVDA – current price
/price dollar · /price euro – lari rate (National Bank of Georgia)
50 eur · 50 lari to euro · /convert 100 usd gbp – currency calculator (dollar, euro, pound, lari)

News alerts
/news add Nvidia – new headlines on any topic, sent to you automatically
/news add nvidia, bitcoin, gold – several at once, separated by commas
/news add bm.ge – every new headline from Business Media Georgia
/news oil – the latest headlines on any topic, right now: oil, Fed, Tesla, gold, elections…
/news list · /news remove 2

/menu – show the buttons
/lang ka – ქართული""",
        "ka": """🔔 ფასებისა და სიახლეების ბოტი

ფასის შეტყობინებები
/add AAPL above 200 – შეგატყობინებ, როგორც კი AAPL 200-ს მიაღწევს ან გადააჭარბებს
/add BTC-USD below 40000 – კრიპტოვალუტაზეც მუშაობს
💡 შეგიძლია დაამატო ნებისმიერი აქცია ან კრიპტოვალუტა: მისი კოდით, მაგალითად, TSLA, ETH-USD, DOGE-USD, ან სახელით: tesla, ethereum, dogecoin
/add TSLA move 5 – შეგატყობინებ, როგორც კი TSLA ერთ დღეში 5%-ით შეიცვლება
ბოლოში დაამატე repeat, თუ გინდა, რომ შეტყობინება გაგზავნის შემდეგაც დარჩეს.

/list – შენი შეტყობინებების სია, წაშლის ღილაკებით
/count – რამდენი შეტყობინება გაქვს
/feedback – მომწერე, რა დავამატო
/whatif bitcoin 2022 500 – დროის მანქანა: რა მოხდებოდა, წარსულში რომ ჩაგედო
/digest on – დილის მიმოხილვა ყოველდღე 09:00-ზე
/remove 3 – შეტყობინება #3-ის წაშლა
/price NVDA – მიმდინარე ფასი, ლარშიც

ქართული კომპანიები ლონდონის ბირჟაზე
/price BGEO – Lion Finance (საქართველოს ბანკი)
/price TBCG – TBC

ლარის კურსი (ეროვნული ბანკი)
/price დოლარი · /price ევრო
50 ევრო · 50 ლარი ევროში · 100 დოლარი ფუნტში – ვალუტის კალკულატორი (დოლარი, ევრო, ფუნტი, ლარი)
/add დოლარი ზემოთ 2.80 – შეგატყობინებ, როგორც კი დოლარი 2.80 ₾-ს გადააჭარბებს

სახელებითაც შეგიძლია: /price მაიკროსოფტი · /price ოქრო · /price საქართველოს ბანკი

სიახლეები
/news add Nvidia – ახალი სტატიები ნებისმიერ თემაზე, ავტომატურად
/news add nvidia, bitcoin, ოქრო – რამდენიმე ერთად, მძიმით გამოყოფილი
/news add bm.ge – ყველა ახალი სტატია BM.ge-დან
/news ნავთობი – ბოლო სიახლეები ნებისმიერ თემაზე, ახლავე: ნავთობი, Fed, Tesla, ოქრო, არჩევნები…
/news list · /news remove 2

ბრძანებები ქართულადაც მუშაობს: /ფასი ოქრო · /სია · /რაოდენობა
/დამატება ბიტკოინი ქვემოთ 40000

/menu – ღილაკების ჩვენება
/lang en – English""",
    },
    "add_format": {"en": "Format: /add SYMBOL above|below|move NUMBER [repeat]\nExample: /add AAPL above 200",
                   "ka": "ფორმატი: /add SYMBOL above|below|move რიცხვი [repeat]\nმაგალითი: /add AAPL above 200"},
    "positive": {"en": "The number must be above 0.", "ka": "რიცხვი 0-ზე მეტი უნდა იყოს."},
    "no_symbol": {"en": "I can't find a price for {sym}. Stocks: AAPL. Crypto: BTC-USD.",
                  "ka": "{sym}-ის ფასი ვერ ვიპოვე. მაგალითები — აქცია: AAPL, კრიპტოვალუტა: BTC-USD."},
    "added": {"en": "✅ Alert #{id}: {sym} {desc}", "ka": "✅ შეტყობინება #{id}: {sym} {desc}"},
    "repeats": {"en": " (repeats)", "ka": " (მეორდება)"},
    "one_time": {"en": " (one-time)", "ka": " (ერთჯერადი)"},
    "count": {"en": "You have {n} alert(s).", "ka": "გაქვს {n} შეტყობინება."},
    "list_empty": {"en": "No alerts yet. Try /add AAPL above 200",
                   "ka": "ჯერ არცერთი შეტყობინება არ გაქვს. სცადე: /add AAPL above 200"},
    "list_head": {"en": "Your alerts:", "ka": "შენი შეტყობინებები:"},
    "remove_btn": {"en": "❌ Remove #{id} {sym}", "ka": "❌ წაშლა #{id} {sym}"},
    "remove_format": {"en": "Format: /remove 3   (numbers are in /list)",
                      "ka": "ფორმატი: /remove 3   (ნომრები /list-შია)"},
    "removed": {"en": "🗑 Removed alert #{n}.", "ka": "🗑 შეტყობინება #{n} წაიშალა."},
    "not_found": {"en": "No alert #{n} in your list.", "ka": "შეტყობინება #{n} შენს სიაში არ არის."},
    "already_removed": {"en": "Alert #{n} was already removed.", "ka": "შეტყობინება #{n} უკვე წაშლილია."},
    "no_price": {"en": "No price for {sym}.", "ka": "{sym}-ის ფასი ვერ ვიპოვე."},
    "today": {"en": " ({pct:+.2f}% today)", "ka": " ({pct:+.2f}% დღეს)"},
    "news_added": {"en": "📰 Watching news for “{kw}”.", "ka": "📰 ახლა თვალს ვადევნებ სიახლეებს თემაზე „{kw}“."},
    "convert_format": {"en": "Type an amount and a currency, e.g.\n50 eur\n50 lari to euro\n100 usd to gbp",
                       "ka": "დაწერე თანხა და ვალუტა, მაგალითად:\n50 ევრო\n50 ლარი ევროში\n100 დოლარი ფუნტში"},
    "convert_note": {"en": "Official rate, National Bank of Georgia: {rates}",
                     "ka": "ოფიციალური კურსი, საქართველოს ეროვნული ბანკი: {rates}"},
    "news_added_many": {"en": "📰 Watching news for: {kws}", "ka": "📰 ახლა თვალს ვადევნებ სიახლეებს თემებზე: {kws}"},
    "news_dup_many": {"en": "Already watching: {kws}", "ka": "უკვე თვალს ვადევნებ: {kws}"},
    "news_dup": {"en": "Already watching “{kw}”.", "ka": "თემას „{kw}“ უკვე ვადევნებ თვალს."},
    "news_removed": {"en": "🗑 Removed.", "ka": "🗑 წაიშალა."},
    "news_missing": {"en": "No keyword #{n}.", "ka": "საკვანძო სიტყვა #{n} ვერ მოიძებნა."},
    "news_empty": {"en": "No news keywords yet. Try /news add Nvidia",
                   "ka": "ჯერ არცერთი საკვანძო სიტყვა არ გაქვს. სცადე: /news add Nvidia"},
    "news_now_head": {"en": "📰 Latest on “{kw}”:", "ka": "📰 ბოლო სიახლეები თემაზე „{kw}“:"},
    "news_now_err": {"en": "Couldn't reach the news service just now. Try again in a minute.",
                     "ka": "სიახლეების სერვისს ახლა ვერ დავუკავშირდი. სცადე ერთ წუთში."},
    "news_now_none": {"en": "No headlines on “{kw}” in the last 7 days.", "ka": "თემაზე „{kw}“ ბოლო 7 დღეში სტატიები ვერ ვიპოვე."},
    "news_now_tip": {"en": "Get new ones automatically: /news add {kw}",
                     "ka": "ახალი სტატიები ავტომატურად რომ მიიღო: /news add {kw}"},
    "news_head": {"en": "News keywords:", "ka": "საკვანძო სიტყვები:"},
    "unknown": {"en": "Unknown command. Send /help", "ka": "უცნობი ბრძანება. გაგზავნე /help"},
    "lang_set": {"en": "🇬🇧 Language: English", "ka": "🇬🇪 ენა: ქართული"},
    "lang_format": {"en": "Format: /lang en  or  /lang ka", "ka": "ფორმატი: /lang ka  ან  /lang en"},
    "fired": {"en": "{head} {sym} is {price}{ch}\nYour alert: {desc}",
              "ka": "{head} {sym}: ახლა {price}{ch}\nშენი პირობა: {desc}"},
    "fired_once": {"en": "\n(one-time alert, now removed)", "ka": "\n(ერთჯერადი შეტყობინება იყო და წაიშალა)"},
    "fell": {"en": "🔻 {sym} fell from {old} to {new} ({pct:+.2f}%)",
             "ka": "🔻 {sym} დაეცა {old}-დან {new}-მდე ({pct:+.2f}%)"},
    "rose": {"en": "🔺 {sym} rose from {old} to {new} ({pct:+.2f}%)",
             "ka": "🔺 {sym} აიწია {old}-დან {new}-მდე ({pct:+.2f}%)"},
    "since": {"en": "since {then} · now {now}", "ka": "{then}-დან · ახლა {now}"},
    "why": {"en": "📰 Why? Latest news:", "ka": "📰 რატომ? ბოლო სიახლე:"},
    "read": {"en": "Read ↗", "ka": "წაკითხვა ↗"},
    "digest_head": {"en": "☀️ Good morning! Your watchlist:", "ka": "☀️ დილა მშვიდობისა! შენი სია:"},
    "digest_on": {"en": "☀️ Morning digest on: every day at {time} (Tbilisi time). /digest off to stop.",
                  "ka": "☀️ დილის მიმოხილვა ჩართულია: ყოველდღე {time}-ზე. გამოსართავად: /digest off"},
    "digest_off": {"en": "Morning digest off.", "ka": "დილის მიმოხილვა გამორთულია."},
    "digest_format": {"en": "Format: /digest on · /digest 08:30 · /digest off · /digest now",
                      "ka": "ფორმატი: /digest on · /digest 08:30 · /digest off · /digest now"},
    "digest_empty": {"en": "Nothing to show yet: add an alert first, e.g. /add bitcoin below 40000",
                     "ka": "საჩვენებელი ჯერ არაფერია. ჯერ დაამატე შეტყობინება, მაგალითად: /add bitcoin below 40000"},
    "lari_rate": {"en": "💵 {sym}: 1 {cur} = {rate} ₾{ch}\nNational Bank of Georgia official rate",
                  "ka": "💵 {name}: 1 {cur} = {rate} ₾{ch}\nსაქართველოს ეროვნული ბანკის ოფიციალური კურსი"},
    "did_you_mean": {"en": "🤔 I don't know “{q}”. Did you mean:", "ka": "🤔 „{q}“ ვერ ვიპოვე. იქნებ გულისხმობდი:"},
    # ---------- buttons ----------
    "whatif_monthly": {"en": "🕰 If you'd put {amt} ₾ into {name} every month since {start}:",
                       "ka": "🕰 {start} ყოველთვე {amt} ₾ რომ ჩაგედო {name}:"},
    "whatif_once": {"en": "🕰 If you'd put {amt} ₾ into {name} in {start}:",
                    "ka": "🕰 {start} {amt} ₾ რომ ჩაგედო {name}:"},
    "whatif_invested": {"en": "Put in: {v} ₾", "ka": "ჩადებული თანხა: {v} ₾"},
    "whatif_value": {"en": "Worth today: ≈ {v} ₾ ({pct:+.0f}%)", "ka": "ღირებულება დღეს: ≈ {v} ₾ ({pct:+.0f}%)"},
    "whatif_worst": {"en": "Toughest moment: in {when} your {inv} ₾ was worth {val} ₾ ({pct:+.0f}%)",
                     "ka": "ყველაზე რთული მომენტი: {when} შენი {inv} ₾ ღირდა {val} ₾ ({pct:+.0f}%)"},
    "whatif_drop": {"en": "Biggest price drop along the way: {pct:.0f}%",
                    "ka": "ფასის ყველაზე დიდი ვარდნა ამ პერიოდში: {pct:.0f}%"},
    "whatif_note": {"en": "Past results don't predict the future. This is not advice.",
                    "ka": "წარსული შედეგები მომავალს არ განსაზღვრავს. ეს არ არის რჩევა."},
    "whatif_format": {"en": "🕰 Time machine: what if you had invested in the past?\n\n"
                            "/whatif bitcoin 2022 500 – 500 ₾ every month since January 2022\n"
                            "/whatif nvidia 2021-06 1000 once – 1,000 ₾ once, in June 2021",
                      "ka": "🕰 დროის მანქანა: რა მოხდებოდა, წარსულში რომ ჩაგედო?\n\n"
                            "/whatif bitcoin 2022 500 – ყოველთვე 500 ₾, 2022 წლის იანვრიდან\n"
                            "/whatif nvidia 2021-06 1000 once – ერთჯერადად 1,000 ₾, 2021 წლის ივნისში"},
    "whatif_range": {"en": "Pick a start between 2000 and this month.",
                     "ka": "აირჩიე თარიღი 2000 წლიდან მიმდინარე თვემდე."},
    "whatif_nodata": {"en": "No price history for {sym}. Try a stock, a coin or gold, e.g. /whatif bitcoin 2022 500",
                      "ka": "{sym}-ის ფასების ისტორია ვერ ვიპოვე. სცადე აქცია, კრიპტოვალუტა ან ოქრო, მაგალითად: /whatif bitcoin 2022 500"},
    "choose_lang": {"en": "🌐 აირჩიე ენა · Choose your language", "ka": "🌐 აირჩიე ენა · Choose your language"},
    "welcome": {"en": "👋 Hi! I'll message you when the dollar, euro, bitcoin or a stock reaches your price.\n\n"
                      "Tap a button below to start 👇\n\n"
                      "ℹ️ Prices and news only — not investment advice.\nქართულად: /lang ka",
                "ka": "👋 გამარჯობა! მოგწერ, როგორც კი დოლარი, ევრო, ბიტკოინი ან რომელიმე აქცია შენთვის სასურველ ფასს მიაღწევს.\n\n"
                      "დასაწყებად აირჩიე ღილაკი ქვემოთ 👇\n\n"
                      "ℹ️ ბოტი გაწვდის ინფორმაციას ფასებსა და სიახლეებზე. ეს არ არის საინვესტიციო რჩევა."},
    "share": {"en": "📤 Share", "ka": "📤 გაზიარება"},
    "feedback_thanks": {"en": "🙏 Thanks! Your message went straight to the developer.",
                        "ka": "🙏 მადლობა! შენი შეტყობინება პირდაპირ დეველოპერს გადაეცა."},
    "feedback_format": {"en": "💬 Tell me what to improve or add, e.g.\n/feedback I'd like alerts for Tesla in lari",
                        "ka": "💬 მომწერე, რა გავაუმჯობესო ან დავამატო, მაგალითად:\n/feedback მინდა Tesla-ს შეტყობინებები ლარში"},
    "group_welcome": {
        "en": "👋 Hi everyone! I'm a price and news alert bot.\n\n"
              "Admins can set me up for this group:\n"
              "/digest on – a morning summary here every day at 09:00\n"
              "/add bitcoin below 40000 – alert the group when it happens\n"
              "/add დოლარი above 2.80 – lari rate alerts\n"
              "/news add bm.ge – Georgian business news\n\n"
              "Everyone can use /price bitcoin and /list.\n\nℹ️ Prices and news only — not investment advice.\nქართულად: /lang ka",
        "ka": "👋 გამარჯობა ყველას! მე ვარ ფასებისა და სიახლეების ბოტი.\n\n"
              "ადმინებს შეუძლიათ ჩემი მორგება ამ ჯგუფისთვის:\n"
              "/digest on – დილის მიმოხილვა აქ ყოველდღე 09:00-ზე\n"
              "/add bitcoin below 40000 – ჯგუფს შევატყობინებ, როგორც კი ეს მოხდება\n"
              "/add დოლარი above 2.80 – ლარის კურსის შეტყობინებები\n"
              "/news add bm.ge – ქართული ბიზნეს-სიახლეები\n\n"
              "/price bitcoin და /list ყველასთვის ხელმისაწვდომია.\n\n"
              "ℹ️ ბოტი გაწვდის ინფორმაციას ფასებსა და სიახლეებზე. ეს არ არის საინვესტიციო რჩევა.\nEnglish: /lang en"},
    "admins_only": {"en": "🔒 In groups, only admins can change alerts and settings. Everyone can use /price and /list.",
                    "ka": "🔒 ჯგუფში პარამეტრების შეცვლა მხოლოდ ადმინებს შეუძლიათ. /price და /list ყველასთვის ხელმისაწვდომია."},
    "your_id": {"en": "Your chat ID: {id}", "ka": "შენი ჩატის ID: {id}"},
    "btn_rates": {"en": "💵 Rates", "ka": "💵 კურსი"},
    "btn_new": {"en": "🔔 New alert", "ka": "🔔 ახალი შეტყობინება"},
    "btn_list": {"en": "📋 My alerts", "ka": "📋 ჩემი სია"},
    "btn_digest": {"en": "☀️ Morning summary", "ka": "☀️ დილის მიმოხილვა"},
    "btn_news": {"en": "📰 News", "ka": "📰 სიახლეები"},
    "btn_lang": {"en": "🌐 ენა / Language", "ka": "🌐 ენა / Language"},
    "btn_help": {"en": "❓ Help", "ka": "❓ დახმარება"},
    "btn_other": {"en": "🔎 Something else", "ka": "🔎 სხვა"},
    "btn_above": {"en": "🔺 Above", "ka": "🔺 ზემოთ"},
    "btn_below": {"en": "🔻 Below", "ka": "🔻 ქვემოთ"},
    "btn_move": {"en": "⚡ Moves by % in a day", "ka": "⚡ დღიური ცვლილება (%)"},
    "btn_cancel": {"en": "✖️ Cancel", "ka": "✖️ გაუქმება"},
    "btn_repeat": {"en": "🔁 Repeat", "ka": "🔁 გამეორება"},
    "btn_digest_now": {"en": "👀 Show now", "ka": "👀 მაჩვენე ახლა"},
    "btn_digest_off": {"en": "🔕 Turn off", "ka": "🔕 გამორთვა"},
    "btn_news_add": {"en": "➕ Add a word", "ka": "➕ თემის დამატება"},
    "pick_symbol": {"en": "What should I watch?", "ka": "რას ვადევნო თვალი?"},
    "pick_kind": {"en": "{name} is now {price}\n\nWhen should I message you?",
                  "ka": "{name} ახლა: {price}\n\nროდის მოგწერო?"},
    "pick_lang": {"en": "Choose a language:", "ka": "აირჩიე ენა:"},
    "ask_name": {"en": "Type a name or symbol, e.g. Apple, NVDA or BGEO.",
                 "ka": "დაწერე სახელი ან სიმბოლო, მაგალითად: Apple, ნვიდია ან BGEO."},
    "ask_above": {"en": "Type the price, e.g. {ex}\nI'll message you when it reaches that or goes higher.",
                  "ka": "დაწერე ფასი, მაგ. {ex}\nმოგწერ, როგორც კი ფასი ამ ნიშნულს მიაღწევს ან გადააჭარბებს."},
    "ask_below": {"en": "Type the price, e.g. {ex}\nI'll message you when it falls to that or lower.",
                  "ka": "დაწერე ფასი, მაგ. {ex}\nმოგწერ, როგორც კი ფასი ამ ნიშნულამდე ან უფრო დაბლა ჩამოვა."},
    "ask_move": {"en": "Type the percentage, e.g. {ex}\nI'll message you when it moves that much in a day.",
                 "ka": "დაწერე პროცენტი, მაგ. {ex}\nმოგწერ, როგორც კი ფასი ერთ დღეში ამდენი პროცენტით შეიცვლება."},
    "ask_news": {"en": "Type a word to follow in the news, e.g. Nvidia.",
                 "ka": "დაწერე თემა ან სიტყვა, რომელსაც სიახლეებში თვალს ვადევნებ, მაგალითად: Nvidia."},
    "bad_number": {"en": "I need just a number, like 2.80", "ka": "დაწერე მხოლოდ რიცხვი, მაგალითად: 2.80"},
    "name_unknown": {"en": "I can't find “{q}”. Try another name, e.g. Apple or BGEO.",
                     "ka": "„{q}“ ვერ ვიპოვე. სცადე სხვა სახელი, მაგალითად: Apple ან BGEO."},
    "cancelled": {"en": "Cancelled.", "ka": "გაუქმდა."},
    "repeat_on": {"en": "🔁 Alert #{n} will repeat.", "ka": "🔁 შეტყობინება #{n} ახლა განმეორებადია."},
    "rates_down": {"en": "I can't get the rates right now. Try again in a minute.",
                   "ka": "კურსის მიღება ახლა ვერ ხერხდება. სცადე ერთ წუთში."},
    "digest_panel": {"en": "☀️ One message every morning with the prices from your alerts.\nChoose a time:",
                     "ka": "☀️ ყოველ დილას ერთი შეტყობინება შენი სიის ფასებით.\nაირჩიე დრო:"},
    "digest_state_on": {"en": "Now: on, {time}", "ka": "ახლა: ჩართულია, {time}"},
    "digest_state_off": {"en": "Now: off", "ka": "ახლა: გამორთულია"},
    "news_none": {"en": "📰 I'll send you new headlines about any word you choose.",
                  "ka": "📰 გამოგიგზავნი ახალ სტატიებს შენ მიერ არჩეულ თემაზე."},
    "above": {"en": "above {v}", "ka": "{v}-ზე მეტი"},
    "below": {"en": "below {v}", "ka": "{v}-ზე ნაკლები"},
    "move": {"en": "moves {v}% in a day", "ka": "დღეში {v}%-იანი ცვლილება"},
}


def t(lang: str, key: str, **kw) -> str:
    row = TEXT[key]
    return row.get(lang, row["en"]).format(**kw)


def suggest(text: str, n: int = 3) -> list[str]:
    """Close spellings of known names: 'btcoin' → ['bitcoin']. One suggestion per symbol."""
    import difflib

    key = " ".join(text.split()).lower()
    if key in ALIASES:
        return []
    out, seen = [], set()
    for name in difflib.get_close_matches(key, ALIASES.keys(), n=8, cutoff=0.7):
        if ALIASES[name] not in seen:
            seen.add(ALIASES[name])
            out.append(name)
    return out[:n]


def resolve(symbol: str, provider=None) -> str:
    """Name or code → Yahoo symbol. Known names first; otherwise, if the code has no price,
    ask the provider to look the name up (YahooProvider searches Yahoo: "microsoft" → MSFT)."""
    key = " ".join(symbol.split()).lower()
    if key in ALIASES:
        return ALIASES[key]
    code = symbol.strip().upper()
    lookup = getattr(provider, "lookup", None)
    if lookup and " " not in code and provider.quotes([code]):
        return code
    if lookup:
        found = lookup(symbol.strip())
        if found:
            return found
    return code


# ---------- lari ----------

def fx_chain(symbol: str) -> tuple[list[str], float] | None:
    """Yahoo FX pairs whose rates multiply a price into lari, plus a unit factor.
    London (.L) prices are in pence: pence → pounds → dollars → lari. Other exchanges are skipped."""
    s = symbol.upper()
    if s.endswith(".L"):
        return ["GBPUSD=X", "GEL=X"], 0.01
    if s in USD_PRICED or s.endswith("-USD") or s.replace("-", "").isalpha():   # US stocks/ETFs and crypto priced in dollars
        return ["GEL=X"], 1.0                               # GEL=X is Yahoo's USD→GEL rate
    return None


def in_gel(symbol: str, price: float, provider) -> float | None:
    chain = fx_chain(symbol)
    if not chain:
        return None
    try:
        rates = provider.quotes(chain[0])
    except Exception:
        return None
    if any(p not in rates for p in chain[0]):
        return None
    value = price * chain[1]
    for p in chain[0]:
        value *= rates[p].price
    return value


def money(x: float, symbol: str = "") -> str:
    return f"{x:,.4f}" if symbol in LARI_PAIRS else f"{x:,.2f}"


def clock(ts: float, tz: str = "Asia/Tbilisi", now: float | None = None) -> str:
    """'16:04' for today, '15 Dec 16:04' for older times, in the bot's time zone."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    try:
        zone = ZoneInfo(tz)
    except Exception:
        zone = None
    d = datetime.fromtimestamp(ts, zone)
    today = datetime.fromtimestamp(now, zone).date() if now else datetime.now(zone).date()
    return d.strftime("%H:%M") if d.date() == today else d.strftime("%d %b %H:%M")


# ---------- sharing ----------
BOT = {"username": ""}                                     # filled at start-up from Telegram (getMe)


def share_button(text: str, lang: str) -> list[tuple[str, str]] | None:
    """A 📤 Share button that opens Telegram's share sheet with `text` and the bot's link.
    None until the bot's username is known. Text is trimmed so the link stays a safe length."""
    from urllib.parse import quote
    if not BOT["username"]:
        return None
    link = f"https://t.me/{BOT['username']}"
    body = text.strip()
    while True:
        url = f"https://t.me/share/url?url={quote(link)}&text={quote(body)}"
        if len(url) <= 1800 or len(body) < 40:
            break
        body = body[: int(len(body) * 0.85)].rstrip() + "…"
    return [(t(lang, "share"), url)]


def ago(ts: float | None, lang: str, now: float | None = None) -> str:
    """' · 3 min ago' / ' · 3 წთ წინ'; empty when the time is unknown."""
    import time
    if not ts:
        return ""
    m = max(0, int(((now or time.time()) - ts) // 60))
    if m < 60:
        return f" · {m} {'წთ წინ' if lang == 'ka' else 'min ago'}"
    if m < 48 * 60:
        return f" · {m // 60} {'სთ წინ' if lang == 'ka' else 'h ago'}"
    return f" · {m // 1440} {'დღის წინ' if lang == 'ka' else 'days ago'}"
