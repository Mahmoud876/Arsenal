#!/usr/bin/env python3
"""
Simple HTTP server for serving the transactions dashboard
"""
import http.server
import socketserver
import os
from pathlib import Path

PORT = 8888
DASHBOARD_PATH = Path(__file__).parent / 'transactions_dashboard.html'

class MyHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/' or self.path == '':
            self.path = '/transactions_dashboard.html'
        
        # Serve the file
        try:
            if self.path == '/transactions_dashboard.html':
                with open(DASHBOARD_PATH, 'r') as f:
                    content = f.read()
                self.send_response(200)
                self.send_header('Content-type', 'text/html')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(content.encode())
                return
        except Exception as e:
            print(f"Error: {e}")
        
        super().do_GET()
    
    def end_headers(self):
        # Add CORS headers
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        super().end_headers()

if __name__ == "__main__":
    os.chdir(Path(__file__).parent)
    
    with socketserver.TCPServer(("", PORT), MyHTTPRequestHandler) as httpd:
        print(f"🚀 Dashboard server running at http://localhost:{PORT}")
        print(f"📊 View transactions: http://localhost:{PORT}/transactions_dashboard.html")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n✋ Server stopped")
