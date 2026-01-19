"""
Color extraction module
Extracts dominant colors from screen regions for keyboard zones
"""

import numpy as np
from typing import List, Tuple
from PIL import Image
import colorsys

from config import NUM_ZONES, SMOOTHING_FACTOR, SATURATION_BOOST, MIN_BRIGHTNESS, BLACK_THRESHOLD


class ColorExtractor:
    """Extracts and processes colors from screen images"""
    
    def __init__(self, num_zones: int = NUM_ZONES):
        self.num_zones = num_zones
        self._previous_colors: List[Tuple[float, float, float]] = [
            (0.0, 0.0, 0.0) for _ in range(num_zones)
        ]
    
    def extract_zone_colors(self, image: Image.Image) -> List[Tuple[int, int, int]]:
        """
        Extract dominant color from each zone of the image
        
        Args:
            image: PIL Image of the screen
        
        Returns:
            List of (r, g, b) tuples for each zone
        """
        width, height = image.size
        zone_width = width // self.num_zones
        
        colors = []
        
        for i in range(self.num_zones):
            # Calculate zone boundaries
            x1 = i * zone_width
            x2 = (i + 1) * zone_width if i < self.num_zones - 1 else width
            
            # Crop zone from image
            zone = image.crop((x1, 0, x2, height))
            
            # Get dominant color
            color = self._get_dominant_color(zone)
            colors.append(color)
        
        return colors
    
    def _get_dominant_color(self, image: Image.Image) -> Tuple[int, int, int]:
        """
        Calculate the dominant color of an image region
        Uses average color with saturation boost
        """
        # Resize for faster processing
        small = image.resize((16, 16), Image.Resampling.LANCZOS)
        
        # Convert to numpy array
        pixels = np.array(small)
        
        # Handle different image modes
        if len(pixels.shape) == 2:
            # Grayscale
            avg = int(np.mean(pixels))
            return (avg, avg, avg)
        
        if pixels.shape[2] == 4:
            # RGBA - ignore alpha
            pixels = pixels[:, :, :3]
        
        # Calculate average color
        avg_color = np.mean(pixels, axis=(0, 1))
        r, g, b = int(avg_color[0]), int(avg_color[1]), int(avg_color[2])
        
        # Check for black/dark content - turn off LED
        brightness = (r + g + b) / 3
        if brightness < BLACK_THRESHOLD:
            return (0, 0, 0)
        
        # Boost saturation for more vibrant colors
        r, g, b = self._boost_saturation(r, g, b)
        
        # Apply minimum brightness
        r, g, b = self._apply_min_brightness(r, g, b)
        
        return (r, g, b)
    
    def _apply_min_brightness(self, r: int, g: int, b: int) -> Tuple[int, int, int]:
        """Ensure minimum brightness level for visibility"""
        if MIN_BRIGHTNESS <= 0:
            return (r, g, b)
        
        # Find current brightness (max of RGB)
        max_val = max(r, g, b)
        
        if max_val == 0:
            return (0, 0, 0)
        
        if max_val < MIN_BRIGHTNESS:
            # Scale up to minimum brightness while preserving color ratio
            scale = MIN_BRIGHTNESS / max_val
            r = min(255, int(r * scale))
            g = min(255, int(g * scale))
            b = min(255, int(b * scale))
        
        return (r, g, b)
    
    def _boost_saturation(self, r: int, g: int, b: int) -> Tuple[int, int, int]:
        """Boost saturation of a color for more vibrant results"""
        if SATURATION_BOOST == 1.0:
            return (r, g, b)
        
        # Convert to HSV
        h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        
        # Boost saturation
        s = min(1.0, s * SATURATION_BOOST)
        
        # Convert back to RGB
        r, g, b = colorsys.hsv_to_rgb(h, s, v)
        
        return (int(r * 255), int(g * 255), int(b * 255))
    
    def smooth_colors(
        self, 
        target_colors: List[Tuple[int, int, int]],
        smoothing: float = SMOOTHING_FACTOR
    ) -> List[Tuple[int, int, int]]:
        """
        Apply smoothing to color transitions
        Uses exponential moving average for buttery smooth transitions
        
        Args:
            target_colors: Target colors to transition to
            smoothing: Smoothing factor (0.0 = no change, 1.0 = instant)
        
        Returns:
            Smoothed colors
        """
        smoothed = []
        
        for i, (tr, tg, tb) in enumerate(target_colors):
            pr, pg, pb = self._previous_colors[i]
            
            # Exponential moving average
            nr = pr + (tr - pr) * smoothing
            ng = pg + (tg - pg) * smoothing
            nb = pb + (tb - pb) * smoothing
            
            self._previous_colors[i] = (nr, ng, nb)
            smoothed.append((int(nr), int(ng), int(nb)))
        
        return smoothed
    
    def reset_smoothing(self):
        """Reset the smoothing state"""
        self._previous_colors = [
            (0.0, 0.0, 0.0) for _ in range(self.num_zones)
        ]


if __name__ == "__main__":
    # Test with a sample image
    from PIL import Image
    
    # Create a test gradient image
    width, height = 800, 600
    img = Image.new('RGB', (width, height))
    pixels = img.load()
    
    for x in range(width):
        for y in range(height):
            # Create a gradient from red to blue
            r = int(255 * (1 - x / width))
            b = int(255 * (x / width))
            g = int(128 * (1 - y / height))
            pixels[x, y] = (r, g, b)
    
    extractor = ColorExtractor()
    colors = extractor.extract_zone_colors(img)
    
    print("Extracted zone colors:")
    for i, color in enumerate(colors):
        print(f"  Zone {i}: RGB{color}")
