#!/usr/bin/env python3
"""
간단한 Minesweeper (지뢰찾기) 윈도우용 Python 프로그램
- tkinter를 사용한 GUI
- 좌클릭: 칸 열기
- 우클릭: 깃발 토글
- 재시작 / 난이도 선택 가능

실행:
    python minesweeper.py

작성자: 예제 코드 (한국어 주석 포함)
"""

import tkinter as tk
from tkinter import messagebox, simpledialog
import random
import time
from functools import partial

# 숫자별 글자색
NUMBER_COLORS = {
    1: "#0000FF",
    2: "#008200",
    3: "#FF0000",
    4: "#000084",
    5: "#840000",
    6: "#008284",
    7: "#000000",
    8: "#808080",
}

class Minesweeper:
    def __init__(self, master):
        self.master = master
        self.master.title("지뢰찾기 - Minesweeper")
        self.frame_top = tk.Frame(master)
        self.frame_top.pack(padx=8, pady=6, anchor="w")

        # 상태 레이블들
        self.mines_left_var = tk.StringVar()
        self.time_var = tk.StringVar()
        self.status_var = tk.StringVar()

        tk.Label(self.frame_top, textvariable=self.mines_left_var, font=("Helvetica", 12, "bold")).pack(side="left", padx=(0,10))
        tk.Label(self.frame_top, textvariable=self.time_var, font=("Helvetica", 12, "bold")).pack(side="left", padx=(0,10))
        tk.Button(self.frame_top, text="새 게임", command=self.new_game_dialog).pack(side="left", padx=5)
        tk.Button(self.frame_top, text="재시작", command=self.restart).pack(side="left", padx=5)
        tk.Label(self.frame_top, textvariable=self.status_var, font=("Helvetica", 11)).pack(side="left", padx=(10,0))

        # 기본 난이도 (rows, cols, mines)
        self.default_difficulties = {
            "초급 (9x9, 10)": (9, 9, 10),
            "중급 (16x16, 40)": (16, 16, 40),
            "고급 (16x30, 99)": (16, 30, 99),
        }

        # 게임 영역 프레임
        self.frame_board = tk.Frame(master)
        self.frame_board.pack(padx=8, pady=6)

        # 상태 초기화
        self.rows = 9
        self.cols = 9
        self.mines = 10

        self.buttons = []
        self.is_game_over = False
        self.start_time = None
        self.timer_job = None

        self.create_menu()
        self.setup_board()

    def create_menu(self):
        menubar = tk.Menu(self.master)
        game_menu = tk.Menu(menubar, tearoff=0)
        # 난이도 메뉴 추가
        diff_menu = tk.Menu(game_menu, tearoff=0)
        for name, (r, c, m) in self.default_difficulties.items():
            diff_menu.add_command(label=name, command=partial(self.set_difficulty, r, c, m))
        game_menu.add_cascade(label="난이도", menu=diff_menu)
        game_menu.add_separator()
        game_menu.add_command(label="사용자 지정...", command=self.custom_difficulty)
        game_menu.add_command(label="종료", command=self.master.quit)
        menubar.add_cascade(label="게임", menu=game_menu)
        self.master.config(menu=menubar)

    def set_difficulty(self, r, c, m):
        self.rows, self.cols, self.mines = r, c, m
        self.setup_board()

    def custom_difficulty(self):
        try:
            r = simpledialog.askinteger("행 수", "행 수를 입력하세요 (5-30):", parent=self.master, minvalue=5, maxvalue=30)
            if r is None:
                return
            c = simpledialog.askinteger("열 수", "열 수를 입력하세요 (5-60):", parent=self.master, minvalue=5, maxvalue=60)
            if c is None:
                return
            max_mines = r * c - 1
            m = simpledialog.askinteger("지뢰 수", f"지뢰 수를 입력하세요 (1-{max_mines}):", parent=self.master, minvalue=1, maxvalue=max_mines)
            if m is None:
                return
            self.rows, self.cols, self.mines = r, c, m
            self.setup_board()
        except Exception as e:
            messagebox.showerror("오류", f"입력 중 오류가 발생했습니다: {e}")

    def setup_board(self):
        # 초기화
        self.stop_timer()
        self.is_game_over = False
        self.start_time = None
        self.time_var.set("시간: 0s")
        self.status_var.set("")
        self.cells_to_reveal = self.rows * self.cols - self.mines

        # 내부 상태
        self.mined = [[False]*self.cols for _ in range(self.rows)]
        self.count = [[0]*self.cols for _ in range(self.rows)]
        self.revealed = [[False]*self.cols for _ in range(self.rows)]
        self.flagged = [[False]*self.cols for _ in range(self.rows)]

        # 버튼들 제거 및 재생성
        for widget in self.frame_board.winfo_children():
            widget.destroy()

        self.buttons = [[None]*self.cols for _ in range(self.rows)]

        # 가변 버튼 크기: 너무 큰 그리드면 작게
        btn_size = 28
        max_width = 900
        if self.cols * btn_size > max_width:
            btn_size = max(12, max_width // self.cols)

        for r in range(self.rows):
            for c in range(self.cols):
                b = tk.Button(self.frame_board, width=2, height=1, relief="raised", font=("Helvetica", 10, "bold"))
                b.grid(row=r, column=c, padx=1, pady=1)
                b.bind("<Button-1>", partial(self.on_left_click, r, c))
                b.bind("<Button-3>", partial(self.on_right_click, r, c))
                # macOS에서는 Ctrl-Button-1을 우클릭으로 사용하는 경우가 있어 보완
                b.bind("<Control-Button-1>", partial(self.on_right_click, r, c))
                self.buttons[r][c] = b

        self.mines_left_var.set(f"남은 지뢰: {self.mines}")
        self.update_clock_label()

        # 지뢰는 첫 클릭 이전에는 배치하지 않음 (첫 클릭이 안전하도록)
        self.mines_placed = False

    def place_mines(self, first_r, first_c):
        # 첫 클릭과 그 주변 8칸은 지뢰가 없어야 한다.
        forbidden = {(first_r, first_c)}
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                rr, cc = first_r + dr, first_c + dc
                if 0 <= rr < self.rows and 0 <= cc < self.cols:
                    forbidden.add((rr, cc))

        all_positions = [(r, c) for r in range(self.rows) for c in range(self.cols) if (r, c) not in forbidden]
        chosen = random.sample(all_positions, self.mines)
        for (r, c) in chosen:
            self.mined[r][c] = True

        # 인접 지뢰 수 계산
        for r in range(self.rows):
            for c in range(self.cols):
                if self.mined[r][c]:
                    self.count[r][c] = -1
                else:
                    cnt = 0
                    for dr in (-1, 0, 1):
                        for dc in (-1, 0, 1):
                            if dr == 0 and dc == 0:
                                continue
                            rr, cc = r + dr, c + dc
                            if 0 <= rr < self.rows and 0 <= cc < self.cols and self.mined[rr][cc]:
                                cnt += 1
                    self.count[r][c] = cnt

        self.mines_placed = True

    def on_left_click(self, r, c, event):
        if self.is_game_over:
            return
        if not self.mines_placed:
            self.place_mines(r, c)
            # 게임 시작 시간
            self.start_time = time.time()
            self.start_timer()

        if self.flagged[r][c] or self.revealed[r][c]:
            return

        if self.mined[r][c]:
            self.reveal_mine(r, c)
            self.game_over(False)
        else:
            self.reveal_cell(r, c)
            if self.cells_to_reveal == 0:
                self.game_over(True)

    def on_right_click(self, r, c, event):
        if self.is_game_over or self.revealed[r][c]:
            return
        # 토글 플래그
        self.flagged[r][c] = not self.flagged[r][c]
        btn = self.buttons[r][c]
        if self.flagged[r][c]:
            btn.config(text="🚩", fg="red")
        else:
            btn.config(text="", fg="black")
        mines_flagged = sum(sum(1 for v in row if v) for row in self.flagged)
        self.mines_left_var.set(f"남은 지뢰: {max(self.mines - mines_flagged, 0)}")

    def reveal_cell(self, r, c):
        if self.revealed[r][c] or self.flagged[r][c]:
            return
        self.revealed[r][c] = True
        btn = self.buttons[r][c]
        btn.config(relief="sunken", bg="#ddd")
        cnt = self.count[r][c]
        if cnt > 0:
            btn.config(text=str(cnt), fg=NUMBER_COLORS.get(cnt, "#000000"))
            self.cells_to_reveal -= 1
        else:
            # 0이면 비워서 보이게 하고 주변도 연쇄적으로 오픈
            btn.config(text="", fg="#000000")
            self.cells_to_reveal -= 1
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < self.rows and 0 <= cc < self.cols:
                        if not self.revealed[rr][cc]:
                            self.reveal_cell(rr, cc)

    def reveal_mine(self, exploded_r, exploded_c):
        # 모든 지뢰를 보여주기
        for r in range(self.rows):
            for c in range(self.cols):
                if self.mined[r][c]:
                    btn = self.buttons[r][c]
                    if r == exploded_r and c == exploded_c:
                        btn.config(text="💥", bg="red", fg="black", relief="sunken")
                    else:
                        btn.config(text="💣", fg="black", bg="#f8d7da" if not self.flagged[r][c] else "#c8f7c5")
        # 잘못 꽂은 깃발 표시
        for r in range(self.rows):
            for c in range(self.cols):
                if self.flagged[r][c] and not self.mined[r][c]:
                    btn = self.buttons[r][c]
                    btn.config(text="✖", fg="black", bg="#f2dede")

    def game_over(self, won):
        self.is_game_over = True
        self.stop_timer()
        if won:
            elapsed = int(time.time() - self.start_time) if self.start_time else 0
            self.status_var.set(f"승리! 시간: {elapsed}s")
            messagebox.showinfo("축하합니다!", f"모든 안전한 칸을 열었습니다!\n시간: {elapsed}초")
        else:
            self.status_var.set("패배! 지뢰를 밟았습니다.")
            messagebox.showinfo("게임 오버", "지뢰를 밟았습니다!")

    def restart(self):
        # 같은 설정으로 초기화
        self.setup_board()

    def update_clock_label(self):
        if self.start_time and not self.is_game_over:
            elapsed = int(time.time() - self.start_time)
            self.time_var.set(f"시간: {elapsed}s")
        else:
            self.time_var.set("시간: 0s")

    def start_timer(self):
        self.stop_timer()
        self._tick()

    def _tick(self):
        if self.is_game_over:
            return
        if self.start_time:
            elapsed = int(time.time() - self.start_time)
            self.time_var.set(f"시간: {elapsed}s")
        self.timer_job = self.master.after(1000, self._tick)

    def stop_timer(self):
        if self.timer_job is not None:
            try:
                self.master.after_cancel(self.timer_job)
            except Exception:
                pass
            self.timer_job = None

def main():
    root = tk.Tk()
    app = Minesweeper(root)
    root.resizable(False, False)
    root.mainloop()

if __name__ == "__main__":
    main()
