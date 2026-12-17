# -*- coding: utf-8 -*-
# Caro Master v1.0 - Ung dung choi co Caro (Gomoku) cho Windows
# Che do: Nguoi choi vs May | 2 nguoi choi
# Do kho: Amateur / Pro / World Class
# Ban choi: tuy chinh 3x3 -> 30x30, so o thang 3 -> 10
# Chay: python caro.py  (Python 3.8+, Tkinter co san)

import random
import time
import tkinter as tk
from tkinter import ttk, messagebox

APP_TITLE = "Caro Master v1.0"
EMPTY, HUMAN, AI_PLAYER = 0, 1, 2          # X = nguoi choi (di truoc), O = may
PLAYER_MARK = {1: "X", 2: "O"}
DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))   # ngang, doc, 2 cheo
DIFFICULTIES = ("Amateur", "Pro", "World Class")
MODES = ("Người chơi vs Máy", "2 người chơi")
WIN_SCORE = 10 ** 9


# =====================================================================
#  LOI TRO CHOAI
# =====================================================================
class GameState:
    # Trang thai ban choi: luu nuoc di, kiem tra thang/hoa.

    def __init__(self, width, height, win_len):
        self.width, self.height, self.win_len = width, height, win_len
        self.board = [[EMPTY] * width for _ in range(height)]
        self.history = []          # [(r, c, player), ...]
        self.moves = 0

    def reset(self):
        self.board = [[EMPTY] * self.width for _ in range(self.height)]
        self.history = []
        self.moves = 0

    def inside(self, r, c):
        return 0 <= r < self.height and 0 <= c < self.width

    def place(self, r, c, p):
        self.board[r][c] = p
        self.history.append((r, c, p))
        self.moves += 1

    def undo(self):
        if not self.history:
            return None
        r, c, p = self.history.pop()
        self.board[r][c] = EMPTY
        self.moves -= 1
        return (r, c, p)

    def full(self):
        return self.moves >= self.width * self.height

    def win_line(self, r, c):
        # Tra ve danh sach o thang di qua (r,c), hoac None.
        p = self.board[r][c]
        if p == EMPTY:
            return None
        for dr, dc in DIRECTIONS:
            line = [(r, c)]
            rr, cc = r + dr, c + dc
            while self.inside(rr, cc) and self.board[rr][cc] == p:
                line.append((rr, cc)); rr += dr; cc += dc
            rr, cc = r - dr, c - dc
            while self.inside(rr, cc) and self.board[rr][cc] == p:
                line.insert(0, (rr, cc)); rr -= dr; cc -= dc
            if len(line) >= self.win_len:
                return line
        return None


# =====================================================================
#  AI - 3 MUC DO KHO
# =====================================================================
class CaroAI:
    # Amateur     : di ngu nhien gan quan dich, thoang khi di hoan toan ngu nhien.
    # Pro         : cham diem 1 nuoc di theo mau hang (tan cong + phong ngu).
    # World Class : minimax Alpha-Beta (do sau 3-6 tuy kich thuoc ban).

    def __init__(self, state, difficulty, ai_player):
        self.state = state
        self.difficulty = difficulty
        self.ai = ai_player
        self.opp = 3 - ai_player
        self.deadline = 0.0

    def _empties(self):
        return [(r, c) for r in range(self.state.height)
                       for c in range(self.state.width)
                       if self.state.board[r][c] == EMPTY]

    def _weight(self, count, open_ends):
        # Trong so cua mot chuoi gom count quan cung mau.
        if count >= self.state.win_len:
            return WIN_SCORE
        base = [0, 1, 8, 64, 512, 4096, 32768]
        v = base[min(count, len(base) - 1)]
        if open_ends == 0:
            v //= 4                 # chuoi bi khoa hai dau
        elif open_ends == 2:
            v *= 2
        return v

    def _eval_cell(self, r, c, p):
        # Diem neu quan co p duoc dat vao o trong (r,c).
        board = self.state.board
        total = 0
        for dr, dc in DIRECTIONS:
            count, open_ends = 1, 0
            for sign in (1, -1):
                rr, cc = r + sign * dr, c + sign * dc
                while self.state.inside(rr, cc) and board[rr][cc] == p:
                    count += 1; rr += sign * dr; cc += sign * dc
                if self.state.inside(rr, cc) and board[rr][cc] == EMPTY:
                    open_ends += 1
            total += self._weight(count, open_ends)
        return total

    def _eval_board(self):
        # Diem ca ban tu goc nhin cua AI (dung khi cat tim kiem).
        board = self.state.board
        s_ai = s_opp = 0
        for r in range(self.state.height):
            for c in range(self.state.width):
                p = board[r][c]
                if p == EMPTY:
                    continue
                for dr, dc in DIRECTIONS:
                    pr, pc = r - dr, c - dc
                    if self.state.inside(pr, pc) and board[pr][pc] == p:
                        continue                       # khong phai dau chuoi
                    count, open_ends = 0, 0
                    rr, cc = r, c
                    while self.state.inside(rr, cc) and board[rr][cc] == p:
                        count += 1; rr += dr; cc += dc
                    if self.state.inside(rr, cc) and board[rr][cc] == EMPTY:
                        open_ends += 1
                    rr, cc = r - dr, c - dc
                    while self.state.inside(rr, cc) and board[rr][cc] == p:
                        rr -= dr; cc -= dc
                    if self.state.inside(rr, cc) and board[rr][cc] == EMPTY:
                        open_ends += 1
                    val = self._weight(count, open_ends)
                    if p == self.ai:
                        s_ai += val
                    else:
                        s_opp += val
        return s_ai - s_opp

    def _candidates(self, player, limit=None, radius=2):
        # Danh sach o trong hop le (gan quan da danh), uu tien theo diem.
        empties = self._empties()
        if not empties:
            return []
        total = self.state.width * self.state.height
        if total <= 64:                        # ban nho: xet tat ca
            cands = empties
        else:
            near = set()
            for r in range(self.state.height):
                for c in range(self.state.width):
                    if self.state.board[r][c] != EMPTY:
                        for dr in range(-radius, radius + 1):
                            for dc in range(-radius, radius + 1):
                                nr, nc = r + dr, c + dc
                                if self.state.inside(nr, nc) and \
                                   self.state.board[nr][nc] == EMPTY:
                                    near.add((nr, nc))
            cands = list(near) or empties
        scored = sorted(cands,
                       key=lambda rc: self._eval_cell(rc[0], rc[1], player),
                       reverse=True)
        return scored[:limit] if limit else scored

    def _center(self):
        return (self.state.height // 2, self.state.width // 2)

    def best_move(self):
        empties = self._empties()
        if not empties:
            return None
        if len(self.state.history) == 0:        # nuoc dau tren ban trong
            return self._center()
        if self.difficulty == "Amateur":
            return self._amateur()
        if self.difficulty == "Pro":
            return self._pro()
        return self._world_class()

    def _amateur(self):
        empties = self._empties()
        if random.random() < 0.20:               # 20% di ngu nhien hoan toan
            return random.choice(empties)
        near = set()
        for r in range(self.state.height):
            for c in range(self.state.width):
                if self.state.board[r][c] != EMPTY:
                    for dr in (-1, 0, 1):
                        for dc in (-1, 0, 1):
                            nr, nc = r + dr, c + dc
                            if self.state.inside(nr, nc) and \
                               self.state.board[nr][nc] == EMPTY:
                                near.add((nr, nc))
        return random.choice(list(near)) if near else self._center()

    def _pro(self):
        cands = self._candidates(self.ai)
        best, top = -1, []
        for (r, c) in cands:
            s = (self._eval_cell(r, c, self.ai) +
                 0.9 * self._eval_cell(r, c, self.opp) +
                 random.random() * 0.5)
            if s > best:
                best, top = s, [(r, c)]
            elif s == best:
                top.append((r, c))
        return random.choice(top)

    def _world_class(self):
        total = self.state.width * self.state.height
        if total <= 25:
            depth = 6
        elif total <= 100:
            depth = 4
        else:
            depth = 3
        limit = 12 if total <= 100 else 10
        self.deadline = time.time() + 5.0        # gioi han 5 giay/luot

        board = self.state.board
        # 1) An thang ngay neu co
        for (r, c) in self._empties():
            board[r][c] = self.ai
            win = self.state.win_line(r, c)
            board[r][c] = EMPTY
            if win:
                return (r, c)

        # 2) Tim kiem Alpha-Beta (negamax)
        cands = self._candidates(self.ai, limit=limit)
        best_move, best_score = cands[0], -WIN_SCORE * 2
        alpha = -WIN_SCORE * 2
        for (r, c) in cands:
            board[r][c] = self.ai
            if self.state.win_line(r, c):
                score = WIN_SCORE + depth          # thang cang som cang tot
            else:
                score = -self._ab(depth - 1, -WIN_SCORE * 2, -alpha, self.opp)
            board[r][c] = EMPTY
            if score > best_score:
                best_score, best_move = score, (r, c)
                if score > alpha:
                    alpha = score
            if time.time() > self.deadline:
                break
        return best_move

    def _ab(self, depth, alpha, beta, player):
        # Alpha-Beta negamax; tra ve diem tu goc nhin AI.
        if depth <= 0 or time.time() > self.deadline:
            return self._eval_board()
        board = self.state.board
        moves = self._candidates(player, limit=8 if self.state.width * self.state.height > 100 else 12)
        if not moves:
            return 0
        best = -WIN_SCORE * 2
        for (r, c) in moves:
            board[r][c] = player
            if self.state.win_line(r, c):
                score = WIN_SCORE + depth
            else:
                score = -self._ab(depth - 1, -beta, -alpha, 3 - player)
            board[r][c] = EMPTY
            if score > best:
                best = score
                if score > alpha:
                    alpha = score
            if alpha >= beta:
                break
        return best


# =====================================================================
#  GIAO DIEN (Tkinter)
# =====================================================================
class CaroApp(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.configure(bg="#eceff1")

        self.mode = MODES[0]
        self.difficulty = DIFFICULTIES[0]
        self.width, self.height, self.win_len = 15, 15, 5
        self.state = GameState(self.width, self.height, self.win_len)
        self.ai = CaroAI(self.state, self.difficulty, AI_PLAYER)
        self.turn = HUMAN
        self.game_over = False
        self.ai_thinking = False
        self.scores = {1: 0, 2: 0, 0: 0}       # X thang / O thang / Hoa
        self.buttons = []

        self._build_menu()
        self._build_status()
        self._build_board()
        self._center_window(760, 700)
        self._update_status("Chơi mới! Lượt của X (bạn).")

    def _build_menu(self):
        m = tk.Menu(self)
        game = tk.Menu(m, tearoff=0)
        game.add_command(label="Ván mới...            Ctrl+N", command=self.open_new_game_dialog)
        game.add_command(label="Chơi lại cùng cấu hình  Ctrl+R", command=self.restart)
        game.add_separator()
        game.add_command(label="Hoàn tác               Ctrl+Z", command=self.undo)
        game.add_separator()
        game.add_command(label="Thoát", command=self.destroy)
        m.add_cascade(label="Trò chơi", menu=game)

        helpm = tk.Menu(m, tearoff=0)
        helpm.add_command(label="Hướng dẫn nhanh", command=self.show_help)
        helpm.add_command(label="Giới thiệu", command=self.show_about)
        m.add_cascade(label="Trợ giúp", menu=helpm)
        self.config(menu=m)

        self.bind("<Control-n>", lambda e: self.open_new_game_dialog())
        self.bind("<Control-r>", lambda e: self.restart())
        self.bind("<Control-z>", lambda e: self.undo())

    def _build_status(self):
        bar = tk.Frame(self, bg="#37474f")
        bar.pack(fill="x", side="top")
        self.status = tk.Label(bar, text="", fg="white", bg="#37474f",
                               font=("Segoe UI", 10, "bold"), anchor="w", padx=10)
        self.status.pack(side="left", fill="x", expand=True)
        self.score_lbl = tk.Label(bar, text="", fg="#ffd54f", bg="#37474f",
                                  font=("Segoe UI", 10, "bold"), anchor="e", padx=10)
        self.score_lbl.pack(side="right")
        self._update_score()

    def _update_score(self):
        self.score_lbl.config(text=f"X: {self.scores[1]}  |  O: {self.scores[2]}  |  Hòa: {self.scores[0]}")

    def _update_status(self, text=""):
        self.status.config(text=text)

    def _build_board(self):
        if hasattr(self, "grid_frame"):
            self.grid_frame.destroy()
        n = max(self.width, self.height)
        size = max(16, min(44, 680 // n))
        self.grid_frame = tk.Frame(self, bg="#eceff1")
        self.grid_frame.pack(padx=8, pady=8)
        self.buttons = []
        for r in range(self.height):
            row = []
            for c in range(self.width):
                b = tk.Button(self.grid_frame, text="", bd=1, relief="solid",
                              font=("Segoe UI", max(9, size - 8), "bold"),
                              width=2, height=1, padx=0, pady=0,
                              bg="#fafafa", activebackground="#e0e0e0",
                              command=lambda rr=r, cc=c: self._on_click(rr, cc))
                b.grid(row=r, column=c, padx=0, pady=0)
                row.append(b)
            self.buttons.append(row)

    def _set_cell_text(self, r, c):
        p = self.state.board[r][c]
        btn = self.buttons[r][c]
        btn.config(text=PLAYER_MARK.get(p, ""))
        if p == HUMAN:
            btn.config(fg="#1565c0")
        elif p == AI_PLAYER:
            btn.config(fg="#c62828")
        else:
            btn.config(fg="black")
        btn.config(bg="#e3f2fd" if (r + c) % 2 else "#fafafa")

    def _on_click(self, r, c):
        if self.game_over or self.ai_thinking:
            return
        if self.state.board[r][c] != EMPTY:
            return
        self._make_move(r, c, self.turn)

    def _make_move(self, r, c, p):
        self.state.place(r, c, p)
        self._set_cell_text(r, c)
        line = self.state.win_line(r, c)
        if line:
            self._end_game(winner=p, line=line)
            return
        if self.state.full():
            self._end_game(winner=0, line=None)
            return
        self.turn = 3 - self.turn
        self._update_status(f"Lượt của: {PLAYER_MARK[self.turn]}")
        if self.mode == MODES[0] and self.turn == AI_PLAYER:
            self._schedule_ai()

    def _schedule_ai(self):
        self.ai_thinking = True
        self._update_status("Máy đang suy nghĩ...")
        self.update_idletasks()
        self.after(30, self._ai_move)

    def _ai_move(self):
        r, c = self.ai.best_move()
        self.ai_thinking = False
        if (r, c) is not None:
            self._make_move(r, c, AI_PLAYER)

    def _end_game(self, winner, line):
        self.game_over = True
        if line:
            for (r, c) in line:
                self.buttons[r][c].config(bg="#ffd54f")
            self.scores[winner] += 1
            who = "bạn thắng!" if (winner == HUMAN or self.mode == MODES[1]) else "máy thắng!"
            self._update_status(f"{PLAYER_MARK[winner]} thắng! {who.upper()}")
        else:
            self.scores[0] += 1
            self._update_status("Hòa! Bàn cờ đã đầy.")
        self._update_score()

    def undo(self):
        if self.ai_thinking or not self.state.history:
            return
        times = 2 if self.mode == MODES[0] else 1     # PvE hoàn tác 2 nước
        for _ in range(times):
            if self.state.undo() is None:
                break
        self.game_over = False
        self.turn = HUMAN
        for r in range(self.height):
            for c in range(self.width):
                self._set_cell_text(r, c)
        self._update_status("Đã hoàn tác. Lượt của bạn (X).")

    def restart(self):
        self.state.reset()
        self.game_over = False
        self.ai_thinking = False
        self.turn = HUMAN
        for r in range(self.height):
            for c in range(self.width):
                self._set_cell_text(r, c)
        self._update_status("Chơi lại! Lượt của X (bạn).")

    def open_new_game_dialog(self):
        dlg = tk.Toplevel(self)
        dlg.title("Ván mới")
        dlg.configure(bg="#eceff1")
        dlg.resizable(False, False)
        dlg.transient(self)
        dlg.grab_set()

        frm = tk.Frame(dlg, bg="#eceff1", padx=16, pady=12)
        frm.pack()

        tk.Label(frm, text="Chế độ chơi:", bg="#eceff1").grid(row=0, column=0, sticky="w", pady=4)
        mode_cb = ttk.Combobox(frm, values=MODES, width=24, state="readonly")
        mode_cb.set(self.mode)
        mode_cb.grid(row=0, column=1, pady=4, padx=8)

        tk.Label(frm, text="Độ khó:", bg="#eceff1").grid(row=1, column=0, sticky="w", pady=4)
        diff_cb = ttk.Combobox(frm, values=DIFFICULTIES, width=24, state="readonly")
        diff_cb.set(self.difficulty)
        diff_cb.grid(row=1, column=1, pady=4, padx=8)

        tk.Label(frm, text="Chiều rộng bàn (3-30):", bg="#eceff1").grid(row=2, column=0, sticky="w", pady=4)
        w_sp = tk.Spinbox(frm, from_=3, to=30, width=8, values=range(3, 31))
        w_sp.delete(0, "end"); w_sp.insert(0, self.width)
        w_sp.grid(row=2, column=1, sticky="w", pady=4, padx=8)

        tk.Label(frm, text="Chiều cao bàn (3-30):", bg="#eceff1").grid(row=3, column=0, sticky="w", pady=4)
        h_sp = tk.Spinbox(frm, from_=3, to=30, width=8, values=range(3, 31))
        h_sp.delete(0, "end"); h_sp.insert(0, self.height)
        h_sp.grid(row=3, column=1, sticky="w", pady=4, padx=8)

        tk.Label(frm, text="ô liên tiếp để thắng (3-10):", bg="#eceff1").grid(row=4, column=0, sticky="w", pady=4)
        wlen_sp = tk.Spinbox(frm, from_=3, to=10, width=8, values=range(3, 11))
        wlen_sp.delete(0, "end"); wlen_sp.insert(0, self.win_len)
        wlen_sp.grid(row=4, column=1, sticky="w", pady=4, padx=8)

        def on_mode(*_):
            if mode_cb.get() == MODES[0]:
                diff_cb.config(state="readonly")
            else:
                diff_cb.config(state="disabled")
        mode_cb.bind("<<ComboboxSelected>>", on_mode)
        on_mode()

        def ok():
            try:
                w = int(float(w_sp.get())); h = int(float(h_sp.get()))
                wl = int(float(wlen_sp.get()))
            except ValueError:
                messagebox.showerror("Lỗi", "Vui lòng nhập số hợp lệ.", parent=dlg)
                return
            if not (3 <= w <= 30 and 3 <= h <= 30):
                messagebox.showerror("Lỗi", "Kích thước bàn phải từ 3 đến 30.", parent=dlg)
                return
            if not (3 <= wl <= min(w, h)):
                messagebox.showerror("Lỗi", f"Số ô thắng phải từ 3 đến {min(w, h)}.", parent=dlg)
                return
            self.mode = mode_cb.get()
            self.difficulty = diff_cb.get() if self.mode == MODES[0] else DIFFICULTIES[0]
            self.width, self.height, self.win_len = w, h, wl
            self.state = GameState(w, h, wl)
            self.ai = CaroAI(self.state, self.difficulty, AI_PLAYER)
            dlg.destroy()
            self.restart()
            self._build_board()
            d = self.difficulty if self.mode == MODES[0] else "-"
            self._update_status(f"Bàn {w}x{h}, thắng khi {wl} ô liên tiếp | Chế độ: {self.mode} | Độ khó: {d}")

        btnf = tk.Frame(dlg, bg="#eceff1")
        btnf.pack(pady=8)
        tk.Button(btnf, text="Bắt đầu", width=12, command=ok).pack(side="left", padx=6)
        tk.Button(btnf, text="Hủy", width=12, command=dlg.destroy).pack(side="left", padx=6)
        self._center_window(380, 320, onto=dlg)

    def show_help(self):
        messagebox.showinfo("Hướng dẫn nhanh",
            "• Bò chuột vào ô trống để đánh quân cờ của bạn (X).\n"
            "• Mục tiêu: tạo chuỗi liên tiếp đủ số ô quy định (ngang/dọc/chéo).\n"
            "• 'Ván mới' (Ctrl+N): chọn chế độ, độ khó, kích thước bàn.\n"
            "• 'Hoàn tác' (Ctrl+Z): lui nước đi (chế độ PvE lui 2 nước).\n"
            "• Độ khó World Class dùng tìm kiếm Alpha-Beta, rất khó thắng.")

    def show_about(self):
        messagebox.showinfo("Giới thiệu",
            f"{APP_TITLE}\nỨng dụng cờ Caro viết bằng Python + Tkinter.\n"
            "Chế độ: Người vs Máy (Amateur/Pro/World Class) và 2 người chơi.\n"
            "Bàn chơi tùy chỉnh 3x3 - 30x30.")

    def _center_window(self, w, h, onto=None):
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}")


if __name__ == "__main__":
    CaroApp().mainloop()
