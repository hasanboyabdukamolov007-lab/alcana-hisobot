# 1C bilan ulash — 1C dasturchi uchun

Bot har kuni 22:11 da (va xato bo'lsa har soatda qayta) yopilgan kunlar bo'yicha bonus/jarima yozuvlarini 1C ga **HTTP POST** qilib yuboradi. 1C tomonda bitta HTTP-servis va bitta registr kerak. Oy oxirida shu registrdan oylik hisob-kitob hujjatlari tuziladi.

## Nima uchun kunlik yozuv registrga, hujjat esa oyda bir marta

Oylik hisob-kitob hujjatlarini (Премия, Разовое начисление, Удержание) har kuni yaratish noto'g'ri: kun o'zgarib turadi. Admin o'tgan kunni «sababli» qilsa yoki dam olish kuni deb belgilasa, yozuv o'zgaradi. Shuning uchun:

1. Bot kunlik yozuvlarni **registrga** yozadi. Kalit bir xil bo'lsa ustidan yozadi, shu sababli tuzatishlar o'zi yetib boradi.
2. Oy yopilganda buxgalter (yoki reglament topshiriq) registrdan **bitta hujjat** yaratadi: bonus summasi — hisoblash, jarima summasi — ushlab qolish.

Bot o'tgan oy bo'yicha tuzatishlarni ham yangi oyning 10-sanasigacha yuborib turadi. Oylikni 10-sanadan keyin yoping.

## So'rov formati

```
POST https://<server>/<baza>/hs/alcana/hisobot
Authorization: Basic <login:parol>          (ONEC_USER / ONEC_PASSWORD)
Content-Type: application/json; charset=utf-8

{
  "manba": "alcana-bot",
  "yozuvlar": [
    {
      "id": "5:2026-12-02",        // kalit: bot ichidagi xodim ID + sana. Shu bo'yicha ustidan yoziladi
      "tabel": "00012",            // 1C dagi tabel raqami (Сотрудники.Код). Botda: /tabel 5 00012
      "fish": "Karimov Jasur Anvarovich",
      "lavozim": "Dizayner",
      "sana": "2026-12-02",
      "holat": "bonus",            // bonus | jarima | sababli | bekor
      "bonus": 10000,
      "jarima": 0,
      "foiz": 85,                  // hisobot to'liqligi, % (topshirmagan bo'lsa null)
      "izoh": ""                   // masalan: "kechikib topshirgan 22:04", "kasal"
    }
  ]
}
```

- `holat = "bekor"` — kun hisobdan chiqarildi (masalan, keyin dam olish kuni deb belgilandi). Summalar 0, yozuvni o'chirish yoki nolga tenglash kerak.
- Bitta so'rovda 200 tagacha yozuv bo'ladi.
- Javob: **HTTP 200** va `{"ok": true}`. Boshqa har qanday javob xato hisoblanadi, bot keyinroq qayta yuboradi. Qayta yuborish xavfsiz, chunki kalit bo'yicha ustidan yoziladi.

## 1C tomonda

**1. Registr** `РегистрСведений.АлканаБонусЖарима` (независимый, непериодический):

| Измерение | Тип |
|---|---|
| Ключ | Строка(30) |

| Ресурс / Реквизит | Тип |
|---|---|
| Сотрудник | СправочникСсылка.Сотрудники |
| Дата | Дата |
| Статус | Строка(10) |
| Бонус | Число(15,2) |
| Штраф | Число(15,2) |
| Процент | Число(3) |
| Комментарий | Строка(200) |

**2. HTTP-servis** `alcana`, shablon `/hisobot`, metod `POST`, обработчик `ХисоботPOST`:

```bsl
Функция ХисоботPOST(Запрос)
	Попытка
		Чтение = Новый ЧтениеJSON;
		Чтение.УстановитьСтроку(Запрос.ПолучитьТелоКакСтроку("UTF-8"));
		Данные = ПрочитатьJSON(Чтение, Ложь);
		Чтение.Закрыть();

		НачатьТранзакцию();
		Для Каждого З Из Данные.yozuvlar Цикл
			Набор = РегистрыСведений.АлканаБонусЖарима.СоздатьНаборЗаписей();
			Набор.Отбор.Ключ.Установить(З.id);
			Если З.holat <> "bekor" Тогда
				Сотрудник = Справочники.Сотрудники.НайтиПоКоду(З.tabel);
				Если Сотрудник.Пустая() Тогда
					ВызватьИсключение "Не найден сотрудник с табельным номером " + З.tabel + " (" + З.fish + ")";
				КонецЕсли;
				Запись = Набор.Добавить();
				Запись.Ключ = З.id;
				Запись.Сотрудник = Сотрудник;
				Запись.Дата = XMLЗначение(Тип("Дата"), З.sana);
				Запись.Статус = З.holat;
				Запись.Бонус = З.bonus;
				Запись.Штраф = З.jarima;
				Запись.Процент = ?(З.foiz = Неопределено, 0, З.foiz);
				Запись.Комментарий = З.izoh;
			КонецЕсли;
			Набор.Записать(Истина); // "bekor" — пустой набор, запись удаляется
		КонецЦикла;
		ЗафиксироватьТранзакцию();

		Ответ = Новый HTTPСервисОтвет(200);
		Ответ.УстановитьТелоИзСтроки("{""ok"": true}", "UTF-8");
	Исключение
		Если ТранзакцияАктивна() Тогда
			ОтменитьТранзакцию();
		КонецЕсли;
		Ответ = Новый HTTPСервисОтвет(400);
		Ответ.УстановитьТелоИзСтроки("{""ok"": false, ""error"": """ + СтрЗаменить(КраткоеПредставлениеОшибки(ИнформацияОбОшибке()), """", "'") + """}", "UTF-8");
	КонецПопытки;
	Ответ.Заголовки.Вставить("Content-Type", "application/json; charset=utf-8");
	Возврат Ответ;
КонецФункции
```

Tabel raqami boshqa joyda saqlansa (masalan, `ТабельныйНомер` rekviziti yoki ПИНФЛ bo'yicha), qidiruv qatorini o'zgartiring.

**3. Publikatsiya:** bazani veb-serverga (Apache/IIS) chiqaring, HTTP-servisni yoqing. Faqat shu servisga huquqi bo'lgan alohida 1C foydalanuvchi oching. HTTPS majburiy, chunki parol shu kanal orqali o'tadi. Bot turgan server IP'sidan kirishga ruxsat bering.

**4. Oy oxiri:** registrdan xodimlar bo'yicha `Бонус` va `Штраф` yig'indisini olib, konfiguratsiyangizdagi hujjatni yarating. Masalan, ZUP'da «Премия» / «Разовое начисление» va «Удержание» hujjatlari, alohida hisoblash va ushlab qolish turlari bilan. Bu qism konfiguratsiyaga bog'liq, uni siz yozasiz.

## Bot tomonda (admin)

`.env`:
```
ONEC_URL=https://<server>/<baza>/hs/alcana/hisobot
ONEC_USER=alcana_bot
ONEC_PASSWORD=...
```
- `/tabel 5 00012` — xodimga 1C tabel raqamini biriktirish. Tabelsiz xodimlar 1C ga ketmaydi, bot ro'yxatini ko'rsatadi.
- `/1c` — holat, oxirgi xato va hozir yuborish.
- Xato bo'lsa bot kuniga bir marta adminga yozadi va har soatda qayta urinadi.
