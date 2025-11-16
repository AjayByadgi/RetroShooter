import pygame
import random
import time
from socket_server import GameDataReceiver # Import the server

# --- Pygame Setup ---
pygame.init()

# Game Constants
WIDTH, HEIGHT = 800, 600
SCREEN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Retro CV Shooter")

# Colors (Limited Retro Palette)
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
GREEN = (0, 168, 0)
RED = (255, 0, 0)
YELLOW = (255, 255, 0)

# Fonts
FONT = pygame.font.Font(None, 40)

# --- Game Objects ---

class Target(pygame.sprite.Sprite):
    def __init__(self):
        super().__init__()
        # Retro Pixel Art Target (simple shape)
        self.size = 50
        self.image = pygame.Surface((self.size, self.size), pygame.SRCALPHA)
        self.image.fill((0, 0, 0, 0)) # Transparent background
        
        # Draw concentric squares for target
        pygame.draw.rect(self.image, RED, (0, 0, self.size, self.size))
        pygame.draw.rect(self.image, WHITE, (5, 5, self.size-10, self.size-10))
        pygame.draw.rect(self.image, RED, (15, 15, self.size-30, self.size-30))
        
        self.rect = self.image.get_rect()
        self.rect.center = (random.randint(50, WIDTH - 50), random.randint(50, HEIGHT - 50))
        
        self.speed = random.choice([1, 2, 3])
        self.direction = random.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        self.hit_time = 0

    def update(self):
        # Basic Movement
        self.rect.x += self.direction[0] * self.speed
        self.rect.y += self.direction[1] * self.speed
        
        # Boundary Check (Bouncing)
        if self.rect.left < 0 or self.rect.right > WIDTH:
            self.direction = (-self.direction[0], self.direction[1])
        if self.rect.top < 0 or self.rect.bottom > HEIGHT:
            self.direction = (self.direction[0], -self.direction[1])

        # Hit flash effect
        if time.time() - self.hit_time < 0.1: # Flash for 0.1 seconds
            pygame.draw.circle(self.image, YELLOW, (self.size//2, self.size//2), self.size//2, 0)
        else:
            # Redraw target if not flashing (for movement updates)
            self.image.fill((0, 0, 0, 0))
            pygame.draw.rect(self.image, RED, (0, 0, self.size, self.size))
            pygame.draw.rect(self.image, WHITE, (5, 5, self.size-10, self.size-10))
            pygame.draw.rect(self.image, RED, (15, 15, self.size-30, self.size-30))

# --- Game Logic ---
all_sprites = pygame.sprite.Group()
targets = pygame.sprite.Group()

for _ in range(5):
    target = Target()
    all_sprites.add(target)
    targets.add(target)

# Score and game state
score = 0
hit_indicator_time = 0

# Scanline effect (for retro feel)
def draw_scanlines():
    for y in range(0, HEIGHT, 2):
        pygame.draw.line(SCREEN, (0, 0, 0, 50), (0, y), (WIDTH, y), 1)

# --- Main Game Loop ---
receiver = GameDataReceiver()
running = True
clock = pygame.time.Clock()

try:
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        # 1. Update Game State
        all_sprites.update()
        
        # 2. Check for Shot from CV Script
        shot_coords = receiver.get_shot()
        if shot_coords:
            shot_point = shot_coords
            hit = False
            
            # Check for collision with targets
            for target in targets:
                if target.rect.collidepoint(shot_point):
                    score += 10
                    target.hit_time = time.time()
                    hit_indicator_time = time.time()
                    hit = True
                    # Optional: Re-spawn target for difficulty
                    # target.rect.center = (random.randint(50, WIDTH - 50), random.randint(50, HEIGHT - 50))
                    break
            
            if not hit:
                # Flash miss indicator
                hit_indicator_time = time.time() - 0.5 # Use a past time for a short miss flash

        # 3. Drawing
        SCREEN.fill(BLACK) 
        
        # Draw all sprites
        all_sprites.draw(SCREEN)
        
        # Draw hit/miss indicator (crosshair at shot location)
        if time.time() - hit_indicator_time < 0.2:
            color = YELLOW if hit_indicator_time > 0 else RED
            # Draw a temporary shot marker
            pygame.draw.circle(SCREEN, color, shot_point, 10, 2) 

        # Draw Score
        score_text = FONT.render(f"SCORE: {score}", True, GREEN)
        SCREEN.blit(score_text, (10, 10))
        
        # Draw Retro Scanlines
        draw_scanlines()

        # Update the full display surface
        pygame.display.flip()

        # Cap the framerate
        clock.tick(60)

finally:
    # Cleanup
    receiver.stop()
    pygame.quit()