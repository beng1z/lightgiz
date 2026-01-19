"""
Audio Capture and Analysis Module for Lightgiz
Provides real-time audio analysis for reactive lighting effects
"""

import logging
import threading
import time
import math
from typing import Tuple, List, Optional, Dict, Any
from collections import deque

logger = logging.getLogger(__name__)

# Type aliases
RGB = Tuple[int, int, int]

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    logger.warning("numpy not installed. Audio features will be limited.")

try:
    import sounddevice as sd
    SOUNDDEVICE_AVAILABLE = True
except ImportError:
    SOUNDDEVICE_AVAILABLE = False
    sd = None
    logger.warning("sounddevice not installed. Audio reactive mode will not work.")

try:
    import pulsectl
    PULSECTL_AVAILABLE = True
except ImportError:
    PULSECTL_AVAILABLE = False
    logger.warning("pulsectl not installed. Advanced source switching will be limited.")


class AudioCapture:
    """
    Real-time audio capture and frequency analysis.
    Supports PipeWire/PulseAudio on Linux.
    """
    
    # Frequency bands (Hz)
    FREQ_BANDS = {
        'bass': (20, 250),
        'low_mid': (250, 1000),
        'mid_high': (1000, 4000),
        'high': (4000, 16000),
    }
    
    # Colors for spectrum mode
    SPECTRUM_COLORS = {
        'bass': (255, 50, 0),      # Red/Orange
        'low_mid': (255, 200, 0),  # Yellow
        'mid_high': (0, 200, 255), # Cyan
        'high': (150, 0, 255),     # Purple
    }
    
    def __init__(
        self, 
        device: Optional[str] = None, 
        sample_rate: int = 44100,
        chunk_size: int = 2048,
        source_type: str = 'monitor'
    ):
        """
        Initialize audio capture.
        
        Args:
            device: Audio device name/index. None = auto-detect monitor.
            sample_rate: Audio sample rate
            chunk_size: Number of samples per analysis frame
        """
        self.device = device
        self.sample_rate = sample_rate
        self.chunk_size = chunk_size
        self.source_type = source_type
        
        self._stream = None
        self._running = False
        self._thread = None
        
        # Audio data buffers
        self._audio_buffer = deque(maxlen=10)  # Recent audio chunks
        self._fft_data = None
        self._lock = threading.Lock()
        
        # Analysis results
        self._band_energies = {'bass': 0, 'low_mid': 0, 'mid_high': 0, 'high': 0}
        self._volume = 0
        self._beat_detected = False
        self._last_beat_time = 0
        
        # Smoothing
        self._smoothed_energies = {'bass': 0, 'low_mid': 0, 'mid_high': 0, 'high': 0}
        self._smoothing = 0.5   # Higher = more responsive
        
        # Beat detection state
        self._energy_history = deque(maxlen=50)
        self._beat_threshold = 1.5
        
        # Sensitivity
        self.sensitivity = 1.0
        
        # Default brightness settings
        self.kb_min = 0.1
        self.kb_max = 1.0
        self.kb_mult = 1.0
        self.wiz_min = 0.1
        self.wiz_max = 1.0
        self.wiz_mult = 1.0
        
        # Advanced settings
        self.fade_speed = 0.15
        self.reaction_speed = 'medium'
        
        # Strobe mode state
        self.strobe_color = (255, 255, 255)
        self.strobe_duration = 0.08
        self.strobe_cooldown = 0.1
        self._strobe_active = False
        self._strobe_start_time = 0
        
        # Color Fade mode settings
        self.color_fade_start = (0, 0, 255)
        self.color_fade_end = (255, 0, 0)
        self.color_fade_mode = 'energy'
        
        # VU Meter mode settings
        self.vu_direction = 'left'
        self.vu_color_low = (0, 255, 0)
        self.vu_color_mid = (255, 255, 0)
        self.vu_color_high = (255, 0, 0)
        
        # Rainbow React settings
        self.rainbow_speed = 1.0
        self.rainbow_energy_response = 0.5
        self._rainbow_hue = 0
        
        # Dual Color mode settings
        self.dual_color_1 = (255, 0, 0)
        self.dual_color_2 = (0, 0, 255)
        self.dual_switch_mode = 'beat'
        self._dual_color_state = False
        self._dual_transition = 0
        
        # Frequency Split settings
        self.freq_bass_color = (255, 50, 0)
        self.freq_treble_color = (0, 200, 255)
        self.freq_bass_zones = 2
        self.freq_mix_mode = 'split'
        
        # Bass Pulse mode settings
        self.bass_color = (255, 0, 0)
        self.bass_use_beat_flash = True
        self.bass_intensity = 1.0
        
        # Spectrum mode settings
        self.spectrum_colors = {
            'bass': (255, 50, 0),
            'low_mid': (255, 200, 0),
            'mid_high': (0, 200, 255),
            'high': (150, 0, 255)
        }
        self.spectrum_style = 'zones'
        
        # Adaptive mode settings
        self.adaptive_cool_color = (0, 100, 255)
        self.adaptive_warm_color = (255, 50, 0)
        self.adaptive_beat_flash = True
        self.adaptive_color_range = 1.0
        
        # ==== IMPROVED AUDIO ALGORITHM SETTINGS ====
        
        # AGC (Automatic Gain Control)
        self._agc_level = 0.1
        self._agc_attack = 0.05    # Faster attack for quick response
        self._agc_release = 0.005   # Much faster release for responsiveness
        
        # Spectral flux beat detection
        self._prev_fft = None
        self._flux_history = deque(maxlen=50)
        self._beat_sensitivity = 1.3  # Slightly more sensitive
        self._max_bpm = 150  # More realistic BPM limit
        self._beat_confidence = 0.0
        
        # ADSR Envelope
        self._attack_rate = 0.7    # Very fast attack - immediate response
        self._decay_rate = 0.15    # Faster decay - snappier visuals
        self._envelope_values = {'bass': 0, 'low_mid': 0, 'mid_high': 0, 'high': 0}
        
        # Noise gate
        self._noise_floor = 0.005   # Lower noise floor for better sensitivity
        
        # A-weighting coefficients cache
        self._a_weights = None
        self._a_weights_size = 0
        
    @staticmethod
    def is_available() -> bool:
        """Check if audio capture is available."""
        return SOUNDDEVICE_AVAILABLE and NUMPY_AVAILABLE

    def set_source_type(self, source_type: str):
        """Set the audio source type ('monitor' or 'microphone')."""
        if source_type not in ['monitor', 'microphone']:
            logger.warning(f"Invalid source type: {source_type}")
            return
        
        self.source_type = source_type
        logger.info(f"Audio source type set to: {source_type}")
        
        # Apply immediately using PulseAudio (no restart needed)
        if self._running:
            self._update_pulse_source()

    def _update_pulse_source(self):
        """Move the current stream to the correct source using PulseAudio."""
        if not PULSECTL_AVAILABLE:
            logger.warning("pulsectl not available, cannot switch source")
            return
            
        try:
            import os
            pid = os.getpid()
            
            with pulsectl.Pulse('lightgiz-audio') as pulse:
                # Find our client IDs
                my_client_ids = []
                for client in pulse.client_list():
                    try:
                        c_pid = int(client.proplist.get('application.process.id', 0))
                        if c_pid == pid:
                            my_client_ids.append(client.index)
                    except (ValueError, TypeError):
                        continue
                
                if not my_client_ids:
                    logger.warning("Could not find any PulseAudio clients for this process")
                    return

                # Find our stream
                source_outputs = pulse.source_output_list()
                my_stream = None
                for so in source_outputs:
                    # Check if this stream belongs to one of our clients
                    if so.client in my_client_ids:
                        my_stream = so
                        break
                
                if not my_stream:
                    logger.warning("Could not find my own audio stream in PulseAudio")
                    return
                
                # Find target source
                server_info = pulse.server_info()
                target_source = None
                
                if self.source_type == 'monitor':
                    # Find monitor of the default sink
                    default_sink_name = server_info.default_sink_name
                    default_sink = next((s for s in pulse.sink_list() if s.name == default_sink_name), None)
                    
                    if default_sink:
                        # Find source that monitors this sink
                        target_source = next((s for s in pulse.source_list() if s.monitor_of_sink == default_sink.index), None)
                    
                    if not target_source:
                        # Fallback: find any monitor source
                        # s.monitor_of_sink != 0xFFFFFFFF
                        INVALID_INDEX = 4294967295
                        target_source = next((s for s in pulse.source_list() if s.monitor_of_sink != INVALID_INDEX), None)
                        
                else: # microphone
                    # Find default source (mic)
                    # We want a source that is NOT a monitor
                    # pulsectl returns 4294967295 (0xFFFFFFFF) for monitor_of_sink when it's not a monitor
                    default_source_name = server_info.default_source_name
                    
                    # Get all hardware sources (not monitors)
                    # Using a safe check for the invalid index value
                    INVALID_INDEX = 4294967295
                    hw_sources = [s for s in pulse.source_list() if s.monitor_of_sink == INVALID_INDEX]
                    
                    if hw_sources:
                        # Try to find default, otherwise first hw source
                        target_source = next((s for s in hw_sources if s.name == default_source_name), hw_sources[0])
                
                if target_source:
                    if my_stream.source != target_source.index:
                        pulse.source_output_move(my_stream.index, target_source.index)
                        logger.info(f" moved stream to source: {target_source.description}")
                    else:
                        logger.debug("Stream already on correct source")
                else:
                    logger.warning(f"Could not find a suitable {self.source_type} source")

        except Exception as e:
            logger.error(f"PulseAudio operation failed: {e}")
    
    def start(self) -> bool:
        """Start audio capture."""
        if not self.is_available():
            logger.error("Audio capture not available (missing numpy or sounddevice)")
            return False
        
        if self._running:
            return True
        
        # Use default device initially, we will move it with pulse
        device_id = None
        
        try:
            self._stream = sd.InputStream(
                device=device_id,
                channels=1,
                samplerate=self.sample_rate,
                blocksize=self.chunk_size,
                callback=self._audio_callback
            )
            self._stream.start()
            self._running = True
            logger.info("Audio capture started")
            
            # Enforce source type
            time.sleep(0.1) # Wait for stream to register
            self._update_pulse_source()
            
            return True
        except Exception as e:
            logger.error(f"Failed to start audio capture: {e}")
            return False
    
    def stop(self):
        """Stop audio capture."""
        self._running = False
        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except:
                pass
            self._stream = None
        logger.info("Audio capture stopped")
    
    def _audio_callback(self, indata, frames, time_info, status):
        """Callback for audio stream."""
        if status:
            logger.debug(f"Audio stream status: {status}")
        
        # Add to buffer
        with self._lock:
            self._audio_buffer.append(indata.copy())
        
        # Process audio (in callback for low latency)
        self._process_audio(indata)
    
    def _process_audio(self, audio_data):
        """Process audio chunk with FFT - IMPROVED VERSION."""
        if not NUMPY_AVAILABLE:
            return
        
        # Flatten audio data
        samples = audio_data.flatten()
        
        # DC offset removal - removes any DC bias from the signal
        samples = samples - np.mean(samples)
        
        # Apply Hanning window to reduce spectral leakage
        window = np.hanning(len(samples))
        samples = samples * window
        
        # Calculate volume (RMS)
        rms = np.sqrt(np.mean(samples ** 2))
        
        # AGC: Automatic Gain Control with adaptive normalization
        self._update_agc(rms)
        normalized_rms = rms / max(self._agc_level, 0.001)
        
        # Apply noise gate
        if normalized_rms < self._noise_floor:
            normalized_rms = 0.0
        else:
            normalized_rms = (normalized_rms - self._noise_floor) / (1.0 - self._noise_floor)
        
        self._volume = min(1.0, normalized_rms * self.sensitivity)
        
        # FFT
        fft = np.fft.rfft(samples)
        fft_magnitude = np.abs(fft)
        
        # Apply A-weighting for perceptual loudness
        fft_magnitude = self._apply_a_weighting(fft_magnitude)
        
        # Frequency resolution
        freq_resolution = self.sample_rate / len(samples)
        
        # Calculate energy per band
        new_energies = {}
        for band, (low, high) in self.FREQ_BANDS.items():
            low_bin = max(1, int(low / freq_resolution))
            high_bin = min(len(fft_magnitude) - 1, int(high / freq_resolution))
            
            if high_bin > low_bin:
                energy = np.mean(fft_magnitude[low_bin:high_bin])
                # Normalize using AGC level for consistent response
                energy = min(1.0, energy / max(self._agc_level * 200, 10) * self.sensitivity)
                # Apply noise gate per band
                energy = self._apply_noise_gate(energy)
                new_energies[band] = energy
            else:
                new_energies[band] = 0
        
        # Apply ADSR envelope smoothing
        with self._lock:
            for band in self._band_energies:
                target = new_energies.get(band, 0)
                current = self._envelope_values.get(band, 0)
                
                # Determine if attacking or decaying
                if target > current:
                    # Attack: fast response
                    smoothed = current + (target - current) * self._attack_rate
                else:
                    # Decay: slower release
                    smoothed = current + (target - current) * self._decay_rate
                
                self._envelope_values[band] = smoothed
                self._smoothed_energies[band] = smoothed
                self._band_energies[band] = new_energies.get(band, 0)
        
        # Spectral flux beat detection
        self._detect_beat_spectral_flux(fft_magnitude)
        
        self._fft_data = fft_magnitude
    
    def _update_agc(self, rms: float):
        """Update Automatic Gain Control level."""
        if rms > self._agc_level:
            # Fast attack to catch loud transients
            self._agc_level = self._agc_level + (rms - self._agc_level) * self._agc_attack
        else:
            # Slow release for stability
            self._agc_level = self._agc_level + (rms - self._agc_level) * self._agc_release
        
        # Clamp to reasonable range
        self._agc_level = max(0.001, min(1.0, self._agc_level))
    
    def _apply_a_weighting(self, fft_magnitude) -> np.ndarray:
        """Apply A-weighting curve for perceptual loudness correction."""
        # Regenerate weights if FFT size changed
        if self._a_weights is None or len(fft_magnitude) != self._a_weights_size:
            n = len(fft_magnitude)
            self._a_weights_size = n
            
            # Calculate frequencies for each bin
            freqs = np.fft.rfftfreq(self.chunk_size, 1.0 / self.sample_rate)
            
            # A-weighting formula (simplified)
            # Based on IEC 61672:2003
            weights = np.ones(n)
            for i, f in enumerate(freqs):
                if f < 1:
                    f = 1  # Avoid division by zero
                
                # A-weighting approximation
                f2 = f * f
                num = 12194.0**2 * f2**2
                den = ((f2 + 20.6**2) * 
                       np.sqrt((f2 + 107.7**2) * (f2 + 737.9**2)) * 
                       (f2 + 12194.0**2))
                
                if den > 0:
                    weights[i] = num / den
                else:
                    weights[i] = 0
            
            # Normalize weights
            max_w = np.max(weights)
            if max_w > 0:
                weights = weights / max_w
            
            self._a_weights = weights
        
        return fft_magnitude * self._a_weights
    
    def _apply_noise_gate(self, energy: float) -> float:
        """Apply noise gate to eliminate low-level noise."""
        if energy < self._noise_floor:
            return 0.0
        
        # Smooth transition above noise floor
        return (energy - self._noise_floor) / (1.0 - self._noise_floor)
    
    def _detect_beat_spectral_flux(self, fft_magnitude):
        """Advanced beat detection using spectral flux."""
        # Calculate spectral flux (change in spectrum)
        if self._prev_fft is None:
            self._prev_fft = fft_magnitude.copy()
            return
        
        # Only consider positive changes (onsets, not releases)
        flux = np.sum(np.maximum(fft_magnitude - self._prev_fft, 0))
        self._flux_history.append(flux)
        
        # Also maintain energy history for fallback
        with self._lock:
            bass = self._band_energies.get('bass', 0)
        self._energy_history.append(bass)
        
        # Beat detection with adaptive threshold
        if len(self._flux_history) >= 10:
            flux_array = np.array(list(self._flux_history))
            avg_flux = np.mean(flux_array)
            std_flux = np.std(flux_array)
            
            threshold = avg_flux + (std_flux * self._beat_sensitivity)
            now = time.time()
            
            # Minimum beat interval for tempo-aware detection
            min_interval = 60.0 / self._max_bpm
            
            if flux > threshold and (now - self._last_beat_time) > min_interval:
                self._beat_detected = True
                self._last_beat_time = now
                self._beat_confidence = min(1.0, (flux - threshold) / (std_flux + 0.001))
            else:
                self._beat_detected = False
                # Decay confidence
                self._beat_confidence = max(0, self._beat_confidence - 0.1)
        
        self._prev_fft = fft_magnitude.copy()
    
    def _detect_beat(self, bass_energy: float):
        """Legacy beat detection (kept for compatibility)."""
        self._energy_history.append(bass_energy)
        
        if len(self._energy_history) < 10:
            return
        
        avg_energy = sum(self._energy_history) / len(self._energy_history)
        
        # Beat detected if current energy > threshold * average
        now = time.time()
        if bass_energy > avg_energy * self._beat_threshold and now - self._last_beat_time > 0.1:
            self._beat_detected = True
            self._last_beat_time = now
        else:
            self._beat_detected = False
    
    # =========================================================================
    # AUDIO REACTIVE MODES
    # =========================================================================
    
    def _calculate_brightness(self, energy: float, min_b: float, max_b: float, mult_b: float) -> float:
        """Calculate brightness with min, max, and multiplier."""
        b = min_b + (energy * mult_b)
        return max(min_b, min(max_b, b))

    def get_bass_pulse_colors(self, base_color: RGB = (255, 0, 0)) -> Tuple[List[RGB], RGB]:
        """
        Bass Pulse mode: All zones pulse with bass.
        
        Returns:
            Tuple of (keyboard_colors, wiz_color)
        """
        # Use configured bass color if base_color is default
        if base_color == (255, 0, 0):
            base_color = self.bass_color
        
        with self._lock:
            bass = self._smoothed_energies.get('bass', 0)
            beat = self._beat_detected
        
        # Apply intensity multiplier
        bass = bass * self.bass_intensity
        
        # Beat flash
        beat_boost = 1.3 if (beat and self.bass_use_beat_flash) else 1.0
        
        # Apply bass energy to brightness for Keyboard
        kb_bright = self._calculate_brightness(bass * beat_boost, self.kb_min, self.kb_max, self.kb_mult)
        
        kb_r = int(base_color[0] * kb_bright)
        kb_g = int(base_color[1] * kb_bright)
        kb_b = int(base_color[2] * kb_bright)
        kb_color = (kb_r, kb_g, kb_b)

        # Apply bass energy to brightness for Wiz
        wiz_bright = self._calculate_brightness(bass * beat_boost, self.wiz_min, self.wiz_max, self.wiz_mult)
        
        wiz_r = int(base_color[0] * wiz_bright)
        wiz_g = int(base_color[1] * wiz_bright)
        wiz_b = int(base_color[2] * wiz_bright)
        wiz_color_val = (wiz_r, wiz_g, wiz_b)
        
        return [kb_color] * 4, wiz_color_val
    
    def get_spectrum_colors(self) -> Tuple[List[RGB], RGB]:
        """
        Spectrum mode: Each zone represents a frequency band.
        Zone 1 = Bass, Zone 2 = Low-Mid, Zone 3 = Mid-High, Zone 4 = High
        
        Returns:
            Tuple of (keyboard_colors, wiz_color)
        """
        with self._lock:
            energies = self._smoothed_energies.copy()
        
        keyboard_colors = []
        band_order = ['bass', 'low_mid', 'mid_high', 'high']
        
        for band in band_order:
            # Use customizable colors instead of static SPECTRUM_COLORS
            base_color = self.spectrum_colors.get(band, self.SPECTRUM_COLORS[band])
            energy = energies.get(band, 0)
            
            # Keyboard Brightness
            brightness = self._calculate_brightness(energy, self.kb_min, self.kb_max, self.kb_mult)
            
            r = int(base_color[0] * brightness)
            g = int(base_color[1] * brightness)
            b = int(base_color[2] * brightness)
            keyboard_colors.append((r, g, b))
        
        # Wiz gets dominant color
        dominant_band = max(band_order, key=lambda b: energies.get(b, 0))
        wiz_base = self.spectrum_colors.get(dominant_band, self.SPECTRUM_COLORS[dominant_band])
        wiz_energy = energies.get(dominant_band, 0)
        
        # Wiz Brightness
        wiz_bright = self._calculate_brightness(wiz_energy, self.wiz_min, self.wiz_max, self.wiz_mult)
        
        wiz_color = (
            int(wiz_base[0] * wiz_bright),
            int(wiz_base[1] * wiz_bright),
            int(wiz_base[2] * wiz_bright),
        )
        
        return keyboard_colors, wiz_color
    
    def get_adaptive_colors(self) -> Tuple[List[RGB], RGB]:
        """
        Adaptive Energy mode: Color temperature based on energy level.
        Low energy = cool colors, High energy = warm colors
        
        Returns:
            Tuple of (keyboard_colors, wiz_color)
        """
        with self._lock:
            volume = self._volume
            bass = self._smoothed_energies.get('bass', 0)
            high = self._smoothed_energies.get('high', 0)
            beat = self._beat_detected
        
        # Calculate "warmth" (how much bass vs high frequencies)
        total_energy = volume
        warmth = (bass + 0.1) / (high + bass + 0.2)
        
        # Apply color range multiplier
        warmth = warmth * self.adaptive_color_range
        warmth = max(0, min(1, warmth))
        
        # Interpolate between cool and warm colors
        cool = self.adaptive_cool_color
        warm = self.adaptive_warm_color
        
        base_color = (
            int(cool[0] + (warm[0] - cool[0]) * warmth),
            int(cool[1] + (warm[1] - cool[1]) * warmth),
            int(cool[2] + (warm[2] - cool[2]) * warmth)
        )
        
        # Beat flash
        beat_boost = 1.2 if (beat and self.adaptive_beat_flash) else 1.0
        
        # Keyboard
        kb_bright = self._calculate_brightness(total_energy * beat_boost, self.kb_min, self.kb_max, self.kb_mult)
        kb_color = (
            int(base_color[0] * kb_bright),
            int(base_color[1] * kb_bright),
            int(base_color[2] * kb_bright)
        )
        
        # Wiz
        wiz_bright = self._calculate_brightness(total_energy * beat_boost, self.wiz_min, self.wiz_max, self.wiz_mult)
        wiz_color = (
            int(base_color[0] * wiz_bright),
            int(base_color[1] * wiz_bright),
            int(base_color[2] * wiz_bright)
        )
        
        return [kb_color] * 4, wiz_color
    
    def get_strobe_colors(self) -> Tuple[List[RGB], RGB]:
        """
        Strobe/Flash mode: Flash on beat detection.
        
        Returns:
            Tuple of (keyboard_colors, wiz_color)
        """
        now = time.time()
        
        # Check for beat
        if self._beat_detected and now - self._strobe_start_time > self.strobe_cooldown:
            self._strobe_active = True
            self._strobe_start_time = now
        
        # Check if strobe should still be active
        if self._strobe_active:
            if now - self._strobe_start_time < self.strobe_duration:
                # Full brightness flash
                return [self.strobe_color] * 4, self.strobe_color
            else:
                self._strobe_active = False
        
        # Off state (dimmed)
        dim_color = (
            int(self.strobe_color[0] * 0.05),
            int(self.strobe_color[1] * 0.05),
            int(self.strobe_color[2] * 0.05)
        )
        return [dim_color] * 4, dim_color
    
    def get_color_fade_colors(self) -> Tuple[List[RGB], RGB]:
        """
        Color Fade mode: Fade between two colors based on energy or beat.
        
        Returns:
            Tuple of (keyboard_colors, wiz_color)
        """
        with self._lock:
            volume = self._volume
        
        if self.color_fade_mode == 'energy':
            # Blend based on total energy
            blend = min(1.0, volume * 2)
        else:  # beat mode
            # Snap to end color on beat, fade back
            if self._beat_detected:
                blend = 1.0
            else:
                # Gradual fade back
                blend = max(0, self._dual_transition - self.fade_speed)
            self._dual_transition = blend
        
        # Interpolate colors
        color = (
            int(self.color_fade_start[0] + (self.color_fade_end[0] - self.color_fade_start[0]) * blend),
            int(self.color_fade_start[1] + (self.color_fade_end[1] - self.color_fade_start[1]) * blend),
            int(self.color_fade_start[2] + (self.color_fade_end[2] - self.color_fade_start[2]) * blend)
        )
        
        # Apply brightness
        kb_bright = self._calculate_brightness(volume, self.kb_min, self.kb_max, self.kb_mult)
        kb_color = (int(color[0] * kb_bright), int(color[1] * kb_bright), int(color[2] * kb_bright))
        
        wiz_bright = self._calculate_brightness(volume, self.wiz_min, self.wiz_max, self.wiz_mult)
        wiz_color = (int(color[0] * wiz_bright), int(color[1] * wiz_bright), int(color[2] * wiz_bright))
        
        return [kb_color] * 4, wiz_color
    
    def get_vu_meter_colors(self) -> Tuple[List[RGB], RGB]:
        """
        VU Meter mode: Zones light up like a level meter.
        
        Returns:
            Tuple of (keyboard_colors, wiz_color)
        """
        with self._lock:
            volume = self._volume
        
        # Calculate how many zones should be lit (0-4)
        lit_zones = int(volume * 4 * self.kb_mult)
        lit_zones = max(0, min(4, lit_zones))
        
        keyboard_colors = []
        
        for i in range(4):
            # Determine zone index based on direction
            if self.vu_direction == 'right':
                zone_idx = 3 - i
            elif self.vu_direction == 'center':
                # Center out: 1,2 first, then 0,3
                zone_idx = [1, 2, 0, 3][i] if i < lit_zones else i
            else:  # left (default)
                zone_idx = i
            
            if zone_idx < lit_zones:
                # Determine color based on position (low=green, mid=yellow, high=red)
                if zone_idx < 1:
                    color = self.vu_color_low
                elif zone_idx < 3:
                    color = self.vu_color_mid
                else:
                    color = self.vu_color_high
            else:
                color = (10, 10, 10)  # Dimmed off
            
            keyboard_colors.append(color)
        
        # Wiz gets the peak color
        if lit_zones >= 4:
            wiz_color = self.vu_color_high
        elif lit_zones >= 2:
            wiz_color = self.vu_color_mid
        elif lit_zones >= 1:
            wiz_color = self.vu_color_low
        else:
            wiz_color = (10, 10, 10)
        
        return keyboard_colors, wiz_color
    
    def get_rainbow_react_colors(self) -> Tuple[List[RGB], RGB]:
        """
        Rainbow React mode: Rotating rainbow that reacts to audio energy.
        
        Returns:
            Tuple of (keyboard_colors, wiz_color)
        """
        import colorsys
        
        with self._lock:
            volume = self._volume
        
        # Advance rainbow hue
        speed_multiplier = {'slow': 0.5, 'medium': 1.0, 'fast': 2.0}.get(self.reaction_speed, 1.0)
        self._rainbow_hue = (self._rainbow_hue + 0.01 * self.rainbow_speed * speed_multiplier) % 1.0
        
        # Calculate brightness based on energy
        base_brightness = 0.3 + (volume * self.rainbow_energy_response * 0.7)
        base_brightness = min(1.0, base_brightness)
        
        keyboard_colors = []
        for i in range(4):
            # Each zone has offset hue
            hue = (self._rainbow_hue + i * 0.25) % 1.0
            r, g, b = colorsys.hsv_to_rgb(hue, 0.9, base_brightness)
            keyboard_colors.append((int(r * 255), int(g * 255), int(b * 255)))
        
        # Wiz gets smoothly rotating single color
        r, g, b = colorsys.hsv_to_rgb(self._rainbow_hue, 0.9, base_brightness)
        wiz_color = (int(r * 255), int(g * 255), int(b * 255))
        
        return keyboard_colors, wiz_color
    
    def get_dual_color_colors(self) -> Tuple[List[RGB], RGB]:
        """
        Dual Color mode: Switch between two colors on beat or smoothly.
        
        Returns:
            Tuple of (keyboard_colors, wiz_color)
        """
        with self._lock:
            volume = self._volume
        
        if self.dual_switch_mode == 'beat':
            # Toggle color on beat
            if self._beat_detected:
                self._dual_color_state = not self._dual_color_state
            
            color = self.dual_color_1 if self._dual_color_state else self.dual_color_2
        else:  # smooth
            # Smooth transition based on energy
            blend = (math.sin(time.time() * 2) + 1) / 2  # 0-1 oscillation
            blend = blend * (0.5 + volume * 0.5)  # Energy affects intensity
            
            color = (
                int(self.dual_color_1[0] + (self.dual_color_2[0] - self.dual_color_1[0]) * blend),
                int(self.dual_color_1[1] + (self.dual_color_2[1] - self.dual_color_1[1]) * blend),
                int(self.dual_color_1[2] + (self.dual_color_2[2] - self.dual_color_1[2]) * blend)
            )
        
        # Apply brightness
        kb_bright = self._calculate_brightness(volume, self.kb_min, self.kb_max, self.kb_mult)
        kb_color = (int(color[0] * kb_bright), int(color[1] * kb_bright), int(color[2] * kb_bright))
        
        wiz_bright = self._calculate_brightness(volume, self.wiz_min, self.wiz_max, self.wiz_mult)
        wiz_color = (int(color[0] * wiz_bright), int(color[1] * wiz_bright), int(color[2] * wiz_bright))
        
        return [kb_color] * 4, wiz_color
    
    def get_freq_split_colors(self) -> Tuple[List[RGB], RGB]:
        """
        Frequency Split mode: Bass and treble control different zones.
        
        Returns:
            Tuple of (keyboard_colors, wiz_color)
        """
        with self._lock:
            bass = self._smoothed_energies.get('bass', 0)
            high = self._smoothed_energies.get('high', 0) + self._smoothed_energies.get('mid_high', 0)
        
        high = high / 2  # Average of high frequencies
        
        # Calculate brightnesses
        bass_bright = self._calculate_brightness(bass, self.kb_min, self.kb_max, self.kb_mult)
        treble_bright = self._calculate_brightness(high, self.kb_min, self.kb_max, self.kb_mult)
        
        # Apply brightness to colors
        bass_color = (
            int(self.freq_bass_color[0] * bass_bright),
            int(self.freq_bass_color[1] * bass_bright),
            int(self.freq_bass_color[2] * bass_bright)
        )
        treble_color = (
            int(self.freq_treble_color[0] * treble_bright),
            int(self.freq_treble_color[1] * treble_bright),
            int(self.freq_treble_color[2] * treble_bright)
        )
        
        keyboard_colors = []
        for i in range(4):
            if self.freq_mix_mode == 'split':
                # Split zones: first N are bass, rest are treble
                if i < self.freq_bass_zones:
                    keyboard_colors.append(bass_color)
                else:
                    keyboard_colors.append(treble_color)
            else:  # blend
                # Blend colors based on position
                blend = i / 3.0
                color = (
                    int(bass_color[0] * (1-blend) + treble_color[0] * blend),
                    int(bass_color[1] * (1-blend) + treble_color[1] * blend),
                    int(bass_color[2] * (1-blend) + treble_color[2] * blend)
                )
                keyboard_colors.append(color)
        
        # Wiz gets dominant frequency color
        if bass > high:
            wiz_bright = self._calculate_brightness(bass, self.wiz_min, self.wiz_max, self.wiz_mult)
            wiz_color = (
                int(self.freq_bass_color[0] * wiz_bright),
                int(self.freq_bass_color[1] * wiz_bright),
                int(self.freq_bass_color[2] * wiz_bright)
            )
        else:
            wiz_bright = self._calculate_brightness(high, self.wiz_min, self.wiz_max, self.wiz_mult)
            wiz_color = (
                int(self.freq_treble_color[0] * wiz_bright),
                int(self.freq_treble_color[1] * wiz_bright),
                int(self.freq_treble_color[2] * wiz_bright)
            )
        
        return keyboard_colors, wiz_color
    
    def update_settings(self, settings: Dict[str, Any]):
        """Update audio capture settings."""
        if 'audio_sensitivity' in settings:
            self.sensitivity = float(settings['audio_sensitivity'])
        
        # Keyboard settings
        if 'audio_min_brightness_keyboard' in settings:
            self.kb_min = float(settings['audio_min_brightness_keyboard'])
        if 'audio_max_brightness_keyboard' in settings:
            self.kb_max = float(settings['audio_max_brightness_keyboard'])
        if 'audio_brightness_multiplier_keyboard' in settings:
            self.kb_mult = float(settings['audio_brightness_multiplier_keyboard'])
            
        # Wiz settings
        if 'audio_min_brightness_wiz' in settings:
            self.wiz_min = float(settings['audio_min_brightness_wiz'])
        if 'audio_max_brightness_wiz' in settings:
            self.wiz_max = float(settings['audio_max_brightness_wiz'])
        if 'audio_brightness_multiplier_wiz' in settings:
            self.wiz_mult = float(settings['audio_brightness_multiplier_wiz'])
        
        # Advanced settings
        if 'audio_beat_threshold' in settings:
            self._beat_threshold = float(settings['audio_beat_threshold'])
        if 'audio_smoothing' in settings:
            self._smoothing = float(settings['audio_smoothing'])
        if 'audio_reaction_speed' in settings:
            self.reaction_speed = settings['audio_reaction_speed']
        if 'audio_fade_speed' in settings:
            self.fade_speed = float(settings['audio_fade_speed'])
        
        # Strobe mode settings
        if 'audio_strobe_color' in settings:
            self.strobe_color = tuple(settings['audio_strobe_color'])
        if 'audio_strobe_duration' in settings:
            self.strobe_duration = float(settings['audio_strobe_duration'])
        if 'audio_strobe_cooldown' in settings:
            self.strobe_cooldown = float(settings['audio_strobe_cooldown'])
        
        # Color Fade mode settings
        if 'audio_color_fade_start' in settings:
            self.color_fade_start = tuple(settings['audio_color_fade_start'])
        if 'audio_color_fade_end' in settings:
            self.color_fade_end = tuple(settings['audio_color_fade_end'])
        if 'audio_color_fade_mode' in settings:
            self.color_fade_mode = settings['audio_color_fade_mode']
        
        # VU Meter mode settings
        if 'audio_vu_direction' in settings:
            self.vu_direction = settings['audio_vu_direction']
        if 'audio_vu_color_low' in settings:
            self.vu_color_low = tuple(settings['audio_vu_color_low'])
        if 'audio_vu_color_mid' in settings:
            self.vu_color_mid = tuple(settings['audio_vu_color_mid'])
        if 'audio_vu_color_high' in settings:
            self.vu_color_high = tuple(settings['audio_vu_color_high'])
        
        # Rainbow React settings
        if 'audio_rainbow_speed' in settings:
            self.rainbow_speed = float(settings['audio_rainbow_speed'])
        if 'audio_rainbow_energy_response' in settings:
            self.rainbow_energy_response = float(settings['audio_rainbow_energy_response'])
        
        # Dual Color mode settings
        if 'audio_dual_color_1' in settings:
            self.dual_color_1 = tuple(settings['audio_dual_color_1'])
        if 'audio_dual_color_2' in settings:
            self.dual_color_2 = tuple(settings['audio_dual_color_2'])
        if 'audio_dual_switch_mode' in settings:
            self.dual_switch_mode = settings['audio_dual_switch_mode']
        
        # Frequency Split settings
        if 'audio_freq_bass_color' in settings:
            self.freq_bass_color = tuple(settings['audio_freq_bass_color'])
        if 'audio_freq_treble_color' in settings:
            self.freq_treble_color = tuple(settings['audio_freq_treble_color'])
        if 'audio_freq_bass_zones' in settings:
            self.freq_bass_zones = int(settings['audio_freq_bass_zones'])
        if 'audio_freq_mix_mode' in settings:
            self.freq_mix_mode = settings['audio_freq_mix_mode']
        
        # Bass Pulse settings
        if 'audio_bass_color' in settings:
            self.bass_color = tuple(settings['audio_bass_color'])
        if 'audio_bass_use_beat_flash' in settings:
            self.bass_use_beat_flash = bool(settings['audio_bass_use_beat_flash'])
        if 'audio_bass_intensity' in settings:
            self.bass_intensity = float(settings['audio_bass_intensity'])
        
        # Spectrum settings
        if 'audio_spectrum_bass_color' in settings:
            self.spectrum_colors['bass'] = tuple(settings['audio_spectrum_bass_color'])
        if 'audio_spectrum_lowmid_color' in settings:
            self.spectrum_colors['low_mid'] = tuple(settings['audio_spectrum_lowmid_color'])
        if 'audio_spectrum_midhigh_color' in settings:
            self.spectrum_colors['mid_high'] = tuple(settings['audio_spectrum_midhigh_color'])
        if 'audio_spectrum_high_color' in settings:
            self.spectrum_colors['high'] = tuple(settings['audio_spectrum_high_color'])
        if 'audio_spectrum_style' in settings:
            self.spectrum_style = settings['audio_spectrum_style']
        
        # Adaptive settings
        if 'audio_adaptive_cool_color' in settings:
            self.adaptive_cool_color = tuple(settings['audio_adaptive_cool_color'])
        if 'audio_adaptive_warm_color' in settings:
            self.adaptive_warm_color = tuple(settings['audio_adaptive_warm_color'])
        if 'audio_adaptive_beat_flash' in settings:
            self.adaptive_beat_flash = bool(settings['audio_adaptive_beat_flash'])
        if 'audio_adaptive_color_range' in settings:
            self.adaptive_color_range = float(settings['audio_adaptive_color_range'])

    def get_colors_for_mode(self, mode: str, base_color: RGB = (255, 0, 0)) -> Tuple[List[RGB], RGB, int]:
        """
        Get colors for specified audio mode.
        
        Args:
            mode: Audio mode identifier
            base_color: Base color for bass mode
        
        Returns:
            Tuple of (keyboard_colors, wiz_color, wiz_brightness_pct)
        """
        if mode == 'bass':
            keyboard, wiz = self.get_bass_pulse_colors(base_color)
        elif mode == 'spectrum':
            keyboard, wiz = self.get_spectrum_colors()
        elif mode == 'adaptive':
            keyboard, wiz = self.get_adaptive_colors()
        elif mode == 'strobe':
            keyboard, wiz = self.get_strobe_colors()
        elif mode == 'color_fade':
            keyboard, wiz = self.get_color_fade_colors()
        elif mode == 'vu_meter':
            keyboard, wiz = self.get_vu_meter_colors()
        elif mode == 'rainbow_react':
            keyboard, wiz = self.get_rainbow_react_colors()
        elif mode == 'dual_color':
            keyboard, wiz = self.get_dual_color_colors()
        elif mode == 'freq_split':
            keyboard, wiz = self.get_freq_split_colors()
        else:
            keyboard, wiz = self.get_spectrum_colors()
        
        # Calculate brightness for Wiz (based on average color intensity)
        brightness = (wiz[0] + wiz[1] + wiz[2]) / (3 * 255) * 100
        brightness = int(max(10, min(100, brightness)))
        
        return keyboard, wiz, brightness
    
    def get_available_devices(self) -> List[Dict[str, Any]]:
        """Get list of available audio input devices."""
        devices = []
        if not SOUNDDEVICE_AVAILABLE:
            return devices
        
        try:
            for i, dev in enumerate(sd.query_devices()):
                # Only include input devices
                if dev['max_input_channels'] > 0:
                    is_monitor = 'monitor' in dev['name'].lower()
                    devices.append({
                        'index': i,
                        'name': dev['name'],
                        'is_monitor': is_monitor
                    })
        except Exception as e:
            logger.error(f"Failed to query audio devices: {e}")
        
        return devices
    
    @property
    def is_running(self) -> bool:
        return self._running
    
    @property
    def current_volume(self) -> float:
        return self._volume
    
    @property
    def beat_detected(self) -> bool:
        return self._beat_detected


# Audio mode names for UI
AUDIO_MODES = {
    'bass': 'Bass Pulse',
    'spectrum': 'Spectrum',
    'adaptive': 'Adaptive Energy',
    'strobe': 'Strobe/Flash',
    'color_fade': 'Color Fade',
    'vu_meter': 'VU Meter',
    'rainbow_react': 'Rainbow React',
    'dual_color': 'Dual Color',
    'freq_split': 'Frequency Split',
}


if __name__ == "__main__":
    # Test audio capture
    logging.basicConfig(level=logging.INFO)
    
    if not AudioCapture.is_available():
        print("Audio capture not available!")
        print("Install with: pip install numpy sounddevice")
        exit(1)
    
    capture = AudioCapture()
    
    print("Available audio devices:")
    for dev in capture.get_available_devices():
        print(f"  [{dev['index']}] {dev['name']} {'(monitor)' if dev['is_monitor'] else ''}")
    
    print("\nStarting audio capture...")
    if capture.start():
        print("Capturing audio for 10 seconds...")
        print("Play some music to test!\n")
        
        try:
            for i in range(100):
                time.sleep(0.1)
                keyboard, wiz, _ = capture.get_colors_for_mode('spectrum')
                beat = "BEAT!" if capture.beat_detected else ""
                print(f"\rVol: {capture.current_volume:.2f} | {keyboard} {beat}    ", end="", flush=True)
        except KeyboardInterrupt:
            pass
        
        capture.stop()
        print("\nDone!")
    else:
        print("Failed to start audio capture")
