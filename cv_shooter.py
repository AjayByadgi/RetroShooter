import cv2
import mediapipe as mp
import time
from socket_client import GameDataSender # Import the client

# Setup MediaPipe
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(min_detection_confidence=0.7, min_tracking_confidence=0.5)
mp_draw = mp.solutions.drawing_utils

# Setup Socket Client
sender = GameDataSender()

# Camera setup
cap = cv2.VideoCapture(0)
# Define the size of the game window for coordinate mapping
GAME_WIDTH, GAME_HEIGHT = 800, 600

# Shot detection variables
IS_SHOOTING = False
LAST_SHOT_TIME = 0
SHOT_COOLDOWN = 0.5 # Seconds between shots

def check_trigger(hand_landmarks):
    """Detects a shot trigger (closed index and middle fingers)."""
    # Landmarks for index (8) and middle (12) finger tips
    index_tip = hand_landmarks.landmark[mp_hands.HandLandmark.INDEX_FINGER_TIP]
    middle_tip = hand_landmarks.landmark[mp_hands.HandLandmark.MIDDLE_FINGER_TIP]
    
    # Landmarks for index (6) and middle (10) finger PIPs (second joint)
    index_pip = hand_landmarks.landmark[mp_hands.HandLandmark.INDEX_FINGER_PIP]
    middle_pip = hand_landmarks.landmark[mp_hands.HandLandmark.MIDDLE_FINGER_PIP]
    
    # Check if tips are below the PIPs (indicating a closed/pulled trigger)
    index_closed = index_tip.y > index_pip.y
    middle_closed = middle_tip.y > middle_pip.y
    
    return index_closed and middle_closed

def map_coordinates(lx, ly, frame_w, frame_h, game_w, game_h):
    """Maps normalized landmark coordinates to game screen coordinates."""
    # Mirror x-axis for natural feel (e.g., pointing left on screen)
    game_x = int((1 - lx) * game_w) 
    game_y = int(ly * game_h)
    return game_x, game_y

while cap.isOpened():
    success, frame = cap.read()
    if not success:
        continue

    # Flip the frame horizontally for a more intuitive view
    frame = cv2.flip(frame, 1)
    
    # Get frame dimensions
    h, w, c = frame.shape
    
    # Convert the BGR image to RGB
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    
    # Process the frame and find hands
    result = hands.process(rgb_frame)

    if result.multi_hand_landmarks:
        for hand_landmarks in result.multi_hand_landmarks:
            # Draw landmarks
            mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
            
            # Use index finger tip as the "gun sight"
            index_tip = hand_landmarks.landmark[mp_hands.HandLandmark.INDEX_FINGER_TIP]
            
            # Map the point to game coordinates
            game_x, game_y = map_coordinates(index_tip.x, index_tip.y, w, h, GAME_WIDTH, GAME_HEIGHT)
            
            # Draw a visual crosshair for the user
            cv2.circle(frame, (int(index_tip.x * w), int(index_tip.y * h)), 
                       10, (0, 255, 255), 2)
            cv2.putText(frame, "Target", (int(index_tip.x * w) + 15, int(index_tip.y * h)), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)

            # Check for trigger pull
            is_triggered = check_trigger(hand_landmarks)
            
            current_time = time.time()
            if is_triggered and not IS_SHOOTING and (current_time - LAST_SHOT_TIME > SHOT_COOLDOWN):
                IS_SHOOTING = True
                LAST_SHOT_TIME = current_time
                print(f"💥 SHOT! Game Coords: ({game_x}, {game_y})")
                sender.send_shot(game_x, game_y)
            elif not is_triggered:
                IS_SHOOTING = False # Reset shooting state

    # Display status
    status_text = "STATUS: READY" if not IS_SHOOTING else "STATUS: FIRING"
    cv2.putText(frame, status_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
    
    # Display the frame
    cv2.imshow('Hand Gun Shooter - Point at the screen!', frame)

    if cv2.waitKey(5) & 0xFF == 27: # Press ESC to exit
        break

sender.close()
cap.release()
cv2.destroyAllWindows()