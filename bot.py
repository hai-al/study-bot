import sqlite3
import random
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Updater, CommandHandler, CallbackQueryHandler, CallbackContext

import os
TOKEN = os.getenv("BOT_TOKEN")


# -----------------------------
# Вопросы с вариантами
# -----------------------------
questions = {
    "Английский": [
        {"question": "Translate: 'cat'", "options": ["кошка", "кот", "собака"], "answer": "кот"},
        {"question": "Translate: 'dog'", "options": ["кот", "собака", "мышь"], "answer": "собака"},
    ],
    "Математика": [
        {"question": "5 + 7 = ?", "options": ["10", "12", "13"], "answer": "12"},
        {"question": "9 - 4 = ?", "options": ["4", "5", "6"], "answer": "5"},
    ]
}

# -----------------------------
# База данных
# -----------------------------
conn = sqlite3.connect("trainer.db", check_same_thread=False)
cursor = conn.cursor()
cursor.execute("""
CREATE TABLE IF NOT EXISTS progress (
    user_id INTEGER,
    topic TEXT,
    correct INTEGER,
    incorrect INTEGER
)
""")
conn.commit()

# -----------------------------
# Меню (ОБЩАЯ ФУНКЦИЯ)
# -----------------------------
def show_menu(chat_id, context: CallbackContext):
    keyboard = [
        [InlineKeyboardButton(topic, callback_data=f"topic_{topic}")]
        for topic in questions.keys()
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    context.bot.send_message(
        chat_id=chat_id,
        text="Привет! Выбери тему для тренировки:",
        reply_markup=reply_markup
    )

# -----------------------------
# /start
# -----------------------------
def start(update: Update, context: CallbackContext):
    show_menu(update.effective_chat.id, context)

# -----------------------------
# Выбор темы
# -----------------------------
def choose_topic(update: Update, context: CallbackContext):
    query = update.callback_query
    topic = query.data.replace("topic_", "")
    context.user_data["topic"] = topic
    send_question(query, context)

# -----------------------------
# Отправка вопроса
# -----------------------------
def send_question(query, context: CallbackContext):
    topic = context.user_data["topic"]
    question = random.choice(questions[topic])
    context.user_data["current_question"] = question

    keyboard = [[InlineKeyboardButton(opt, callback_data=f"answer_{opt}")] for opt in question["options"]]
    keyboard.append([
        InlineKeyboardButton("Посмотреть прогресс", callback_data="show_progress"),
        InlineKeyboardButton("Назад в меню", callback_data="menu")
    ])

    reply_markup = InlineKeyboardMarkup(keyboard)

    query.edit_message_text(
        f"Тема: {topic}\n\n{question['question']}",
        reply_markup=reply_markup
    )

# -----------------------------
# Проверка ответа
# -----------------------------
def check_answer(update: Update, context: CallbackContext):
    query = update.callback_query
    user_answer = query.data.replace("answer_", "")
    question = context.user_data["current_question"]
    topic = context.user_data["topic"]
    user_id = query.from_user.id

    if user_answer == question["answer"]:
        text = f"✅ Правильно! Ответ: {question['answer']}"
        update_progress(user_id, topic, True)
    else:
        text = f"❌ Неправильно! Правильный ответ: {question['answer']}"
        update_progress(user_id, topic, False)

    keyboard = [
        [InlineKeyboardButton("Следующий вопрос", callback_data="next_question")],
        [
            InlineKeyboardButton("Посмотреть прогресс", callback_data="show_progress"),
            InlineKeyboardButton("Назад в меню", callback_data="menu")
        ]
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)
    query.edit_message_text(text, reply_markup=reply_markup)

# -----------------------------
# Следующий вопрос
# -----------------------------
def next_question(update: Update, context: CallbackContext):
    query = update.callback_query
    send_question(query, context)

# -----------------------------
# Показ прогресса
# -----------------------------
def show_progress(update: Update, context: CallbackContext):
    query = update.callback_query
    user_id = query.from_user.id

    cursor.execute(
        "SELECT topic, correct, incorrect FROM progress WHERE user_id=?",
        (user_id,)
    )
    rows = cursor.fetchall()

    if not rows:
        text = "У тебя пока нет прогресса."
    else:
        text = "📊 Твой прогресс:\n"
        for topic, correct, incorrect in rows:
            text += f"{topic}: ✅ {correct} | ❌ {incorrect}\n"

    keyboard = [[InlineKeyboardButton("Назад в меню", callback_data="menu")]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    query.edit_message_text(text, reply_markup=reply_markup)

# -----------------------------
# Обновление прогресса
# -----------------------------
def update_progress(user_id, topic, correct=True):
    cursor.execute(
        "SELECT correct, incorrect FROM progress WHERE user_id=? AND topic=?",
        (user_id, topic)
    )
    row = cursor.fetchone()

    if row:
        correct_count, incorrect_count = row
        if correct:
            correct_count += 1
        else:
            incorrect_count += 1
        cursor.execute(
            "UPDATE progress SET correct=?, incorrect=? WHERE user_id=? AND topic=?",
            (correct_count, incorrect_count, user_id, topic)
        )
    else:
        cursor.execute(
            "INSERT INTO progress (user_id, topic, correct, incorrect) VALUES (?, ?, ?, ?)",
            (user_id, topic, 1 if correct else 0, 0 if correct else 1)
        )

    conn.commit()

# -----------------------------
# Обработчик кнопок
# -----------------------------
def button_handler(update: Update, context: CallbackContext):
    query = update.callback_query
    data = query.data

    if data.startswith("topic_"):
        choose_topic(update, context)
    elif data.startswith("answer_"):
        check_answer(update, context)
    elif data == "next_question":
        next_question(update, context)
    elif data == "show_progress":
        show_progress(update, context)
    elif data == "menu":
        show_menu(query.message.chat.id, context)

    query.answer()

# -----------------------------
# Запуск бота
# -----------------------------
def main():
    updater = Updater(TOKEN)
    dp = updater.dispatcher

    dp.add_handler(CommandHandler("start", start))
    dp.add_handler(CallbackQueryHandler(button_handler))

    updater.start_polling()
    print("Интерактивный учебный бот запущен...")
    updater.idle()

if __name__ == "__main__":
    main()
