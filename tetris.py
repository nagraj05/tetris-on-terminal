#!/usr/bin/env python3
"""
Tetris — terminal edition
Requires: Python 3 (built-in curses, no extra installs)
Run:  python3 tetris.py
"""

import curses
import random
import time

# ── Piece definitions ────────────────────────────────────────────────────────

PIECES = {
    'I': [[(0,1),(1,1),(2,1),(3,1)],
          [(1,0),(1,1),(1,2),(1,3)]],
    'O': [[(0,0),(1,0),(0,1),(1,1)]],
    'T': [[(0,1),(1,1),(2,1),(1,0)],
          [(1,0),(1,1),(1,2),(2,1)],
          [(0,1),(1,1),(2,1),(1,2)],
          [(1,0),(1,1),(1,2),(0,1)]],
    'S': [[(1,0),(2,0),(0,1),(1,1)],
          [(1,0),(1,1),(2,1),(2,2)]],
    'Z': [[(0,0),(1,0),(1,1),(2,1)],
          [(2,0),(1,1),(2,1),(1,2)]],
    'J': [[(0,0),(0,1),(1,1),(2,1)],
          [(1,0),(2,0),(1,1),(1,2)],
          [(0,1),(1,1),(2,1),(2,2)],
          [(1,0),(1,1),(0,2),(1,2)]],
    'L': [[(2,0),(0,1),(1,1),(2,1)],
          [(1,0),(1,1),(1,2),(2,2)],
          [(0,1),(1,1),(2,1),(0,2)],
          [(0,0),(1,0),(1,1),(1,2)]],
}

# curses color pair indices
COLORS = {'I': 1, 'O': 2, 'T': 3, 'S': 4, 'Z': 5, 'J': 6, 'L': 7}

BOARD_W, BOARD_H = 10, 20
PREVIEW_W, PREVIEW_H = 6, 6

SCORES = {0: 0, 1: 100, 2: 300, 3: 500, 4: 800}


# ── Game state ───────────────────────────────────────────────────────────────

class Tetris:
    def __init__(self):
        self.board  = [[0] * BOARD_W for _ in range(BOARD_H)]
        self.score  = 0
        self.lines  = 0
        self.level  = 1
        self.over   = False
        self.paused = False
        self.bag    = []
        self.next_type = self._draw()
        self._spawn()

    def _draw(self):
        if not self.bag:
            self.bag = list(PIECES.keys()) * 2
            random.shuffle(self.bag)
        return self.bag.pop()

    def _spawn(self):
        self.ptype  = self.next_type
        self.next_type = self._draw()
        self.rot    = 0
        self.px     = BOARD_W // 2 - 2
        self.py     = 0
        if not self._fits(self.px, self.py, self.rot):
            self.over = True

    def _cells(self, px, py, rot):
        rots = PIECES[self.ptype]
        rot  = rot % len(rots)
        return [(px + c, py + r) for c, r in rots[rot]]

    def _fits(self, px, py, rot):
        for x, y in self._cells(px, py, rot):
            if x < 0 or x >= BOARD_W or y >= BOARD_H:
                return False
            if y >= 0 and self.board[y][x]:
                return False
        return True

    def move(self, dx):
        if self._fits(self.px + dx, self.py, self.rot):
            self.px += dx

    def rotate(self):
        new_rot = (self.rot + 1) % len(PIECES[self.ptype])
        for kick in (0, -1, 1, -2, 2):
            if self._fits(self.px + kick, self.py, new_rot):
                self.px  += kick
                self.rot  = new_rot
                return

    def soft_drop(self):
        if self._fits(self.px, self.py + 1, self.rot):
            self.py += 1
        else:
            self._lock()

    def hard_drop(self):
        while self._fits(self.px, self.py + 1, self.rot):
            self.py += 1
        self._lock()

    def _lock(self):
        for x, y in self._cells(self.px, self.py, self.rot):
            if y >= 0:
                self.board[y][x] = COLORS[self.ptype]
        cleared = 0
        new_board = [row for row in self.board if any(c == 0 for c in row)]
        cleared = BOARD_H - len(new_board)
        self.board = [[0] * BOARD_W for _ in range(cleared)] + new_board
        self.score += SCORES.get(cleared, 0) * self.level
        self.lines += cleared
        self.level  = self.lines // 10 + 1
        self._spawn()

    def gravity_interval(self):
        return max(0.05, 0.5 - (self.level - 1) * 0.04)

    def ghost_y(self):
        gy = self.py
        while self._fits(self.px, gy + 1, self.rot):
            gy += 1
        return gy


# ── Rendering ────────────────────────────────────────────────────────────────

BLOCK  = '██'
GHOST  = '░░'
EMPTY  = '  '
BORDER = '│'

def init_colors():
    curses.start_color()
    curses.use_default_colors()
    pairs = [
        (1, curses.COLOR_CYAN,    -1),  # I
        (2, curses.COLOR_YELLOW,  -1),  # O
        (3, curses.COLOR_MAGENTA, -1),  # T
        (4, curses.COLOR_GREEN,   -1),  # S
        (5, curses.COLOR_RED,     -1),  # Z
        (6, curses.COLOR_BLUE,    -1),  # J
        (7, curses.COLOR_WHITE,   -1),  # L
        (8, curses.COLOR_WHITE,   -1),  # border / text
    ]
    for n, fg, bg in pairs:
        curses.init_pair(n, fg, bg)

def draw(stdscr, game):
    stdscr.erase()
    h, w = stdscr.getmaxyx()

    board_draw_w = BOARD_W * 2 + 2   # border chars
    sidebar_w    = 16
    total_w      = board_draw_w + 1 + sidebar_w
    start_col    = max(0, (w - total_w) // 2)
    start_row    = max(0, (h - BOARD_H - 2) // 2)

    col8 = curses.color_pair(8)

    # Top border
    try:
        stdscr.addstr(start_row, start_col, '┌' + '─' * (BOARD_W * 2) + '┐', col8)
    except curses.error:
        pass

    # Board rows
    ghost_cells = set(game._cells(game.px, game.ghost_y(), game.rot)) if not game.over else set()
    piece_cells = set(game._cells(game.px, game.py, game.rot))        if not game.over else set()

    for r in range(BOARD_H):
        row_str = BORDER
        for c in range(BOARD_W):
            if (c, r) in piece_cells:
                color = curses.color_pair(COLORS[game.ptype]) | curses.A_BOLD
                row_str = row_str  # flush so far
                try:
                    stdscr.addstr(start_row + 1 + r, start_col, BORDER, col8)
                except curses.error:
                    pass
                # draw cell by cell for colors
                break
        # redraw whole row properly
        try:
            stdscr.addstr(start_row + 1 + r, start_col, BORDER, col8)
        except curses.error:
            pass
        for c in range(BOARD_W):
            cell_col = start_col + 1 + c * 2
            if (c, r) in piece_cells:
                attr = curses.color_pair(COLORS[game.ptype]) | curses.A_BOLD
                try: stdscr.addstr(start_row + 1 + r, cell_col, BLOCK, attr)
                except curses.error: pass
            elif (c, r) in ghost_cells:
                attr = curses.color_pair(COLORS[game.ptype])
                try: stdscr.addstr(start_row + 1 + r, cell_col, GHOST, attr)
                except curses.error: pass
            elif game.board[r][c]:
                attr = curses.color_pair(game.board[r][c]) | curses.A_BOLD
                try: stdscr.addstr(start_row + 1 + r, cell_col, BLOCK, attr)
                except curses.error: pass
            else:
                try: stdscr.addstr(start_row + 1 + r, cell_col, EMPTY, col8)
                except curses.error: pass
        try:
            stdscr.addstr(start_row + 1 + r, start_col + 1 + BOARD_W * 2, BORDER, col8)
        except curses.error:
            pass

    # Bottom border
    try:
        stdscr.addstr(start_row + BOARD_H + 1, start_col, '└' + '─' * (BOARD_W * 2) + '┘', col8)
    except curses.error:
        pass

    # ── Sidebar ──────────────────────────────────────────────────────────────
    sx = start_col + board_draw_w + 2

    def sline(row, text, attr=None):
        try:
            stdscr.addstr(start_row + row, sx, text, attr or col8)
        except curses.error:
            pass

    sline(0,  '┌─ TETRIS ──┐')
    sline(1,  f'│ Score     │')
    sline(2,  f'│ {game.score:<9} │')
    sline(3,  f'│ Lines     │')
    sline(4,  f'│ {game.lines:<9} │')
    sline(5,  f'│ Level     │')
    sline(6,  f'│ {game.level:<9} │')
    sline(7,  '├─ NEXT ────┤')

    # Draw next piece preview
    next_rots = PIECES[game.next_type]
    next_cells = set(next_rots[0])
    # normalize to top-left
    min_c = min(c for c, r in next_cells)
    min_r = min(r for c, r in next_cells)
    for pr in range(4):
        row_str = '│ '
        for pc in range(4):
            if (pc + min_c, pr + min_r) in next_cells:
                row_str += '██'
            else:
                row_str += '  '
        row_str += ' │'
        nc = curses.color_pair(COLORS[game.next_type]) | curses.A_BOLD
        try:
            stdscr.addstr(start_row + 8 + pr, sx, '│ ', col8)
            for pc in range(4):
                cell_sx = sx + 2 + pc * 2
                if (pc + min_c, pr + min_r) in next_cells:
                    stdscr.addstr(start_row + 8 + pr, cell_sx, '██', nc)
                else:
                    stdscr.addstr(start_row + 8 + pr, cell_sx, '  ', col8)
            stdscr.addstr(start_row + 8 + pr, sx + 10, ' │', col8)
        except curses.error:
            pass

    sline(12, '├─ KEYS ────┤')
    sline(13, '│ ←→  move  │')
    sline(14, '│ ↑   rotate│')
    sline(15, '│ ↓   soft  │')
    sline(16, '│ SPC hard  │')
    sline(17, '│ P   pause │')
    sline(18, '│ Q   quit  │')
    sline(19, '└───────────┘')

    if game.paused:
        msg = '  PAUSED  '
        try:
            stdscr.addstr(start_row + BOARD_H // 2, start_col + BOARD_W - 4,
                          msg, curses.color_pair(2) | curses.A_BOLD)
        except curses.error:
            pass

    if game.over:
        msg = ' GAME OVER '
        try:
            stdscr.addstr(start_row + BOARD_H // 2 - 1, start_col + BOARD_W - 5,
                          msg, curses.color_pair(5) | curses.A_BOLD)
            stdscr.addstr(start_row + BOARD_H // 2,     start_col + BOARD_W - 5,
                          ' Q=quit   ', curses.color_pair(8))
            stdscr.addstr(start_row + BOARD_H // 2 + 1, start_col + BOARD_W - 5,
                          ' R=restart', curses.color_pair(8))
        except curses.error:
            pass

    stdscr.refresh()


# ── Main loop ────────────────────────────────────────────────────────────────

def main(stdscr):
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.keypad(True)
    init_colors()

    game = Tetris()
    last_fall = time.time()

    while True:
        now = time.time()
        key = stdscr.getch()

        if key in (ord('q'), ord('Q')):
            break

        if game.over:
            if key in (ord('r'), ord('R')):
                game = Tetris()
                last_fall = time.time()
            draw(stdscr, game)
            time.sleep(0.05)
            continue

        if key in (ord('p'), ord('P')):
            game.paused = not game.paused

        if not game.paused:
            if key == curses.KEY_LEFT:
                game.move(-1)
            elif key == curses.KEY_RIGHT:
                game.move(1)
            elif key == curses.KEY_UP:
                game.rotate()
            elif key == curses.KEY_DOWN:
                game.soft_drop()
                last_fall = now
            elif key == ord(' '):
                game.hard_drop()
                last_fall = now

            # Gravity
            if now - last_fall >= game.gravity_interval():
                game.soft_drop()
                last_fall = now

        draw(stdscr, game)
        time.sleep(0.016)   # ~60 fps cap


if __name__ == '__main__':
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass