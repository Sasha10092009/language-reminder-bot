import telebot
import os
import sqlite3
import schedule
import time
import threading
from datetime import datetime
import pytz

# Токен вашего бота
TOKEN = os.environ.get('BOT_TOKEN')
bot = telebot.TeleBot(TOKEN)

# Создание базы данных
conn = sqlite3.connect('reminders.db', check_same_thread=False)
cursor = conn.cursor()
cursor.execute('''
CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    language TEXT,
    days TEXT,
    time TEXT,
    timezone TEXT
)
''')
conn.commit()

# Мотивирующие фразы на разных языках
motivation_phrases = {
    'english': [
        "🌟 You're doing great! Keep learning!",
        "📚 Every word brings you closer to fluency!",
        "💪 Consistency is key - you've got this!",
        "🎯 Today's practice = tomorrow's progress!",
        "⭐ Small steps every day lead to big results!"
    ],
    'spanish': [
        "🌟 ¡Lo estás haciendo genial! ¡Sigue aprendiendo!",
        "📚 ¡Cada palabra te acerca a la fluidez!",
        "💪 ¡La constancia es la clave - tú puedes!",
        "🎯 ¡La práctica de hoy = el progreso de mañana!",
        "⭐ ¡Pequeños pasos cada día llevan a grandes resultados!"
    ]
}

# Команда /start
@bot.message_handler(commands=['start'])
def start(message):
    welcome_text = """
    👋 Привет! Я бот-помощник для изучения языков!
    
    Я помогу тебе не забывать заниматься и поддержу на пути к цели.
    
    Доступные команды:
    /set_reminder - Установить напоминание
    /my_reminders - Мои напоминания
    /delete_reminder - Удалить напоминание
    /help - Помощь
    """
    bot.reply_to(message, welcome_text)

# Команда помощи
@bot.message_handler(commands=['help'])
def help(message):
    help_text = """
    📚 Как пользоваться ботом:
    
    1. Установи напоминание (/set_reminder)
    2. Выбери язык, который учишь
    3. Укажи дни недели через запятую (Пн, Вт, Ср, Чт, Пт, Сб, Вс)
    4. Укажи время в формате ЧЧ:ММ
    
    Пример: Пн, Ср, Пт 19:00
    
    Бот будет напоминать тебе о занятиях и присылать мотивирующие сообщения!
    """
    bot.reply_to(message, help_text)

# Установка напоминания
@bot.message_handler(commands=['set_reminder'])
def set_reminder(message):
    msg = bot.reply_to(message, "Какой язык вы учите? (english, spanish и т.д.)")
    bot.register_next_step_handler(msg, process_language)

def process_language(message):
    user_id = message.chat.id
    language = message.text.lower()
    
    msg = bot.reply_to(message, 
                       "Введите дни недели через запятую (Пн, Вт, Ср, Чт, Пт, Сб, Вс):\n"
                       "Пример: Пн, Ср, Пт")
    bot.register_next_step_handler(msg, process_days, user_id, language)

def process_days(message, user_id, language):
    days = message.text
    
    msg = bot.reply_to(message, 
                       "Введите время в формате ЧЧ:ММ (например, 19:00):")
    bot.register_next_step_handler(msg, process_time, user_id, language, days)

def process_time(message, user_id, language, days):
    time_str = message.text
    timezone = 'Europe/Moscow'  # Можно изменить на нужный часовой пояс
    
    # Сохранение в базу данных
    cursor.execute('''
    INSERT INTO reminders (user_id, language, days, time, timezone)
    VALUES (?, ?, ?, ?, ?)
    ''', (user_id, language, days, time_str, timezone))
    conn.commit()
    
    bot.reply_to(message, 
                 f"✅ Отлично! Напоминание установлено:\n"
                 f"Язык: {language}\n"
                 f"Дни: {days}\n"
                 f"Время: {time_str}\n\n"
                 f"Я буду напоминать тебе о занятиях и поддерживать! 💪")

# Просмотр напоминаний
@bot.message_handler(commands=['my_reminders'])
def my_reminders(message):
    user_id = message.chat.id
    cursor.execute('SELECT * FROM reminders WHERE user_id = ?', (user_id,))
    reminders = cursor.fetchall()
    
    if not reminders:
        bot.reply_to(message, "У вас пока нет установленных напоминаний.")
        return
    
    text = "📋 Ваши напоминания:\n\n"
    for r in reminders:
        text += f"ID: {r[0]} | Язык: {r[2]} | Дни: {r[3]} | Время: {r[4]}\n"
    
    bot.reply_to(message, text)

# Удаление напоминания
@bot.message_handler(commands=['delete_reminder'])
def delete_reminder(message):
    user_id = message.chat.id
    cursor.execute('SELECT * FROM reminders WHERE user_id = ?', (user_id,))
    reminders = cursor.fetchall()
    
    if not reminders:
        bot.reply_to(message, "У вас нет напоминаний для удаления.")
        return
    
    text = "Введите ID напоминания для удаления:\n\n"
    for r in reminders:
        text += f"ID: {r[0]} | Язык: {r[2]} | Дни: {r[3]} | Время: {r[4]}\n"
    
    msg = bot.reply_to(message, text)
    bot.register_next_step_handler(msg, process_delete)

def process_delete(message):
    try:
        reminder_id = int(message.text)
        cursor.execute('DELETE FROM reminders WHERE id = ?', (reminder_id,))
        conn.commit()
        bot.reply_to(message, "✅ Напоминание удалено!")
    except:
        bot.reply_to(message, "❌ Ошибка. Пожалуйста, введите корректный ID.")

# Функция проверки и отправки напоминаний
def check_reminders():
    while True:
        now = datetime.now(pytz.timezone('Europe/Moscow'))
        current_time = now.strftime("%H:%M")
        current_day = now.strftime("%a")  # Сокращенное название дня недели
        
        # Конвертация дней недели
        day_map = {
            'Mon': 'Пн', 'Tue': 'Вт', 'Wed': 'Ср',
            'Thu': 'Чт', 'Fri': 'Пт', 'Sat': 'Сб', 'Sun': 'Вс'
        }
        current_day_ru = day_map.get(current_day, '')
        
        cursor.execute('SELECT * FROM reminders')
        reminders = cursor.fetchall()
        
        for reminder in reminders:
            reminder_id, user_id, language, days, reminder_time, timezone = reminder
            
            if reminder_time == current_time and current_day_ru in days:
                import random
                phrases = motivation_phrases.get(language, motivation_phrases['english'])
                phrase = random.choice(phrases)
                
                bot.send_message(
                    user_id, 
                    f"⏰ Время заниматься {language}!\n\n{phrase}\n\n"
                    f"Открой учебник, включи видео или просто повтори слова - главное начать! 🚀"
                )
        
        time.sleep(60)  # Проверка каждую минуту

# Запуск бота
if __name__ == '__main__':
    # Запуск потока для проверки напоминаний
    reminder_thread = threading.Thread(target=check_reminders)
    reminder_thread.daemon = True
    reminder_thread.start()
    
    # Запуск бота
    print("Бот запущен...")
    bot.infinity_polling()