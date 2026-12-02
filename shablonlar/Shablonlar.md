# Kunlik hisobot shablonlari

Bot savollarni shu tartibda beradi. Bot ishlamay qolsa — shablonni nusxa olib, to'ldirib, guruhga tashlanadi.
Bo'lmagan narsaga «yo'q» yoki 0 yoziladi. Har bir lavozim oxirida — shaxsiy rivojlanish.

Hisobotni faqat shu lavozimlar topshiradi. Savollarni o'zgartirish: `bot/templates.py`, keyin shu skript.

## 1. Nazoratchi (ofis)

```
📝 KUNLIK HISOBOT — Nazoratchi
Sana: __.__.____
F.I.Sh.: 

▪️ Kechikkanlar: nechta va kim, necha daqiqa: 
▪️ Kelmaganlar: nechta va kim, sababi: 
▪️ Aniqlangan qoida buzilishi, berilgan ogohlantirish va jarimalar: nechta, kimga, nima uchun, qancha: 
▪️ Namunali ishlagan xodim va sababi: 
▪️ Rag'batlantirishga tavsiya (kim, nima uchun): 
▪️ Hal qilingan muammo: 
▪️ Xodimdan tushgan foydali taklif (kimdan, nima): 
▪️ Tartib-intizom bo'yicha qilingan ish: 
▪️ Shaxsiy rivojlanish: bugun nima o'qidingiz yoki ko'rdingiz? (kitob, kurs, video — nomi va qancha: bet, dars, daqiqa): 
▪️ Undan nimani o'rgandingiz, ishda qanday qo'llaysiz? (1–2 gap): 
```

Guruhga tushadigan ko'rinish:

```
📋 NAZORATCHI HISOBOTI — {sana}
👤 {fish}

❌ KAMCHILIKLAR
Kechikkanlar: {kechikkan}
Kelmaganlar: {kelmagan}
Qoida buzilishi / ogohlantirish / jarima: {buzilish}

✅ IJOBIY ISHLAR
Namunali ishlagan: {namunali}
Rag'batlantirishga tavsiya: {tavsiya}
Hal qilingan muammo: {hal_qilingan}
Foydali taklif: {taklif}
Tartib-intizom bo'yicha: {intizom}

📚 SHAXSIY RIVOJLANISH
Kitob / kurs / video: {rivoj_manba}
O'rgangani: {rivoj_xulosa}
━━━━━━━━━━━━
{natija}
```

## 2. Dizayner (ofis)

```
📝 KUNLIK HISOBOT — Dizayner
Sana: __.__.____
F.I.Sh.: 

▪️ Bugun nechta vazifa oldingiz: 
▪️ Nechtasi yakunlandi? (soni va nomlari): 
▪️ Nechtasi yakunlanmadi: 
▪️ Yakunlanmaganlari necha foizda? (nomi — %, masalan: Korzinka banner — 70%): 
▪️ Yakunlanmaganining sababi: 
▪️ Shaxsiy rivojlanish: bugun nima o'qidingiz yoki ko'rdingiz? (kitob, kurs, video — nomi va qancha: bet, dars, daqiqa): 
▪️ Undan nimani o'rgandingiz, ishda qanday qo'llaysiz? (1–2 gap): 
```

Guruhga tushadigan ko'rinish:

```
🎨 DIZAYNER — {sana}
👤 {fish}

Olingan vazifa: {olingan} ta
Yakunlandi: {yakunlangan}
Yakunlanmadi: {yakunlanmagan} ta
Bajarilish: {bajarilish}
Yakunlanmaganining sababi: {sabab}

📚 SHAXSIY RIVOJLANISH
Kitob / kurs / video: {rivoj_manba}
O'rgangani: {rivoj_xulosa}
━━━━━━━━━━━━
{natija}
```

## 3. Sotuv menejeri (ofis)

```
📝 KUNLIK HISOBOT — Sotuv menejeri
Sana: __.__.____
F.I.Sh.: 

▪️ Nechta lid tushdi: 
▪️ Nechta sovuq mijoz bilan gaplashdingiz: 
▪️ Nechta issiq mijoz bilan gaplashdingiz: 
▪️ Nechtasi sotuvga aylandi: 
▪️ Olingan avans summasi (so'm): 
▪️ Nechta eski mijoz bilan gaplashdingiz: 
▪️ Izoh: muhim mijoz, yo'qotilgan sotuv va sababi: 
▪️ Shaxsiy rivojlanish: bugun nima o'qidingiz yoki ko'rdingiz? (kitob, kurs, video — nomi va qancha: bet, dars, daqiqa): 
▪️ Undan nimani o'rgandingiz, ishda qanday qo'llaysiz? (1–2 gap): 
```

Guruhga tushadigan ko'rinish:

```
💼 SOTUV MENEJERI — {sana}
👤 {fish}

Tushgan lid: {lid} ta
Sovuq mijoz bilan gaplashildi: {sovuq} ta
Issiq mijoz bilan gaplashildi: {issiq} ta
Sotuvga aylandi: {sotuv} ta · Avans: {avans} so'm
Eski mijoz bilan gaplashildi: {eski} ta
Izoh: {izoh}

📚 SHAXSIY RIVOJLANISH
Kitob / kurs / video: {rivoj_manba}
O'rgangani: {rivoj_xulosa}
━━━━━━━━━━━━
{natija}
```

## 4. AI xodimi (ofis)

```
📝 KUNLIK HISOBOT — AI xodimi
Sana: __.__.____
F.I.Sh.: 

▪️ Bugun nechta vazifa oldingiz: 
▪️ Nechtasi yakunlandi? (soni va nomlari): 
▪️ Avtomatlashtirish: qaysi jarayon, nima qilindi (bot, prompt, shablon, skript): 
▪️ Boshqa bo'limlarga yordam (kimga, nima): 
▪️ Tejalgan vaqt, taxminan (soat): 
▪️ Shaxsiy rivojlanish: bugun nima o'qidingiz yoki ko'rdingiz? (kitob, kurs, video — nomi va qancha: bet, dars, daqiqa): 
▪️ Undan nimani o'rgandingiz, ishda qanday qo'llaysiz? (1–2 gap): 
```

Guruhga tushadigan ko'rinish:

```
🤖 AI XODIMI — {sana}
👤 {fish}

Olingan vazifa: {olingan} ta
Yakunlandi: {yakunlangan}
Avtomatlashtirish: {avtomat}
Boshqa bo'limlarga yordam: {yordam}
Tejalgan vaqt: {tejalgan} soat

📚 SHAXSIY RIVOJLANISH
Kitob / kurs / video: {rivoj_manba}
O'rgangani: {rivoj_xulosa}
━━━━━━━━━━━━
{natija}
```

## 5. Sex boshlig'i (sex)

```
📝 KUNLIK HISOBOT — Sex boshlig'i
Sana: __.__.____
F.I.Sh.: 

▪️ Nechta buyurtma olindi: 
▪️ Nechtasi tayyor bo'ldi: 
▪️ Nechtasi jarayonda: 
▪️ Kechikayotgan buyurtmalar: nechta, har biri va sababi (masalan: 2 — 1) Makro lightbox, material kelmadi; 2) ...): 
▪️ Shaxsiy rivojlanish: bugun nima o'qidingiz yoki ko'rdingiz? (kitob, kurs, video — nomi va qancha: bet, dars, daqiqa): 
▪️ Undan nimani o'rgandingiz, ishda qanday qo'llaysiz? (1–2 gap): 
```

Guruhga tushadigan ko'rinish:

```
🏭 SEX BOSHLIG'I — {sana}
👤 {fish}

Olingan buyurtma: {olingan} ta
Tayyor bo'ldi: {tayyor} ta
Jarayonda: {jarayonda} ta
Kechikayotgan: {kechikayotgan}

📚 SHAXSIY RIVOJLANISH
Kitob / kurs / video: {rivoj_manba}
O'rgangani: {rivoj_xulosa}
━━━━━━━━━━━━
{natija}
```

## 6. O'lchov oluvchi (sex)

```
📝 KUNLIK HISOBOT — O'lchov oluvchi
Sana: __.__.____
F.I.Sh.: 

▪️ Nechta obyektga chiqdingiz: 
▪️ Nechta o'lchov olindi? (soni va obyekt nomlari / manzillari): 
▪️ Nechtasi dizaynerga / sexga topshirildi: 
▪️ Qoldirilgan yoki ko'chirilgan o'lchovlar va sababi: 
▪️ Shaxsiy rivojlanish: bugun nima o'qidingiz yoki ko'rdingiz? (kitob, kurs, video — nomi va qancha: bet, dars, daqiqa): 
▪️ Undan nimani o'rgandingiz, ishda qanday qo'llaysiz? (1–2 gap): 
```

Guruhga tushadigan ko'rinish:

```
📐 O'LCHOV OLUVCHI — {sana}
👤 {fish}

Chiqilgan obyekt: {chiqildi} ta
Olingan o'lchov: {olchov}
Dizaynerga / sexga topshirildi: {topshirildi} ta
Qoldirilgan ish va sababi: {qoldirilgan}

📚 SHAXSIY RIVOJLANISH
Kitob / kurs / video: {rivoj_manba}
O'rgangani: {rivoj_xulosa}
━━━━━━━━━━━━
{natija}
```

## Kunlik xulosa (22:10)

```
📊 KUNLIK HISOBOT — {sana}
Topshirdi: {topshirdi}

🏢 OFIS
{ofis_royxat}

🏭 SEX
{sex_royxat}

⚠️ KECHIKIB TOPSHIRDI (22:00 dan keyin, ogohlantirish)
{kechikkanlar}

❌ HISOBOT BERMAGANLAR (20.000 so'm jarima)
{bermaganlar}

💰 BUGUNGI NATIJA
Bonus: {bonus_soni} ta xodim = {bonus_summa} so'm
Jarima: {jarima_soni} ta xodim = {jarima_summa} so'm
```
