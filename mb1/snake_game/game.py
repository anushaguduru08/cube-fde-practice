"""Pure game logic for the 30x30 Snake Game (no pygame dependency)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum
import random
from typing import Callable

Position = tuple[int, int]

GRID_WIDTH = 30
GRID_HEIGHT = 30

INITIAL_HEAD: Position = (15, 15)
INITIAL_LENGTH = 3
SAFE_ZONE_AHEAD = 5

REGULAR_FOOD_POINTS = 10
GOLDEN_FOOD_POINTS = 30
GOLDEN_FOOD_SPAWN_CHANCE = 0.25
GOLDEN_FOOD_LIFETIME = 6.0
SPEED_STEP_POINTS = 50
MAX_INPUT_QUEUE = 2


class Direction(Enum):
    """Cardinal movement directions on the grid (origin at top-left)."""

    UP = (0, -1)
    DOWN = (0, 1)
    LEFT = (-1, 0)
    RIGHT = (1, 0)

    @property
    def dx(self) -> int:
        return self.value[0]

    @property
    def dy(self) -> int:
        return self.value[1]

    @property
    def opposite(self) -> Direction:
        return _OPPOSITES[self]


_OPPOSITES: dict[Direction, Direction] = {
    Direction.UP: Direction.DOWN,
    Direction.DOWN: Direction.UP,
    Direction.LEFT: Direction.RIGHT,
    Direction.RIGHT: Direction.LEFT,
}


class GameState(Enum):
    """High-level screens and states of the Snake game."""

    START = "start"
    PLAYING = "playing"
    PAUSED = "paused"
    GAME_OVER = "game_over"
    WIN = "win"


class Difficulty(Enum):
    """Selectable difficulty levels."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


@dataclass(frozen=True)
class DifficultyConfig:
    """Parameters defining a difficulty level."""

    difficulty: Difficulty
    label: str
    base_speed: int
    speed_step: int
    max_speed: int
    obstacle_count: int


DIFFICULTIES: dict[Difficulty, DifficultyConfig] = {
    Difficulty.EASY: DifficultyConfig(
        difficulty=Difficulty.EASY,
        label="Easy",
        base_speed=6,
        speed_step=1,
        max_speed=16,
        obstacle_count=0,
    ),
    Difficulty.MEDIUM: DifficultyConfig(
        difficulty=Difficulty.MEDIUM,
        label="Medium",
        base_speed=8,
        speed_step=1,
        max_speed=20,
        obstacle_count=12,
    ),
    Difficulty.HARD: DifficultyConfig(
        difficulty=Difficulty.HARD,
        label="Hard",
        base_speed=11,
        speed_step=1,
        max_speed=20,
        obstacle_count=25,
    ),
}

DIFFICULTY_ORDER: tuple[Difficulty, ...] = (
    Difficulty.EASY,
    Difficulty.MEDIUM,
    Difficulty.HARD,
)
DEFAULT_DIFFICULTY = Difficulty.MEDIUM


def is_in_bounds(pos: Position) -> bool:
    """Return True when pos lies inside the 30x30 grid."""
    x, y = pos
    return 0 <= x < GRID_WIDTH and 0 <= y < GRID_HEIGHT


def calculate_speed(score: int, config: DifficultyConfig) -> int:
    """Compute steps per second from current score and difficulty config."""
    increments = max(0, score) // SPEED_STEP_POINTS
    return min(config.max_speed, config.base_speed + increments * config.speed_step)


def _initial_snake() -> list[Position]:
    hx, hy = INITIAL_HEAD
    return [(hx - i, hy) for i in range(INITIAL_LENGTH)]


def _safe_zone_cells() -> set[Position]:
    hx, hy = INITIAL_HEAD
    safe = set(_initial_snake())
    for step in range(1, SAFE_ZONE_AHEAD + 1):
        safe.add((hx + step, hy))
    return safe


def _coerce_difficulty(difficulty: Difficulty | str) -> Difficulty:
    if isinstance(difficulty, Difficulty):
        return difficulty
    try:
        return Difficulty(difficulty.lower())
    except (AttributeError, ValueError) as exc:
        raise ValueError(f"Unknown difficulty: {difficulty!r}") from exc


class SnakeGame:
    """Stateful engine implementing all Snake Game rules without I/O or rendering."""

    def __init__(
        self,
        difficulty: Difficulty | str = DEFAULT_DIFFICULTY,
        *,
        high_score: int = 0,
        rng: random.Random | None = None,
        golden_spawn_chance: float = GOLDEN_FOOD_SPAWN_CHANCE,
        on_high_score: Callable[[int], None] | None = None,
        initial_state: GameState = GameState.START,
    ) -> None:
        self._difficulty = _coerce_difficulty(difficulty)
        self._rng = rng if rng is not None else random.Random()
        self.golden_spawn_chance = golden_spawn_chance
        self._on_high_score = on_high_score
        self.high_score = max(0, int(high_score)) if isinstance(high_score, int) and not isinstance(high_score, bool) else 0
        self.new_high_score = False

        self.snake: list[Position] = []
        self.direction: Direction = Direction.RIGHT
        self._input_queue: deque[Direction] = deque()
        self.obstacles: set[Position] = set()
        self.food: Position | None = None
        self.golden_food: Position | None = None
        self.golden_food_time_left: float = 0.0
        self.score: int = 0
        self.game_over_reason: str | None = None
        self.state: GameState = initial_state

        self._reset_board(initial_state)

    @property
    def difficulty(self) -> Difficulty:
        return self._difficulty

    @property
    def difficulty_config(self) -> DifficultyConfig:
        return DIFFICULTIES[self._difficulty]

    @property
    def speed(self) -> int:
        return calculate_speed(self.score, self.difficulty_config)

    @property
    def head(self) -> Position:
        return self.snake[0]

    @property
    def golden_food_ratio(self) -> float:
        """Fraction of golden food lifetime remaining, clamped to [0.0, 1.0]."""
        if self.golden_food is None or GOLDEN_FOOD_LIFETIME <= 0:
            return 0.0
        return max(0.0, min(1.0, self.golden_food_time_left / GOLDEN_FOOD_LIFETIME))

    @property
    def queued_directions(self) -> tuple[Direction, ...]:
        """Read-only view of buffered turn directions."""
        return tuple(self._input_queue)

    def _reset_board(self, next_state: GameState) -> None:
        self.snake = _initial_snake()
        self.direction = Direction.RIGHT
        self._input_queue.clear()
        self.score = 0
        self.new_high_score = False
        self.game_over_reason = None
        self.golden_food = None
        self.golden_food_time_left = 0.0
        self.obstacles = self._generate_obstacles(self.difficulty_config.obstacle_count)
        self.food = self._spawn_food()
        self.state = next_state

    def _generate_obstacles(self, count: int) -> set[Position]:
        if count <= 0:
            return set()
        forbidden = _safe_zone_cells()
        candidates = [
            (x, y)
            for y in range(GRID_HEIGHT)
            for x in range(GRID_WIDTH)
            if (x, y) not in forbidden
        ]
        actual_count = min(count, len(candidates))
        return set(self._rng.sample(candidates, actual_count))

    def free_cells(self, *, include_food: bool = False, include_golden: bool = False) -> list[Position]:
        """Return all grid coordinates not occupied by snake, obstacles, or active food."""
        blocked = set(self.snake) | self.obstacles
        if not include_food and self.food is not None:
            blocked.add(self.food)
        if not include_golden and self.golden_food is not None:
            blocked.add(self.golden_food)
        return [
            (x, y)
            for y in range(GRID_HEIGHT)
            for x in range(GRID_WIDTH)
            if (x, y) not in blocked
        ]

    def _spawn_food(self) -> Position | None:
        cells = self.free_cells(include_food=True, include_golden=False)
        if not cells:
            return None
        return self._rng.choice(cells)

    def _spawn_golden_food(self) -> Position | None:
        cells = self.free_cells(include_food=False, include_golden=True)
        if not cells:
            return None
        return self._rng.choice(cells)

    def _update_high_score(self) -> None:
        if self.score > self.high_score:
            self.high_score = self.score
            self.new_high_score = True
            if self._on_high_score is not None:
                self._on_high_score(self.high_score)

    def select_difficulty(self, difficulty: Difficulty | str) -> bool:
        """Change difficulty on Start, Game Over, or Win screens."""
        if self.state not in (GameState.START, GameState.GAME_OVER, GameState.WIN):
            return False
        new_difficulty = _coerce_difficulty(difficulty)
        self._difficulty = new_difficulty
        if self.state == GameState.START:
            # Regenerate preview board so obstacle layout and speed update immediately.
            self._reset_board(GameState.START)
        return True

    def cycle_difficulty(self, offset: int) -> bool:
        """Cycle difficulty by offset (e.g. -1 or +1) when allowed."""
        if self.state not in (GameState.START, GameState.GAME_OVER, GameState.WIN):
            return False
        idx = DIFFICULTY_ORDER.index(self._difficulty)
        next_difficulty = DIFFICULTY_ORDER[(idx + offset) % len(DIFFICULTY_ORDER)]
        return self.select_difficulty(next_difficulty)

    def start(self) -> bool:
        """Begin gameplay from the Start screen."""
        if self.state != GameState.START:
            return False
        self.state = GameState.PLAYING
        return True

    def toggle_pause(self) -> bool:
        """Toggle strictly between Playing and Paused."""
        if self.state == GameState.PLAYING:
            self.state = GameState.PAUSED
            return True
        if self.state == GameState.PAUSED:
            self.state = GameState.PLAYING
            return True
        return False

    def restart(self) -> bool:
        """Reset and start a new game from Paused, Game Over, or Win."""
        if self.state not in (GameState.PAUSED, GameState.GAME_OVER, GameState.WIN):
            return False
        self._reset_board(GameState.PLAYING)
        return True

    def return_to_menu(self) -> bool:
        """Return to Start screen from Paused, Game Over, or Win."""
        if self.state not in (GameState.PAUSED, GameState.GAME_OVER, GameState.WIN):
            return False
        self._reset_board(GameState.START)
        return True

    def queue_direction(self, requested: Direction) -> bool:
        """Buffer up to 2 valid turn inputs while actively playing."""
        if self.state != GameState.PLAYING:
            return False
        if len(self._input_queue) >= MAX_INPUT_QUEUE:
            return False
        reference = self._input_queue[-1] if self._input_queue else self.direction
        if requested == reference or requested == reference.opposite:
            return False
        self._input_queue.append(requested)
        return True

    def advance_golden_timer(self, dt: float) -> bool:
        """Count down active golden food lifetime during active play. Returns True if expired."""
        if self.state != GameState.PLAYING or self.golden_food is None or dt <= 0:
            return False
        self.golden_food_time_left -= dt
        if self.golden_food_time_left <= 0:
            self.golden_food = None
            self.golden_food_time_left = 0.0
            return True
        return False

    def step(self, dt: float = 0.0) -> None:
        """Advance the simulation by one grid movement tick.

        If ``dt`` is provided, golden food timer is ticked *after* movement and eating
        so landing on golden food on the exact expiry frame counts as eating it.
        """
        if self.state != GameState.PLAYING:
            return

        if self._input_queue:
            next_dir = self._input_queue.popleft()
            if next_dir != self.direction.opposite:
                self.direction = next_dir

        hx, hy = self.head
        new_head: Position = (hx + self.direction.dx, hy + self.direction.dy)

        if not is_in_bounds(new_head):
            self.game_over_reason = "wall"
            self.state = GameState.GAME_OVER
            return

        if new_head in self.obstacles:
            self.game_over_reason = "obstacle"
            self.state = GameState.GAME_OVER
            return

        ate_regular = self.food is not None and new_head == self.food
        ate_golden = self.golden_food is not None and new_head == self.golden_food
        growing = ate_regular or ate_golden

        # Moving into the current tail cell is allowed on non-eating ticks because the tail vacates it.
        body_to_check = self.snake if growing else self.snake[:-1]
        if new_head in body_to_check:
            self.game_over_reason = "self"
            self.state = GameState.GAME_OVER
            return

        self.snake.insert(0, new_head)
        if not growing:
            self.snake.pop()

        if ate_regular:
            self.score += REGULAR_FOOD_POINTS
            self._update_high_score()
            self.food = self._spawn_food()
            if self.food is None:
                self.golden_food = None
                self.golden_food_time_left = 0.0
                self.state = GameState.WIN
                return
            if self.golden_food is None and self._rng.random() < self.golden_spawn_chance:
                spawned = self._spawn_golden_food()
                if spawned is not None:
                    self.golden_food = spawned
                    self.golden_food_time_left = GOLDEN_FOOD_LIFETIME

        if ate_golden:
            self.score += GOLDEN_FOOD_POINTS
            self._update_high_score()
            self.golden_food = None
            self.golden_food_time_left = 0.0
            if self.food is None and not self.free_cells(include_food=True, include_golden=True):
                self.state = GameState.WIN
                return
        elif dt > 0:
            self.advance_golden_timer(dt)
