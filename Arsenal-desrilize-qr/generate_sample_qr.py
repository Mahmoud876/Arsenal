"""
QR Code Generator
Creates sample QR codes with serial numbers and categories for testing
"""

import qrcode
import json
from datetime import datetime


def generate_qr_json(serial, category, filename):
    """Generate QR code with JSON format."""
    data = {
        "serial": serial,
        "category": category
    }
    
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(json.dumps(data))
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    img.save(filename)
    print(f"✓ Generated: {filename}")
    print(f"  Data: {json.dumps(data)}")


def generate_qr_simple(serial, category, filename):
    """Generate QR code with simple comma-delimited format."""
    data = f"{serial},{category}"
    
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    img.save(filename)
    print(f"✓ Generated: {filename}")
    print(f"  Data: {data}")


def generate_qr_pipe(serial, category, filename):
    """Generate QR code with pipe-delimited format."""
    data = f"SERIAL:{serial}|CATEGORY:{category}"
    
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    img.save(filename)
    print(f"✓ Generated: {filename}")
    print(f"  Data: {data}")


def main():
    """Generate sample QR codes for testing."""
    print("=" * 60)
    print("QR Code Generator - Creating Sample QR Codes")
    print("=" * 60)
    print()
    
    # Sample data
    samples = [
        ("SN-001-2024", "Laptop - Dell XPS 15"),
        ("SN-002-2024", "Monitor - Samsung 27inch"),
        ("SN-003-2024", "Keyboard - Logitech MX"),
        ("SN-004-2024", "Mouse - Logitech MX Master"),
        ("SN-005-2024", "Headphones - Sony WH-1000XM5"),
    ]
    
    # Generate in different formats
    for i, (serial, category) in enumerate(samples, 1):
        # JSON format
        generate_qr_json(serial, category, f"sample_qr_json_{i}.png")
        print()
    
    print("-" * 60)
    print(f"Generated {len(samples)} sample QR codes in JSON format")
    print()
    print("You can also generate other formats:")
    print("- Simple format: generate_qr_simple(serial, category, filename)")
    print("- Pipe format: generate_qr_pipe(serial, category, filename)")
    print()
    print("Open these images and scan them with the GUI scanner!")
    print("=" * 60)


if __name__ == "__main__":
    main()
