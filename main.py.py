import asyncio
import sqlite3
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# ---------------------
#   TOKEN & ADMINS
# ---------------------
TOKEN = "8290227380:AAE8NKOAnmw2VXD4ANPwA6iLxJq3_kuiqUw"
ADMINS = [202290693, 76056915]

bot = Bot(token=TOKEN)
dp = Dispatcher()

# اتصال دیتابیس
conn = sqlite3.connect("database.db")
cursor = conn.cursor()

# ایجاد جداول
cursor.execute("""
CREATE TABLE IF NOT EXISTS labs (
    lab_id INTEGER PRIMARY KEY AUTOINCREMENT,
    manager_user_id INTEGER,
    lab_name TEXT,
    credit INTEGER DEFAULT 0,
    created_at TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS jobseekers (
    seeker_id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER,
    full_name TEXT,
    credit INTEGER DEFAULT 0,
    created_at TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS ads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    lab_id INTEGER,
    text TEXT,
    created_at TEXT,
    approved INTEGER DEFAULT 0
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS job_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    seeker_id INTEGER,
    text TEXT,
    created_at TEXT,
    approved INTEGER DEFAULT 0
)
""")

conn.commit()


# ------------------  STATES ------------------------
class LabStates(StatesGroup):
    waiting_lab_name = State()

class JobStates(StatesGroup):
    waiting_jobseeker_name = State()

class AdminStates(StatesGroup):
    choose_type = State()
    waiting_id = State()
    waiting_amount = State()



# ------------------  START  ------------------------
@dp.message(Command("start"))
async def start(message: Message):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👤 کارفرما", callback_data="employer")],
        [InlineKeyboardButton(text="🧑‍🔧 کارجو", callback_data="jobseeker")],
        [InlineKeyboardButton(text="📂 همه حساب‌ها", callback_data="all_accounts")],
    ])
    await message.answer("سلام، لطفاً انتخاب کنید:", reply_markup=keyboard)



# ------------------ دکمه کارفرما -----------------------
@dp.callback_query(F.data == "employer")
async def employer_start(callback: CallbackQuery, state: FSMContext):
    cursor.execute("SELECT lab_id FROM labs WHERE manager_user_id = ?", (callback.from_user.id,))
    row = cursor.fetchone()

    if row:
        await callback.message.answer("منوی کارفرما:\n• ارسال آگهی\n• مشاهده شارژ\n(فقط متن ارسال کنید)")
    else:
        await state.set_state(LabStates.waiting_lab_name)
        await callback.message.answer("نام آزمایشگاه را وارد کنید:")


@dp.message(StateFilter(LabStates.waiting_lab_name))
async def save_lab_name(message: Message, state: FSMContext):
    lab_name = message.text

    cursor.execute("""
        INSERT INTO labs (manager_user_id, lab_name, credit, created_at)
        VALUES (?, ?, 0, datetime('now'))
    """, (message.from_user.id, lab_name))
    conn.commit()

    lab_id = cursor.lastrowid  # ID جدید ثبت‌شده

    await state.clear()
    await message.answer(
        f"آزمایشگاه '{lab_name}' ثبت شد.\n"
        f"شناسه آزمایشگاه شما: {lab_id}"
    )



# ------------------- ارسال آگهی کارفرما --------------------
@dp.message(F.text.regexp(r'^[^/].*'))
async def handle_lab_ad(message: Message):
    cursor.execute("SELECT lab_id FROM labs WHERE manager_user_id = ?", (message.from_user.id,))
    lab = cursor.fetchone()

    if not lab:
        return

    cursor.execute("""
        INSERT INTO ads (user_id, lab_id, text, created_at)
        VALUES (?, ?, ?, datetime('now'))
    """, (message.from_user.id, lab[0], message.text))
    conn.commit()

    await message.answer("آگهی ثبت شد و منتظر تأیید مدیر است.")



# ------------------ دکمه کارجو -----------------------
@dp.callback_query(F.data == "jobseeker")
async def jobseeker_start(callback: CallbackQuery, state: FSMContext):
    cursor.execute("SELECT seeker_id FROM jobseekers WHERE telegram_id = ?", (callback.from_user.id,))
    row = cursor.fetchone()

    if row:
        await callback.message.answer("منوی کارجو:\n• ارسال درخواست\n• مشاهده شارژ\n(فقط متن ارسال کنید)")
    else:
        await state.set_state(JobStates.waiting_jobseeker_name)
        await callback.message.answer("نام کامل خود را وارد کنید:")


@dp.message(StateFilter(JobStates.waiting_jobseeker_name))
async def save_jobseeker(message: Message, state: FSMContext):
    full_name = message.text

    cursor.execute("""
        INSERT INTO jobseekers (telegram_id, full_name, credit, created_at)
        VALUES (?, ?, 0, datetime('now'))
    """, (message.from_user.id, full_name))
    conn.commit()

    await state.clear()
    await message.answer("ثبت‌نام کامل شد.")



# ------------------ ارسال درخواست کارجو -----------------------
@dp.message(F.text & ~F.text.regexp(r'^/'))
async def jobseeker_request(message: Message):
    cursor.execute("SELECT seeker_id FROM jobseekers WHERE telegram_id = ?", (message.from_user.id,))
    row = cursor.fetchone()

    if not row:
        return

    cursor.execute("""
        INSERT INTO job_requests (seeker_id, text, created_at)
        VALUES (?, ?, datetime('now'))
    """, (row[0], message.text))
    conn.commit()

    await message.answer("درخواست ثبت شد.")



# ------------------ نمایش همه حساب‌ها -----------------------
@dp.callback_query(F.data == "all_accounts")
async def all_accounts(callback: CallbackQuery):
    if callback.from_user.id not in ADMINS:
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 لیست آزمایشگاه‌ها", callback_data="show_labs")],
        [InlineKeyboardButton(text="📋 لیست کارجوها", callback_data="show_seekers")],
    ])
    await callback.message.answer("یک دسته را انتخاب کنید:", reply_markup=kb)



# ---- لیست آزمایشگاه‌ها ----
@dp.callback_query(F.data == "show_labs")
async def show_labs(callback: CallbackQuery):
    cursor.execute("SELECT lab_id, lab_name, manager_user_id, credit FROM labs")
    rows = cursor.fetchall()

    if not rows:
        await callback.message.answer("هیچ آزمایشگاهی ثبت نشده.")
        return

    text = "لیست آزمایشگاه‌ها:\n\n"
    for r in rows:
        text += f"ID: {r[0]}\nنام: {r[1]}\nکاربر: {r[2]}\nشارژ: {r[3]}\n---\n"

    await callback.message.answer(text)



# ---- لیست کارجوها ----
@dp.callback_query(F.data == "show_seekers")
async def show_seekers(callback: CallbackQuery):
    cursor.execute("SELECT seeker_id, full_name, telegram_id, credit FROM jobseekers")
    rows = cursor.fetchall()

    if not rows:
        await callback.message.answer("هیچ کارجویی ثبت نشده.")
        return

    text = "لیست کارجوها:\n\n"
    for r in rows:
        text += f"ID: {r[0]}\nنام: {r[1]}\nکاربر: {r[2]}\نشارژ: {r[3]}\n---\n"

    await callback.message.answer(text)



# ------------------ شارژ دستی مدیر -----------------------
@dp.message(F.text == "➕ افزودن شارژ")
async def admin_add_credit(message: Message, state: FSMContext):
    if message.from_user.id not in ADMINS:
        return
    await state.set_state(AdminStates.choose_type)
    await message.answer("نوع حساب را انتخاب کنید:\n1) آزمایشگاه\n2) کارجو")


@dp.message(StateFilter(AdminStates.choose_type))
async def choose_type(message: Message, state: FSMContext):
    t = message.text.strip()

    if t == "1":
        await state.update_data(type="lab")
        await state.set_state(AdminStates.waiting_id)
        await message.answer("ID آزمایشگاه را وارد کنید:")
    elif t == "2":
        await state.update_data(type="jobseeker")
        await state.set_state(AdminStates.waiting_id)
        await message.answer("ID کارجو را وارد کنید:")
    else:
        await message.answer("فقط 1 یا 2")


@dp.message(StateFilter(AdminStates.waiting_id))
async def get_target_id(message: Message, state: FSMContext):
    await state.update_data(target_id=message.text.strip())
    await state.set_state(AdminStates.waiting_amount)
    await message.answer("مقدار شارژ را وارد کنید:")


@dp.message(StateFilter(AdminStates.waiting_amount))
async def add_credit(message: Message, state: FSMContext):
    amount = int(message.text.strip())
    data = await state.get_data()

    if data["type"] == "lab":
        cursor.execute("UPDATE labs SET credit = credit + ? WHERE lab_id = ?", (amount, data["target_id"]))
    else:
        cursor.execute("UPDATE jobseekers SET credit = credit + ? WHERE seeker_id = ?", (amount, data["target_id"]))

    conn.commit()
    await state.clear()
    await message.answer("شارژ اضافه شد.")



# ------------------ RUN -----------------------
async def main():
    print("Bot is running...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
