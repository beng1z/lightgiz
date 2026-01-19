import json
import os
import logging
from typing import Any, Dict, List, Tuple

from config import (
    SMOOTHING_FACTOR, BRIGHTNESS, SATURATION_BOOST, BLACK_THRESHOLD,
    WIZ_ENABLED, WIZ_IP, WIZ_DYNAMIC_BRIGHTNESS, WIZ_BRIGHTNESS_MULTIPLIER,
    WIZ_MIN_BRIGHTNESS, WIZ_MAX_BRIGHTNESS, WIZ_STATIC_BRIGHTNESS
)

logger = logging.getLogger(__name__)


# Mode constants
MODE_OFF = 'off'
MODE_STATIC = 'static'
MODE_AMBILIGHT = 'ambilight'
MODE_AUDIO = 'audio'
MODE_EFFECT = 'effect'

# Audio mode constants
AUDIO_MODE_BASS = 'bass'
AUDIO_MODE_SPECTRUM = 'spectrum'
AUDIO_MODE_ADAPTIVE = 'adaptive'
AUDIO_MODE_STROBE = 'strobe'
AUDIO_MODE_COLOR_FADE = 'color_fade'
AUDIO_MODE_VU_METER = 'vu_meter'
AUDIO_MODE_RAINBOW_REACT = 'rainbow_react'
AUDIO_MODE_DUAL_COLOR = 'dual_color'
AUDIO_MODE_FREQ_SPLIT = 'freq_split'

# Audio source constants
AUDIO_SOURCE_MONITOR = 'monitor'
AUDIO_SOURCE_MICROPHONE = 'microphone'

# Effect constants
EFFECT_RAINBOW = 'rainbow'
EFFECT_BREATHING = 'breathing'
EFFECT_PULSE = 'pulse'

# Preset color schemes: (name, keyboard_zones[4], wiz_color)
COLOR_PRESETS = {
    'rainbow': ('Gökkuşağı', [(255, 0, 0), (255, 255, 0), (0, 0, 255), (128, 0, 255)], (255, 0, 0)),
    'fire': ('Ateş', [(255, 0, 0), (255, 100, 0), (255, 200, 0), (255, 50, 0)], (255, 100, 0)),
    'ocean': ('Okyanus', [(0, 255, 255), (0, 100, 255), (128, 0, 255), (0, 150, 255)], (0, 100, 255)),
    'forest': ('Orman', [(0, 255, 0), (0, 255, 200), (0, 200, 50), (100, 255, 0)], (0, 255, 100)),
    'sunset': ('Gün Batımı', [(128, 0, 255), (255, 50, 150), (255, 100, 0), (255, 200, 0)], (255, 50, 150)),
    'white': ('Saf Beyaz', [(255, 255, 255), (255, 255, 255), (255, 255, 255), (255, 255, 255)], (255, 255, 255)),
}


class ConfigManager:
    """
    Manages application configuration.
    Changes are applied immediately but only saved to file on explicit save_config() call.
    """
    
    DEFAULT_CONFIG = {
        # General
        'mode': MODE_OFF,
        
        # Keyboard settings
        'keyboard_enabled': True,
        'keyboard_brightness': 1.0,
        'static_colors_keyboard': [(255, 255, 255), (255, 255, 255), (255, 255, 255), (255, 255, 255)],
        
        # Wiz bulb settings
        'wiz_enabled': WIZ_ENABLED,
        'wiz_ip': WIZ_IP,
        'static_color_wiz': (255, 255, 255),
        'wiz_dynamic_brightness': WIZ_DYNAMIC_BRIGHTNESS,
        'wiz_brightness_multiplier': WIZ_BRIGHTNESS_MULTIPLIER,
        'wiz_min_brightness': WIZ_MIN_BRIGHTNESS,
        'wiz_max_brightness': WIZ_MAX_BRIGHTNESS,
        'wiz_static_brightness': WIZ_STATIC_BRIGHTNESS,
        
        # Ambilight settings
        'smoothing': SMOOTHING_FACTOR,
        'brightness': BRIGHTNESS,
        'saturation_boost': SATURATION_BOOST,
        'black_threshold': BLACK_THRESHOLD,
        
        # Audio reactive settings
        'audio_mode': AUDIO_MODE_SPECTRUM,
        'audio_sensitivity': 1.0,
        'audio_min_brightness_keyboard': 0.1,
        'audio_max_brightness_keyboard': 1.0,
        'audio_brightness_multiplier_keyboard': 1.0,
        'audio_min_brightness_wiz': 0.1,
        'audio_max_brightness_wiz': 1.0,
        'audio_brightness_multiplier_wiz': 1.0,
        'audio_device': None,  # None = auto-detect
        'audio_source_type': AUDIO_SOURCE_MONITOR, # 'monitor' or 'microphone'
        
        # Advanced audio settings
        'audio_beat_threshold': 1.5,      # Beat detection sensitivity (0.5-3.0)
        'audio_smoothing': 0.3,           # Color smoothing factor (0.1-0.9)
        'audio_reaction_speed': 'medium', # 'slow', 'medium', 'fast'
        'audio_fade_speed': 0.15,         # Fade/decay speed
        
        # Bass Pulse mode settings
        'audio_bass_color': (255, 0, 0),       # Base color for bass pulse
        'audio_bass_use_beat_flash': True,    # Flash on beat
        'audio_bass_intensity': 1.0,          # Pulse intensity multiplier
        
        # Spectrum mode settings
        'audio_spectrum_bass_color': (255, 50, 0),      # Bass zone color
        'audio_spectrum_lowmid_color': (255, 200, 0),   # Low-mid zone color
        'audio_spectrum_midhigh_color': (0, 200, 255),  # Mid-high zone color
        'audio_spectrum_high_color': (150, 0, 255),     # High zone color
        'audio_spectrum_style': 'zones',               # 'zones' or 'gradient'
        
        # Adaptive mode settings
        'audio_adaptive_cool_color': (0, 100, 255),    # Cool/low energy color
        'audio_adaptive_warm_color': (255, 50, 0),     # Warm/high energy color
        'audio_adaptive_beat_flash': True,             # Flash on beat
        'audio_adaptive_color_range': 1.0,             # Color range (0.5-1.5)
        
        # Strobe mode settings
        'audio_strobe_color': (255, 255, 255),
        'audio_strobe_duration': 0.08,    # Flash duration in seconds
        'audio_strobe_cooldown': 0.1,     # Minimum time between flashes
        
        # Color Fade mode settings
        'audio_color_fade_start': (0, 0, 255),
        'audio_color_fade_end': (255, 0, 0),
        'audio_color_fade_mode': 'energy', # 'energy' or 'beat'
        
        # VU Meter mode settings
        'audio_vu_direction': 'left',     # 'left', 'right', 'center'
        'audio_vu_color_low': (0, 255, 0),
        'audio_vu_color_mid': (255, 255, 0),
        'audio_vu_color_high': (255, 0, 0),
        
        # Rainbow React mode settings
        'audio_rainbow_speed': 1.0,       # Rainbow rotation speed
        'audio_rainbow_energy_response': 0.5, # How much energy affects brightness
        
        # Dual Color mode settings
        'audio_dual_color_1': (255, 0, 0),
        'audio_dual_color_2': (0, 0, 255),
        'audio_dual_switch_mode': 'beat', # 'beat' or 'smooth'
        
        # Frequency Split mode settings
        'audio_freq_bass_color': (255, 50, 0),
        'audio_freq_treble_color': (0, 200, 255),
        'audio_freq_bass_zones': 2,       # How many zones for bass (1-3)
        'audio_freq_mix_mode': 'split',   # 'split' or 'blend'
        
        # Effect settings
        'effect_type': EFFECT_RAINBOW,
        'effect_speed': 1.0,
        'effect_color': (255, 0, 0),
        
        # Tray icon customization
        'tray_icon_style': 'bulb',     # 'bulb', 'circle', 'square'
        'tray_icon_color': 'auto',     # 'auto' or (R, G, B) tuple
        'tray_icon_size': 64,          # 32, 48, 64
        'tray_icon_show_mode_color': True,  # Show mode-based background color
        
        # User-defined color schemas
        'user_schemas': {},  # {name: {'keyboard_colors': [...], 'wiz_color': (...)}}
    }

    def __init__(self, config_file: str = "config.json"):
        self.config_file = config_file
        self._saved_config: Dict[str, Any] = self.DEFAULT_CONFIG.copy()
        self.config: Dict[str, Any] = self.DEFAULT_CONFIG.copy()
        self._dirty = False
        self._listeners = []
        self.load_config()

    def add_listener(self, callback):
        """Add a listener callback(key, value) that is called on config changes."""
        if callback not in self._listeners:
            self._listeners.append(callback)

    def remove_listener(self, callback):
        """Remove a listener."""
        if callback in self._listeners:
            self._listeners.remove(callback)

    def _notify_listeners(self, key: str, value: Any):
        """Notify all listeners of a change."""
        for listener in self._listeners:
            try:
                listener(key, value)
            except Exception as e:
                logger.error(f"Error in config listener: {e}")

    def load_config(self):
        """Load configuration from file, or use defaults if file doesn't exist."""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r') as f:
                    saved_config = json.load(f)
                    # Convert lists to tuples where needed
                    saved_config = self._convert_lists_to_tuples(saved_config)
                    # Update defaults with saved values
                    self.config.update(saved_config)
                    self._saved_config = self.config.copy()
                logger.info(f"Configuration loaded from {self.config_file}")
            except Exception as e:
                logger.error(f"Failed to load configuration from {self.config_file}: {e}")
                logger.info("Using default configuration")
        else:
            logger.info("No configuration file found. Using defaults.")
            self.save_config()

    def _convert_lists_to_tuples(self, data: dict) -> dict:
        """Convert list values to tuples for color data."""
        result = data.copy()
        # Keys that contain single RGB color tuples
        color_keys = [
            'static_color_wiz', 'effect_color', 'tray_icon_color',
            'audio_strobe_color', 'audio_color_fade_start', 'audio_color_fade_end',
            'audio_vu_color_low', 'audio_vu_color_mid', 'audio_vu_color_high',
            'audio_dual_color_1', 'audio_dual_color_2',
            'audio_freq_bass_color', 'audio_freq_treble_color',
            'audio_bass_color',
            'audio_spectrum_bass_color', 'audio_spectrum_lowmid_color',
            'audio_spectrum_midhigh_color', 'audio_spectrum_high_color',
            'audio_adaptive_cool_color', 'audio_adaptive_warm_color'
        ]
        for key, value in result.items():
            if key in color_keys and isinstance(value, list):
                result[key] = tuple(value)
            elif key == 'static_colors_keyboard' and isinstance(value, list):
                result[key] = [tuple(c) if isinstance(c, list) else c for c in value]
            elif key == 'user_schemas' and isinstance(value, dict):
                # Convert user schema colors
                for schema_name, schema_data in value.items():
                    if 'keyboard_colors' in schema_data and isinstance(schema_data['keyboard_colors'], list):
                        schema_data['keyboard_colors'] = [tuple(c) if isinstance(c, list) else c for c in schema_data['keyboard_colors']]
                    if 'wiz_color' in schema_data and isinstance(schema_data['wiz_color'], list):
                        schema_data['wiz_color'] = tuple(schema_data['wiz_color'])
        return result

    def _convert_tuples_to_lists(self, data: dict) -> dict:
        """Convert tuple values to lists for JSON serialization."""
        result = data.copy()
        for key, value in result.items():
            if isinstance(value, tuple):
                result[key] = list(value)
            elif key == 'static_colors_keyboard' and isinstance(value, list):
                result[key] = [list(c) if isinstance(c, tuple) else c for c in value]
            elif key == 'user_schemas' and isinstance(value, dict):
                # Convert user schema colors for JSON
                converted_schemas = {}
                for schema_name, schema_data in value.items():
                    converted_schema = schema_data.copy()
                    if 'keyboard_colors' in converted_schema:
                        converted_schema['keyboard_colors'] = [list(c) if isinstance(c, tuple) else c for c in converted_schema['keyboard_colors']]
                    if 'wiz_color' in converted_schema and isinstance(converted_schema['wiz_color'], tuple):
                        converted_schema['wiz_color'] = list(converted_schema['wiz_color'])
                    converted_schemas[schema_name] = converted_schema
                result[key] = converted_schemas
        return result

    def save_config(self):
        """Save current configuration to file."""
        try:
            # Convert tuples to lists for JSON
            save_data = self._convert_tuples_to_lists(self.config)
            with open(self.config_file, 'w') as f:
                json.dump(save_data, f, indent=4)
            self._saved_config = self.config.copy()
            self._dirty = False
            logger.info(f"Configuration saved to {self.config_file}")
        except Exception as e:
            logger.error(f"Failed to save configuration to {self.config_file}: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value."""
        return self.config.get(key, default)

    def set(self, key: str, value: Any, auto_save: bool = False):
        """
        Set a configuration value.
        Changes are applied immediately but NOT saved to file unless auto_save=True.
        """
        self.config[key] = value
        self._dirty = True
        self._notify_listeners(key, value)
        if auto_save:
            self.save_config()

    def apply(self, key: str, value: Any):
        """
        Apply a configuration value without saving.
        Alias for set() with auto_save=False.
        """
        self.set(key, value, auto_save=False)

    def update(self, updates: Dict[str, Any], auto_save: bool = False):
        """Update multiple configuration values."""
        self.config.update(updates)
        self._dirty = True
        for key, value in updates.items():
            self._notify_listeners(key, value)
        if auto_save:
            self.save_config()

    def discard_changes(self):
        """Discard unsaved changes and revert to last saved state."""
        self.config = self._saved_config.copy()
        self._dirty = False
        logger.info("Unsaved changes discarded")

    def has_unsaved_changes(self) -> bool:
        """Check if there are unsaved changes."""
        return self._dirty

    def apply_preset(self, preset_name: str):
        """Apply a color preset."""
        if preset_name in COLOR_PRESETS:
            name, keyboard_colors, wiz_color = COLOR_PRESETS[preset_name]
            self.set('static_colors_keyboard', keyboard_colors)
            self.set('static_color_wiz', wiz_color)
            logger.info(f"Applied preset: {name}")
        else:
            logger.warning(f"Unknown preset: {preset_name}")

    def get_preset_names(self) -> List[str]:
        """Get list of available preset names."""
        return list(COLOR_PRESETS.keys())

    def get_preset_display_name(self, preset_name: str) -> str:
        """Get display name for a preset."""
        if preset_name in COLOR_PRESETS:
            return COLOR_PRESETS[preset_name][0]
        return preset_name

    # =========================================================================
    # User Schema Management
    # =========================================================================

    def get_user_schemas(self) -> dict:
        """Get all user-defined schemas."""
        return self.config.get('user_schemas', {})

    def save_user_schema(self, name: str, keyboard_colors: list, wiz_color: tuple) -> bool:
        """
        Save a new user schema or update existing one.
        
        Args:
            name: Schema display name
            keyboard_colors: List of 4 RGB tuples for keyboard zones
            wiz_color: RGB tuple for Wiz bulb
        
        Returns:
            True if saved successfully
        """
        try:
            schemas = self.get_user_schemas().copy()
            schemas[name] = {
                'keyboard_colors': keyboard_colors,
                'wiz_color': wiz_color
            }
            self.set('user_schemas', schemas)
            logger.info(f"User schema saved: {name}")
            return True
        except Exception as e:
            logger.error(f"Failed to save user schema '{name}': {e}")
            return False

    def delete_user_schema(self, name: str) -> bool:
        """
        Delete a user schema.
        
        Args:
            name: Schema name to delete
        
        Returns:
            True if deleted successfully
        """
        try:
            schemas = self.get_user_schemas().copy()
            if name in schemas:
                del schemas[name]
                self.set('user_schemas', schemas)
                logger.info(f"User schema deleted: {name}")
                return True
            else:
                logger.warning(f"User schema not found: {name}")
                return False
        except Exception as e:
            logger.error(f"Failed to delete user schema '{name}': {e}")
            return False

    def apply_user_schema(self, name: str) -> bool:
        """
        Apply a user schema.
        
        Args:
            name: Schema name to apply
        
        Returns:
            True if applied successfully
        """
        schemas = self.get_user_schemas()
        if name in schemas:
            schema = schemas[name]
            self.set('static_colors_keyboard', schema['keyboard_colors'])
            self.set('static_color_wiz', schema['wiz_color'])
            logger.info(f"Applied user schema: {name}")
            return True
        else:
            logger.warning(f"User schema not found: {name}")
            return False

    def get_user_schema_names(self) -> list:
        """Get list of user schema names."""
        return list(self.get_user_schemas().keys())
