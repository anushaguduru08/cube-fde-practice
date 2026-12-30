"""Snake Game package."""

from .game import (
    DEFAULT_DIFFICULTY,
    DIFFICULTIES,
    GOLDEN_FOOD_LIFETIME,
    GOLDEN_FOOD_POINTS,
    GOLDEN_FOOD_SPAWN_CHANCE,
    GRID_HEIGHT,
    GRID_WIDTH,
    REGULAR_FOOD_POINTS,
    Difficulty,
    DifficultyConfig,
    Direction,
    GameState,
    SnakeGame,
)
from .storage import DEFAULT_HIGH_SCORE_PATH, load_high_score, save_high_score

__all__ = [
    "DEFAULT_DIFFICULTY",
    "DEFAULT_HIGH_SCORE_PATH",
    "DIFFICULTIES",
    "GOLDEN_FOOD_LIFETIME",
    "GOLDEN_FOOD_POINTS",
    "GOLDEN_FOOD_SPAWN_CHANCE",
    "GRID_HEIGHT",
    "GRID_WIDTH",
    "REGULAR_FOOD_POINTS",
    "Difficulty",
    "DifficultyConfig",
    "Direction",
    "GameState",
    "SnakeGame",
    "load_high_score",
    "save_high_score",
]
