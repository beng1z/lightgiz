#!/usr/bin/env python3
"""
Lightgiz - Ambient Lighting Daemon
Main entry point for the Lightgiz system
Supports multiple modes: Off, Static, Ambilight, Audio Reactive, Effects
"""

import signal
import sys
import time
import argparse
import logging
from typing import Optional, List, Tuple

from config import UPDATE_INTERVAL
from config_manager import (
    ConfigManager, 
    MODE_OFF, MODE_STATIC, MODE_AMBILIGHT, MODE_AUDIO, MODE_EFFECT,
    AUDIO_SOURCE_MONITOR
)
from keyboard_controller import KeyboardController
from wiz_controller import WizController, discover_first_bulb

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("lightgiz.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class LightgizDaemon:
    """Main daemon that ties everything together with multi-mode support"""
    
    def __init__(self, config_manager: ConfigManager, debug: bool = False):
        self.config_manager = config_manager
        self.debug = debug
        self._running = False
        
        # Device enable states
        self._keyboard_enabled = self.config_manager.get('keyboard_enabled', True)
        self._wiz_enabled = self.config_manager.get('wiz_enabled', True)
        
        # Components - lazy initialized
        self.keyboard_controller: Optional[KeyboardController] = None
        self.wiz_controller: Optional[WizController] = None
        self.screen_capture = None  # Lazy: only for ambilight
        self.color_extractor = None  # Lazy: only for ambilight
        self.audio_capture = None    # Lazy: only for audio mode
        self.effect_engine = None    # Lazy: only for effect mode
        
        # Listen for config changes
        self.config_manager.add_listener(self._on_config_changed)
    
    def _on_config_changed(self, key, value):
        """Handle dynamic config changes."""
        current_mode = self.config_manager.get('mode', MODE_OFF)
        
        # Audio settings
        if key == 'audio_source_type' and self.audio_capture:
            logger.info(f"🔄 Audio source changed to: {value}")
            self.audio_capture.set_source_type(value)
        elif self.audio_capture and key.startswith('audio_'):
            # Propagate audio settings changes
            self.audio_capture.update_settings(self.config_manager.config)
        
        # Static mode settings - apply immediately
        if current_mode == MODE_STATIC:
            if key in ['static_colors_keyboard', 'static_color_wiz', 
                       'keyboard_brightness', 'wiz_static_brightness']:
                logger.debug(f"Static setting changed: {key}")
                self._apply_static_colors()
        
        # Handle enable/disable toggles
        if key == 'keyboard_enabled':
            self._keyboard_enabled = value
            if not value and self.keyboard_controller:
                self.keyboard_controller.turn_off()
            elif value and current_mode == MODE_STATIC:
                self._apply_static_colors()
        
        if key == 'wiz_enabled':
            self._wiz_enabled = value
            if not value and self.wiz_controller:
                self.wiz_controller.turn_off()
            elif value and current_mode == MODE_STATIC:
                self._apply_static_colors()


    
    def start(self) -> bool:
        """Initialize core components (not mode-specific ones)"""
        logger.info("💡 Lightgiz starting...")
        
        # Initialize keyboard controller
        logger.info("  → Initializing keyboard controller...")
        self.keyboard_controller = KeyboardController()
        if not self.keyboard_controller.led_paths:
            logger.warning("  ⚠ No keyboard LEDs found (continuing anyway)")
        else:
            logger.info(f"  ✓ Found {len(self.keyboard_controller.led_paths)} LED zones")
        
        # Initialize Wiz controller if enabled - AUTO DISCOVER IP
        logger.info("  → Searching for Wiz bulb...")
        discovered_ip = discover_first_bulb(timeout=3.0)
        
        if discovered_ip:
            logger.info(f"  ✓ Wiz bulb found: {discovered_ip}")
            # Save to config
            self.config_manager.set('wiz_ip', discovered_ip)
            wiz_ip = discovered_ip
        else:
            # If discovery fails, try the IP from config
            wiz_ip = self.config_manager.get('wiz_ip')
            if wiz_ip:
                logger.warning(f"  ⚠ Discovery failed, trying config IP: {wiz_ip}")
            else:
                logger.warning("  ⚠ Wiz bulb not found and no IP in config")
        
        if wiz_ip:
            self.wiz_controller = WizController(wiz_ip)
            if self.wiz_controller.is_reachable():
                logger.info(f"  ✓ Wiz bulb connected: {wiz_ip}")
            else:
                logger.warning("  ⚠ Wiz bulb not responding (will keep trying)")
        
        self._running = True
        
        # Apply current mode
        current_mode = self.config_manager.get('mode', MODE_OFF)
        logger.info(f"  Mode: {current_mode}")
        
        if current_mode == MODE_STATIC:
            self._apply_static_colors()
        
        logger.info("✓ Lightgiz ready!")
        return True
    
    # =========================================================================
    # MODE MANAGEMENT
    # =========================================================================
    
    def set_mode(self, mode: str) -> bool:
        """
        Set the operating mode.
        
        Args:
            mode: MODE_OFF, MODE_STATIC, MODE_AMBILIGHT, MODE_AUDIO, MODE_EFFECT
        
        Returns:
            True if mode change was successful
        """
        old_mode = self.config_manager.get('mode', MODE_OFF)
        
        if old_mode == mode:
            return True
        
        logger.info(f"🔄 Mode change: {old_mode} → {mode}")
        
        # Stop old mode resources
        self._stop_mode_resources(old_mode)
        
        # Start new mode resources
        success = self._start_mode_resources(mode)
        
        if success:
            self.config_manager.set('mode', mode)
            
            if mode == MODE_OFF:
                self._turn_all_off()
            elif mode == MODE_STATIC:
                self._apply_static_colors()
        else:
            logger.error(f"Failed to start mode: {mode}")
            return False
        
        return True
    
    def _start_mode_resources(self, mode: str) -> bool:
        """Start resources needed for a specific mode."""
        if mode == MODE_AMBILIGHT:
            return self._start_screen_capture()
        elif mode == MODE_AUDIO:
            return self._start_audio_capture()
        elif mode == MODE_EFFECT:
            return self._start_effect_engine()
        return True
    
    def _stop_mode_resources(self, mode: str):
        """Stop resources for a specific mode."""
        if mode == MODE_AMBILIGHT and self.screen_capture:
            self.screen_capture.stop()
            self.screen_capture = None
            self.color_extractor = None
            logger.info("  → Screen capture stopped")
        
        elif mode == MODE_AUDIO and self.audio_capture:
            self.audio_capture.stop()
            self.audio_capture = None
            logger.info("  → Audio capture stopped")
    
    def _start_screen_capture(self) -> bool:
        """Start screen capture for ambilight mode."""
        if self.screen_capture:
            return True
        
        try:
            from screen_capture import ScreenCapturePortal
            from color_extractor import ColorExtractor
            
            logger.info("  → Starting screen capture (permission dialog may appear)...")
            
            # Create and start screen capture directly
            # The ScreenCapturePortal manages its own GLib mainloop for DBus
            self.screen_capture = ScreenCapturePortal()
            
            if not self.screen_capture.start():
                logger.error("  ✗ Failed to start screen capture!")
                self.screen_capture = None
                return False
            
            self.color_extractor = ColorExtractor()
            logger.info("  ✓ Screen capture ready")
            time.sleep(0.5)  # Wait for first frame
            return True
        except Exception as e:
            logger.error(f"Failed to start screen capture: {e}")
            self.screen_capture = None
            return False
    
    def _start_audio_capture(self) -> bool:
        """Start audio capture for audio reactive mode."""
        if self.audio_capture:
            return True
        
        try:
            from audio_capture import AudioCapture
            
            if not AudioCapture.is_available():
                logger.error("Audio capture not available. Install: pip install numpy sounddevice")
                return False
            
            logger.info("  → Starting audio capture...")
            self.audio_capture = AudioCapture(
                device=self.config_manager.get('audio_device'),
                sample_rate=44100,
                source_type=self.config_manager.get('audio_source_type', AUDIO_SOURCE_MONITOR)
            )
            # Apply initial settings
            self.audio_capture.update_settings(self.config_manager.config)

            
            if not self.audio_capture.start():
                logger.error("  ✗ Failed to start audio capture!")
                return False
            
            logger.info("  ✓ Audio capture ready")
            return True
        except Exception as e:
            logger.error(f"Failed to start audio capture: {e}")
            return False
    
    def _start_effect_engine(self) -> bool:
        """Start effect engine for animated effects."""
        if self.effect_engine:
            return True
        
        try:
            from effects import EffectEngine
            self.effect_engine = EffectEngine(num_zones=4)
            logger.info("  ✓ Effect engine ready")
            return True
        except Exception as e:
            logger.error(f"Failed to start effect engine: {e}")
            return False
    
    # =========================================================================
    # DEVICE CONTROL
    # =========================================================================
    
    def set_keyboard_enabled(self, enabled: bool):
        """Enable/disable keyboard backlight."""
        self._keyboard_enabled = enabled
        self.config_manager.set('keyboard_enabled', enabled)
        if not enabled and self.keyboard_controller:
            self.keyboard_controller.turn_off()
        logger.info(f"⌨️ Keyboard {'enabled' if enabled else 'disabled'}")
    
    def set_wiz_enabled(self, enabled: bool):
        """Enable/disable Wiz bulb."""
        self._wiz_enabled = enabled
        self.config_manager.set('wiz_enabled', enabled)
        if not enabled and self.wiz_controller:
            self.wiz_controller.turn_off()
        logger.info(f"💡 Wiz bulb {'enabled' if enabled else 'disabled'}")
    
    def _turn_all_off(self):
        """Turn off all lights."""
        if self.keyboard_controller:
            self.keyboard_controller.turn_off()
        if self.wiz_controller:
            self.wiz_controller.turn_off()
    
    def _apply_static_colors(self):
        """Apply static colors from config."""
        keyboard_colors = self.config_manager.get('static_colors_keyboard')
        wiz_color = self.config_manager.get('static_color_wiz')
        brightness = self.config_manager.get('keyboard_brightness', 1.0)
        
        if self._keyboard_enabled and self.keyboard_controller and keyboard_colors:
            self.keyboard_controller.set_all_colors(keyboard_colors, brightness=brightness)
        
        if self._wiz_enabled and self.wiz_controller and wiz_color:
            wiz_brightness = self.config_manager.get('wiz_static_brightness', 80)
            self.wiz_controller.set_rgb(*wiz_color, brightness=wiz_brightness)
    
    def set_static_color_all(self, color: Tuple[int, int, int]):
        """Set same color for all keyboard zones and wiz."""
        keyboard_colors = [color] * 4
        self.config_manager.set('static_colors_keyboard', keyboard_colors)
        self.config_manager.set('static_color_wiz', color)
        if self.config_manager.get('mode') == MODE_STATIC:
            self._apply_static_colors()
    
    def set_keyboard_zone_color(self, zone: int, color: Tuple[int, int, int]):
        """Set color for a specific keyboard zone."""
        colors = list(self.config_manager.get('static_colors_keyboard', [(255,255,255)]*4))
        if 0 <= zone < len(colors):
            colors[zone] = color
            self.config_manager.set('static_colors_keyboard', colors)
            if self.config_manager.get('mode') == MODE_STATIC:
                self._apply_static_colors()
    
    # =========================================================================
    # MAIN LOOP
    # =========================================================================
    
    def run(self):
        """Main loop - handles all modes."""
        while self._running:
            loop_start = time.time()
            
            mode = self.config_manager.get('mode', MODE_OFF)
            
            if mode == MODE_OFF:
                # Nothing to do, just wait
                time.sleep(0.1)
                continue
            
            elif mode == MODE_STATIC:
                # Static mode: colors are set, no continuous update needed
                # But we check for config changes
                time.sleep(0.1)
                continue
            
            elif mode == MODE_AMBILIGHT:
                self._run_ambilight_frame()
            
            elif mode == MODE_AUDIO:
                self._run_audio_frame()
            
            elif mode == MODE_EFFECT:
                self._run_effect_frame()
            
            # Maintain frame rate
            elapsed = time.time() - loop_start
            sleep_time = max(0, UPDATE_INTERVAL - elapsed)
            if sleep_time > 0:
                time.sleep(sleep_time)
    
    def _run_ambilight_frame(self):
        """Process one frame of ambilight mode."""
        if not self.screen_capture or not self.color_extractor:
            return
        
        frame = self.screen_capture.get_frame()
        if frame is None:
            return
        
        # Extract and smooth colors
        raw_colors = self.color_extractor.extract_zone_colors(frame)
        smoothing = self.config_manager.get('smoothing', 0.15)
        smoothed_colors = self.color_extractor.smooth_colors(raw_colors, smoothing)
        
        # Apply to keyboard
        if self._keyboard_enabled and self.keyboard_controller:
            brightness = self.config_manager.get('brightness', 1.0)
            self.keyboard_controller.set_all_colors(smoothed_colors, brightness=brightness)
        
        # Apply to Wiz
        if self._wiz_enabled and self.wiz_controller:
            self.wiz_controller.set_color_from_average(
                smoothed_colors,
                brightness=self.config_manager.get('wiz_static_brightness'),
                dynamic_brightness=self.config_manager.get('wiz_dynamic_brightness'),
                brightness_multiplier=self.config_manager.get('wiz_brightness_multiplier'),
                min_brightness=self.config_manager.get('wiz_min_brightness'),
                max_brightness=self.config_manager.get('wiz_max_brightness')
            )
    
    def _run_audio_frame(self):
        """Process one frame of audio reactive mode."""
        if not self.audio_capture:
            return
        
        audio_mode = self.config_manager.get('audio_mode', 'spectrum')
        effect_color = self.config_manager.get('effect_color', (255, 0, 0))
        
        keyboard_colors, wiz_color, wiz_brightness = self.audio_capture.get_colors_for_mode(
            audio_mode, 
            base_color=effect_color
        )
        
        # Apply to keyboard
        if self._keyboard_enabled and self.keyboard_controller:
            brightness = self.config_manager.get('keyboard_brightness', 1.0)
            adjusted_colors = [
                (int(c[0] * brightness), int(c[1] * brightness), int(c[2] * brightness))
                for c in keyboard_colors
            ]
            self.keyboard_controller.set_all_colors(adjusted_colors)
        
        # Apply to Wiz
        if self._wiz_enabled and self.wiz_controller:
            self.wiz_controller.set_rgb(*wiz_color, brightness=wiz_brightness)
    
    def _run_effect_frame(self):
        """Process one frame of effect mode."""
        if not self.effect_engine:
            return
        
        effect_type = self.config_manager.get('effect_type', 'rainbow')
        effect_speed = self.config_manager.get('effect_speed', 1.0)
        effect_color = self.config_manager.get('effect_color', (255, 0, 0))
        
        keyboard_colors, wiz_data = self.effect_engine.get_effect(
            effect_type, 
            speed=effect_speed, 
            color=effect_color
        )
        
        # Apply to keyboard
        if self._keyboard_enabled and self.keyboard_controller:
            brightness = self.config_manager.get('keyboard_brightness', 1.0)
            adjusted_colors = [
                (int(c[0] * brightness), int(c[1] * brightness), int(c[2] * brightness))
                for c in keyboard_colors
            ]
            self.keyboard_controller.set_all_colors(adjusted_colors)
        
        # Apply to Wiz
        if self._wiz_enabled and self.wiz_controller and wiz_data:
            wiz_color, wiz_brightness = wiz_data
            self.wiz_controller.set_rgb(*wiz_color, brightness=wiz_brightness)
    
    # =========================================================================
    # SHUTDOWN
    # =========================================================================
    
    def stop(self):
        """Stop the system gracefully."""
        logger.info("\n🛑 Stopping Lightgiz...")
        self._running = False
        
        # Stop mode resources
        current_mode = self.config_manager.get('mode', MODE_OFF)
        self._stop_mode_resources(current_mode)
        
        # Leaving lights in their last state as requested
        if self.keyboard_controller:
            logger.info("  ✓ Leaving Keyboard LEDs in last state")
        
        if self.wiz_controller:
            self.wiz_controller.close()
            logger.info("  ✓ Wiz bulb connection closed (light remains on)")
        
        logger.info("✓ Lightgiz stopped. Goodbye!")
    
    def _fade_out(self):
        """Fade keyboard LEDs to off smoothly."""
        if not self.keyboard_controller:
            return
        
        current = self.keyboard_controller.get_current_colors()
        steps = 10
        
        for step in range(steps):
            factor = 1.0 - (step + 1) / steps
            colors = [
                (int(r * factor), int(g * factor), int(b * factor))
                for r, g, b in current
            ]
            self.keyboard_controller.set_all_colors(colors)
            time.sleep(0.03)
        
        self.keyboard_controller.turn_off()


def main():
    parser = argparse.ArgumentParser(
        description="Lightgiz - Ambient lighting for keyboard and smart bulbs"
    )
    parser.add_argument(
        "-d", "--debug",
        action="store_true",
        help="Enable debug output"
    )
    parser.add_argument(
        "--cli",
        action="store_true",
        help="Run in CLI mode without GUI (default is GUI mode)"
    )
    args = parser.parse_args()
    
    if args.debug:
        logger.setLevel(logging.DEBUG)
    
    config_manager = ConfigManager()
    daemon = LightgizDaemon(config_manager=config_manager, debug=args.debug)
    
    # Setup signal handlers
    def signal_handler(sig, frame):
        daemon.stop()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Start daemon
    if not daemon.start():
        logger.critical("Failed to start Lightgiz daemon")
        sys.exit(1)
    
    # Run with GUI (default) or CLI mode
    if not args.cli:
        try:
            from tray_indicator import run_with_tray
            run_with_tray(daemon)
        except ImportError as e:
            logger.error(f"GUI mode requires pystray and PyGObject: {e}")
            print("Install with: pip install pystray pillow PyGObject")
            daemon.stop()
            sys.exit(1)
    else:
        try:
            daemon.run()
        except KeyboardInterrupt:
            daemon.stop()
        except Exception as e:
            logger.critical(f"Error: {e}", exc_info=True)
            daemon.stop()
            sys.exit(1)


if __name__ == "__main__":
    main()
