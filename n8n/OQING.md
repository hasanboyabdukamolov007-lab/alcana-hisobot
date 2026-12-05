# n8n orqali 1C ga qoralama yozish

Bot har kuni 22:11 da (xato bo'lsa har soatda) oy bo'yicha bonus/jarima jamini n8n ga yuboradi.
n8n 1C ning standart **OData** interfeysi orqali ikkita hujjatni **o'tkazmasdan** (qoralama) yaratadi yoki yangilaydi:
bonus (hisoblash) va jarima (ushlab qolish). Buxgalter oy oxirida tekshirib o'zi o'tkazadi.
O'tkazilgan hujjatga n8n tegmaydi — bot adminga xabar beradi.

BSL kod yozish shart emas. 1C da faqat OData yoqiladi.

## 1. 1C tomonda (admin yoki dasturchi, ~15 daqiqa)

1. Bazani veb-serverga chiqaring (Apache/IIS) va publikatsiyada **«Публиковать стандартный интерфейс OData»** belgisini qo'ying.
2. OData'da kerakli obyektlarni yoqing: **Сотрудники** spravochnigi va ikkala hujjat turi
   (BSP'li konfiguratsiyalarda: «Настройка стандартного интерфейса OData» ishlov berishi).
3. Alohida 1C foydalanuvchi oching, masalan `alcana_bot`: xodimlarni **o'qish** va shu ikki hujjatni **yozish** huquqi bilan.
   **O'tkazish huquqini bermang** — shunda hech narsa o'z-o'zidan o'tkazilib ketmaydi.
4. Brauzerda tekshiring (login/parol so'raydi):
   `http://<server>/<baza>/odata/standard.odata/Document_Премия?$format=json&$top=1`
   Javobda hujjat maydonlari ko'rinadi: jadval qismi nomi (masalan `Начисления`), xodim (`Сотрудник_Key`) va summa maydoni.
   Shu nomlar 3-qadamda kerak.

## 2. n8n da

1. **Import from File** → `alcana_1c_qoralama.json`.
2. «Bot: oylik qoralama» va «Bot: kunlik yozuvlar» webhook'larida **Credential → Basic Auth** yarating:
   login va parol — o'zingiz o'ylab topasiz, botning `.env` ga ham xuddi shuni yozasiz.
3. «1C ga qoralama yozish» node'ini oching, tepadagi **SOZLAMALAR** blokini to'ldiring:
   - `baseUrl` — `http://<server>/<baza>/odata/standard.odata`
   - `user`, `password` — 1C dagi `alcana_bot`
   - `docs.bonus` va `docs.jarima` — hujjat turi (`entity`), jadval qismi (`table`), summa maydoni (`amountField`),
     majburiy rekvizitlar (`header`, masalan `Организация_Key`) va qator rekvizitlari (`rowExtra`, masalan `ВидРасчета_Key`).
     `// ЗАМЕНИТЬ` belgilangan joylar — 1-qadam 4-banddagi javobga qarab.
4. Workflow'ni **Active** qiling.

## 3. Botda

`.env` ga (n8n shu noutbukda bo'lsa `localhost`):
```
ONEC_URL=http://localhost:5678/webhook/alcana/hisobot
ONEC_USER=<n8n Basic Auth login>
ONEC_PASSWORD=<n8n Basic Auth parol>
ONEC_QORALAMA=1
```
Qoralama manzili botda o'zi chiqariladi: `.../webhook/alcana/qoralama`.

Keyin:
1. Botni qayta ishga tushiring (`3_toxtatish.bat` → `2_avtostart.bat`).
2. Har bir xodimga 1C dagi tabel raqamini biriktiring: `/tabel 4 00012`. Tabelsiz xodim 1C ga ketmaydi.
3. Botga `/1c` yozing. To'g'ri bo'lsa: `📝 2026-12: 1C qoralama yangilandi (bonus №…, jarima №…)`.
4. 1C da hujjatlar ro'yxatida izohi `[alcana-bot 2026-12 bonus]` bilan boshlanadigan o'tkazilmagan hujjat paydo bo'ladi.

## Xatolar

- `/1c` dagi xato matni n8n dan keladi: `1C GET ...: ...` — OData manzili, login yoki maydon nomi xato.
- «tabel raqami … bo'lgan xodim topilmadi» — botdagi `/tabel` 1C dagi kod bilan mos emas.
- n8n'da «Executions» bo'limida har bir chaqiruv va javob ko'rinadi.
- 1C paroli workflow ichida saqlanadi — n8n hisobiga begonalar kirmasin.
