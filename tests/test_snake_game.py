"""Automated unit tests for Snake Game pure logic and high-score storage."""

from __future__ import annotations

import random
from pathlib import Path
import pytest

from snake.game import (
    DEFAULT_DIFFICULTY,
    DIFFICULTIES,
    GOLDEN_FOOD_LIFETIME,
    GOLDEN_FOOD_POINTS,
    GRID_HEIGHT,
    GRID_WIDTH,
    REGULAR_FOOD_POINTS,
    Difficulty,
    Direction,
    GameState,
    SnakeGame,
    calculate_speed,
    is_in_bounds,
)
from snake.storage import load_high_score, save_high_score


class FixedRandom(random.Random):
    """Deterministic RNG helper returning fixed floats from random() when requested.

    Uses a separate internal Random for choice()/sample() so returning a constant
    from random() never causes sample() to loop trying to pick distinct elements.
    """

    def __init__(self, value: float, seed: int = 42) -> None:
        super().__init__(seed)
        self._fixed_value = value
        self._seq_rng = random.Random(seed)

    def random(self) -> float:
        return self._fixed_value

    def choice(self, seq):
        return self._seq_rng.choice(seq)

    def sample(self, population, k, *, counts=None):
        return self._seq_rng.sample(population, k, counts=counts)


def make_playing_game(
    difficulty: Difficulty = Difficulty.EASY,
    *,
    rng: random.Random | None = None,
    golden_spawn_chance: float = 0.25,
    high_score: int = 0,
    on_high_score=None,
) -> SnakeGame:
    game = SnakeGame(
        difficulty=difficulty,
        rng=rng if rng is not None else random.Random(1),
        golden_spawn_chance=golden_spawn_chance,
        high_score=high_score,
        on_high_score=on_high_score,
    )
    assert game.start() is True
    return game


# --- R1: Grid & bounds ---


def test_r1_grid_dimensions_and_bounds():
    assert GRID_WIDTH == 30
    assert GRID_HEIGHT == 30
    assert is_in_bounds((0, 0)) is True
    assert is_in_bounds((29, 29)) is True
    assert is_in_bounds((-1, 0)) is False
    assert is_in_bounds((30, 0)) is False
    assert is_in_bounds((0, -1)) is False
    assert is_in_bounds((0, 30)) is False


# --- R2 & R3: Initialization ---


def test_r2_r3_initial_snake_and_values():
    game = SnakeGame()
    assert game.difficulty == DEFAULT_DIFFICULTY == Difficulty.MEDIUM
    assert game.state == GameState.START
    assert game.snake == [(15, 15), (14, 15), (13, 15)]
    assert game.head == (15, 15)
    assert game.direction == Direction.RIGHT
    assert game.score == 0
    assert game.golden_food is None
    assert game.game_over_reason is None
    assert game.speed == DIFFICULTIES[Difficulty.MEDIUM].base_speed


# --- R4: Movement ---


@pytest.mark.parametrize(
    "direction,expected_head",
    [
        (Direction.RIGHT, (16, 15)),
        (Direction.UP, (15, 14)),
        (Direction.DOWN, (15, 16)),
        (Direction.LEFT, (14, 15)),
    ],
)
def test_r4_step_moves_one_cell_in_each_direction(direction, expected_head):
    game = make_playing_game(Difficulty.EASY)
    game.obstacles.clear()
    # Place snake clear of self for LEFT test
    if direction == Direction.LEFT:
        game.snake = [(15, 15), (16, 15), (17, 15)]
    game.direction = direction
    game.food = (0, 0)
    game.step()
    assert game.head == expected_head
    assert len(game.snake) == 3


# --- R5: No reversal ---


@pytest.mark.parametrize(
    "heading,opposite",
    [
        (Direction.RIGHT, Direction.LEFT),
        (Direction.LEFT, Direction.RIGHT),
        (Direction.UP, Direction.DOWN),
        (Direction.DOWN, Direction.UP),
    ],
)
def test_r5_opposite_direction_is_ignored(heading, opposite):
    game = make_playing_game(Difficulty.EASY)
    game.direction = heading
    assert game.queue_direction(opposite) is False
    assert game.queued_directions == ()


# --- R6 & E4: Input buffer ---


def test_r6_e4_single_tick_input_buffer_prevents_self_reversal():
    game = make_playing_game(Difficulty.EASY)
    game.food = (0, 0)

    assert game.queue_direction(Direction.UP) is True
    assert game.queue_direction(Direction.LEFT) is True
    # 3rd queued input is cleanly ignored without raising
    assert game.queue_direction(Direction.DOWN) is False
    assert game.queued_directions == (Direction.UP, Direction.LEFT)

    game.step()
    assert game.direction == Direction.UP
    assert game.head == (15, 14)
    assert game.state == GameState.PLAYING

    game.step()
    assert game.direction == Direction.LEFT
    assert game.head == (14, 14)
    assert game.state == GameState.PLAYING


def test_r6_duplicate_same_direction_does_not_waste_buffer_slot():
    game = make_playing_game(Difficulty.EASY)
    assert game.queue_direction(Direction.RIGHT) is False
    assert game.queue_direction(Direction.UP) is True
    assert game.queue_direction(Direction.LEFT) is True


# --- R7, R8, R9: Regular food & growth ---


def test_r7_r9_eating_regular_food_scores_grows_and_persists():
    game = make_playing_game(Difficulty.EASY, rng=FixedRandom(0.99))
    game.food = (16, 15)
    game.step()

    assert game.score == REGULAR_FOOD_POINTS
    assert len(game.snake) == 4
    assert game.food != (16, 15)
    assert game.food is not None
    assert game.food not in game.snake

    # Move 5 non-eating ticks and confirm growth persists
    game.food = (0, 0)
    for _ in range(5):
        game.step()
    assert len(game.snake) == 4


def test_r8_food_spawn_never_overlaps_snake_obstacles_or_golden_food():
    rng = random.Random(123)
    game = make_playing_game(Difficulty.HARD, rng=rng)
    # Build a dense snake occupying rows 0..10 except a few spots
    snake = []
    for y in range(10):
        xs = range(GRID_WIDTH) if y % 2 == 0 else range(GRID_WIDTH - 1, -1, -1)
        for x in xs:
            if (x, y) not in game.obstacles:
                snake.append((x, y))
    game.snake = snake
    game.golden_food = (29, 29)
    game.obstacles.discard((29, 29))

    for _ in range(1000):
        spawned = game._spawn_food()
        assert spawned is not None
        assert is_in_bounds(spawned)
        assert spawned not in game.snake
        assert spawned not in game.obstacles
        assert spawned != game.golden_food


# --- R10, R11, R12, R13, E6, E9: Golden food ---


def test_r10_golden_food_spawn_probability_deterministic():
    spawn_game = make_playing_game(Difficulty.EASY, rng=FixedRandom(0.24))
    spawn_game.food = (16, 15)
    spawn_game.step()
    assert spawn_game.golden_food is not None
    assert spawn_game.golden_food_time_left == pytest.approx(GOLDEN_FOOD_LIFETIME)

    no_spawn_game = make_playing_game(Difficulty.EASY, rng=FixedRandom(0.25))
    no_spawn_game.food = (16, 15)
    no_spawn_game.step()
    assert no_spawn_game.golden_food is None


def test_r10_golden_food_does_not_replace_existing_golden_food():
    game = make_playing_game(Difficulty.EASY, rng=FixedRandom(0.01))
    existing = (5, 5)
    game.golden_food = existing
    game.golden_food_time_left = 3.0
    game.food = (16, 15)
    game.step()
    assert game.golden_food == existing
    assert game.golden_food_time_left == pytest.approx(3.0)


def test_r11_golden_food_disjoint_from_occupied_cells():
    game = make_playing_game(Difficulty.HARD, rng=FixedRandom(0.01, seed=7))
    game.food = (16, 15)
    game.step()
    assert game.golden_food is not None
    assert is_in_bounds(game.golden_food)
    assert game.golden_food not in game.snake
    assert game.golden_food not in game.obstacles
    assert game.golden_food != game.food


def test_r12_e9_golden_food_lifetime_and_pause_freeze():
    game = make_playing_game(Difficulty.EASY)
    game.golden_food = (5, 5)
    game.golden_food_time_left = GOLDEN_FOOD_LIFETIME

    assert game.advance_golden_timer(5.9) is False
    assert game.golden_food == (5, 5)
    assert game.golden_food_time_left == pytest.approx(0.1)

    # Pause freezes timer completely
    assert game.toggle_pause() is True
    assert game.advance_golden_timer(10.0) is False
    assert game.golden_food == (5, 5)
    assert game.golden_food_time_left == pytest.approx(0.1)

    # Resume and expire remaining 0.1s
    assert game.toggle_pause() is True
    assert game.advance_golden_timer(0.1) is True
    assert game.golden_food is None
    assert game.score == 0
    assert len(game.snake) == 3


def test_r13_eating_golden_food_awards_bonus_and_keeps_regular_food():
    game = make_playing_game(Difficulty.EASY)
    game.food = (2, 2)
    game.golden_food = (16, 15)
    game.golden_food_time_left = 4.0

    game.step()
    assert game.score == GOLDEN_FOOD_POINTS
    assert len(game.snake) == 4
    assert game.golden_food is None
    assert game.golden_food_time_left == 0.0
    assert game.food == (2, 2)


def test_e9_eating_golden_food_on_exact_expiry_frame_wins_over_expiry():
    game = make_playing_game(Difficulty.EASY)
    game.food = (2, 2)
    game.golden_food = (16, 15)
    game.golden_food_time_left = 0.25

    game.step(dt=0.25)
    assert game.score == GOLDEN_FOOD_POINTS
    assert game.golden_food is None
    assert len(game.snake) == 4


def test_e6_no_free_cell_for_golden_food_skips_cleanly():
    game = make_playing_game(Difficulty.EASY, rng=FixedRandom(0.0), golden_spawn_chance=1.0)
    # Leave only 2 cells free: (16, 15) as current regular food, and (17, 15) for the next regular food.
    game.obstacles = {
        (x, y)
        for y in range(GRID_HEIGHT)
        for x in range(GRID_WIDTH)
        if (x, y) not in {(13, 15), (14, 15), (15, 15), (16, 15), (17, 15)}
    }
    game.food = (16, 15)
    game.step()
    assert game.food == (17, 15)
    assert game.golden_food is None
    assert game.state == GameState.PLAYING


# --- R14 & R15: Obstacles ---


@pytest.mark.parametrize(
    "difficulty,expected_count",
    [
        (Difficulty.EASY, 0),
        (Difficulty.MEDIUM, 12),
        (Difficulty.HARD, 25),
    ],
)
def test_r14_obstacle_counts_and_static_layout(difficulty, expected_count):
    game = make_playing_game(difficulty, rng=random.Random(99))
    assert len(game.obstacles) == expected_count
    snapshot = set(game.obstacles)
    game.food = (0, 0)
    if (0, 0) in game.obstacles:
        game.food = next(iter(game.free_cells()))
    game.step()
    assert game.obstacles == snapshot


def test_r15_obstacles_never_spawn_in_safe_zone():
    forbidden = {(13, 15), (14, 15), (15, 15), (16, 15), (17, 15), (18, 15), (19, 15), (20, 15)}
    for seed in range(100):
        game = SnakeGame(difficulty=Difficulty.HARD, rng=random.Random(seed))
        assert game.obstacles.isdisjoint(forbidden)


# --- R16 & R17: Speed progression & difficulties ---


def test_r17_difficulty_configs_match_spec():
    easy = DIFFICULTIES[Difficulty.EASY]
    assert (easy.base_speed, easy.speed_step, easy.max_speed, easy.obstacle_count) == (6, 1, 16, 0)
    med = DIFFICULTIES[Difficulty.MEDIUM]
    assert (med.base_speed, med.speed_step, med.max_speed, med.obstacle_count) == (8, 1, 20, 12)
    hard = DIFFICULTIES[Difficulty.HARD]
    assert (hard.base_speed, hard.speed_step, hard.max_speed, hard.obstacle_count) == (11, 1, 20, 25)


@pytest.mark.parametrize("score", [0, 49, 50, 99, 100, 500, 1000])
@pytest.mark.parametrize("difficulty", list(Difficulty))
def test_r16_speed_formula(difficulty, score):
    cfg = DIFFICULTIES[difficulty]
    expected = min(cfg.max_speed, cfg.base_speed + (score // 50))
    assert calculate_speed(score, cfg) == expected


# --- R18, R19, R20, R21, E5, E7: Collisions & Win ---


@pytest.mark.parametrize(
    "start_head,direction",
    [
        ((0, 10), Direction.LEFT),
        ((29, 10), Direction.RIGHT),
        ((10, 0), Direction.UP),
        ((10, 29), Direction.DOWN),
    ],
)
def test_r18_wall_collisions(start_head, direction):
    game = make_playing_game(Difficulty.EASY)
    hx, hy = start_head
    game.snake = [start_head, (hx - direction.dx, hy - direction.dy)]
    game.direction = direction
    game.food = (5, 5)
    game.step()
    assert game.state == GameState.GAME_OVER
    assert game.game_over_reason == "wall"


def test_r19_self_collision():
    game = make_playing_game(Difficulty.EASY)
    # Moving UP into (15, 14) which is occupied by middle body segment
    game.snake = [(15, 15), (16, 15), (16, 14), (15, 14), (14, 14)]
    game.direction = Direction.UP
    game.food = (0, 0)
    game.step()
    assert game.state == GameState.GAME_OVER
    assert game.game_over_reason == "self"


def test_e7_entering_vacating_tail_cell_is_allowed():
    game = make_playing_game(Difficulty.EASY)
    # 4-cell loop where head (15, 15) moving UP enters tail (15, 14) with no food there.
    game.snake = [(15, 15), (16, 15), (16, 14), (15, 14)]
    game.direction = Direction.UP
    game.food = (0, 0)
    game.step()
    assert game.state == GameState.PLAYING
    assert game.head == (15, 14)
    assert len(game.snake) == 4


def test_e7_entering_tail_cell_while_eating_collides():
    game = make_playing_game(Difficulty.EASY)
    game.snake = [(15, 15), (16, 15), (16, 14), (15, 14)]
    game.direction = Direction.UP
    game.food = (15, 14)
    game.step()
    assert game.state == GameState.GAME_OVER
    assert game.game_over_reason == "self"


def test_r20_obstacle_collision():
    game = make_playing_game(Difficulty.EASY)
    game.obstacles = {(16, 15)}
    game.food = (0, 0)
    game.step()
    assert game.state == GameState.GAME_OVER
    assert game.game_over_reason == "obstacle"


def test_r21_e5_win_condition_when_all_free_cells_filled():
    game = make_playing_game(Difficulty.EASY)
    game.obstacles = {
        (x, y)
        for y in range(GRID_HEIGHT)
        for x in range(GRID_WIDTH)
        if (x, y) not in {(13, 15), (14, 15), (15, 15), (16, 15)}
    }
    game.food = (16, 15)
    game.step()
    assert game.state == GameState.WIN
    assert game.food is None
    assert game.golden_food is None


# --- R22 & E8: State guards ---


def test_r22_e8_state_transition_guards():
    game = SnakeGame(difficulty=Difficulty.MEDIUM, high_score=50)
    assert game.state == GameState.START
    # Disallowed in START
    assert game.restart() is False
    assert game.toggle_pause() is False
    assert game.queue_direction(Direction.UP) is False
    assert game.return_to_menu() is False

    # Select difficulty on START updates preview & config
    assert game.select_difficulty(Difficulty.HARD) is True
    assert game.difficulty == Difficulty.HARD
    assert len(game.obstacles) == 25

    # Start game
    assert game.start() is True
    assert game.state == GameState.PLAYING
    # Disallowed in PLAYING
    assert game.restart() is False
    assert game.select_difficulty(Difficulty.EASY) is False
    assert game.return_to_menu() is False

    # Pause
    assert game.toggle_pause() is True
    assert game.state == GameState.PAUSED
    # Arrow inputs ignored while paused
    assert game.queue_direction(Direction.UP) is False
    assert game.queued_directions == ()

    # Restart from PAUSED preserves difficulty and high_score
    game.score = 40
    assert game.restart() is True
    assert game.state == GameState.PLAYING
    assert game.score == 0
    assert game.difficulty == Difficulty.HARD
    assert game.high_score == 50

    # Game Over guards
    game.obstacles = {(16, 15)}
    game.step()
    assert game.state == GameState.GAME_OVER
    assert game.toggle_pause() is False
    assert game.queue_direction(Direction.UP) is False
    assert game.select_difficulty(Difficulty.EASY) is True
    assert game.restart() is True
    assert game.state == GameState.PLAYING
    assert game.difficulty == Difficulty.EASY
    assert len(game.obstacles) == 0


# --- R23, E1, E2, E3: High score storage ---


def test_e1_missing_high_score_file_returns_zero(tmp_path: Path):
    assert load_high_score(tmp_path / "missing.json") == 0


@pytest.mark.parametrize(
    "bad_content",
    [
        "{bad json",
        "{}",
        "[]",
        '{"high_score": -5}',
        '{"high_score": "abc"}',
        '{"high_score": 12.5}',
        '{"high_score": true}',
        '{"high_score": null}',
    ],
)
def test_e2_corrupted_or_invalid_high_score_returns_zero(tmp_path: Path, bad_content: str):
    path = tmp_path / "high_score.json"
    path.write_text(bad_content, encoding="utf-8")
    assert load_high_score(path) == 0


def test_r23_high_score_persists_and_does_not_overwrite_with_lower(tmp_path: Path):
    path = tmp_path / "high_score.json"
    assert save_high_score(80, path) is True
    assert load_high_score(path) == 80

    # Lower score must not overwrite existing high score
    assert save_high_score(30, path) is True
    assert load_high_score(path) == 80

    # Higher score updates it
    assert save_high_score(120, path) is True
    assert load_high_score(path) == 120


def test_r23_game_invokes_on_high_score_callback():
    saved: list[int] = []
    game = make_playing_game(Difficulty.EASY, high_score=0, on_high_score=saved.append)
    game.food = (16, 15)
    game.step()
    assert game.high_score == 10
    assert game.new_high_score is True
    assert saved == [10]


def test_e3_unwritable_path_does_not_raise(tmp_path: Path, monkeypatch):
    target = tmp_path / "high_score.json"

    def raise_perm(*args, **kwargs):
        raise PermissionError("read-only")

    monkeypatch.setattr("snake.storage.tempfile.mkstemp", raise_perm)
    assert save_high_score(50, target) is False
