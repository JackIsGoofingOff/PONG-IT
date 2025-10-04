import arcade
from arcade import Sprite
from arcade.experimental.crt_filter import CRTFilter

import random
import math
from pyglet.math import Vec2
from typing import List

# Load resources
blip1 = arcade.load_sound("assets/sounds/8bit_blip1.mp3") # ball hits paddle
blip2 = arcade.load_sound("assets/sounds/8bit_blip2.mp3") # ball hits edge
select = arcade.load_sound("assets/sounds/8bit_select.wav") # select 1p or 2p?
button = arcade.load_sound("assets/sounds/8bit_button.wav") # click on buttons
startup = arcade.load_sound("assets/sounds/8bit_startup.wav") # game starts
gameover = arcade.load_sound("assets/sounds/8bit_gameover.mp3") # game ends

# Global variables
SCREEN_TITLE = "PONG IT"
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 400
GAME_WIDTH = 1000
GAME_HEIGHT = 500

PADDLE_WIDTH = 10
PADDLE_HEIGHT = 80
PADDLE_MOVE_SPEED = 5
PADDLE_SHRINK_RATE = 0.01  # Pixels per frame

BALL_RADIUS = 8
BALL_SPEED_X = 4
BALL_SPEED_Y = 4

TRAIL_LENGTH = 10 # ball trail length
GLITCH_DURATION = 0.2  # seconds
GAME_DURATION = 60  # game time in seconds

class Ball:
    def __init__(self):
        self.reset()
        # self.trail: List[dict] = []
        
    def reset(self):
        self.x = SCREEN_WIDTH // 2
        self.y = SCREEN_HEIGHT // 2
        self.dx = BALL_SPEED_X * random.choice([-1, 1])
        self.dy = BALL_SPEED_Y * random.choice([-1, 1])
        self.trail: List[dict] = []
        
    def update(self):
        # Add current position to trail
        self.trail.append({
            'x': self.x,
            'y': self.y,
            'alpha': 1.0
        })
        
        # Limit trail length and fade older positions
        if len(self.trail) > TRAIL_LENGTH:
            self.trail.pop(0)
        
        for point in self.trail:
            point['alpha'] *= 0.75  # Fade effect
            
        # Move ball
        self.x += self.dx
        self.y += self.dy
        
        # Top and bottom wall collision
        if self.y <= BALL_RADIUS or self.y >= SCREEN_HEIGHT - BALL_RADIUS:
            self.dy *= -1
            return True  # Indicate wall hit for camera shake
        return False

class Paddle:
    def __init__(self, x, is_player1=True):
        self.x = x
        self.y = SCREEN_HEIGHT // 2
        self.width = PADDLE_WIDTH
        self.height = PADDLE_HEIGHT
        self.is_player1 = is_player1
        self.score = 0
        
    def move_up(self):
        if self.y + self.height//2 < SCREEN_HEIGHT - 5:
            self.y += PADDLE_MOVE_SPEED
            
    def move_down(self):
        if self.y - self.height//2 > 5:
            self.y -= PADDLE_MOVE_SPEED
            
    def shrink(self):
        if self.height > 20:  # Minimum height
            self.height -= PADDLE_SHRINK_RATE
            
    def contains_point(self, x, y):
        return (self.x - self.width//2 <= x <= self.x + self.width//2 and
                self.y - self.height//2 <= y <= self.y + self.height//2)

class PongGame(arcade.Window):
    def __init__(self):
        super().__init__(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE, resizable=False)
        # Set the background color
        arcade.set_background_color(arcade.color.BLACK)
        
        # Create the CRT filter
        self.crt_filter = CRTFilter(
            GAME_WIDTH, GAME_HEIGHT,
            resolution_down_scale=3.0,
            display_warp=Vec2(1.0 / 18.0, 1.0 / 24.0),
            hard_scan=-10.0,
            hard_pix=-2.0,
            mask_dark=0.6,
            mask_light=1.4
        )

        self.filter_on = True
        
        self.ball = Ball()
        self.player1 = Paddle(30)
        self.player2 = Paddle(SCREEN_WIDTH - 30, False)
        
        self.game_started = False
        self.game_reset = False
        self.time_remaining = GAME_DURATION
        self.camera_shake = 0
        self.glitch_effect = 0
        self.shake_offset_x = 0
        self.shake_offset_y = 0
        
        # Control flags for continuous movement
        self.p1_up = False
        self.p1_down = False
        self.p2_up = False
        self.p2_down = False

        # UI Text
        self.p1_score_text = arcade.Text(
            text=str(self.player1.score),
            x=SCREEN_WIDTH//4,
            y=SCREEN_HEIGHT - 50,
            color=arcade.color.WHITE,
            font_size=24,
            align="center",
            anchor_x="center"
        )
        self.p2_score_text = arcade.Text(
            text=str(self.player2.score), 
            x=3*SCREEN_WIDTH//4, 
            y=SCREEN_HEIGHT - 50,
            color=arcade.color.WHITE, 
            font_size=24, 
            align="center", 
            anchor_x="center"
        )
        self.timer_text = arcade.Text(
            text="00:00", 
            x=SCREEN_WIDTH//2, 
            y=SCREEN_HEIGHT - 30,
            color=arcade.color.WHITE, 
            font_size=20, 
            align="center", 
            anchor_x="center"
        )
        
    def on_draw(self):
        if self.filter_on:
            # With CRT filter
            self.crt_filter.use()
            self.crt_filter.clear()
            
            self._draw_game()

            self.use()
            self.clear()
            
            # Get the current viewport
            old_viewport = self.ctx.viewport
            
            buffer_aspect_ratio = GAME_WIDTH / GAME_HEIGHT
            window_aspect_ratio = self.width / self.height

            if window_aspect_ratio > buffer_aspect_ratio:
                scale = self.height / GAME_HEIGHT
            else:
                scale = self.width / GAME_WIDTH

            display_width = GAME_WIDTH * scale
            display_height = GAME_HEIGHT * scale
            center_x = (self.width - display_width) / 2
            center_y = (self.height - display_height) / 2

            # Temporarily set the viewport to the correct scale
            self.ctx.viewport = (
                int(center_x), 
                int(center_y), 
                int(display_width), 
                int(display_height)
            )

            self.crt_filter.draw()
            
            # Restore the viewport to its original scale
            self.ctx.viewport = old_viewport
        else:
            # Without CRT filter (F to toggle)
            self.use()
            self.clear()
            self._draw_game()
            
    def _draw_game(self):
        # Apply camera shake by translating the entire scene
        if self.camera_shake > 0:
            self.shake_offset_x = random.randint(-self.camera_shake, self.camera_shake)
            self.shake_offset_y = random.randint(-self.camera_shake, self.camera_shake)
            self.camera_shake -= 1
        else:
            self.shake_offset_x = 0
            self.shake_offset_y = 0
            
        # Apply RGB glitch effect by drawing the scene multiple times with offsets
        if self.glitch_effect > 0:
            # Draw red channel 
            self._draw_game_elements(255, 0, 0, 150, random.randint(-4, 4))
            # Draw green channel 
            self._draw_game_elements(0, 255, 0, 150, random.randint(-4, 4))
            # Draw blue channel 
            self._draw_game_elements(0, 0, 255, 150, random.randint(-2, 2))
            self.glitch_effect -= 1
        else:
            self._draw_game_elements(255, 255, 255, 255)
        
        # Draw UI elements (not affected by glitch or shake)
        self._draw_ui()
            
    def _draw_game_elements(self, r, g, b, alpha, offset=0):
        """Draw game elements with specified color and alpha"""
        color = (r, g, b, alpha)
        
        # Draw center dashed line with shake offset
        for y in range(0, SCREEN_HEIGHT, 20):
            arcade.draw_line(
                SCREEN_WIDTH//2 + self.shake_offset_x + offset, 
                y + self.shake_offset_y, 
                SCREEN_WIDTH//2 + self.shake_offset_x + offset, 
                y + 10 + self.shake_offset_y, 
                color, 2
            )
        
        # Draw ball trail with shake offset
        for point in self.ball.trail:
            trail_alpha = int(point['alpha'] * alpha)
            trail_color = (r, g, b, trail_alpha)
            arcade.draw_circle_filled(
                point['x'] + self.shake_offset_x, 
                point['y'] + self.shake_offset_y, 
                BALL_RADIUS * point['alpha'],
                trail_color
            )
        
        # Draw ball with shake offset
        arcade.draw_circle_filled(
            self.ball.x + self.shake_offset_x, 
            self.ball.y + self.shake_offset_y, 
            BALL_RADIUS, arcade.color.WHITE
        )
        
        # Draw paddles with shake offset
        arcade.draw_lrbt_rectangle_filled(
            self.player1.x - self.player1.width//2 + self.shake_offset_x + offset,
            self.player1.x + self.player1.width//2 + self.shake_offset_x + offset,
            self.player1.y - self.player1.height//2 + self.shake_offset_y,
            self.player1.y + self.player1.height//2 + self.shake_offset_y,
            arcade.color.CYAN
        )
        
        arcade.draw_lrbt_rectangle_filled(
            self.player2.x - self.player2.width//2 + self.shake_offset_x + offset,
            self.player2.x + self.player2.width//2 + self.shake_offset_x + offset,
            self.player2.y - self.player2.height//2 + self.shake_offset_y,
            self.player2.y + self.player2.height//2 + self.shake_offset_y,
            arcade.color.RED
        )
    
    def _draw_ui(self):
        """Draw UI elements that shouldn't be affected by glitch or shake"""
        # Draw scores
        self.p1_score_text.text = str(self.player1.score)
        self.p1_score_text.draw()
        self.p2_score_text.text = str(self.player2.score)
        self.p2_score_text.draw()
        
        # Draw countdown timer
        minutes = int(self.time_remaining) // 60
        seconds = int(self.time_remaining) % 60
        self.timer_text.text = f"{minutes:02d}:{seconds:02d}"
        self.timer_text.draw()
        
        # Game start message
        if not self.game_started:
            arcade.draw_text(
                "Press SPACE to start", 
                SCREEN_WIDTH//2, 
                SCREEN_HEIGHT//6,
                arcade.color.WHITE, 
                20, align="center", anchor_x="center"
            )
            
        # The company title
        arcade.draw_text(
            "Copyright© Lamstudio", 
            SCREEN_WIDTH//2, 
            20, arcade.color.GRAY, 
            12, align="center", anchor_x="center"
        )
            
    def on_update(self, delta_time):
        if not self.game_started:
            return
            
        # Update timer
        self.time_remaining -= delta_time
        # Game ended
        if self.time_remaining <= 0:
            arcade.play_sound(gameover)
            self.game_started = False
            # Determine winner
            if self.player1.score > self.player2.score:
                winner_text = "Player 1 Wins!"
            elif self.player2.score > self.player1.score:
                winner_text = "Player 2 Wins!"
            else:
                winner_text = "It's a Tie!"
            print(f"Game Over! {winner_text}")
            return
            
        # Handle continuous paddle movement
        if self.p1_up:
            self.player1.move_up()
        if self.p1_down:
            self.player1.move_down()
        if self.p2_up:
            self.player2.move_up()
        if self.p2_down:
            self.player2.move_down()
            
        # Shrink paddles
        self.player1.shrink()
        self.player2.shrink()
        
        # Update ball
        wall_hit = self.ball.update()
        if wall_hit:
            arcade.play_sound(blip2)
            self.camera_shake = 5
            
        # Paddle collisions
        if self.ball.dx < 0 and self.player1.contains_point(self.ball.x - BALL_RADIUS, self.ball.y):
            arcade.play_sound(blip1)
            self.ball.dx *= -1.1  # Speed up slightly
            self.ball.x = self.player1.x + self.player1.width//2 + BALL_RADIUS
            # Add some randomness to bounce angle
            self.ball.dy += random.uniform(-1, 1)
            self.glitch_effect = int(GLITCH_DURATION / delta_time)
            
        elif self.ball.dx > 0 and self.player2.contains_point(self.ball.x + BALL_RADIUS, self.ball.y):
            arcade.play_sound(blip1)
            self.ball.dx *= -1.1
            self.ball.x = self.player2.x - self.player2.width//2 - BALL_RADIUS
            self.ball.dy += random.uniform(-1, 1)
            self.glitch_effect = int(GLITCH_DURATION / delta_time)
            
        # Score points
        if self.ball.x < 0:
            self.player2.score += 1
            self.ball.reset()
        elif self.ball.x > SCREEN_WIDTH:
            self.player1.score += 1
            self.ball.reset()
            
    def on_key_press(self, key, modifiers):
        if key == arcade.key.SPACE and not self.game_started:
            arcade.play_sound(startup)
            self.game_started = True
            self.time_remaining = GAME_DURATION
            self.player1.score = 0
            self.player2.score = 0
            # Reset paddle sizes
            self.player1.height = PADDLE_HEIGHT
            self.player1.x = 30
            self.player1.y = SCREEN_HEIGHT//2
            self.player2.height = PADDLE_HEIGHT
            self.player2.x = SCREEN_WIDTH - 30
            self.player2.y = SCREEN_HEIGHT//2
            
        # Toggle Retro CRT filter
        if key == arcade.key.F:
            self.filter_on = not self.filter_on
            
        # Player 1 controls : set flags for continuous movement
        if key == arcade.key.W:
            self.p1_up = True
        elif key == arcade.key.S:
            self.p1_down = True
            
        # Player 2 controls : set flags for continuous movement
        if key == arcade.key.UP:
            self.p2_up = True
        elif key == arcade.key.DOWN:
            self.p2_down = True
            
    def on_key_release(self, key, modifiers):
        # Player 1 controls : clear flags when keys are released
        if key == arcade.key.W:
            self.p1_up = False
        elif key == arcade.key.S:
            self.p1_down = False
            
        # Player 2 controls : clear flags when keys are released
        if key == arcade.key.UP:
            self.p2_up = False
        elif key == arcade.key.DOWN:
            self.p2_down = False

def main():
    game = PongGame()
    arcade.run()

if __name__ == "__main__":
    main()
