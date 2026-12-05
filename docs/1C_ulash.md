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

**3. Publikatsiya:** Bot 1C bilan bir ofis tarmog'ida tursa (masalan, noutbuk ofisda), internetga chiqarish shart emas — ichki manzil yetadi: `http://192.168.x.x/<baza>/hs/alcana/hisobot`. Tashqaridan ulansa: bazani veb-serverga (Apache/IIS) chiqaring, HTTP-servisni yoqing. Faqat shu servisga huquqi bo'lgan alohida 1C foydalanuvchi oching. HTTPS majburiy, chunki parol shu kanal orqali o'tadi. Bot turgan server IP'sidan kirishga ruxsat bering.

**4. Oy oxiri:** buni bot o'zi qiladi — pastdagi «Oylik qoralama hujjatlar» bo'limiga qarang.

## Oylik qoralama hujjatlar (`/qoralama`)

Bot har kuni 22:11 da, xato bo'lsa har soatda qayta, kunlik yozuvlardan keyin oy bo'yicha jami summalarni yuboradi. 1C bulardan **ikkita hujjat** yaratadi yoki yangilaydi: bonus (hisoblash) va jarima (ushlab qolish). Hujjatlar **faqat yoziladi, o'tkazilmaydi** (`РежимЗаписиДокумента.Запись`). Ular qoralama bo'lib turadi: buxgalter oy oxirida tekshiradi va o'zi o'tkazadi.

- Oy davomida qoralama har kuni yangilanib boradi: summalar o'zgarsa, jadval qayta to'ldiriladi.
- O'tgan oyning qoralamasi yangi oyning 10-sanasigacha yangilanadi (kech tuzatishlar uchun).
- Hujjat **o'tkazilgan** bo'lsa, 1C uni o'zgartirmaydi va `otkazilgan: true` qaytaradi. Bot shundan keyin u oyga tegmaydi va adminga xabar beradi.
- Summalar o'zgarmagan bo'lsa, bot hech narsa yubormaydi.

### So'rov

```
POST https://<server>/<baza>/hs/alcana/qoralama
Authorization: Basic <login:parol>
Content-Type: application/json; charset=utf-8

{
  "manba": "alcana-bot",
  "oy": "2026-12",
  "holat": "qoralama",
  "hisob_sanasi": "2026-12-15",
  "xodimlar": [
    {
      "tabel": "00012",
      "fish": "Karimov Jasur Anvarovich",
      "lavozim": "Dizayner",
      "bonus_kun": 11,
      "jarima_kun": 1,
      "bonus": 110000,
      "jarima": 20000,
      "izoh": "topshirmagan: 05.12; sababli: 10.12 — kasal"
    }
  ]
}
```

### Javob

- Yangilandi: `{"ok": true, "hujjatlar": [{"turi": "bonus", "nomer": "0000-000123"}, {"turi": "jarima", "nomer": "0000-000124"}]}`
- Hujjat o'tkazilgan: HTTP 200 va `{"ok": false, "otkazilgan": true, "error": "..."}`
- Boshqa xato: HTTP 400 va `{"ok": false, "error": "..."}`. Bot keyinroq qayta urinadi.

### 1C tomonda

HTTP-servis `alcana` ga ikkinchi shablon qo'shing: `/qoralama`, metod `POST`, обработчик `QoralamaPOST`.

Hujjat turlari va ularning rekvizitlari konfiguratsiyaga qarab har xil bo'ladi. Pastdagi kodda `// ЗАМЕНИТЬ` deb belgilangan joylarni o'zingizniki bilan almashtiring, taxminan 10 qator. ZUP 3.1 uchun odatda bonus — `Документ.Премия` yoki `Документ.РазовоеНачисление`, jarima — ushlab qolish hujjati (bonus va jarima uchun alohida hisoblash/ushlab qolish turi ochish tavsiya etiladi).

```bsl
// ===== Настройка под конфигурацию =====
Функция ИмяДокумента(Вид)
	Возврат ?(Вид = "bonus", "Премия", "РазовоеУдержание");      // ЗАМЕНИТЬ: виды документов
КонецФункции

Процедура ЗаполнитьШапку(Док, Месяц, Вид)
	Док.Дата = ТекущаяДатаСеанса();
	Док.МесяцНачисления = Месяц;                                    // ЗАМЕНИТЬ: реквизит месяца
	// Док.Организация = ...; Док.ВидРасчета = ...;                 // ЗАМЕНИТЬ: обязательные реквизиты
КонецПроцедуры

Процедура ДобавитьСтроку(Док, Сотрудник, Сумма, Комментарий)
	Стр = Док.Начисления.Добавить();                                // ЗАМЕНИТЬ: табличная часть
	Стр.Сотрудник = Сотрудник;
	Стр.Результат = Сумма;                                          // ЗАМЕНИТЬ: реквизит суммы
КонецПроцедуры
// ======================================

Функция ОтветJSON(Код, Данные)
	Запись = Новый ЗаписьJSON;
	Запись.УстановитьСтроку();
	ЗаписатьJSON(Запись, Данные);
	Ответ = Новый HTTPСервисОтвет(Код);
	Ответ.Заголовки.Вставить("Content-Type", "application/json; charset=utf-8");
	Ответ.УстановитьТелоИзСтроки(Запись.Закрыть(), "UTF-8");
	Возврат Ответ;
КонецФункции

Функция НайтиПоМетке(Вид, Метка)
	Запрос = Новый Запрос(
	"ВЫБРАТЬ ПЕРВЫЕ 1 Д.Ссылка КАК Ссылка
	|ИЗ Документ." + ИмяДокумента(Вид) + " КАК Д
	|ГДЕ НЕ Д.ПометкаУдаления
	|	И ВЫРАЗИТЬ(Д.Комментарий КАК СТРОКА(100)) ПОДОБНО &Метка");
	Запрос.УстановитьПараметр("Метка", Метка + "%");
	Выборка = Запрос.Выполнить().Выбрать();
	Возврат ?(Выборка.Следующий(), Выборка.Ссылка, Неопределено);
КонецФункции

Функция QoralamaPOST(Запрос)
	Попытка
		Чтение = Новый ЧтениеJSON;
		Чтение.УстановитьСтроку(Запрос.ПолучитьТелоКакСтроку("UTF-8"));
		Данные = ПрочитатьJSON(Чтение, Ложь);
		Чтение.Закрыть();
		Месяц = Дата(Число(Лев(Данные.oy, 4)), Число(Прав(Данные.oy, 2)), 1);

		Документы = Новый Массив;
		НачатьТранзакцию();
		Для Каждого Вид Из СтрРазделить("bonus,jarima", ",") Цикл
			Метка = "[alcana-bot " + Данные.oy + " " + Вид + "]";
			Ссылка = НайтиПоМетке(Вид, Метка);
			Если Ссылка <> Неопределено И Ссылка.Проведен Тогда
				ОтменитьТранзакцию();
				Возврат ОтветJSON(200, Новый Структура("ok,otkazilgan,error", Ложь, Истина,
					"Документ " + Ссылка.Номер + " уже проведён"));
			КонецЕсли;

			Строки = Новый Массив;
			Для Каждого Х Из Данные.xodimlar Цикл
				Сумма = ?(Вид = "bonus", Х.bonus, Х.jarima);
				Если Сумма <> 0 Тогда
					Строки.Добавить(Х);
				КонецЕсли;
			КонецЦикла;
			Если Строки.Количество() = 0 И Ссылка = Неопределено Тогда
				Продолжить;
			КонецЕсли;

			Док = ?(Ссылка = Неопределено, Документы[ИмяДокумента(Вид)].СоздатьДокумент(), Ссылка.ПолучитьОбъект());
			ЗаполнитьШапку(Док, Месяц, Вид);
			Док.Комментарий = Метка + " Qoralama, bot " + Данные.hisob_sanasi + " holatiga to'ldirdi. Tekshirib o'tkazing.";
			Док.Начисления.Очистить();                                  // ЗАМЕНИТЬ: та же табличная часть
			Для Каждого Х Из Строки Цикл
				Сотрудник = Справочники.Сотрудники.НайтиПоКоду(Х.tabel);
				Если Сотрудник.Пустая() Тогда
					ВызватьИсключение "Не найден сотрудник с табельным номером " + Х.tabel + " (" + Х.fish + ")";
				КонецЕсли;
				ДобавитьСтроку(Док, Сотрудник, ?(Вид = "bonus", Х.bonus, Х.jarima), Х.izoh);
			КонецЦикла;
			Док.Записать(РежимЗаписиДокумента.Запись);                 // ТОЛЬКО ЗАПИСЬ, БЕЗ ПРОВЕДЕНИЯ
			Документы.Добавить(Новый Структура("turi,nomer", Вид, Док.Номер));
		КонецЦикла;
		ЗафиксироватьТранзакцию();
		Возврат ОтветJSON(200, Новый Структура("ok,hujjatlar", Истина, Документы));
	Исключение
		Если ТранзакцияАктивна() Тогда
			ОтменитьТранзакцию();
		КонецЕсли;
		Возврат ОтветJSON(400, Новый Структура("ok,error", Ложь, КраткоеПредставлениеОшибки(ИнформацияОбОшибке())));
	КонецПопытки;
КонецФункции
```

Bot ulangan foydalanuvchiga faqat shu ikki hujjatni **yozish** huquqini bering, **o'tkazish** huquqini bermang. Shunda bot xato qilsa ham hujjat o'tkazilib ketmaydi.

Qoralamalarni o'chirish kerak bo'lsa, `.env` da `ONEC_QORALAMA=0` qiling. Kunlik yozuvlar registrga yozilaveradi.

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
