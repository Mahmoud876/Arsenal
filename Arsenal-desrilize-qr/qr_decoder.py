"""
QR Code Decoder Application
This script decodes QR codes from image files.
"""

import cv2
from pyzbar import pyzbar
import sys
import os


def decode_qr_code(image_path):
    """
    Decode QR code from an image file.
    
    Args:
        image_path (str): Path to the image file containing QR code
        
    Returns:
        list: List of decoded QR code data
    """
    # Check if file exists
    if not os.path.exists(image_path):
        print(f"Error: File '{image_path}' not found.")
        return []
    
    # Read the image
    image = cv2.imread(image_path)
    
    if image is None:
        print(f"Error: Unable to read image '{image_path}'.")
        return []
    
    # Decode QR codes in the image
    decoded_objects = pyzbar.decode(image)
    
    return decoded_objects


def display_qr_data(decoded_objects):
    """
    Display decoded QR code data.
    
    Args:
        decoded_objects (list): List of decoded objects from pyzbar
    """
    if not decoded_objects:
        print("No QR codes found in the image.")
        return
    
    print(f"\nFound {len(decoded_objects)} QR code(s):\n")
    
    for i, obj in enumerate(decoded_objects, 1):
        print(f"QR Code #{i}:")
        print(f"  Type: {obj.type}")
        print(f"  Data: {obj.data.decode('utf-8')}")
        print(f"  Position: {obj.rect}")
        print()


def main():
    """
    Main function to run the QR code decoder.
    """
    print("=" * 50)
    print("QR Code Decoder Application")
    print("=" * 50)
    
    # Check if image path is provided
    if len(sys.argv) < 2:
        print("\nUsage: python qr_decoder.py <path_to_image>")
        print("Example: python qr_decoder.py qr_code.png")
        return
    
    image_path = sys.argv[1]
    
    print(f"\nProcessing image: {image_path}")
    print("-" * 50)
    
    # Decode QR code
    decoded_objects = decode_qr_code(image_path)
    
    # Display results
    display_qr_data(decoded_objects)


if __name__ == "__main__":
    main()
