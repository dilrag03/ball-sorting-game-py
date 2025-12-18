import pygame
import sys
import random

import time

# --- CONSTANTS ---
SCREEN_WIDTH = 1200
SCREEN_HEIGHT = 700

# Colors
COLOR_BG = (15, 15, 25)
COLOR_TUBE_OUTLINE = (200, 220, 255)
COLOR_TUBE_GLASS = (200, 220, 255, 50)
COLOR_HOVER = (255, 255, 255)
COLOR_SELECTED = (255, 215, 0)
COLOR_TEXT = (255, 255, 255)
COLOR_P1 = (100, 200, 255)
COLOR_P2 = (255, 100, 100)

# Ball Colors (Vibrant)
BALL_COLORS = [
    (255, 69, 58),   # Red
    (10, 132, 255),  # Blue
    (50, 215, 75),   # Green
    (255, 159, 10),  # Orange
    (191, 90, 242),  # Purple
    (255, 214, 10),  # Yellow
    (255, 255, 255), # White
    (255, 105, 180), # Pink
]

# Config
FPS = 60
TUBE_CAPACITY = 4

# Dimensions
TUBE_WIDTH = 55
TUBE_HEIGHT = 200
BALL_RADIUS = 22
TUBE_SPACING = 15
MARGIN_TOP = 150

# Logic
PARTICLE_COUNT = 150

# --- LEVELS ---
LEVELS = [
    {"tubes": 4, "empty": 2, "colors": 2}, # Level 1
    {"tubes": 5, "empty": 2, "colors": 3}, # Level 2
    {"tubes": 6, "empty": 2, "colors": 4}, # Level 3
    {"tubes": 7, "empty": 2, "colors": 5}, # Level 4
    {"tubes": 8, "empty": 2, "colors": 6}, # Level 5
    {"tubes": 9, "empty": 2, "colors": 7}, # Level 6
]

# Game States
STATE_MENU = 10
STATE_PLAYING = 0
STATE_INTERMISSION = 1
STATE_GAME_OVER = 2

# --- SOLVER HELPERS ---
def get_state_signature(tubes):
    return tuple(tuple(t) for t in tubes)

def is_solved(tubes):
    for tube in tubes:
        if not tube: continue
        if len(tube) != TUBE_CAPACITY: return False
        if not all(b == tube[0] for b in tube): return False
    return True


# --- GAME CLASS ---
class BallSortGame:
    def __init__(self, player_id):
        self.player_id = player_id
        self.current_level_idx = 0
        self.tubes = []
        self.selected_tube_idx = None
        self.cursor_idx = 0
        self.moves = 0
        self.completed = False
        self.wins = 0
        
        # Auto-Solve State
        self.solution_moves = []
        self.is_solving = False
        self.solve_timer = 0
        self.auto_mode = False # Toggle switch
        
        # self.generate_level() # Don't generate on init, wait for menu selection


    def generate_level(self):
        self.moves = 0
        self.selected_tube_idx = None
        self.completed = False
        self.cursor_idx = 0
        
        # Determine config
        if self.current_level_idx < len(LEVELS):
            config = LEVELS[self.current_level_idx]
            num_tubes = config["tubes"]
            num_colors = config["colors"]
        else:
            # Infinite Levels: Randomize difficult parameters
            # Cap at 10 tubes / 8 colors to fit screen reasonably
            num_tubes = min(10, 8 + (self.current_level_idx - len(LEVELS)) // 2) 
            num_colors = min(8, num_tubes - 2)
        
        # Generate Balls
        balls = []
        for i in range(num_colors):
            color_idx = i % len(BALL_COLORS)
            balls.extend([color_idx] * TUBE_CAPACITY)
            
        random.shuffle(balls)
        
        self.tubes = []
        for i in range(num_tubes):
            if i < num_colors:
                tube_balls = balls[i*TUBE_CAPACITY : (i+1)*TUBE_CAPACITY]
                self.tubes.append(list(tube_balls))
            else:
                self.tubes.append([]) # Empty tubes

        # If Auto Mode is on, start solving immediately
        if self.auto_mode:
            self.start_auto_solve()

    def start_auto_solve(self):
        self.is_solving = True
        self.solution_moves = self.solve_game()
        self.solve_timer = 0
        self.selected_tube_idx = None # Reset selection

    def solve_game(self):
        # BFS Solver
        initial_state = get_state_signature(self.tubes)
        queue = [(initial_state, [])] # (state, moves_path)
        visited = {initial_state}
        
        # Limit iterations to prevent freezing
        iterations = 0
        MAX_ITERATIONS = 5000 
        
        import collections
        queue = collections.deque([(initial_state, [])])
        
        while queue:
            iterations += 1
            if iterations > MAX_ITERATIONS:
                print("Solver timed out")
                return []
                
            current_tubes, path = queue.popleft()
            
            if is_solved(current_tubes):
                return path
            
            # Generate valid moves
            # Convert tuple of tuples back to list of lists for manipulation check logic
            # Actually, let's just write a statless move checker for the solver
            
            # Identify valid moves from current_tubes
            for i in range(len(current_tubes)):
                src = current_tubes[i]
                if not src: continue
                
                ball = src[-1]
                
                for j in range(len(current_tubes)):
                    if i == j: continue
                    dst = current_tubes[j]
                    
                    # Check Logic
                    valid = False
                    if len(dst) < TUBE_CAPACITY:
                        if not dst or dst[-1] == ball:
                            valid = True
                    
                    if valid:
                        # Optimization: Don't move a ball from a sorted color usage to an empty tube
                        # (e.g. if we have [R, R] don't move R to [])
                        # Actually simpler optimization: Don't move color C to empty if tube i only contains C
                        if not dst and all(b == ball for b in src):
                            continue
                            
                        # Apply move
                        new_tubes_list = [list(t) for t in current_tubes]
                        new_tubes_list[j].append(new_tubes_list[i].pop())
                        new_state = get_state_signature(new_tubes_list)
                        
                        if new_state not in visited:
                            visited.add(new_state)
                            new_path = path + [(i, j)]
                            queue.append((new_state, new_path))
                            
        return []

    def update_auto(self):
        if not self.is_solving:
            return

        if self.completed:
            self.is_solving = False
            return

        if not self.solution_moves:
            self.is_solving = False # No solution or finished
            return

        self.solve_timer += 1
        if self.solve_timer > 10: # Move speed (frames)
            self.solve_timer = 0
            move = self.solution_moves.pop(0)
            self.move_ball(move[0], move[1])
            self.moves += 1
            if self.check_win():
                self.completed = True
                self.is_solving = False

    def handle_input(self, action):

        if self.completed:
            return

        if action == 'LEFT':
            self.cursor_idx = (self.cursor_idx - 1) % len(self.tubes)
        elif action == 'RIGHT':
            self.cursor_idx = (self.cursor_idx + 1) % len(self.tubes)
        elif action == 'SELECT':
            self.select_tube(self.cursor_idx)

    def select_tube(self, idx):
        if self.selected_tube_idx is None:
            if len(self.tubes[idx]) > 0:
                self.selected_tube_idx = idx
        else:
            if self.selected_tube_idx == idx:
                self.selected_tube_idx = None # Deselect
            else:
                if self.move_ball(self.selected_tube_idx, idx):
                    self.selected_tube_idx = None
                    self.moves += 1
                    if self.check_win():
                        self.completed = True
                else:
                    if len(self.tubes[idx]) > 0:
                        self.selected_tube_idx = idx
                    else:
                        self.selected_tube_idx = None

    def move_ball(self, from_idx, to_idx):
        src_tube = self.tubes[from_idx]
        dst_tube = self.tubes[to_idx]

        if not src_tube: return False
        ball = src_tube[-1]
        
        if len(dst_tube) >= TUBE_CAPACITY: return False
        if not dst_tube or dst_tube[-1] == ball:
            dst_tube.append(src_tube.pop())
            return True
        return False

    def check_win(self):
        for tube in self.tubes:
            if not tube: continue
            if len(tube) != TUBE_CAPACITY: return False
            first_color = tube[0]
            if not all(b == first_color for b in tube): return False
        return True
    
    def advance_level(self):
        self.current_level_idx += 1
        self.generate_level()

# --- RENDERING HELPERS ---
def draw_centered_text(surface, text, font, color, center_x, center_y):
    surf = font.render(text, True, color)
    rect = surf.get_rect(center=(center_x, center_y))
    surface.blit(surf, rect)
    return rect

def draw_ball(surface, x, y, radius, color):
    pygame.draw.circle(surface, color, (x, y), radius)
    pygame.draw.circle(surface, (0, 0, 0, 50), (x, y), radius, 1)

def draw_test_tube(surface, x, y, is_selected, is_cursor):
    rect = (x, y, TUBE_WIDTH, TUBE_HEIGHT)
    glass_s = pygame.Surface((TUBE_WIDTH, TUBE_HEIGHT), pygame.SRCALPHA)
    rx, ry, rw, rh = 0, 0, TUBE_WIDTH, TUBE_HEIGHT
    
    glass_color = COLOR_TUBE_GLASS
    pygame.draw.rect(glass_s, glass_color, (rx, ry, rw, rh), border_radius=TUBE_WIDTH//2)
    pygame.draw.rect(glass_s, COLOR_TUBE_OUTLINE, (rx, ry, rw, 10), 2, border_radius=3)
    
    outline_color = COLOR_TUBE_OUTLINE
    if is_selected:
        outline_color = COLOR_SELECTED
    
    thickness = 3
    if is_cursor:
        thickness = 5
        pygame.draw.polygon(surface, COLOR_SELECTED, [(x + TUBE_WIDTH//2, y - 20), (x + TUBE_WIDTH//2 - 10, y - 35), (x + TUBE_WIDTH//2 + 10, y - 35)])

    pygame.draw.rect(glass_s, outline_color, (rx, ry, rw, rh), thickness, border_radius=TUBE_WIDTH//2)
    pygame.draw.line(glass_s, (255, 255, 255, 100), (10, 20), (10, rh - 20), 3)
    surface.blit(glass_s, rect)

def draw_game_instance(surface, game, start_x, start_y, label, area_width=None):
    font = pygame.font.SysFont('arial', 24, bold=True)
    color = COLOR_P1 if game.player_id == 1 else COLOR_P2
    label_surf = font.render(f"{label} (Lvl {game.current_level_idx + 1}) | Wins: {game.wins}", True, color)
    surface.blit(label_surf, (start_x + 20, start_y - 60))

    # Mode Indicator
    mode_text = "MODE: AUTO" if game.auto_mode else "MODE: MANUAL"
    mode_color = (100, 255, 100) if game.auto_mode else (150, 150, 150)
    mode_surf = pygame.font.SysFont('arial', 18).render(mode_text, True, mode_color)
    surface.blit(mode_surf, (start_x + 20, start_y - 30))
    
    # Solver Status
    if game.is_solving:
        status_surf = pygame.font.SysFont('arial', 18).render("SOLVING...", True, (255, 215, 0))
        surface.blit(status_surf, (start_x + 150, start_y - 30))


    num_tubes = len(game.tubes)
    board_width = num_tubes * TUBE_WIDTH + (num_tubes - 1) * TUBE_SPACING
    
    if area_width is None:
        player_area_width = SCREEN_WIDTH // 2
    else:
        player_area_width = area_width

    centering_offset = (player_area_width - board_width) // 2
    
    for i, tube in enumerate(game.tubes):
        tube_x = start_x + centering_offset + i * (TUBE_WIDTH + TUBE_SPACING)
        tube_y = start_y
        
        for j, ball_color_idx in enumerate(tube):
            ball_color = BALL_COLORS[ball_color_idx]
            cx = tube_x + TUBE_WIDTH // 2
            base_y = tube_y + TUBE_HEIGHT - (TUBE_WIDTH // 2)
            cy = base_y - (j * (BALL_RADIUS * 2 + 2))
            
            if i == game.selected_tube_idx and j == len(tube) - 1:
                cy -= 40
            
            draw_ball(surface, cx, cy, BALL_RADIUS, ball_color)
            
        draw_test_tube(surface, tube_x, tube_y, i == game.selected_tube_idx, i == game.cursor_idx)

    if game.completed:
        win_text = font.render("ROUND WON!", True, (0, 255, 0))
        text_rect = win_text.get_rect(center=(start_x + player_area_width//2, start_y + TUBE_HEIGHT + 40))
        surface.blit(win_text, text_rect)

# --- MAIN ---
def main():
    pygame.init()
    window = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption("Ball Sort Multiplayer")
    clock = pygame.time.Clock()
    font_lg = pygame.font.SysFont('arial', 60, bold=True)
    font_md = pygame.font.SysFont('arial', 40)
    font_sm = pygame.font.SysFont('arial', 24)

    p1_game = BallSortGame(1)
    p2_game = BallSortGame(2)
    
    start_time = time.time()
    last_round_winner = None
    
    # Mode selection
    multiplayer_mode = True # Default
    state = STATE_MENU
    
    run = True
    while run:
        clock.tick(FPS)
        window.fill(COLOR_BG)
        
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                run = False
            
            if event.type == pygame.KEYDOWN:
                if state == STATE_MENU:
                    if event.key == pygame.K_1:
                        multiplayer_mode = False
                        state = STATE_PLAYING
                        start_time = time.time()
                        p1_game.generate_level()
                    if event.key == pygame.K_2:
                        multiplayer_mode = True
                        state = STATE_PLAYING
                        start_time = time.time()
                        p1_game.generate_level()
                        p2_game.generate_level()

                if state == STATE_PLAYING:
                    # P1 Controls

                    if event.key == pygame.K_a: p1_game.handle_input('LEFT')
                    if event.key == pygame.K_d: p1_game.handle_input('RIGHT')
                    if event.key == pygame.K_SPACE: p1_game.handle_input('SELECT')
                    # P2 Controls
                    if multiplayer_mode:
                        if event.key == pygame.K_LEFT: p2_game.handle_input('LEFT')
                        if event.key == pygame.K_RIGHT: p2_game.handle_input('RIGHT')
                        if event.key == pygame.K_RETURN: p2_game.handle_input('SELECT')
                    # Reset
                    if event.key == pygame.K_r:
                        p1_game.generate_level()
                        if multiplayer_mode: p2_game.generate_level()
                    
                    # Auto Solve Triggers
                    if event.key == pygame.K_s: p1_game.start_auto_solve()
                    if multiplayer_mode:
                        if event.key == pygame.K_DOWN: p2_game.start_auto_solve()
                    
                    # Auto Mode Toggles
                    if event.key == pygame.K_m: 
                        p1_game.auto_mode = not p1_game.auto_mode
                        if p1_game.auto_mode and not p1_game.completed: p1_game.start_auto_solve()
                    if multiplayer_mode:
                        if event.key == pygame.K_KP0: 
                            p2_game.auto_mode = not p2_game.auto_mode
                            if p2_game.auto_mode and not p2_game.completed: p2_game.start_auto_solve()


                elif state == STATE_INTERMISSION:
                    if event.key == pygame.K_SPACE: # Continue
                        p1_game.advance_level()
                        if multiplayer_mode: p2_game.advance_level()
                        state = STATE_PLAYING
                    elif event.key == pygame.K_ESCAPE: # Stop/Game Over
                        state = STATE_GAME_OVER

                elif state == STATE_GAME_OVER:
                     if event.key == pygame.K_ESCAPE:
                         run = False
                     if event.key == pygame.K_r: # Restart to Menu
                        state = STATE_MENU

        if state == STATE_MENU:
            draw_centered_text(window, "BALL SORT PUZZLE", font_lg, COLOR_SELECTED, SCREEN_WIDTH//2, 100)
            draw_centered_text(window, "1. SOLO GAME", font_md, COLOR_HOVER, SCREEN_WIDTH//2, 200)
            draw_centered_text(window, "2. MULTIPLAYER RACE", font_md, COLOR_HOVER, SCREEN_WIDTH//2, 260)
            
            # Controls Info
            y_start = 380
            draw_centered_text(window, "--- CONTROLS ---", font_sm, (200, 200, 200), SCREEN_WIDTH//2, y_start)
            
            # P1 Left, P2 Right
            p1_x = SCREEN_WIDTH // 3
            p2_x = 2 * SCREEN_WIDTH // 3
            
            draw_centered_text(window, "PLAYER 1", font_sm, COLOR_P1, p1_x, y_start + 40)
            draw_centered_text(window, "Move: A / D", font_sm, COLOR_TEXT, p1_x, y_start + 70)
            draw_centered_text(window, "Select: SPACE", font_sm, COLOR_TEXT, p1_x, y_start + 100)
            draw_centered_text(window, "Auto Solve: S", font_sm, COLOR_TEXT, p1_x, y_start + 130)
            draw_centered_text(window, "Toggle Auto: M", font_sm, COLOR_TEXT, p1_x, y_start + 160)

            draw_centered_text(window, "PLAYER 2", font_sm, COLOR_P2, p2_x, y_start + 40)
            draw_centered_text(window, "Move: Arrows", font_sm, COLOR_TEXT, p2_x, y_start + 70)
            draw_centered_text(window, "Select: ENTER", font_sm, COLOR_TEXT, p2_x, y_start + 100)
            draw_centered_text(window, "Auto Solve: DOWN", font_sm, COLOR_TEXT, p2_x, y_start + 130)
            draw_centered_text(window, "Toggle Auto: Num0", font_sm, COLOR_TEXT, p2_x, y_start + 160)

            
        elif state == STATE_PLAYING:
            elapsed = int(time.time() - start_time)
            
            # Logic Updates
            p1_game.update_auto()
            if multiplayer_mode: p2_game.update_auto()

            
            # Logic
            if multiplayer_mode:
                if p1_game.completed and not p2_game.completed:
                    last_round_winner = 1
                    p1_game.wins += 1
                    state = STATE_INTERMISSION
                elif p2_game.completed and not p1_game.completed:
                    last_round_winner = 2
                    p2_game.wins += 1
                    state = STATE_INTERMISSION
            else:
                # Solo Logic: Just check P1
                if p1_game.completed:
                    last_round_winner = 1 # Considered winner against level
                    p1_game.wins += 1
                    state = STATE_INTERMISSION
            
            # Drawing
            if multiplayer_mode:
                pygame.draw.line(window, (50, 50, 70), (SCREEN_WIDTH//2, 0), (SCREEN_WIDTH//2, SCREEN_HEIGHT), 2)
                draw_game_instance(window, p1_game, 0, MARGIN_TOP, "Player 1")
                draw_game_instance(window, p2_game, SCREEN_WIDTH//2, MARGIN_TOP, "Player 2")
            else:
                # Solo: Center P1
                # To center P1, we need to adjust the start_x such that it draws in middle
                # draw_game_instance uses start_x to offset.
                # The board width calculation inside draw_menu is: board_width = num_tubes * TUBE_WIDTH...
                # We can just pass SCREEN_WIDTH//4 to roughly center it or calculate better.
                # Actually, draw_game_instance does its own centering calculation relative to the provider Player Area Width (SCREEN_WIDTH//2 usually).
                # We should refactor/hack draw_game_instance to accept width.
                # For now, let's just pass 0 but modify the player area width context or just render at SCREEN_WIDTH//4?
                # Better: Let's just create a custom rendering call or modify draw_game_instance logic.
                # Let's assume we pass full screen width as offset?
                # Helper: draw_game_instance(surface, game, start_x, start_y, label, area_width=SCREEN_WIDTH)
                
                # We will modify draw_game_instance below to take area_width
                draw_game_instance(window, p1_game, 0, MARGIN_TOP, "Player 1", area_width=SCREEN_WIDTH)

            # Time HUD
            time_surf = font_sm.render(f"Time: {elapsed//60:02}:{elapsed%60:02}", True, COLOR_TEXT)
            window.blit(time_surf, (SCREEN_WIDTH//2 - time_surf.get_width()//2, 20))

        elif state == STATE_INTERMISSION:
            # Draw semi-transparent overlay
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 180))
            window.blit(overlay, (0, 0))
            
            winner_color = COLOR_P1 if last_round_winner == 1 else COLOR_P2
            winner_text = f"PLAYER {last_round_winner} WINS LEVEL {p1_game.current_level_idx + 1}!"
            
            draw_centered_text(window, winner_text, font_lg, winner_color, SCREEN_WIDTH//2, SCREEN_HEIGHT//3)
            
            draw_centered_text(window, "Press SPACE to Continue to Next Level", font_md, COLOR_TEXT, SCREEN_WIDTH//2, SCREEN_HEIGHT//2)

            draw_centered_text(window, "Press ESC to Stop and See Scoreboard", font_md, (200, 100, 100), SCREEN_WIDTH//2, SCREEN_HEIGHT//2 + 60)
            
            # Clear Auto Solving flags for safety on next level (though generate level handles it)
            if p1_game.is_solving: p1_game.is_solving = False
            if p2_game.is_solving: p2_game.is_solving = False


        elif state == STATE_GAME_OVER:
            # Scoreboard
            window.fill(COLOR_BG)
            elapsed = int(time.time() - start_time)
            
            draw_centered_text(window, "GAME OVER - SCOREBOARD", font_lg, COLOR_SELECTED, SCREEN_WIDTH//2, 100)
            
            # Final Stats
            winner_id = 1 if p1_game.wins > p2_game.wins else (2 if p2_game.wins > p1_game.wins else 0)
            
            if winner_id == 0:
                draw_centered_text(window, "IT'S A DRAW!", font_md, COLOR_TEXT, SCREEN_WIDTH//2, 200)
            else:
                color = COLOR_P1 if winner_id == 1 else COLOR_P2
                draw_centered_text(window, f"GRAND WINNER: PLAYER {winner_id}", font_lg, color, SCREEN_WIDTH//2, 200)
                
            draw_centered_text(window, f"Player 1 Wins: {p1_game.wins}", font_md, COLOR_P1, SCREEN_WIDTH//2 - 200, 300)
            draw_centered_text(window, f"Player 2 Wins: {p2_game.wins}", font_md, COLOR_P2, SCREEN_WIDTH//2 + 200, 300)
            
            draw_centered_text(window, f"Total Time Played: {elapsed//60:02}:{elapsed%60:02}", font_md, COLOR_TEXT, SCREEN_WIDTH//2, 400)
            
            draw_centered_text(window, "Press ESC to Quit", font_sm, (150, 150, 150), SCREEN_WIDTH//2, SCREEN_HEIGHT - 50)

        pygame.display.update()

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
