import cv2
import numpy as np
from pyzbar.pyzbar import decode
import time

def scan_codes_from_camera():
    # Open default camera
    cap = cv2.VideoCapture(0)

    # Set high resolution (improves 1D barcode detection)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)

    if not cap.isOpened():
        cap.release()
        print("Error: Could not open camera.")
        return

    print("Camera opened. Point it at a QR code or barcode.")
    print("Press 'q' or 'ESC' to exit.")

    last_decoded_data = None

    while True:
        ret, frame = cap.read()
        if not ret:
            print("Error: Failed to capture image.")
            break

        # Convert to grayscale and enhance contrast (helps 1D barcodes)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)

        # Decode QR codes and barcodes
        decoded_objects = decode(gray)

        for obj in decoded_objects:
            try:
                decoded_data = obj.data.decode("utf-8")
            except UnicodeDecodeError:
                continue
            decoded_type = obj.type

            if decoded_data != last_decoded_data:
                print(f"\n[+] Detected {decoded_type}: {decoded_data}")
                last_decoded_data = decoded_data

            # Draw bounding box
            points = obj.polygon
            if len(points) > 4:
                hull = cv2.convexHull(np.array(points, dtype=np.float32))
                hull = np.int32(hull)
                cv2.polylines(frame, [hull], True, (0, 255, 0), 2)
            else:
                x, y, w, h = obj.rect
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)

            # Label with type + data
            x, y, w, h = obj.rect
            label = f"{decoded_type}: {decoded_data}"
            cv2.putText(frame, label, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX,
                        0.5, (0, 255, 0), 2)

        # Show frame
        cv2.imshow('QR & Barcode Scanner', frame)

        # Quit on 'q' or ESC
        if cv2.waitKey(1) & 0xFF in [ord('q'), 27]:
            break

        time.sleep(0.01)

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    scan_codes_from_camera()
