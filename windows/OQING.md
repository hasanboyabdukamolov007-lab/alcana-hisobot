# Botni Windows noutbukda ishga tushirish

## Bir martalik tayyorgarlik

1. **Python 3.12** ni python.org/downloads dan yuklab o'rnating. O'rnatishning birinchi oynasida **«Add python.exe to PATH»** belgisini albatta qo'ying.
2. **Bot tokeni:** Telegram'da @BotFather → `/newbot` → nom bering → token keladi (`123456:ABC...`).
3. **Sizning ID'ingiz:** @userinfobot ga yozing, u raqam qaytaradi (`Id: 123456789`).
4. ZIP faylni ochib, `alcana-hisobot` papkasini doimiy joyga qo'ying (masalan, `C:\alcana-hisobot`). Keyin papkani boshqa joyga ko'chirmang.

## O'rnatish

1. `windows\1_ornatish.bat` ni ikki marta bosing. Oxirida Bloknot ochiladi. Unga yozing:
   ```
   BOT_TOKEN=123456:ABC...
   ADMIN_IDS=123456789
   ```
   Ctrl+S bilan saqlab, yoping.
2. `windows\2_avtostart.bat` ni ikki marta bosing. U uchta ish qiladi:
   - botni Windows yonganda o'zi ishga tushadigan qiladi;
   - zaryadga ulangan paytda uyqu rejimini o'chiradi;
   - botni hozir ishga tushiradi.
3. Botga Telegram'da `/start` yozing. Admin buyruqlari chiqsa, bot ishlayapti.
4. Botni umumiy guruhga qo'shing va guruhda `/guruh` deb yozing.
5. Xodimlar botga `/start` bosadi, sizga lavozim tugmalari keladi.

## Noutbuk uchun qoidalar

- **Zaryadga ulangan tursin.** Uyqu faqat zaryadda o'chiriladi. Batareyada Windows uni baribir uxlatishi mumkin.
- **Internet uzilsa** bot o'zi qayta ulanadi. Noutbuk o'chib qolsa, yonganda bot o'tkazib yuborilgan 22:10 xulosani va xabarlarni yuboradi, lekin eslatmalar kechikadi.
- **Windows yangilanishdan keyin qayta yonsa** bot o'zi ishga tushadi, lekin faqat Windows'ga kirilgandan keyin. Parolsiz avtomatik kirishni yoqib qo'ysangiz yaxshi.
- **Zaxira:** bot har kuni 23:50 da `data\zaxira\` papkasiga nusxa oladi (30 kunlik). Har yakshanba nusxani sizga Telegram'da ham yuboradi. Noutbuk buzilsa, shu fayldan tiklanadi.
- **Bot faqat bitta joyda ishlashi kerak.** Ikki kompyuterda bir token bilan ishlatsangiz, bir-biriga xalaqit beradi.

## Kerak bo'lganda

- **Jurnal (xatolar):** `data\bot.log`
- **To'xtatish:** `windows\3_toxtatish.bat`
- **Sozlamani o'zgartirish** (`.env`): `3_toxtatish.bat` → `.env` ni tahrirlash → `2_avtostart.bat`
- **Serverga ko'chirish:** botni to'xtating, `data\alcana.db` va `.env` ni yangi joyga ko'chiring.
