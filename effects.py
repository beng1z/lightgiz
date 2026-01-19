"""
Effects Module for Lightgiz
Provides animated lighting effects for keyboard and smart bulb
"""

import math
import time
import colorsys
from typing import List, Tuple, Optional

# Type aliases
RGB = Tuple[int, int, int]


class EffectEngine:
    """Engine for generating animated lighting effects."""
    
    def __init__(self, num_zones: int = 4):
        self.num_zones = num_zones
        self._start_time = time.time()
        self._last_update = 0
    
    def reset(self):
        """Reset effect timing."""
        self._start_time = time.time()
    
    def _get_time(self) -> float:
        """Get elapsed time since start."""
        return time.time() - self._start_time
    
    @staticmethod
    def _hsv_to_rgb(h: float, s: float, v: float) -> RGB:
        """Convert HSV (0-1 range) to RGB (0-255 range)."""
        r, g, b = colorsys.hsv_to_rgb(h, s, v)
        return (int(r * 255), int(g * 255), int(b * 255))
    
    @staticmethod
    def _lerp_color(color1: RGB, color2: RGB, t: float) -> RGB:
        """Linearly interpolate between two colors."""
        t = max(0, min(1, t))
        return (
            int(color1[0] + (color2[0] - color1[0]) * t),
            int(color1[1] + (color2[1] - color1[1]) * t),
            int(color1[2] + (color2[2] - color1[2]) * t),
        )
    
    @staticmethod
    def _apply_brightness(color: RGB, brightness: float) -> RGB:
        """Apply brightness multiplier to color."""
        return (
            int(color[0] * brightness),
            int(color[1] * brightness),
            int(color[2] * brightness),
        )
    
    # =========================================================================
    # RAINBOW WAVE EFFECT
    # =========================================================================
    
    def rainbow_wave(self, speed: float = 1.0) -> List[RGB]:
        """
        Generate rainbow wave effect across zones.
        
        Args:
            speed: Animation speed multiplier (1.0 = normal)
        
        Returns:
            List of RGB tuples for each zone
        """
        t = self._get_time() * speed
        colors = []
        
        for i in range(self.num_zones):
            # Calculate hue offset for each zone
            hue = (t * 0.2 + i / self.num_zones) % 1.0
            rgb = self._hsv_to_rgb(hue, 1.0, 1.0)
            colors.append(rgb)
        
        return colors
    
    def rainbow_wave_for_wiz(self, speed: float = 1.0) -> RGB:
        """
        Generate rainbow effect for single bulb.
        Uses average of zone colors or a single rotating hue.
        """
        t = self._get_time() * speed
        hue = (t * 0.2) % 1.0
        return self._hsv_to_rgb(hue, 1.0, 1.0)
    
    # =========================================================================
    # BREATHING EFFECT
    # =========================================================================
    
    def breathing(self, color: RGB = (255, 255, 255), speed: float = 1.0) -> List[RGB]:
        """
        Generate breathing (fade in/out) effect.
        
        Args:
            color: Base color for the effect
            speed: Animation speed multiplier
        
        Returns:
            List of RGB tuples (all zones same color/brightness)
        """
        t = self._get_time() * speed
        
        # Sine wave for smooth breathing (0 to 1)
        # Using sin^2 for smoother transitions at extremes
        breath = (math.sin(t * math.pi) ** 2)
        brightness = 0.1 + breath * 0.9  # Min 10% brightness
        
        result_color = self._apply_brightness(color, brightness)
        return [result_color] * self.num_zones
    
    def breathing_for_wiz(self, color: RGB = (255, 255, 255), speed: float = 1.0) -> Tuple[RGB, int]:
        """
        Generate breathing effect for Wiz bulb.
        
        Returns:
            Tuple of (RGB color, brightness percentage)
        """
        t = self._get_time() * speed
        breath = (math.sin(t * math.pi) ** 2)
        brightness_pct = int(10 + breath * 90)  # 10-100%
        return (color, brightness_pct)
    
    # =========================================================================
    # PULSE EFFECT
    # =========================================================================
    
    def pulse(self, color: RGB = (255, 0, 0), speed: float = 1.0) -> List[RGB]:
        """
        Generate pulse effect (sharp on, slow fade).
        
        Args:
            color: Base color for the effect
            speed: Animation speed multiplier
        
        Returns:
            List of RGB tuples
        """
        t = self._get_time() * speed
        
        # Create periodic pulse (sharp rise, exponential decay)
        cycle = t % 1.0
        if cycle < 0.1:
            # Sharp rise
            brightness = cycle / 0.1
        else:
            # Exponential decay
            brightness = math.exp(-3 * (cycle - 0.1))
        
        brightness = max(0.05, brightness)  # Keep minimum 5%
        result_color = self._apply_brightness(color, brightness)
        return [result_color] * self.num_zones
    
    def pulse_for_wiz(self, color: RGB = (255, 0, 0), speed: float = 1.0) -> Tuple[RGB, int]:
        """
        Generate pulse effect for Wiz bulb.
        
        Returns:
            Tuple of (RGB color, brightness percentage)
        """
        t = self._get_time() * speed
        cycle = t % 1.0
        
        if cycle < 0.1:
            brightness = cycle / 0.1
        else:
            brightness = math.exp(-3 * (cycle - 0.1))
        
        brightness_pct = int(max(10, brightness * 100))
        return (color, brightness_pct)
    
    # =========================================================================
    # WAVE EFFECT (Color travels across zones)
    # =========================================================================
    
    def color_wave(self, color: RGB = (0, 100, 255), speed: float = 1.0) -> List[RGB]:
        """
        Generate a color wave that travels across zones.
        
        Args:
            color: Color of the wave
            speed: Animation speed multiplier
        
        Returns:
            List of RGB tuples
        """
        t = self._get_time() * speed
        colors = []
        
        for i in range(self.num_zones):
            # Calculate brightness based on position in wave
            phase = (t - i * 0.3) % 2.0
            if phase < 1.0:
                brightness = math.sin(phase * math.pi)
            else:
                brightness = 0
            
            brightness = max(0.05, brightness)
            colors.append(self._apply_brightness(color, brightness))
        
        return colors
    
    # =========================================================================
    # STATIC GRADIENT
    # =========================================================================
    
    def gradient(self, color1: RGB, color2: RGB) -> List[RGB]:
        """
        Generate static gradient between two colors.
        
        Args:
            color1: Start color
            color2: End color
        
        Returns:
            List of RGB tuples
        """
        colors = []
        for i in range(self.num_zones):
            t = i / (self.num_zones - 1) if self.num_zones > 1 else 0
            colors.append(self._lerp_color(color1, color2, t))
        return colors
    
    # =========================================================================
    # FIRE EFFECT
    # =========================================================================
    
    def fire(self, speed: float = 1.0) -> List[RGB]:
        """
        Generate flickering fire effect.
        
        Args:
            speed: Animation speed multiplier
        
        Returns:
            List of RGB tuples
        """
        import random
        
        t = self._get_time() * speed
        colors = []
        
        for i in range(self.num_zones):
            # Base orange-red color
            flicker = 0.7 + 0.3 * math.sin(t * 10 + i * 2) * random.uniform(0.8, 1.2)
            flicker = max(0.5, min(1.0, flicker))
            
            # Fire colors: red to yellow
            r = int(255 * flicker)
            g = int(80 + 80 * flicker * random.uniform(0.5, 1.0))
            b = 0
            
            colors.append((r, g, b))
        
        return colors
    
    # =========================================================================
    # GET EFFECT BY NAME
    # =========================================================================
    
    def get_effect(
        self, 
        effect_type: str, 
        speed: float = 1.0, 
        color: RGB = (255, 255, 255)
    ) -> Tuple[List[RGB], Optional[Tuple[RGB, int]]]:
        """
        Get effect by name.
        
        Args:
            effect_type: 'rainbow', 'breathing', 'pulse', 'fire', 'wave'
            speed: Animation speed
            color: Base color for applicable effects
        
        Returns:
            Tuple of (keyboard_colors, wiz_data)
            wiz_data is (color, brightness_pct) or None
        """
        if effect_type == 'rainbow':
            keyboard = self.rainbow_wave(speed)
            wiz_color = self.rainbow_wave_for_wiz(speed)
            return keyboard, (wiz_color, 100)
        
        elif effect_type == 'breathing':
            keyboard = self.breathing(color, speed)
            wiz_color, wiz_brightness = self.breathing_for_wiz(color, speed)
            return keyboard, (wiz_color, wiz_brightness)
        
        elif effect_type == 'pulse':
            keyboard = self.pulse(color, speed)
            wiz_color, wiz_brightness = self.pulse_for_wiz(color, speed)
            return keyboard, (wiz_color, wiz_brightness)
        
        elif effect_type == 'fire':
            keyboard = self.fire(speed)
            # Fire for wiz: average of keyboard colors
            avg_r = sum(c[0] for c in keyboard) // len(keyboard)
            avg_g = sum(c[1] for c in keyboard) // len(keyboard)
            avg_b = sum(c[2] for c in keyboard) // len(keyboard)
            return keyboard, ((avg_r, avg_g, avg_b), 100)
        
        elif effect_type == 'wave':
            keyboard = self.color_wave(color, speed)
            # Average brightness for wiz
            avg_brightness = sum(sum(c) for c in keyboard) // (len(keyboard) * 3)
            wiz_brightness = int(avg_brightness / 255 * 100)
            return keyboard, (color, max(10, wiz_brightness))
        
        else:
            # Default: rainbow
            keyboard = self.rainbow_wave(speed)
            wiz_color = self.rainbow_wave_for_wiz(speed)
            return keyboard, (wiz_color, 100)


# Available effects list
AVAILABLE_EFFECTS = {
    'rainbow': 'Gökkuşağı Dalgası',
    'breathing': 'Nefes Alma',
    'pulse': 'Nabız',
    'fire': 'Ateş',
    'wave': 'Renk Dalgası',
}


if __name__ == "__main__":
    # Test effects
    engine = EffectEngine(num_zones=4)
    
    print("Testing effects...")
    for name in AVAILABLE_EFFECTS:
        colors, wiz = engine.get_effect(name, speed=1.0, color=(255, 0, 100))
        print(f"{name}: keyboard={colors}, wiz={wiz}")
        time.sleep(0.1)
    
    print("\nRainbow animation test (5 seconds)...")
    start = time.time()
    while time.time() - start < 5:
        colors = engine.rainbow_wave(speed=1.0)
        print(f"\r{colors}", end="", flush=True)
        time.sleep(0.05)
    print("\nDone!")
