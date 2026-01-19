"""
Screen capture module using PipeWire ScreenCast portal
Works with Wayland (GNOME, KDE, etc.)
"""

import gi
gi.require_version('Gst', '1.0')
gi.require_version('GstApp', '1.0')
from gi.repository import Gst, GstApp, GLib

import dbus
from dbus.mainloop.glib import DBusGMainLoop
from PIL import Image
import io
import threading
import time
from typing import Optional, Callable
import random
import os
import logging

from config import CAPTURE_WIDTH, CAPTURE_HEIGHT

logger = logging.getLogger(__name__)


class ScreenCapturePortal:
    """
    Screen capture using xdg-desktop-portal and PipeWire
    Works with Wayland compositors that support the ScreenCast portal
    """
    
    PORTAL_BUS_NAME = "org.freedesktop.portal.Desktop"
    PORTAL_OBJECT_PATH = "/org/freedesktop/portal/desktop"
    SCREENCAST_INTERFACE = "org.freedesktop.portal.ScreenCast"
    REQUEST_INTERFACE = "org.freedesktop.portal.Request"
    
    def __init__(self):
        logger.debug("Initializing ScreenCapturePortal...")
        
        # Set up DBus GLib main loop integration (may already be set by tray_indicator)
        # We call it anyway as it's safe to call multiple times
        try:
            DBusGMainLoop(set_as_default=True)
        except Exception as e:
            logger.debug(f"DBusGMainLoop already set or error: {e}")
        
        Gst.init(None)
        
        logger.debug("Connecting to session bus...")
        self._bus = dbus.SessionBus()
        logger.debug(f"Bus unique name: {self._bus.get_unique_name()}")
        
        self._portal = self._bus.get_object(
            self.PORTAL_BUS_NAME,
            self.PORTAL_OBJECT_PATH
        )
        self._screencast = dbus.Interface(
            self._portal,
            self.SCREENCAST_INTERFACE
        )
        logger.debug("Portal interface ready")
        
        self._session_path: Optional[str] = None
        self._pipewire_fd: Optional[int] = None
        self._pipewire_node: Optional[int] = None
        self._pipeline: Optional[Gst.Pipeline] = None
        self._latest_frame: Optional[Image.Image] = None
        self._frame_lock = threading.Lock()
        self._running = False
        self._mainloop: Optional[GLib.MainLoop] = None
        self._mainloop_thread: Optional[threading.Thread] = None
        
        # Generate unique request token
        self._request_counter = 0
        self._sender_name = self._bus.get_unique_name().replace(".", "_").replace(":", "")
    
    def _get_request_token(self) -> str:
        """Generate a unique request token"""
        self._request_counter += 1
        return f"ambilight_{self._sender_name}_{self._request_counter}_{random.randint(0, 999999)}"
    
    def _get_request_path(self, token: str) -> str:
        """Get the object path for a request"""
        sender = self._bus.get_unique_name().replace(".", "_").replace(":", "")
        return f"/org/freedesktop/portal/desktop/request/{sender}/{token}"
    
    def start(self) -> bool:
        """
        Start screen capture session
        Returns True if successful
        """
        logger.info("Starting screen capture session...")
        try:
            # Note: We use MainContext iteration for DBus signal handling
            # No need to create a separate mainloop thread
            
            # Create session
            if not self._create_session():
                return False
            
            # Select source (screen)
            if not self._select_sources():
                return False
            
            # Start the stream
            if not self._start_stream():
                return False
            
            # Create GStreamer pipeline
            if not self._create_pipeline():
                return False
            
            self._running = True
            return True
            
        except Exception as e:
            logger.error(f"Failed to start screen capture: {e}")
            return False
    
    def _wait_for_response(self, request_path: str, timeout: int = 30) -> Optional[dict]:
        """Wait for portal response using MainContext iteration"""
        logger.debug(f"Waiting for response on path: {request_path}")
        result = {"response": None, "received": False}
        
        def on_response(response, results):
            logger.debug(f"Received portal response: {response}")
            result["response"] = response
            result["results"] = results
            result["received"] = True
        
        logger.debug("Adding signal receiver...")
        self._bus.add_signal_receiver(
            on_response,
            signal_name="Response",
            dbus_interface=self.REQUEST_INTERFACE,
            path=request_path
        )
        logger.debug("Signal receiver added, iterating context...")
        
        # Use MainContext iteration instead of separate mainloop thread
        # This works with pystray's GTK main loop
        context = GLib.MainContext.default()
        start_time = time.time()
        
        while not result["received"] and (time.time() - start_time) < timeout:
            # Process pending events
            while context.pending():
                context.iteration(False)
            time.sleep(0.01)  # Small delay to avoid busy loop
        
        if not result["received"]:
            logger.warning(f"Timeout ({timeout}s) waiting for portal response")
            return None
        
        if result["response"] != 0:
            logger.error(f"Portal request failed with response: {result['response']}")
            return None
        
        logger.debug(f"Got results: {result.get('results', {})}")
        return result.get("results", {})
    
    def _create_session(self) -> bool:
        """Create a ScreenCast session"""
        logger.debug("Creating ScreenCast session...")
        token = self._get_request_token()
        session_token = self._get_request_token()
        request_path = self._get_request_path(token)
        
        logger.debug(f"Request token: {token}")
        logger.debug(f"Request path: {request_path}")
        
        options = {
            "handle_token": token,
            "session_handle_token": session_token,
        }
        
        logger.debug("Calling CreateSession...")
        self._screencast.CreateSession(options)
        logger.debug("CreateSession called, waiting for response...")
        
        results = self._wait_for_response(request_path, timeout=10)
        if results is None:
            logger.error("CreateSession failed - no response")
            return False
        
        self._session_path = str(results.get("session_handle", ""))
        logger.info(f"Session created: {self._session_path}")
        return bool(self._session_path)
    
    def _select_sources(self) -> bool:
        """Select which screen to capture"""
        token = self._get_request_token()
        request_path = self._get_request_path(token)
        
        options = {
            "handle_token": token,
            "types": dbus.UInt32(1),  # 1 = Monitor, 2 = Window
            "multiple": False,
            "cursor_mode": dbus.UInt32(2),  # 2 = Metadata (GNOME compatible)
        }
        
        self._screencast.SelectSources(
            dbus.ObjectPath(self._session_path),
            options
        )
        
        results = self._wait_for_response(request_path)
        return results is not None
    
    def _start_stream(self) -> bool:
        """Start the PipeWire stream"""
        token = self._get_request_token()
        request_path = self._get_request_path(token)
        
        options = {
            "handle_token": token,
        }
        
        self._screencast.Start(
            dbus.ObjectPath(self._session_path),
            "",  # parent_window
            options
        )
        
        results = self._wait_for_response(request_path)
        if results is None:
            return False
        
        streams = results.get("streams", [])
        if not streams:
            logger.error("No streams returned")
            return False
        
        # Get the PipeWire node ID
        self._pipewire_node = streams[0][0]
        logger.debug(f"PipeWire node: {self._pipewire_node}")
        
        # Get PipeWire fd
        self._pipewire_fd = self._screencast.OpenPipeWireRemote(
            dbus.ObjectPath(self._session_path),
            {}
        ).take()
        
        logger.debug(f"PipeWire FD: {self._pipewire_fd}")
        return True
    
    def _create_pipeline(self) -> bool:
        """Create GStreamer pipeline for frame capture"""
        pipeline_str = (
            f"pipewiresrc fd={self._pipewire_fd} path={self._pipewire_node} ! "
            f"videorate ! video/x-raw,framerate=30/1 ! "
            f"videoscale ! video/x-raw,width={CAPTURE_WIDTH},height={CAPTURE_HEIGHT} ! "
            f"videoconvert ! video/x-raw,format=RGB ! "
            f"appsink name=sink emit-signals=true max-buffers=1 drop=true"
        )
        
        try:
            self._pipeline = Gst.parse_launch(pipeline_str)
        except Exception as e:
            logger.error(f"Failed to create pipeline: {e}")
            return False
        
        # Get appsink and connect signal
        appsink = self._pipeline.get_by_name("sink")
        appsink.connect("new-sample", self._on_new_sample)
        
        # Start pipeline
        ret = self._pipeline.set_state(Gst.State.PLAYING)
        if ret == Gst.StateChangeReturn.FAILURE:
            logger.error("Failed to start GStreamer pipeline")
            return False
        
        logger.debug("GStreamer pipeline started")
        return True
    
    def _on_new_sample(self, appsink) -> Gst.FlowReturn:
        """Handle new frame from GStreamer"""
        sample = appsink.emit("pull-sample")
        if sample is None:
            return Gst.FlowReturn.OK
        
        buffer = sample.get_buffer()
        caps = sample.get_caps()
        
        # Get frame dimensions
        structure = caps.get_structure(0)
        width = structure.get_int("width")[1]
        height = structure.get_int("height")[1]
        
        # Extract frame data
        success, map_info = buffer.map(Gst.MapFlags.READ)
        if success:
            try:
                # Create PIL image from raw RGB data
                image = Image.frombytes("RGB", (width, height), bytes(map_info.data))
                
                with self._frame_lock:
                    self._latest_frame = image
            finally:
                buffer.unmap(map_info)
        
        return Gst.FlowReturn.OK
    
    def get_frame(self) -> Optional[Image.Image]:
        """Get the latest captured frame"""
        with self._frame_lock:
            if self._latest_frame is not None:
                return self._latest_frame.copy()
        return None
    
    def stop(self):
        """Stop screen capture"""
        self._running = False
        
        if self._pipeline:
            self._pipeline.set_state(Gst.State.NULL)
            self._pipeline = None
        
        if self._pipewire_fd is not None:
            try:
                os.close(self._pipewire_fd)
            except:
                pass
            self._pipewire_fd = None
        
        if self._mainloop:
            self._mainloop.quit()
            self._mainloop = None
        
        logger.info("Screen capture stopped")
    
    @property
    def is_running(self) -> bool:
        return self._running


if __name__ == "__main__":
    import time
    
    print("Starting screen capture test...")
    capture = ScreenCapturePortal()
    
    if capture.start():
        print("Screen capture started successfully!")
        print("Capturing frames for 5 seconds...")
        
        for i in range(50):
            time.sleep(0.1)
            frame = capture.get_frame()
            if frame:
                print(f"Frame {i}: {frame.size}")
        
        capture.stop()
    else:
        print("Failed to start screen capture")
