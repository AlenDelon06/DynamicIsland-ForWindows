"""
Константы проекта Dynamic Island.
Стиль: чёрная поверхность, iOS-подобные акценты, squircle, анимации.
"""

# --------------------------------------------------------------------------- #
#  Размеры острова
# --------------------------------------------------------------------------- #
COLLAPSED_WIDTH = 220
COLLAPSED_HEIGHT = 42

EXPANDED_WIDTH = 440
EXPANDED_HEIGHT = 180

CORNER_RADIUS = 24
TOP_OFFSET = 12

SQUIRCLE_EXPONENT = 5.0

# --------------------------------------------------------------------------- #
#  Поверхность (чёрная)
# --------------------------------------------------------------------------- #
SURFACE_COLOR = (0, 0, 0, 255)
SURFACE_BORDER_COLOR = (255, 255, 255, 25)
SURFACE_BORDER_WIDTH = 0.0

# --------------------------------------------------------------------------- #
#  Анимация (пружина)
# --------------------------------------------------------------------------- #
ANIMATION_DURATION = 380
ANIMATION_EASING = "OutCubic"

SPRING_ENABLED = True
SPRING_STIFFNESS = 220.0
SPRING_DAMPING = 22.0
SPRING_MASS = 1.0
SPRING_TICK_INTERVAL = 16
SPRING_EPSILON_POS = 0.001
SPRING_EPSILON_VEL = 0.01

# --------------------------------------------------------------------------- #
#  Анимация (UI: press / stagger / hover / pulse / notify)
# --------------------------------------------------------------------------- #
ANIM_TICK_INTERVAL = 16
PRESS_SCALE_MIN = 0.90
PRESS_DURATION_MS = 140
PRESS_DARKEN_ALPHA = 20
STAGGER_DELAY_MS = 35
STAGGER_DURATION_MS = 220
STAGGER_SLIDE_PX = 6.0
HOVER_LERP_MS = 120
MENU_HOVER_SCALE = 1.05
PLAY_PULSE_SCALE = 1.05
PLAY_PULSE_PERIOD_MS = 2000
NOTIFY_SLIDE_PX = 8.0
NOTIFY_SCALE_FROM = 0.96

# --------------------------------------------------------------------------- #
#  Базовые цвета (iOS dark)
# --------------------------------------------------------------------------- #
TEXT_COLOR = (255, 255, 255)
TEXT_SECONDARY = (160, 160, 170)
TEXT_TERTIARY = (110, 110, 120)
ACCENT_COLOR = (10, 132, 255)
ACCENT_GREEN = (48, 209, 88)
ACCENT_RED = (255, 69, 58)
ACCENT_ORANGE = (255, 159, 10)
FILL_PRIMARY = (28, 28, 30)
FILL_SECONDARY = (44, 44, 46)
SEPARATOR = (56, 56, 58)

# --------------------------------------------------------------------------- #
#  Пульсирующая точка
# --------------------------------------------------------------------------- #
PULSE_ENABLED = True
PULSE_RADIUS = 3.5
PULSE_RADIUS_AMPLITUDE = 1.0
PULSE_ALPHA_MIN = 120
PULSE_ALPHA_MAX = 255
PULSE_PERIOD_MS = 1600
PULSE_TICK_INTERVAL = 33
PULSE_COLOR = ACCENT_GREEN
PULSE_LEFT_MARGIN = 18
PULSE_CLOCK_GAP = 14

# --------------------------------------------------------------------------- #
#  Часы (свёрнутое состояние)
# --------------------------------------------------------------------------- #
CLOCK_FORMAT = "HH:mm"
CLOCK_FONT_FAMILY = "Segoe UI"
CLOCK_FONT_SIZE = 14
CLOCK_FONT_WEIGHT = "DemiBold"
CLOCK_TEXT_COLOR = TEXT_COLOR
CLOCK_TICK_INTERVAL = 1000
CLOCK_OFFSET_X = -20

# --------------------------------------------------------------------------- #
#  Панель развёрнутого состояния
# --------------------------------------------------------------------------- #
PANEL_CLOCK_FONT_SIZE = 34
PANEL_CLOCK_FONT_WEIGHT = "Bold"
PANEL_DATE_FONT_SIZE = 12
PANEL_DATE_FONT_WEIGHT = "Normal"
PANEL_DATE_FORMAT = "ddd, d MMMM"
PANEL_TEXT_COLOR = TEXT_COLOR
PANEL_SECONDARY_COLOR = TEXT_SECONDARY

PANEL_PADDING_TOP = 14
PANEL_PADDING_BOTTOM = 14
PANEL_CLOCK_DATE_GAP = 4
PANEL_DATE_BARS_GAP = 12

BAR_HEIGHT = 4.0
BAR_RADIUS = 2.0
BAR_WIDTH_RATIO = 0.72
BAR_BG_COLOR = (255, 255, 255, 30)
BAR_FILL_COLOR = ACCENT_COLOR
BAR_LABEL_FONT_SIZE = 9
BAR_LABEL_COLOR = TEXT_SECONDARY
BAR_ROW_GAP = 6
BAR_LABEL_WIDTH = 36
BAR_PERCENT_WIDTH = 40
PANEL_REFRESH_INTERVAL = 1000

# --------------------------------------------------------------------------- #
#  Hover (едва заметная белая подсветка)
# --------------------------------------------------------------------------- #
HOVER_ENABLED = True
HOVER_MAX_ALPHA = 14
HOVER_ANIMATION_DURATION = 180
HOVER_COLOR = (255, 255, 255)

# --------------------------------------------------------------------------- #
#  Уведомления
# --------------------------------------------------------------------------- #
NOTIFICATION_FONT_SIZE = 14
NOTIFICATION_FONT_WEIGHT = "DemiBold"
NOTIFICATION_TEXT_COLOR = TEXT_COLOR
NOTIFICATION_PADDING = 16
NOTIFICATION_DEFAULT_DURATION = 3000
NOTIFICATION_FADE_DURATION = 220
NOTIFICATION_EXPAND_DURATION = 300

# --------------------------------------------------------------------------- #
#  Системный трей
# --------------------------------------------------------------------------- #
TRAY_ICON_SIZE = 32
TRAY_ICON_COLOR = TEXT_COLOR
TRAY_ICON_BG = (0, 0, 0, 255)
TRAY_TOOLTIP = "Dynamic Island"

# --------------------------------------------------------------------------- #
#  Горячие клавиши
# --------------------------------------------------------------------------- #
HOTKEY_ENABLED = True
HOTKEY_TOGGLE = "ctrl+alt+d"

# --------------------------------------------------------------------------- #
#  Кнопки меню/назад
# --------------------------------------------------------------------------- #
MENU_BUTTON_SIZE = 24
MENU_BUTTON_MARGIN = 10
MENU_BUTTON_COLOR = TEXT_COLOR
MENU_BUTTON_BG = (255, 255, 255, 24)
MENU_BUTTON_RADIUS = 12

# --------------------------------------------------------------------------- #
#  Меню приложений
# --------------------------------------------------------------------------- #
MENU_ENABLED = True
MENU_ICON_SIZE = 52
MENU_ICON_GAP = 16
MENU_ICON_RADIUS = 14
MENU_LABEL_FONT_SIZE = 10
MENU_LABEL_COLOR = TEXT_COLOR
MENU_LABEL_GAP = 5

APP_MEDIA_BG = (220, 50, 60)
APP_MEDIA_FG = (255, 255, 255)
APP_PLACEHOLDER1_BG = (70, 130, 200)
APP_PLACEHOLDER1_FG = (255, 255, 255)
APP_PLACEHOLDER2_BG = (120, 180, 90)
APP_PLACEHOLDER2_FG = (255, 255, 255)

# --------------------------------------------------------------------------- #
#  Заглушки
# --------------------------------------------------------------------------- #
PLACEHOLDER_ICON_SIZE = 64
PLACEHOLDER_ICON_RADIUS = 16
PLACEHOLDER_TITLE = "Скоро"
PLACEHOLDER_TITLE_FONT_SIZE = 16
PLACEHOLDER_TITLE_COLOR = TEXT_COLOR
PLACEHOLDER_SUBTITLE = "Приложение в разработке"
PLACEHOLDER_SUBTITLE_FONT_SIZE = 10
PLACEHOLDER_SUBTITLE_COLOR = TEXT_SECONDARY
PLACEHOLDER_TITLE_GAP = 8
PLACEHOLDER_SUBTITLE_GAP = 4

# --------------------------------------------------------------------------- #
#  Медиаплеер
# --------------------------------------------------------------------------- #
MEDIA_COVER_SIZE = 72
MEDIA_COVER_RADIUS = 14
MEDIA_COVER_GAP = 14

MEDIA_TITLE_FONT_SIZE = 13
MEDIA_TITLE_FONT_WEIGHT = "DemiBold"
MEDIA_TITLE_COLOR = TEXT_COLOR

MEDIA_ARTIST_FONT_SIZE = 10
MEDIA_ARTIST_FONT_WEIGHT = "Normal"
MEDIA_ARTIST_COLOR = TEXT_SECONDARY
MEDIA_TITLE_ARTIST_GAP = 4

MEDIA_BAR_HEIGHT = 3.0
MEDIA_BAR_RADIUS = 1.5
MEDIA_BAR_BG_COLOR = (255, 255, 255, 30)
MEDIA_BAR_FILL_COLOR = TEXT_COLOR
MEDIA_TIME_FONT_SIZE = 8
MEDIA_TIME_COLOR = TEXT_SECONDARY
MEDIA_BAR_TIME_GAP = 4

MEDIA_BUTTON_SIZE = 30
MEDIA_BUTTON_GAP = 14
MEDIA_BUTTON_COLOR = TEXT_COLOR
MEDIA_BUTTON_BG = (255, 255, 255, 20)
MEDIA_BUTTON_RADIUS = 15

MEDIA_TOP_PADDING = 10
MEDIA_BOTTOM_PADDING = 10

# --------------------------------------------------------------------------- #
#  Обложки
# --------------------------------------------------------------------------- #
COVER_WORKERS = 4
COVER_TIMEOUT = 10

COVER_FLIP_DURATION_MS = 260
COVER_FLIP_TICK_MS = 16
COVER_FLIP_ZOOM = 1.06
COVER_PREFETCH_ENABLED = True

# --------------------------------------------------------------------------- #
#  Воспроизведение
# --------------------------------------------------------------------------- #
PLAYER_VOLUME = 0.8
PLAYER_POSITION_INTERVAL = 200

# --------------------------------------------------------------------------- #
#  Поиск
# --------------------------------------------------------------------------- #
SEARCH_INPUT_HEIGHT = 26
SEARCH_INPUT_RADIUS = 13
SEARCH_INPUT_BG = (44, 44, 46)
SEARCH_INPUT_MARGIN = 48
SEARCH_INPUT_RIGHT_MARGIN = 18
SEARCH_INPUT_FONT_SIZE = 11
SEARCH_INPUT_COLOR = TEXT_COLOR
SEARCH_INPUT_PLACEHOLDER = "Поиск трека..."
SEARCH_INPUT_PLACEHOLDER_COLOR = TEXT_TERTIARY
SEARCH_CURSOR_COLOR = ACCENT_COLOR
SEARCH_CURSOR_WIDTH = 1.5
SEARCH_CURSOR_BLINK_MS = 500

SEARCH_RESULT_ROW_HEIGHT = 24
SEARCH_RESULT_FONT_SIZE = 10
SEARCH_RESULT_COLOR = TEXT_COLOR
SEARCH_RESULT_HOVER_BG = (44, 44, 46)
SEARCH_RESULT_SEPARATOR = SEPARATOR
SEARCH_RESULTS_TOP_GAP = 6
SEARCH_RESULTS_MAX = 8
SEARCH_DEBOUNCE_MS = 400

# --------------------------------------------------------------------------- #
#  Скачивание
# --------------------------------------------------------------------------- #
DOWNLOAD_TIMEOUT = 20
DOWNLOAD_CHUNK_SIZE = 65536

# --------------------------------------------------------------------------- #
#  Моя волна
# --------------------------------------------------------------------------- #
WAVE_ENABLED = True
WAVE_SEED = "user:onyourwave"
WAVE_BATCH_SIZE = 15
WAVE_FEEDBACK_ENABLED = True
WAVE_PREFETCH_THRESHOLD = 1

# --------------------------------------------------------------------------- #
#  DownloadManager
# --------------------------------------------------------------------------- #
DOWNLOAD_WORKERS = 2
DOWNLOAD_KEEP_PREV = 2

# --------------------------------------------------------------------------- #
#  Автопереход
# --------------------------------------------------------------------------- #
AUTO_NEXT_ENABLED = True
AUTO_NEXT_THRESHOLD = 0.5

# --------------------------------------------------------------------------- #
#  Свёрнутый медиа-индикатор: обложка вместо точки + эквалайзер
# --------------------------------------------------------------------------- #
COMPACT_COVER_SIZE = 26
COMPACT_COVER_RADIUS = 7

EQ_BARS = 6
EQ_BAR_WIDTH = 2.5
EQ_BAR_GAP = 2.0
EQ_BAR_MIN_H = 3.0
EQ_BAR_MAX_H = 15.0
EQ_BAR_RADIUS = 1.25
EQ_RIGHT_MARGIN = 12
EQ_COLOR = TEXT_COLOR
EQ_PERIOD_MS = 1100
EQ_TICK_INTERVAL = 33

# --------------------------------------------------------------------------- #
#  Погода (Рязань)
# --------------------------------------------------------------------------- #
WEATHER_ENABLED = True
WEATHER_LAT = 54.6269
WEATHER_LON = 39.6916
WEATHER_CITY = "Рязань"
WEATHER_REFRESH_MS = 30 * 60 * 1000
WEATHER_TIMEOUT = 10
WEATHER_TICK_MS = 16

WEATHER_RIGHT_MARGIN = 50
WEATHER_ICON_SIZE = 24
WEATHER_TEMP_FONT_SIZE = 12
WEATHER_TEMP_COLOR = TEXT_COLOR
WEATHER_ICON_COLOR = TEXT_COLOR

# --------------------------------------------------------------------------- #
#  Дополнительные анимации
# --------------------------------------------------------------------------- #
SURFACE_BREATH_ENABLED = True
SURFACE_BREATH_PERIOD_MS = 5000
SURFACE_BREATH_ALPHA_MIN = 60
SURFACE_BREATH_ALPHA_MAX = 110

SURFACE_ACCENT_BORDER_ALPHA = 170
SURFACE_ACCENT_BORDER_WIDTH = 0.9

COMPACT_COVER_HOVER_SCALE = 1.08
COMPACT_COVER_HOVER_MS = 140

SCREEN_FADE_MS = 220
SCREEN_FADE_SLIDE_PX = 6.0

WEATHER_ICON_ANIM_ENABLED = True
WEATHER_ICON_TICK_MS = 33

WEATHER_SUN_ROT_PERIOD_MS = 20000
WEATHER_RAIN_PERIOD_MS = 1200
WEATHER_SNOW_ROT_PERIOD_MS = 8000
WEATHER_FOG_PERIOD_MS = 4000
WEATHER_TEMP_ROLL_MS = 220

# --------------------------------------------------------------------------- #
#  Экран погоды (app2)
# --------------------------------------------------------------------------- #
WEATHER_APP_ENABLED = True
WEATHER_APP_TITLE = "Погода"
WEATHER_APP_CITY = "Рязань"

WEATHER_APP_WIDTH = 440
WEATHER_APP_HEIGHT = 415

WEATHER_APP_TEXT = TEXT_COLOR
WEATHER_APP_SECONDARY = TEXT_SECONDARY
WEATHER_APP_ACCENT = ACCENT_COLOR
WEATHER_APP_CARD_TOP = (28, 28, 30)
WEATHER_APP_CARD_BOTTOM = (44, 44, 48)
WEATHER_APP_CARD_RADIUS = 12

WEATHER_APP_PADDING = 16
WEATHER_APP_ROW_GAP = 8

WEATHER_COLOR_HUMIDITY = (80, 170, 255)
WEATHER_COLOR_APPARENT = (255, 159, 10)
WEATHER_COLOR_PRESSURE = (175, 130, 255)
WEATHER_COLOR_WIND = (64, 224, 208)
WEATHER_COLOR_SUNRISE = (255, 179, 71)
WEATHER_COLOR_SUNSET = (255, 99, 132)

WEATHER_APP_ICON_SIZE = 90

WEATHER_APP_OPEN_MS = 260
WEATHER_APP_CLOSE_MS = 220
WEATHER_APP_STAGGER_DELAY = 0.06
WEATHER_APP_STAGGER_SPAN = 0.35
WEATHER_APP_SLIDE_PX = 10.0
WEATHER_APP_ICON_SCALE_FROM = 0.70

# --------------------------------------------------------------------------- #
#  Фон weather_app: цвет по погоде + времени суток
# --------------------------------------------------------------------------- #
WEATHER_BG_BY_CODE = {
    0:  ((255, 200, 100), (255, 140, 60)),
    1:  ((250, 190, 120), (200, 140, 90)),
    2:  ((180, 190, 210), (120, 130, 160)),
    3:  ((140, 150, 170), (90, 100, 120)),
    45: ((170, 180, 195), (110, 120, 135)),
    48: ((170, 180, 195), (110, 120, 135)),
    51: ((120, 150, 190), (70, 90, 130)),
    53: ((120, 150, 190), (70, 90, 130)),
    55: ((120, 150, 190), (70, 90, 130)),
    61: ((90, 130, 180),  (50, 80, 130)),
    63: ((90, 130, 180),  (50, 80, 130)),
    65: ((70, 100, 150),  (40, 60, 110)),
    71: ((200, 220, 240), (150, 180, 210)),
    73: ((200, 220, 240), (150, 180, 210)),
    75: ((180, 200, 230), (130, 160, 200)),
    80: ((80, 120, 170),  (50, 70, 120)),
    81: ((80, 120, 170),  (50, 70, 120)),
    82: ((60, 100, 150),  (40, 60, 100)),
    95: ((80, 70, 120),   (50, 40, 90)),
    96: ((80, 70, 120),   (50, 40, 90)),
    99: ((80, 70, 120),   (50, 40, 90)),
}

WEATHER_BG_TIME = {
    "morning": (1.05, 1.0, 0.95),
    "day":     (1.0, 1.0, 1.0),
    "evening": (1.05, 0.9, 0.85),
    "night":   (0.45, 0.5, 0.75),
}

WEATHER_BG_NIGHT_START = 21
WEATHER_BG_MORNING_START = 5
WEATHER_BG_DAY_START = 11
WEATHER_BG_EVENING_START = 18

WEATHER_BG_LERP = 0.04

# --------------------------------------------------------------------------- #
#  Экран «Мне нравится»
# --------------------------------------------------------------------------- #
LIKED_ROW_HEIGHT = 36
LIKED_COVER_SIZE = 28
LIKED_HEART_COLOR = (255, 69, 58)

LIKED_CACHE_FILE = "liked_tracks.json"
LIKED_COVERS_DIR = "covers"
LIKED_CACHE_TTL_MS = 30 * 60 * 1000
LIKED_BATCH_SIZE = 50
LIKED_BATCH_PAUSE = 0.5
LIKED_COVER_TIMEOUT = 10

LIKED_APP_HEIGHT = 360
LIKED_SCROLL_STEP = 3

# --------------------------------------------------------------------------- #
#  Медиаплеер: размытая обложка + дыхание + экран now_playing
# --------------------------------------------------------------------------- #
MEDIA_BG_COVER_BLUR_ALPHA = 55
MEDIA_BG_COVER_PAD = 10
MEDIA_BG_COVER_LERP = 0.06

MEDIA_BREATH_SCALE = 0.012
MEDIA_BREATH_BPM = 120.0

NOW_PLAYING_HEIGHT = 415

# --------------------------------------------------------------------------- #
#  Экран «Приложения» (app1)
# --------------------------------------------------------------------------- #
APP1_HEIGHT = 480

# --------------------------------------------------------------------------- #
#  ТЗ №1: saved_music / play_counts / bass_cache
# --------------------------------------------------------------------------- #
SAVED_THRESHOLD = 5                       # прослушиваний для сохранения mp3

SAVED_MUSIC_DIR = "saved_music"           # папка с mp3 (относительно _ROOT)
BASS_CACHE_DIR = "bass_cache"             # папка с bass_curve/{id}.json
PLAY_COUNTS_FILE = "play_counts.json"     # счётчик прослушиваний
SAVED_MUSIC_JSON = "saved_music.json"     # список скачанных треков
BASS_CACHE_JSON = "bass_cache.json"       # список треков с готовым bass_curve

# На будущее — перенос на отдельный диск. Если None — используется _ROOT.
MUSIC_STORAGE_DIR = None                  # например, "D:/IslandMusic"

# BassAnalyzer
BASS_ANALYZE_SR = 22050                   # sample rate для анализа (моно)
BASS_ANALYZE_WINDOW_MS = 50               # окно анализа (мс)
BASS_ANALYZE_LO_HZ = 20.0                 # нижняя граница баса
BASS_ANALYZE_HI_HZ = 500.0                # верхняя граница баса
BASS_ANALYZE_NORM = 50.0                 # нормализация rms → 0..1
BASS_ANALYZE_NOISE_FLOOR = 8.0           # порог шума (rms ниже — 0.0)

# Party fallback на BPM (если bass_curve нет)
PARTY_BPM = 120.0
PARTY_BPM_DT = 0.08                       # 12.5 FPS

# Предзагрузка при старте
PRELOAD_ON_START = True
PRELOAD_BATCH_SIZE = 50                   # сколько треков в первой пачке
PRELOAD_PRIORITY_FIRST = 3                # сколько первых треков качать приоритетно


