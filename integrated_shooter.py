import pygame
import cv2
import mediapipe as mp
import time
import random
import math
import json # Import json for structured leaderboard saving

# --- 1. Pygame Setup ---
pygame.init()

# Game Constants
WIDTH, HEIGHT = 800, 600
SCREEN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Retro AR Pixel Shooter with Dual Modes & Leaderboard")

# --- MODE CONSTANTS ---
MODE_STATIC_SHOT = "STATIC_SHOT (Pointer)"
MODE_RAY_SHOT = "RAY_SHOT (Laser)"
CURRENT_MODE = MODE_STATIC_SHOT # Starting mode

GAME_DURATION_SECONDS = 30

# --- LEADERBOARD CONSTANTS ---
LEADERBOARD_FILE = "retro_leaderboard.json"
MAX_LEADERBOARD_ENTRIES = 10 
NAME_MAX_LENGTH = 10 

# Retro Colors
BLACK = (0, 0, 0)
NEON_PINK = (255, 0, 255)
CYAN = (0, 255, 255)
BRIGHT_YELLOW = (255, 255, 0)
NEON_GREEN = (57, 255, 20)
SCANLINE_COLOR = (0, 0, 0, 50) # Faint black scanlines

# Retro Fonts
try:
    FONT_LG = pygame.font.SysFont('Courier New', 50, bold=True)
    FONT_SM = pygame.font.SysFont('Courier New', 30, bold=True)
    FONT_XS = pygame.font.SysFont('Courier New', 20, bold=True) 
    FONT_XL = pygame.font.SysFont('Courier New', 80, bold=True) 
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
THUMB_TRIGGER_THRESHOLD = 0.04 
PIXELATE_FACTOR = 5

# --- 3. CV Helper Functions ---

def map_coordinates(lx, ly, game_w, game_h):
    """Maps normalized landmark coordinates to game screen coordinates."""
    game_x = int(lx * game_w)
    game_y = int(ly * game_h)
    return game_x, game_y

def check_trigger(hand_landmarks):
    """Detects a shot trigger based on the thumb tip hitting the index finger knuckle (PIP)."""
    
    thumb_tip = hand_landmarks.landmark[mp_hands.HandLandmark.THUMB_TIP]
    index_pip = hand_landmarks.landmark[mp_hands.HandLandmark.INDEX_FINGER_PIP]
    
    distance = (
        (thumb_tip.x - index_pip.x)**2 + 
        (thumb_tip.y - index_pip.y)**2 + 
        (thumb_tip.z - index_pip.z)**2
    )**0.5
    
    return distance < THUMB_TRIGGER_THRESHOLD

# --- 4. Leaderboard Functions (UPDATED) ---

def load_leaderboard():
    """Loads the leaderboard from the JSON file."""
    try:
        with open(LEADERBOARD_FILE, 'r') as f:
            data = json.load(f)
            # Basic validation
            if isinstance(data, list) and all(isinstance(d, dict) and 'score' in d and 'name' in d for d in data):
                return data
            return []
    except (IOError, ValueError, json.JSONDecodeError):
        # File not found, empty, or corrupt
        return []

def save_leaderboard(leaderboard_data):
    """Saves the leaderboard to the JSON file, sorted and capped."""
    # Sort by score descending and keep only the top entries
    leaderboard_data.sort(key=lambda x: x['score'], reverse=True)
    leaderboard_data = leaderboard_data[:MAX_LEADERBOARD_ENTRIES]
    try:
        with open(LEADERBOARD_FILE, 'w') as f:
            json.dump(leaderboard_data, f, indent=4)
    except IOError:
        print("Error: Could not save leaderboard.")

def get_current_high_score(leaderboard):
    """Returns the top score or 0 if the list is empty."""
    return leaderboard[0]['score'] if leaderboard else 0

def check_for_new_high_score(current_score, leaderboard):
    """Checks if the current score qualifies for the leaderboard (top 10)."""
    if len(leaderboard) < MAX_LEADERBOARD_ENTRIES:
        return True
    return current_score > leaderboard[-1]['score']

# --- 5. Game Objects (Unchanged) ---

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
        self.image.fill(BLACK) 
        s = self.size // 5 
        pygame.draw.rect(self.image, self.color, (s, 0, s, s))
        pygame.draw.rect(self.image, self.color, (s*3, 0, s, s))
        pygame.draw.rect(self.image, self.color, (s*2, s, s, s))
        pygame.draw.rect(self.image, self.color, (0, s*2, s*5, s))
        pygame.draw.rect(self.image, self.color, (s, s*3, s, s))
        pygame.draw.rect(self.image, self.color, (s*3, s*3, s, s))

    def update(self):
        self.rect.x += self.direction[0] * self.speed
        self.rect.y += self.direction[1] * self.speed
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
        self.length = 20 
        self.speed = 15 
        self.color = BRIGHT_YELLOW
        self.dx, self.dy = unit_vector
        self.x, self.y = float(start_pos[0]), float(start_pos[1])
        self.image = pygame.Surface((1, 1), pygame.SRCALPHA)
        self.rect = self.image.get_rect(center=start_pos) 

    def update(self):
        self.x += self.dx * self.speed
        self.y += self.dy * self.speed
        self.rect.center = (int(self.x), int(self.y))
        if (self.x < -self.length or self.x > WIDTH + self.length or 
            self.y < -self.length or self.y > HEIGHT + self.length):
            self.kill()

    def draw(self, surface):
        trail_x = self.x - self.dx * self.length
        trail_y = self.y - self.dy * self.length
        pygame.draw.line(surface, self.color, (int(trail_x), int(trail_y)), (int(self.x), int(self.y)), 3)


# --- 6. Game Initialization ---
def reset_game():
    global score, hits, total_shots, start_time, game_state, all_sprites, targets, projectiles, player_name, new_high_score_entry
    
    score = 0
    hits = 0
    total_shots = 0
    start_time = time.time() 
    game_state = "PLAYING"
    player_name = ""
    new_high_score_entry = False

    all_sprites.empty()
    targets.empty()
    projectiles.empty() 

    for _ in range(NUM_TARGETS):
        target = Target()
        all_sprites.add(target)
        targets.add(target)

all_sprites = pygame.sprite.Group()
targets = pygame.sprite.Group()
projectiles = pygame.sprite.Group() 

NUM_TARGETS = 6

# Initial Load
leaderboard_data = load_leaderboard()
high_score = get_current_high_score(leaderboard_data)
player_name = ""
new_high_score_entry = False

# State Vars
game_state = "PLAYING" 
start_time = time.time()

# Create Scanline Surface
scanline_surface = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
for y in range(0, HEIGHT, 3):
    pygame.draw.line(scanline_surface, SCANLINE_COLOR, (0, y), (WIDTH, y), 1)

reset_game()

# --- 7. Main Game Loop ---
running = True
while running:
    
    # --- 1. Event Handling ---
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        
        # General Game Logic (Restart/Mode Toggle)
        if game_state == "PLAYING" or game_state == "GAME_OVER":
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    if CURRENT_MODE == MODE_STATIC_SHOT:
                        CURRENT_MODE = MODE_RAY_SHOT
                    else:
                        CURRENT_MODE = MODE_STATIC_SHOT
                    if CURRENT_MODE == MODE_STATIC_SHOT:
                        projectiles.empty()
                        all_sprites.remove(projectiles)
                    print(f"Switched Mode to: {CURRENT_MODE}")
        
        # Restart Logic
        if (game_state == "GAME_OVER" or game_state == "LEADERBOARD_VIEW") and event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                leaderboard_data = load_leaderboard()
                high_score = get_current_high_score(leaderboard_data)
                reset_game()
        
        # Name Entry Logic
        if game_state == "ENTER_NAME":
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    # Finalize name entry
                    if player_name.strip():
                        name_to_save = player_name.strip().upper()
                    else:
                        name_to_save = "ANON"
                    
                    leaderboard_data.append({'name': name_to_save, 'score': score})
                    save_leaderboard(leaderboard_data)
                    leaderboard_data = load_leaderboard() # Reload sorted data
                    
                    game_state = "LEADERBOARD_VIEW" # Move to display leaderboard
                
                elif event.key == pygame.K_BACKSPACE:
                    player_name = player_name[:-1]
                
                elif len(player_name) < NAME_MAX_LENGTH and event.unicode.isalnum():
                    player_name += event.unicode
    
    current_time = time.time()

    # --- 2. Playing State ---
    if game_state == "PLAYING":
        elapsed_time = current_time - start_time
        time_left = GAME_DURATION_SECONDS - elapsed_time

        # Check for Game Over
        if time_left <= 0:
            time_left = 0
            
            new_high_score_entry = check_for_new_high_score(score, leaderboard_data)
            
            if new_high_score_entry:
                game_state = "ENTER_NAME"
            else:
                # If they don't make the leaderboard, just show final stats/restart
                game_state = "GAME_OVER" 
            
            # --- CV and Shot Logic (Running only in PLAYING state) ---
        else:
            game_target_x, game_target_y = -1, -1 
            ray_aim_point = None
            ray_start = None
            
            success, frame = cap.read()
            if not success:
                # Simple error handling for camera
                SCREEN.fill(BLACK)
                error_text = FONT_LG.render("CAMERA ERROR", True, NEON_PINK)
                SCREEN.blit(error_text, error_text.get_rect(center=(WIDTH//2, HEIGHT//2)))
                pygame.display.flip()
                CLOCK.tick(60)
                continue

            frame = cv2.flip(frame, 1) 
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = hands.process(rgb_frame)

            if result.multi_hand_landmarks:
                hand_landmarks = result.multi_hand_landmarks[0]
                
                # 1. Get Tracking Points
                index_tip_lm = hand_landmarks.landmark[mp_hands.HandLandmark.INDEX_FINGER_TIP]
                wrist_lm = hand_landmarks.landmark[mp_hands.HandLandmark.WRIST]
                
                game_target_x, game_target_y = map_coordinates(index_tip_lm.x, index_tip_lm.y, WIDTH, HEIGHT)
                wrist_x, wrist_y = map_coordinates(wrist_lm.x, wrist_lm.y, WIDTH, HEIGHT)
                
                # 2. Trigger Check
                is_triggered = check_trigger(hand_landmarks) 
                
                # Setup ray variables
                ray_start = (wrist_x, wrist_y)
                ray_aim_point = (game_target_x, game_target_y)
                
                dx = ray_aim_point[0] - ray_start[0]
                dy = ray_aim_point[1] - ray_start[1]
                length = (dx**2 + dy**2)**0.5
                unit_vector = (0, 0)
                
                if length > 0.01: 
                    unit_vector = (dx / length, dy / length)
                    
                    if CURRENT_MODE == MODE_RAY_SHOT:
                        extension_factor = max(WIDTH, HEIGHT) * 2
                        extended_x = ray_start[0] + unit_vector[0] * extension_factor
                        extended_y = ray_start[1] + unit_vector[1] * extension_factor
                        ray_end_extended = (int(extended_x), int(extended_y))
                    
                
                if is_triggered and not IS_SHOOTING and (current_time - LAST_SHOT_TIME > SHOT_COOLDOWN):
                    
                    # --- SHOT REGISTERED ---
                    IS_SHOOTING = True 
                    LAST_SHOT_TIME = current_time
                    total_shots += 1
                    
                    if CURRENT_MODE == MODE_STATIC_SHOT:
                        shot_point = ray_aim_point 
                        hit_targets = [target for target in targets if target.rect.collidepoint(shot_point)]
                        
                        if hit_targets:
                            score += len(hit_targets) * 10
                            hits += len(hit_targets)
                            for target in hit_targets:
                                target.hit_time = current_time
                                target.kill()
                                new_target = Target()
                                all_sprites.add(new_target)
                                targets.add(new_target)
                                
                    elif CURRENT_MODE == MODE_RAY_SHOT:
                        if length > 0.01:
                            new_projectile = Projectile(ray_start, unit_vector)
                            projectiles.add(new_projectile)
                            all_sprites.add(new_projectile)
                            
                elif not is_triggered:
                    IS_SHOOTING = False

            # --- Rendering in PLAYING state ---

            # 1. Retro Pixelation Effect (Camera background)
            h, w, _ = frame.shape 
            small_frame = cv2.resize(frame, (w // PIXELATE_FACTOR, h // PIXELATE_FACTOR), interpolation=cv2.INTER_NEAREST)
            pixelated_frame = cv2.resize(small_frame, (w, h), interpolation=cv2.INTER_NEAREST)
            frame_rgb = cv2.cvtColor(pixelated_frame, cv2.COLOR_BGR2RGB) 
            frame_surface = pygame.surfarray.make_surface(frame_rgb.swapaxes(0, 1))
            frame_surface = pygame.transform.scale(frame_surface, (WIDTH, HEIGHT))
            SCREEN.blit(frame_surface, (0, 0)) 

            # 2. Update and Draw Game Sprites
            all_sprites.update()
            targets.draw(SCREEN) 
            for proj in projectiles:
                proj.draw(SCREEN)

            # 3. Handle Projectile-Target Collisions
            hits_dict = pygame.sprite.groupcollide(projectiles, targets, True, False) 
            for projectile, targets_hit in hits_dict.items():
                for target in targets_hit:
                    score += 10
                    hits += 1
                    target.hit_time = current_time
                    target.kill()
                    new_target = Target()
                    all_sprites.add(new_target)
                    targets.add(new_target)


            # 4. Draw Aiming Ray/Crosshair
            if game_target_x != -1:
                sight_color = NEON_PINK if IS_SHOOTING else CYAN
                
                if CURRENT_MODE == MODE_RAY_SHOT and length > 0.01:
                    pygame.draw.line(SCREEN, NEON_GREEN, ray_start, ray_end_extended, 2)
                
                cross_len = 15
                pygame.draw.line(SCREEN, sight_color, (game_target_x - cross_len, game_target_y), (game_target_x + cross_len, game_target_y), 3)
                pygame.draw.line(SCREEN, sight_color, (game_target_x, game_target_y - cross_len), (game_target_x, game_target_y + cross_len), 3)

            # 5. Draw Muzzle Flash
            if current_time - LAST_SHOT_TIME < 0.1 and total_shots > 0 and ray_aim_point:
                flash_pos = ray_aim_point 
                flash_size = 30
                pygame.draw.line(SCREEN, BRIGHT_YELLOW, (flash_pos[0] - flash_size, flash_pos[1] - flash_size), (flash_pos[0] + flash_size, flash_pos[1] + flash_size), 5)
                pygame.draw.line(SCREEN, BRIGHT_YELLOW, (flash_pos[0] - flash_size, flash_pos[1] + flash_size), (flash_pos[0] + flash_size, flash_pos[1] - flash_size), 5)
            
            # 6. Draw Scanlines
            SCREEN.blit(scanline_surface, (0, 0))

            # 7. Draw HUD
            accuracy = (hits / total_shots) * 100 if total_shots > 0 else 0
            
            score_text = FONT_LG.render(f"SCORE: {score}", True, BRIGHT_YELLOW)
            SCREEN.blit(score_text, (10, 10))
            
            stats_text = FONT_SM.render(f"HITS:{hits} SHOTS:{total_shots} ACC:{accuracy:.1f}%", True, NEON_GREEN)
            SCREEN.blit(stats_text, (10, 60))
            
            timer_text_color = CYAN if time_left > 10 else NEON_PINK
            timer_text = FONT_LG.render(f"TIME: {int(time_left)}", True, timer_text_color)
            timer_rect = timer_text.get_rect(topright=(WIDTH - 10, 10))
            SCREEN.blit(timer_text, timer_rect)

            hs_text = FONT_SM.render(f"BEST: {high_score}", True, CYAN)
            hs_rect = hs_text.get_rect(topright=(WIDTH - 10, 60))
            SCREEN.blit(hs_text, hs_rect)
            
            mode_color = NEON_GREEN if CURRENT_MODE == MODE_STATIC_SHOT else CYAN
            mode_text = FONT_XS.render(f"MODE: {CURRENT_MODE} (Press M)", True, mode_color)
            mode_rect = mode_text.get_rect(center=(WIDTH // 2, 20))
            SCREEN.blit(mode_text, mode_rect)

    
    # --- 3. Enter Name State ---
    elif game_state == "ENTER_NAME":
        SCREEN.fill(BLACK)
        
        prompt = FONT_LG.render("NEW HIGH SCORE!", True, BRIGHT_YELLOW)
        prompt_rect = prompt.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 150))
        SCREEN.blit(prompt, prompt_rect)
        
        score_display = FONT_SM.render(f"YOUR SCORE: {score}", True, NEON_GREEN)
        score_display_rect = score_display.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 80))
        SCREEN.blit(score_display, score_display_rect)

        name_prompt = FONT_SM.render("ENTER NAME (10 chars max):", True, CYAN)
        name_prompt_rect = name_prompt.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 20))
        SCREEN.blit(name_prompt, name_prompt_rect)
        
        # Draw the input box and blinking cursor
        input_surface = FONT_LG.render(player_name.upper() + ("_" if int(current_time * 2) % 2 else ""), True, NEON_PINK)
        input_rect = input_surface.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 80))
        
        # Draw a retro border box for the input
        pygame.draw.rect(SCREEN, NEON_PINK, (input_rect.left - 20, input_rect.top - 10, input_rect.width + 40, input_rect.height + 20), 3)
        
        SCREEN.blit(input_surface, input_rect)
        
        confirm_text = FONT_XS.render("PRESS ENTER TO SAVE", True, CYAN)
        confirm_text_rect = confirm_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 150))
        SCREEN.blit(confirm_text, confirm_text_rect)

    # --- 4. Leaderboard View State ---
    elif game_state == "LEADERBOARD_VIEW":
        SCREEN.fill(BLACK)
        
        title = FONT_XL.render("LEADERBOARD", True, BRIGHT_YELLOW)
        title_rect = title.get_rect(center=(WIDTH // 2, 80))
        SCREEN.blit(title, title_rect)
        
        y_offset = 150
        
        # Display the scores
        for i, entry in enumerate(leaderboard_data):
            rank = i + 1
            name = entry['name'].upper()
            score_val = entry['score']
            
            line_color = NEON_PINK if rank == 1 else CYAN
            if name == player_name.upper() and score_val == score:
                line_color = NEON_GREEN # Highlight the player's new entry
            
            rank_text = FONT_SM.render(f"{rank}.", True, line_color)
            name_text = FONT_SM.render(f"{name}", True, line_color)
            score_text = FONT_SM.render(f"{score_val}", True, line_color)
            
            SCREEN.blit(rank_text, (WIDTH // 2 - 200, y_offset))
            SCREEN.blit(name_text, (WIDTH // 2 - 100, y_offset))
            SCREEN.blit(score_text, (WIDTH // 2 + 150, y_offset))
            
            y_offset += 40
            if y_offset > HEIGHT - 100:
                break
                
        # Restart instruction
        restart_text = FONT_SM.render("PRESS 'R' TO PLAY AGAIN", True, NEON_GREEN)
        restart_rect = restart_text.get_rect(center=(WIDTH // 2, HEIGHT - 50))
        SCREEN.blit(restart_text, restart_rect)

    # --- 5. Game Over (Simple Display) State ---
    elif game_state == "GAME_OVER":
        SCREEN.fill(BLACK)
        
        game_over_text = FONT_XL.render("GAME OVER", True, NEON_PINK)
        game_over_rect = game_over_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 100))
        SCREEN.blit(game_over_text, game_over_rect)

        final_score_text = FONT_LG.render(f"FINAL SCORE: {score}", True, BRIGHT_YELLOW)
        final_score_rect = final_score_text.get_rect(center=(WIDTH // 2, HEIGHT // 2))
        SCREEN.blit(final_score_text, final_score_rect)
        
        final_hs_text = FONT_LG.render(f"HIGH SCORE: {high_score}", True, CYAN)
        final_hs_rect = final_hs_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 60))
        SCREEN.blit(final_hs_text, final_hs_rect)

        restart_text = FONT_SM.render("PRESS 'R' TO PLAY AGAIN", True, NEON_GREEN)
        restart_rect = restart_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 150))
        SCREEN.blit(restart_text, restart_rect)
    
    # --- 6. Final Display Update (Universal) ---
    pygame.display.flip()
    CLOCK.tick(60)

# Cleanup
cap.release()
pygame.quit()