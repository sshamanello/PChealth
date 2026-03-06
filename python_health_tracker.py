import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import json
import os
from datetime import datetime, timedelta
import random
import urllib.parse
import urllib.request
from plyer import notification  # pip install plyer
import pystray
from PIL import Image, ImageDraw
from pystray import MenuItem as item
import sys

class HealthTracker:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("PC Health Tracker")
        self.root.geometry("960x680")
        self.root.configure(bg='#eef6ff')
        
        # Данные приложения
        self.settings = {
            'eye_break_interval': 20,  # минуты
            'stretch_break_interval': 60,  # минуты
            'long_break_interval': 120,  # минуты
            'notifications': True,
            'minimize_to_tray': True,
            'auto_start': True,
            'telegram_enabled': False,
            'telegram_bot_token': '',
            'telegram_chat_id': ''
        }
        
        self.stats = {
            'session_start': datetime.now(),
            'screen_time': 0,
            'active_minutes': 0,
            'eye_breaks_taken': 0,
            'stretch_breaks_taken': 0,
            'reminders_sent': 0,
            'water_count': 0,
            'current_streak': 3,
            'date': datetime.now().strftime('%Y-%m-%d')
        }
        
        self.last_breaks = {
            'eye': datetime.now(),
            'stretch': datetime.now(),
            'long': datetime.now()
        }
        self.last_notification_at = {'eye': datetime.min, 'stretch': datetime.min}
        self.snooze_until = datetime.min
        
        self.ai_tips = [
            "Попробуйте метод Помодоро: 25 минут работы, 5 минут перерыва.",
            "Держите бутылку воды на видном месте - это поможет не забывать пить.",
            "Каждый час делайте 10 приседаний или отжиманий от стола.",
            "Настройте освещение так, чтобы на экране не было бликов.",
            "Используйте темную тему в приложениях - это снижает нагрузку на глаза.",
            "Поставьте увлажнитель воздуха - сухой воздух усиливает синдром сухого глаза.",
            "Отрегулируйте высоту стула так, чтобы ноги стояли полной стопой на полу.",
            "Монитор должен быть на расстоянии вытянутой руки от ваших глаз.",
            "Делайте упражнения для глаз: медленные круговые движения глазными яблоками.",
            "Проветривайте комнату каждые 2 часа для поддержания свежего воздуха."
        ]
        
        self.current_tip = random.choice(self.ai_tips)
        self.activity_log_file = 'health_activity_log.jsonl'
        self.activity_events = []

        # Загружаем настройки
        self.load_settings()
        
        # Создаем интерфейс
        self.create_interface()
        
        # Запускаем фоновые процессы
        self.running = True
        self.start_background_threads()
        
        # Настройка системного трея
        self.setup_tray()
        
        # Обработка закрытия окна
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.log_event('session', 'Сессия запущена')

    def create_interface(self):
        # Главный фрейм
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Заголовок
        title_frame = ttk.Frame(main_frame)
        title_frame.grid(row=0, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 12))
        
        ttk.Label(title_frame, text="PC Health Tracker", 
                 font=('Arial', 20, 'bold')).grid(row=0, column=0, sticky=tk.W)
        ttk.Label(title_frame, text="Умный помощник для здоровой работы", 
                 font=('Arial', 10)).grid(row=1, column=0, sticky=tk.W)
        
        # Статистика времени
        self.time_label = ttk.Label(title_frame, text="Время за ПК: 0ч 0м", 
                                   font=('Arial', 12, 'bold'))
        self.time_label.grid(row=0, column=1, sticky=tk.E)
        
        # Health Score
        self.health_score_label = ttk.Label(title_frame, text="Health Score: 100", 
                                           font=('Arial', 12, 'bold'))
        self.health_score_label.grid(row=1, column=1, sticky=tk.E)
        
        # Today dashboard (быстрая полезная сводка)
        today_card = ttk.LabelFrame(main_frame, text="Сегодня", padding="10")
        today_card.grid(row=1, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 8))

        self.today_summary_label = ttk.Label(today_card, text="Инициализация…", font=('Arial', 10, 'bold'))
        self.today_summary_label.grid(row=0, column=0, sticky=tk.W)

        self.risk_label = ttk.Label(today_card, text="Риск утомления: низкий", font=('Arial', 10))
        self.risk_label.grid(row=0, column=1, sticky=tk.E, padx=10)

        # Notebook для вкладок
        notebook = ttk.Notebook(main_frame)
        notebook.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=10)
        
        # Вкладка "Таймеры"
        timers_frame = ttk.Frame(notebook, padding="10")
        notebook.add(timers_frame, text="Таймеры")
        self.create_timers_tab(timers_frame)
        
        # Вкладка "Статистика"
        stats_frame = ttk.Frame(notebook, padding="10")
        notebook.add(stats_frame, text="Статистика")
        self.create_stats_tab(stats_frame)
        
        # Вкладка "ИИ Советы"
        ai_frame = ttk.Frame(notebook, padding="10")
        notebook.add(ai_frame, text="ИИ Советы")
        self.create_ai_tab(ai_frame)
        
        # Вкладка "Эфир активности"
        activity_frame = ttk.Frame(notebook, padding="10")
        notebook.add(activity_frame, text="Эфир активности")
        self.create_activity_tab(activity_frame)

        # Вкладка "Настройки"
        settings_frame = ttk.Frame(notebook, padding="10")
        notebook.add(settings_frame, text="Настройки")
        self.create_settings_tab(settings_frame)
        
        # Панель быстрых действий
        actions_frame = ttk.LabelFrame(main_frame, text="Быстрые действия", padding="10")
        actions_frame.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)
        
        ttk.Button(actions_frame, text="👁️ Отдых для глаз", 
                  command=lambda: self.take_break('eye')).grid(row=0, column=0, padx=5)
        ttk.Button(actions_frame, text="🤸 Размяться", 
                  command=lambda: self.take_break('stretch')).grid(row=0, column=1, padx=5)
        ttk.Button(actions_frame, text="💧 Выпил воды", 
                  command=self.drink_water).grid(row=0, column=2, padx=5)
        ttk.Button(actions_frame, text="⏳ Отложить 10м", 
                  command=self.snooze_reminders_10m).grid(row=0, column=3, padx=5)
        ttk.Button(actions_frame, text="🧠 Новый совет", 
                  command=self.get_new_tip).grid(row=0, column=4, padx=5)
        
        # Конфигурируем веса для растягивания
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(2, weight=1)
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        self.refresh_activity_feed()

    def create_timers_tab(self, parent):
        # Фрейм для таймеров
        timers_container = ttk.Frame(parent)
        timers_container.pack(fill=tk.BOTH, expand=True)
        
        # Таймер для глаз
        eye_frame = ttk.LabelFrame(timers_container, text="👁️ Отдых для глаз", padding="10")
        eye_frame.grid(row=0, column=0, padx=10, pady=5, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.eye_timer_label = ttk.Label(eye_frame, text="20:00", font=('Arial', 24, 'bold'))
        self.eye_timer_label.pack()
        ttk.Label(eye_frame, text="до следующего перерыва").pack()
        
        self.eye_progress = ttk.Progressbar(eye_frame, length=200)
        self.eye_progress.pack(pady=5)
        
        ttk.Button(eye_frame, text="Сделал перерыв!", 
                  command=lambda: self.take_break('eye')).pack(pady=5)
        
        # Таймер для разминки
        stretch_frame = ttk.LabelFrame(timers_container, text="🤸 Разминка", padding="10")
        stretch_frame.grid(row=0, column=1, padx=10, pady=5, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.stretch_timer_label = ttk.Label(stretch_frame, text="60:00", font=('Arial', 24, 'bold'))
        self.stretch_timer_label.pack()
        ttk.Label(stretch_frame, text="до разминки").pack()
        
        self.stretch_progress = ttk.Progressbar(stretch_frame, length=200)
        self.stretch_progress.pack(pady=5)
        
        ttk.Button(stretch_frame, text="Размялся!", 
                  command=lambda: self.take_break('stretch')).pack(pady=5)
        
        # Таймер для длинного перерыва
        long_frame = ttk.LabelFrame(timers_container, text="☕ Большой перерыв", padding="10")
        long_frame.grid(row=0, column=2, padx=10, pady=5, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.long_timer_label = ttk.Label(long_frame, text="120:00", font=('Arial', 24, 'bold'))
        self.long_timer_label.pack()
        ttk.Label(long_frame, text="до большого перерыва").pack()
        
        self.long_progress = ttk.Progressbar(long_frame, length=200)
        self.long_progress.pack(pady=5)
        
        ttk.Button(long_frame, text="Отдохнул!", 
                  command=lambda: self.take_break('long')).pack(pady=5)
        
        # Конфигурируем веса
        for i in range(3):
            timers_container.columnconfigure(i, weight=1)

    def create_stats_tab(self, parent):
        stats_container = ttk.Frame(parent)
        stats_container.pack(fill=tk.BOTH, expand=True)
        
        # Статистика за сегодня
        today_frame = ttk.LabelFrame(stats_container, text="📊 Сегодняшняя статистика", padding="10")
        today_frame.pack(fill=tk.X, pady=5)
        
        self.eye_breaks_label = ttk.Label(today_frame, text="Перерывы для глаз: 0")
        self.eye_breaks_label.grid(row=0, column=0, sticky=tk.W, padx=10)
        
        self.stretch_breaks_label = ttk.Label(today_frame, text="Разминки: 0")
        self.stretch_breaks_label.grid(row=0, column=1, sticky=tk.W, padx=10)
        
        self.water_label = ttk.Label(today_frame, text="Стаканов воды: 0")
        self.water_label.grid(row=1, column=0, sticky=tk.W, padx=10)
        
        self.streak_label = ttk.Label(today_frame, text="Streak дней: 3")
        self.streak_label.grid(row=1, column=1, sticky=tk.W, padx=10)

        self.active_time_label = ttk.Label(today_frame, text="Активное время: 0ч 0м")
        self.active_time_label.grid(row=2, column=0, sticky=tk.W, padx=10)

        self.compliance_label = ttk.Label(today_frame, text="Соблюдение перерывов: 0%")
        self.compliance_label.grid(row=2, column=1, sticky=tk.W, padx=10)
        
        # График здоровья (упрощенный)
        health_frame = ttk.LabelFrame(stats_container, text="📈 Health Score за день", padding="10")
        health_frame.pack(fill=tk.X, pady=5)
        
        self.health_canvas = tk.Canvas(health_frame, height=100, bg='white')
        self.health_canvas.pack(fill=tk.X, padx=10, pady=5)

    def create_ai_tab(self, parent):
        ai_container = ttk.Frame(parent)
        ai_container.pack(fill=tk.BOTH, expand=True)
        
        # Текущий совет
        tip_frame = ttk.LabelFrame(ai_container, text="🧠 ИИ Совет", padding="10")
        tip_frame.pack(fill=tk.X, pady=5)
        
        self.tip_label = ttk.Label(tip_frame, text=self.current_tip, 
                                  wraplength=600, justify=tk.LEFT, font=('Arial', 11))
        self.tip_label.pack(pady=10)
        
        ttk.Button(tip_frame, text="Получить новый совет", 
                  command=self.get_new_tip).pack()
        
        # Персональные рекомендации
        personal_frame = ttk.LabelFrame(ai_container, text="🎯 Персональные рекомендации", padding="10")
        personal_frame.pack(fill=tk.X, pady=5)
        
        recommendations = [
            "• Учитывая ваш синдром сухого глаза, делайте перерывы чаще - каждые 15 минут",
            "• Попробуйте упражнение: закрывайте глаза на 20 секунд каждые 10 минут",
            "• Рассмотрите покупку увлажнителя воздуха для рабочего места",
            "• Увеличьте размер шрифта на 10-15% для снижения напряжения глаз"
        ]
        
        for rec in recommendations:
            ttk.Label(personal_frame, text=rec, wraplength=600, 
                     justify=tk.LEFT).pack(anchor=tk.W, pady=2)

    def create_activity_tab(self, parent):
        activity_container = ttk.Frame(parent)
        activity_container.pack(fill=tk.BOTH, expand=True)

        ttk.Label(activity_container, text="Последние события (эфир):", font=('Arial', 11, 'bold')).pack(anchor=tk.W)

        self.activity_listbox = tk.Listbox(activity_container, height=16)
        self.activity_listbox.pack(fill=tk.BOTH, expand=True, pady=8)

        controls = ttk.Frame(activity_container)
        controls.pack(fill=tk.X)
        ttk.Button(controls, text="Обновить", command=self.refresh_activity_feed).pack(side=tk.LEFT, padx=4)
        ttk.Button(controls, text="Очистить эфир", command=self.clear_activity_feed).pack(side=tk.LEFT, padx=4)

    def create_settings_tab(self, parent):
        settings_container = ttk.Frame(parent)
        settings_container.pack(fill=tk.BOTH, expand=True)
        
        # Интервалы
        intervals_frame = ttk.LabelFrame(settings_container, text="⏱️ Интервалы (минуты)", padding="10")
        intervals_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(intervals_frame, text="Перерыв для глаз:").grid(row=0, column=0, sticky=tk.W, padx=5)
        self.eye_interval_var = tk.IntVar(value=self.settings['eye_break_interval'])
        ttk.Entry(intervals_frame, textvariable=self.eye_interval_var, width=10).grid(row=0, column=1, padx=5)
        
        ttk.Label(intervals_frame, text="Разминка:").grid(row=1, column=0, sticky=tk.W, padx=5)
        self.stretch_interval_var = tk.IntVar(value=self.settings['stretch_break_interval'])
        ttk.Entry(intervals_frame, textvariable=self.stretch_interval_var, width=10).grid(row=1, column=1, padx=5)
        
        ttk.Label(intervals_frame, text="Большой перерыв:").grid(row=2, column=0, sticky=tk.W, padx=5)
        self.long_interval_var = tk.IntVar(value=self.settings['long_break_interval'])
        ttk.Entry(intervals_frame, textvariable=self.long_interval_var, width=10).grid(row=2, column=1, padx=5)
        
        # Настройки уведомлений
        notifications_frame = ttk.LabelFrame(settings_container, text="🔔 Уведомления", padding="10")
        notifications_frame.pack(fill=tk.X, pady=5)
        
        self.notifications_var = tk.BooleanVar(value=self.settings['notifications'])
        ttk.Checkbutton(notifications_frame, text="Включить уведомления", 
                       variable=self.notifications_var).pack(anchor=tk.W)
        
        self.tray_var = tk.BooleanVar(value=self.settings['minimize_to_tray'])
        ttk.Checkbutton(notifications_frame, text="Сворачивать в системный трей", 
                       variable=self.tray_var).pack(anchor=tk.W)
        
        self.autostart_var = tk.BooleanVar(value=self.settings['auto_start'])
        ttk.Checkbutton(notifications_frame, text="Автозапуск с Windows", 
                       variable=self.autostart_var).pack(anchor=tk.W)

        telegram_frame = ttk.LabelFrame(settings_container, text="📨 Telegram синхронизация", padding="10")
        telegram_frame.pack(fill=tk.X, pady=5)

        self.telegram_enabled_var = tk.BooleanVar(value=self.settings.get('telegram_enabled', False))
        ttk.Checkbutton(telegram_frame, text="Включить Telegram уведомления", variable=self.telegram_enabled_var).grid(row=0, column=0, columnspan=2, sticky=tk.W)

        ttk.Label(telegram_frame, text="Bot token:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=2)
        self.telegram_token_var = tk.StringVar(value=self.settings.get('telegram_bot_token', ''))
        ttk.Entry(telegram_frame, textvariable=self.telegram_token_var, width=60, show='*').grid(row=1, column=1, sticky=tk.W, padx=5, pady=2)

        ttk.Label(telegram_frame, text="Chat ID:").grid(row=2, column=0, sticky=tk.W, padx=5, pady=2)
        self.telegram_chat_var = tk.StringVar(value=self.settings.get('telegram_chat_id', ''))
        ttk.Entry(telegram_frame, textvariable=self.telegram_chat_var, width=30).grid(row=2, column=1, sticky=tk.W, padx=5, pady=2)
        
        # Кнопка сохранения
        ttk.Button(settings_container, text="Сохранить настройки", 
                  command=self.save_settings).pack(pady=10)

    def log_event(self, event_type, message):
        event = {
            'ts': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'type': event_type,
            'message': message,
        }
        self.activity_events.append(event)
        self.activity_events = self.activity_events[-200:]
        try:
            with open(self.activity_log_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(event, ensure_ascii=False) + '\n')
        except Exception:
            pass
        self.refresh_activity_feed()

    def refresh_activity_feed(self):
        if not hasattr(self, 'activity_listbox'):
            return
        self.activity_listbox.delete(0, tk.END)
        for e in reversed(self.activity_events[-100:]):
            self.activity_listbox.insert(tk.END, f"[{e['ts']}] {e['type']}: {e['message']}")

    def clear_activity_feed(self):
        self.activity_events = []
        try:
            if os.path.exists(self.activity_log_file):
                os.remove(self.activity_log_file)
        except Exception:
            pass
        self.refresh_activity_feed()

    def snooze_reminders_10m(self):
        self.snooze_until = datetime.now() + timedelta(minutes=10)
        self.log_event('snooze', 'Напоминания отложены на 10 минут')
        messagebox.showinfo('Отложено', 'Напоминания отложены на 10 минут ⏳')

    def reset_daily_stats_if_needed(self):
        today = datetime.now().strftime('%Y-%m-%d')
        if self.stats.get('date') == today:
            return
        self.stats.update({
            'date': today,
            'active_minutes': 0,
            'eye_breaks_taken': 0,
            'stretch_breaks_taken': 0,
            'reminders_sent': 0,
            'water_count': 0,
            'session_start': datetime.now(),
        })
        self.log_event('daily_reset', 'Сброс дневной статистики на новый день')
        self.save_daily_stats()

    def save_daily_stats(self):
        try:
            payload = self.stats.copy()
            payload['session_start'] = self.stats['session_start'].isoformat()
            with open('health_daily_stats.json', 'w', encoding='utf-8') as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def send_telegram_message(self, text):
        if not self.settings.get('telegram_enabled'):
            return
        token = (self.settings.get('telegram_bot_token') or '').strip()
        chat_id = (self.settings.get('telegram_chat_id') or '').strip()
        if not token or not chat_id:
            return
        try:
            payload = urllib.parse.urlencode({'chat_id': chat_id, 'text': text}).encode()
            req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=payload)
            urllib.request.urlopen(req, timeout=8).read()
        except Exception:
            pass

    def update_display(self):
        """Обновляет отображение данных в интерфейсе"""
        # Обновляем время работы
        session_duration = datetime.now() - self.stats['session_start']
        hours = int(session_duration.total_seconds() // 3600)
        minutes = int((session_duration.total_seconds() % 3600) // 60)
        self.time_label.config(text=f"Время за ПК: {hours}ч {minutes}м")
        
        # Обновляем Health Score
        health_score = self.calculate_health_score()
        self.health_score_label.config(text=f"Health Score: {health_score}")
        
        # Обновляем таймеры
        self.update_timers()
        
        # Обновляем статистику
        self.eye_breaks_label.config(text=f"Перерывы для глаз: {self.stats['eye_breaks_taken']}")
        self.stretch_breaks_label.config(text=f"Разминки: {self.stats['stretch_breaks_taken']}")
        self.water_label.config(text=f"Стаканов воды: {self.stats['water_count']}")
        self.streak_label.config(text=f"Streak дней: {self.stats['current_streak']}")

        active_h = int(self.stats.get('active_minutes', 0) // 60)
        active_m = int(self.stats.get('active_minutes', 0) % 60)
        if hasattr(self, 'active_time_label'):
            self.active_time_label.config(text=f"Активное время: {active_h}ч {active_m}м")

        expected_eye = max(1, int(session_duration.total_seconds() // (self.settings['eye_break_interval'] * 60)))
        expected_stretch = max(1, int(session_duration.total_seconds() // (self.settings['stretch_break_interval'] * 60)))
        compliance = int(min(100, ((self.stats['eye_breaks_taken'] / expected_eye) * 50) + ((self.stats['stretch_breaks_taken'] / expected_stretch) * 50)))
        if hasattr(self, 'compliance_label'):
            self.compliance_label.config(text=f"Соблюдение перерывов: {compliance}%")

        if hasattr(self, 'today_summary_label'):
            self.today_summary_label.config(
                text=f"Сегодня: активность {active_h}ч {active_m}м • глаза {self.stats['eye_breaks_taken']} • разминки {self.stats['stretch_breaks_taken']} • вода {self.stats['water_count']}"
            )
        if hasattr(self, 'risk_label'):
            if compliance >= 75 and health_score >= 70:
                risk = 'низкий'
            elif compliance >= 45 and health_score >= 45:
                risk = 'средний'
            else:
                risk = 'высокий'
            self.risk_label.config(text=f"Риск утомления: {risk}")

    def update_timers(self):
        """Обновляет отображение таймеров"""
        now = datetime.now()
        
        # Таймер для глаз
        eye_elapsed = (now - self.last_breaks['eye']).total_seconds() / 60
        eye_remaining = max(0, self.settings['eye_break_interval'] - eye_elapsed)
        mins = int(eye_remaining)
        secs = int((eye_remaining - mins) * 60)
        self.eye_timer_label.config(text=f"{mins:02d}:{secs:02d}")
        
        if eye_remaining > 0:
            progress = (eye_elapsed / self.settings['eye_break_interval']) * 100
            self.eye_progress['value'] = min(100, progress)
        else:
            self.eye_progress['value'] = 100
        
        # Таймер для разминки
        stretch_elapsed = (now - self.last_breaks['stretch']).total_seconds() / 60
        stretch_remaining = max(0, self.settings['stretch_break_interval'] - stretch_elapsed)
        mins = int(stretch_remaining)
        secs = int((stretch_remaining - mins) * 60)
        self.stretch_timer_label.config(text=f"{mins:02d}:{secs:02d}")
        
        if stretch_remaining > 0:
            progress = (stretch_elapsed / self.settings['stretch_break_interval']) * 100
            self.stretch_progress['value'] = min(100, progress)
        else:
            self.stretch_progress['value'] = 100
        
        # Таймер для длинного перерыва
        long_elapsed = (now - self.last_breaks['long']).total_seconds() / 60
        long_remaining = max(0, self.settings['long_break_interval'] - long_elapsed)
        mins = int(long_remaining)
        secs = int((long_remaining - mins) * 60)
        self.long_timer_label.config(text=f"{mins:02d}:{secs:02d}")
        
        if long_remaining > 0:
            progress = (long_elapsed / self.settings['long_break_interval']) * 100
            self.long_progress['value'] = min(100, progress)
        else:
            self.long_progress['value'] = 100

    def calculate_health_score(self):
        """Вычисляет Health Score на основе активности"""
        score = 100
        
        # Штраф за время без перерывов
        session_hours = (datetime.now() - self.stats['session_start']).total_seconds() / 3600
        score -= max(0, (session_hours - 1) * 5)  # -5 за каждый час после первого
        
        # Бонус за перерывы
        score += self.stats['eye_breaks_taken'] * 5
        score += self.stats['stretch_breaks_taken'] * 10
        score += self.stats['water_count'] * 3
        
        return max(0, min(100, int(score)))

    def take_break(self, break_type):
        """Отмечает взятый перерыв"""
        self.last_breaks[break_type] = datetime.now()

        if break_type == 'eye':
            self.stats['eye_breaks_taken'] += 1
            text = "Хороший перерыв для глаз! 👁️ Посмотрите вдаль и поморгайте."
            messagebox.showinfo("Отлично!", text)
            self.log_event('eye_break', text)
            self.send_telegram_message(f"👁️ PCHealth: {text}")
        elif break_type == 'stretch':
            self.stats['stretch_breaks_taken'] += 1
            text = "Отличная разминка! 🤸 Ваши мышцы благодарят вас!"
            messagebox.showinfo("Супер!", text)
            self.log_event('stretch_break', text)
            self.send_telegram_message(f"🤸 PCHealth: {text}")
        elif break_type == 'long':
            text = "Хороший отдых! ☕ Теперь можно продолжить работу!"
            messagebox.showinfo("Замечательно!", text)
            self.log_event('long_break', text)
            self.send_telegram_message(f"☕ PCHealth: {text}")

    def drink_water(self):
        """Отмечает выпитый стакан воды"""
        self.stats['water_count'] += 1
        text = f"💧 Отличная гидратация! Выпито стаканов сегодня: {self.stats['water_count']}"
        messagebox.showinfo("Молодец!", text)
        self.log_event('water', text)

    def get_new_tip(self):
        """Получает новый ИИ совет"""
        self.current_tip = random.choice(self.ai_tips)
        if hasattr(self, 'tip_label'):
            self.tip_label.config(text=self.current_tip)

    def check_notifications(self):
        """Проверяет, нужно ли показать уведомление"""
        if not self.settings['notifications']:
            return

        now = datetime.now()
        self.reset_daily_stats_if_needed()

        if now < self.snooze_until:
            return

        # Проверяем перерыв для глаз
        eye_elapsed = (now - self.last_breaks['eye']).total_seconds() / 60
        eye_cooldown = (now - self.last_notification_at['eye']).total_seconds() / 60
        if eye_elapsed >= self.settings['eye_break_interval'] and eye_cooldown >= 10:
            self.last_notification_at['eye'] = now
            self.stats['reminders_sent'] += 1
            self.show_notification("Время отдыха для глаз! 👁️", 
                                 "Правило 20-20-20: смотрите на объект в 6 метрах 20 секунд")
            self.save_daily_stats()
            return

        # Проверяем разминку
        stretch_elapsed = (now - self.last_breaks['stretch']).total_seconds() / 60
        stretch_cooldown = (now - self.last_notification_at['stretch']).total_seconds() / 60
        if stretch_elapsed >= self.settings['stretch_break_interval'] and stretch_cooldown >= 15:
            self.last_notification_at['stretch'] = now
            self.stats['reminders_sent'] += 1
            self.show_notification("Время размяться! 🤸", 
                                 "Встаньте, потянитесь, сделайте несколько упражнений")
            self.save_daily_stats()
            return

    def show_notification(self, title, message):
        """Показывает системное уведомление"""
        self.log_event('reminder', f"{title} — {message}")
        self.send_telegram_message(f"🔔 {title}\n{message}")
        try:
            notification.notify(
                title=title,
                message=message,
                timeout=10
            )
        except:
            # Fallback на messagebox если системные уведомления не работают
            messagebox.showinfo(title, message)

    def setup_tray(self):
        """Настраивает системный трей"""
        # Создаем простую иконку
        def create_image():
            image = Image.new('RGB', (64, 64), color='blue')
            dc = ImageDraw.Draw(image)
            dc.ellipse([16, 16, 48, 48], fill='white')
            return image
        
        image = create_image()
        
        menu = pystray.Menu(
            item('Показать', self.show_window),
            item('Перерыв для глаз', lambda: self.take_break('eye')),
            item('Размяться', lambda: self.take_break('stretch')),
            pystray.Menu.SEPARATOR,
            item('Выход', self.quit_app)
        )
        
        self.tray_icon = pystray.Icon("health_tracker", image, "PC Health Tracker", menu)

    def show_window(self, icon=None, item=None):
        """Показывает окно приложения"""
        self.root.deiconify()
        self.root.lift()

    def hide_to_tray(self):
        """Скрывает окно в трей"""
        self.root.withdraw()
        if not hasattr(self, 'tray_thread'):
            self.tray_thread = threading.Thread(target=self.tray_icon.run, daemon=True)
            self.tray_thread.start()

    def on_closing(self):
        """Обработка закрытия окна"""
        if self.settings['minimize_to_tray']:
            self.hide_to_tray()
        else:
            self.quit_app()

    def quit_app(self, icon=None, item=None):
        """Полное закрытие приложения"""
        self.running = False
        self.log_event('session', 'Сессия завершена')
        if hasattr(self, 'tray_icon'):
            self.tray_icon.stop()
        self.save_settings()
        self.save_daily_stats()
        self.root.quit()

    def start_background_threads(self):
        """Запускает фоновые процессы"""
        # Поток для обновления интерфейса
        def update_thread():
            tick = 0
            while self.running:
                try:
                    self.root.after(0, self.update_display)
                    tick += 1
                    if tick >= 60:
                        self.stats['active_minutes'] = int(self.stats.get('active_minutes', 0)) + 1
                        tick = 0
                        self.save_daily_stats()
                    time.sleep(1)
                except:
                    break
        
        # Поток для проверки уведомлений
        def notification_thread():
            while self.running:
                try:
                    self.check_notifications()
                    time.sleep(60)  # Проверяем каждую минуту
                except:
                    break
        
        threading.Thread(target=update_thread, daemon=True).start()
        threading.Thread(target=notification_thread, daemon=True).start()

    def save_settings(self):
        """Сохраняет настройки в файл"""
        self.settings.update({
            'eye_break_interval': self.eye_interval_var.get(),
            'stretch_break_interval': self.stretch_interval_var.get(),
            'long_break_interval': self.long_interval_var.get(),
            'notifications': self.notifications_var.get(),
            'minimize_to_tray': self.tray_var.get(),
            'auto_start': self.autostart_var.get(),
            'telegram_enabled': self.telegram_enabled_var.get(),
            'telegram_bot_token': self.telegram_token_var.get().strip(),
            'telegram_chat_id': self.telegram_chat_var.get().strip(),
        })
        
        try:
            with open('health_tracker_settings.json', 'w', encoding='utf-8') as f:
                # Конвертируем datetime объекты в строки для JSON
                settings_to_save = self.settings.copy()
                json.dump(settings_to_save, f, indent=2, ensure_ascii=False)
            messagebox.showinfo("Успех", "Настройки сохранены!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить настройки: {e}")

    def load_settings(self):
        """Загружает настройки из файла"""
        try:
            if os.path.exists('health_tracker_settings.json'):
                with open('health_tracker_settings.json', 'r', encoding='utf-8') as f:
                    loaded_settings = json.load(f)
                    self.settings.update(loaded_settings)
        except Exception as e:
            print(f"Не удалось загрузить настройки: {e}")

        # load daily stats
        try:
            if os.path.exists('health_daily_stats.json'):
                with open('health_daily_stats.json', 'r', encoding='utf-8') as f:
                    ds = json.load(f)
                if ds.get('date') == datetime.now().strftime('%Y-%m-%d'):
                    self.stats.update(ds)
                    if isinstance(self.stats.get('session_start'), str):
                        self.stats['session_start'] = datetime.fromisoformat(self.stats['session_start'])
        except Exception:
            pass

        # load activity feed history
        try:
            if os.path.exists(self.activity_log_file):
                with open(self.activity_log_file, 'r', encoding='utf-8') as f:
                    self.activity_events = [json.loads(x) for x in f.read().splitlines() if x.strip()]
                self.activity_events = self.activity_events[-200:]
        except Exception:
            self.activity_events = []

    def run(self):
        """Запускает приложение"""
        self.root.mainloop()

if __name__ == "__main__":
    app = HealthTracker()
    app.run()
