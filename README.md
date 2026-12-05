# Alcana Print — kunlik hisobot boti

Xodim botga hisobot topshiradi → bot guruhga tashlaydi → 22:10 da bonus/jarima yozadi va guruhga xulosa tashlaydi → oy oxirida adminga Excel va batafsil hisobot.

## Nima qiladi

| Vaqt | Nima bo'ladi |
|---|---|
| Kun davomida | Xodim «📝 Hisobot topshirish» bosadi, bot lavozimiga qarab savollarni bittadan beradi. Guruhda kuniga **bitta xabar**: har yangi hisobot unga ketma-ket qo'shiladi (tahrirlanadi), eng ostida kunlik xulosa yangilanib turadi. Har hisobot ostida: *«✅ Hisobot 85% qoniqarli topshirildi — 10.000 so'm bonus beriladi.»* Xabar 4096 belgidan oshsa, davomi keyingi xabarga o'tadi, xulosa doim eng oxirida. |
| 18:00, 20:00, 21:00, 21:40 | Topshirmaganlarga shaxsiy eslatma + shu oydagi natijasi (bonus/jarima). 21:40 da — «20 daqiqa qoldi». |
| 22:00 | Muddat. Topshirmaganlarga: «22:10 gacha ogohlantirish bilan qabul qilinadi». |
| 22:00–22:10 | Hisobot qabul qilinadi, bonus beriladi, lekin guruhdagi post va xulosada ⚠️ ogohlantirish bilan. |
| 22:10 | Qabul yopiladi. Topshirganlarga tabrik, topshirmaganlarga «−20.000 jarima». Guruhga qisqa xulosa: ofis / sex bo'yicha kim topshirdi (foizi bilan), topshirmaganlar **otmetka** qilinadi, kunlik bonus/jarima summasi. |
| 22:11 va har soatda | Yopilgan kunlarning bonus/jarimasi 1C ga yuboriladi (faqat yangi yoki o'zgarganlari) va oylik bonus/jarima hujjatlari 1C da **qoralama** (o'tkazilmagan) holda yangilanadi. Buxgalter oy oxirida tekshirib o'tkazadi. |
| Oyning oxirgi kuni 23:30 | Adminga: batafsil matn (har xodim: necha kun, qaysi sanalarda topshirmagan, kech, sababli) + Excel. Guruhga: oy reytingi. |

Hisobot topshiradigan lavozimlar: **ofis** — nazoratchi, dizayner, sotuv menejeri, AI xodimi; **sex** — sex boshlig'i, o'lchov oluvchi. Boshqalardan hisobot talab qilinmaydi.

Ish kunlari: dushanba–shanba. Yakshanba va admin belgilagan bayramlar hisobga olinmaydi.

**Foiz qanday hisoblanadi:** javob berilgan savollar / jami savollar. «yo'q» yoki 0 — javob hisoblanadi, «⏭ O'tkazib yuborish» — hisoblanmaydi. 60% dan kam bo'lsa bot qabul qilmaydi, qayta to'ldirishni so'raydi (`MIN_FOIZ`).

**22:10 dan keyin** bot hisobotni qabul qilmaydi — jarima.

## Admin nimalarni ko'radi

Hamma hisobot guruhda + bot ichida:

- `/bugun` — bugun kim topshirdi, kim yo'q (foiz, vaqt)
- `/kun 03.12` — istalgan kun
- `/korish 5 03.12` — xodimning shu kungi to'liq hisoboti
- `/natija 5` — xodimning oy bo'yicha har kuni
- `/oy` — hozirgacha bo'lgan oylik hisobot + Excel (`/oy 11.2026` — o'tgan oy)
- `/xodimlar`, `/lavozim 5`, `/bolim 5 sex`, `/ochir 5`
- `/dam 01.01 Yangi yil`, `/ishkuni 07.12`, `/kunbekor 01.01`
- `/sababli 5 10.12-20.12 ta'til`, `/sababsiz 5 12.12`
- `/haftalik 5 du,pa o'qish` — har dushanba va payshanba istisno (`du-pa` — oraliq, `/haftalik 5 yo'q` — bekor)
- `/tabel 5 00012` — 1C tabel raqami, `/1c` — 1C holati va hozir yuborish
- `/xulosa` — xulosani hozir guruhga tashlash, `/eslat` — hozir eslatish

Excel faylda 4 varaq: **Jadval** (✓ belgilar, formulali hisob), **Batafsil** (izoh bilan), **Hisobotlar** (oy davomidagi barcha hisobot matni), **Kunlar** (bayramlar).

## Ishga tushirish

**Windows noutbukda:** `windows/OQING.md` — ikki marta bosiladigan `1_ornatish.bat` va `2_avtostart.bat`.

**Linux serverda:**

1. @BotFather → `/newbot` → token oling.
2. @userinfobot ga yozib, o'z Telegram ID'ingizni bilib oling.
3. Serverda:
   ```bash
   git clone <repo> && cd Task-manager/alcana-hisobot
   cp .env.example .env     # BOT_TOKEN va ADMIN_IDS ni yozing
   docker compose up -d --build
   ```
   Docker'siz: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python -m bot.app` (doimiy ishlashi uchun — `alcana-bot.service`).
4. Botni umumiy guruhga qo'shing va **admin qiling** (a'zolarni ko'rishi va e'lonni qadashi uchun), guruhda `/guruh` yozing.
5. `/elon` — guruhga e'lon: adminlardan tashqari bot ko'rgan hamma otmetka qilinadi, qoida va «Ro'yxatdan o'tish» tugmasi bilan.
6. Xodimlar tugmani bosadi yoki botga `/start` yozadi, F.I.Sh. yozadi → sizga lavozim tugmalari keladi → tanlaysiz. Tayyor.

Bot **24/7 ishlaydigan serverda** turishi kerak (VPS, oyiga ~5$). Kompyuterda ishlatsa, kompyuter o'chganda 22:00 / 23:00 xabarlari ketmaydi (yonganda bot o'tkazib yuborilganini bajaradi, lekin eslatmalar kechikadi).

Ma'lumotlar: `data/alcana.db` (SQLite). Zaxira — shu bitta faylni nusxalash.

## 1C

**n8n orqali (BSL kodsiz):** `n8n/OQING.md` — workflow'ni import qilib, 1C OData'ni yoqish kifoya.

**To'g'ridan-to'g'ri HTTP-servis orqali:**

Bot kunlik yozuvlarni 1C HTTP-servisiga yuboradi, oy oxirida 1C da ulardan oylik hujjat tuziladi. 1C dasturchiga **`docs/1C_ulash.md`** ni bering: so'rov formati va tayyor BSL kodi o'sha yerda. Keyin `.env` ga `ONEC_URL`, `ONEC_USER`, `ONEC_PASSWORD` yoziladi va har xodimga `/tabel` biriktiriladi.

## Sozlamalar (`.env`)

`BONUS`, `JARIMA`, `MIN_FOIZ`, `MUDDAT`, `XULOSA_VAQTI`, `ESLATMA_VAQTLARI`, `ISH_KUNLARI` — `.env.example` da izoh bilan.

## Fayllar

- `bot/shablonlar.json` — tasdiqlangan savollar va guruh shablonlari (o'zgartirish — shu yerda, keyin botni qayta ishga tushirish)
- `bot/texts.py` — bot yozadigan barcha matnlar
- `bot/logic.py` — bonus/jarima hisobi
- `excel/Alcana_bonus_jarima_jadvali.xlsx` — qo'lda to'ldiriladigan bo'sh jadval (botsiz ishlatish uchun)
- `shablonlar/Shablonlar.md` — copy-paste shablonlar (bot ishlamay qolsa). Qayta yasash: `python scripts/make_templates_md.py`
- `bot/onec.py`, `docs/1C_ulash.md` — 1C bilan ulanish
- Yangi oy uchun bo'sh jadval: `python scripts/make_excel.py 2027 1`

## Tekshirish

```bash
pip install -r requirements.txt pytest && python -m pytest -q
```
