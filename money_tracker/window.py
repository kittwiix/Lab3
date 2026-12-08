# -*- coding: utf-8 -*-
"""Главное окно трекера: вкладки «Расходы», «Статистика» и «Журнал».

Окно ничего не знает про базу: оно получает готовый TrackerService и
вызывает только его методы. Поэтому одна и та же логика работает и в
окне, и в веб-версии. Все данные перечитываются в refresh().
"""

import ctypes
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageDraw, ImageFont, ImageTk

from .errors import TrackerError
from .records import CATEGORIES, PAYMENTS, format_money

# палитра в духе Google: светлый фон, синий акцент и мягкие подложки
BG = "#f8f9fa"
CARD = "#ffffff"
HEADER = "#e8f0fe"
HEADER_TEXT = "#174ea6"
HEADER_MUTED = "#5f6368"
INK = "#202124"
MUTED = "#5f6368"
ACCENT = "#1a73e8"
ACCENT_DARK = "#174ea6"
PRIMARY_ACTIVE = "#1765cc"
TRACK = "#e8f0fe"
BORDER = "#dadce0"
# цвета секторов круговой диаграммы
PIE_COLORS = ["#4285f4", "#ea4335", "#fbbc04", "#34a853",
              "#a142f4", "#24c1e0", "#f439a0", "#ff6d01"]
# шрифты для подписи в центре кольца
FONTS = Path(r"C:\Windows\Fonts")
FONT_TEXT = FONTS / "segoeui.ttf"
FONT_BOLD = FONTS / "seguisb.ttf" if (FONTS / "seguisb.ttf").exists() else FONT_TEXT


class MainWindow(tk.Tk):
    """Окно с вкладками: таблица расходов, статистика и журнал действий."""

    def __init__(self, service):
        """Собираю окно: стиль, шапку, вкладки и первые данные."""
        super().__init__()
        self.service = service
        self.title("Кошелёк — финансовый трекер расходов")
        # свою рамку рисуем сами, системная шапка Windows тут лишняя
        self.overrideredirect(True)
        self._maximized = False
        self._restore_geometry = ""
        self._drag_offset = (0, 0)
        self._resize_start = (0, 0, 0, 0)
        self._place_window()
        # минимум небольшой: если окно низкое, форму можно прокрутить
        self.minsize(880, 460)
        self.configure(bg=BG)
        self._build_style()
        self._build_title_bar()
        self._build_header()
        self._build_tabs()
        self._build_status()
        self._build_grip()
        self.after(120, self._show_in_taskbar)
        self.refresh()

    def _place_window(self):
        """Подогнать окно под экран и поставить его по центру.

        На большом мониторе окно занимает больше места, но сверх меры
        не растягивается — иначе таблица становится слишком широкой.
        """
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        width = min(max(1200, screen_width - 480), 1440)
        height = min(max(660, screen_height - 200), 880)
        left = max((screen_width - width) // 2, 0)
        top = max((screen_height - height) // 2 - 20, 0)
        self.geometry(f"{width}x{height}+{left}+{top}")

    # ---------- оформление ----------

    def _build_style(self):
        # тема clam лучше реагирует на настройку цветов, чем стандартная
        """Задаю цвета и шрифты окна."""
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=CARD)
        style.configure("TLabel", background=BG, foreground=INK,
                        font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=CARD, foreground=INK,
                        font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=CARD, foreground=MUTED,
                        font=("Segoe UI", 9))
        style.configure("Small.TLabel", background=CARD, foreground=MUTED,
                        font=("Segoe UI", 8))
        style.configure("Kpi.TLabel", background=CARD, foreground=ACCENT_DARK,
                        font=("Segoe UI Semibold", 18))
        style.configure("KpiTitle.TLabel", background=CARD, foreground=MUTED,
                        font=("Segoe UI", 8))
        style.configure("TLabelframe", background=CARD, bordercolor=BORDER,
                        relief="solid", borderwidth=1)
        style.configure("TLabelframe.Label", background=CARD, foreground=MUTED,
                        font=("Segoe UI", 9))
        style.configure("TButton", font=("Segoe UI", 9), padding=(12, 7),
                        background=CARD, foreground=ACCENT, bordercolor=BORDER)
        style.map("TButton",
                  background=[("active", "#f1f3f4")],
                  foreground=[("active", ACCENT_DARK)])
        style.configure("Accent.TButton", background=ACCENT, foreground="white",
                        borderwidth=0, padding=(14, 9),
                        font=("Segoe UI Semibold", 10))
        style.map("Accent.TButton",
                  background=[("active", PRIMARY_ACTIVE), ("pressed", ACCENT_DARK)])
        style.configure("Danger.TButton", foreground="#d93025", background=CARD)
        style.map("Danger.TButton",
                  background=[("active", "#fce8e6")],
                  foreground=[("active", "#b3261e")])
        style.configure("TEntry", padding=6, fieldbackground=CARD,
                        bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER)
        style.map("TEntry", bordercolor=[("focus", ACCENT)])
        style.configure("TCombobox", padding=6, fieldbackground=CARD,
                        background=CARD, bordercolor=BORDER,
                        arrowcolor=MUTED, arrowsize=12)
        style.map("TCombobox",
                  bordercolor=[("focus", ACCENT)],
                  fieldbackground=[("readonly", CARD)])
        # тонкая рамка прокрутки без стрелок вместо стандартной широкой
        style.layout("Thin.Vertical.TScrollbar", [
            ("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
                ("Vertical.Scrollbar.thumb",
                 {"expand": "1", "sticky": "nswe"})]})])
        style.configure("Thin.Vertical.TScrollbar", background="#dadce0",
                        troughcolor=CARD, bordercolor=CARD, relief="flat",
                        width=8)
        style.map("Thin.Vertical.TScrollbar",
                  background=[("active", "#bdc1c6")])
        style.configure("Treeview", background=CARD, fieldbackground=CARD,
                        foreground=INK, rowheight=28, font=("Segoe UI", 9),
                        borderwidth=0)
        style.configure("Treeview.Heading", font=("Segoe UI Semibold", 9),
                        background="#f1f3f4", foreground=MUTED, relief="flat")
        style.map("Treeview", background=[("selected", TRACK)],
                  foreground=[("selected", INK)])

    def _build_title_bar(self):
        """Своя полоса заголовка: знак, меню и кнопки окна."""
        bar = tk.Frame(self, bg=CARD, height=46)
        bar.pack(fill="x", side="top")
        bar.pack_propagate(False)

        mark = tk.Canvas(bar, width=24, height=24, bg=CARD,
                         highlightthickness=0)
        mark.create_oval(1, 1, 23, 23, fill=ACCENT, outline="")
        mark.create_text(12, 12, text="₽", fill="white",
                         font=("Segoe UI Semibold", 10))
        mark.pack(side="left", padx=(14, 8))

        caption = tk.Label(bar, text="Кошелёк — финансовый трекер", bg=CARD,
                           fg=INK, font=("Segoe UI", 9))
        caption.pack(side="left")

        # кнопки окна справа: свернуть, развернуть, закрыть
        close = self._title_button(bar, "✕", self.destroy, "#d93025", "#fce8e6")
        close.pack(side="right", fill="y")
        self.max_button = self._title_button(bar, "□", self.toggle_max, MUTED, "#f1f3f4")
        self.max_button.pack(side="right", fill="y")
        self._title_button(bar, "–", self.minimize, MUTED, "#f1f3f4").pack(
            side="right", fill="y")

        # меню живёт в самой шапке, иначе Tk показал бы его над окном
        menus = (("Файл", (("Экспорт в CSV", self.on_export),
                           ("-", None),
                           ("Выход", self.destroy))),
                 ("Вид", (("Обновить", self.refresh),
                          ("Журнал действий", self.show_journal_tab))),
                 ("Справка", (("Как работать", self.show_help),
                              ("О программе", self.show_about))))
        for name, items in menus:
            self._menu_button(bar, name, items).pack(side="left", padx=(6, 0))

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x")

        # за шапку окно таскают мышью
        for widget in (bar, mark, caption):
            widget.bind("<Button-1>", self._start_move)
            widget.bind("<B1-Motion>", self._on_move)
            widget.bind("<Double-Button-1>", lambda event: self.toggle_max())

    def _title_button(self, parent, text, command, color, hover):
        """Кнопка окна: плоская, с подсветкой при наведении."""
        button = tk.Label(parent, text=text, bg=CARD, fg=color, width=4,
                          font=("Segoe UI", 10), cursor="hand2")
        button.bind("<Button-1>", lambda event: command())
        button.bind("<Enter>", lambda event: button.configure(bg=hover))
        button.bind("<Leave>", lambda event: button.configure(bg=CARD))
        return button

    def _menu_button(self, parent, name, items):
        """Пункт меню, который раскрывается прямо в окне."""
        button = tk.Menubutton(parent, text=name, bg=CARD, fg=INK,
                               activebackground="#f1f3f4", relief="flat",
                               bd=0, padx=10, pady=6, cursor="hand2",
                               font=("Segoe UI", 9))
        menu = tk.Menu(button, tearoff=0, bg=CARD, fg=INK,
                       activebackground=TRACK, activeforeground=ACCENT_DARK,
                       bd=0, font=("Segoe UI", 9))
        for label, command in items:
            if command is None:
                menu.add_separator()
            else:
                menu.add_command(label=label, command=command)
        button.configure(menu=menu)
        return button

    def _show_in_taskbar(self):
        """Вернуть окно на панель задач: без рамки Windows его прячет."""
        try:
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            style = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
            ctypes.windll.user32.SetWindowLongW(hwnd, -20, style | 0x00040000)
        except AttributeError:
            # на других системах ничего делать не нужно
            pass

    def _start_move(self, event):
        """Запоминаю точку, с которой начали перетаскивать окно."""
        self._drag_offset = (event.x_root - self.winfo_x(),
                             event.y_root - self.winfo_y())

    def _on_move(self, event):
        """Двигаю окно вместе с мышью."""
        if self._maximized:
            return
        self.geometry(f"+{event.x_root - self._drag_offset[0]}"
                      f"+{event.y_root - self._drag_offset[1]}")

    def toggle_max(self):
        """Развернуть окно на весь экран и вернуть обратно."""
        if self._maximized:
            self.geometry(self._restore_geometry)
            self._maximized = False
            self.max_button.configure(text="□")
            return
        self._restore_geometry = self.geometry()
        width = self.winfo_screenwidth()
        height = self.winfo_screenheight() - 48
        self.geometry(f"{width}x{height}+0+0")
        self._maximized = True
        self.max_button.configure(text="❐")

    def minimize(self):
        """Свернуть окно: без рамки iconify не сработает, рамку возвращаем."""
        self.overrideredirect(False)
        self.iconify()
        self.bind("<Map>", self._on_restore)

    def _on_restore(self, event):
        """Возвращаю окно к обычному размеру."""
        if event.widget is self and self.state() == "normal":
            self.overrideredirect(True)
            self.unbind("<Map>")
            self._show_in_taskbar()

    def _build_grip(self):
        """Уголок в правом нижнем углу: за него окно тянут мышью."""
        grip = tk.Canvas(self, width=16, height=16, bg=BG,
                         highlightthickness=0, cursor="bottom_right_corner")
        for shift in (4, 8, 12):
            grip.create_line(16 - shift, 15, 15, 16 - shift, fill="#bdc1c6")
        grip.place(relx=1.0, rely=1.0, anchor="se")
        grip.bind("<Button-1>", self._start_resize)
        grip.bind("<B1-Motion>", self._on_resize)

    def _start_resize(self, event):
        """Запоминаю размер окна в начале растягивания."""
        self._resize_start = (event.x_root, event.y_root,
                              self.winfo_width(), self.winfo_height())

    def _on_resize(self, event):
        """Меняю размер окна вместе с мышью."""
        x0, y0, width, height = self._resize_start
        new_width = max(width + event.x_root - x0, 1000)
        new_height = max(height + event.y_root - y0, 620)
        self.geometry(f"{new_width}x{new_height}")

    def _build_header(self):
        # светлая полоса сверху: знак приложения, название и итоговая сумма
        """Собираю верхнюю панель с названием и кнопками."""
        header = tk.Frame(self, bg=HEADER)
        header.pack(fill="x")

        left = tk.Frame(header, bg=HEADER)
        left.pack(side="left", padx=20, pady=18)
        mark = tk.Canvas(left, width=42, height=42, bg=HEADER,
                         highlightthickness=0)
        mark.create_oval(1, 1, 41, 41, fill=ACCENT, outline="")
        mark.create_text(21, 21, text="₽", fill="white",
                         font=("Segoe UI Semibold", 17))
        mark.pack(side="left", padx=(0, 12))
        titles = tk.Frame(left, bg=HEADER)
        titles.pack(side="left")
        tk.Label(titles, text="Кошелёк", bg=HEADER, fg=HEADER_TEXT,
                 font=("Segoe UI Semibold", 20)).pack(anchor="w")
        tk.Label(titles, text="учёт личных расходов, вариант 8", bg=HEADER,
                 fg=HEADER_MUTED, font=("Segoe UI", 9)).pack(anchor="w")

        right = tk.Frame(header, bg=HEADER)
        right.pack(side="right", padx=20, pady=18)
        self.header_total = tk.Label(right, text="0,00 руб.", bg=HEADER,
                                     fg=HEADER_TEXT,
                                     font=("Segoe UI Semibold", 18))
        self.header_total.pack(anchor="e")
        tk.Label(right, text="потрачено всего", bg=HEADER, fg=HEADER_MUTED,
                 font=("Segoe UI", 8)).pack(anchor="e")

        # кнопка справки стоит рядом с итогом, чтобы её было видно сразу
        help_button = tk.Button(header, text="Справка", command=self.show_help,
                                bg=HEADER, fg=ACCENT_DARK, relief="flat", bd=0,
                                activebackground="#d2e3fc",
                                activeforeground=ACCENT_DARK,
                                cursor="hand2", font=("Segoe UI", 9),
                                padx=14, pady=6)
        help_button.pack(side="right", padx=(0, 6))
        # тонкая линия отделяет шапку от содержимого, как в веб-версии
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x")

    def _build_status(self):
        """Собираю строку состояния."""
        self.status_var = tk.StringVar(value="Готово")
        bar = tk.Frame(self, bg=BG, height=26)
        bar.pack(side="bottom", fill="x")
        tk.Label(bar, textvariable=self.status_var, bg=BG, fg=MUTED,
                 font=("Segoe UI", 8)).pack(side="left", padx=18)

    # ---------- вкладки ----------

    def _build_tabs(self):
        # своя полоса вкладок: синяя черта плавно переезжает к выбранной
        """Создаю три вкладки и складываю их в одну панель."""
        self._tab_bar = tk.Frame(self, bg=CARD)
        self._tab_bar.pack(fill="x")
        self._tab_buttons = {}
        self._tab_frames = {}
        self._current_tab = None
        for key, title in (("expenses", "Расходы"),
                           ("stats", "Статистика"),
                           ("journal", "Журнал")):
            label = tk.Label(self._tab_bar, text=title, bg=CARD, fg=MUTED,
                             cursor="hand2", font=("Segoe UI", 10),
                             padx=22, pady=14)
            label.pack(side="left")
            label.bind("<Button-1>",
                       lambda event, name=key: self._select_tab(name))
            self._tab_buttons[key] = label
        self._indicator = tk.Frame(self._tab_bar, bg=ACCENT, height=3)
        self._indicator.place(x=0, y=0, width=0, height=3)
        self._tab_bar.bind("<Configure>",
                           lambda event: self.after_idle(self._place_indicator))
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x")

        self._body = tk.Frame(self, bg=BG)
        self._body.pack(fill="both", expand=True)
        self.tab_expenses = tk.Frame(self._body, bg=BG, padx=12, pady=12)
        self.tab_stats = tk.Frame(self._body, bg=BG, padx=12, pady=12)
        self.tab_journal = tk.Frame(self._body, bg=BG, padx=12, pady=12)
        self._tab_frames = {"expenses": self.tab_expenses,
                            "stats": self.tab_stats,
                            "journal": self.tab_journal}
        self._build_expenses_tab()
        self._build_stats_tab()
        self._build_journal_tab()
        self._select_tab("expenses")

    def _select_tab(self, key):
        """Показать вкладку и перевести на неё подчёркивание."""
        if self._current_tab == key:
            return
        self._current_tab = key
        for name, frame in self._tab_frames.items():
            if name != key:
                frame.pack_forget()
        frame = self._tab_frames[key]
        frame.pack(fill="both", expand=True, pady=(10, 0))
        for name, label in self._tab_buttons.items():
            active = name == key
            label.configure(fg=ACCENT_DARK if active else MUTED,
                            font=("Segoe UI Semibold", 10) if active
                            else ("Segoe UI", 10))
        self._place_indicator()

    def _place_indicator(self):
        """Ставлю подсветку под активную вкладку."""
        if not self._current_tab:
            return
        label = self._tab_buttons[self._current_tab]
        start = self._indicator.winfo_x()
        self._indicator.place(x=start, width=label.winfo_width(), height=3,
                              y=self._tab_bar.winfo_height() - 3)
        self._slide_indicator(start, label.winfo_x(), 0)

    def _slide_indicator(self, start, goal, step):
        """Плавно двигаю подсветку к новой вкладке."""
        k = min(step / 10, 1)
        k = 1 - (1 - k) ** 3
        self._indicator.place_configure(x=int(start + (goal - start) * k))
        if k < 1 and self._current_tab:
            self.after(14, lambda: self._slide_indicator(start, goal, step + 1))

    def _scroll_form(self, event):
        """Прокручиваю форму новой траты колесом мыши."""
        self._form_canvas.yview_scroll(int(-event.delta / 120), "units")

    def _bind_form_wheel(self, widget):
        """Вешаю прокрутку колесом на форму и все её поля."""
        widget.bind("<MouseWheel>", self._scroll_form)
        for child in widget.winfo_children():
            self._bind_form_wheel(child)

    def _build_expenses_tab(self):
        # слева форма, справа таблица — так форма не растягивается на всё окно
        """Собираю вкладку расходов: фильтры, таблицу и кнопки."""
        self.tab_expenses.columnconfigure(1, weight=1)
        self.tab_expenses.rowconfigure(0, weight=1)

        # форму кладу в прокручиваемую область: если окно низкое или включён
        # масштаб, до кнопки «Записать» можно доехать ползунком или колесом
        form_holder = ttk.Frame(self.tab_expenses)
        form_holder.grid(row=0, column=0, sticky="nsw", padx=(0, 16))
        form_holder.rowconfigure(0, weight=1)

        form_canvas = tk.Canvas(form_holder, highlightthickness=0, bd=0,
                                background=ttk.Style().lookup("TFrame", "background"))
        form_canvas.grid(row=0, column=0, sticky="nsew")
        form_scroll = ttk.Scrollbar(form_holder, orient="vertical",
                                    style="Thin.Vertical.TScrollbar",
                                    command=form_canvas.yview)
        form_scroll.grid(row=0, column=1, sticky="ns")
        form_canvas.configure(yscrollcommand=form_scroll.set)

        form = ttk.LabelFrame(form_canvas, text=" Новая трата ", padding=16)
        form_canvas.create_window((0, 0), window=form, anchor="nw")
        self._form_canvas = form_canvas
        ttk.Label(form, text="Сумма принимается с запятой или точкой",
                  style="Muted.TLabel").pack(anchor="w", pady=(0, 12))

        self.title_var = tk.StringVar()
        self.category_var = tk.StringVar(value=CATEGORIES[0])
        self.amount_var = tk.StringVar()
        self.date_var = tk.StringVar(value=date.today().strftime("%d.%m.%Y"))
        self.place_var = tk.StringVar()
        self.payment_var = tk.StringVar(value=PAYMENTS[0])
        self.note_var = tk.StringVar()

        self.title_entry = self._field(form, "Название", self.title_var)
        block = ttk.Frame(form, style="Card.TFrame")
        block.pack(fill="x", pady=(0, 8))
        ttk.Label(block, text="Категория", style="Card.TLabel").pack(anchor="w")
        ttk.Combobox(block, textvariable=self.category_var, values=CATEGORIES,
                     state="readonly", width=24).pack(fill="x", pady=(2, 0))
        self._field(form, "Сумма, руб.", self.amount_var)
        self._field(form, "Дата", self.date_var)
        self._field(form, "Место", self.place_var)
        # способ оплаты выбирается из списка, чтобы в отчёте не было опечаток
        pay_block = ttk.Frame(form, style="Card.TFrame")
        pay_block.pack(fill="x", pady=(0, 8))
        ttk.Label(pay_block, text="Оплата", style="Card.TLabel").pack(anchor="w")
        ttk.Combobox(pay_block, textvariable=self.payment_var, values=PAYMENTS,
                     state="readonly", width=24).pack(fill="x", pady=(2, 0))
        self._field(form, "Комментарий", self.note_var)

        ttk.Button(form, text="Записать", style="Accent.TButton",
                   command=self.on_add).pack(fill="x", pady=(10, 0))
        ttk.Label(form, text="Записи остаются в базе SQLite",
                  style="Small.TLabel").pack(anchor="center", pady=(10, 0))

        # ширина области равна ширине формы, высоту задаёт окно
        form.update_idletasks()
        form_canvas.configure(width=form.winfo_reqwidth(),
                              scrollregion=form_canvas.bbox("all"))
        form.bind("<Configure>", lambda event: form_canvas.configure(
            scrollregion=form_canvas.bbox("all")))
        self._bind_form_wheel(form)

        right = ttk.Frame(self.tab_expenses)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(2, weight=1)
        right.columnconfigure(0, weight=1)

        # короткая сводка: те же цифры, что и на вкладке статистики
        cards = ttk.Frame(right)
        cards.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.card_total = self._compact_card(cards, "Потрачено всего")
        self.card_count = self._compact_card(cards, "Записей")
        self.card_average = self._compact_card(cards, "Средний расход")

        toolbar = ttk.Frame(right, style="Card.TFrame", padding=(14, 10))
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        ttk.Label(toolbar, text="Поиск", style="Card.TLabel").pack(side="left")
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(toolbar, textvariable=self.search_var, width=28)
        search_entry.pack(side="left", padx=(8, 16))
        search_entry.bind("<Return>", lambda event: self.refresh())

        ttk.Label(toolbar, text="Категория", style="Card.TLabel").pack(side="left")
        self.filter_var = tk.StringVar(value="Все")
        filter_box = ttk.Combobox(toolbar, textvariable=self.filter_var,
                                  values=("Все",) + CATEGORIES, state="readonly",
                                  width=13)
        filter_box.pack(side="left", padx=(8, 12))
        filter_box.bind("<<ComboboxSelected>>", lambda event: self.refresh())

        ttk.Button(toolbar, text="Найти", command=self.refresh).pack(side="left")
        ttk.Button(toolbar, text="Сбросить", command=self.reset_filters).pack(
            side="left", padx=(8, 0))

        # таблица расходов: комментарий сюда не выводим, чтобы не сжимать колонки
        table_frame = ttk.Frame(right, style="Card.TFrame")
        table_frame.grid(row=2, column=0, sticky="nsew")
        columns = ("id", "date", "title", "place", "category", "payment",
                   "amount")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings",
                                 selectmode="browse")
        headings = {
            "id": ("№", 42),
            "date": ("Дата", 96),
            "title": ("Название", 214),
            "place": ("Место", 148),
            "category": ("Категория", 108),
            "payment": ("Оплата", 92),
            "amount": ("Сумма", 108),
        }
        for name, (text, width) in headings.items():
            self.tree.heading(name, text=text)
            anchor = "w" if name in ("title", "place") else "center"
            # название и место делят свободное место поровну
            self.tree.column(name, width=width, anchor=anchor,
                             stretch=name in ("title", "place"))
        self.tree.tag_configure("odd", background="#f7f9fc")
        self.tree.tag_configure("even", background=CARD)
        self.tree.tag_configure("hover", background=TRACK)
        self._hover_id = None
        self.tree.bind("<Motion>", self._hover_row)
        self.tree.bind("<Leave>", lambda event: self._hover_row(None))

        scroll = ttk.Scrollbar(table_frame, orient="vertical",
                               style="Thin.Vertical.TScrollbar",
                               command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(1, 0), pady=1)
        scroll.pack(side="right", fill="y")

        bottom = ttk.Frame(right)
        bottom.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        ttk.Button(bottom, text="Удалить выбранную", style="Danger.TButton",
                   command=self.on_delete).pack(side="left")
        self.count_label = ttk.Label(bottom, text="", style="Muted.TLabel")
        self.count_label.configure(background=BG)
        self.count_label.pack(side="right")

    def _compact_card(self, parent, title):
        """Короткая карточка с одной цифрой."""
        card = ttk.Frame(parent, style="Card.TFrame", padding=(14, 10))
        card.pack(side="left", fill="x", expand=True, padx=(0, 10))
        ttk.Label(card, text=title, style="KpiTitle.TLabel").pack(anchor="w")
        value = tk.Label(card, text="—", bg=CARD, fg=HEADER_TEXT,
                         font=("Segoe UI Semibold", 15))
        value.pack(anchor="w", pady=(4, 0))
        return value

    def _hover_row(self, event):
        """Подсветить строку под курсором, чтобы таблица не казалась мёртвой."""
        row_id = self.tree.identify_row(event.y) if event else ""
        if row_id == self._hover_id:
            return
        if self._hover_id:
            index = self.tree.index(self._hover_id)
            self.tree.item(self._hover_id,
                           tags=("odd" if index % 2 else "even",))
        self._hover_id = row_id
        if row_id:
            self.tree.item(row_id, tags=("hover",))

    def _field(self, parent, label, variable):
        """Поле формы: подпись сверху и строка ввода под ней."""
        block = ttk.Frame(parent, style="Card.TFrame")
        block.pack(fill="x", pady=(0, 8))
        ttk.Label(block, text=label, style="Card.TLabel").pack(anchor="w")
        entry = ttk.Entry(block, textvariable=variable, width=24)
        entry.pack(fill="x", pady=(2, 0))
        return entry

    def _build_stats_tab(self):
        # верхний ряд — три короткие цифры, ниже график и разбивка по категориям
        """Собираю вкладку статистики: карточки и график."""
        kpi = ttk.Frame(self.tab_stats)
        kpi.pack(fill="x")
        self.kpi_total = self._kpi_card(kpi, "Потрачено")
        self.kpi_count = self._kpi_card(kpi, "Записей")
        self.kpi_average = self._kpi_card(kpi, "Средний расход")

        body = ttk.Frame(self.tab_stats)
        body.pack(fill="both", expand=True, pady=(12, 0))
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)

        chart_card = ttk.LabelFrame(body, text="Активность за 7 дней", padding=10)
        chart_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self.chart = tk.Canvas(chart_card, height=250, bg=CARD,
                               highlightthickness=0)
        self.chart.pack(fill="both", expand=True)
        self.chart.bind("<Configure>", lambda event: self._draw_chart())

        side_card = ttk.LabelFrame(body, text="По категориям", padding=10)
        side_card.grid(row=0, column=1, sticky="n")
        # круговая диаграмма в тех же цветах, что и на веб-странице
        self.pie = tk.Canvas(side_card, width=150, height=150, bg=CARD,
                             highlightthickness=0)
        self.pie.pack(pady=(0, 6))
        # список категорий может быть длинным, поэтому он прокручивается
        self.cat_canvas = tk.Canvas(side_card, bg=CARD, highlightthickness=0,
                                    width=250)
        self.cat_scroll = ttk.Scrollbar(side_card, orient="vertical",
                                        style="Thin.Vertical.TScrollbar",
                                        command=self.cat_canvas.yview)
        self.cat_canvas.configure(yscrollcommand=self.cat_scroll.set)
        self.cat_scroll.pack(side="right", fill="y")
        self.cat_canvas.pack(side="left", fill="both", expand=True)
        self.cat_box = ttk.Frame(self.cat_canvas, style="Card.TFrame")
        self._cat_window = self.cat_canvas.create_window(
            (0, 0), window=self.cat_box, anchor="nw")
        self.cat_box.bind("<Configure>", lambda event: self.cat_canvas.configure(
            scrollregion=self.cat_canvas.bbox("all")))
        self.cat_canvas.bind("<Configure>", self._resize_cat_canvas)

    def _kpi_card(self, parent, title):
        """Создаю карточку с одной цифрой статистики."""
        card = ttk.Frame(parent, style="Card.TFrame", padding=12)
        card.pack(side="left", fill="x", expand=True, padx=(0, 10))
        ttk.Label(card, text=title, style="KpiTitle.TLabel").pack(anchor="w")
        value = ttk.Label(card, text="—", style="Kpi.TLabel")
        value.pack(anchor="w", pady=(2, 0))
        return value

    def _build_journal_tab(self):
        """Собираю вкладку журнала действий."""
        toolbar = ttk.Frame(self.tab_journal)
        toolbar.pack(fill="x", pady=(0, 8))
        ttk.Button(toolbar, text="Обновить журнал", command=self.refresh).pack(
            side="left")
        ttk.Button(toolbar, text="Экспорт в CSV", command=self.on_export).pack(
            side="left", padx=(8, 0))
        ttk.Label(toolbar, text="последние действия в приложении",
                  style="Muted.TLabel").pack(side="right")

        card = ttk.Frame(self.tab_journal, style="Card.TFrame")
        card.pack(fill="both", expand=True)
        self.journal = tk.Text(card, wrap="word", bd=0, bg=CARD, fg=INK,
                               font=("Consolas", 9), state="disabled", padx=10,
                               pady=8)
        scroll = ttk.Scrollbar(card, orient="vertical",
                               style="Thin.Vertical.TScrollbar",
                               command=self.journal.yview)
        self.journal.configure(yscrollcommand=scroll.set)
        self.journal.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

    def show_journal_tab(self):
        """Переключаю окно на вкладку журнала."""
        self._select_tab("journal")
        self.refresh()

    # ---------- обновление данных ----------

    def refresh(self):
        """Перечитать расходы и обновить все вкладки."""
        # «Все» — это отсутствие фильтра, в базу уходит None
        category = self.filter_var.get()
        if category == "Все":
            category = None
        expenses = self.service.list_expenses(category, self.search_var.get())
        self.tree.delete(*self.tree.get_children())
        self._hover_id = None
        for index, item in enumerate(expenses):
            tag = "odd" if index % 2 else "even"
            self.tree.insert(
                "", "end",
                values=(item.expense_id, item.date_text, item.title,
                        item.place, item.category, item.payment,
                        item.amount_text),
                tags=(tag,),
            )
        summary = self.service.summary()
        self.header_total.configure(text=summary["total_text"])
        self.kpi_total.configure(text=summary["total_text"])
        self.kpi_count.configure(text=str(summary["count"]))
        self.kpi_average.configure(text=summary["average_text"])
        self.card_total.configure(text=summary["total_text"])
        self.card_count.configure(text=str(summary["count"]))
        self.card_average.configure(text=summary["average_text"])
        shown_sum = sum(item.amount for item in expenses)
        self.count_label.configure(
            text=f"показано {len(expenses)} из {summary['count']} · "
                 f"{format_money(shown_sum)}")
        self.status_var.set(f"Записей в базе: {summary['count']} · "
                            f"показано: {len(expenses)}")
        self._fill_categories(summary)
        self._draw_chart()
        self._update_journal()

    def reset_filters(self):
        """Сбрасываю фильтры к начальным значениям."""
        self.search_var.set("")
        self.filter_var.set("Все")
        self.refresh()

    def _fill_categories(self, summary):
        # список категорий пересобирается заново при каждом обновлении
        """Заполняю список категорий из справочника."""
        for child in self.cat_box.winfo_children():
            child.destroy()
        self._draw_pie(summary["by_category"], summary["total_text"])
        if not summary["by_category"]:
            ttk.Label(self.cat_box, text="Пока нет расходов",
                      style="Muted.TLabel").pack(anchor="w")
            return
        for index, item in enumerate(summary["by_category"]):
            row = ttk.Frame(self.cat_box, style="Card.TFrame")
            row.pack(fill="x", pady=(0, 6))
            # квадратик перед названием повторяет цвет сектора
            tk.Frame(row, bg=PIE_COLORS[index % len(PIE_COLORS)], width=8,
                     height=8).pack(side="left", padx=(0, 6))
            ttk.Label(row, text=item["sum_text"],
                      style="Card.TLabel").pack(side="right")
            ttk.Label(row, text=item["name"], style="Card.TLabel").pack(side="left")
            ttk.Label(row, text=f"{item['percent']:.1f} %",
                      style="Small.TLabel").pack(side="left", padx=(6, 0))
        # если все категории поместились, полоса прокрутки убирается
        self.after(30, self._fit_cat_scroll)

    def _resize_cat_canvas(self, event):
        """Подгоняю размер области графика под окно."""
        self.cat_canvas.itemconfigure(self._cat_window, width=event.width)
        self._fit_cat_scroll()

    def _fit_cat_scroll(self):
        """Полосу прокрутки показываем только когда список не помещается."""
        need = self.cat_box.winfo_reqheight()
        have = self.cat_canvas.winfo_height()
        if need + 4 <= have:
            self.cat_scroll.pack_forget()
        else:
            self.cat_scroll.pack(side="right", fill="y")

    def _draw_pie(self, items, total_text):
        """Круговая диаграмма: рисуем крупно и уменьшаем, чтобы края были гладкие."""
        key = tuple((item["name"], round(item["percent"], 2)) for item in items)
        if key == getattr(self, "_pie_key", None) and total_text == self._pie_total:
            return
        self._pie_key = key
        self._pie_total = total_text

        size, scale = 150, 4
        side = size * scale
        image = Image.new("RGB", (side, side), CARD)
        draw = ImageDraw.Draw(image)
        margin = 8 * scale
        box = [margin, margin, side - margin, side - margin]
        if not items:
            draw.ellipse(box, outline=TRACK, width=16 * scale)
        else:
            start = -90.0
            for index, item in enumerate(items):
                end = start + item["percent"] * 3.6
                # маленький зазор отделяет сектора друг от друга
                draw.pieslice(box, start, max(end - 0.6, start + 0.2),
                              fill=PIE_COLORS[index % len(PIE_COLORS)])
                start = end
            hole = 46 * scale
            draw.ellipse([hole, hole, side - hole, side - hole], fill=CARD)

            # подписи тоже рисуем в четыре раза крупнее и уменьшаем
            small = ImageFont.truetype(str(FONT_TEXT), 8 * scale)
            bold = ImageFont.truetype(str(FONT_BOLD), 11 * scale)
            draw.text((side / 2, side / 2 - 9 * scale), "всего",
                      fill=MUTED, font=small, anchor="mm")
            draw.text((side / 2, side / 2 + 6 * scale),
                      total_text.replace(" руб.", ""), fill=INK, font=bold,
                      anchor="mm")

        image = image.resize((size, size), Image.LANCZOS)
        self._pie_photo = ImageTk.PhotoImage(image)
        self.pie.delete("all")
        self.pie.create_image(0, 0, anchor="nw", image=self._pie_photo)

    def _draw_chart(self):
        # при переключении вкладок размер меняется несколько раз подряд,
        # поэтому перерисовку откладываем на один кадр
        """Рисую столбики графика по категориям."""
        job = getattr(self, "_chart_job", None)
        if job is not None:
            self.after_cancel(job)
        self._chart_job = self.after(30, self._render_chart)

    def _render_chart(self):
        """Перерисовываю график за месяц: столбики растут вверх."""
        self._chart_job = None
        self.chart.delete("all")
        width = max(self.chart.winfo_width(), 420)
        height = max(self.chart.winfo_height(), 220)
        data = self.service.daily_totals(30)
        maximum = max((item["sum"] for item in data), default=0) or 1

        left, right = 46, width - 16
        top, bottom = 18, height - 30
        if right - left < 60 or bottom - top < 40:
            return
        self.chart.create_text(left - 6, top, anchor="e", fill=MUTED,
                               font=("Segoe UI", 8),
                               text=f"{maximum:,.0f}".replace(",", " "))
        self.chart.create_line(left, bottom, right, bottom, fill=TRACK)

        slot = (right - left) / len(data)
        bar_width = max(4, slot * 0.6)
        self._bars = []
        for index, item in enumerate(data):
            x = left + index * slot + (slot - bar_width) / 2
            bar_height = item["sum"] / maximum * (bottom - top)
            self._bars.append((x, bottom, bar_width, bar_height))
            # подписываю каждый пятый день, иначе подписи слипаются
            if index % 5 == 0:
                self.chart.create_text(x + bar_width / 2, bottom + 8,
                                       text=item["label"], fill=MUTED,
                                       font=("Segoe UI", 8))
        self._chart_token = getattr(self, "_chart_token", 0) + 1
        self._animate_bars(self._chart_token, 0)

    def _animate_bars(self, token, step):
        """Плавно «выращивает» столбики вверх после обновления."""
        if token != getattr(self, "_chart_token", 0):
            return
        self.chart.delete("bar")
        k = min(step / 14, 1)
        k = 1 - (1 - k) ** 2
        for x, bottom, bar_width, bar_height in self._bars:
            if bar_height > 0:
                self.chart.create_rectangle(x, bottom - bar_height * k,
                                            x + bar_width, bottom,
                                            fill=ACCENT, outline="", tags="bar")
        if k < 1:
            self.after(15, lambda: self._animate_bars(token, step + 1))

    def _update_journal(self):
        """Обновляю таблицу журнала."""
        records = self.service.records(40)
        self.journal.configure(state="normal")
        self.journal.delete("1.0", "end")
        if not records:
            self.journal.insert("end", "Журнал пока пуст")
        for record in records:
            self.journal.insert("end", f"{record.created}   {record.action}: "
                                       f"{record.details}\n")
        self.journal.configure(state="disabled")

    # ---------- действия ----------

    def on_add(self):
        # всю проверку делает модель, здесь только показываем текст ошибки
        """Добавляю новый расход по данным формы."""
        try:
            self.service.add_expense(
                self.title_var.get(),
                self.category_var.get(),
                self.amount_var.get().replace(",", "."),
                self.date_var.get(),
                self.note_var.get(),
                self.place_var.get(),
                self.payment_var.get(),
            )
        except TrackerError as error:
            messagebox.showerror("Ошибка", str(error))
            return
        # после удачной записи очищаем поля, кроме даты и категории
        self.title_var.set("")
        self.amount_var.set("")
        self.note_var.set("")
        self.place_var.set("")
        self.date_var.set(date.today().strftime("%d.%m.%Y"))
        self.refresh()
        self.title_entry.focus_set()

    def on_delete(self):
        # удаляем только выбранную строку и всегда с подтверждением
        """Удаляю выбранный расход."""
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Удаление", "Сначала выберите запись в таблице")
            return
        values = self.tree.item(selection[0], "values")
        if not messagebox.askyesno("Удаление", f"Удалить расход «{values[2]}»?"):
            return
        try:
            self.service.delete_expense(int(values[0]))
        except TrackerError as error:
            messagebox.showerror("Ошибка", str(error))
            return
        self.refresh()

    def on_export(self):
        """Сохраняю расходы в CSV."""
        path = filedialog.asksaveasfilename(
            title="Экспорт расходов",
            defaultextension=".csv",
            initialfile="expenses.csv",
            filetypes=[("CSV", "*.csv")],
        )
        if not path:
            return
        try:
            self.service.export_csv(path)
        except TrackerError as error:
            messagebox.showerror("Ошибка", str(error))
            return
        messagebox.showinfo("Экспорт", f"Файл сохранён:\n{path}")

    def show_help(self):
        """Окно справки: короткая памятка по вкладкам и кнопкам."""
        window = tk.Toplevel(self)
        window.title("Справка")
        window.geometry("540x460")
        window.configure(bg=CARD)
        window.transient(self)
        window.resizable(False, False)

        tk.Label(window, text="Как работать с трекером", bg=CARD,
                 fg=HEADER_TEXT, font=("Segoe UI Semibold", 16)).pack(
            anchor="w", padx=22, pady=(18, 2))
        tk.Label(window, text="короткая памятка по вкладкам", bg=CARD,
                 fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=22)

        text = (
            "Расходы. Заполните название, категорию, сумму и дату, укажите "
            "место покупки и способ оплаты, затем нажмите «Записать». Сумма "
            "принимается и с запятой, и с точкой.\n\n"
            "Поиск и фильтр. Строка поиска ищет по названию, список категорий "
            "ограничивает выдачу. Кнопка «Сбросить» возвращает полный список.\n\n"
            "Статистика. Сверху три карточки: сумма, число записей и средний "
            "расход. Ниже график за семь дней и разбивка по категориям.\n\n"
            "Журнал. Здесь видно, что и когда добавляли или удаляли. Кнопка "
            "«Экспорт в CSV» сохраняет весь каталог в файл вместе с местом "
            "и способом оплаты.\n\n"
            "Записи лежат в базе SQLite, поэтому после закрытия окна они "
            "остаются на месте."
        )
        tk.Label(window, text=text, bg=CARD, fg=INK, justify="left",
                 wraplength=480, font=("Segoe UI", 10)).pack(
            anchor="w", padx=22, pady=(12, 0))

        tk.Button(window, text="Понятно", command=window.destroy, bg=ACCENT,
                  fg="white", activebackground=PRIMARY_ACTIVE,
                  activeforeground="white", relief="flat", bd=0,
                  cursor="hand2", font=("Segoe UI Semibold", 10),
                  padx=22, pady=8).pack(side="bottom", pady=16)

    def show_about(self):
        """Показываю окно о программе."""
        messagebox.showinfo(
            "О программе",
            "Кошелёк — финансовый трекер расходов\n"
            "Лабораторная работа № 3, вариант 8\n"
            "Дутикова Ксения Дмитриевна, Б.ПИН.РИС-24.06",
        )
