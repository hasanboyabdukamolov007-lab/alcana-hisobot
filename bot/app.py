"""Telegram bot: ro'yxatdan o'tish, hisobot topshirish, admin buyruqlari, kunlik vazifalar."""
import asyncio
import json
import logging
import os
from datetime import date, datetime, time, timedelta
from html import escape as _esc


def escape(s: str) -> str:
    return _esc(s, quote=False)

from telegram import (BotCommand, BotCommandScopeAllPrivateChats, BotCommandScopeChat, InlineKeyboardButton,
                      InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup, Update)
from telegram.constants import ChatType, ParseMode
from telegram.error import BadRequest, TelegramError
from telegram.ext import (Application, ApplicationBuilder, CallbackQueryHandler, ChatMemberHandler, CommandHandler, ContextTypes,
                          ConversationHandler, Defaults, MessageHandler, filters)

from . import config, onec, texts
from .db import DB, Employee
from .export import month_workbook
from .logic import BONUS, JARIMA, KECH, KUTILMOQDA, SABABLI, TOPSHIRDI, Ledger, fmt_day, money
from .templates import ROLES, hint, is_answered, percent, questions_for, validate

log = logging.getLogger("alcana")

ANSWER, CONFIRM, REG_NAME = range(3)
BTN_REPORT = "📝 Hisobot topshirish"
BTN_ME = "📈 Mening natijam"
EMP_KB = ReplyKeyboardMarkup([[KeyboardButton(BTN_REPORT)], [KeyboardButton(BTN_ME)]], resize_keyboard=True)


# ---------------------------------------------------------------- yordamchi
def cfg(ctx) -> config.Config:
    return ctx.bot_data["cfg"]


def db(ctx) -> DB:
    return ctx.bot_data["db"]


def led(ctx) -> Ledger:
    return ctx.bot_data["led"]


def now(ctx) -> datetime:
    return datetime.now(cfg(ctx).tz)


def is_admin(ctx, user_id: int) -> bool:
    return user_id in cfg(ctx).admin_ids


def parse_day(text: str, today: date) -> date | None:
    text = text.strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d.%m.%y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    try:
        return datetime.strptime(f"{text}.{today.year}", "%d.%m.%Y").date()
    except ValueError:
        return None


async def send(ctx, chat_id: int, text: str, **kw) -> int | None:
    try:
        msg = await ctx.bot.send_message(chat_id, text, parse_mode=ParseMode.HTML, disable_web_page_preview=True, **kw)
        return msg.message_id
    except TelegramError as e:
        log.warning("send to %s failed: %s", chat_id, e)
        return None


async def to_admins(ctx, text: str, **kw) -> None:
    for a in cfg(ctx).admin_ids:
        await send(ctx, a, text, **kw)


def group_id(ctx) -> int | None:
    v = db(ctx).get_setting("group_id")
    return int(v) if v else None


def month_em(ctx, emp: Employee):
    n = now(ctx)
    rows = led(ctx).month(n.year, n.month, n, [emp])
    return rows[0] if rows else None


def admin_only(fn):
    async def wrap(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if not is_admin(ctx, update.effective_user.id):
            return
        return await fn(update, ctx)
    wrap.__name__ = fn.__name__
    return wrap


# ---------------------------------------------------------------- /start va ro'yxat
ADMIN_HELP = """<b>Admin buyruqlari</b>

<b>Sozlash</b>
/guruh — guruh ichida yozing: bot hisobotlarni shu guruhga tashlaydi
/elon — guruhga e'lon: xodimlarni otmetka qilib, qoida va tugma bilan
/men — o'zingizni ham xodim sifatida qo'shish (hisobot topshirish uchun)
/xodimlar — ro'yxat (ID va tabel bilan)
/tabel 5 00012 — 1C dagi tabel raqamini biriktirish
/lavozim 5 — 5-xodim lavozimini o'zgartirish
/bolim 5 sex — bo'limni o'zgartirish (ofis / sex)
/ochir 5 — xodimni o'chirish (ishdan ketdi)
/boshlash 5 — xodim hisobini bugundan boshlash (/boshlash 5 01.12 — boshqa kundan)

<b>Ko'rish</b>
/bugun — bugun kim topshirdi, kim yo'q
/kun 03.12 — boshqa kun
/korish 5 03.12 — 5-xodimning shu kungi hisoboti
/natija 5 — 5-xodimning shu oydagi holati
/oy — shu oy Excel + batafsil hisobot (/oy 11.2026 — boshqa oy)

<b>Kunlar</b>
/dam 01.01 Yangi yil — dam olish kuni (hech kim jarima olmaydi)
/ishkuni 07.12 — yakshanbani ish kuni qilish
/kunbekor 01.01 — yuqoridagi belgini olib tashlash
/sababli 5 03.12 kasal — sababli (na bonus, na jarima)
/sababli 5 10.12-20.12 ta'til — oraliq
/sababsiz 5 03.12 — sababli belgini olib tashlash
/haftalik 5 du,pa o'qish — har dushanba va payshanba istisno (du-pa — oraliq; /haftalik 5 yo'q — bekor)

<b>Qo'lda</b>
/xulosa — guruhdagi bugungi kunlik xabarni hozir yangilash
/eslat — topshirmaganlarga hozir eslatma

<b>1C</b>
/1c — holat va hozir yuborish (bot o'zi 22:11 da va har soatda yuboradi)"""

EMP_HELP = """<b>Qanday ishlaydi</b>
• Har ish kuni (dushanba–shanba) {deadline} gacha «📝 Hisobot topshirish» tugmasini bosing. {cutoff} gacha ogohlantirish bilan qabul qilinadi, keyin — yopiladi.
• Bot savollarni bittadan beradi. Bo'lmasa — «yo'q» yoki 0 yozing. O'tkazib yuborilgan savol foizni tushiradi.
• Hisobot o'zi guruhga tushadi.
• Topshirsangiz <b>+{bonus}</b>, {cutoff} gacha topshirmasangiz <b>−{fine}</b>.
• Kamida {min}% to'ldirilgan hisobot qabul qilinadi."""


def emp_help(ctx) -> str:
    c = cfg(ctx)
    return EMP_HELP.format(deadline=f"{c.deadline:%H:%M}", cutoff=f"{c.cutoff:%H:%M}", bonus=money(c.bonus), fine=money(c.fine), min=c.min_percent)


async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != ChatType.PRIVATE:
        return ConversationHandler.END
    user = update.effective_user
    emp = db(ctx).employee_by_tg(user.id)
    if is_admin(ctx, user.id):
        if emp and emp.active:
            await update.message.reply_html(ADMIN_HELP + f"\n\nSiz xodim sifatida ham ro'yxatdasiz: {texts.role_title(emp)}.",
                                            reply_markup=EMP_KB)
        else:
            await update.message.reply_html(ADMIN_HELP, reply_markup=SELF_REG_KB)
        return ConversationHandler.END
    if emp and emp.active:
        await update.message.reply_html(
            f"Assalomu alaykum, {escape(emp.full_name)}!\nLavozim: {texts.role_title(emp)}\n\n{emp_help(ctx)}",
            reply_markup=EMP_KB)
        return ConversationHandler.END
    if db(ctx).get_pending(user.id):
        await update.message.reply_text("So'rovingiz adminga yuborilgan. Tasdiqlanishini kuting.")
        return ConversationHandler.END
    await update.message.reply_text("Assalomu alaykum! Alcana Print hisobot boti.\n\nFamiliya, ism, sharifingizni to'liq yozing:")
    return REG_NAME


SELF_REG_KB = InlineKeyboardMarkup([[InlineKeyboardButton("👤 O'zim ham hisobot topshiraman", callback_data="selfreg")]])


async def self_reg(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Admin o'zini xodim sifatida qo'shadi: tugma yoki /men."""
    user = update.effective_user
    if update.callback_query:
        await update.callback_query.answer()
    if not is_admin(ctx, user.id):
        return ConversationHandler.END
    emp = db(ctx).employee_by_tg(user.id)
    if emp and emp.active:
        await send(ctx, user.id, f"Siz allaqachon ro'yxatdasiz: {texts.role_title(emp)}. Lavozimni o'zgartirish: /lavozim {emp.id}",
                   reply_markup=EMP_KB)
        return ConversationHandler.END
    await send(ctx, user.id, "Familiya, ism, sharifingizni to'liq yozing:")
    return REG_NAME


async def reg_name(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    name = " ".join(update.message.text.split())
    if len(name) < 5 or len(name.split()) < 2:
        await update.message.reply_text("To'liq yozing: familiya va ism (masalan: Karimov Jasur Anvarovich).")
        return REG_NAME
    user = update.effective_user
    db(ctx).add_pending(user.id, name, user.username, now(ctx))
    rows = []
    keys = list(ROLES)
    for i in range(0, len(keys), 2):
        rows.append([InlineKeyboardButton(ROLES[k].title, callback_data=f"reg:{user.id}:{k}") for k in keys[i:i + 2]])
    rows.append([InlineKeyboardButton("🚫 Rad etish", callback_data=f"reg:{user.id}:-")])
    uname = f" (@{escape(user.username)})" if user.username else ""
    await to_admins(ctx, f"🆕 Yangi xodim: <b>{escape(name)}</b>{uname}\nLavozimini tanlang:",
                    reply_markup=InlineKeyboardMarkup(rows))
    await update.message.reply_text("Rahmat! So'rov adminga yuborildi. Tasdiqlangach, xabar keladi.")
    return ConversationHandler.END


async def reg_decide(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not is_admin(ctx, q.from_user.id):
        return await q.answer()
    _, tg_id, role = q.data.split(":")
    tg_id = int(tg_id)
    if role != "-" and role not in ROLES:
        return await q.answer("Bu lavozim endi yo'q. Xodim /start ni qayta bossin.", show_alert=True)
    p = db(ctx).get_pending(tg_id)
    if not p:
        await q.answer("Bu so'rov allaqachon ko'rib chiqilgan.")
        return await q.edit_message_reply_markup(None)
    await q.answer()
    if role == "-":
        db(ctx).drop_pending(tg_id)
        await q.edit_message_text(f"🚫 Rad etildi: {escape(p['full_name'])}", parse_mode=ParseMode.HTML)
        return await send(ctx, tg_id, "So'rovingiz rad etildi. Savol bo'lsa, rahbaringizga murojaat qiling.")
    n = now(ctx)
    # muddatgacha qo'shilsa — bugundan (hali topshirishga ulguradi), keyin — ertadan
    start_day = n.date() if not led(ctx).is_closed(n.date(), n) else n.date() + timedelta(days=1)
    emp = db(ctx).add_employee(tg_id, p["full_name"], p["username"], role, ROLES[role].dept, start_day)
    db(ctx).drop_pending(tg_id)
    await q.edit_message_text(
        f"✅ Qo'shildi: #{emp.id} <b>{escape(emp.full_name)}</b> — {ROLES[role].title}\nHisob {start_day:%d.%m.%Y} dan.",
        parse_mode=ParseMode.HTML)
    await send(ctx, tg_id, f"✅ Siz ro'yxatga qo'shildingiz: <b>{ROLES[role].title}</b>.\n"
                           f"Hisobot {start_day:%d.%m.%Y} dan hisoblanadi.\n\n{emp_help(ctx)}", reply_markup=EMP_KB)


# ---------------------------------------------------------------- hisobot topshirish
def q_markup() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("⏭ O'tkazib yuborish", callback_data="r:skip"),
                                  InlineKeyboardButton("❌ Bekor", callback_data="r:cancel")]])


async def ask(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    st = ctx.user_data["r"]
    qs = questions_for(st["role"])
    qn = qs[st["idx"]]
    h = hint(qn)
    hint_text = f"\n<i>{escape(h)}</i>" if h else ""
    await send(ctx, update.effective_chat.id, f"<b>{st['idx'] + 1}/{len(qs)}.</b> {escape(qn.text)}{hint_text}", reply_markup=q_markup())


async def report_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != ChatType.PRIVATE:
        return ConversationHandler.END
    emp = db(ctx).employee_by_tg(update.effective_user.id)
    if not emp or not emp.active:
        await update.message.reply_text("Siz ro'yxatda yo'qsiz. /start bosing.")
        return ConversationHandler.END
    if emp.role not in ROLES:
        await update.message.reply_text("Sizning lavozimingizdan kunlik hisobot talab qilinmaydi.")
        return ConversationHandler.END
    n = now(ctx)
    day = n.date()
    L = led(ctx)
    if day < emp.start_day:
        await update.message.reply_text(f"Hisobot {emp.start_day:%d.%m.%Y} dan boshlanadi. Bugun topshirish shart emas.")
        return ConversationHandler.END
    if not L.due(emp, day):
        if n.date().weekday() in emp.off_weekdays:
            await update.message.reply_text("Bugun siz uchun hisobot talab qilinmaydi (haftalik istisno).")
        else:
            await update.message.reply_text("Bugun dam olish kuni — hisobot talab qilinmaydi. Yaxshi dam oling!")
        return ConversationHandler.END
    if L.is_closed(day, n):
        await update.message.reply_text(
            f"Bugungi hisobot qabuli {L.cutoff:%H:%M} da yopildi — {money(L.fine)} jarima. Ertaga {L.deadline:%H:%M} gacha topshiring.")
        return ConversationHandler.END
    ctx.user_data["r"] = {"day": day.isoformat(), "role": emp.role, "idx": 0, "answers": {}}
    existing = db(ctx).report(emp.id, day)
    if existing:
        await update.message.reply_html(
            f"Bugungi hisobotingiz bor ({existing.percent}%, {existing.submitted_at:%H:%M}).\n"
            "Qayta to'ldirsangiz, eskisi almashtiriladi.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✏️ Qayta to'ldirish", callback_data="r:go"),
                                                InlineKeyboardButton("❌ Kerak emas", callback_data="r:cancel")]]))
        return CONFIRM
    intro = f"Hisobot — {fmt_day(day)}. Savollar: {len(questions_for(emp.role))} ta."
    if n.time() >= L.deadline:
        intro += f"\n⚠️ Muddat {L.deadline:%H:%M} edi. {L.cutoff:%H:%M} gacha ogohlantirish bilan qabul qilinadi — tezroq to'ldiring."
    intro += "\nBo'lmasa — «yo'q» yoki 0 yozing."
    await update.message.reply_text(intro)
    await ask(update, ctx)
    return ANSWER


async def answer(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    st = ctx.user_data.get("r")
    if not st:
        return ConversationHandler.END
    qs = questions_for(st["role"])
    qn = qs[st["idx"]]
    text = update.message.text.strip()
    err = validate(qn, text)
    if err:
        await update.message.reply_text(err)
        return ANSWER
    st["answers"][qn.key] = text
    return await next_q(update, ctx)


async def next_q(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    st = ctx.user_data["r"]
    st["idx"] += 1
    if st["idx"] < len(questions_for(st["role"])):
        await ask(update, ctx)
        return ANSWER
    return await preview(update, ctx)


async def preview(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    st = ctx.user_data["r"]
    emp = db(ctx).employee_by_tg(update.effective_user.id)
    p = percent(st["role"], st["answers"])
    st["percent"] = p
    body = texts.report_text(emp, date.fromisoformat(st["day"]), st["answers"])
    min_p = cfg(ctx).min_percent
    if p < min_p:
        missing = [q.text for q in questions_for(st["role"]) if not is_answered(st["answers"].get(q.key))]
        msg = (f"{body}\n\n❗️ To'ldirilgan: <b>{p}%</b>. Qabul qilish uchun kamida {min_p}% kerak.\n"
               f"Javobsiz qolgan: {len(missing)} ta savol. Qaytadan to'ldiring.")
        kb = [[InlineKeyboardButton("✏️ Qaytadan", callback_data="r:go"), InlineKeyboardButton("❌ Bekor", callback_data="r:cancel")]]
    else:
        msg = f"{body}\n\nTo'ldirilgan: <b>{p}%</b>. Guruhga yuboraymi?"
        kb = [[InlineKeyboardButton("✅ Yuborish", callback_data="r:send")],
              [InlineKeyboardButton("✏️ Qaytadan", callback_data="r:go"), InlineKeyboardButton("❌ Bekor", callback_data="r:cancel")]]
    await send(ctx, update.effective_chat.id, msg, reply_markup=InlineKeyboardMarkup(kb))
    return CONFIRM


async def report_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    action = q.data.split(":")[1]
    st = ctx.user_data.get("r")
    try:
        await q.edit_message_reply_markup(None)
    except TelegramError:
        pass
    if not st or action == "cancel":
        ctx.user_data.pop("r", None)
        await send(ctx, q.message.chat_id, "Bekor qilindi.", reply_markup=EMP_KB)
        return ConversationHandler.END
    if action == "skip":
        return await next_q(update, ctx)
    if action == "go":
        st.update(idx=0, answers={})
        await ask(update, ctx)
        return ANSWER
    if action == "send":
        return await submit(update, ctx)
    return CONFIRM


async def submit(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    st = ctx.user_data.pop("r")
    emp = db(ctx).employee_by_tg(update.effective_user.id)
    day = date.fromisoformat(st["day"])
    n = now(ctx)
    L = led(ctx)
    if n >= L.cutoff_at(day, cfg(ctx).tz):
        await send(ctx, update.effective_chat.id,
                   f"❌ Kech: qabul {L.cutoff:%H:%M} da yopildi, hisobot yuborilmadi — {money(L.fine)} jarima.", reply_markup=EMP_KB)
        return ConversationHandler.END
    late = n >= L.deadline_at(day, cfg(ctx).tz)
    old = db(ctx).report(emp.id, day)
    if old and not old.late and late:
        # o'z vaqtida topshirilgan hisobotni kech qayta yozib, bonusni yo'qotmasin
        late = False
        n = old.submitted_at
    db(ctx).save_report(emp.id, day, st["answers"], st["percent"], n, late)
    ok = await refresh_day(ctx, day)
    if not group_id(ctx):
        await to_admins(ctx, "⚠️ Guruh ulanmagan — hisobot guruhga tushmadi. Guruhda /guruh yozing.")
    where = "Guruhdagi kunlik hisobotga qo'shildi." if ok else "Saqlandi."
    if late:
        text = (f"✅ Hisobot qabul qilindi ({st['percent']}%). {where}\n+{money(L.bonus)} bonus.\n"
                f"⚠️ Ogohlantirish: muddat {L.deadline:%H:%M} edi. Ertaga o'z vaqtida!")
    else:
        text = f"✅ Hisobot qabul qilindi ({st['percent']}%). {where}\n+{money(L.bonus)} bonus. Rahmat!"
    await send(ctx, update.effective_chat.id, text, reply_markup=EMP_KB)
    return ConversationHandler.END


async def press_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Yuqoridagi tugmalardan birini bosing (✅ Yuborish / ✏️ Qaytadan / ❌ Bekor).")
    return CONFIRM


async def conv_cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data.pop("r", None)
    await update.message.reply_text("Bekor qilindi.", reply_markup=EMP_KB)
    return ConversationHandler.END


async def my_result(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    emp = db(ctx).employee_by_tg(update.effective_user.id)
    if not emp or not emp.active:
        return await update.message.reply_text("Siz ro'yxatda yo'qsiz. /start bosing.")
    em = month_em(ctx, emp)
    L = led(ctx)
    n = now(ctx)
    lines = [texts.month_line(em, L) or "Bu oy hali hisob yo'q."]
    st = em.days.get(n.date()) if em else None
    if st == TOPSHIRDI:
        lines.append("Bugungi hisobot: ✅ topshirilgan.")
    elif st:
        lines.append(f"Bugungi hisobot: {texts.STATUS_LABEL[st]}.")
    s = L.streak(emp, n)
    if s:
        lines.append(f"🔥 Ketma-ket: {s} kun.")
    if em:
        lines.append(texts.explain(em, L).capitalize())
    await update.message.reply_html("\n".join(lines), reply_markup=EMP_KB)


# ---------------------------------------------------------------- admin
async def track_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Guruhga yozgan odamni eslab qoladi (Telegram a'zolar ro'yxatini bermaydi)."""
    u = update.effective_user
    if u and not u.is_bot and update.effective_chat and update.effective_chat.id == group_id(ctx):
        db(ctx).upsert_member(u.id, u.full_name, u.username, now(ctx))


async def track_member(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    cm = update.chat_member
    if not cm or cm.chat.id != group_id(ctx):
        return
    u = cm.new_chat_member.user
    if u.is_bot:
        return
    if cm.new_chat_member.status in ("left", "kicked"):
        db(ctx).remove_member(u.id)
    else:
        db(ctx).upsert_member(u.id, u.full_name, u.username, now(ctx))


async def announce(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Guruhga e'lon: adminlardan tashqari hammani otmetka qilib, tugma bilan."""
    if not is_admin(ctx, update.effective_user.id):
        return
    gid = group_id(ctx)
    if not gid:
        return await update.message.reply_text("Avval guruhda /guruh yozing.")
    try:
        admins = {m.user.id for m in await ctx.bot.get_chat_administrators(gid)}
    except TelegramError:
        admins = set()
    admins |= set(cfg(ctx).admin_ids)
    people: dict[int, str] = {tg: name for tg, name, _ in db(ctx).members()}
    for e in db(ctx).employees():
        people[e.tg_id] = e.full_name
    registered = {e.tg_id for e in db(ctx).employees()}
    new = [texts.tg_mention(tg, n) for tg, n in sorted(people.items(), key=lambda x: x[1])
           if tg not in admins and tg not in registered]
    reg = [texts.tg_mention(tg, n) for tg, n in sorted(people.items(), key=lambda x: x[1])
           if tg not in admins and tg in registered]
    reminders = ", ".join(f"{t:%H:%M}" for t in cfg(ctx).reminder_times)
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("📝 Ro'yxatdan o'tish / hisobot topshirish",
                                                     url=f"https://t.me/{ctx.bot.username}?start=guruh")]])
    msg_id = await send(ctx, gid, texts.group_intro(new, reg, led(ctx), reminders), reply_markup=kb)
    if not msg_id:
        return await update.message.reply_text("Guruhga yuborilmadi. Bot guruhda borligini tekshiring.")
    pinned = True
    try:
        await ctx.bot.pin_chat_message(gid, msg_id, disable_notification=False)
    except TelegramError:
        pinned = False
    try:
        total = await ctx.bot.get_chat_member_count(gid)
    except TelegramError:
        total = None
    seen = len(new) + len(reg)
    pin_note = " va qadab qo'yildi" if pinned else ""
    lines = [f"✅ E'lon guruhga yuborildi{pin_note}.",
             f"Otmetka qilindi: {seen} kishi (ro'yxatdan o'tmagan: {len(new)}, o'tgan: {len(reg)})."]
    if total:
        lines.append(f"Guruhda jami {total} kishi, adminlar {len(admins)} ta. Bot ko'rmagan a'zolar tugma orqali o'tadi.")
    if not pinned:
        lines.append("Qadash uchun botni guruhda admin qiling.")
    if update.effective_chat.type == ChatType.PRIVATE:
        await update.message.reply_text("\n".join(lines))
    else:
        await to_admins(ctx, "\n".join(lines))


async def set_group(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == ChatType.PRIVATE:
        if is_admin(ctx, update.effective_user.id):
            await update.message.reply_text("Bu buyruqni guruhning o'zida yozing (botni avval guruhga qo'shing).")
        return
    if not is_admin(ctx, update.effective_user.id):
        return
    db(ctx).set_setting("group_id", str(update.effective_chat.id))
    await update.message.reply_text("✅ Guruh ulandi. Hisobotlar va kunlik xulosa shu yerga tushadi.")
    await to_admins(ctx, "Guruh ulandi. Xodimlarga e'lon yuborish: /elon\n"
                         "Maslahat: botni guruhda admin qiling — shunda u a'zolarni ko'radi va e'lonni qadab qo'yadi.")


@admin_only
async def list_emps(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    emps = db(ctx).employees()
    if not emps:
        return await update.message.reply_text("Hali xodim yo'q. Xodimlar botga /start bosib ro'yxatdan o'tadi.")
    lines = [f"<b>Xodimlar: {len(emps)}</b>"]
    for dept in ("ofis", "sex"):
        part = [e for e in emps if e.dept == dept]
        if part:
            lines.append(f"\n<b>{texts.DEPT_TITLES[dept]}</b>")
            lines += [f"#{e.id} {escape(e.full_name)} — {texts.role_title(e)}" + (f" · tabel {escape(e.tabel)}" if e.tabel else " · <i>tabel yo'q</i>")
                      + (f" · har hafta istisno: {weekdays_text(e.off_weekdays)}" if e.off_weekdays else "")
                      for e in part]
    await update.message.reply_html("\n".join(lines))


def _emp_arg(ctx, args) -> Employee | None:
    if not args:
        return None
    try:
        return db(ctx).employee(int(args[0].lstrip("#")))
    except ValueError:
        return None


@admin_only
async def set_role(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    emp = _emp_arg(ctx, ctx.args)
    if not emp:
        return await update.message.reply_text("Masalan: /lavozim 5  (ID — /xodimlar dan)")
    keys = list(ROLES)
    rows = [[InlineKeyboardButton(ROLES[k].title, callback_data=f"role:{emp.id}:{k}") for k in keys[i:i + 2]]
            for i in range(0, len(keys), 2)]
    await update.message.reply_html(f"{escape(emp.full_name)} — yangi lavozim:", reply_markup=InlineKeyboardMarkup(rows))


async def role_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not is_admin(ctx, q.from_user.id):
        return await q.answer()
    await q.answer()
    _, emp_id, role = q.data.split(":")
    if role not in ROLES:
        return await q.edit_message_text("Bu lavozim endi yo'q. /lavozim ni qayta yozing.")
    db(ctx).update_employee(int(emp_id), role=role, dept=ROLES[role].dept)
    emp = db(ctx).employee(int(emp_id))
    await q.edit_message_text(f"✅ {escape(emp.full_name)} — {ROLES[role].title} ({emp.dept})", parse_mode=ParseMode.HTML)


@admin_only
async def set_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """/boshlash 5 [sana] — xodim hisobini shu kundan boshlash (sanasiz — bugundan)."""
    emp = _emp_arg(ctx, ctx.args)
    n = now(ctx)
    d = parse_day(ctx.args[1], n.date()) if len(ctx.args or []) > 1 else n.date()
    if not emp or not d:
        return await update.message.reply_text("Masalan: /boshlash 5 (bugundan) yoki /boshlash 5 01.12")
    db(ctx).update_employee(emp.id, start_day=d)
    await update.message.reply_text(f"✅ {emp.full_name}: hisob {d:%d.%m.%Y} dan.")
    if emp.tg_id != update.effective_user.id:
        await send(ctx, emp.tg_id, f"Hisobotingiz {d:%d.%m.%Y} dan hisoblanadi.", reply_markup=EMP_KB)


WD_SHORT = ["du", "se", "ch", "pa", "ju", "sh", "ya"]


def weekdays_text(days) -> str:
    from .logic import WEEKDAYS
    return ", ".join(WEEKDAYS[d] for d in sorted(days))


def parse_weekdays(text: str) -> frozenset[int] | None:
    """'du,pa' -> {0,3}; 'du-pa' -> {0,1,2,3}; 'dushanba,payshanba' ham bo'ladi."""
    def one(tok: str) -> int | None:
        tok = tok.strip().lower()[:2]
        return WD_SHORT.index(tok) if tok in WD_SHORT else None
    out = set()
    for part in text.split(","):
        if "-" in part:
            a, b = (one(x) for x in part.split("-", 1))
            if a is None or b is None or b < a:
                return None
            out.update(range(a, b + 1))
        else:
            d = one(part)
            if d is None:
                return None
            out.add(d)
    return frozenset(out) if out else None


@admin_only
async def weekly_off(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """/haftalik 5 du,pa [izoh] — har hafta shu kunlari xodimdan hisobot talab qilinmaydi."""
    emp = _emp_arg(ctx, ctx.args)
    if not emp or len(ctx.args) < 2:
        return await update.message.reply_text(
            "Masalan:\n/haftalik 5 du,pa o'qishda — har dushanba va payshanba\n"
            "/haftalik 5 du-pa — dushanbadan payshanbagacha\n/haftalik 5 yo'q — bekor qilish")
    if ctx.args[1].lower().replace("'", "").replace("‘", "") in ("yoq", "bekor", "-"):
        db(ctx).update_employee(emp.id, off_weekdays=None, off_note=None, off_since=None)
        await update.message.reply_text(f"✅ {emp.full_name}: haftalik istisno olib tashlandi.")
        return await send(ctx, emp.tg_id, "Haftalik istisno olib tashlandi: endi har ish kuni hisobot topshirasiz.")
    days = parse_weekdays(ctx.args[1])
    if not days:
        return await update.message.reply_text("Kunlar noto'g'ri. Yozilishi: du, se, ch, pa, ju, sh. Masalan: du,pa yoki du-pa")
    note = " ".join(ctx.args[2:]) or None
    since = now(ctx).date()
    db(ctx).update_employee(emp.id, off_weekdays=",".join(str(d) for d in sorted(days)), off_note=note, off_since=since)
    txt = weekdays_text(days)
    await update.message.reply_text(
        f"✅ {emp.full_name}: har hafta {txt} kunlari hisobot talab qilinmaydi — na bonus, na jarima."
        + (f"\nSabab: {note}" if note else "")
        + f"\n{since:%d.%m.%Y} dan amal qiladi. O'tgan kunlar uchun: /sababli {emp.id} sana")
    await send(ctx, emp.tg_id, f"ℹ️ Har hafta {txt} kunlari sizdan hisobot talab qilinmaydi." + (f" ({escape(note)})" if note else ""))


@admin_only
async def set_dept(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    emp = _emp_arg(ctx, ctx.args)
    if not emp or len(ctx.args) < 2 or ctx.args[1] not in ("ofis", "sex"):
        return await update.message.reply_text("Masalan: /bolim 5 sex")
    db(ctx).update_employee(emp.id, dept=ctx.args[1])
    await update.message.reply_text(f"✅ {emp.full_name} — {ctx.args[1]}")


@admin_only
async def deactivate(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    emp = _emp_arg(ctx, ctx.args)
    if not emp:
        return await update.message.reply_text("Masalan: /ochir 5")
    n = now(ctx)
    end = n.date() if led(ctx).is_closed(n.date(), n) else n.date() - timedelta(days=1)
    db(ctx).update_employee(emp.id, active=0, end_day=end)
    await update.message.reply_text(f"✅ {emp.full_name} o'chirildi. {end:%d.%m.%Y} gacha hisob saqlanadi.")


@admin_only
async def today_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    n = now(ctx)
    await update.message.reply_html(texts.admin_day(n.date(), led(ctx).day(n.date(), n)))


@admin_only
async def day_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    n = now(ctx)
    d = parse_day(ctx.args[0], n.date()) if ctx.args else None
    if not d:
        return await update.message.reply_text("Masalan: /kun 03.12")
    await update.message.reply_html(texts.admin_day(d, led(ctx).day(d, n)))


@admin_only
async def view_report(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    emp = _emp_arg(ctx, ctx.args)
    n = now(ctx)
    d = parse_day(ctx.args[1], n.date()) if len(ctx.args or []) > 1 else n.date()
    if not emp or not d:
        return await update.message.reply_text("Masalan: /korish 5 03.12")
    rep = db(ctx).report(emp.id, d)
    if not rep:
        return await update.message.reply_text(f"{emp.full_name}: {d:%d.%m.%Y} — hisobot yo'q.")
    await update.message.reply_html(f"🕘 {rep.submitted_at:%H:%M} da topshirilgan\n\n" + texts.group_post(emp, d, rep.answers, rep.percent, rep.late, led(ctx)))


@admin_only
async def emp_month(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    emp = _emp_arg(ctx, ctx.args)
    if not emp:
        return await update.message.reply_text("Masalan: /natija 5")
    em = month_em(ctx, emp)
    if not em:
        return await update.message.reply_text("Bu oy hisob yo'q.")
    L = led(ctx)
    lines = [f"<b>{escape(emp.full_name)}</b> · {texts.role_title(emp)}", texts.month_line(em, L),
             escape(texts.explain(em, L)), ""]
    for d, s in sorted(em.days.items()):
        rep = em.reports.get(d)
        lines.append(f"{d:%d.%m} {texts.STATUS_LABEL[s]}" + (f" {rep.percent}% {rep.submitted_at:%H:%M}" if rep else ""))
    await update.message.reply_html("\n".join(lines))


async def send_month(ctx, year: int, month: int, final: bool, chat_ids) -> None:
    n = now(ctx)
    buf, rows = month_workbook(db(ctx), led(ctx), year, month, n)
    text = texts.month_admin(year, month, rows, led(ctx), final)
    for cid in chat_ids:
        for chunk in _chunks(text):
            await send(ctx, cid, chunk)
        try:
            buf.seek(0)
            await ctx.bot.send_document(cid, buf, filename=f"Alcana_hisobot_{year}-{month:02d}.xlsx")
        except TelegramError as e:
            log.warning("document failed: %s", e)


def _chunks(text: str, size: int = 3800):
    out, cur = [], ""
    for line in text.split("\n"):
        if len(cur) + len(line) + 1 > size:
            out.append(cur)
            cur = ""
        cur += line + "\n"
    if cur.strip():
        out.append(cur)
    return out


@admin_only
async def month_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    n = now(ctx)
    year, month = n.year, n.month
    if ctx.args:
        try:
            m, y = ctx.args[0].split(".")
            year, month = int(y), int(m)
        except ValueError:
            return await update.message.reply_text("Masalan: /oy 11.2026")
    final = (year, month) < (n.year, n.month)
    await send_month(ctx, year, month, final, [update.effective_chat.id])


@admin_only
async def holiday(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    cmd = update.message.text.split()[0].lstrip("/").split("@")[0]
    d = parse_day(ctx.args[0], now(ctx).date()) if ctx.args else None
    if not d:
        return await update.message.reply_text(f"Masalan: /{cmd} 01.01")
    if cmd == "kunbekor":
        db(ctx).drop_override(d)
        return await update.message.reply_text(f"✅ {fmt_day(d)} — oddiy kun.")
    kind = "dam" if cmd == "dam" else "ish"
    db(ctx).set_override(d, kind, " ".join(ctx.args[1:]) or None)
    word = "dam olish kuni — hech kimdan hisobot talab qilinmaydi" if kind == "dam" else "ish kuni — hisobot talab qilinadi"
    await update.message.reply_text(f"✅ {fmt_day(d)}: {word}.")


@admin_only
async def excuse(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    cmd = update.message.text.split()[0].lstrip("/").split("@")[0]
    emp = _emp_arg(ctx, ctx.args)
    today = now(ctx).date()
    if not emp or len(ctx.args) < 2:
        return await update.message.reply_text(f"Masalan: /{cmd} 5 03.12" + (" kasal" if cmd == "sababli" else ""))
    a, _, b = ctx.args[1].partition("-")
    d1 = parse_day(a, today)
    d2 = parse_day(b, today) if b else d1
    if not d1 or not d2 or d2 < d1:
        return await update.message.reply_text("Sana noto'g'ri. Masalan: 03.12 yoki 10.12-20.12")
    note = " ".join(ctx.args[2:]) or None
    d = d1
    while d <= d2:
        if cmd == "sababli":
            db(ctx).set_excuse(emp.id, d, note)
        else:
            db(ctx).drop_excuse(emp.id, d)
        d += timedelta(days=1)
    span = f"{d1:%d.%m}" + (f"–{d2:%d.%m}" if d2 != d1 else "")
    word = "sababli" if cmd == "sababli" else "sababli belgisi olib tashlandi"
    await update.message.reply_text(f"✅ {emp.full_name}: {span} — {word}.")


@admin_only
async def summary_now(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ok = await post_summary(ctx, now(ctx).date(), force=True)
    await update.message.reply_text("✅ Guruhdagi kunlik xabar yangilandi." if ok else "Yangilanmadi: guruh ulanmagan yoki bugun ish kuni emas.")


@admin_only
async def remind_now(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    n = await send_reminders(ctx, force=True)
    await update.message.reply_text(f"✅ Eslatma yuborildi: {n} kishiga.")


# ---------------------------------------------------------------- 1C
def onec_conf(ctx) -> onec.OneC | None:
    c = cfg(ctx)
    return onec.OneC(c.onec_url, c.onec_user, c.onec_password, drafts=c.onec_drafts) if c.onec_url else None


async def onec_sync(ctx, notify_errors: bool = True) -> str:
    conf = onec_conf(ctx)
    if not conf:
        return "1C ulanmagan (.env da ONEC_URL yo'q)."
    n = now(ctx)
    try:
        sent, missing = await onec.sync(conf, db(ctx), led(ctx), n)
    except Exception as e:  # noqa: BLE001 — har qanday xato adminga
        err = onec.describe_error(e)
        log.warning("1C sync failed: %s", err)
        db(ctx).set_setting("onec_last_error", f"{texts.now_str(n)} — {err}")
        if notify_errors and db(ctx).mark_sent(f"1cerr:{n.date()}", n):
            await to_admins(ctx, f"⚠️ 1C ga yuborilmadi: {escape(err)}\nBot har soatda qayta urinadi. Tekshirish: /1c")
        return f"❌ Xato: {escape(err)}"
    db(ctx).set_setting("onec_last_ok", texts.now_str(n))
    db(ctx).set_setting("onec_last_error", "")  # eski xato endi chalg'itmasin
    msg = f"✅ 1C ga yuborildi: {sent} ta yozuv." if sent else "✅ 1C bilan mos, yangi yozuv yo'q."
    if conf.drafts:
        try:
            notes = await onec.sync_drafts(conf, db(ctx), led(ctx), n)
        except Exception as e:  # noqa: BLE001
            err = onec.describe_error(e)
            log.warning("1C draft failed: %s", err)
            db(ctx).set_setting("onec_last_error", f"{texts.now_str(n)} — qoralama: {err}")
            if notify_errors and db(ctx).mark_sent(f"1cdrafterr:{n.date()}", n):
                await to_admins(ctx, f"⚠️ 1C qoralama yangilanmadi: {escape(err)}\nBot har soatda qayta urinadi. Tekshirish: /1c")
            notes = [f"❌ Qoralama: {escape(err)}"]
        for note in notes:
            msg += "\n" + escape(note)
            if notify_errors and note.startswith("🔒") and db(ctx).mark_sent(f"1clock:{note[:12]}", n):
                await to_admins(ctx, escape(note))
    if missing:
        msg += "\n⚠️ Tabel raqami yo'q, 1C ga ketmadi: " + ", ".join(escape(m) for m in missing) + "\nQo'shish: /tabel 5 36 (1C dagi ХОДИМЛАР kodi)"
    return msg


@admin_only
async def onec_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    result = await onec_sync(ctx, notify_errors=False)
    d = db(ctx)
    info = [f"<b>1C</b>: {escape(cfg(ctx).onec_url) or '—'}",
            f"Oxirgi muvaffaqiyat: {d.get_setting('onec_last_ok') or '—'}"]
    if d.get_setting("onec_last_error"):  # bo'sh satr — xato yo'q
        info.append(f"Oxirgi xato: {escape(d.get_setting('onec_last_error'))}")
    await update.message.reply_html("\n".join(info) + "\n\n" + result)


@admin_only
async def set_tabel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    emp = _emp_arg(ctx, ctx.args)
    if not emp or len(ctx.args) < 2:
        return await update.message.reply_text("Masalan: /tabel 5 36  (1C dagi ХОДИМЛАР kodi)")
    db(ctx).update_employee(emp.id, tabel=ctx.args[1])
    await update.message.reply_text(f"✅ {emp.full_name} — tabel {ctx.args[1]}. 1C ga keyingi yuborishda ketadi.")


async def job_onec(ctx):
    if onec_conf(ctx):
        await onec_sync(ctx)


# ---------------------------------------------------------------- jadval bo'yicha vazifalar
def _today_rows(ctx, d: date):
    return led(ctx).day(d, now(ctx), db(ctx).employees(active_only=False))


async def send_reminders(ctx, force=False) -> int:
    n = now(ctx)
    L = led(ctx)
    key = f"rem:{n.date()}:{n:%H:%M}"
    if not force and not db(ctx).mark_sent(key, n):
        return 0
    if L.is_closed(n.date(), n):
        return 0
    left = int((L.deadline_at(n.date(), cfg(ctx).tz) - n).total_seconds() // 60)
    if left <= 0:
        left = -1  # muddat o'tdi, ogohlantirish oralig'i
    sent = 0
    for em in _today_rows(ctx, n.date()):
        if em.days.get(n.date()) == KUTILMOQDA and em.emp.active:
            mem = month_em(ctx, em.emp)
            if await send(ctx, em.emp.tg_id, texts.reminder(em.emp, L, left, texts.month_line(mem, L)), reply_markup=EMP_KB):
                sent += 1
    return sent


async def close_day(ctx) -> None:
    n = now(ctx)
    d = n.date()
    L = led(ctx)
    if not L.is_closed(d, n) or not db(ctx).mark_sent(f"close:{d}", n):
        return
    for em in _today_rows(ctx, d):
        st = em.days.get(d)
        if not em.emp.active or st in (None, SABABLI):
            continue
        mem = month_em(ctx, em.emp)
        mline = texts.month_line(mem, L)
        if st in (BONUS, KECH):
            await send(ctx, em.emp.tg_id, texts.congrats(em.emp, L, L.streak(em.emp, n), mline, late=st == KECH))
        elif st == JARIMA:
            await send(ctx, em.emp.tg_id, texts.fined(em.emp, L, mline))


async def refresh_day(ctx, d: date) -> bool:
    """Kunlik yagona xabarni qayta chizadi: hisobotlar ketma-ket, eng ostida xulosa.
    Telegram xabari 4096 belgidan oshsa, davomi keyingi xabarga o'tadi (xulosa doim oxirida)."""
    gid = group_id(ctx)
    if not gid:
        return False
    lock = ctx.bot_data.setdefault("day_lock", asyncio.Lock())
    async with lock:
        n = now(ctx)
        rows = _today_rows(ctx, d)
        if not any(em.days.get(d) for em in rows):
            return False
        chunks = texts.pack(texts.day_blocks(d, rows, led(ctx), final=led(ctx).is_closed(d, n)))
        key = f"daymsg:{d}:{gid}"
        ids = json.loads(db(ctx).get_setting(key) or "[]")
        new_ids = []
        for i, chunk in enumerate(chunks):
            if i < len(ids):
                try:
                    await ctx.bot.edit_message_text(chunk, gid, ids[i], parse_mode=ParseMode.HTML,
                                                    disable_web_page_preview=True)
                    new_ids.append(ids[i])
                    continue
                except BadRequest as e:
                    if "not modified" in str(e).lower():
                        new_ids.append(ids[i])
                        continue
                    log.warning("edit day msg failed: %s", e)
                except TelegramError as e:
                    log.warning("edit day msg failed: %s", e)
            mid = await send(ctx, gid, chunk)
            if mid is None:
                db(ctx).set_setting(key, json.dumps(new_ids))
                return False
            new_ids.append(mid)
        for extra in ids[len(chunks):]:
            try:
                await ctx.bot.delete_message(gid, extra)
            except TelegramError:
                pass
        db(ctx).set_setting(key, json.dumps(new_ids))
        return True


async def post_summary(ctx, d: date, force=False) -> bool:
    """22:10: kunlik xabardagi xulosani yakuniy holatga keltiradi va topshirmaganlarni alohida otmetka qiladi."""
    if not group_id(ctx):
        return False
    if not force and not db(ctx).mark_sent(f"sum:{d}", now(ctx)):
        return False
    ok = await refresh_day(ctx, d)
    if ok and led(ctx).is_closed(d, now(ctx)) and db(ctx).mark_sent(f"tag:{d}", now(ctx)):
        tag = texts.missed_tag(d, _today_rows(ctx, d), led(ctx))
        if tag:
            await send(ctx, group_id(ctx), tag)
    return ok


async def month_end(ctx) -> None:
    n = now(ctx)
    if (n.date() + timedelta(days=1)).day != 1:
        return
    if not db(ctx).mark_sent(f"month:{n:%Y-%m}", n):
        return
    await send_month(ctx, n.year, n.month, True, cfg(ctx).admin_ids)
    gid = group_id(ctx)
    if gid:
        await send(ctx, gid, texts.month_group(n.year, n.month, led(ctx).month(n.year, n.month, n), led(ctx)))


async def job_reminders(ctx):
    await send_reminders(ctx)


async def job_close(ctx):
    await close_day(ctx)


async def job_summary(ctx):
    await post_summary(ctx, now(ctx).date())


async def job_month(ctx):
    await month_end(ctx)


BACKUP_KEEP = 30


async def job_backup(ctx):
    """Har kuni data/zaxira ga nusxa (30 kunlik). Yakshanba — nusxa adminga Telegram'da ham."""
    c = cfg(ctx)
    if c.db_path == ":memory:":
        return
    n = now(ctx)
    folder = os.path.join(os.path.dirname(c.db_path) or ".", "zaxira")
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, f"alcana-{n:%Y-%m-%d}.db")
    try:
        db(ctx).backup(target)
    except Exception as e:  # noqa: BLE001
        log.warning("backup failed: %s", e)
        await to_admins(ctx, f"⚠️ Zaxira nusxa olinmadi: {escape(str(e))}")
        return
    old = sorted(f for f in os.listdir(folder) if f.startswith("alcana-") and f.endswith(".db"))
    for f in old[:-BACKUP_KEEP]:
        try:
            os.remove(os.path.join(folder, f))
        except OSError:
            pass
    if n.weekday() == 6:
        for a in c.admin_ids:
            try:
                with open(target, "rb") as fh:
                    await ctx.bot.send_document(a, fh, filename=os.path.basename(target),
                                                caption="🗄 Haftalik zaxira nusxa. Saqlab qo'ying — noutbuk buzilsa shundan tiklanadi.")
            except TelegramError as e:
                log.warning("backup send failed: %s", e)


async def job_catchup(ctx):
    """Bot o'chib-yonsa, o'tkazib yuborilgan 22:00 / 23:00 / oy yakunini bajaradi."""
    n = now(ctx)
    c = cfg(ctx)
    if n.time() >= c.cutoff:
        await close_day(ctx)
    if n.time() >= c.summary_time:
        await post_summary(ctx, n.date())
    if n.time() >= time(23, 30):
        await month_end(ctx)


# ---------------------------------------------------------------- yig'ish
async def post_init(app: Application) -> None:
    await app.bot.set_my_commands([BotCommand("hisobot", "Hisobot topshirish"), BotCommand("natijam", "Mening natijam"),
                                   BotCommand("start", "Boshlash / yordam")], scope=BotCommandScopeAllPrivateChats())
    admin_cmds = [BotCommand("men", "O'zimni xodim sifatida qo'shish"), BotCommand("elon", "Guruhga e'lon: otmetka + tugma"), BotCommand("bugun", "Bugun kim topshirdi"), BotCommand("oy", "Oylik Excel + hisobot"),
                  BotCommand("xodimlar", "Xodimlar ro'yxati"), BotCommand("natija", "Xodim natijasi: /natija 5"),
                  BotCommand("korish", "Hisobotni ko'rish: /korish 5 03.12"), BotCommand("kun", "Boshqa kun: /kun 03.12"),
                  BotCommand("sababli", "Sababli: /sababli 5 03.12 kasal"), BotCommand("dam", "Dam olish kuni: /dam 01.01"),
                  BotCommand("hisobot", "Hisobot topshirish"), BotCommand("start", "Yordam")]
    for a in app.bot_data["cfg"].admin_ids:
        try:
            await app.bot.set_my_commands(admin_cmds, scope=BotCommandScopeChat(a))
        except TelegramError:
            pass


def build(c: config.Config) -> Application:
    os.makedirs(os.path.dirname(c.db_path) or ".", exist_ok=True)
    store = DB(c.db_path)
    app = (ApplicationBuilder().token(c.token).defaults(Defaults(parse_mode=ParseMode.HTML, tzinfo=c.tz))
           .post_init(post_init).build())
    app.bot_data.update(cfg=c, db=store, led=Ledger(store, c.work_weekdays, c.deadline, c.min_percent, c.bonus, c.fine, c.cutoff))

    private = filters.ChatType.PRIVATE
    report_conv = ConversationHandler(
        entry_points=[CommandHandler("hisobot", report_start, filters=private),
                      MessageHandler(private & filters.Text([BTN_REPORT]), report_start)],
        states={
            ANSWER: [MessageHandler(private & filters.TEXT & ~filters.COMMAND & ~filters.Text([BTN_REPORT, BTN_ME]), answer),
                     CallbackQueryHandler(report_cb, pattern=r"^r:")],
            CONFIRM: [CallbackQueryHandler(report_cb, pattern=r"^r:"),
                      MessageHandler(private & filters.TEXT & ~filters.COMMAND & ~filters.Text([BTN_REPORT, BTN_ME]), press_button)],
        },
        fallbacks=[CommandHandler("bekor", conv_cancel), CommandHandler("hisobot", report_start, filters=private),
                   MessageHandler(private & filters.Text([BTN_REPORT]), report_start)],
        allow_reentry=True,
    )
    reg_conv = ConversationHandler(
        entry_points=[CommandHandler("start", start), CommandHandler("men", self_reg, filters=filters.ChatType.PRIVATE),
                      CallbackQueryHandler(self_reg, pattern=r"^selfreg$")],
        states={REG_NAME: [MessageHandler(private & filters.TEXT & ~filters.COMMAND, reg_name)]},
        fallbacks=[CommandHandler("start", start)],
        allow_reentry=True,
    )
    app.add_handler(report_conv)
    app.add_handler(reg_conv)
    app.add_handler(CallbackQueryHandler(reg_decide, pattern=r"^reg:"))
    app.add_handler(CallbackQueryHandler(role_cb, pattern=r"^role:"))
    app.add_handler(CommandHandler("natijam", my_result, filters=private))
    app.add_handler(MessageHandler(private & filters.Text([BTN_ME]), my_result))
    app.add_handler(CommandHandler("guruh", set_group))
    app.add_handler(CommandHandler("elon", announce))
    app.add_handler(ChatMemberHandler(track_member, ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(MessageHandler(filters.ChatType.GROUPS, track_message), group=1)
    for name, fn in [("xodimlar", list_emps), ("lavozim", set_role), ("bolim", set_dept), ("ochir", deactivate),
                     ("bugun", today_cmd), ("kun", day_cmd), ("korish", view_report), ("natija", emp_month),
                     ("oy", month_cmd), ("dam", holiday), ("ishkuni", holiday), ("kunbekor", holiday),
                     ("sababli", excuse), ("sababsiz", excuse), ("xulosa", summary_now), ("eslat", remind_now),
                     ("tabel", set_tabel), ("1c", onec_cmd), ("boshlash", set_start), ("haftalik", weekly_off)]:
        app.add_handler(CommandHandler(name, fn, filters=private))
    app.add_handler(CommandHandler("yordam", start, filters=private))

    jq = app.job_queue
    for t in c.reminder_times:
        jq.run_daily(job_reminders, time(t.hour, t.minute, tzinfo=c.tz), name=f"eslatma {t:%H:%M}")
    jq.run_daily(job_close, time(c.cutoff.hour, c.cutoff.minute, 5, tzinfo=c.tz), name="qabul yopildi")
    jq.run_daily(job_summary, time(c.summary_time.hour, c.summary_time.minute, 30, tzinfo=c.tz), name="xulosa")
    jq.run_daily(job_month, time(23, 30, tzinfo=c.tz), name="oy yakuni")
    if c.onec_url:
        jq.run_daily(job_onec, time(c.cutoff.hour, c.cutoff.minute + 1 if c.cutoff.minute < 59 else 59, tzinfo=c.tz), name="1C")
        jq.run_repeating(job_onec, interval=3600, first=60, name="1C qayta")
    jq.run_daily(job_backup, time(23, 50, tzinfo=c.tz), name="zaxira")
    jq.run_once(job_catchup, 5, name="catchup")
    return app


def main() -> None:
    logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    c = config.load()
    build(c).run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
