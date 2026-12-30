# Snake Game: Design

Based on `requirements.md`. Rule numbers (R1, E1 and so on) refer to that file.

## 1. Language and libraries

| What | Used for |
|---|---|
| Python 3 | The whole game |
| `pygame-ce` | Window, drawing, keyboard, clock |
| `pytest` | Automated tests |
| `random`, `json`, `pathlib`, `dataclasses`, `enum`, `os`, `tempfile`, `sys` (built in) | Random placement, saving the high score safely, file paths, settings, enums, warnings |

**The main idea:** `game.py` holds the rules and `main.py` shows them on screen. `game.py` never imports `pygame`, so the rules can be tested without opening a window.

## 2. Folder structure

```text
mb1/snake_game/
├── __init__.py          # marks the folder as a Python package
├── main.py              # window, keyboard, drawing, game loop
├── game.py              # game rules only (no pygame)
├── storage.py           # load and save the high score
└── high_score.json      # created by the game (add to .gitignore)

tests/
└── test_snake_game.py   # automated tests (uses root pytest.ini & requirements.txt)
```

Run these from the repository root:

```bash
pip install -r requirements.txt
python -m mb1.snake_game.main
python -m pytest -q
```

This replaces the `snake/` layout mentioned in earlier drafts. The folder uses an underscore (`snake_game`) instead of a hyphen so Python can import it directly as `mb1.snake_game`.

## 3. Files and functions

### `game.py`

**Settings:** `GRID_WIDTH = 30`, `GRID_HEIGHT = 30`, `DIFFICULTIES` (base speed, max speed and obstacle count for `EASY`, `MEDIUM` and `HARD`), and enums `Direction`, `GameState` (`START`, `PLAYING`, `PAUSED`, `GAME_OVER`, `WIN`), and `Difficulty`.

**Helper functions:** `is_in_bounds(pos)` checks grid edges and `calculate_speed(score, config)` computes steps per second (R16).

**`SnakeGame`** (holds everything about one game: `state`, `difficulty`, `snake`, `direction`, queued turns, `food`, `golden_food`, `golden_time_left`, `obstacles`, `score`, `high_score`, `game_over_reason`):

| Method | What it does | Rules |
|---|---|---|
| `select_difficulty(difficulty)` / `cycle_difficulty(offset)` | Changes difficulty and rebuilds the board (start screen only) | R17, R22 |
| `start()` | `START` → `PLAYING` | R22 |
| `queue_direction(requested)` | Stores up to 2 turns; ignores reversals and a third press | R5, R6 |
| `step(dt)` | Moves one cell, checks collisions, eats, updates golden timer, checks for a win | R4, R7–R13, R18–R21 |
| `advance_golden_timer(dt)` | Counts down and removes golden food while playing | R12 |
| `toggle_pause()` | `PLAYING` ↔ `PAUSED` | R22 |
| `restart()` | New game, same difficulty and high score | R22 |
| `return_to_menu()` | Back to the start screen | R22 |
| `free_cells(...)` | Lists empty cells for placing regular or golden food | R8, R11, E5 |

Passing in `rng` (a `random.Random`) lets tests control what is "random". Each method checks `state` first and does nothing if the action isn't allowed (E8).

### `storage.py`

| Function | What it does | Rules |
|---|---|---|
| `load_high_score(path)` | Returns the saved score, or `0` if the file is missing or bad | E1, E2 |
| `save_high_score(score, path)` | Writes the score atomically; on failure prints a warning and returns `False` | R23, E3 |

### `main.py`

| Function | What it does |
|---|---|
| `main()` / `run(high_score_path)` | Sets up `pygame`, loads high score, and runs the loop |
| `_handle_keydown(game, key)` | Turns a key press into a `SnakeGame` method call |
| `_draw_*` helpers | Draws the board, obstacles, food, golden food timer bar, snake, HUD, and overlays |

`run()` also saves the high score whenever it goes up and again when the window closes (E10).

## 4. Flow diagram

One pass of the game loop (about 60 per second):

```mermaid
flowchart TD
    A[Start program: load high score] --> B[Read keyboard]
    B --> C{Window closed?}
    C -- Yes --> D[Save high score and quit]
    C -- No --> E{Screen is playing?}
    E -- No --> I[Draw screen]
    E -- Yes --> F{Time to move?}
    F -- Yes --> G[step: move, collide, eat]
    F -- No --> H[Count down golden food]
    G --> H
    H --> I
    I --> B
```

The snake moves only when enough time has passed (`1 / speed` seconds). Movement happens before the golden food countdown, so eating wins over expiring (E9).

## 5. Test plan

### Automated tests

| Test group | Checks | Rules |
|---|---|---|
| Setup | Grid size, starting snake, score, speed | R1–R3 |
| Movement | Each direction, no reversing, two quick turns | R4–R6, E4 |
| Food | +10 and grows by 1; never on an occupied cell | R7–R9 |
| Golden food | 25% spawn, placement, +30, expiry, frozen when paused | R10–R13, E6, E9 |
| Obstacles | Correct count, fixed, safe zone clear | R14, R15 |
| Speed | Each difficulty at scores 0, 49, 50, 1000 | R16, R17 |
| Collisions | Wall, self, obstacle, moving into the tail | R18–R20, E7 |
| Win | Filling the last free cell ends the game without hanging | R21, E5 |
| Screens | Allowed and ignored keys on each screen | R22, E8 |
| High score | Save, reload, missing file, bad file, save failure | R23, E1–E3 |

Storage tests use pytest's `tmp_path`, so your real high score is never touched.

### Manual playtest

- [ ] Start screen shows the title, high score, difficulty and controls.
- [ ] The head, body, food, golden food and obstacles look different.
- [ ] Arrow keys feel responsive, including quick corner turns.
- [ ] The game gets faster as the score rises.
- [ ] `P` pauses and `R` restarts (but not during play).
- [ ] `M` or `Esc` returns to the start screen from pause, game over or win.
- [ ] Closing the window mid-game keeps a new high score after reopening.

## 6. To confirm before coding

1. **Golden food on the last free cell:** regular food then has nowhere to go, but the board isn't full. Proposed: remove the golden food and put regular food there.
2. **Changing difficulty after game over:** `requirements.md` suggests you can do it there, but its controls table only allows it on the start screen. This design follows the table: press `M`, then choose.
3. The defaults in section 6 of `requirements.md` are used as written.
