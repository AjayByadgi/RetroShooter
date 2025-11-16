import socket
import threading

# Configuration
HOST = '127.0.0.1'
PORT = 65432
BUFFER_SIZE = 1024

class GameDataReceiver:
    def __init__(self):
        self.shot_coords = None
        self.running = True
        self.thread = threading.Thread(target=self._start_server, daemon=True)
        self.thread.start()

    def _start_server(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind((HOST, PORT))
            s.listen(1)
            print(f"Socket Server listening on {HOST}:{PORT}")
            conn, addr = s.accept()
            print(f"Connected by {addr}")
            with conn:
                while self.running:
                    try:
                        data = conn.recv(BUFFER_SIZE)
                        if data:
                            # Data format expected: "x,y"
                            data_str = data.decode('utf-8').strip()
                            if ',' in data_str:
                                x, y = map(int, data_str.split(','))
                                self.shot_coords = (x, y)
                        else:
                            # Connection closed
                            break
                    except ConnectionResetError:
                        print("Client disconnected.")
                        break
                    except Exception as e:
                        # print(f"Server error: {e}") # Uncomment for debugging
                        pass # Keep listening

    def get_shot(self):
        """Retrieves and clears the latest shot coordinates."""
        coords = self.shot_coords
        self.shot_coords = None # Clear shot after retrieval
        return coords

    def stop(self):
        self.running = False
        # A simple way to stop the thread is to try and connect to it
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect((HOST, PORT))
        except:
            pass
        self.thread.join(timeout=1)