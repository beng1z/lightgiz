"""
Configuration settings for Lightgiz
"""

# Screen capture settings
CAPTURE_FPS = 30  # Target frames per second
CAPTURE_WIDTH = 320  # Downscaled width for performance
CAPTURE_HEIGHT = 180  # Downscaled height for performance

# Color extraction settings
NUM_ZONES = 4  # Number of keyboard zones (left, center-left, center-right, right)

# Smoothing settings (0.0 = no change, 1.0 = instant change)
# Lower values = smoother transitions
SMOOTHING_FACTOR = 0.15

# Brightness multiplier (0.0 - 1.0)
BRIGHTNESS = 1.0

# Minimum brightness (0-255) - colors below this will be boosted
# Set to 0 to disable
MIN_BRIGHTNESS = 20

# Black threshold (0-255) - if average color is below this, LED turns off
# Helps with dark content/movies
BLACK_THRESHOLD = 15

# Saturation boost (1.0 = normal, >1.0 = more vibrant)
SATURATION_BOOST = 1.2

# LED paths
LED_BASE_PATH = "/sys/class/leds"
LED_NAMES = [
    "rgb:kbd_backlight",
    "rgb:kbd_backlight_1",
    "rgb:kbd_backlight_2",
    "rgb:kbd_backlight_3",
]

# Update interval in seconds
UPDATE_INTERVAL = 1.0 / CAPTURE_FPS

# Wiz Smart Bulb Settings
WIZ_ENABLED = True
WIZ_IP = "192.168.1.19"

# Dynamic Brightness Settings (based on screen content luminance)
WIZ_DYNAMIC_BRIGHTNESS = True  # Enable/disable dynamic brightness
WIZ_BRIGHTNESS_MULTIPLIER = 0.2   # Brightness multiplier (0.5 = darker, 2.0 = brighter)
WIZ_MIN_BRIGHTNESS = 0  # Minimum brightness percentage (10-100)
WIZ_MAX_BRIGHTNESS = 100  # Maximum brightness percentage (10-100)
WIZ_STATIC_BRIGHTNESS = 80  # Static brightness when dynamic is disabled (10-100)
