# Snake Game — Requirements (`requirements.md`)

> **Repository context:** This repo currently holds Lesson P2 (`names/`) and Lesson S02 ([stock.py](file:///c:/Code/cube-fde-practice/stock.py), [test_stock.py](file:///c:/Code/cube-fde-practice/tests/test_stock.py), [pytest.ini](file:///c:/Code/cube-fde-practice/pytest.ini), [requirements.txt](file:///c:/Code/cube-fde-practice/requirements.txt)), with project docs under `Design/` and projects under `mb1/`. All Snake Game code lives in `mb1/snake_game/` so existing lesson files stay untouched.

---

## 1. Goal

Build a classic desktop **Snake Game** in **Python using `pygame`** on a **30 × 30 grid**, with:
- Responsive arrow-key steering that prevents reversing into the snake itself.
- Core loop: food growth, score, speed-ups every 50 points, lethal walls/self-collisions, pause/resume, restart, and persistent high score.
- Extended features: **static obstacles**, **disappearing golden food**, and **Easy / Medium / Hard difficulty levels**.
- Clean separation between pure game rules (tested automatically with `pytest`) and the `pygame` window/input loop (verified with a manual playtest checklist).

### Proposed Folder Structure

```text
cube-fde-practice/
├── stock.py                  # Untouched (Lesson S02)
├── requirements.txt          # pytest, pygame-ce
├── Design/
│   └── snake_game/
│       ├── requirements.md   # This file
│       └── design.md         # Beginner-friendly design doc
├── tests/
│   ├── test_stock.py         # Untouched (Lesson S02)
│   └── test_snake_game.py    # Automated unit tests for pure game rules
└── mb1/
    └── snake_game/
        ├── __init__.py
        ├── game.py           # Pure state, grid, movement, food, obstacle, speed, collision rules (no pygame import)
        ├── storage.py        # High score load/save with error handling (JSON file)
        ├── main.py           # pygame window, rendering, keyboard input, tick loop
        └── high_score.json   # Created automatically at runtime (gitignored recommended)
```

> Dependency note: `pygame-ce` is listed in root [requirements.txt](file:///c:/Code/cube-fde-practice/requirements.txt) alongside `pytest`.

---

## 2. Features

1. **Start Screen**
   - Displays the game title, current high score, controls summary, and difficulty selector (`Easy`, `Medium`, `Hard`, defaulting to `Medium`).
   - Waits for the player to start (`Enter` or `Space`) instead of moving immediately on launch.
2. **30 × 30 Play Grid & Snake Rendering**
   - Fixed 30 columns × 30 rows (`(0, 0)` top-left to `(29, 29)` bottom-right).
   - Clear visual distinction between snake head, snake body, regular food, golden food (with visible countdown bar/indicator), and obstacles.
3. **Arrow-Key Steering & Input Buffer**
   - Arrow keys (`Up`, `Down`, `Left`, `Right`) turn the snake.
   - Cannot reverse directly into the snake's own direction.
   - Queues direction turns safely across a single movement tick so quick perpendicular double-presses feel responsive without causing accidental self-reversal.
4. **Regular Food & Scoring**
   - One regular food item is always on the grid (unless the board is completely full).
   - Eating regular food grows the snake by **1 block** and adds **10 points**.
5. **Timed Golden Food**
   - Occasionally spawns alongside regular food as a bonus item.
   - Displays a visible remaining-time indicator and disappears automatically when its timer expires.
   - Eating it awards bonus points and grows the snake.
6. **Obstacles**
   - Static, impassable obstacle blocks placed according to the selected difficulty.
   - Hitting an obstacle ends the game.
   - Generated with a guaranteed safe zone around the snake's starting position and heading.
7. **Difficulty Levels**
   - Selectable on the Start Screen (and changeable on Game Over / before restarting).
   - Controls starting speed, speed cap, and number of obstacles.
8. **Dynamic Speed Progression**
   - Increases by **+1 step/sec every 50 points** up to the difficulty's maximum speed cap.
9. **Pause / Resume (`P`)**
   - Freezes snake movement, golden-food countdown timer, and input steering while showing a `PAUSED` overlay.
10. **Game Over, Win & Restart (`R`)**
    - Hitting a wall, obstacle, or the snake itself transitions to a Game Over screen showing the final score, high score, difficulty, and death reason.
    - Filling every non-obstacle cell transitions to a Win screen.
    - Pressing `R` from **Game Over**, **Win**, or **Paused** starts a fresh game using the currently selected difficulty.
11. **Persistent High Score**
    - Saved locally to `mb1/snake_game/high_score.json` whenever beaten (and checked on game exit).
    - Survives closing and reopening the game.

### State Flow

```mermaid
stateDiagram-v2
    [*] --> Start
    Start --> Playing: Enter or Space
    Start --> Start: Change difficulty (1/2/3 or Left/Right)
    Playing --> Paused: P
    Paused --> Playing: P
    Paused --> Playing: R (reset game)
    Playing --> GameOver: Wall, self, or obstacle collision
    Playing --> Win: All free cells filled
    GameOver --> Playing: R (reset game)
    Win --> Playing: R (reset game)
    GameOver --> Start: Esc or M (return to menu)
    Win --> Start: Esc or M (return to menu)
    Paused --> Start: Esc or M (return to menu)
```

### Controls

| Key | Allowed States | Action |
|---|---|---|
| `Arrow Up / Down / Left / Right` | Playing | Turn snake (cannot reverse) |
| `1` / `2` / `3` (or `Left` / `Right`) | Start | Select Easy / Medium / Hard |
| `Enter` / `Space` | Start | Start game |
| `P` | Playing, Paused | Pause / resume |
| `R` | Paused, Game Over, Win | Restart a new game with the selected difficulty |
| `M` / `Esc` | Paused, Game Over, Win | Return to Start screen |
| Window Close (`×`) | Any | Save high score if beaten and quit cleanly |

---

## 3. Rules

Items marked **`[Default]`** are concrete proposed choices for the newly added extra features; adjust any of them before implementation if desired.

### Grid & Initialization
- **R1 — Grid size:** The board is a fixed **30 × 30** grid of cells indexed `(x, y)` where `0 <= x < 30` and `0 <= y < 30`.
- **R2 — Initial snake:** Each new game spawns a snake of length **3** near the center, moving `RIGHT`: head at `(15, 15)` and body segments at `(14, 15)`, `(13, 15)`.
- **R3 — Initial game values:** A new game starts with `score = 0`, `direction = RIGHT`, `golden_food = None`, `game_over_reason = None`, and `speed` equal to the selected difficulty's `base_speed`.

### Movement & Input
- **R4 — Step movement:** On each tick, the snake advances by exactly 1 cell in its active direction (head moves 1 cell forward; tail removes 1 cell unless the snake ate food on this tick).
- **R5 — No reversal:** A requested direction that is the exact opposite of the current heading (`UP`↔`DOWN`, `LEFT`↔`RIGHT`) is ignored.
- **R6 — Single-tick input buffer `[Default]`:** Up to 2 valid turn inputs received between ticks are queued and consumed one per tick, checking reversal against the *previous queued direction* (or current direction if the queue is empty). This prevents pressing `UP` then `LEFT` while moving `RIGHT` within one tick from causing an instant self-collision.

### Regular Food & Growth
- **R7 — Eating regular food:** When the new head lands on regular food, `score` increases by **10**, the snake grows by **1 block** (tail is not removed on that tick), and a new regular food item spawns immediately.
- **R8 — Valid regular food placement:** New regular food is placed uniformly at random on a free cell that is **not** occupied by the snake, any obstacle, or active golden food. It never spawns on the snake.
- **R9 — Growth persistence:** The snake remains 1 block longer after eating; there is no shrinking mechanic.

### Golden Food (Bonus, Timed)
- **R10 — Golden food spawn `[Default]`:** After eating regular food, if no golden food is currently active and at least one free cell exists, golden food spawns with a **25% chance** (or deterministically injectable RNG/probability in tests).
- **R11 — Valid golden food placement `[Default]`:** Golden food spawns on a free cell not occupied by the snake, any obstacle, or regular food.
- **R12 — Golden food lifetime `[Default]`:** Golden food stays on the board for **6.0 seconds** of active play time. When its remaining time reaches `<= 0`, it disappears with no penalty to the player. Its timer **does not count down** while paused.
- **R13 — Eating golden food `[Default]`:** When the new head lands on active golden food, `score` increases by **30**, the snake grows by **1 block**, and golden food is cleared (`None`). Regular food stays where it is.

### Obstacles
- **R14 — Static obstacle layout `[Default]`:** Obstacles are generated once when a game starts (count determined by difficulty) and remain fixed for that entire run. All obstacle cells are distinct.
- **R15 — Obstacle safe zone `[Default]`:** Obstacles never spawn on the snake's initial 3 segments, and never spawn within the **5 cells directly ahead** of the starting head (`(16, 15)` through `(20, 15)`), so the player cannot die immediately on frame 1.

### Speed Progression & Difficulty Levels
- **R16 — Speed formula:** Current movement speed is:
  ```text
  steps_per_sec = min(max_speed, base_speed + (score // 50) * 1)
  ```
  Every 50 points increases speed by **1 step/sec** until `max_speed` is reached. *(Medium uses the exact confirmed baseline: 8 → +1/50 pts → cap 20.)*
- **R17 — Difficulty table `[Default]`:**

| Difficulty | Base Speed (steps/sec) | Speed Step (per 50 pts) | Max Speed (steps/sec) | Obstacle Count |
|---|---:|---:|---:|---:|
| **Easy** | 6 | +1 | 16 | 0 |
| **Medium** *(default)* | 8 | +1 | 20 | 12 |
| **Hard** | 11 | +1 | 20 | 25 |

### Collisions, Game Over & Win
- **R18 — Wall collision (no wrap-around):** Moving outside `0 <= x < 30` or `0 <= y < 30` ends the game (`GameOver`, reason: `"wall"`).
- **R19 — Self collision:** Moving into any segment of the snake's own body ends the game (`GameOver`, reason: `"self"`). **Exception:** moving into the cell occupied by the current tail tip *is allowed* on a tick where the snake is **not** growing, because the tail vacates that cell on the same tick.
- **R20 — Obstacle collision:** Moving into any obstacle cell ends the game (`GameOver`, reason: `"obstacle"`).
- **R21 — Win condition `[Default]`:** If the snake occupies every non-obstacle cell on the board (no free cell remains after eating), the game ends with `Win`.

### State Transitions & High Score
- **R22 — State guards:**
  - `Start` screen accepts difficulty selection and start (`Enter`/`Space`).
  - `P` toggles strictly between `Playing` and `Paused`.
  - `R` resets and starts a new game strictly from `Paused`, `GameOver`, or `Win` (ignored during `Start` and active `Playing`).
- **R23 — High score persistence `[Default]`:**
  - Tracks a single overall integer `high_score` across all sessions (stored in `mb1/snake_game/high_score.json` as `{"high_score": <int>}`).
  - Whenever `score > high_score`, `high_score` updates immediately and is written to disk.
  - On next launch, the saved `high_score` is loaded and displayed on the Start screen and during gameplay.

---

## 4. Error Cases & Edge Cases

| ID | Case | Trigger | Expected Behavior |
|---|---|---|---|
| **E1** | Missing high score file | First run, or `mb1/snake_game/high_score.json` deleted | Start with `high_score = 0` without crashing; create the file on first save. |
| **E2** | Corrupted or invalid high score | File contains bad JSON, missing key, string, float, bool, or negative integer | Ignore invalid data, fall back to `high_score = 0`, and overwrite cleanly on next valid save. |
| **E3** | Unwritable high score location | Read-only folder or `OSError` / `PermissionError` when saving | Game keeps running with the in-memory `high_score` and logs a warning to stderr rather than crashing. |
| **E4** | Rapid double key press in one tick | Moving `RIGHT`, player presses `UP` then `LEFT` before next tick | Both are buffered; snake moves `UP` on tick N and `LEFT` on tick N+1 (no illegal reversal into body). |
| **E5** | No free cells left for regular food | Snake fills the entire non-obstacle board after eating | Do **not** enter an infinite random loop; set `food = None` and transition to `Win`. |
| **E6** | No free cells left for golden food | Random spawn triggers when only regular food occupied the last free cell | Skip golden food spawn cleanly (`golden_food = None`) with no error or hang. |
| **E7** | Entering vacating tail cell | Snake head steps into current tail tip on a non-eating tick | Allowed; NOT treated as a self-collision. (On an eating tick, the tail stays, so it would collide.) |
| **E8** | Keys pressed in disallowed states | Pressing `R` while `Playing`, or `P` on `Start`/`GameOver`/`Win`, or arrow keys while `Paused` | Ignored completely; no accidental reset, state change, or buffered turn while paused. |
| **E9** | Golden food expiry boundary | Timer hits `0` while paused, or snake eats golden food on the exact frame it expires | Timer freezes during `Paused` (never expires while paused). On an active tick where movement enters golden food before expiry check, eating wins over expiry. |
| **E10** | Window closed mid-game | User clicks window close (`×`) during `Playing`, `Paused`, or `GameOver` | Persist `high_score` if current score exceeded it, shut down `pygame.quit()` cleanly, exit code `0`. |

---

## 5. How I Will Check Each Rule

### Verification Strategy
- **Automated unit tests (`tests/test_snake_game.py`):** Exercise `mb1/snake_game/game.py` and `mb1/snake_game/storage.py` directly using `pytest` with deterministic seeds/RNG and `tmp_path` fixtures — no `pygame` window required.
- **Run command:** `python -m pytest -q` (runs both existing Lesson S02 tests and the new Snake tests).
- **Manual playtest checklist:** Run `python -m mb1.snake_game.main` and verify rendering, real-time keyboard responsiveness, golden food countdown bar, audio/visual polish, and full close-and-reopen persistence.

### Rule-by-Rule Verification Matrix

| ID | Method | How to Verify |
|---|---|---|
| **R1** | Automated | Assert `GRID_WIDTH == 30` and `GRID_HEIGHT == 30`; check boundary coords `(0, 0)` and `(29, 29)` are inside, `(-1, 0)` and `(30, 0)` are outside. |
| **R2** | Automated | New game has `len(snake) == 3`, head `(15, 15)`, body `[(14, 15), (13, 15)]`, direction `RIGHT`. |
| **R3** | Automated | New game has `score == 0`, `golden_food is None`, `state == PLAYING` (or `START`), `speed == difficulty.base_speed`. |
| **R4** | Automated | Step once in each direction; verify head shifts by 1 cell and length stays unchanged when no food is eaten. |
| **R5** | Automated | Request opposite direction for all 4 headings; verify heading remains unchanged. |
| **R6** | Automated | Moving `RIGHT`, queue `UP` then `LEFT` before stepping; step twice and assert tick 1 moves `UP` and tick 2 moves `LEFT` without collision. |
| **R7** | Automated | Place regular food directly ahead of head and step; assert `score == 10`, length increased by 1, and food moved to a new cell. |
| **R8** | Automated | Run food spawn 1,000 times with dense snake + obstacles + golden food; assert food is always inside bounds and never overlaps any occupied cell. |
| **R9** | Automated | Step 5 non-eating ticks after eating food; assert length stays at `4`. |
| **R10** | Automated | Inject deterministic RNG returning `< 0.25` vs `>= 0.25` on regular food eaten; verify golden food spawns only in the former case and never replaces an already-active golden food. |
| **R11** | Automated | Spawn golden food on a populated board; assert it is inside bounds and disjoint from snake, obstacles, and regular food. |
| **R12** | Both | **Auto:** Advance active time by `5.9s` (still present), then `0.1s` (gone, score/length unchanged); advance while `PAUSED` (timer unchanged). **Manual:** Watch countdown bar shrink and disappear; pause mid-timer and confirm it freezes. |
| **R13** | Automated | Place golden food ahead of head and step; assert `score += 30`, `len(snake) += 1`, `golden_food is None`, and regular food unchanged. |
| **R14** | Automated | Start games on Easy/Medium/Hard; assert obstacle counts match table (`0`, `12`, `25`), all distinct, and stay identical after stepping. |
| **R15** | Automated | Generate obstacles across 100 random seeds on Hard; assert none overlap initial snake or `(16, 15)..(20, 15)`. |
| **R16** | Automated | Parametrized test for scores `0, 49, 50, 99, 100, 500, 1000` across all difficulties; assert exact `min(max_speed, base + score // 50)`. |
| **R17** | Both | **Auto:** Verify Easy/Medium/Hard configs match table. **Manual:** Start each difficulty and confirm visible speed and obstacle count differences. |
| **R18** | Automated | Step off all 4 walls (`x=-1`, `x=30`, `y=-1`, `y=30`); assert `GameOver` with reason `"wall"`. |
| **R19** | Both | **Auto:** Form a loop and step into mid-body → `GameOver("self")`. **Manual:** Intentionally turn back into own body and confirm Game Over screen shows final score. |
| **R20** | Automated | Place obstacle ahead of head and step; assert `GameOver` with reason `"obstacle"`. |
| **R21** | Automated | Fill all non-obstacle cells except one containing regular food; step onto it and assert `Win` state and `food is None`. |
| **R22** | Both | **Auto:** Test all allowed/disallowed transitions (`Start`, `Playing`, `Paused`, `GameOver`, `Win`) and confirm `R` resets score/speed/snake/food/golden food while keeping difficulty & high score. **Manual:** Verify `P` and `R` keys work as expected during live play. |
| **R23** | Both | **Auto:** Save score with `tmp_path`, construct fresh loader, assert high score persists; lower score does not overwrite higher score. **Manual:** Beat high score, close app completely, relaunch, confirm new high score appears on Start screen. |
| **E1** | Automated | Load from non-existent `tmp_path / "high_score.json"` → returns `0`, no exception. |
| **E2** | Automated | Parametrized test with `"{bad"`, `"{}"`, `'{"high_score": -5}'`, `'{"high_score": "abc"}'`, `'{"high_score": 12.5}'`, `'{"high_score": true}'` → all return `0`. |
| **E3** | Automated | Simulate `OSError` on save (mock or unwritable path) → does not raise; in-memory high score remains updated. |
| **E4** | Automated | Covered by `R6` test (also test 3rd queued press drops/replaces cleanly without raising). |
| **E5** | Automated | Covered by `R21` test; assert function returns promptly without infinite loop. |
| **E6** | Automated | Fill all remaining cells except the regular food eaten; force golden spawn chance to `1.0` → no error, `golden_food is None`. |
| **E7** | Automated | 4-cell snake arranged so head moves into current tail cell with no food there → survives and length stays `4`. |
| **E8** | Automated | Call restart in `Playing`/`Start`, pause in `Start`/`GameOver`/`Win`, direction change in `Paused` → state and input queue unchanged. |
| **E9** | Automated | Trigger step onto golden food with `time_left == dt` → snake eats it (+30 pts) rather than expiring it. Pause with `time_left == 0.5` and advance `10s` → still `0.5`. |
| **E10** | Manual | While beating the high score in-game, close window via `×` button; reopen and confirm new high score was saved and no traceback appeared in terminal. |

### Manual Playtest Checklist
- [ ] Start screen renders cleanly with title, high score, difficulty selector, and controls hint.
- [ ] Switching difficulty between Easy, Medium, and Hard updates obstacle count and starting speed.
- [ ] Snake is crisp and clearly visible on the 30 × 30 grid; head is distinguishable from body.
- [ ] Arrow keys respond crisply, including fast corner turns (`Up` then `Left` in one beat).
- [ ] Regular food spawns cleanly, adds +10 points, grows snake by 1, and never lands on snake or obstacles.
- [ ] Golden food appears occasionally with a visible countdown timer, disappears cleanly when time runs out, and awards +30 points when eaten.
- [ ] Speed visibly picks up every 50 points and feels playable at the cap.
- [ ] `P` pauses/resumes cleanly and freezes the golden food timer.
- [ ] Hitting a wall, obstacle, or the snake itself shows the Game Over screen with final score and death reason.
- [ ] `R` restarts cleanly from Game Over and Pause (and does *not* accidentally restart mid-run).
- [ ] High score survives completely closing and reopening the game window.
- [ ] Existing Lesson S02 tests still pass (`python -m pytest -q`).

---

## 6. Small Defaults to Confirm Before Coding

If you want any of these `[Default]` values changed before implementation, let me know:
1. **Golden food tuning:** 25% spawn chance after regular food, **+30 points**, **+1 block** growth, **6.0-second** timer.
2. **Difficulty tuning:** Easy (6→16 steps/sec, 0 obstacles), Medium (8→20 steps/sec, 12 obstacles), Hard (11→20 steps/sec, 25 obstacles).
3. **High score scope:** One overall high score across all difficulties (vs. one separate high score per difficulty).
4. **`pygame` dependency location:** Add `pygame-ce` to root [requirements.txt](file:///c:/Code/cube-fde-practice/requirements.txt) (vs. a separate `mb1/snake_game/requirements.txt`).
