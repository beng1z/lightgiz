import logging
import os
from typing import Tuple, List, Optional
from config import LED_BASE_PATH, LED_NAMES

logger = logging.getLogger(__name__)

class KeyboardController:
    """Controls Tuxedo keyboard RGB LEDs via sysfs"""
    
    def __init__(self):
        self.led_paths = []
        self._init_led_paths()
        self._current_colors: List[Tuple[int, int, int]] = [(0, 0, 0)] * len(LED_NAMES)
    
    def _init_led_paths(self):
        """Initialize paths to LED control files"""
        for led_name in LED_NAMES:
            intensity_path = os.path.join(LED_BASE_PATH, led_name, "multi_intensity")
            if os.path.exists(intensity_path):
                self.led_paths.append(intensity_path)
            else:
                logger.warning(f"Warning: LED path not found: {intensity_path}")
    
    def set_zone_color(self, zone: int, r: int, g: int, b: int, brightness: float = 1.0) -> bool:
        """
        Set color for a specific keyboard zone
        
        Args:
            zone: Zone index (0-3)
            r, g, b: RGB values (0-255)
            brightness: Brightness multiplier (0.0-1.0)
        
        Returns:
            True if successful, False otherwise
        """
        if zone < 0 or zone >= len(self.led_paths):
            return False
        
        # Apply brightness
        r = int(r * brightness)
        g = int(g * brightness)
        b = int(b * brightness)
        
        # Clamp values
        r = max(0, min(255, r))
        g = max(0, min(255, g))
        b = max(0, min(255, b))
        
        try:
            with open(self.led_paths[zone], 'w') as f:
                f.write(f"{r} {g} {b}")
            self._current_colors[zone] = (r, g, b)
            return True
        except (IOError, PermissionError) as e:
            logger.error(f"Error writing to LED {zone}: {e}")
            return False
    
    def set_all_colors(self, colors: List[Tuple[int, int, int]], brightness: float = 1.0) -> bool:
        """
        Set colors for all zones at once
        
        Args:
            colors: List of (r, g, b) tuples, one per zone
            brightness: Brightness multiplier
        
        Returns:
            True if all successful
        """
        success = True
        for i, (r, g, b) in enumerate(colors):
            if not self.set_zone_color(i, r, g, b, brightness):
                success = False
        return success
    
    def get_current_colors(self) -> List[Tuple[int, int, int]]:
        """Get the last set colors for all zones"""
        return self._current_colors.copy()
    
    def turn_off(self):
        """Turn off all keyboard LEDs"""
        for i in range(len(self.led_paths)):
            self.set_zone_color(i, 0, 0, 0)
    
    def test_leds(self):
        """Test LEDs by cycling through colors"""
        import time
        colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255)]
        
        for color in colors:
            for i in range(len(self.led_paths)):
                self.set_zone_color(i, *color)
            time.sleep(0.5)

if __name__ == "__main__":
    # Test the keyboard controller
    logging.basicConfig(level=logging.INFO)
    controller = KeyboardController()
    print(f"Found {len(controller.led_paths)} LED zones")
    print("Testing LEDs...")
    controller.test_leds()
    print("Done!")
