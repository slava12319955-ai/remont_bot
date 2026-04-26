import os
import asyncio
import csv
from datetime import datetime

from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

class RepairForm(StatesGroup):
    object_type = State()
    area = State()
    repair_type = State()
    materials = State()
    phone = State()
    photo = State()

OBJECT_TYPES = {
    "flat": "Квартира",
    "house": "Дом",
    "office": "Офис",
    "room": "Комната",
}

REPAIR_TYPES = {
    "cosmetic": ("Косметический ремонт", 8000),
    "capital": ("Капитальный ремонт", 15000),
    "turnkey": ("Ремонт под ключ", 25000),
    "bathroom": ("Санузел / ванная", 35000),
}

MATERIALS = {
    "no": ("Без материалов", 1),
    "yes": ("С материалами", 1.35),
}

def main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🧮 Рассчитать ремонт")],
            [KeyboardButton(text="📞 Вызвать замерщика")],
            [KeyboardButton(text="💰 Прайс"), KeyboardButton(text="ℹ️ О компании")],
        ],
        resize_keyboard=True,
    )

def object_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🏢 Квартира", callback_data="object:flat")],
            [InlineKeyboardButton(text="🏠 Дом", callback_data="object:house")],
            [InlineKeyboardButton(text="🏬 Офис", callback_data="object:office")],
            [InlineKeyboardButton(text="🚪 Комната", callback_data="object:room")],
        ]
    )

def repair_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Косметический", callback_data="repair:cosmetic")],
            [InlineKeyboardButton(text="Капитальный", callback_data="repair:capital")],
            [InlineKeyboardButton(text="Под ключ", callback_data="repair:turnkey")],
            [InlineKeyboardButton(text="Санузел / ванная", callback_data="repair:bathroom")],
        ]
    )

def materials_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Без материалов", callback_data="materials:no")],
            [InlineKeyboardButton(text="С материалами", callback_data="materials:yes")],
        ]
    )

def photo_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Пропустить фото", callback_data="photo:skip")]
        ]
    )

def save_lead(data):
    file_name = "leads.csv"

    try:
        with open(file_name, "x", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file, delimiter=";")
            writer.writerow([
                "Дата", "Имя", "Username", "Телефон", "Объект",
                "Площадь", "Тип ремонта", "Материалы", "Сумма"
            ])
    except FileExistsError:
        pass

    with open(file_name, "a", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow([
            datetime.now().strftime("%d.%m.%Y %H:%M"),
            data.get("name"),
            data.get("username"),
            data.get("phone"),
            data.get("object_type"),
            data.get("area"),
            data.get("repair_type"),
            data.get("materials"),
            data.get("total"),
        ])

@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Здравствуйте! Я помогу рассчитать стоимость ремонта и передам заявку мастеру.",
        reply_markup=main_menu()
    )

@dp.message(F.text == "🧮 Рассчитать ремонт")
async def start_calculation(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(RepairForm.object_type)
    await message.answer("Выберите тип объекта:", reply_markup=object_keyboard())

@dp.message(F.text == "📞 Вызвать замерщика")
async def call_master(message: Message, state: FSMContext):
    await state.clear()
    await state.update_data(
        object_type="Не указан",
        area="Не указана",
        repair_type="Не указан",
        materials="Не указаны",
        total="Не рассчитано"
    )
    await state.set_state(RepairForm.phone)
    await message.answer("Напишите ваш номер телефона:")

@dp.callback_query(RepairForm.object_type, F.data.startswith("object:"))
async def get_object_type(callback: CallbackQuery, state: FSMContext):
    object_key = callback.data.split(":")[1]
    await state.update_data(object_type=OBJECT_TYPES[object_key])
    await state.set_state(RepairForm.area)
    await callback.message.answer("Введите площадь помещения в м². Например: 50")
    await callback.answer()

@dp.message(RepairForm.area)
async def get_area(message: Message, state: FSMContext):
    text = message.text.replace(",", ".").strip()

    try:
        area = float(text)
    except ValueError:
        await message.answer("Введите число. Например: 50")
        return

    if area <= 0:
        await message.answer("Площадь должна быть больше 0.")
        return

    await state.update_data(area=area)
    await state.set_state(RepairForm.repair_type)
    await message.answer("Выберите тип ремонта:", reply_markup=repair_keyboard())

@dp.callback_query(RepairForm.repair_type, F.data.startswith("repair:"))
async def get_repair_type(callback: CallbackQuery, state: FSMContext):
    repair_key = callback.data.split(":")[1]
    repair_name, price = REPAIR_TYPES[repair_key]

    await state.update_data(
        repair_type=repair_name,
        price_per_m2=price
    )

    await state.set_state(RepairForm.materials)
    await callback.message.answer("Материалы включать в расчет?", reply_markup=materials_keyboard())
    await callback.answer()

@dp.callback_query(RepairForm.materials, F.data.startswith("materials:"))
async def get_materials(callback: CallbackQuery, state: FSMContext):
    materials_key = callback.data.split(":")[1]
    materials_name, coefficient = MATERIALS[materials_key]

    data = await state.get_data()

    area = float(data["area"])
    price_per_m2 = int(data["price_per_m2"])
    total = int(area * price_per_m2 * coefficient)

    await state.update_data(
        materials=materials_name,
        total=total
    )

    await state.set_state(RepairForm.phone)

    await callback.message.answer(
        f"Предварительный расчет:\n\n"
        f"Объект: {data['object_type']}\n"
        f"Площадь: {area:g} м²\n"
        f"Тип ремонта: {data['repair_type']}\n"
        f"Материалы: {materials_name}\n"
        f"Итого: {total:,} ₽\n\n"
        f"Для заявки напишите ваш номер телефона:"
    )
    await callback.answer()

@dp.message(RepairForm.phone)
async def get_phone(message: Message, state: FSMContext):
    await state.update_data(
        phone=message.text,
        name=message.from_user.full_name,
        username=message.from_user.username or "нет"
    )

    await state.set_state(RepairForm.photo)

    await message.answer(
        "Можете отправить фото объекта.\n\n"
        "Если фото нет — нажмите «Пропустить фото».",
        reply_markup=photo_keyboard()
    )

@dp.message(RepairForm.photo, F.photo)
async def get_photo(message: Message, state: FSMContext):
    data = await state.get_data()
    await send_lead_to_admin(message, data, photo_id=message.photo[-1].file_id)
    await state.clear()

@dp.callback_query(RepairForm.photo, F.data == "photo:skip")
async def skip_photo(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await send_lead_to_admin(callback.message, data, photo_id=None)
    await state.clear()
    await callback.answer()

async def send_lead_to_admin(message: Message, data: dict, photo_id=None):
    save_lead(data)

    total_value = data.get("total")
    if isinstance(total_value, int):
        total_text = f"{total_value:,} ₽"
    else:
        total_text = str(total_value)

    admin_text = (
        "🆕 Новая заявка на ремонт\n\n"
        f"👤 Клиент: {data.get('name')}\n"
        f"🔗 Username: @{data.get('username')}\n"
        f"📞 Телефон: {data.get('phone')}\n\n"
        f"🏠 Объект: {data.get('object_type')}\n"
        f"📐 Площадь: {data.get('area')} м²\n"
        f"🛠 Тип ремонта: {data.get('repair_type')}\n"
        f"📦 Материалы: {data.get('materials')}\n"
        f"💰 Сумма: {total_text}"
    )

    if photo_id:
        await bot.send_photo(ADMIN_ID, photo=photo_id, caption=admin_text)
    else:
        await bot.send_message(ADMIN_ID, admin_text)

    await message.answer(
        "Спасибо! Заявка отправлена мастеру.\n"
        "С вами свяжутся для уточнения деталей.",
        reply_markup=main_menu()
    )

@dp.message(F.text == "💰 Прайс")
async def price(message: Message):
    await message.answer(
        "Примерный прайс:\n\n"
        "Косметический ремонт — от 8 000 ₽/м²\n"
        "Капитальный ремонт — от 15 000 ₽/м²\n"
        "Ремонт под ключ — от 25 000 ₽/м²\n"
        "Санузел / ванная — от 35 000 ₽/м²\n\n"
        "Точная стоимость зависит от состояния объекта, материалов и объема работ."
    )

@dp.message(F.text == "ℹ️ О компании")
async def about(message: Message):
    await message.answer(
        "Мы выполняем ремонт квартир, домов и офисов.\n\n"
        "Что можно заказать:\n"
        "• косметический ремонт;\n"
        "• капитальный ремонт;\n"
        "• ремонт под ключ;\n"
        "• санузлы и плиточные работы;\n"
        "• электрика и сантехника;\n"
        "• выезд замерщика."
    )

@dp.message()
async def unknown(message: Message):
    await message.answer(
        "Выберите действие в меню или нажмите /start.",
        reply_markup=main_menu()
    )

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())