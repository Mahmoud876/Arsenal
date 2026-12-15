# Arsenal QR Code Scanner

A professional Python application to decode (deserialize) QR codes with a beautiful GUI interface. Perfect for inventory management, asset tracking, and item categorization with **user authentication and tracking**.

## ✨ Features

- **👤 User Authentication** - Scan user QR codes to login before scanning items
- **📊 User Tracking** - Track who scanned which items with timestamps
- **🎨 Professional GUI Interface** - Modern, clean design with real-time webcam feed
- **📦 Structured Data Display** - Automatically extracts Serial Number and Item Category/Name
- **📹 Real-time webcam scanning** - Scan QR codes using your webcam with live video feed
- **💾 Export to CSV** - Save all scanned items with user information and timestamps
- **📊 Scan History** - Track all scanned items and users in the current session
- **🎯 Visual Feedback** - Green boxes around detected QR codes with flash effects
- **🔄 Multiple Format Support** - JSON, comma-delimited, pipe-delimited, multi-line formats
- Decode QR codes from image files (PNG, JPG, etc.)
- Easy-to-use interface with start/stop controls

## 📸 Screenshot

The GUI application features:
- **User Section**: 
  - Username display (auto-populated from user QR)
  - User ID display
  - Logout button
- **Left Panel**: Live webcam feed with QR code detection
- **Right Panel**: 
  - Current logged-in user information
  - Serial Number field (auto-populated)
  - Item Category/Name field (auto-populated)
  - Raw QR data display
  - Scan history log with user tracking
  - Export and clear buttons

## 🚀 Installation

### Prerequisites

- Python 3.7 or higher
- pip (Python package manager)

### Step 1: Install Dependencies

Install the required Python packages:

```powershell
pip install -r requirements.txt
```

**Note for Windows users**: The `pyzbar` library requires the ZBar DLL. If you encounter errors, you may need to:
1. Download ZBar from: http://zbar.sourceforge.net/
2. Or install via: `pip install pyzbar[scripts]`

## Usage

### 🎯 Method 1: GUI Application with User Tracking (Recommended)

Run the professional GUI scanner:

```powershell
python qr_scanner_gui.py
```

**How to use:**
1. Click **"▶ Start Scanning"** to activate the webcam
2. **First**: Scan a **USER QR code** to login
   - This identifies who is scanning items
   - Username and ID will appear in the User Section
3. **Then**: Point the camera at **ITEM QR codes**
   - Serial Number and Category will automatically populate
   - Items are tracked under the logged-in user
4. View scan history in real-time (shows user, serial, category)
5. Click **"💾 Export CSV"** to save all scanned items with user info
6. Click **"� Logout User"** to logout current user
7. Click **"⏸ Stop Scanning"** when done

**QR Code Format Support:**

**USER QR Codes:**
```json
{"username": "John Doe", "id": "U001"}
```
Or multi-line:
```
Username: John Doe
ID: U001
```

**ITEM QR Codes:**

**1. JSON Format (Recommended):**
```json
{"serial": "SN-001-2024", "category": "Laptop - Dell XPS 15"}
```

**2. Multi-line Format:**
```
Serial: SN-001-2024
Category: Laptop - Dell XPS 15
```

**3. Comma-Delimited:**
```
SN-001-2024,Laptop - Dell XPS 15
```

**4. Pipe-Delimited:**
```
SERIAL:SN-001-2024|CATEGORY:Laptop - Dell XPS 15
```

**5. Colon-Delimited:**
```
SN-001-2024:Laptop - Dell XPS 15
```

### 📝 Method 2: Generate Sample QR Codes

**Generate USER QR codes:**
```powershell
python generate_user_qr.py
```
Creates 5 sample user QR codes (blue colored to distinguish from items)

**Generate ITEM QR codes:**

**Generate ITEM QR codes:**
```powershell
python generate_sample_qr.py
```
Creates 5 sample item QR codes with different serial numbers and categories

### 🖥️ Method 3: Command-Line Webcam Scanning

### 🖥️ Method 3: Command-Line Webcam Scanning

Scan QR codes in real-time using your webcam (console-based):

```powershell
python qr_webcam_scanner.py
```

**Controls:**
- Press **'q'** to quit the scanner
- Press **'s'** to save the current frame as an image

### 📁 Method 4: Decode from Image File

Run the script with an image file containing a QR code:

```powershell
python qr_decoder.py <path_to_image>
```

### Example

**GUI Application with User Tracking:**
```powershell
python qr_scanner_gui.py
```

**Workflow:**
1. Start scanning
2. Scan USER QR → "Welcome, John Doe! You can now scan items."
3. Scan ITEM QR → Item recorded under John Doe
4. Export CSV → Shows: `timestamp, username, user_id, serial, category`

**Generate User QR Codes:**
```powershell
python generate_user_qr.py
```
Output:
```
============================================================
User QR Code Generator
============================================================

Generating USER QR Codes (JSON format):
------------------------------------------------------------
✓ Generated: user_u001.png
  Username: John Doe
  User ID: U001
  Data: {"username": "John Doe", "id": "U001"}

✓ Generated: user_u002.png
  Username: Jane Smith
  User ID: U002
  Data: {"username": "Jane Smith", "id": "U002"}
...
```

**Generate Item QR Codes:**
```powershell
python generate_sample_qr.py
```
Output:
```
============================================================
QR Code Generator - Creating Sample QR Codes
============================================================

✓ Generated: sample_qr_json_1.png
  Data: {"serial": "SN-001-2024", "category": "Laptop - Dell XPS 15"}

✓ Generated: sample_qr_json_2.png
  Data: {"serial": "SN-002-2024", "category": "Monitor - Samsung 27inch"}
...
```

**Command-Line Webcam Scanning:**
```powershell
python qr_webcam_scanner.py
```

Output in terminal:
```
============================================================
Real-time QR Code Scanner
============================================================

Press 'q' to quit
Press 's' to save current frame

Scanning...
------------------------------------------------------------

✓ QR Code Detected!
  Type: QRCODE
  Data: https://example.com
  Time: 14:30:45
------------------------------------------------------------
```

**Image File Decoding:**
```powershell
python qr_decoder.py qr_code.png
```

### Output

The application will display:
- Number of QR codes found
- Type of each QR code
- Decoded data (text/URL/etc.)
- Position of the QR code in the image

## Example Output

```
==================================================
QR Code Decoder Application
==================================================

Processing image: qr_code.png
--------------------------------------------------

Found 1 QR code(s):

QR Code #1:
  Type: QRCODE
  Data: https://example.com
  Position: Rect(left=50, top=50, width=200, height=200)
```

## Supported Image Formats

- PNG
- JPG/JPEG
- BMP
- TIFF
- And other formats supported by OpenCV

## Future Enhancements

You can extend this app with:
- ~~Real-time webcam QR code scanning~~ ✓ **Already implemented!**
- ~~Professional GUI interface~~ ✓ **Already implemented!**
- ~~Export to CSV~~ ✓ **Already implemented!**
- ~~QR code generation~~ ✓ **Already implemented!**
- Database integration (SQLite/MySQL)
- Sound alerts when QR code is detected
- Barcode scanning support (not just QR codes)
- Multi-language support
- Cloud sync for scan history
- Print QR code labels directly
- Advanced search and filtering

## Dependencies

- **opencv-python**: For image processing and webcam capture
- **pyzbar**: For QR code decoding
- **numpy**: For array operations (compatible with OpenCV)
- **Pillow**: For image handling in GUI
- **qrcode**: For generating QR codes
- **tkinter**: For GUI (built-in with Python)

## Troubleshooting

### ZBar DLL not found (Windows)

If you get an error about missing DLL files, try:
1. Install Visual C++ Redistributable
2. Download ZBar binaries manually
3. Add ZBar to your system PATH

### Image not loading

- Ensure the image path is correct
- Check that the image format is supported
- Verify the image is not corrupted

### Webcam not opening

- Check that your webcam is connected and working
- Close other applications that might be using the webcam (Skype, Teams, etc.)
- Try changing the camera index in the code (if you have multiple cameras)
- Grant camera permissions to Python if prompted

### GUI Application not opening

- Ensure tkinter is installed (comes with Python by default)
- On Linux, install: `sudo apt-get install python3-tk`
- Check Python installation includes tkinter

### QR Code format not recognized

The scanner supports these formats:
- **JSON**: `{"serial": "123", "category": "Item Name"}`
- **Comma**: `123,Item Name`
- **Pipe**: `SERIAL:123|CATEGORY:Item Name`
- **Colon**: `123:Item Name`

Make sure your QR codes follow one of these formats for proper parsing.

## License

This project is open source and available for personal and commercial use.
