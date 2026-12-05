# n8n orqali 1C ga qoralama yozish

Bot har kuni 22:11 da (xato bo'lsa har soatda) oy bo'yicha bonus/jarima jamini n8n ga yuboradi.
n8n Alcana 1C ga OData orqali ikkita **o'tkazilmagan** (qoralama) hujjat yozadi va har kuni yangilaydi:

| | 1C hujjati | Jadval qatorlari |
|---|---|---|
| Bonus | `ОЙЛИКХИСОБЛАШ` | `Ходим`, `Сумма`, `Изох`, **`Бонус` = да** |
| Jarima | `ЖАРИМА_ХИСОБЛАШ` | `Ходим`, `Сумма`, `Изох` |

Hujjat izohi `[alcana-bot 2026-12 bonus] Qoralama...` bilan boshlanadi — ro'yxatda shundan taniysiz.
Buxgalter oy oxirida tekshirib o'zi o'tkazadi. O'tkazilgan hujjatga n8n tegmaydi — bot adminga xabar beradi.

## Sozlash

1. **1C:** bot uchun alohida foydalanuvchi oching — `ОЙЛИКХИСОБЛАШ` va `ЖАРИМА_ХИСОБЛАШ` ni **yozish**,
   `ХОДИМЛАР` ni **o'qish** huquqi bilan. **O'tkazish huquqini bermang.**
2. **n8n:** workflow'ni qayta import qiling (eskisini o'chirib) → ikkala webhook'da Basic Auth credential'ni tanlang →
   «1C ga qoralama yozish» ichida `baseUrl` (1C OData manzili), `user` va `password` ni yozing (1-banddagi foydalanuvchi) → **Active**.
3. **Bot:** har bir xodimga 1C dagi **ХОДИМЛАР kodi**ni biriktiring (1C da xodim kartochkasidagi «Код», masalan 36):
   ```
   /xodimlar
   /tabel 1 36
   ```
4. Botga `/1c` → `📝 2026-12: 1C qoralama yangilandi (bonus №…, jarima №…)`.

## Xatolar

- `1C GET ...: 401` — 1C login/parol xato.
- `ХОДИМЛАР kodi … topilmadi` — botdagi `/tabel` 1C dagi «Код» bilan mos emas.
- `connect ECONNREFUSED` — 1C OData manzili yopiq. n8n Docker ichida bo'lsa va <PORT> port tashqaridan yopilgan bo'lsa,
  `baseUrl` ni `http://172.17.0.1:<PORT>/<BAZA>/odata/standard.odata` ga almashtiring.
- n8n «Executions» bo'limida har bir chaqiruv va javob ko'rinadi.

## Xavfsizlik

- 1C OData (<PORT>) va n8n (5678) hozir internetdan `http` orqali ochiq. <PORT> ni firewall'da tashqaridan yoping
  (n8n o'sha serverdan ichkaridan ulanadi), n8n uchun domen + HTTPS qiling.
- 1C paroli workflow ichida saqlanadi — n8n hisobiga begonalar kirmasin.
