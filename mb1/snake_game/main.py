"""Pygame desktop entry point for the 30x30 Snake Game."""

from __future__ import annotations

import math
from pathlib import Path
import sys
import pygame

from .game import (
    DEFAULT_DIFFICULTY,
    DIFFICULTIES,
    DIFFICULTY_ORDER,
    GOLDEN_FOOD_LIFETIME,
    GRID_HEIGHT,
    GRID_WIDTH,
    Difficulty,
    Direction,
    GameState,
    SnakeGame,
)
from .storage import DEFAULT_HIGH_SCORE_PATH, load_high_score, save_high_score

# Layout dimensions (fits comfortably on 1366x768 and larger screens)
CELL_SIZE = 20
BOARD_WIDTH = GRID_WIDTH * CELL_SIZE
BOARD_HEIGHT = GRID_HEIGHT * CELL_SIZE
PADDING = 20
HUD_HEIGHT = 72
FOOTER_HEIGHT = 28

WINDOW_WIDTH = BOARD_WIDTH + PADDING * 2
WINDOW_HEIGHT = HUD_HEIGHT + BOARD_HEIGHT + FOOTER_HEIGHT + PADDING
BOARD_ORIGIN_X = PADDING
BOARD_ORIGIN_Y = HUD_HEIGHT

# Palette (modern slate & emerald theme)
BG_COLOR = (15, 23, 42)
HUD_BG = (22, 32, 52)
BOARD_BG_A = (19, 28, 46)
BOARD_BG_B = (24, 35, 56)
BOARD_BORDER = (51, 65, 85)

TEXT_PRIMARY = (241, 245, 249)
TEXT_MUTED = (148, 163, 184)
TEXT_DIM = (100, 116, 139)

SNAKE_HEAD = (52, 211, 153)
SNAKE_BODY_START = (16, 185, 129)
SNAKE_BODY_END = (5, 122, 85)
EYE_WHITE = (248, 250, 252)
EYE_PUPIL = (15, 23, 42)

FOOD_COLOR = (244, 63, 94)
FOOD_HIGHLIGHT = (254, 205, 211)
FOOD_STEM = (74, 222, 128)

GOLD_COLOR = (251, 191, 36)
GOLD_BRIGHT = (254, 240, 138)
GOLD_GLOW = (245, 158, 11)

OBSTACLE_BASE = (71, 85, 105)
OBSTACLE_TOP = (100, 116, 139)
OBSTACLE_SHADOW = (30, 41, 59)

ACCENT_EASY = (74, 222, 128)
ACCENT_MEDIUM = (251, 191, 36)
ACCENT_HARD = (248, 113, 113)

DIFFICULTY_COLORS: dict[Difficulty, tuple[int, int, int]] = {
    Difficulty.EASY: ACCENT_EASY,
    Difficulty.MEDIUM: ACCENT_MEDIUM,
    Difficulty.HARD: ACCENT_HARD,
}

DEATH_LABELS: dict[str, str] = {
    "wall": "Hit the wall",
    "self": "Ran into yourself",
    "obstacle": "Hit an obstacle",
}

KEY_TO_DIRECTION: dict[int, Direction] = {
    pygame.K_UP: Direction.UP,
    pygame.K_DOWN: Direction.DOWN,
    pygame.K_LEFT: Direction.LEFT,
    pygame.K_RIGHT: Direction.RIGHT,
}

KEY_TO_DIFFICULTY: dict[int, Difficulty] = {
    pygame.K_1: Difficulty.EASY,
    pygame.K_2: Difficulty.MEDIUM,
    pygame.K_3: Difficulty.HARD,
}


def _load_font(size: int, *, bold: bool = False) -> pygame.font.Font:
    return pygame.font.SysFont("segoeui,dejavusans,arial", size, bold=bold)


def _lerp_color(
    start: tuple[int, int, int],
    end: tuple[int, int, int],
    t: float,
) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(start[0] + (end[0] - start[0]) * t),
        int(start[1] + (end[1] - start[1]) * t),
        int(start[2] + (end[2] - start[2]) * t),
    )


def _cell_rect(pos: tuple[int, int], inset: int = 0) -> pygame.Rect:
    x, y = pos
    return pygame.Rect(
        BOARD_ORIGIN_X + x * CELL_SIZE + inset,
        BOARD_ORIGIN_Y + y * CELL_SIZE + inset,
        CELL_SIZE - inset * 2,
        CELL_SIZE - inset * 2,
    )


def _draw_centered_text(
    surface: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    color: tuple[int, int, int],
    center: tuple[int, int],
) -> pygame.Rect:
    rendered = font.render(text, True, color)
    rect = rendered.get_rect(center=center)
    surface.blit(rendered, rect)
    return rect


def _draw_board(surface: pygame.Surface) -> None:
    border_rect = pygame.Rect(
        BOARD_ORIGIN_X - 2,
        BOARD_ORIGIN_Y - 2,
        BOARD_WIDTH + 4,
        BOARD_HEIGHT + 4,
    )
    pygame.draw.rect(surface, BOARD_BORDER, border_rect, border_radius=6)

    for y in range(GRID_HEIGHT):
        for x in range(GRID_WIDTH):
            color = BOARD_BG_A if (x + y) % 2 == 0 else BOARD_BG_B
            pygame.draw.rect(
                surface,
                color,
                (
                    BOARD_ORIGIN_X + x * CELL_SIZE,
                    BOARD_ORIGIN_Y + y * CELL_SIZE,
                    CELL_SIZE,
                    CELL_SIZE,
                ),
            )


def _draw_obstacles(surface: pygame.Surface, game: SnakeGame) -> None:
    for pos in game.obstacles:
        outer = _cell_rect(pos, inset=1)
        pygame.draw.rect(surface, OBSTACLE_SHADOW, outer, border_radius=4)
        inner = _cell_rect(pos, inset=2)
        pygame.draw.rect(surface, OBSTACLE_BASE, inner, border_radius=3)
        highlight = pygame.Rect(inner.x + 2, inner.y + 2, inner.width - 4, 4)
        pygame.draw.rect(surface, OBSTACLE_TOP, highlight, border_radius=2)


def _draw_food(surface: pygame.Surface, game: SnakeGame, elapsed: float) -> None:
    if game.food is not None:
        rect = _cell_rect(game.food, inset=2)
        cx, cy = rect.center
        radius = rect.width // 2
        pygame.draw.circle(surface, FOOD_COLOR, (cx, cy + 1), radius)
        pygame.draw.circle(surface, FOOD_HIGHLIGHT, (cx - 3, cy - 2), max(2, radius // 3))
        pygame.draw.line(surface, FOOD_STEM, (cx, cy - radius + 2), (cx + 2, cy - radius - 2), 2)

    if game.golden_food is not None:
        rect = _cell_rect(game.golden_food, inset=1)
        cx, cy = rect.center
        pulse = 0.5 + 0.5 * math.sin(elapsed * 8.0)

        # Pulsing halo
        glow_surface = pygame.Surface((CELL_SIZE * 2, CELL_SIZE * 2), pygame.SRCALPHA)
        glow_alpha = int(55 + 50 * pulse)
        glow_radius = int(CELL_SIZE * (0.55 + 0.12 * pulse))
        pygame.draw.circle(
            glow_surface,
            (*GOLD_GLOW, glow_alpha),
            (CELL_SIZE, CELL_SIZE),
            glow_radius,
        )
        surface.blit(glow_surface, (cx - CELL_SIZE, cy - CELL_SIZE))

        # Golden diamond/gem shape
        half = CELL_SIZE // 2 - 2 + int(pulse * 1.2)
        points = [(cx, cy - half), (cx + half, cy), (cx, cy + half), (cx - half, cy)]
        pygame.draw.polygon(surface, GOLD_COLOR, points)
        inner_half = max(3, half - 4)
        inner_points = [
            (cx, cy - inner_half),
            (cx + inner_half, cy),
            (cx, cy + inner_half),
            (cx - inner_half, cy),
        ]
        pygame.draw.polygon(surface, GOLD_BRIGHT, inner_points)

        # Compact countdown bar directly above the golden food cell
        bar_w = CELL_SIZE + 6
        bar_h = 4
        bar_x = max(BOARD_ORIGIN_X, min(BOARD_ORIGIN_X + BOARD_WIDTH - bar_w, cx - bar_w // 2))
        bar_y = max(BOARD_ORIGIN_Y + 2, rect.top - 6)
        ratio = game.golden_food_ratio
        pygame.draw.rect(surface, OBSTACLE_SHADOW, (bar_x, bar_y, bar_w, bar_h), border_radius=2)
        fill_w = max(1, int(bar_w * ratio))
        bar_color = GOLD_COLOR if ratio > 0.3 else FOOD_COLOR
        pygame.draw.rect(surface, bar_color, (bar_x, bar_y, fill_w, bar_h), border_radius=2)


def _draw_snake(surface: pygame.Surface, game: SnakeGame) -> None:
    length = len(game.snake)
    for idx in range(length - 1, -1, -1):
        pos = game.snake[idx]
        if idx == 0:
            rect = _cell_rect(pos, inset=1)
            pygame.draw.rect(surface, SNAKE_HEAD, rect, border_radius=6)
            _draw_snake_eyes(surface, rect, game.direction)
        else:
            t = idx / max(1, length - 1)
            color = _lerp_color(SNAKE_BODY_START, SNAKE_BODY_END, t)
            rect = _cell_rect(pos, inset=2)
            pygame.draw.rect(surface, color, rect, border_radius=5)


def _draw_snake_eyes(
    surface: pygame.Surface,
    head_rect: pygame.Rect,
    direction: Direction,
) -> None:
    cx, cy = head_rect.center
    eye_offset = 4
    forward = 4
    if direction == Direction.RIGHT:
        eyes = [(cx + forward, cy - eye_offset), (cx + forward, cy + eye_offset)]
        pupil_shift = (1, 0)
    elif direction == Direction.LEFT:
        eyes = [(cx - forward, cy - eye_offset), (cx - forward, cy + eye_offset)]
        pupil_shift = (-1, 0)
    elif direction == Direction.UP:
        eyes = [(cx - eye_offset, cy - forward), (cx + eye_offset, cy - forward)]
        pupil_shift = (0, -1)
    else:
        eyes = [(cx - eye_offset, cy + forward), (cx + eye_offset, cy + forward)]
        pupil_shift = (0, 1)

    for ex, ey in eyes:
        pygame.draw.circle(surface, EYE_WHITE, (ex, ey), 3)
        pygame.draw.circle(
            surface,
            EYE_PUPIL,
            (ex + pupil_shift[0], ey + pupil_shift[1]),
            1,
        )


def _draw_hud(
    surface: pygame.Surface,
    game: SnakeGame,
    fonts: dict[str, pygame.font.Font],
) -> None:
    hud_rect = pygame.Rect(PADDING, 10, BOARD_WIDTH, HUD_HEIGHT - 20)
    pygame.draw.rect(surface, HUD_BG, hud_rect, border_radius=10)
    pygame.draw.rect(surface, BOARD_BORDER, hud_rect, width=1, border_radius=10)

    # Score
    label = fonts["small"].render("SCORE", True, TEXT_MUTED)
    val = fonts["hud_value"].render(str(game.score), True, TEXT_PRIMARY)
    surface.blit(label, (hud_rect.x + 16, hud_rect.y + 7))
    surface.blit(val, (hud_rect.x + 16, hud_rect.y + 22))

    # High score
    hi_label = fonts["small"].render("HIGH SCORE", True, TEXT_MUTED)
    hi_color = GOLD_COLOR if game.new_high_score and game.score > 0 else TEXT_PRIMARY
    hi_val = fonts["hud_value"].render(str(game.high_score), True, hi_color)
    surface.blit(hi_label, (hud_rect.x + 118, hud_rect.y + 7))
    surface.blit(hi_val, (hud_rect.x + 118, hud_rect.y + 22))

    # Speed
    sp_label = fonts["small"].render("SPEED", True, TEXT_MUTED)
    sp_val = fonts["hud_value"].render(f"{game.speed}/s", True, TEXT_PRIMARY)
    surface.blit(sp_label, (hud_rect.x + 244, hud_rect.y + 7))
    surface.blit(sp_val, (hud_rect.x + 244, hud_rect.y + 22))

    # Golden food timer bar (only when active)
    if game.golden_food is not None:
        bar_x = hud_rect.x + 332
        bar_w = 136
        bar_y = hud_rect.y + 29
        bar_h = 10
        g_label = fonts["small"].render(
            f"BONUS {game.golden_food_time_left:0.1f}s",
            True,
            GOLD_COLOR,
        )
        surface.blit(g_label, (bar_x, hud_rect.y + 8))
        pygame.draw.rect(surface, OBSTACLE_SHADOW, (bar_x, bar_y, bar_w, bar_h), border_radius=5)
        ratio = game.golden_food_ratio
        fill_w = max(0, int(bar_w * ratio))
        if fill_w > 0:
            fill_color = GOLD_COLOR if ratio > 0.3 else FOOD_COLOR
            pygame.draw.rect(surface, fill_color, (bar_x, bar_y, fill_w, bar_h), border_radius=5)

    # Difficulty badge
    cfg = game.difficulty_config
    badge_color = DIFFICULTY_COLORS[cfg.difficulty]
    badge_rect = pygame.Rect(hud_rect.right - 104, hud_rect.y + 11, 88, 30)
    badge_bg = _lerp_color(HUD_BG, badge_color, 0.16)
    pygame.draw.rect(surface, badge_bg, badge_rect, border_radius=15)
    pygame.draw.rect(surface, badge_color, badge_rect, width=1, border_radius=15)
    _draw_centered_text(surface, fonts["small_bold"], cfg.label.upper(), badge_color, badge_rect.center)


def _draw_footer(
    surface: pygame.Surface,
    game: SnakeGame,
    fonts: dict[str, pygame.font.Font],
) -> None:
    if game.state == GameState.PLAYING:
        hint = "Arrows: Turn  •  P: Pause"
    elif game.state == GameState.PAUSED:
        hint = "P: Resume  •  R: Restart  •  M / Esc: Menu"
    elif game.state == GameState.START:
        hint = "1/2/3 or Left/Right: Difficulty  •  Enter/Space: Start"
    else:
        hint = "1/2/3 or Left/Right: Difficulty  •  R: Restart  •  M / Esc: Menu"
    _draw_centered_text(
        surface,
        fonts["small"],
        hint,
        TEXT_DIM,
        (WINDOW_WIDTH // 2, BOARD_ORIGIN_Y + BOARD_HEIGHT + FOOTER_HEIGHT // 2 + 2),
    )


def _draw_overlay_backdrop(surface: pygame.Surface, alpha: int = 185) -> None:
    overlay = pygame.Surface((BOARD_WIDTH, BOARD_HEIGHT), pygame.SRCALPHA)
    overlay.fill((15, 23, 42, alpha))
    surface.blit(overlay, (BOARD_ORIGIN_X, BOARD_ORIGIN_Y))


def _draw_difficulty_selector(
    surface: pygame.Surface,
    game: SnakeGame,
    fonts: dict[str, pygame.font.Font],
    center_y: int,
) -> None:
    pill_w = 136
    pill_h = 56
    gap = 14
    total_w = pill_w * len(DIFFICULTY_ORDER) + gap * (len(DIFFICULTY_ORDER) - 1)
    start_x = BOARD_ORIGIN_X + (BOARD_WIDTH - total_w) // 2

    for idx, diff in enumerate(DIFFICULTY_ORDER):
        cfg = DIFFICULTIES[diff]
        selected = diff == game.difficulty
        accent = DIFFICULTY_COLORS[diff]
        rect = pygame.Rect(start_x + idx * (pill_w + gap), center_y - pill_h // 2, pill_w, pill_h)
        bg = (30, 41, 59) if selected else (20, 29, 46)
        border = accent if selected else BOARD_BORDER
        pygame.draw.rect(surface, bg, rect, border_radius=10)
        pygame.draw.rect(surface, border, rect, width=2 if selected else 1, border_radius=10)
        _draw_centered_text(
            surface,
            fonts["body_bold"],
            f"{idx + 1}. {cfg.label}",
            accent if selected else TEXT_MUTED,
            (rect.centerx, rect.y + 20),
        )
        _draw_centered_text(
            surface,
            fonts["tiny"],
            f"{cfg.base_speed}-{cfg.max_speed}/s • {cfg.obstacle_count} obs",
            TEXT_PRIMARY if selected else TEXT_DIM,
            (rect.centerx, rect.y + 40),
        )


def _draw_start_overlay(
    surface: pygame.Surface,
    game: SnakeGame,
    fonts: dict[str, pygame.font.Font],
    elapsed: float,
) -> None:
    _draw_overlay_backdrop(surface, alpha=190)
    cx = BOARD_ORIGIN_X + BOARD_WIDTH // 2
    cy = BOARD_ORIGIN_Y + BOARD_HEIGHT // 2

    _draw_centered_text(surface, fonts["title"], "SNAKE", SNAKE_HEAD, (cx, cy - 165))
    _draw_centered_text(
        surface,
        fonts["body"],
        f"High Score: {game.high_score}",
        GOLD_COLOR if game.high_score > 0 else TEXT_MUTED,
        (cx, cy - 118),
    )

    _draw_centered_text(surface, fonts["small_bold"], "SELECT DIFFICULTY", TEXT_MUTED, (cx, cy - 68))
    _draw_difficulty_selector(surface, game, fonts, cy - 22)

    pulse_color = _lerp_color(SNAKE_BODY_START, TEXT_PRIMARY, 0.5 + 0.5 * math.sin(elapsed * 4.0))
    _draw_centered_text(
        surface,
        fonts["heading"],
        "Press ENTER or SPACE to Start",
        pulse_color,
        (cx, cy + 56),
    )

    controls = [
        "Arrow Keys — Steer (cannot reverse)",
        "Regular Food — +10 pts   •   Golden Food — +30 pts (6s timer)",
        "Speed — +1/sec every 50 pts   •   P — Pause   •   R — Restart",
    ]
    for i, line in enumerate(controls):
        _draw_centered_text(surface, fonts["small"], line, TEXT_MUTED, (cx, cy + 114 + i * 24))


def _draw_paused_overlay(
    surface: pygame.Surface,
    game: SnakeGame,
    fonts: dict[str, pygame.font.Font],
) -> None:
    _draw_overlay_backdrop(surface, alpha=170)
    cx = BOARD_ORIGIN_X + BOARD_WIDTH // 2
    cy = BOARD_ORIGIN_Y + BOARD_HEIGHT // 2

    _draw_centered_text(surface, fonts["title"], "PAUSED", TEXT_PRIMARY, (cx, cy - 42))
    _draw_centered_text(
        surface,
        fonts["body"],
        f"Score: {game.score}   •   {game.difficulty_config.label}",
        TEXT_MUTED,
        (cx, cy + 14),
    )
    _draw_centered_text(
        surface,
        fonts["body_bold"],
        "P: Resume   •   R: Restart   •   M / Esc: Menu",
        SNAKE_HEAD,
        (cx, cy + 60),
    )


def _draw_end_overlay(
    surface: pygame.Surface,
    game: SnakeGame,
    fonts: dict[str, pygame.font.Font],
) -> None:
    _draw_overlay_backdrop(surface, alpha=205)
    cx = BOARD_ORIGIN_X + BOARD_WIDTH // 2
    cy = BOARD_ORIGIN_Y + BOARD_HEIGHT // 2

    if game.state == GameState.WIN:
        title = "YOU WIN!"
        title_color = GOLD_COLOR
        subtitle = "Every free cell filled!"
    else:
        title = "GAME OVER"
        title_color = FOOD_COLOR
        subtitle = DEATH_LABELS.get(game.game_over_reason or "", "Run ended")

    _draw_centered_text(surface, fonts["title"], title, title_color, (cx, cy - 135))
    _draw_centered_text(surface, fonts["heading"], subtitle, TEXT_MUTED, (cx, cy - 84))

    _draw_centered_text(
        surface,
        fonts["body_bold"],
        f"Final Score: {game.score}    |    High Score: {game.high_score}",
        TEXT_PRIMARY,
        (cx, cy - 38),
    )
    if game.new_high_score and game.score > 0:
        _draw_centered_text(surface, fonts["small_bold"], "NEW HIGH SCORE!", GOLD_COLOR, (cx, cy - 8))

    _draw_centered_text(
        surface,
        fonts["small"],
        "Difficulty for next run (1/2/3 or Left/Right):",
        TEXT_MUTED,
        (cx, cy + 28),
    )
    _draw_difficulty_selector(surface, game, fonts, cy + 72)

    _draw_centered_text(
        surface,
        fonts["heading"],
        "R: Play Again    •    M / Esc: Menu",
        SNAKE_HEAD,
        (cx, cy + 136),
    )


def _handle_keydown(game: SnakeGame, key: int) -> None:
    if game.state == GameState.START:
        if key in (pygame.K_RETURN, pygame.K_SPACE):
            game.start()
        elif key in KEY_TO_DIFFICULTY:
            game.select_difficulty(KEY_TO_DIFFICULTY[key])
        elif key == pygame.K_LEFT:
            game.cycle_difficulty(-1)
        elif key == pygame.K_RIGHT:
            game.cycle_difficulty(1)
        return

    if game.state == GameState.PLAYING:
        if key in KEY_TO_DIRECTION:
            game.queue_direction(KEY_TO_DIRECTION[key])
        elif key == pygame.K_p:
            game.toggle_pause()
        return

    if game.state == GameState.PAUSED:
        if key == pygame.K_p:
            game.toggle_pause()
        elif key == pygame.K_r:
            game.restart()
        elif key in (pygame.K_m, pygame.K_ESCAPE):
            game.return_to_menu()
        return

    if game.state in (GameState.GAME_OVER, GameState.WIN):
        if key == pygame.K_r:
            game.restart()
        elif key in (pygame.K_m, pygame.K_ESCAPE):
            game.return_to_menu()
        elif key in KEY_TO_DIFFICULTY:
            game.select_difficulty(KEY_TO_DIFFICULTY[key])
        elif key == pygame.K_LEFT:
            game.cycle_difficulty(-1)
        elif key == pygame.K_RIGHT:
            game.cycle_difficulty(1)


def run(high_score_path: Path | str = DEFAULT_HIGH_SCORE_PATH) -> int:
    """Launch the Snake Game window and run the main event loop."""
    pygame.init()
    try:
        screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Snake Game — 30×30")
        clock = pygame.time.Clock()

        fonts = {
            "title": _load_font(54, bold=True),
            "heading": _load_font(22, bold=True),
            "hud_value": _load_font(22, bold=True),
            "body": _load_font(18),
            "body_bold": _load_font(17, bold=True),
            "small": _load_font(13),
            "small_bold": _load_font(12, bold=True),
            "tiny": _load_font(11),
        }

        initial_high = load_high_score(high_score_path)

        def persist(best: int) -> None:
            save_high_score(best, high_score_path)

        game = SnakeGame(
            difficulty=DEFAULT_DIFFICULTY,
            high_score=initial_high,
            on_high_score=persist,
            initial_state=GameState.START,
        )

        running = True
        accumulator = 0.0
        elapsed = 0.0

        while running:
            dt = min(0.1, clock.tick(60) / 1000.0)
            elapsed += dt

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                    break
                if event.type == pygame.KEYDOWN:
                    prev_state = game.state
                    _handle_keydown(game, event.key)
                    if game.state != prev_state and game.state == GameState.PLAYING:
                        accumulator = 0.0

            if not running:
                break

            if game.state == GameState.PLAYING:
                tick_interval = 1.0 / game.speed
                accumulator += dt
                consumed_timer = False
                while accumulator >= tick_interval and game.state == GameState.PLAYING:
                    accumulator -= tick_interval
                    # Pass dt on the first step so eating golden food wins over exact-frame expiry (E9).
                    game.step(dt if not consumed_timer else 0.0)
                    consumed_timer = True
                    tick_interval = 1.0 / game.speed
                if not consumed_timer:
                    game.advance_golden_timer(dt)
            else:
                accumulator = 0.0

            # Render frame
            screen.fill(BG_COLOR)
            _draw_hud(screen, game, fonts)
            _draw_board(screen)
            _draw_obstacles(screen, game)
            _draw_food(screen, game, elapsed)
            _draw_snake(screen, game)
            _draw_footer(screen, game, fonts)

            if game.state == GameState.START:
                _draw_start_overlay(screen, game, fonts, elapsed)
            elif game.state == GameState.PAUSED:
                _draw_paused_overlay(screen, game, fonts)
            elif game.state in (GameState.GAME_OVER, GameState.WIN):
                _draw_end_overlay(screen, game, fonts)

            pygame.display.flip()

        if game.score >= game.high_score and game.high_score > 0:
            save_high_score(game.high_score, high_score_path)
    finally:
        pygame.quit()
    return 0


def main() -> None:
    sys.exit(run())


if __name__ == "__main__":
    main()
