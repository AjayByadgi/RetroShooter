import pygame
import cv2
import mediapipe as mp
import time
import random
import math # Import math for ray extension calculations

# --- 1. Pygame Setup ---
pygame.init()

# Game Constants
WIDTH, HEIGHT = 800, 600
SCREEN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Retro AR Pixel Shooter with Dual Modes")

# --- MODE CONSTANTS ---
MODE_STATIC_SHOT = "STATIC_SHOT (Pointer)"
MODE_RAY_SHOT = "RAY_SHOT (Laser)"
CURRENT_MODE = MODE_STATIC_SHOT # Starting mode

GAME_DURATION_SECONDS = 30
HIGH_SCORE_FILE = "retro_highscore.txt"
PIXELATE_FACTOR = 5 # How blocky to make the camera feed (higher is more blocky)

# Retro Colors
BLACK = (0, 0, 0)
NEON_PINK = (255, 0, 255)
CYAN = (0, 255, 255)
BRIGHT_YELLOW = (255, 255, 0)
NEON_GREEN = (57, 255, 20)
SCANLINE_COLOR = (0, 0, 0, 50) # Faint black scanlines

# Retro Fonts (Using a common monospaced font)
try:
    FONT_LG = pygame.font.SysFont('Courier New', 50, bold=True)
    FONT_SM = pygame.font.SysFont('Courier New', 30, bold=True)
    FONT_XS = pygame.font.SysFont('Courier New', 20, bold=True) # For mode text
    FONT_XL = pygame.font.SysFont('Courier New', 80, bold=True) # For "Game Over"
except:
    print("Courier New font not found, falling back to default.")
    FONT_LG = pygame.font.Font(None, 60)
    FONT_SM = pygame.font.Font(None, 40)
    FONT_XS = pygame.font.Font(None, 25)
    FONT_XL = pygame.font.Font(None, 90)

CLOCK = pygame.time.Clock()

# --- 2. MediaPipe and CV Setup ---
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(
    min_detection_confidence=0.5, 
    min_tracking_confidence=0.5,
    max_num_hands=1
)
mp_draw = mp.solutions.drawing_utils

# Camera Setup
cap = cv2.VideoCapture(0)
CAP_WIDTH, CAP_HEIGHT = 640, 480
cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAP_WIDTH)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAP_HEIGHT)

# Shot detection variables
IS_SHOOTING = False
LAST_SHOT_TIME = 0
SHOT_COOLDOWN = 0.2 

# STATIC TRIGGER VARIABLE (Index Finger Tip to Palm Distance Check)
INDEX_CLOSURE_THRESHOLD = 0.055 

# --- 3. CV Helper Functions ---

def map_coordinates(lx, ly, game_w, game_h):
    """
    Maps normalized landmark coordinates to game screen coordinates.
    Uses direct mapping (non-mirrored) for intuitive AR control.
    """
    # Fix: Use lx directly for non-mirrored (direct) control
    game_x = int(lx * game_w)
    game_y = int(ly * game_h)
    return game_x, game_y

def check_trigger(hand_landmarks):
    """Detects a shot trigger based on the distance between the index tip and its base (closure)."""
    
    # Landmarks for Index Tip (8) and Index Base (5 - MCP)
    index_tip = hand_landmarks.landmark[mp_hands.HandLandmark.INDEX_FINGER_TIP]
    index_mcp = hand_landmarks.landmark[mp_hands.HandLandmark.INDEX_FINGER_MCP]
    
    # Calculate the Euclidean distance between the tip and the base of the finger
    distance = (
        (index_tip.x - index_mcp.x)**2 + 
        (index_tip.y - index_mcp.y)**2 + 
        (index_tip.z - index_mcp.z)**2
    )**0.5
    
    return distance < INDEX_CLOSURE_THRESHOLD

# --- 4. High Score Functions ---

def load_high_score():
    """Loads the high score from the text file."""
    try:
        with open(HIGH_SCORE_FILE, 'r') as f:
            score = int(f.read())
            return score
    except (IOError, ValueError):
        # File not found or is empty/corrupt, return 0
        return 0

def save_high_score(score):
    """Saves the new high score to the text file."""
    global high_score
    if score > high_score:
        high_score = score
        try:
            with open(HIGH_SCORE_FILE, 'w') as f:
                f.write(str(score))
        except IOError:
            print("Error: Could not save high score.")

# --- 5. Game Objects ---

class Target(pygame.sprite.Sprite):
    def __init__(self):
        super().__init__()
        self.size = 50
        self.image = pygame.Surface((self.size, self.size), pygame.SRCALPHA)
        self.image.set_colorkey(BLACK) 
        self.rect = self.image.get_rect()
        
        self.rect.center = (random.randint(50, WIDTH - 50), random.randint(50, HEIGHT - 50))
        
        self.speed = random.choice([2, 3, 4]) 
        self.direction = random.choice([(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1)])
        self.hit_time = 0
        self.color = NEON_PINK
        self.draw_retro_target()

    def draw_retro_target(self):
        """Draws a blocky, invader-style target."""
        self.image.fill(BLACK) # Transparent background
        
        # Draw a blocky 'invader'
        s = self.size // 5 # Size of one pixel block
        # Row 1 (0-indexed)
        pygame.draw.rect(self.image, self.color, (s, 0, s, s))
        pygame.draw.rect(self.image, self.color, (s*3, 0, s, s))
        # Row 2
        pygame.draw.rect(self.image, self.color, (s*2, s, s, s))
        # Row 3
        pygame.draw.rect(self.image, self.color, (0, s*2, s*5, s))
        # Row 4
        pygame.draw.rect(self.image, self.color, (s, s*3, s, s))
        pygame.draw.rect(self.image, self.color, (s*3, s*3, s, s))

    def update(self):
        self.rect.x += self.direction[0] * self.speed
        self.rect.y += self.direction[1] * self.speed
        
        # Boundary collision logic
        if self.rect.left < 0 or self.rect.right > WIDTH:
            self.direction = (-self.direction[0], self.direction[1])
        if self.rect.top < 0 or self.rect.bottom > HEIGHT:
            self.direction = (self.direction[0], -self.direction[1])
        
        # Check for hit flash
        if time.time() - self.hit_time < 0.1: 
            if self.color != BRIGHT_YELLOW:
                self.color = BRIGHT_YELLOW
                self.draw_retro_target()
        else:
            if self.color != NEON_PINK:
                self.color = NEON_PINK
                self.draw_retro_target()

class Projectile(pygame.sprite.Sprite):
    def __init__(self, start_pos, unit_vector):
        super().__init__()
        self.length = 20 # Length of the laser segment
        self.speed = 15 # Pixels per frame
        self.color = BRIGHT_YELLOW
        
        self.dx, self.dy = unit_vector
        
        # Position is the leading edge of the segment
        # Use floating point coordinates for smoother movement
        self.x, self.y = float(start_pos[0]), float(start_pos[1])
        
        # Dummy surface/rect required by Pygame's Sprite class (for group management and collision)
        self.image = pygame.Surface((1, 1), pygame.SRCALPHA)
        self.rect = self.image.get_rect(center=start_pos) 

    def update(self):
        # 1. Move the leading edge
        self.x += self.dx * self.speed
        self.y += self.dy * self.speed
        
        # Update the rect center for collision checks
        self.rect.center = (int(self.x), int(self.y))
        
        # 2. Check boundaries (kill if leading edge is far off-screen)
        if (self.x < -self.length or self.x > WIDTH + self.length or 
            self.y < -self.length or self.y > HEIGHT + self.length):
            self.kill()

    def draw(self, surface):
        """Draws the moving laser beam segment."""
        # Calculate the trail end point
        trail_x = self.x - self.dx * self.length
        trail_y = self.y - self.dy * self.length
        
        # Draw the visible laser segment
        pygame.draw.line(surface, self.color, (int(trail_x), int(trail_y)), (int(self.x), int(self.y)), 3)


# --- 6. Game Initialization ---
all_sprites = pygame.sprite.Group()
targets = pygame.sprite.Group()
projectiles = pygame.sprite.Group() # NEW: Group for moving laser shots

NUM_TARGETS = 6
for _ in range(NUM_TARGETS):
    target = Target()
    all_sprites.add(target)
    targets.add(target)

# Game Stats
score = 0
hits = 0
total_shots = 0
shot_point = None
ray_points = None
# muzzle_flash_time is now unnecessary, using LAST_SHOT_TIME

# State & Timer Vars
high_score = load_high_score()
game_state = "PLAYING" 
start_time = time.time()

# --- Create Scanline Surface (once for performance) ---
scanline_surface = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
for y in range(0, HEIGHT, 3):
    pygame.draw.line(scanline_surface, SCANLINE_COLOR, (0, y), (WIDTH, y), 1)

# --- 7. Main Game Loop ---
running = True
while running:
    
    # --- 1. Event Handling (Global) ---
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        
        # Restart Logic
        if game_state == "GAME_OVER" and event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                # Reset all game variables to start over
                score = 0
                hits = 0
                total_shots = 0
                high_score = load_high_score() # Re-load high score
                start_time = time.time()       # Reset timer
                game_state = "PLAYING"
                
                # Respawn all targets
                all_sprites.empty()
                targets.empty()
                projectiles.empty() # Clear projectiles
                for _ in range(NUM_TARGETS):
                    target = Target()
                    all_sprites.add(target)
                    targets.add(target)
            
        # Mode Toggle Logic
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_m:
                if CURRENT_MODE == MODE_STATIC_SHOT:
                    CURRENT_MODE = MODE_RAY_SHOT
                else:
                    CURRENT_MODE = MODE_STATIC_SHOT
                print(f"Switched Mode to: {CURRENT_MODE}")
    
    # --- 2. Timer Calculation ---
    current_time = time.time()
    elapsed_time = current_time - start_time
    time_left = GAME_DURATION_SECONDS - elapsed_time

    
    # --- 3. Main Game Logic ---
    if game_state == "PLAYING":
        
        # --- A. Check for Game Over ---
        if time_left <= 0:
            time_left = 0 # Clamp at 0
            game_state = "GAME_OVER"
            save_high_score(score) # Check for and save a new high score
        
        # --- B. Get Frame from Camera ---
        success, frame = cap.read()
        if not success:
            continue
        
        frame = cv2.flip(frame, 1) # Flip horizontally for natural mirror effect
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = hands.process(rgb_frame)

        # --- C. Computer Vision and Shot Logic ---
        game_target_x, game_target_y = -1, -1 # Index Tip location
        shot_point = None # Used only for STATIC_SHOT instant hit location
        
        # ray_points is no longer used for the *shot* line
        
        ray_aim_point = None
        ray_start = None

        if result.multi_hand_landmarks:
            hand_landmarks = result.multi_hand_landmarks[0]
            
            # 1. Get Tracking Points
            index_tip_lm = hand_landmarks.landmark[mp_hands.HandLandmark.INDEX_FINGER_TIP]
            wrist_lm = hand_landmarks.landmark[mp_hands.HandLandmark.WRIST]
            
            # Map Index Tip for crosshair
            game_target_x, game_target_y = map_coordinates(index_tip_lm.x, index_tip_lm.y, WIDTH, HEIGHT)
            
            # Map Wrist for Ray Origin
            wrist_x, wrist_y = map_coordinates(wrist_lm.x, wrist_lm.y, WIDTH, HEIGHT)
            
            # 2. Trigger Check
            is_triggered = check_trigger(hand_landmarks)
            
            # Setup ray variables
            ray_start = (wrist_x, wrist_y)
            ray_aim_point = (game_target_x, game_target_y)
            ray_end_extended = ray_aim_point
            
            # Calculate Ray Vector and Extension (needed for aiming and projectile direction)
            dx = ray_aim_point[0] - ray_start[0]
            dy = ray_aim_point[1] - ray_start[1]
            length = (dx**2 + dy**2)**0.5
            
            unit_vector = (0, 0)
            if length > 0.01: 
                # Create unit vector
                unit_vector = (dx / length, dy / length)
                
                if CURRENT_MODE == MODE_RAY_SHOT:
                    # Extend the ray far beyond the screen for the aiming line
                    extension_factor = max(WIDTH, HEIGHT) * 2
                    extended_x = ray_start[0] + unit_vector[0] * extension_factor
                    extended_y = ray_start[1] + unit_vector[1] * extension_factor
                    ray_end_extended = (int(extended_x), int(extended_y))
            

            
            if is_triggered and not IS_SHOOTING and (current_time - LAST_SHOT_TIME > SHOT_COOLDOWN):
                
                # --- SHOT REGISTERED ---
                IS_SHOOTING = True # Lock to prevent rapid fire
                LAST_SHOT_TIME = current_time
                total_shots += 1
                
                if CURRENT_MODE == MODE_STATIC_SHOT:
                    # Mode 1: Static Shot (Instant hit at the crosshair point)
                    shot_point = ray_aim_point 
                    
                    # Instant collision check
                    hit_targets = [target for target in targets if target.rect.collidepoint(shot_point)]
                    
                    # Handle hits
                    if hit_targets:
                        score += len(hit_targets) * 10
                        hits += len(hit_targets)
                        for target in hit_targets:
                            target.hit_time = current_time
                            
                            # Target respawn
                            target.kill()
                            new_target = Target()
                            all_sprites.add(new_target)
                            targets.add(new_target)
                            
                elif CURRENT_MODE == MODE_RAY_SHOT:
                    # Mode 2: Ray Shot (Create a moving projectile)
                    
                    if length > 0.01:
                        # Create the projectile and add it to groups
                        new_projectile = Projectile(ray_start, unit_vector)
                        projectiles.add(new_projectile)
                        all_sprites.add(new_projectile)
                        
            # 4. Reset Shooting state only when the trigger is released
            elif not is_triggered:
                IS_SHOOTING = False

        # --- D. Rendering the AR Overlay ---

        # 1. Retro Pixelation Effect
        h, w, _ = frame.shape 
        small_frame = cv2.resize(frame, (w // PIXELATE_FACTOR, h // PIXELATE_FACTOR), interpolation=cv2.INTER_NEAREST)
        pixelated_frame = cv2.resize(small_frame, (w, h), interpolation=cv2.INTER_NEAREST)
        frame_rgb = cv2.cvtColor(pixelated_frame, cv2.COLOR_BGR2RGB) 
        frame_surface = pygame.surfarray.make_surface(frame_rgb.swapaxes(0, 1))
        frame_surface = pygame.transform.scale(frame_surface, (WIDTH, HEIGHT))
        SCREEN.blit(frame_surface, (0, 0)) 

        # 2. Update and Draw Game Sprites (Targets & Projectiles)
        all_sprites.update()
        
        # Targets are drawn using their surface/image
        all_sprites.draw(SCREEN) 
        
        # Projectiles are drawn manually because they are lines, not sprites with images
        for proj in projectiles:
            proj.draw(SCREEN)

        # 3. Handle Projectile-Target Collisions (NEW for RAY_SHOT mode)
        # Kill projectile (True), keep target (False)
        hits_dict = pygame.sprite.groupcollide(projectiles, targets, True, False) 
        for projectile, targets_hit in hits_dict.items():
            for target in targets_hit:
                score += 10
                hits += 1
                target.hit_time = current_time
                
                # Target respawn
                target.kill()
                new_target = Target()
                all_sprites.add(new_target)
                targets.add(new_target)


        # 4. Draw Aiming Ray (if RAY_SHOT mode) or Crosshair/Point
        if game_target_x != -1:
            sight_color = NEON_PINK if IS_SHOOTING else CYAN
            
            if CURRENT_MODE == MODE_RAY_SHOT:
                # Draw the continuous aiming ray (thin and green)
                pygame.draw.line(SCREEN, NEON_GREEN, ray_start, ray_end_extended, 2)
                
            # Draw Crosshair/Gun Sight (always drawn at index tip)
            cross_len = 15
            pygame.draw.line(SCREEN, sight_color, (game_target_x - cross_len, game_target_y), (game_target_x + cross_len, game_target_y), 3)
            pygame.draw.line(SCREEN, sight_color, (game_target_x, game_target_y - cross_len), (game_target_x, game_target_y + cross_len), 3)

        # 5. Draw Muzzle Flash (RETRO)
        # Check if a shot just occurred within the last 0.1 seconds
        if current_time - LAST_SHOT_TIME < 0.1 and total_shots > 0 and ray_aim_point:
            flash_pos = ray_aim_point 
            flash_size = 30
            # Draw a blocky 'X' or starburst
            pygame.draw.line(SCREEN, BRIGHT_YELLOW, (flash_pos[0] - flash_size, flash_pos[1] - flash_size), (flash_pos[0] + flash_size, flash_pos[1] + flash_size), 5)
            pygame.draw.line(SCREEN, BRIGHT_YELLOW, (flash_pos[0] - flash_size, flash_pos[1] + flash_size), (flash_pos[0] + flash_size, flash_pos[1] - flash_size), 5)
        
        # 6. Draw Scanlines over everything
        SCREEN.blit(scanline_surface, (0, 0))

        # 7. Draw HUD (RETRO)
        accuracy = (hits / total_shots) * 100 if total_shots > 0 else 0
        
        score_text = FONT_LG.render(f"SCORE: {score}", True, BRIGHT_YELLOW)
        SCREEN.blit(score_text, (10, 10))
        
        stats_text = FONT_SM.render(f"HITS:{hits} SHOTS:{total_shots} ACC:{accuracy:.1f}%", True, NEON_GREEN)
        SCREEN.blit(stats_text, (10, 60))
        
        # Timer & High Score
        timer_text_color = CYAN if time_left > 10 else NEON_PINK
        timer_text = FONT_LG.render(f"TIME: {int(time_left)}", True, timer_text_color)
        timer_rect = timer_text.get_rect(topright=(WIDTH - 10, 10))
        SCREEN.blit(timer_text, timer_rect)

        hs_text = FONT_SM.render(f"BEST: {high_score}", True, CYAN)
        hs_rect = hs_text.get_rect(topright=(WIDTH - 10, 60))
        SCREEN.blit(hs_text, hs_rect)
        
        # Mode Display (NEW)
        mode_color = NEON_GREEN if CURRENT_MODE == MODE_STATIC_SHOT else CYAN
        mode_text = FONT_XS.render(f"MODE: {CURRENT_MODE} (Press M)", True, mode_color)
        mode_rect = mode_text.get_rect(center=(WIDTH // 2, 20))
        SCREEN.blit(mode_text, mode_rect)

    
    # --- 4. Game Over Screen (RETRO) ---
    elif game_state == "GAME_OVER":
        # Fill with solid black for a retro menu feel
        SCREEN.fill(BLACK)
        
        # "GAME OVER" Text
        game_over_text = FONT_XL.render("GAME OVER", True, NEON_PINK)
        game_over_rect = game_over_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 100))
        SCREEN.blit(game_over_text, game_over_rect)

        # Final Score
        final_score_text = FONT_LG.render(f"FINAL SCORE: {score}", True, BRIGHT_YELLOW)
        final_score_rect = final_score_text.get_rect(center=(WIDTH // 2, HEIGHT // 2))
        SCREEN.blit(final_score_text, final_score_rect)
        
        # High Score
        final_hs_text = FONT_LG.render(f"HIGH SCORE: {high_score}", True, CYAN)
        final_hs_rect = final_hs_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 60))
        SCREEN.blit(final_hs_text, final_hs_rect)

        # Restart instruction
        restart_text = FONT_SM.render("PRESS 'R' TO PLAY AGAIN", True, NEON_GREEN)
        restart_rect = restart_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 150))
        SCREEN.blit(restart_text, restart_rect)
    
    # --- 5. Final Display Update (Universal) ---
    pygame.display.flip()
    CLOCK.tick(60)

# Cleanup
cap.release()
pygame.quit()