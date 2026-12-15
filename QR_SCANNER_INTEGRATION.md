# 🔗 Arsenal QR Scanner - Backend API Integration Guide

## What's New

The QR Scanner GUI is now **integrated with the Arsenal Backend API**. This means:

✅ **Automatic Database Sync** - When you scan item QR codes, they're automatically recorded in the database
✅ **Real-time Transaction Logging** - Every scan creates a transaction record
✅ **User Tracking** - Items are linked to the user who scanned them
✅ **Inventory Management** - Stock quantities update automatically
✅ **Toggleable Sync** - Turn backend sync on/off with a checkbox

---

## 🚀 Quick Start

### Step 1: Start the Backend API
```bash
cd /home/mirando/Arsenals-BE-main
docker-compose up --build
```

Services will be running at:
- API: `http://localhost:8000`
- Database: `postgresql://localhost:5432`
- MinIO: `http://localhost:9000`

### Step 2: Install QR Scanner Dependencies
```bash
cd "Arsenal desrilize qr"
pip install -r requirements.txt
```

### Step 3: Run the QR Scanner
```bash
python qr_scanner_gui.py
```

---

## 📋 How It Works

### Workflow with Backend Integration

```
┌─────────────────────────────────────────────────────────────┐
│ STEP 1: Start Scanner                                       │
│ └─ GUI launches                                             │
│ └─ API URL shown: "API: http://localhost:8000"              │
│ └─ Backend Sync: [✓ Enabled]                               │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ STEP 2: Create Test Data (First Time Only)                 │
│ Optional: Create users/items via API                        │
│ Examples below...                                            │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ STEP 3: Generate QR Codes                                   │
│ python generate_user_qr.py                                 │
│ python generate_sample_qr.py                               │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ STEP 4: Scan User QR Code                                  │
│ "Username: John Doe"                                        │
│ "User ID: U001"                                             │
│ ✅ User authenticated locally                              │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ STEP 5: Scan Item QR Codes                                 │
│ Serial: SN-001, Category: Laptop                           │
│                                                              │
│ GUI shows:                                                   │
│ ✅ Scanned by John Doe: SN-001 - Laptop                   │
│ ✅ Synced to database: SN-001                              │
│                                                              │
│ Backend (API) shows:                                        │
│ - User found: John Doe (ID lookup from DB)                 │
│ - Transaction created: User=John, Item=SN-001, Qty=-1     │
│ - Inventory updated: Laptops 10 → 9                        │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ STEP 6: View Results                                        │
│ Option A: Export CSV from GUI                              │
│ Option B: Check database directly                          │
│ Option C: Check API /transactions endpoint                 │
└─────────────────────────────────────────────────────────────┘
```

---

## 🔧 Configuration

### Environment Variables

Set these before running the QR Scanner:

```bash
# API URL (default: http://localhost:8000)
export API_URL=http://localhost:8000

# Enable/Disable backend sync (default: true)
export API_ENABLED=true

# Then run scanner
python qr_scanner_gui.py
```

### Or in docker-compose.env
```
API_URL=http://localhost:8000
API_ENABLED=true
```

---

## 📊 Data Preparation

### Create Test User (Option 1: Via API)
```bash
curl -X POST http://localhost:8000/users \
  -H "Content-Type: application/json" \
  -d '{
    "username": "john_doe",
    "full_name": "John Doe"
  }'
```

### Response:
```json
{
  "id": 1,
  "username": "john_doe"
}
```

### Create Item Type
```bash
curl -X POST http://localhost:8000/types \
  -H "Content-Type: application/json" \
  -d '{"name": "Laptop"}'
```

### Create Item
```bash
curl -X POST http://localhost:8000/items \
  -H "Content-Type: application/json" \
  -d '{
    "serial_number": "SN-001-2024",
    "type_id": 1
  }'
```

### Or Generate via GUI
```bash
python generate_user_qr.py     # Creates QR codes
python generate_sample_qr.py   # Creates item QR codes
```

---

## 🎯 Using the Integrated Scanner

### User QR Format
The scanner expects user QRs to contain:
```json
{
  "username": "john_doe",
  "id": "1"
}
```

Or multi-line format:
```
Username: john_doe
ID: 1
```

### Item QR Format
Item QRs should contain:
```json
{
  "serial": "SN-001-2024",
  "category": "Laptop"
}
```

### Scanning Process

1. **Click "▶ Start Scanning"**
   - Webcam activates
   - Video shows in left panel

2. **Point at User QR Code**
   - System recognizes it's a USER QR
   - Displays: "Username: John Doe, User ID: 1"
   - Shows: "👤 User Logged In: John Doe (ID: 1)"

3. **Point at Item QR Codes**
   - System recognizes it's an ITEM QR
   - Displays serial and category
   - **Automatically syncs to backend** (if enabled)
   - Shows status:
     - ✅ Scanned by John Doe: SN-001 - Laptop
     - ✅ Synced to database: SN-001

4. **Backend Actions (Behind the Scenes)**
   - Queries database for user "john_doe"
   - Gets user_id from database
   - Sends POST /take request
   - Creates transaction record
   - Updates inventory

5. **Repeat** for more items

---

## 🔄 Backend Sync Checkbox

### Toggle Sync On/Off

```
Backend Sync: [✓ Enabled]
              [✓] Enabled  API: http://localhost:8000
```

- **Enabled** (✓) - Each scan syncs to backend automatically
- **Disabled** (unchecked) - Scans only saved locally in CSV

### When to Disable Sync
- Testing without backend
- Working offline
- API is temporarily unavailable
- Want to batch upload later

---

## 🚨 Troubleshooting

### Issue: "Cannot connect to API server"
**Solution:**
1. Check Docker is running: `docker-compose ps`
2. Check API is healthy: `curl http://localhost:8000/docs`
3. Ensure correct API_URL: `echo $API_URL`

### Issue: "User not found in database"
**Solution:**
1. User ID from QR must exist in database
2. Create user first via API or GUI
3. Regenerate QR code with correct user ID
4. Example:
   ```bash
   curl -X POST http://localhost:8000/users \
     -H "Content-Type: application/json" \
     -d '{"username": "john_doe"}'
   # Returns: {"id": 1, "username": "john_doe"}
   ```

### Issue: "Item not found in database"
**Solution:**
1. Create item first:
   ```bash
   curl -X POST http://localhost:8000/items \
     -H "Content-Type: application/json" \
     -d '{"serial_number": "SN-001-2024", "type_id": 1}'
   ```
2. Regenerate item QR code
3. Try scanning again

### Issue: Sync enabled but status shows error
**Solution:**
1. Check API logs: `docker-compose logs web`
2. Check database: `docker-compose exec db psql -U inventory_user -d inventory_db`
3. Verify user exists: `SELECT * FROM users;`
4. Verify item exists: `SELECT * FROM items;`

### Issue: Can't find requirements.txt
**Solution:**
```bash
cd "Arsenal desrilize qr"
pip install -r requirements.txt
```

---

## 📈 Verify It's Working

### Option 1: Check CSV Export
```bash
# Click "💾 Export CSV" button in GUI
# Open the CSV file
# Should show all scanned items with sync status
```

### Option 2: Check Database Directly
```bash
# Connect to database
docker-compose exec db psql -U inventory_user -d inventory_db

# List transactions
SELECT id, sku, user_id, quantity, created_at FROM transactions;

# List items
SELECT serial_number, type_name FROM items;

# List users
SELECT id, username FROM users;
```

### Option 3: Check API Endpoint
```bash
# View all transactions
curl http://localhost:8000/transactions

# View specific transaction
curl http://localhost:8000/transactions | jq '.[0]'

# Response should show your scanned items
```

---

## 🔐 Security Notes

### QR Code with User ID
The system expects numeric user IDs in QR codes. The integration:

1. Tries to parse the ID as a number
2. If numeric, uses it directly to query database
3. If not numeric, queries `/users` endpoint to find matching username
4. Returns user_id for transaction

### Example QR Data
```json
{"username": "john_doe", "id": "1"}
// Converts to: user_id = 1

{"username": "john_doe", "id": "U001"}
// Queries API to find user with username "john_doe"
// Gets the numeric id from database
```

---

## 📊 Complete Example Workflow

### Setup (First Time)
```bash
# 1. Start backend
docker-compose up --build &

# 2. Create test user
curl -X POST http://localhost:8000/users \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "full_name": "Alice Smith"}'
# Returns: id = 1

# 3. Create item type
curl -X POST http://localhost:8000/types \
  -H "Content-Type: application/json" \
  -d '{"name": "Laptop"}'
# Returns: id = 1

# 4. Create item
curl -X POST http://localhost:8000/items \
  -H "Content-Type: application/json" \
  -d '{
    "serial_number": "SN-001-2024",
    "type_id": 1
  }'

# 5. Generate QR codes
python generate_user_qr.py    # Creates user_u001.png
python generate_sample_qr.py  # Creates sample_qr_json_1.png
```

### Usage
```bash
# 1. Open scanner
python qr_scanner_gui.py

# 2. Click "▶ Start Scanning"

# 3. Scan user QR (user_u001.png or manually created with id=1)

# 4. Scan item QR (sample_qr_json_1.png or manually created)

# Expected output in status bar:
# ✅ Scanned by alice: SN-001-2024 - Laptop
# ✅ Synced to database: SN-001-2024
```

### Verify
```bash
# Check transaction was created
curl http://localhost:8000/transactions

# Should show:
# [
#   {
#     "id": 1,
#     "sku": "SN-001-2024",
#     "type_name": "Laptop",
#     "user_id": 1,
#     "user_name": "Alice Smith",
#     "quantity": -1,
#     "note": "Scanned via QR on 2024-11-16 14:30:00",
#     "created_at": "2024-11-16T14:30:00.000000+00:00"
#   }
# ]
```

---

## 🎨 Status Indicators

### Status Bar Messages

| Message | Meaning | Action |
|---------|---------|--------|
| ✅ Scanned by User: SN-001 | Item scanned successfully | Normal operation |
| ✅ Synced to database | Backend sync successful | Data saved to DB |
| ❌ Cannot connect to API | Network issue | Check Docker/API |
| ❌ User not found | User doesn't exist in DB | Create user first |
| ❌ Item not found | Serial not in DB | Create item first |
| ❌ Backend error: ... | API returned error | Check API logs |
| 📹 Scanning... | Camera active | Point at QR codes |
| ⏸ Scanning stopped | Camera stopped | Click Start to resume |
| 👤 User Logged In | User authenticated | Ready to scan items |
| 🚪 User logged out | Logged out | Scan user QR to login |

---

## 🔗 API Integration Details

### What Happens Behind the Scenes

When you scan an item QR code (with sync enabled):

```
1. GUI detects QR code
   └─ Extracts: serial_number, category

2. GUI checks:
   └─ User logged in? ✓
   └─ Sync enabled? ✓

3. GUI spawns background thread
   └─ Calls: sync_to_backend(serial_number)

4. Backend thread:
   └─ Gets user_id from username
   └─ Creates POST /take request:
      {
        "user_id": 1,
        "serial_number": "SN-001-2024",
        "qty": 1,
        "note": "Scanned via QR on ..."
      }
   └─ Sends to API

5. API processes:
   └─ Validates user exists
   └─ Validates item exists
   └─ Locks type row in database
   └─ Decrements quantity
   └─ Creates transaction record
   └─ Commits atomically

6. GUI receives response:
   └─ If 200: Shows "✅ Synced"
   └─ If error: Shows "❌ Error: ..."

7. Data now in database:
   └─ Transaction record created
   └─ Inventory quantity updated
   └─ Audit trail established
```

---

## 📚 Additional Resources

- **Full API Docs:** http://localhost:8000/docs (when running)
- **API Endpoints:** See SYSTEM_ANALYSIS.md
- **Database Schema:** See ARCHITECTURE.md
- **Troubleshooting:** See QUICK_REFERENCE.md

---

## ✅ Checklist

- [ ] Docker running with all services
- [ ] API responding at /docs
- [ ] User created in database
- [ ] Item type created
- [ ] Item registered with serial number
- [ ] QR codes generated
- [ ] Scanner launched
- [ ] Sync enabled in UI
- [ ] User QR code scanned
- [ ] Item QR codes scanned
- [ ] Status shows "✅ Synced"
- [ ] CSV exported
- [ ] Database verified

---

**Arsenal QR Scanner + Backend Integration Ready** ✅

Start with: `python qr_scanner_gui.py` (ensure Docker is running)

