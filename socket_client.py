import socket

# Configuration
HOST = '127.0.0.1'
PORT = 65432

class GameDataSender:
    def __init__(self):
        self.socket = None
        self._connect()

    def _connect(self):
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((HOST, PORT))
            print("Socket Client connected.")
        except ConnectionRefusedError:
            print("Connection failed. Ensure server (Pygame) is running.")
            self.socket = None
        except Exception as e:
            # print(f"Client connection error: {e}") # Uncomment for debugging
            self.socket = None

    def send_shot(self, x, y):
        """Sends shot coordinates (x, y) to the server."""
        if self.socket:
            try:
                message = f"{x},{y}".encode('utf-8')
                self.socket.sendall(message)
            except Exception as e:
                print(f"Error sending data. Reconnecting... {e}")
                self.socket = None
                self._connect() # Attempt to reconnect

    def close(self):
        if self.socket:
            self.socket.close()