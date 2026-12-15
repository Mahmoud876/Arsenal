import qrcode
import json

def generate_item_qr(serial: str, category: str, filename: str):
    """
    Generate a QR code for an item.
    """
    data = json.dumps({
        "serial": serial,
        "category": category
    })
    
    _generate_qr_image(data, filename)


def generate_user_qr(user_id: str, username: str, filename: str):
    """
    Generate a QR code for a user.
    """
    data = json.dumps({
        "id": user_id,
        "username": username
    })
    
    _generate_qr_image(data, filename)


def _generate_qr_image(data: str, filename: str):
    """
    Helper function to generate a QR code image from data.
    """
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
    print(f"QR code saved to {filename}!")


# Example usage
generate_item_qr("1234tdfas", "type1", "item_qr.png")
generate_user_qr("5678abcd", "john_doe", "user_qr.png")
