"""
User QR Code Generator
Creates QR codes for user authentication with username and ID
"""

import qrcode
import json
from datetime import datetime


def generate_user_qr_json(username, user_id, filename):
    """Generate user QR code with JSON format."""
    data = {
        "username": username,
        "id": user_id
    }
    
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(json.dumps(data))
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="blue", back_color="white")
    img.save(filename)
    print(f"✓ Generated: {filename}")
    print(f"  Username: {username}")
    print(f"  User ID: {user_id}")
    print(f"  Data: {json.dumps(data)}")


def generate_user_qr_multiline(username, user_id, filename):
    """Generate user QR code with multi-line format."""
    data = f"Username: {username}\nID: {user_id}"
    
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="blue", back_color="white")
    img.save(filename)
    print(f"✓ Generated: {filename}")
    print(f"  Username: {username}")
    print(f"  User ID: {user_id}")
    print(f"  Data: {data}")


def main():
    """Generate sample user QR codes."""
    print("=" * 60)
    print("User QR Code Generator")
    print("=" * 60)
    print()
    
    # Sample users
    users = [
        ("John Doe", "U001"),
        ("Jane Smith", "U002"),
        ("Mike Johnson", "U003"),
        ("Sarah Williams", "U004"),
        ("David Brown", "U005"),
    ]
    
    print("Generating USER QR Codes (JSON format):")
    print("-" * 60)
    
    for username, user_id in users:
        filename = f"user_{user_id.lower()}.png"
        generate_user_qr_json(username, user_id, filename)
        print()
    
    print("=" * 60)
    print(f"Generated {len(users)} user QR codes!")
    print()
    print("📌 IMPORTANT: User QR codes are BLUE to distinguish from item QR codes")
    print()
    print("How to use:")
    print("1. Scan a USER QR code first to login")
    print("2. Then scan ITEM QR codes")
    print("3. All scanned items will be tracked under that user")
    print("=" * 60)


if __name__ == "__main__":
    main()
