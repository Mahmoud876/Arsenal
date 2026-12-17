"""
Kiosk QR + Face Scanner

Flow:
  1) WAIT_FACE: show FACE box only, wait for a known face (no buttons).
  2) When a face is recognized -> switch to WAIT_QR:
       - hide FACE box
       - show QR box only (with 30s countdown)
  3) In WAIT_QR: wait for a QR code.
  4) When QR is scanned -> return the holder's item, or prompt for a checkout period
     before taking an available item. Then reset to WAIT_FACE.
  5) If no QR within 30 seconds -> reset to WAIT_FACE and show FACE box again.

Face matching runs on the backend (/recognize_image), so this app needs no face model.

Settings come from kiosk.env next to this file (or the .exe); environment variables override:
  API_URL=http://localhost:8000
  KIOSK_API_KEY=<same value as KIOSK_API_KEY in the backend .env; only needed if AUTH_REQUIRED=true>
  CAMERA_INDEX=0
"""

import tkinter as tk
import cv2
from pyzbar import pyzbar
from PIL import Image, ImageTk
import json
import csv
from datetime import datetime
import threading
import requests
import os
import sys
import time
import sqlite3

from pending_scans import PendingScans, default_scan_state_path


def load_config():
    """Read kiosk.env next to the script/exe; environment variables override it."""
    base = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
    path = os.path.join(base, "kiosk.env")
    cfg = {"API_URL": "http://localhost:8000", "KIOSK_API_KEY": "", "CAMERA_INDEX": "0", "API_ENABLED": "true"}
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    cfg[key.strip()] = value.strip()
    for key in list(cfg):
        if os.getenv(key):
            cfg[key] = os.getenv(key)
    return cfg, path


CONFIG, CONFIG_PATH = load_config()


class QRScannerGUI:
    def __init__(self, root):
        """Initialize the QR Scanner GUI application."""
        self.root = root
        self.root.title("Arsenal QR Code Scanner")
        self.root.geometry("1200x700")
        self.root.configure(bg="#f0f0f0")
        
        # API Configuration
        self.api_url = CONFIG["API_URL"].rstrip("/")
        self.api_enabled = CONFIG["API_ENABLED"].lower() == "true"
        self.sync_enabled = tk.BooleanVar(value=True)
        self.http = requests.Session()
        self.http.headers["X-API-Key"] = CONFIG["KIOSK_API_KEY"]
        
        # Variables
        self.cap = None
        self.is_scanning = False
        self.scan_history = []
        self.last_scanned_data = None

        # Kiosk state machine
        self.current_user = None          # user dict when face recognized
        self.mode = "WAIT_FACE"           # or "WAIT_QR"
        self.processing_face = False      # avoid overlapping DeepFace calls
        self.processing_tx = False        # keep one scan in flight at a time
        self.pending_scans = PendingScans(default_scan_state_path())
        self.qr_deadline = None           # timestamp when QR timeout occurs
        self.status_hold_until = 0.0      # keep result messages visible until this time

        # Create GUI elements
        self.create_widgets()
        
        # Initialize camera
        try:
            self.camera_index = int(CONFIG["CAMERA_INDEX"])
        except ValueError:
            self.camera_index = 0
        self.start_scanning()  # auto-start camera
        
    def create_widgets(self):
        """Create all GUI widgets (no buttons)."""
        # Main container
        main_frame = tk.Frame(self.root, bg="#f0f0f0")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Title
        title_frame = tk.Frame(main_frame, bg="#2c3e50", height=60)
        title_frame.pack(fill=tk.X, pady=(0, 10))
        title_frame.pack_propagate(False)
        
        title_label = tk.Label(
            title_frame, 
            text="🔍 Arsenal QR + Face Kiosk",
            font=("Arial", 24, "bold"),
            fg="white",
            bg="#2c3e50"
        )
        title_label.pack(pady=10)
        
        # Content area (split into left and right)
        content_frame = tk.Frame(main_frame, bg="#f0f0f0")
        content_frame.pack(fill=tk.BOTH, expand=True)
        
        # LEFT PANEL - Camera Feed
        left_panel = tk.Frame(content_frame, bg="white", relief=tk.RIDGE, bd=2)
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        camera_title = tk.Label(
            left_panel,
            text="📹 Camera Feed",
            font=("Arial", 14, "bold"),
            bg="white",
            fg="#2c3e50"
        )
        camera_title.pack(pady=10)
        
        # Video display
        self.video_label = tk.Label(left_panel, bg="black")
        self.video_label.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)
        
        # RIGHT PANEL - Data Display
        right_panel = tk.Frame(content_frame, bg="white", relief=tk.RIDGE, bd=2, width=400)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, padx=(5, 0))
        right_panel.pack_propagate(False)
        
        data_title = tk.Label(
            right_panel,
            text="📦 Scanned Data",
            font=("Arial", 14, "bold"),
            bg="white",
            fg="#2c3e50"
        )
        data_title.pack(pady=10)
        
        # USER SECTION
        user_section = tk.LabelFrame(
            right_panel,
            text="👤 Current User",
            font=("Arial", 11, "bold"),
            bg="#e8f4f8",
            fg="#2c3e50",
            padx=10,
            pady=10
        )
        user_section.pack(fill=tk.X, padx=15, pady=10)
        
        # Username
        user_name_label = tk.Label(
            user_section,
            text="Username:",
            font=("Arial", 9),
            bg="#e8f4f8",
            fg="#555"
        )
        user_name_label.pack(anchor=tk.W)
        
        self.username_var = tk.StringVar(value="Waiting for face...")
        self.username_entry = tk.Entry(
            user_section,
            textvariable=self.username_var,
            font=("Arial", 12, "bold"),
            bg="white",
            relief=tk.FLAT,
            state="readonly",
            justify=tk.CENTER
        )
        self.username_entry.pack(fill=tk.X, ipady=5, pady=(0, 5))
        
        # User ID
        user_id_label = tk.Label(
            user_section,
            text="User ID:",
            font=("Arial", 9),
            bg="#e8f4f8",
            fg="#555"
        )
        user_id_label.pack(anchor=tk.W)
        
        self.user_id_var = tk.StringVar(value="---")
        self.user_id_entry = tk.Entry(
            user_section,
            textvariable=self.user_id_var,
            font=("Arial", 12, "bold"),
            bg="white",
            relief=tk.FLAT,
            state="readonly",
            justify=tk.CENTER
        )
        self.user_id_entry.pack(fill=tk.X, ipady=5, pady=(0, 5))
        
        # ITEM SECTION
        item_section_title = tk.Label(
            right_panel,
            text="📦 Scanned Item Details (QR)",
            font=("Arial", 12, "bold"),
            bg="white",
            fg="#2c3e50"
        )
        item_section_title.pack(pady=(10, 5))
        
        # Serial Number Section
        serial_frame = tk.LabelFrame(
            right_panel,
            text="Serial Number",
            font=("Arial", 11, "bold"),
            bg="white",
            fg="#2c3e50",
            padx=10,
            pady=10
        )
        serial_frame.pack(fill=tk.X, padx=15, pady=10)
        
        self.serial_var = tk.StringVar()
        self.serial_entry = tk.Entry(
            serial_frame,
            textvariable=self.serial_var,
            font=("Arial", 14),
            bg="#ecf0f1",
            relief=tk.FLAT,
            state="readonly",
            justify=tk.CENTER
        )
        self.serial_entry.pack(fill=tk.X, ipady=8)
        
        # Category/Name Section
        category_frame = tk.LabelFrame(
            right_panel,
            text="Item Category / Name",
            font=("Arial", 11, "bold"),
            bg="white",
            fg="#2c3e50",
            padx=10,
            pady=10
        )
        category_frame.pack(fill=tk.X, padx=15, pady=10)
        
        self.category_var = tk.StringVar()
        self.category_entry = tk.Entry(
            category_frame,
            textvariable=self.category_var,
            font=("Arial", 14),
            bg="#ecf0f1",
            relief=tk.FLAT,
            state="readonly",
            justify=tk.CENTER
        )
        self.category_entry.pack(fill=tk.X, ipady=8)
        
        # Raw Data Section
        raw_frame = tk.LabelFrame(
            right_panel,
            text="Raw QR Data",
            font=("Arial", 11, "bold"),
            bg="white",
            fg="#2c3e50",
            padx=10,
            pady=10
        )
        raw_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=10)
        
        self.raw_text = tk.Text(
            raw_frame,
            font=("Courier", 10),
            bg="#ecf0f1",
            relief=tk.FLAT,
            wrap=tk.WORD,
            height=6,
            state=tk.DISABLED
        )
        self.raw_text.pack(fill=tk.BOTH, expand=True)
        
        # Scan History Section
        history_frame = tk.LabelFrame(
            right_panel,
            text="Scan History",
            font=("Arial", 11, "bold"),
            bg="white",
            fg="#2c3e50",
            padx=10,
            pady=10
        )
        history_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=10)
        
        history_scroll = tk.Scrollbar(history_frame)
        history_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.history_listbox = tk.Listbox(
            history_frame,
            font=("Courier", 9),
            bg="#ecf0f1",
            relief=tk.FLAT,
            yscrollcommand=history_scroll.set,
            height=6
        )
        self.history_listbox.pack(fill=tk.BOTH, expand=True)
        history_scroll.config(command=self.history_listbox.yview)
        
        # Status bar
        self.status_var = tk.StringVar()
        self.status_var.set("Starting camera... Please wait.")
        status_bar = tk.Label(
            main_frame,
            textvariable=self.status_var,
            font=("Arial", 10),
            bg="#34495e",
            fg="white",
            anchor=tk.W,
            relief=tk.SUNKEN,
            padx=10,
            pady=5
        )
        status_bar.pack(fill=tk.X, pady=(10, 0))

    # ------------------ FACE + QR LOGIC ------------------

    def _recognize_face_from_frame(self, frame):
        """
        Worker thread: send the frame to the backend, which detects and matches the face.
        If recognized, switch to WAIT_QR mode with 30s deadline.
        """
        # Smaller frames upload faster; 640px wide is plenty for face matching.
        h, w = frame.shape[:2]
        if w > 640:
            frame = cv2.resize(frame, (640, int(h * 640 / w)))
        ok, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if not ok:
            self.processing_face = False
            return

        try:
            resp = self.http.post(
                f"{self.api_url}/recognize_image",
                files={"file": ("frame.jpg", jpeg.tobytes(), "image/jpeg")},
                timeout=20,
            )
            if resp.status_code in (401, 403):
                raise PermissionError(f"kiosk key rejected: check KIOSK_API_KEY in {CONFIG_PATH}")
            if resp.status_code == 503:
                self.update_status_error("Face recognition is busy. Please wait and try again.")
                time.sleep(2)
                self.processing_face = False
                return
            resp.raise_for_status()
            res = resp.json()
        except Exception as e:
            msg = str(e) if isinstance(e, PermissionError) else f"cannot reach the server at {self.api_url}"
            self.root.after(0, lambda: self.status_var.set(f"❌ {msg}"))
            time.sleep(2)  # don't hammer a server that is down
            self.processing_face = False
            return

        # Idle messages must not hide a recent result ("✅ ... TAKEN" or an error).
        if not res.get("recognized") and time.time() >= self.status_hold_until:
            if res.get("face_found"):
                self.root.after(0, lambda: self.status_var.set("🙂 Face not recognised. Is this user registered?"))
            else:
                self.root.after(0, lambda: self.status_var.set("📹 Waiting for face... Stand in front of the camera."))

        if res.get("recognized"):
            user = {
                "id": res["user_id"],
                "username": res.get("username") or res.get("full_name") or "user"
            }

            def _apply():
                # Only apply if still waiting for face
                if self.mode != "WAIT_FACE":
                    return
                self.current_user = user
                self.username_var.set(user["username"])
                self.user_id_var.set(str(user["id"]))
                self.mode = "WAIT_QR"
                self.qr_deadline = time.time() + 30
                self.status_var.set(
                    f"👤 {user['username']} recognized. Show QR within 30 seconds..."
                )

            self.root.after(0, _apply)
        # else: not recognized; silently ignore

        self.processing_face = False

    # ---------------- QR + STATE MACHINE ----------------

    def parse_qr_data(self, raw_data):
        """
        ITEMS ONLY.
        Try JSON or simple formats, but always return item dict.
        """
        data_dict = {}

        try:
            data = json.loads(raw_data)
        except json.JSONDecodeError:
            data = None
        except RecursionError:
            return None

        if isinstance(data, dict):
            data_dict = {
                "serial": data.get("serial", data.get("Serial", data.get("SERIAL"))),
                "category": data.get("category", data.get("name", data.get("Category", data.get("Name", "N/A"))))
            }
        else:
            # fallback parsing
            if "\n" in raw_data or "\r" in raw_data:
                lines = raw_data.replace("\r\n", "\n").split("\n")
                temp = {}
                for line in lines:
                    if ":" in line:
                        k, v = line.split(":", 1)
                        temp[k.strip().lower()] = v.strip()
                data_dict = {
                    "serial": temp.get("serial", temp.get("s", temp.get("sn", raw_data.strip()))),
                    "category": temp.get("category", temp.get("name", temp.get("item", "N/A")))
                }
            elif "|" in raw_data:
                parts = raw_data.split("|")
                temp = {}
                for part in parts:
                    if ":" in part:
                        k, v = part.split(":", 1)
                        temp[k.strip().lower()] = v.strip()
                data_dict = {
                    "serial": temp.get("serial", temp.get("s", temp.get("sn", raw_data.strip()))),
                    "category": temp.get("category", temp.get("name", "N/A"))
                }
            elif "," in raw_data:
                parts = raw_data.split(",", 1)
                data_dict = {
                    "serial": parts[0].strip(),
                    "category": parts[1].strip() if len(parts) > 1 else "N/A"
                }
            elif ":" in raw_data and raw_data.count(":") == 1:
                parts = raw_data.split(":", 1)
                data_dict = {
                    "serial": parts[0].strip(),
                    "category": parts[1].strip()
                }
            else:
                data_dict = {"serial": raw_data.strip(), "category": "N/A"}

        serial = data_dict["serial"]
        category = data_dict["category"]
        if not isinstance(serial, str) or not isinstance(category, str):
            return None
        serial = serial.strip()
        if not serial or len(serial) > 128:
            return None
        return {"serial": serial, "category": category.strip() or "N/A"}
    
    def start_scanning(self):
        """Start the webcam and begin scanning automatically."""
        if self.cap and self.cap.isOpened():
            return  # already running

        self.cap = cv2.VideoCapture(self.camera_index)

        if not self.cap.isOpened():
            # No camera yet: keep checking, so plugging one in works without restarting the app.
            self.cap.release()
            self.status_var.set(
                f"❌ No camera found (CAMERA_INDEX={self.camera_index}). "
                "Connect a webcam; checking again every 5 seconds..."
            )
            self.root.after(5000, self.start_scanning)
            return
        
        self.is_scanning = True
        self.status_var.set("📹 Waiting for face... Stand in front of the camera.")
        
        self.video_thread = threading.Thread(target=self.update_frame, daemon=True)
        self.video_thread.start()
    
    def stop_scanning(self):
        """Stop the webcam scanning."""
        self.is_scanning = False
        if self.cap:
            self.cap.release()
        self.status_var.set("⏸ Scanning stopped")
        self.video_label.config(image='', bg="black")
    
    def update_frame(self):
        """Update video frame, draw overlay, and run state machine for face/QR."""
        failed_reads = 0
        while self.is_scanning:
            ret, frame = self.cap.read()
            if not ret:
                failed_reads += 1
                time.sleep(0.1)
                if failed_reads >= 30:  # ~3 s without frames: camera unplugged
                    self.is_scanning = False
                    self.cap.release()
                    self.root.after(0, self.start_scanning)  # shows "No camera found" and keeps checking
                    return
                continue
            failed_reads = 0

            h, w, _ = frame.shape

            # STATE: WAIT_FACE -> show FACE box only
            if self.mode == "WAIT_FACE":
                fx1, fy1 = int(w * 0.25), int(h * 0.15)  # a bit higher for larger vertical
                fx2, fy2 = int(w * 0.75), int(h * 0.85)
                
                # Center of ellipse
                center = ((fx1 + fx2) // 2, (fy1 + fy2) // 2)
                
                # Vertical ellipse: height bigger than width
                axes = ((fx2 - fx1) // 3, (fy2 - fy1) // 2)  # width smaller, height larger
                
                cv2.ellipse(frame, center, axes, angle=0, startAngle=0, endAngle=360, color=(255, 255, 255), thickness=2)
                
                text = "FACE HERE"
                font = cv2.FONT_HERSHEY_SIMPLEX
                font_scale = 0.8
                thickness = 2
                (text_width, text_height), _ = cv2.getTextSize(text, font, font_scale, thickness)
                text_x = center[0] - text_width // 2
                text_y = fy2 + text_height + 10   # just below bottom of ellipse
                cv2.putText(frame, text, (text_x, text_y), font, font_scale, (255, 255, 255), thickness)

                # Try recognizing face (one thread at a time)
                if not self.processing_face and not self.processing_tx:
                    self.processing_face = True
                    frame_copy = frame.copy()
                    threading.Thread(
                        target=self._recognize_face_from_frame,
                        args=(frame_copy,),
                        daemon=True
                    ).start()


            # STATE: WAIT_QR -> show QR box only
            elif self.mode == "WAIT_QR":
                # Check timeout
                if self.qr_deadline and time.time() > self.qr_deadline:
                    # Reset to waiting for face
                    def _timeout_reset():
                        self.current_user = None
                        self.username_var.set("Waiting for face...")
                        self.user_id_var.set("---")
                        self.serial_var.set("")
                        self.category_var.set("")
                        self.raw_text.config(state=tk.NORMAL)
                        self.raw_text.delete(1.0, tk.END)
                        self.raw_text.config(state=tk.DISABLED)
                        self.status_var.set("⏱ QR timeout. Waiting for face again.")
                    self.mode = "WAIT_FACE"
                    self.qr_deadline = None
                    self.last_scanned_data = None
                    self.root.after(0, _timeout_reset)
                else:
                    # Draw QR box
                    qx1, qy1 = int(w * 0.25), int(h * 0.2)
                    qx2, qy2 = int(w * 0.75), int(h * 0.8)
                    cv2.rectangle(frame, (qx1, qy1), (qx2, qy2), (0, 255, 255), 2)
                    remaining = int(self.qr_deadline - time.time()) if self.qr_deadline else 0
                    if remaining < 0:
                        remaining = 0
                    label = f"QR CODE HERE ({remaining}s)"
                    cv2.putText(frame, label, (qx1 + 10, qy1 + 30),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)

                    # Look for QR codes
                    decoded_objects = pyzbar.decode(frame)
                    for obj in decoded_objects:
                        try:
                            qr_data = obj.data.decode("utf-8")
                        except UnicodeDecodeError:
                            self.update_status_error("QR code must contain text")
                            continue
                        cv2.putText(frame, "QR Detected", (obj.rect.left, obj.rect.top - 10),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                        
                        if qr_data != self.last_scanned_data and not self.processing_tx:
                            self.last_scanned_data = qr_data
                            self.processing_tx = True
                            threading.Thread(
                                target=self._handle_qr_scan,
                                args=(qr_data,),
                                daemon=True
                            ).start()
                        # Only need first QR in this state
                        break
            
            # Display frame in Tkinter
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(frame_rgb)
            img = img.resize((640, 480), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(image=img)
            self.video_label.config(image=photo)
            self.video_label.image = photo

    def _handle_qr_scan(self, qr_data):
        """Validate the QR code and submit it for the recognized user."""
        item_dict = self.parse_qr_data(qr_data)

        def _ui_and_tx():
            # If somehow user disappeared, just ignore
            if not self.current_user:
                self.status_var.set("⚠️ No user for this QR scan.")
                self.processing_tx = False
            elif item_dict is None:
                self.update_status_error("Invalid item QR code")
                self.processing_tx = False
                return
            else:
                if not self.scan_item(item_dict, qr_data):
                    self.processing_tx = False

            # Reset for next cycle (next user)
            self.current_user = None
            self.mode = "WAIT_FACE"
            self.qr_deadline = None
            self.last_scanned_data = None

            self.username_var.set("Waiting for face...")
            self.user_id_var.set("---")

        # Run UI + scan in main thread
        self.root.after(0, _ui_and_tx)

    # ---------------- ITEM + BACKEND SYNC ----------------

    def scan_item(self, item_data, raw_data):
        """Scan an item QR code and sync to backend automatically."""
        serial = item_data.get("serial", "N/A")
        category = item_data.get("category", "N/A")
        
        if not self.current_user:
            # Should not happen in normal flow
            self.status_var.set("⚠️ Face not recognized for this scan")
            return False
        
        self.serial_var.set(serial)
        self.category_var.set(category)
        
        self.raw_text.config(state=tk.NORMAL)
        self.raw_text.delete(1.0, tk.END)
        self.raw_text.insert(1.0, raw_data)
        self.raw_text.config(state=tk.DISABLED)
        
        timestamp = datetime.now().strftime("%H:%M:%S")
        history_entry = {
            "timestamp": timestamp,
            "username": self.current_user.get("username", "N/A"),
            "user_id": self.current_user.get("id", "N/A"),
            "serial": serial,
            "category": category,
            "raw_data": raw_data
        }
        self.scan_history.append(history_entry)
        
        history_text = f"{timestamp} | {serial[:12]:<12} | {category[:15]}"
        self.history_listbox.insert(0, history_text)
        
        self.status_var.set(f"✅ Scanned by {self.current_user.get('username')}: {serial} - {category}")
        
        self.flash_field(self.serial_entry)
        self.flash_field(self.category_entry)
        
        if self.sync_enabled.get() and self.api_enabled:
            # Capture the user now: the kiosk resets current_user right after this call.
            user_id = self._get_user_id_from_database()
            threading.Thread(target=self.sync_to_backend, args=(serial, user_id), daemon=True).start()
            return True
        return False
    
    def flash_field(self, widget):
        """Create a flash effect on a widget."""
        original_bg = widget.cget("bg")
        widget.config(bg="#2ecc71")
        self.root.after(200, lambda: widget.config(bg=original_bg))

    def choose_checkout_hours(self, serial_number):
        """Collect a duration on the Tk thread while the scan worker waits."""
        finished = threading.Event()
        choice = None

        def show():
            dialog = tk.Toplevel(self.root)
            dialog.title("Checkout period")
            dialog.transient(self.root)
            dialog.resizable(False, False)

            def close(hours=None):
                nonlocal choice
                choice = hours
                dialog.after_cancel(timeout)
                dialog.destroy()
                finished.set()

            tk.Label(dialog, text=f"How long will {serial_number} be checked out?", padx=20, pady=14).pack()
            buttons = tk.Frame(dialog)
            buttons.pack(pady=(0, 14))
            tk.Button(buttons, text="6 hours", width=10, command=lambda: close(6)).pack(side=tk.LEFT, padx=4)
            tk.Button(buttons, text="12 hours", width=10, command=lambda: close(12)).pack(side=tk.LEFT, padx=4)
            tk.Button(buttons, text="Cancel", width=10, command=close).pack(side=tk.LEFT, padx=4)
            dialog.protocol("WM_DELETE_WINDOW", close)
            dialog.bind("<Escape>", lambda _event: close())
            timeout = dialog.after(30_000, close)
            dialog.wait_visibility()
            dialog.grab_set()
            dialog.focus_set()

        self.root.after(0, show)
        return choice if finished.wait(35) else None

    def sync_to_backend(self, serial_number, user_id):
        """Send the current scan and save the selected period before retrying a checkout."""
        scan_key = (self.api_url, user_id, serial_number)
        try:
            if not user_id:
                self.update_status_error("User not found in database")
                return

            def send(pending):
                return self.http.post(
                    f"{self.api_url}/scan",
                    json={
                        "user_id": user_id, "serial_number": serial_number,
                        "scan_id": pending.scan_id, "checkout_hours": pending.checkout_hours,
                    },
                    timeout=10,
                )

            pending = self.pending_scans.get_or_create(*scan_key)
            response = send(pending)
            if response.status_code == 422 and pending.checkout_hours is None:
                detail = response.json().get("detail")
                if isinstance(detail, dict) and detail.get("code") == "checkout_duration_required":
                    hours = self.choose_checkout_hours(serial_number)
                    if hours is None:
                        self.update_status_error("Checkout canceled")
                        return
                    pending = self.pending_scans.get_or_create(*scan_key, checkout_hours=hours)
                    response = send(pending)

            if response.status_code == 200:
                result = response.json()
                action = result["action"]
                transaction = result["transaction"]
                if (
                    action not in ("take", "return")
                    or transaction["user_id"] != user_id
                    or transaction["sku"] != serial_number
                ):
                    raise ValueError("The server response did not confirm this scan")
                self.pending_scans.complete(*scan_key, pending.scan_id)
                self.update_status_success(serial_number, action)
            elif response.status_code >= 500 or response.status_code in (408, 429):
                self.update_status_error("Scan not confirmed. Scan the same item again to check the result.")
            else:
                try:
                    error_msg = response.json().get("detail", response.text)
                except ValueError:
                    error_msg = response.text or f"HTTP {response.status_code}"
                if isinstance(error_msg, dict):
                    error_msg = error_msg.get("message", error_msg)
                missing_record = (
                    response.status_code == 404 and isinstance(error_msg, str)
                    and error_msg.startswith(("user not found: ", "item not found: "))
                )
                if response.status_code in (409, 422) or missing_record:
                    self.pending_scans.complete(*scan_key, pending.scan_id)
                    self.update_status_error(f"Not recorded: {error_msg}")
                else:
                    self.update_status_error(f"Scan not confirmed: {error_msg}")

        except requests.exceptions.RequestException:
            self.update_status_error("Scan not confirmed. Scan the same item again to check the result.")
        except (OSError, sqlite3.Error):
            self.update_status_error("Could not save the scan retry record. Check kiosk storage and try again.")
        except Exception as e:
            self.update_status_error(f"Sync error: {str(e)}")
        finally:
            self.processing_tx = False
    
    def _get_user_id_from_database(self):
        """Get user_id from current_user."""
        try:
            if self.current_user and "id" in self.current_user:
                user_id = self.current_user["id"]
                if isinstance(user_id, int):
                    return user_id
                return int(user_id)
            return None
        except Exception as e:
            print(f"Error getting user ID: {e}")
            return None
    
    def update_status_success(self, serial_number, action="take"):
        """Update status bar with success message (thread-safe)."""
        verb = "RETURNED" if action == "return" else "TAKEN"
        self.status_hold_until = time.time() + 5
        self.root.after(0, lambda: self.status_var.set(f"✅ {serial_number} {verb}"))
    
    def update_status_error(self, error_msg):
        """Update status bar with error message (thread-safe)."""
        self.status_hold_until = time.time() + 5
        self.root.after(0, lambda: self.status_var.set(f"❌ {error_msg}"))
    
    def clear_data(self):
        """Clear current scan data (not exposed in UI, but kept if needed)."""
        self.serial_var.set("")
        self.category_var.set("")
        self.raw_text.config(state=tk.NORMAL)
        self.raw_text.delete(1.0, tk.END)
        self.raw_text.config(state=tk.DISABLED)
        self.status_var.set("Data cleared")
    
    def export_to_csv(self, filename):
        """Export scan history to CSV file (no button, but callable if needed)."""
        if not self.scan_history:
            return
        
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(
                    f,
                    fieldnames=["timestamp", "username", "user_id", "serial", "category", "raw_data"]
                )
                writer.writeheader()
                writer.writerows(self.scan_history)
        except Exception as e:
            print(f"Failed to export CSV: {e}")
    
    def on_closing(self):
        """Handle window closing."""
        if self.is_scanning:
            self.stop_scanning()
        self.root.destroy()


def main():
    """Main function to run the GUI application."""
    root = tk.Tk()
    app = QRScannerGUI(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()


if __name__ == "__main__":
    main()
