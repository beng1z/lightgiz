#!/usr/bin/env python3
"""
Settings Window for Lightgiz
Comprehensive GTK3 settings with tabbed interface
"""

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib, Pango

import logging
from typing import TYPE_CHECKING, List, Tuple, Optional
if TYPE_CHECKING:
    from main import LightgizDaemon

from config_manager import (
    MODE_OFF, MODE_STATIC, MODE_AMBILIGHT, MODE_AUDIO, MODE_EFFECT,
    AUDIO_MODE_BASS, AUDIO_MODE_SPECTRUM, AUDIO_MODE_ADAPTIVE,
    AUDIO_MODE_STROBE, AUDIO_MODE_COLOR_FADE, AUDIO_MODE_VU_METER,
    AUDIO_MODE_RAINBOW_REACT, AUDIO_MODE_DUAL_COLOR, AUDIO_MODE_FREQ_SPLIT,
    AUDIO_SOURCE_MONITOR, AUDIO_SOURCE_MICROPHONE,
    EFFECT_RAINBOW, EFFECT_BREATHING, EFFECT_PULSE,
    COLOR_PRESETS
)

logger = logging.getLogger(__name__)


class SettingsWindow(Gtk.Window):
    """Comprehensive GTK Settings Window for Lightgiz"""
    
    def __init__(self, daemon: 'LightgizDaemon'):
        super().__init__(title="Lightgiz Settings")
        self.daemon = daemon
        
        self.set_default_size(700, 800)
        self.set_border_width(0)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_resizable(True)
        
        # Apply dark theme
        self._apply_css()
        
        # Main container
        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(main_box)
        
        # Header
        header = self._create_header()
        main_box.pack_start(header, False, False, 0)
        
        # Notebook (Tabs)
        self.notebook = Gtk.Notebook()
        self.notebook.set_tab_pos(Gtk.PositionType.LEFT)
        self.notebook.set_margin_top(10)
        self.notebook.set_margin_bottom(10)
        self.notebook.set_margin_start(10)
        self.notebook.set_margin_end(10)
        main_box.pack_start(self.notebook, True, True, 0)
        
        # Create tabs
        self._create_general_tab()
        self._create_keyboard_tab()
        self._create_wiz_tab()
        self._create_ambilight_tab()
        self._create_audio_tab()
        self._create_effects_tab()
        self._create_presets_tab()
        
        # Footer with buttons
        footer = self._create_footer()
        main_box.pack_end(footer, False, False, 0)
        
        self.connect('delete-event', self._on_delete)
        
        # Listen for config changes
        self.daemon.config_manager.add_listener(self._on_config_changed)
        self._updating_ui = False

    def _on_delete(self, widget, event):
        """Handle window close."""
        self.daemon.config_manager.remove_listener(self._on_config_changed)
        return False
    
    def _apply_css(self):
        """Apply comprehensive dark theme CSS."""
        css = b"""
        * {
            color: #e1e1e1;
        }
        window {
            background-color: #1a1b1e;
            color: #e1e1e1;
        }
        .header-box {
            background-color: #2d2f34;
            border-bottom: 2px solid #5865f2;
            padding: 20px;
        }
        .header-title {
            font-size: 24px;
            font-weight: bold;
            color: #ffffff;
        }
        .header-subtitle {
            font-size: 12px;
            color: #b9bbbe;
        }
        notebook {
            background-color: #1a1b1e;
            border: none;
        }
        notebook header {
            background-color: #1a1b1e;
            border: none;
        }
        notebook header.left {
            background-color: #2d2f34;
            border-right: 1px solid #40444b;
        }
        notebook tab {
            background-color: transparent;
            color: #b9bbbe;
            padding: 12px 16px;
            margin: 2px;
            border-radius: 4px;
            border: none;
            min-height: 40px;
        }
        notebook tab:checked {
            background-color: #5865f2;
            color: #ffffff;
        }
        notebook tab:hover:not(:checked) {
            background-color: #40444b;
            color: #ffffff;
        }
        notebook > stack {
            background-color: #2d2f34;
            padding: 20px;
        }
        scrolledwindow {
            background-color: transparent;
        }
        viewport {
            background-color: transparent;
        }
        .section-title {
            font-size: 16px;
            font-weight: bold;
            color: #5865f2;
            margin-top: 15px;
            margin-bottom: 10px;
        }
        .setting-row {
            background-color: #40444b;
            border-radius: 8px;
            padding: 12px 16px;
            margin: 4px 0;
        }
        .setting-label {
            color: #ffffff;
            font-size: 14px;
        }
        .setting-description {
            color: #b9bbbe;
            font-size: 11px;
        }
        entry {
            background-color: #202225;
            color: #ffffff;
            border: 2px solid #5865f2;
            border-radius: 6px;
            padding: 8px 12px;
            font-size: 14px;
        }
        entry:focus {
            border-color: #7983f5;
        }
        button {
            background-color: #5865f2;
            color: #ffffff;
            border-radius: 6px;
            padding: 10px 20px;
            font-weight: bold;
            border: none;
            font-size: 14px;
            background-image: none;
            box-shadow: none;
            text-shadow: none;
        }
        button:hover {
            background-color: #4752c4;
        }
        button.destructive-action {
            background-color: #ed4245;
            color: #ffffff;
        }
        button.destructive-action:hover {
            background-color: #c03537;
        }
        button.suggested-action {
            background-color: #3ba55d;
            color: #ffffff;
        }
        button.suggested-action:hover {
            background-color: #2d8049;
        }
        button.flat {
            background-color: transparent;
            color: #b9bbbe;
        }
        button.flat:hover {
            background-color: #40444b;
            color: #ffffff;
        }
        scale {
            padding: 8px 0;
        }
        scale trough {
            background-color: #202225;
            border-radius: 4px;
            min-height: 8px;
        }
        scale highlight {
            background-color: #5865f2;
            border-radius: 4px;
        }
        scale slider {
            background-color: #ffffff;
            border-radius: 50%;
            min-width: 18px;
            min-height: 18px;
        }
        switch {
            background-color: #72767d;
            border-radius: 14px;
        }
        switch:checked {
            background-color: #5865f2;
        }
        switch slider {
            background-color: #ffffff;
            border-radius: 50%;
            min-width: 20px;
            min-height: 20px;
        }
        combobox button {
            background-color: #202225;
            color: #ffffff;
            border: 2px solid #5865f2;
            border-radius: 6px;
            padding: 8px 12px;
        }
        combobox button:hover {
            background-color: #36393f;
        }
        combobox arrow {
            color: #ffffff;
        }
        combobox window, combobox menu {
            background-color: #202225;
        }
        combobox menuitem {
            background-color: #202225;
            color: #ffffff;
            padding: 8px 12px;
        }
        combobox menuitem:hover {
            background-color: #5865f2;
            color: #ffffff;
        }
        menu {
            background-color: #202225;
            border: 1px solid #40444b;
            border-radius: 6px;
            padding: 4px;
        }
        menuitem {
            background-color: transparent;
            color: #ffffff;
            padding: 8px 12px;
            border-radius: 4px;
        }
        menuitem:hover {
            background-color: #5865f2;
        }
        .color-button {
            border-radius: 8px;
            min-width: 50px;
            min-height: 50px;
            border: 3px solid #5865f2;
        }
        .zone-label {
            font-size: 12px;
            color: #b9bbbe;
        }
        .preset-button {
            background-image: none;
            background-color: #40444b;
            color: #ffffff;
            border-radius: 8px;
            padding: 15px;
            margin: 5px;
            border: none;
            box-shadow: none;
        }
        .preset-button:hover {
            background-color: #5865f2;
            color: #ffffff;
        }
        .preset-button label {
            color: #ffffff;
        }
        .footer-box {
            background-color: #2d2f34;
            border-top: 1px solid #40444b;
            padding: 15px 20px;
        }
        .status-label {
            color: #3ba55d;
            font-size: 12px;
        }
        spinbutton {
            background-color: #202225;
            color: #ffffff;
            border: 2px solid #5865f2;
            border-radius: 6px;
        }
        label {
            color: #e1e1e1;
        }
        """
        provider = Gtk.CssProvider()
        provider.load_from_data(css)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
    
    def _create_header(self) -> Gtk.Box:
        """Create the header section."""
        header_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        header_box.get_style_context().add_class("header-box")
        
        # Title row
        title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=15)
        
        # Icon
        icon_label = Gtk.Label(label="💡")
        icon_label.set_markup("<span size='xx-large'>💡</span>")
        title_row.pack_start(icon_label, False, False, 0)
        
        # Title + subtitle
        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        
        title = Gtk.Label(label="Lightgiz Settings")
        title.get_style_context().add_class("header-title")
        title.set_halign(Gtk.Align.START)
        title_box.pack_start(title, False, False, 0)
        
        subtitle = Gtk.Label()
        current_mode = self.daemon.config_manager.get('mode', MODE_OFF)
        mode_text = {MODE_OFF: 'Off', MODE_STATIC: 'Static', MODE_AMBILIGHT: 'Ambilight', 
                     MODE_AUDIO: 'Audio Reactive', MODE_EFFECT: 'Effects'}.get(current_mode, current_mode)
        subtitle.set_text(f"Active Mode: {mode_text}")
        self.header_subtitle = subtitle
        subtitle.get_style_context().add_class("header-subtitle")
        subtitle.set_halign(Gtk.Align.START)
        title_box.pack_start(subtitle, False, False, 0)
        
        title_row.pack_start(title_box, True, True, 0)
        header_box.pack_start(title_row, False, False, 0)
        
        return header_box
    
    def _create_tab_label(self, icon: str, text: str) -> Gtk.Box:
        """Create a tab label with icon."""
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        icon_label = Gtk.Label(label=icon)
        text_label = Gtk.Label(label=text)
        box.pack_start(icon_label, False, False, 0)
        box.pack_start(text_label, False, False, 0)
        box.show_all()
        return box
    
    def _create_section(self, title: str) -> Gtk.Label:
        """Create a section header."""
        label = Gtk.Label(label=title)
        label.get_style_context().add_class("section-title")
        label.set_halign(Gtk.Align.START)
        label.set_margin_top(20)
        label.set_margin_bottom(10)
        return label
    
    def _create_setting_row(self, label_text: str, description: str = None) -> Gtk.Box:
        """Create a setting row container."""
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=15)
        row.get_style_context().add_class("setting-row")
        
        # Labels
        label_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        
        label = Gtk.Label(label=label_text)
        label.get_style_context().add_class("setting-label")
        label.set_halign(Gtk.Align.START)
        label_box.pack_start(label, False, False, 0)
        
        if description:
            desc = Gtk.Label(label=description)
            desc.get_style_context().add_class("setting-description")
            desc.set_halign(Gtk.Align.START)
            label_box.pack_start(desc, False, False, 0)
        
        row.pack_start(label_box, True, True, 0)
        
        return row
    
    def _create_slider(self, value: float, min_val: float, max_val: float, 
                       step: float, callback, show_value: bool = True) -> Gtk.Box:
        """Create a slider with optional value display."""
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        
        adjustment = Gtk.Adjustment(value=value, lower=min_val, upper=max_val, step_increment=step)
        scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=adjustment)
        scale.set_draw_value(False)
        scale.set_size_request(200, -1)
        box.pack_start(scale, True, True, 0)
        
        if show_value:
            if max_val <= 10:
                value_label = Gtk.Label(label=f"{value:.2f}")
            else:
                value_label = Gtk.Label(label=f"{int(value)}")
            value_label.set_size_request(50, -1)
            box.pack_end(value_label, False, False, 0)
            
            def on_change(s):
                val = s.get_value()
                if max_val <= 10:
                    value_label.set_text(f"{val:.2f}")
                else:
                    value_label.set_text(f"{int(val)}")
                callback(val)
            
            scale.connect('value-changed', on_change)
        else:
            scale.connect('value-changed', lambda s: callback(s.get_value()))
        
        return box
    
    def _create_switch(self, active: bool, callback) -> Gtk.Switch:
        """Create a toggle switch."""
        switch = Gtk.Switch()
        switch.set_active(active)
        switch.connect('state-set', lambda s, state: callback(state))
        return switch
    
    def _create_color_button(self, color: Tuple[int, int, int], callback) -> Gtk.Button:
        """Create a color picker button."""
        btn = Gtk.Button()
        btn.get_style_context().add_class("color-button")
        btn.set_size_request(50, 50)
        btn._current_color = color
        btn._callback = callback
        
        # Set background color
        self._update_color_button(btn, color)
        
        btn.connect('clicked', self._on_color_button_clicked)
        return btn
    
    def _update_color_button(self, btn: Gtk.Button, color: Tuple[int, int, int]):
        """Update color button appearance."""
        r, g, b = color
        css = f"""
        .color-button {{
            background-color: rgb({r}, {g}, {b});
        }}
        """
        provider = Gtk.CssProvider()
        provider.load_from_data(css.encode())
        btn.get_style_context().add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        btn._current_color = color
    
    def _on_color_button_clicked(self, btn):
        """Handle color button click."""
        dialog = Gtk.ColorChooserDialog(title="Choose Color", parent=self)
        
        r, g, b = btn._current_color
        dialog.set_rgba(Gdk.RGBA(r/255, g/255, b/255, 1.0))
        
        if dialog.run() == Gtk.ResponseType.OK:
            rgba = dialog.get_rgba()
            new_color = (int(rgba.red * 255), int(rgba.green * 255), int(rgba.blue * 255))
            self._update_color_button(btn, new_color)
            if btn._callback:
                btn._callback(new_color)
        
        dialog.destroy()
    
    # =========================================================================
    # TAB: Genel
    # =========================================================================
    
    def _create_general_tab(self):
        """Create the General settings tab."""
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        box.set_margin_top(10)
        box.set_margin_bottom(10)
        box.set_margin_start(10)
        box.set_margin_end(10)
        
        # Mode Selection
        box.pack_start(self._create_section("🎛️ Operating Mode"), False, False, 0)
        
        mode_row = self._create_setting_row("Active Mode", "Choose how lights are controlled")
        mode_combo = Gtk.ComboBoxText()
        modes = [
            (MODE_OFF, "⚫ Off"),
            (MODE_STATIC, "🎨 Static"),
            (MODE_AMBILIGHT, "🖥️ Ambilight"),
            (MODE_AUDIO, "🎵 Audio Reactive"),
            (MODE_EFFECT, "✨ Effects"),
        ]
        for mode_id, mode_name in modes:
            mode_combo.append(mode_id, mode_name)
        self.mode_combo = mode_combo
        mode_combo.set_active_id(self.daemon.config_manager.get('mode', MODE_OFF))
        mode_combo.connect('changed', lambda c: self._on_mode_change(c.get_active_id()))
        mode_row.pack_end(mode_combo, False, False, 0)
        box.pack_start(mode_row, False, False, 0)
        
        # Cihaz Etkinleştirme
        box.pack_start(self._create_section("🔌 Devices"), False, False, 0)
        
        keyboard_row = self._create_setting_row("Keyboard", "RGB keyboard backlight")
        self.keyboard_switch = self._create_switch(
            self.daemon.config_manager.get('keyboard_enabled', True),
            lambda state: self._on_keyboard_toggle(state)
        )
        keyboard_row.pack_end(self.keyboard_switch, False, False, 0)
        box.pack_start(keyboard_row, False, False, 0)
        
        wiz_row = self._create_setting_row("Wiz Bulb", "Smart bulb control")
        self.wiz_switch = self._create_switch(
            self.daemon.config_manager.get('wiz_enabled', True),
            lambda state: self._on_wiz_toggle(state)
        )
        wiz_row.pack_end(self.wiz_switch, False, False, 0)
        box.pack_start(wiz_row, False, False, 0)
        
        # Tray İkonu Ayarları
        box.pack_start(self._create_section("🔔 Tray Icon"), False, False, 0)
        
        # İkon Stili
        style_row = self._create_setting_row("Icon Style", "System tray icon appearance")
        style_combo = Gtk.ComboBoxText()
        styles = [
            ('bulb', "💡 Bulb"),
            ('circle', "⭕ Circle"),
            ('square', "⬜ Square"),
        ]
        for style_id, style_name in styles:
            style_combo.append(style_id, style_name)
        style_combo.set_active_id(self.daemon.config_manager.get('tray_icon_style', 'bulb'))
        style_combo.connect('changed', self._on_tray_style_change)
        style_row.pack_end(style_combo, False, False, 0)
        box.pack_start(style_row, False, False, 0)
        
        # İkon Boyutu
        size_row = self._create_setting_row("Icon Size", "Tray icon size in pixels")
        size_combo = Gtk.ComboBoxText()
        sizes = [
            ('32', "32x32"),
            ('48', "48x48"),
            ('64', "64x64"),
        ]
        for size_id, size_name in sizes:
            size_combo.append(size_id, size_name)
        current_size = str(self.daemon.config_manager.get('tray_icon_size', 64))
        size_combo.set_active_id(current_size)
        size_combo.connect('changed', lambda c: self._on_tray_size_change(int(c.get_active_id())))
        size_row.pack_end(size_combo, False, False, 0)
        box.pack_start(size_row, False, False, 0)
        
        # Mod Rengini Göster
        mode_color_row = self._create_setting_row("Show Mode Color", "Icon background changes with active mode")
        mode_color_switch = self._create_switch(
            self.daemon.config_manager.get('tray_icon_show_mode_color', True),
            self._on_tray_show_mode_color
        )
        mode_color_row.pack_end(mode_color_switch, False, False, 0)
        box.pack_start(mode_color_row, False, False, 0)
        
        # Özel Renk
        color_row = self._create_setting_row("Custom Color", "Color used when mode color is disabled")
        current_color = self.daemon.config_manager.get('tray_icon_color', 'auto')
        if current_color == 'auto' or not isinstance(current_color, (tuple, list)):
            initial_color = (88, 101, 242)  # Default brand color
        else:
            initial_color = tuple(current_color[:3])
        self.tray_color_btn = self._create_color_button(initial_color, self._on_tray_color_change)
        color_row.pack_end(self.tray_color_btn, False, False, 0)
        box.pack_start(color_row, False, False, 0)
        
        # Uygulama Ayarları
        box.pack_start(self._create_section("⚙️ Application"), False, False, 0)
        
        scroll.add(box)
        self.notebook.append_page(scroll, self._create_tab_label("🏠", "General"))
    
    def _on_mode_change(self, mode: str):
        """Handle mode change."""
        if self._updating_ui: return
        self.daemon.set_mode(mode)
        self.daemon.config_manager.set('mode', mode)

    def _on_config_changed(self, key, value):
        """Handle config changes from other sources."""
        GLib.idle_add(self._update_ui_from_config, key, value)

    def _update_ui_from_config(self, key, value):
        """Update UI elements based on config change."""
        self._updating_ui = True
        try:
            if key == 'mode':
                if self.mode_combo.get_active_id() != value:
                    self.mode_combo.set_active_id(value)
                
                # Update subtitle
                mode_text = {MODE_OFF: 'Off', MODE_STATIC: 'Static', MODE_AMBILIGHT: 'Ambilight', 
                            MODE_AUDIO: 'Audio Reactive', MODE_EFFECT: 'Effects'}.get(value, value)
                if hasattr(self, 'header_subtitle'):
                    self.header_subtitle.set_text(f"Active Mode: {mode_text}")
            
            elif key == 'keyboard_enabled':
                if hasattr(self, 'keyboard_switch') and self.keyboard_switch.get_active() != value:
                    self.keyboard_switch.set_active(value)
            
            elif key == 'wiz_enabled':
                if hasattr(self, 'wiz_switch') and self.wiz_switch.get_active() != value:
                    self.wiz_switch.set_active(value)
        finally:
            self._updating_ui = False
    
    def _on_keyboard_toggle(self, state: bool):
        """Handle keyboard toggle."""
        if self._updating_ui: return
        self.daemon.set_keyboard_enabled(state)
    
    def _on_wiz_toggle(self, state: bool):
        """Handle wiz toggle."""
        if self._updating_ui: return
        self.daemon.set_wiz_enabled(state)
    
    def _on_tray_style_change(self, combo):
        """Handle tray icon style change."""
        style = combo.get_active_id()
        self._apply('tray_icon_style', style)
        # Tray icon updates automatically via listener
    
    def _on_tray_size_change(self, size: int):
        """Handle tray icon size change."""
        self._apply('tray_icon_size', size)
    
    def _on_tray_show_mode_color(self, state: bool):
        """Handle mode color visibility toggle."""
        self._apply('tray_icon_show_mode_color', state)
    
    def _on_tray_color_change(self, color):
        """Handle custom tray color change."""
        self._apply('tray_icon_color', color)
    
    def _refresh_tray_icon(self):
        """Refresh the tray icon with current settings."""
        # Import here to avoid circular import
        try:
            from tray_indicator import create_icon_image
            from config_manager import MODE_OFF
            mode = self.daemon.config_manager.get('mode', MODE_OFF)
            new_icon = create_icon_image(mode, self.daemon.config_manager)
            # The tray icon will be updated on next menu access
            # For immediate update, we need access to the icon object
            # This is a limitation of pystray
        except Exception as e:
            logger.warning(f"Could not refresh tray icon: {e}")
    
    # =========================================================================
    # TAB: Klavye
    # =========================================================================
    
    def _create_keyboard_tab(self):
        """Create the Keyboard settings tab."""
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        box.set_margin_top(10)
        box.set_margin_bottom(10)
        box.set_margin_start(10)
        box.set_margin_end(10)
        
        # Parlaklık
        box.pack_start(self._create_section("💡 Brightness"), False, False, 0)
        
        brightness_row = self._create_setting_row("Keyboard Brightness", "0% - 100%")
        brightness_slider = self._create_slider(
            self.daemon.config_manager.get('keyboard_brightness', 1.0) * 100,
            0, 100, 5,
            lambda val: self._apply('keyboard_brightness', val / 100)
        )
        brightness_row.pack_end(brightness_slider, False, False, 0)
        box.pack_start(brightness_row, False, False, 0)
        
        # Zone Renkleri
        box.pack_start(self._create_section("🎨 Zone Colors (Static Mode)"), False, False, 0)
        
        zone_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=20)
        zone_box.set_halign(Gtk.Align.CENTER)
        zone_box.set_margin_top(10)
        zone_box.set_margin_bottom(20)
        
        zone_colors = self.daemon.config_manager.get('static_colors_keyboard', [(255,255,255)]*4)
        zone_names = ["Left", "Center Left", "Center Right", "Right"]
        
        self.zone_buttons = []
        for i, name in enumerate(zone_names):
            zone_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
            zone_vbox.set_halign(Gtk.Align.CENTER)
            
            color = zone_colors[i] if i < len(zone_colors) else (255, 255, 255)
            btn = self._create_color_button(color, lambda c, idx=i: self._on_zone_color(idx, c))
            self.zone_buttons.append(btn)
            zone_vbox.pack_start(btn, False, False, 0)
            
            label = Gtk.Label(label=name)
            label.get_style_context().add_class("zone-label")
            zone_vbox.pack_start(label, False, False, 0)
            
            zone_box.pack_start(zone_vbox, False, False, 0)
        
        box.pack_start(zone_box, False, False, 0)
        
        # Hepsini Aynı Yap butonu
        all_same_btn = Gtk.Button(label="🔗 Make All Zones Same")
        all_same_btn.connect('clicked', self._on_all_zones_same)
        all_same_btn.set_halign(Gtk.Align.CENTER)
        box.pack_start(all_same_btn, False, False, 10)
        
        scroll.add(box)
        self.notebook.append_page(scroll, self._create_tab_label("⌨️", "Keyboard"))
    
    def _on_zone_color(self, zone: int, color: Tuple[int, int, int]):
        """Handle zone color change."""
        colors = list(self.daemon.config_manager.get('static_colors_keyboard', [(255,255,255)]*4))
        if 0 <= zone < len(colors):
            colors[zone] = color
            self._apply('static_colors_keyboard', colors)
    
    def _on_all_zones_same(self, btn):
        """Set all zones to the same color."""
        # Use first zone color
        color = self.zone_buttons[0]._current_color
        for i, btn in enumerate(self.zone_buttons):
            self._update_color_button(btn, color)
        self._apply('static_colors_keyboard', [color] * 4)
    
    # =========================================================================
    # TAB: Wiz Ampul
    # =========================================================================
    
    def _create_wiz_tab(self):
        """Create the Wiz bulb settings tab."""
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        box.set_margin_top(10)
        box.set_margin_bottom(10)
        box.set_margin_start(10)
        box.set_margin_end(10)
        
        # Bağlantı
        box.pack_start(self._create_section("🔌 Connection"), False, False, 0)
        
        ip_row = self._create_setting_row("IP Address", "Wiz bulb local network address")
        self.ip_entry = Gtk.Entry()
        self.ip_entry.set_text(self.daemon.config_manager.get('wiz_ip', '192.168.1.19'))
        self.ip_entry.set_size_request(180, -1)
        self.ip_entry.connect('changed', lambda e: self._apply('wiz_ip', e.get_text()))
        ip_row.pack_end(self.ip_entry, False, False, 0)
        box.pack_start(ip_row, False, False, 0)
        
        # Statik Renk
        box.pack_start(self._create_section("🎨 Static Color"), False, False, 0)
        
        wiz_color = self.daemon.config_manager.get('static_color_wiz', (255, 255, 255))
        color_row = self._create_setting_row("Bulb Color", "Color used in static mode")
        self.wiz_color_btn = self._create_color_button(wiz_color, lambda c: self._apply('static_color_wiz', c))
        color_row.pack_end(self.wiz_color_btn, False, False, 0)
        box.pack_start(color_row, False, False, 0)
        
        # Parlaklık
        box.pack_start(self._create_section("💡 Brightness"), False, False, 0)
        
        static_brightness_row = self._create_setting_row("Static Brightness", "Brightness level in static mode (%)")
        static_brightness_slider = self._create_slider(
            self.daemon.config_manager.get('wiz_static_brightness', 80),
            10, 100, 5,
            lambda val: self._apply('wiz_static_brightness', int(val))
        )
        static_brightness_row.pack_end(static_brightness_slider, False, False, 0)
        box.pack_start(static_brightness_row, False, False, 0)
        
        # Dinamik Parlaklık
        box.pack_start(self._create_section("🔄 Dynamic Brightness (Ambilight)"), False, False, 0)
        
        dynamic_row = self._create_setting_row("Dynamic Brightness", "Adjust brightness based on screen content")
        dynamic_switch = self._create_switch(
            self.daemon.config_manager.get('wiz_dynamic_brightness', True),
            lambda state: self._apply('wiz_dynamic_brightness', state)
        )
        dynamic_row.pack_end(dynamic_switch, False, False, 0)
        box.pack_start(dynamic_row, False, False, 0)
        
        multiplier_row = self._create_setting_row("Brightness Multiplier", "How screen brightness affects the bulb")
        multiplier_slider = self._create_slider(
            self.daemon.config_manager.get('wiz_brightness_multiplier', 1.0),
            0.1, 3.0, 0.1,
            lambda val: self._apply('wiz_brightness_multiplier', val)
        )
        multiplier_row.pack_end(multiplier_slider, False, False, 0)
        box.pack_start(multiplier_row, False, False, 0)
        
        min_brightness_row = self._create_setting_row("Minimum Brightness", "Lowest brightness level (%)")
        min_brightness_slider = self._create_slider(
            self.daemon.config_manager.get('wiz_min_brightness', 10),
            0, 50, 5,
            lambda val: self._apply('wiz_min_brightness', int(val))
        )
        min_brightness_row.pack_end(min_brightness_slider, False, False, 0)
        box.pack_start(min_brightness_row, False, False, 0)
        
        max_brightness_row = self._create_setting_row("Maximum Brightness", "Highest brightness level (%)")
        max_brightness_slider = self._create_slider(
            self.daemon.config_manager.get('wiz_max_brightness', 100),
            50, 100, 5,
            lambda val: self._apply('wiz_max_brightness', int(val))
        )
        max_brightness_row.pack_end(max_brightness_slider, False, False, 0)
        box.pack_start(max_brightness_row, False, False, 0)
        
        scroll.add(box)
        self.notebook.append_page(scroll, self._create_tab_label("💡", "Wiz Bulb"))
    
    # =========================================================================
    # TAB: Ambilight
    # =========================================================================
    
    def _create_ambilight_tab(self):
        """Create the Ambilight settings tab."""
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        box.set_margin_top(10)
        box.set_margin_bottom(10)
        box.set_margin_start(10)
        box.set_margin_end(10)
        
        # Renk İşleme
        box.pack_start(self._create_section("🎨 Color Processing"), False, False, 0)
        
        smoothing_row = self._create_setting_row("Smoothing", "Color transition smoothness (low=fast, high=smooth)")
        smoothing_slider = self._create_slider(
            self.daemon.config_manager.get('smoothing', 0.15),
            0.01, 0.5, 0.01,
            lambda val: self._apply('smoothing', val)
        )
        smoothing_row.pack_end(smoothing_slider, False, False, 0)
        box.pack_start(smoothing_row, False, False, 0)
        
        saturation_row = self._create_setting_row("Saturation Boost", "Increase color vibrancy")
        saturation_slider = self._create_slider(
            self.daemon.config_manager.get('saturation_boost', 1.2),
            1.0, 2.5, 0.1,
            lambda val: self._apply('saturation_boost', val)
        )
        saturation_row.pack_end(saturation_slider, False, False, 0)
        box.pack_start(saturation_row, False, False, 0)
        
        brightness_row = self._create_setting_row("Screen Brightness", "Ambilight master brightness")
        brightness_slider = self._create_slider(
            self.daemon.config_manager.get('brightness', 1.0),
            0.1, 1.5, 0.1,
            lambda val: self._apply('brightness', val)
        )
        brightness_row.pack_end(brightness_slider, False, False, 0)
        box.pack_start(brightness_row, False, False, 0)
        
        # Siyah Eşiği
        box.pack_start(self._create_section("⬛ Black Detection"), False, False, 0)
        
        black_row = self._create_setting_row("Black Threshold", "Colors below this value are treated as black")
        black_slider = self._create_slider(
            self.daemon.config_manager.get('black_threshold', 15),
            0, 50, 1,
            lambda val: self._apply('black_threshold', int(val))
        )
        black_row.pack_end(black_slider, False, False, 0)
        box.pack_start(black_row, False, False, 0)
        
        scroll.add(box)
        self.notebook.append_page(scroll, self._create_tab_label("🖥️", "Ambilight"))
    
    # =========================================================================
    # TAB: Ses Reaktif
    # =========================================================================
    
    def _create_audio_tab(self):
        """Create the Audio Reactive settings tab."""
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        box.set_margin_top(10)
        box.set_margin_bottom(10)
        box.set_margin_start(10)
        box.set_margin_end(10)
        
        # =============================================================
        # Ses Modu Seçimi (9 mod)
        # =============================================================
        box.pack_start(self._create_section("🎵 Audio Mode"), False, False, 0)
        
        mode_row = self._create_setting_row("Algorithm", "How audio is converted to colors")
        self.audio_mode_combo = Gtk.ComboBoxText()
        audio_modes = [
            (AUDIO_MODE_BASS, "🎸 Bass Pulse"),
            (AUDIO_MODE_SPECTRUM, "🌈 Spectrum"),
            (AUDIO_MODE_ADAPTIVE, "🎵 Adaptive"),
            (AUDIO_MODE_STROBE, "⚡ Strobe/Flash"),
            (AUDIO_MODE_COLOR_FADE, "🔀 Color Fade"),
            (AUDIO_MODE_VU_METER, "📊 VU Meter"),
            (AUDIO_MODE_RAINBOW_REACT, "🌈 Rainbow React"),
            (AUDIO_MODE_DUAL_COLOR, "🔄 Dual Color"),
            (AUDIO_MODE_FREQ_SPLIT, "🎚️ Frequency Split"),
        ]
        for mode_id, mode_name in audio_modes:
            self.audio_mode_combo.append(mode_id, mode_name)
        self.audio_mode_combo.set_active_id(self.daemon.config_manager.get('audio_mode', AUDIO_MODE_SPECTRUM))
        self.audio_mode_combo.connect('changed', self._on_audio_mode_change)
        mode_row.pack_end(self.audio_mode_combo, False, False, 0)
        box.pack_start(mode_row, False, False, 0)
        
        # =============================================================
        # Gelişmiş Ayarlar
        # =============================================================
        box.pack_start(self._create_section("⚙️ Advanced Settings"), False, False, 0)
        
        # Hassasiyet
        sensitivity_row = self._create_setting_row("Audio Sensitivity", "Response intensity to sound")
        sensitivity_slider = self._create_slider(
            self.daemon.config_manager.get('audio_sensitivity', 1.0),
            0.2, 3.0, 0.1,
            lambda val: self._apply('audio_sensitivity', val)
        )
        sensitivity_row.pack_end(sensitivity_slider, False, False, 0)
        box.pack_start(sensitivity_row, False, False, 0)
        
        # Beat Eşiği
        beat_row = self._create_setting_row("Beat Threshold", "Beat detection sensitivity (low=more sensitive)")
        beat_slider = self._create_slider(
            self.daemon.config_manager.get('audio_beat_threshold', 1.5),
            0.5, 3.0, 0.1,
            lambda val: self._apply('audio_beat_threshold', val)
        )
        beat_row.pack_end(beat_slider, False, False, 0)
        box.pack_start(beat_row, False, False, 0)
        
        # Yumuşatma
        smooth_row = self._create_setting_row("Smoothing", "Color transition smoothness")
        smooth_slider = self._create_slider(
            self.daemon.config_manager.get('audio_smoothing', 0.3),
            0.1, 0.9, 0.05,
            lambda val: self._apply('audio_smoothing', val)
        )
        smooth_row.pack_end(smooth_slider, False, False, 0)
        box.pack_start(smooth_row, False, False, 0)
        
        # Tepki Hızı
        speed_row = self._create_setting_row("Reaction Speed", "Light response speed")
        speed_combo = Gtk.ComboBoxText()
        speed_combo.append('slow', "🐢 Slow")
        speed_combo.append('medium', "🚶 Normal")
        speed_combo.append('fast', "🏃 Fast")
        speed_combo.set_active_id(self.daemon.config_manager.get('audio_reaction_speed', 'medium'))
        speed_combo.connect('changed', lambda c: self._apply('audio_reaction_speed', c.get_active_id()))
        speed_row.pack_end(speed_combo, False, False, 0)
        box.pack_start(speed_row, False, False, 0)
        
        # =============================================================
        # Mod-Özel Ayarlar (Dinamik panel)
        # =============================================================
        box.pack_start(self._create_section("🎨 Mode Customization"), False, False, 0)
        
        # Container for mode-specific settings
        self.audio_mode_settings_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        box.pack_start(self.audio_mode_settings_box, False, False, 0)
        
        # Populate initial mode settings
        self._update_audio_mode_settings()
        
        # =============================================================
        # Klavye Parlaklık Ayarları
        # =============================================================
        box.pack_start(self._create_section("⌨️ Keyboard Brightness"), False, False, 0)
        
        kb_min_row = self._create_setting_row("Min. Brightness", "When silent")
        kb_min_slider = self._create_slider(
            self.daemon.config_manager.get('audio_min_brightness_keyboard', 0.1),
            0.0, 1.0, 0.05,
            lambda val: self._apply('audio_min_brightness_keyboard', val)
        )
        kb_min_row.pack_end(kb_min_slider, False, False, 0)
        box.pack_start(kb_min_row, False, False, 0)
        
        kb_max_row = self._create_setting_row("Max. Brightness", "Loudest audio")
        kb_max_slider = self._create_slider(
            self.daemon.config_manager.get('audio_max_brightness_keyboard', 1.0),
            0.1, 1.0, 0.05,
            lambda val: self._apply('audio_max_brightness_keyboard', val)
        )
        kb_max_row.pack_end(kb_max_slider, False, False, 0)
        box.pack_start(kb_max_row, False, False, 0)
        
        kb_mult_row = self._create_setting_row("Multiplier", "Brightness multiplier")
        kb_mult_slider = self._create_slider(
            self.daemon.config_manager.get('audio_brightness_multiplier_keyboard', 1.0),
            0.1, 5.0, 0.1,
            lambda val: self._apply('audio_brightness_multiplier_keyboard', val)
        )
        kb_mult_row.pack_end(kb_mult_slider, False, False, 0)
        box.pack_start(kb_mult_row, False, False, 0)

        # =============================================================
        # Ampul Parlaklık Ayarları
        # =============================================================
        box.pack_start(self._create_section("💡 Bulb Brightness"), False, False, 0)
        
        wiz_min_row = self._create_setting_row("Min. Brightness", "When silent")
        wiz_min_slider = self._create_slider(
            self.daemon.config_manager.get('audio_min_brightness_wiz', 0.1),
            0.0, 1.0, 0.05,
            lambda val: self._apply('audio_min_brightness_wiz', val)
        )
        wiz_min_row.pack_end(wiz_min_slider, False, False, 0)
        box.pack_start(wiz_min_row, False, False, 0)
        
        wiz_max_row = self._create_setting_row("Max. Brightness", "Loudest audio")
        wiz_max_slider = self._create_slider(
            self.daemon.config_manager.get('audio_max_brightness_wiz', 1.0),
            0.1, 1.0, 0.05,
            lambda val: self._apply('audio_max_brightness_wiz', val)
        )
        wiz_max_row.pack_end(wiz_max_slider, False, False, 0)
        box.pack_start(wiz_max_row, False, False, 0)
        
        wiz_mult_row = self._create_setting_row("Multiplier", "Brightness multiplier")
        wiz_mult_slider = self._create_slider(
            self.daemon.config_manager.get('audio_brightness_multiplier_wiz', 1.0),
            0.1, 5.0, 0.1,
            lambda val: self._apply('audio_brightness_multiplier_wiz', val)
        )
        wiz_mult_row.pack_end(wiz_mult_slider, False, False, 0)
        box.pack_start(wiz_mult_row, False, False, 0)
        
        # =============================================================
        # Ses Kaynağı
        # =============================================================
        box.pack_start(self._create_section("🎤 Audio Source"), False, False, 0)
        
        source_row = self._create_setting_row("Input Source", "Choose which audio to listen to")
        source_combo = Gtk.ComboBoxText()
        sources = [
            (AUDIO_SOURCE_MONITOR, "🖥️ System Audio"),
            (AUDIO_SOURCE_MICROPHONE, "🎤 Microphone"),
        ]
        for src_id, src_name in sources:
            source_combo.append(src_id, src_name)
        source_combo.set_active_id(self.daemon.config_manager.get('audio_source_type', AUDIO_SOURCE_MONITOR))
        source_combo.connect('changed', lambda c: self._apply('audio_source_type', c.get_active_id()))
        source_row.pack_end(source_combo, False, False, 0)
        box.pack_start(source_row, False, False, 0)
        
        scroll.add(box)
        self.notebook.append_page(scroll, self._create_tab_label("🎵", "Audio"))
    
    def _on_audio_mode_change(self, combo):
        """Handle audio mode change."""
        mode = combo.get_active_id()
        self._apply('audio_mode', mode)
        self._update_audio_mode_settings()
    
    def _update_audio_mode_settings(self):
        """Update the mode-specific settings panel based on selected audio mode."""
        # Clear existing
        for child in self.audio_mode_settings_box.get_children():
            child.destroy()
        
        mode = self.daemon.config_manager.get('audio_mode', AUDIO_MODE_SPECTRUM)
        
        if mode == AUDIO_MODE_BASS:
            # Bass Pulse - Renk, beat flash, yoğunluk
            color_row = self._create_setting_row("Pulse Color", "Bass pulse color")
            color = self.daemon.config_manager.get('audio_bass_color', (255, 0, 0))
            color_btn = self._create_color_button(color, lambda c: self._apply('audio_bass_color', c))
            color_row.pack_end(color_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(color_row, False, False, 0)
            
            beat_row = self._create_setting_row("Beat Flash", "Flash on beat")
            beat_switch = self._create_switch(
                self.daemon.config_manager.get('audio_bass_use_beat_flash', True),
                lambda s: self._apply('audio_bass_use_beat_flash', s)
            )
            beat_row.pack_end(beat_switch, False, False, 0)
            self.audio_mode_settings_box.pack_start(beat_row, False, False, 0)
            
            intensity_row = self._create_setting_row("Intensity", "Pulse strength multiplier")
            intensity_slider = self._create_slider(
                self.daemon.config_manager.get('audio_bass_intensity', 1.0),
                0.5, 2.0, 0.1,
                lambda val: self._apply('audio_bass_intensity', val)
            )
            intensity_row.pack_end(intensity_slider, False, False, 0)
            self.audio_mode_settings_box.pack_start(intensity_row, False, False, 0)
        
        elif mode == AUDIO_MODE_SPECTRUM:
            # Spectrum - 4 zone rengi
            bass_row = self._create_setting_row("Bass Color", "Zone 1 - Low frequency")
            bass_color = self.daemon.config_manager.get('audio_spectrum_bass_color', (255, 50, 0))
            bass_btn = self._create_color_button(bass_color, lambda c: self._apply('audio_spectrum_bass_color', c))
            bass_row.pack_end(bass_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(bass_row, False, False, 0)
            
            lowmid_row = self._create_setting_row("Low-Mid Color", "Zone 2 - Low-mid frequency")
            lowmid_color = self.daemon.config_manager.get('audio_spectrum_lowmid_color', (255, 200, 0))
            lowmid_btn = self._create_color_button(lowmid_color, lambda c: self._apply('audio_spectrum_lowmid_color', c))
            lowmid_row.pack_end(lowmid_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(lowmid_row, False, False, 0)
            
            midhigh_row = self._create_setting_row("Mid-High Color", "Zone 3 - Mid-high frequency")
            midhigh_color = self.daemon.config_manager.get('audio_spectrum_midhigh_color', (0, 200, 255))
            midhigh_btn = self._create_color_button(midhigh_color, lambda c: self._apply('audio_spectrum_midhigh_color', c))
            midhigh_row.pack_end(midhigh_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(midhigh_row, False, False, 0)
            
            high_row = self._create_setting_row("High Color", "Zone 4 - High frequency")
            high_color = self.daemon.config_manager.get('audio_spectrum_high_color', (150, 0, 255))
            high_btn = self._create_color_button(high_color, lambda c: self._apply('audio_spectrum_high_color', c))
            high_row.pack_end(high_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(high_row, False, False, 0)
        
        elif mode == AUDIO_MODE_ADAPTIVE:
            # Adaptive - Cool/warm renkler, beat flash, range
            cool_row = self._create_setting_row("Cool Color", "Low energy color")
            cool_color = self.daemon.config_manager.get('audio_adaptive_cool_color', (0, 100, 255))
            cool_btn = self._create_color_button(cool_color, lambda c: self._apply('audio_adaptive_cool_color', c))
            cool_row.pack_end(cool_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(cool_row, False, False, 0)
            
            warm_row = self._create_setting_row("Warm Color", "High energy color")
            warm_color = self.daemon.config_manager.get('audio_adaptive_warm_color', (255, 50, 0))
            warm_btn = self._create_color_button(warm_color, lambda c: self._apply('audio_adaptive_warm_color', c))
            warm_row.pack_end(warm_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(warm_row, False, False, 0)
            
            beat_row = self._create_setting_row("Beat Flash", "Flash on beat")
            beat_switch = self._create_switch(
                self.daemon.config_manager.get('audio_adaptive_beat_flash', True),
                lambda s: self._apply('audio_adaptive_beat_flash', s)
            )
            beat_row.pack_end(beat_switch, False, False, 0)
            self.audio_mode_settings_box.pack_start(beat_row, False, False, 0)
            
            range_row = self._create_setting_row("Color Range", "Color transition width")
            range_slider = self._create_slider(
                self.daemon.config_manager.get('audio_adaptive_color_range', 1.0),
                0.5, 1.5, 0.1,
                lambda val: self._apply('audio_adaptive_color_range', val)
            )
            range_row.pack_end(range_slider, False, False, 0)
            self.audio_mode_settings_box.pack_start(range_row, False, False, 0)
        elif mode == AUDIO_MODE_STROBE:
            # Strobe - Renk, süre, soğuma
            color_row = self._create_setting_row("Flash Color", "Strobe color")
            color = self.daemon.config_manager.get('audio_strobe_color', (255, 255, 255))
            color_btn = self._create_color_button(color, lambda c: self._apply('audio_strobe_color', c))
            color_row.pack_end(color_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(color_row, False, False, 0)
            
            dur_row = self._create_setting_row("Flash Duration", "In seconds")
            dur_slider = self._create_slider(
                self.daemon.config_manager.get('audio_strobe_duration', 0.08),
                0.02, 0.3, 0.01,
                lambda val: self._apply('audio_strobe_duration', val)
            )
            dur_row.pack_end(dur_slider, False, False, 0)
            self.audio_mode_settings_box.pack_start(dur_row, False, False, 0)
            
            cool_row = self._create_setting_row("Cooldown", "Min. wait between flashes")
            cool_slider = self._create_slider(
                self.daemon.config_manager.get('audio_strobe_cooldown', 0.1),
                0.05, 0.5, 0.01,
                lambda val: self._apply('audio_strobe_cooldown', val)
            )
            cool_row.pack_end(cool_slider, False, False, 0)
            self.audio_mode_settings_box.pack_start(cool_row, False, False, 0)
        
        elif mode == AUDIO_MODE_COLOR_FADE:
            # Color Fade - 2 renk, mod
            start_row = self._create_setting_row("Start Color", "At low energy")
            start_color = self.daemon.config_manager.get('audio_color_fade_start', (0, 0, 255))
            start_btn = self._create_color_button(start_color, lambda c: self._apply('audio_color_fade_start', c))
            start_row.pack_end(start_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(start_row, False, False, 0)
            
            end_row = self._create_setting_row("End Color", "At high energy")
            end_color = self.daemon.config_manager.get('audio_color_fade_end', (255, 0, 0))
            end_btn = self._create_color_button(end_color, lambda c: self._apply('audio_color_fade_end', c))
            end_row.pack_end(end_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(end_row, False, False, 0)
            
            fade_mode_row = self._create_setting_row("Transition Mode", "Color transition trigger")
            fade_combo = Gtk.ComboBoxText()
            fade_combo.append('energy', "📊 Energy Level")
            fade_combo.append('beat', "🥁 Beat Detection")
            fade_combo.set_active_id(self.daemon.config_manager.get('audio_color_fade_mode', 'energy'))
            fade_combo.connect('changed', lambda c: self._apply('audio_color_fade_mode', c.get_active_id()))
            fade_mode_row.pack_end(fade_combo, False, False, 0)
            self.audio_mode_settings_box.pack_start(fade_mode_row, False, False, 0)
        
        elif mode == AUDIO_MODE_VU_METER:
            # VU Meter - Yön, renkler
            dir_row = self._create_setting_row("VU Direction", "Which direction to grow")
            dir_combo = Gtk.ComboBoxText()
            dir_combo.append('left', "⬅️ Left to Right")
            dir_combo.append('right', "➡️ Right to Left")
            dir_combo.append('center', "↔️ From Center")
            dir_combo.set_active_id(self.daemon.config_manager.get('audio_vu_direction', 'left'))
            dir_combo.connect('changed', lambda c: self._apply('audio_vu_direction', c.get_active_id()))
            dir_row.pack_end(dir_combo, False, False, 0)
            self.audio_mode_settings_box.pack_start(dir_row, False, False, 0)
            
            low_row = self._create_setting_row("Low Color", "Low volume level")
            low_color = self.daemon.config_manager.get('audio_vu_color_low', (0, 255, 0))
            low_btn = self._create_color_button(low_color, lambda c: self._apply('audio_vu_color_low', c))
            low_row.pack_end(low_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(low_row, False, False, 0)
            
            mid_row = self._create_setting_row("Mid Color", "Mid volume level")
            mid_color = self.daemon.config_manager.get('audio_vu_color_mid', (255, 255, 0))
            mid_btn = self._create_color_button(mid_color, lambda c: self._apply('audio_vu_color_mid', c))
            mid_row.pack_end(mid_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(mid_row, False, False, 0)
            
            high_row = self._create_setting_row("High Color", "High volume level")
            high_color = self.daemon.config_manager.get('audio_vu_color_high', (255, 0, 0))
            high_btn = self._create_color_button(high_color, lambda c: self._apply('audio_vu_color_high', c))
            high_row.pack_end(high_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(high_row, False, False, 0)
        
        elif mode == AUDIO_MODE_RAINBOW_REACT:
            # Rainbow React - Hız, enerji tepkisi
            speed_row = self._create_setting_row("Rainbow Speed", "Color rotation speed")
            speed_slider = self._create_slider(
                self.daemon.config_manager.get('audio_rainbow_speed', 1.0),
                0.1, 3.0, 0.1,
                lambda val: self._apply('audio_rainbow_speed', val)
            )
            speed_row.pack_end(speed_slider, False, False, 0)
            self.audio_mode_settings_box.pack_start(speed_row, False, False, 0)
            
            energy_row = self._create_setting_row("Energy Response", "Audio effect on brightness")
            energy_slider = self._create_slider(
                self.daemon.config_manager.get('audio_rainbow_energy_response', 0.5),
                0.0, 1.0, 0.1,
                lambda val: self._apply('audio_rainbow_energy_response', val)
            )
            energy_row.pack_end(energy_slider, False, False, 0)
            self.audio_mode_settings_box.pack_start(energy_row, False, False, 0)
        
        elif mode == AUDIO_MODE_DUAL_COLOR:
            # Dual Color - 2 renk, geçiş modu
            c1_row = self._create_setting_row("Color 1", "First color")
            c1_color = self.daemon.config_manager.get('audio_dual_color_1', (255, 0, 0))
            c1_btn = self._create_color_button(c1_color, lambda c: self._apply('audio_dual_color_1', c))
            c1_row.pack_end(c1_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(c1_row, False, False, 0)
            
            c2_row = self._create_setting_row("Color 2", "Second color")
            c2_color = self.daemon.config_manager.get('audio_dual_color_2', (0, 0, 255))
            c2_btn = self._create_color_button(c2_color, lambda c: self._apply('audio_dual_color_2', c))
            c2_row.pack_end(c2_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(c2_row, False, False, 0)
            
            switch_row = self._create_setting_row("Switch Mode", "Color switching style")
            switch_combo = Gtk.ComboBoxText()
            switch_combo.append('beat', "🥁 Switch on Beat")
            switch_combo.append('smooth', "🔀 Smooth Transition")
            switch_combo.set_active_id(self.daemon.config_manager.get('audio_dual_switch_mode', 'beat'))
            switch_combo.connect('changed', lambda c: self._apply('audio_dual_switch_mode', c.get_active_id()))
            switch_row.pack_end(switch_combo, False, False, 0)
            self.audio_mode_settings_box.pack_start(switch_row, False, False, 0)
        
        elif mode == AUDIO_MODE_FREQ_SPLIT:
            # Frequency Split - Bass/Treble renkleri, zone sayısı, karışım
            bass_row = self._create_setting_row("Bass Color", "Low frequencies")
            bass_color = self.daemon.config_manager.get('audio_freq_bass_color', (255, 50, 0))
            bass_btn = self._create_color_button(bass_color, lambda c: self._apply('audio_freq_bass_color', c))
            bass_row.pack_end(bass_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(bass_row, False, False, 0)
            
            treble_row = self._create_setting_row("Treble Color", "High frequencies")
            treble_color = self.daemon.config_manager.get('audio_freq_treble_color', (0, 200, 255))
            treble_btn = self._create_color_button(treble_color, lambda c: self._apply('audio_freq_treble_color', c))
            treble_row.pack_end(treble_btn, False, False, 0)
            self.audio_mode_settings_box.pack_start(treble_row, False, False, 0)
            
            zones_row = self._create_setting_row("Bass Zone Count", "How many zones for bass")
            zones_slider = self._create_slider(
                self.daemon.config_manager.get('audio_freq_bass_zones', 2),
                1, 3, 1,
                lambda val: self._apply('audio_freq_bass_zones', int(val))
            )
            zones_row.pack_end(zones_slider, False, False, 0)
            self.audio_mode_settings_box.pack_start(zones_row, False, False, 0)
            
            mix_row = self._create_setting_row("Mix Mode", "Zone color distribution")
            mix_combo = Gtk.ComboBoxText()
            mix_combo.append('split', "✂️ Split")
            mix_combo.append('blend', "🔀 Blend")
            mix_combo.set_active_id(self.daemon.config_manager.get('audio_freq_mix_mode', 'split'))
            mix_combo.connect('changed', lambda c: self._apply('audio_freq_mix_mode', c.get_active_id()))
            mix_row.pack_end(mix_combo, False, False, 0)
            self.audio_mode_settings_box.pack_start(mix_row, False, False, 0)
        
        else:
            # Spectrum, Adaptive - minimal settings, just info
            info = Gtk.Label(label="No additional customization for this mode.")
            info.set_opacity(0.6)
            info.set_halign(Gtk.Align.START)
            self.audio_mode_settings_box.pack_start(info, False, False, 5)
        
        self.audio_mode_settings_box.show_all()
    
    # =========================================================================
    # TAB: Efektler
    # =========================================================================
    
    def _create_effects_tab(self):
        """Create the Effects settings tab."""
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        box.set_margin_top(10)
        box.set_margin_bottom(10)
        box.set_margin_start(10)
        box.set_margin_end(10)
        
        # Efekt Seçimi
        box.pack_start(self._create_section("✨ Effect Type"), False, False, 0)
        
        effect_row = self._create_setting_row("Active Effect", "Which animation to run")
        effect_combo = Gtk.ComboBoxText()
        effects = [
            ('rainbow', "🌈 Rainbow Wave"),
            ('breathing', "💨 Breathing"),
            ('pulse', "💓 Pulse"),
            ('fire', "🔥 Fire"),
            ('wave', "🌊 Color Wave"),
        ]
        for effect_id, effect_name in effects:
            effect_combo.append(effect_id, effect_name)
        effect_combo.set_active_id(self.daemon.config_manager.get('effect_type', 'rainbow'))
        effect_combo.connect('changed', lambda c: self._apply('effect_type', c.get_active_id()))
        effect_row.pack_end(effect_combo, False, False, 0)
        box.pack_start(effect_row, False, False, 0)
        
        # Hız
        box.pack_start(self._create_section("⏱️ Timing"), False, False, 0)
        
        speed_row = self._create_setting_row("Animation Speed", "Effects speed")
        speed_slider = self._create_slider(
            self.daemon.config_manager.get('effect_speed', 1.0),
            0.1, 3.0, 0.1,
            lambda val: self._apply('effect_speed', val)
        )
        speed_row.pack_end(speed_slider, False, False, 0)
        box.pack_start(speed_row, False, False, 0)
        
        # Efekt Rengi
        box.pack_start(self._create_section("🎨 Effect Color"), False, False, 0)
        
        effect_color = self.daemon.config_manager.get('effect_color', (255, 0, 0))
        color_row = self._create_setting_row("Base Color", "For Breathing, Pulse, Wave effects")
        self.effect_color_btn = self._create_color_button(effect_color, lambda c: self._apply('effect_color', c))
        color_row.pack_end(self.effect_color_btn, False, False, 0)
        box.pack_start(color_row, False, False, 0)
        
        scroll.add(box)
        self.notebook.append_page(scroll, self._create_tab_label("✨", "Effects"))
    
    # =========================================================================
    # TAB: Hazır Şemalar
    # =========================================================================
    
    def _create_presets_tab(self):
        """Create the Presets tab."""
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        box.set_margin_top(10)
        box.set_margin_bottom(10)
        box.set_margin_start(10)
        box.set_margin_end(10)
        
        # =====================================================================
        # Built-in Presets Section
        # =====================================================================
        box.pack_start(self._create_section("🌈 Color Presets"), False, False, 0)
        
        desc = Gtk.Label(label="Click a preset to apply to all devices")
        desc.set_opacity(0.7)
        desc.set_halign(Gtk.Align.START)
        box.pack_start(desc, False, False, 5)
        
        # Preset grid
        preset_grid = Gtk.Grid()
        preset_grid.set_column_spacing(10)
        preset_grid.set_row_spacing(10)
        preset_grid.set_halign(Gtk.Align.CENTER)
        preset_grid.set_margin_top(20)
        
        presets = [
            ('rainbow', '🌈', 'Rainbow'),
            ('fire', '🔥', 'Fire'),
            ('ocean', '🌊', 'Ocean'),
            ('forest', '🌲', 'Forest'),
            ('sunset', '🌅', 'Sunset'),
            ('white', '⚪', 'Pure White'),
        ]
        
        for i, (preset_id, icon, name) in enumerate(presets):
            btn = Gtk.Button()
            btn.get_style_context().add_class("preset-button")
            
            btn_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
            
            icon_label = Gtk.Label()
            icon_label.set_markup(f"<span size='xx-large'>{icon}</span>")
            btn_box.pack_start(icon_label, False, False, 0)
            
            name_label = Gtk.Label(label=name)
            btn_box.pack_start(name_label, False, False, 0)
            
            # Color preview
            if preset_id in COLOR_PRESETS:
                _, colors, wiz_color = COLOR_PRESETS[preset_id]
                preview_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
                preview_box.set_halign(Gtk.Align.CENTER)
                for color in colors[:4]:
                    color_dot = Gtk.DrawingArea()
                    color_dot.set_size_request(12, 12)
                    r, g, b = color
                    color_dot.connect('draw', lambda w, cr, r=r, g=g, b=b: self._draw_color_dot(cr, r, g, b))
                    preview_box.pack_start(color_dot, False, False, 0)
                btn_box.pack_start(preview_box, False, False, 5)
            
            btn.add(btn_box)
            btn.connect('clicked', lambda b, pid=preset_id: self._on_preset_click(pid))
            
            row = i // 3
            col = i % 3
            preset_grid.attach(btn, col, row, 1, 1)
        
        box.pack_start(preset_grid, False, False, 0)
        
        # =====================================================================
        # User Schemas Section
        # =====================================================================
        box.pack_start(self._create_section("⭐ My Schemas"), False, False, 20)
        
        # Save new schema button
        save_btn = Gtk.Button(label="➕ Save Current Colors as New Schema")
        save_btn.get_style_context().add_class("suggested-action")
        save_btn.connect('clicked', self._show_save_schema_dialog)
        save_btn.set_halign(Gtk.Align.CENTER)
        save_btn.set_margin_top(10)
        save_btn.set_margin_bottom(15)
        box.pack_start(save_btn, False, False, 0)
        
        # User schemas list container
        self.user_schemas_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.user_schemas_box.set_halign(Gtk.Align.FILL)
        box.pack_start(self.user_schemas_box, False, False, 0)
        
        # Populate user schemas
        self._refresh_user_schemas_list()
        
        scroll.add(box)
        self.notebook.append_page(scroll, self._create_tab_label("🎨", "Schemas"))
    
    def _show_save_schema_dialog(self, btn):
        """Show dialog to save current colors as a new schema."""
        dialog = Gtk.Dialog(
            title="Save New Schema",
            parent=self,
            flags=Gtk.DialogFlags.MODAL | Gtk.DialogFlags.DESTROY_WITH_PARENT
        )
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Save", Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.OK)
        dialog.set_default_size(350, -1)
        
        content = dialog.get_content_area()
        content.set_margin_top(15)
        content.set_margin_bottom(15)
        content.set_margin_start(15)
        content.set_margin_end(15)
        content.set_spacing(15)
        
        # Schema name entry
        name_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        name_label = Gtk.Label(label="Schema Name:")
        name_entry = Gtk.Entry()
        name_entry.set_placeholder_text("E.g.: Night Mode")
        name_entry.set_activates_default(True)
        name_box.pack_start(name_label, False, False, 0)
        name_box.pack_start(name_entry, True, True, 0)
        content.pack_start(name_box, False, False, 0)
        
        # Color preview
        preview_label = Gtk.Label(label="Colors to save:")
        preview_label.set_halign(Gtk.Align.START)
        content.pack_start(preview_label, False, False, 0)
        
        preview_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        preview_box.set_halign(Gtk.Align.CENTER)
        
        # Current keyboard colors
        keyboard_colors = self.daemon.config_manager.get('static_colors_keyboard', [(255,255,255)]*4)
        for color in keyboard_colors:
            color_dot = Gtk.DrawingArea()
            color_dot.set_size_request(30, 30)
            r, g, b = color
            color_dot.connect('draw', lambda w, cr, r=r, g=g, b=b: self._draw_color_preview(cr, r, g, b))
            preview_box.pack_start(color_dot, False, False, 0)
        
        # Wiz color
        wiz_color = self.daemon.config_manager.get('static_color_wiz', (255, 255, 255))
        wiz_dot = Gtk.DrawingArea()
        wiz_dot.set_size_request(30, 30)
        r, g, b = wiz_color
        wiz_dot.connect('draw', lambda w, cr, r=r, g=g, b=b: self._draw_color_preview(cr, r, g, b))
        preview_box.pack_start(Gtk.Label(label=" + 💡"), False, False, 5)
        preview_box.pack_start(wiz_dot, False, False, 0)
        
        content.pack_start(preview_box, False, False, 0)
        
        dialog.show_all()
        
        response = dialog.run()
        schema_name = name_entry.get_text().strip()
        dialog.destroy()
        
        if response == Gtk.ResponseType.OK and schema_name:
            # Save the schema
            keyboard_colors = self.daemon.config_manager.get('static_colors_keyboard', [(255,255,255)]*4)
            wiz_color = self.daemon.config_manager.get('static_color_wiz', (255, 255, 255))
            
            if self.daemon.config_manager.save_user_schema(schema_name, keyboard_colors, wiz_color):
                self.daemon.config_manager.save_config()  # Persist immediately
                self._refresh_user_schemas_list()
                self.status_label.set_markup(f"<span color='#3ba55d'>✓ Schema '{schema_name}' saved</span>")
            else:
                self.status_label.set_markup("<span color='#ed4245'>✗ Failed to save schema</span>")
    
    def _draw_color_preview(self, cr, r, g, b):
        """Draw a larger color preview."""
        cr.set_source_rgb(r/255, g/255, b/255)
        cr.rectangle(0, 0, 30, 30)
        cr.fill()
        # Border
        cr.set_source_rgb(0.4, 0.4, 0.4)
        cr.set_line_width(1)
        cr.rectangle(0.5, 0.5, 29, 29)
        cr.stroke()
    
    def _refresh_user_schemas_list(self):
        """Refresh the user schemas list."""
        # Clear existing
        for child in self.user_schemas_box.get_children():
            child.destroy()
        
        user_schemas = self.daemon.config_manager.get_user_schemas()
        
        if not user_schemas:
            empty_label = Gtk.Label(label="No saved schemas yet")
            empty_label.set_opacity(0.5)
            self.user_schemas_box.pack_start(empty_label, False, False, 10)
        else:
            for name, schema_data in user_schemas.items():
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                row.get_style_context().add_class("user-schema-row")
                row.set_margin_start(20)
                row.set_margin_end(20)
                
                # Schema name and apply button
                apply_btn = Gtk.Button(label=f"⭐ {name}")
                apply_btn.set_tooltip_text("Apply schema")
                apply_btn.connect('clicked', lambda b, n=name: self._on_user_schema_click(n))
                row.pack_start(apply_btn, False, False, 0)
                
                # Color preview
                preview_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
                if 'keyboard_colors' in schema_data:
                    for color in schema_data['keyboard_colors'][:4]:
                        color_dot = Gtk.DrawingArea()
                        color_dot.set_size_request(15, 15)
                        r, g, b = color
                        color_dot.connect('draw', lambda w, cr, r=r, g=g, b=b: self._draw_color_dot(cr, r, g, b))
                        preview_box.pack_start(color_dot, False, False, 0)
                row.pack_start(preview_box, True, True, 0)
                
                # Delete button
                delete_btn = Gtk.Button(label="🗑️")
                delete_btn.set_tooltip_text("Delete schema")
                delete_btn.get_style_context().add_class("destructive-action")
                delete_btn.connect('clicked', lambda b, n=name: self._on_delete_user_schema(n))
                row.pack_end(delete_btn, False, False, 0)
                
                self.user_schemas_box.pack_start(row, False, False, 0)
        
        self.user_schemas_box.show_all()
    
    def _on_user_schema_click(self, schema_name: str):
        """Apply a user schema."""
        if self.daemon.config_manager.apply_user_schema(schema_name):
            self.daemon.set_mode(MODE_STATIC)
            if self.daemon.config_manager.get('mode') == MODE_STATIC:
                self.daemon._apply_static_colors()
            
            # Update color buttons
            colors = self.daemon.config_manager.get('static_colors_keyboard')
            for i, btn in enumerate(self.zone_buttons):
                if i < len(colors):
                    self._update_color_button(btn, colors[i])
            
            wiz_color = self.daemon.config_manager.get('static_color_wiz')
            self._update_color_button(self.wiz_color_btn, wiz_color)
            
            self.status_label.set_markup(f"<span color='#3ba55d'>✓ Schema '{schema_name}' applied</span>")
    
    def _on_delete_user_schema(self, schema_name: str):
        """Delete a user schema with confirmation."""
        dialog = Gtk.MessageDialog(
            parent=self,
            flags=Gtk.DialogFlags.MODAL | Gtk.DialogFlags.DESTROY_WITH_PARENT,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text=f"Are you sure you want to delete the '{schema_name}' schema?"
        )
        dialog.format_secondary_text("This action cannot be undone.")
        
        response = dialog.run()
        dialog.destroy()
        
        if response == Gtk.ResponseType.YES:
            if self.daemon.config_manager.delete_user_schema(schema_name):
                self.daemon.config_manager.save_config()  # Persist immediately
                self._refresh_user_schemas_list()
                self.status_label.set_markup(f"<span color='#faa61a'>🗑️ Schema '{schema_name}' deleted</span>")
    
    def _draw_color_dot(self, cr, r, g, b):
        """Draw a color dot."""
        cr.set_source_rgb(r/255, g/255, b/255)
        cr.arc(6, 6, 5, 0, 2 * 3.14159)
        cr.fill()
    
    def _on_preset_click(self, preset_id: str):
        """Apply a preset."""
        self.daemon.config_manager.apply_preset(preset_id)
        self.daemon.set_mode(MODE_STATIC)
        if self.daemon.config_manager.get('mode') == MODE_STATIC:
            self.daemon._apply_static_colors()
        
        # Update color buttons
        colors = self.daemon.config_manager.get('static_colors_keyboard')
        for i, btn in enumerate(self.zone_buttons):
            if i < len(colors):
                self._update_color_button(btn, colors[i])
        
        wiz_color = self.daemon.config_manager.get('static_color_wiz')
        self._update_color_button(self.wiz_color_btn, wiz_color)
    
    # =========================================================================
    # Footer
    # =========================================================================
    
    def _create_footer(self) -> Gtk.Box:
        """Create the footer with action buttons."""
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        footer.get_style_context().add_class("footer-box")
        
        # Status
        self.status_label = Gtk.Label()
        self.status_label.get_style_context().add_class("status-label")
        footer.pack_start(self.status_label, True, True, 0)
        
        # Buttons
        discard_btn = Gtk.Button(label="↩️ Cancel")
        discard_btn.get_style_context().add_class("flat")
        discard_btn.connect('clicked', self._on_discard)
        footer.pack_end(discard_btn, False, False, 0)
        
        save_btn = Gtk.Button(label="💾 Save")
        save_btn.get_style_context().add_class("suggested-action")
        save_btn.connect('clicked', self._on_save)
        footer.pack_end(save_btn, False, False, 0)
        
        close_btn = Gtk.Button(label="❌ Close")
        close_btn.connect('clicked', lambda b: self.hide())
        footer.pack_end(close_btn, False, False, 0)
        
        return footer
    
    # =========================================================================
    # Helpers
    # =========================================================================
    
    def _apply(self, key: str, value):
        """Apply a config change (without saving)."""
        self.daemon.config_manager.apply(key, value)
        self.status_label.set_markup("<span color='#faa61a'>● Unsaved changes</span>")
        
        # Apply immediately for visual feedback
        mode = self.daemon.config_manager.get('mode')
        if mode == MODE_STATIC:
            if key in ['static_colors_keyboard', 'static_color_wiz', 'keyboard_brightness', 'wiz_static_brightness']:
                self.daemon._apply_static_colors()
    
    def _on_save(self, btn):
        """Save configuration."""
        self.daemon.config_manager.save_config()
        self.status_label.set_markup("<span color='#3ba55d'>✓ Settings saved</span>")
        GLib.timeout_add(3000, lambda: self.status_label.set_text(""))
    
    def _on_discard(self, btn):
        """Discard changes."""
        self.daemon.config_manager.discard_changes()
        self.status_label.set_markup("<span color='#8e9297'>↩️ Changes discarded</span>")
        GLib.timeout_add(2000, lambda: self.hide())
    
    def _on_delete(self, widget, event):
        """Hide instead of destroy."""
        self.hide()
        return True


if __name__ == "__main__":
    # Test window standalone
    import sys
    
    class MockDaemon:
        class MockConfig:
            def get(self, key, default=None):
                defaults = {
                    'mode': MODE_OFF,
                    'keyboard_enabled': True,
                    'wiz_enabled': True,
                    'keyboard_brightness': 1.0,
                    'static_colors_keyboard': [(255,0,0), (255,255,0), (0,0,255), (128,0,255)],
                    'static_color_wiz': (255, 255, 255),
                    'wiz_static_brightness': 80,
                }
                return defaults.get(key, default)
            def set(self, key, value): pass
            def apply(self, key, value): pass
            def save_config(self): pass
            def discard_changes(self): pass
            def apply_preset(self, name): pass
        
        config_manager = MockConfig()
        def set_mode(self, m): pass
        def set_keyboard_enabled(self, e): pass
        def set_wiz_enabled(self, e): pass
        def _apply_static_colors(self): pass
    
    win = SettingsWindow(MockDaemon())
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()
