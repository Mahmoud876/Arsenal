"""
Real-time QR Code Scanner using Webcam
ITEMS ONLY — no user QR codes.
"""

import cv2
from pyzbar import pyzbar
import numpy as np
import time


class WebcamQRScanner:
    def __init__(self, camera_index=0):
        self.camera_index = camera_index
        self.cap = None
        self.last_decoded_data = None
        self.last_decode_time = 0
        self.decode_cooldown = 2  # Seconds between same QR code alerts
        
    def start(self):
        self.cap = cv2.VideoCapture(self.camera_index)
        
        if not self.cap.isOpened():
            self.cap.release()
            print("Error: Could not open webcam.")
            return False
        
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        return True
    
    def stop(self):
        if self.cap:
            self.cap.release()
        cv2.destroyAllWindows()
    
    def decode_frame(self, frame):
        return pyzbar.decode(frame)
    
    def draw_qr_code(self, frame, decoded_obj):
        try:
            qr_data = decoded_obj.data.decode("utf-8")
        except UnicodeDecodeError:
            return None

        points = decoded_obj.polygon

        if len(points) > 4:
            points = cv2.convexHull(np.asarray(points, dtype=np.int32))
        if len(points) > 1:
            outline = np.asarray(points, dtype=np.int32).reshape(-1, 1, 2)
            cv2.polylines(frame, [outline], True, (0, 255, 0), 3)

        qr_type = decoded_obj.type
        
        text = f"{qr_type}: {qr_data}"
        (text_width, text_height), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        
        x = decoded_obj.rect.left
        y = decoded_obj.rect.top - 10
        
        if y < text_height + 10:
            y = decoded_obj.rect.top + decoded_obj.rect.height + text_height + 10
        
        cv2.rectangle(frame, (x, y - text_height - 5), (x + text_width + 5, y + 5), (0, 255, 0), -1)
        cv2.putText(frame, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        
        return qr_data
    
    def run(self):
        if not self.start():
            return
        
        print("=" * 60)
        print("Real-time ITEM QR Code Scanner")
        print("=" * 60)
        print("\nPress 'q' to quit")
        print("Press 's' to save current frame")
        print("\nScanning ITEMS only...")
        print("-" * 60)
        
        frame_count = 0
        
        while True:
            ret, frame = self.cap.read()
            
            if not ret:
                print("Error: Failed to capture frame.")
                break
            
            frame_count += 1
            decoded_objects = self.decode_frame(frame)
            
            current_time = time.time()
            for obj in decoded_objects:
                qr_data = self.draw_qr_code(frame, obj)
                if qr_data is None:
                    continue
                
                if qr_data != self.last_decoded_data or \
                   (current_time - self.last_decode_time) > self.decode_cooldown:
                    print(f"\n✓ ITEM QR Detected!")
                    print(f"  Type: {obj.type}")
                    print(f"  Data: {qr_data}")
                    print(f"  Time: {time.strftime('%H:%M:%S')}")
                    print("-" * 60)
                    
                    self.last_decoded_data = qr_data
                    self.last_decode_time = current_time
            
            cv2.putText(frame, "Press 'q' to quit | 's' to save frame", 
                       (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            cv2.putText(frame, f"Frame: {frame_count}", 
                       (10, frame.shape[0] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            
            cv2.imshow('ITEM QR Scanner - Press Q to Quit', frame)
            
            key = cv2.waitKey(1) & 0xFF
            
            if key == ord('q') or key == ord('Q'):
                print("\nScanning stopped by user.")
                break
            elif key == ord('s') or key == ord('S'):
                filename = f"qr_scan_{time.strftime('%Y%m%d_%H%M%S')}.png"
                cv2.imwrite(filename, frame)
                print(f"\n✓ Frame saved as: {filename}")
        
        self.stop()
        print("\nWebcam released. Goodbye!")


def main():
    scanner = WebcamQRScanner(camera_index=0)
    
    try:
        scanner.run()
    except KeyboardInterrupt:
        print("\n\nInterrupted by user.")
        scanner.stop()
    except Exception as e:
        print(f"\nError occurred: {e}")
        scanner.stop()


if __name__ == "__main__":
    main()
