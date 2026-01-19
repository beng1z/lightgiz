"""
Wiz Smart Bulb Controller
Controls Wiz smart bulbs via UDP protocol
"""

import logging
import socket
import json
from typing import Tuple, Optional, List
import time

logger = logging.getLogger(__name__)


def discover_wiz_bulbs(timeout: float = 3.0, broadcast_address: str = "255.255.255.255") -> List[dict]:
    """
    Ağda Wiz ampullerini keşfet (UDP broadcast ile)
    
    Args:
        timeout: Keşif için beklenecek süre (saniye)
        broadcast_address: Broadcast adresi
    
    Returns:
        Bulunan ampullerin listesi [{"ip": "...", "mac": "...", "name": "..."}]
    """
    UDP_PORT = 38899
    discovery_message = json.dumps({"method": "registration", "params": {"phoneMac": "AABBCCDDEEFF", "register": False, "phoneIp": "1.2.3.4", "id": "1"}})
    
    bulbs = []
    
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(timeout)
        
        # Broadcast mesajı gönder
        sock.sendto(discovery_message.encode(), (broadcast_address, UDP_PORT))
        logger.info(f"🔍 Wiz ampulleri aranıyor...")
        
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                data, addr = sock.recvfrom(1024)
                response = json.loads(data.decode())
                
                bulb_info = {
                    "ip": addr[0],
                    "mac": response.get("result", {}).get("mac", "unknown"),
                }
                
                # Aynı IP'yi ekleme
                if not any(b["ip"] == bulb_info["ip"] for b in bulbs):
                    bulbs.append(bulb_info)
                    logger.info(f"  ✓ Ampul bulundu: {bulb_info['ip']} (MAC: {bulb_info['mac']})")
                    
            except socket.timeout:
                break
            except json.JSONDecodeError:
                continue
                
    except Exception as e:
        logger.error(f"Wiz keşif hatası: {e}")
    finally:
        sock.close()
    
    return bulbs


def discover_first_bulb(timeout: float = 3.0) -> Optional[str]:
    """
    İlk bulunan Wiz ampulün IP adresini döndür
    
    Args:
        timeout: Keşif süresi
    
    Returns:
        IP adresi veya None
    """
    bulbs = discover_wiz_bulbs(timeout)
    if bulbs:
        return bulbs[0]["ip"]
    return None


class WizController:
    """Controls Wiz smart bulb via UDP protocol"""
    
    UDP_PORT = 38899
    TIMEOUT = 0.5  # Socket timeout in seconds
    
    def __init__(self, ip_address: str):
        """
        Initialize Wiz controller
        
        Args:
            ip_address: IP address of the Wiz bulb
        """
        self.ip_address = ip_address
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(self.TIMEOUT)
        self._current_color: Tuple[int, int, int] = (0, 0, 0)
        self._is_on = False
        self._last_update = 0
        self._min_update_interval = 0.05  # Minimum 50ms between updates
    
    def _send_command(self, method: str, params: dict) -> Optional[dict]:
        """
        Send a command to the Wiz bulb
        
        Args:
            method: The Wiz API method
            params: Parameters for the method
        
        Returns:
            Response dict if successful, None otherwise
        """
        message = {
            "method": method,
            "params": params
        }
        
        try:
            self.sock.sendto(
                json.dumps(message).encode(), 
                (self.ip_address, self.UDP_PORT)
            )
            
            # Try to get response (non-blocking for performance)
            try:
                data, _ = self.sock.recvfrom(1024)
                return json.loads(data.decode())
            except socket.timeout:
                return None
                
        except Exception as e:
            logger.error(f"Wiz bulb error: {e}")
            return None
    
    def set_rgb(self, r: int, g: int, b: int, brightness: int = 100) -> bool:
        """
        Set RGB color on the Wiz bulb
        
        Args:
            r, g, b: RGB values (0-255)
            brightness: Brightness percentage (0-100)
        
        Returns:
            True if command was sent
        """
        # Rate limiting to avoid flooding the bulb
        now = time.time()
        if now - self._last_update < self._min_update_interval:
            return True  # Skip this update
        
        # Clamp values
        r = max(0, min(255, r))
        g = max(0, min(255, g))
        b = max(0, min(255, b))
        brightness = max(10, min(100, brightness))  # Wiz min brightness is 10%
        
        # Check if color is essentially black (turn off)
        if r < 5 and g < 5 and b < 5:
            if self._is_on:
                return self.turn_off()
            return True
        
        # Check if color is white or near-white (use temp mode for full brightness)
        # White detection: all channels are similar and high
        is_white = self._is_white_color(r, g, b)
        
        if is_white:
            # Use temperature mode for white - gives full brightness
            # Calculate color temperature from RGB (rough estimate)
            temp = self._rgb_to_temp(r, g, b)
            params = {
                "state": True,
                "temp": temp,
                "dimming": brightness
            }
        else:
            # Use RGB mode for colors
            params = {
                "state": True,
                "r": r,
                "g": g,
                "b": b,
                "dimming": brightness
            }
        
        result = self._send_command("setPilot", params)
        if result is not None or True:  # UDP is fire-and-forget
            self._current_color = (r, g, b)
            self._is_on = True
            self._last_update = now
        
        return True
    
    def _is_white_color(self, r: int, g: int, b: int, threshold: int = 30) -> bool:
        """
        Check if a color is white or near-white.
        
        Args:
            r, g, b: RGB values
            threshold: Maximum difference between channels to be considered white
        
        Returns:
            True if color is white-ish
        """
        # All channels should be similar (within threshold)
        max_val = max(r, g, b)
        min_val = min(r, g, b)
        
        # Must be reasonably bright and channels must be close
        return max_val > 100 and (max_val - min_val) < threshold
    
    def _rgb_to_temp(self, r: int, g: int, b: int) -> int:
        """
        Estimate color temperature from RGB values.
        
        Returns:
            Color temperature in Kelvin (2700-6500)
        """
        # Simple estimation:
        # More red = warmer (lower K)
        # More blue = cooler (higher K)
        if r == g == b:
            return 4000  # Neutral white
        
        # Calculate warmth ratio
        total = r + g + b
        if total == 0:
            return 4000
        
        red_ratio = r / total
        blue_ratio = b / total
        
        # Map to temperature range (2700K - 6500K)
        # Higher red ratio = lower temp, higher blue ratio = higher temp
        warmth = red_ratio - blue_ratio  # -1 to 1
        temp = 4600 - int(warmth * 1900)  # Center at 4600K
        
        return max(2700, min(6500, temp))
    
    def calculate_luminance(self, r: int, g: int, b: int) -> float:
        """
        Calculate perceived luminance from RGB values
        Uses standard luminance formula
        
        Args:
            r, g, b: RGB values (0-255)
        
        Returns:
            Luminance value (0.0-1.0)
        """
        # Standard luminance formula (ITU-R BT.709)
        return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
    
    def calculate_dynamic_brightness(
        self, 
        colors: list, 
        multiplier: float = 1.0,
        min_brightness: int = 10,
        max_brightness: int = 100
    ) -> int:
        """
        Calculate dynamic brightness based on screen content luminance
        
        Args:
            colors: List of (r, g, b) tuples from screen zones
            multiplier: Brightness multiplier
            min_brightness: Minimum brightness percentage
            max_brightness: Maximum brightness percentage
        
        Returns:
            Calculated brightness percentage (min_brightness to max_brightness)
        """
        if not colors:
            return min_brightness
        
        # Calculate average color
        avg_r = sum(c[0] for c in colors) // len(colors)
        avg_g = sum(c[1] for c in colors) // len(colors)
        avg_b = sum(c[2] for c in colors) // len(colors)
        
        # Calculate luminance (0.0 to 1.0)
        luminance = self.calculate_luminance(avg_r, avg_g, avg_b)
        
        # Apply multiplier
        adjusted_luminance = luminance * multiplier
        
        # Map to brightness range
        brightness_range = max_brightness - min_brightness
        brightness = min_brightness + int(adjusted_luminance * brightness_range)
        
        # Clamp to valid range
        return max(min_brightness, min(max_brightness, brightness))
    
    def set_color_from_average(
        self, 
        colors: list, 
        brightness: int = None,
        dynamic_brightness: bool = False,
        brightness_multiplier: float = 1.0,
        min_brightness: int = 10,
        max_brightness: int = 100
    ) -> bool:
        """
        Set bulb color from average of zone colors
        
        Args:
            colors: List of (r, g, b) tuples from screen zones
            brightness: Static brightness percentage (used if dynamic_brightness=False)
            dynamic_brightness: If True, calculate brightness from screen luminance
            brightness_multiplier: Multiplier for dynamic brightness
            min_brightness: Minimum brightness percentage for dynamic mode
            max_brightness: Maximum brightness percentage for dynamic mode
        
        Returns:
            True if successful
        """
        if not colors:
            return False
        
        # Calculate average color from all zones
        avg_r = sum(c[0] for c in colors) // len(colors)
        avg_g = sum(c[1] for c in colors) // len(colors)
        avg_b = sum(c[2] for c in colors) // len(colors)
        
        # Determine brightness
        if dynamic_brightness:
            final_brightness = self.calculate_dynamic_brightness(
                colors, 
                brightness_multiplier, 
                min_brightness, 
                max_brightness
            )
        else:
            final_brightness = brightness if brightness is not None else 100
        
        return self.set_rgb(avg_r, avg_g, avg_b, final_brightness)
    
    def turn_on(self) -> bool:
        """Turn on the bulb"""
        result = self._send_command("setPilot", {"state": True})
        self._is_on = True
        return True
    
    def turn_off(self) -> bool:
        """Turn off the bulb"""
        result = self._send_command("setPilot", {"state": False})
        self._is_on = False
        return True
    
    def get_status(self) -> Optional[dict]:
        """Get the current status of the bulb"""
        return self._send_command("getPilot", {})
    
    def is_reachable(self) -> bool:
        """Check if the bulb is reachable on the network"""
        response = self.get_status()
        return response is not None
    
    def get_current_color(self) -> Tuple[int, int, int]:
        """Get the last set color"""
        return self._current_color
    
    def close(self):
        """Close the socket connection"""
        try:
            self.sock.close()
        except:
            pass


if __name__ == "__main__":
    # Test with the specified IP
    import sys
    logging.basicConfig(level=logging.INFO)
    
    ip = "192.168.1.19" if len(sys.argv) < 2 else sys.argv[1]
    
    print(f"Testing Wiz bulb at {ip}...")
    controller = WizController(ip)
    
    # Check if reachable
    print("  → Checking connection...")
    if controller.is_reachable():
        print("  ✓ Bulb is reachable!")
    else:
        print("  ⚠ No response (bulb may still work, UDP is connectionless)")
    
    # Test colors
    print("  → Testing colors...")
    test_colors = [
        (255, 0, 0, "Red"),
        (0, 255, 0, "Green"),
        (0, 0, 255, "Blue"),
        (255, 255, 0, "Yellow"),
        (255, 0, 255, "Magenta"),
        (0, 255, 255, "Cyan"),
        (255, 255, 255, "White"),
    ]
    
    for r, g, b, name in test_colors:
        print(f"    Setting {name}...")
        controller.set_rgb(r, g, b)
        time.sleep(1)
    
    print("  → Turning off...")
    controller.turn_off()
    
    controller.close()
    print("✓ Test complete!")
