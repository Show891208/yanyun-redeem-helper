from datetime import datetime
import json
from pathlib import Path
import re
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk
import pyautogui
import pyperclip

from coupon_source import SITE_URL, fetch_codes
from ui_dispatch import UiDispatcher

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.12

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "redeem_data"
SHOT_DIR = DATA_DIR / "screenshots"
CONFIG_PATH = DATA_DIR / "config.json"
HISTORY_PATH = DATA_DIR / "history.json"

DATA_DIR.mkdir(exist_ok=True)
SHOT_DIR.mkdir(exist_ok=True)

BG = "#111619"
CARD = "#182024"
CARD_ALT = "#202A2F"
BORDER = "#2C3940"
TEXT = "#E9EEF0"
MUTED = "#8FA0A8"
GOLD = "#F2C14E"
GOLD_DARK = "#1A1508"
GREEN = "#3CC47C"
GREEN_BG = "#14291F"
RED = "#E06C75"

CODE_PATTERN = re.compile(r"\b[A-Z0-9]{6,20}\b")


def load_json(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def extract_codes(text):
    found = []
    seen = set()
    for token in CODE_PATTERN.findall(text.upper()):
        if token.isdigit() or token in seen:
            continue
        seen.add(token)
        found.append(token)
    return found


class RedeemHelperApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("RedeemHelper 本機版 - 兌換碼自動兌換")
        self.geometry("460x760")
        self.minsize(420, 660)
        self.configure(bg=BG)
        self.ui = UiDispatcher(self)

        self.config_data = load_json(
            CONFIG_PATH,
            {
                "input_pos": None,
                "submit_pos": None,
                "third_pos": None,
                "wait_seconds": 1.6,
                "dismiss_esc": False,
                "take_screenshot": True,
            },
        )
        self.items = load_json(HISTORY_PATH, [])
        self.running = False
        self.stop_flag = False

        self.build_ui()
        self.refresh_status_text()
        self.render_list()

    def build_ui(self):
        header = tk.Frame(self, bg=BG, padx=16, pady=12)
        header.pack(fill="x")

        badge = tk.Label(
            header,
            text="兌",
            bg="#D95338",
            fg="#FFFFFF",
            font=("Microsoft JhengHei UI", 13, "bold"),
            width=2,
            pady=3,
        )
        badge.pack(side="left")

        title_box = tk.Frame(header, bg=BG, padx=10)
        title_box.pack(side="left", fill="x", expand=True)
        tk.Label(
            title_box,
            text="兌換碼 自動兌換",
            bg=BG,
            fg=TEXT,
            font=("Microsoft JhengHei UI", 13, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            title_box,
            text="燕雲十六聲 · 本機腳本版",
            bg=BG,
            fg=MUTED,
            font=("Microsoft JhengHei UI", 9),
            anchor="w",
        ).pack(fill="x")

        tk.Button(
            header,
            text="設定",
            command=self.open_settings,
            bg=CARD_ALT,
            fg=TEXT,
            activebackground=BORDER,
            activeforeground=TEXT,
            relief="flat",
            padx=12,
            pady=5,
            font=("Microsoft JhengHei UI", 9, "bold"),
            cursor="hand2",
        ).pack(side="right")

        self.banner = tk.Frame(
            self,
            bg=GREEN_BG,
            highlightbackground=GREEN,
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        self.banner.pack(fill="x", padx=16, pady=(0, 10))
        self.banner_title = tk.Label(
            self.banner,
            text="準備就緒",
            bg=GREEN_BG,
            fg=GREEN,
            font=("Microsoft JhengHei UI", 10, "bold"),
            anchor="w",
        )
        self.banner_title.pack(fill="x")
        self.banner_sub = tk.Label(
            self.banner,
            text="流程：1.點 >> 開視窗 → 2.點輸入框貼上序號 → 3.點 Space 確認，滑鼠移左上角可緊急停止。",
            bg=GREEN_BG,
            fg=TEXT,
            font=("Microsoft JhengHei UI", 8),
            anchor="w",
            wraplength=390,
            justify="left",
        )
        self.banner_sub.pack(fill="x", pady=(2, 0))

        action_card = tk.Frame(
            self,
            bg=CARD,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=14,
            pady=14,
        )
        action_card.pack(fill="x", padx=16, pady=(0, 10))

        self.summary_label = tk.Label(
            action_card,
            text="| 清單狀態",
            bg=CARD,
            fg=TEXT,
            font=("Microsoft JhengHei UI", 11, "bold"),
            anchor="w",
        )
        self.summary_label.pack(fill="x")
        tk.Label(
            action_card,
            text="從剪貼簿自動抓出英數序號，結果截圖會存到 redeem_data/screenshots。",
            bg=CARD,
            fg=MUTED,
            font=("Microsoft JhengHei UI", 8),
            anchor="w",
            wraplength=390,
            justify="left",
        ).pack(fill="x", pady=(2, 10))

        tk.Button(
            action_card,
            text="從剪貼簿貼上",
            command=self.paste_from_clipboard,
            bg=GOLD,
            fg=GOLD_DARK,
            activebackground="#FFD166",
            activeforeground=GOLD_DARK,
            relief="flat",
            pady=9,
            font=("Microsoft JhengHei UI", 10, "bold"),
            cursor="hand2",
        ).pack(fill="x", pady=(0, 10))

        self.fetch_btn = tk.Button(
            action_card,
            text="從網站抓取",
            command=self.fetch_from_site,
            bg=CARD_ALT,
            fg=TEXT,
            activebackground=BORDER,
            activeforeground=TEXT,
            relief="flat",
            pady=7,
            font=("Microsoft JhengHei UI", 9, "bold"),
            cursor="hand2",
        )
        self.fetch_btn.pack(fill="x", pady=(0, 10))

        manual_row = tk.Frame(action_card, bg=CARD)
        manual_row.pack(fill="x", pady=(0, 10))
        tk.Label(
            manual_row,
            text="手動加入",
            bg=CARD,
            fg=MUTED,
            font=("Microsoft JhengHei UI", 9),
        ).pack(side="left", padx=(0, 8))

        self.manual_entry = tk.Entry(
            manual_row,
            bg=BG,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            highlightbackground=BORDER,
            highlightthickness=1,
            font=("Consolas", 10),
        )
        self.manual_entry.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 8))
        self.manual_entry.bind("<Return>", lambda e: self.add_manual())

        tk.Button(
            manual_row,
            text="加入",
            command=self.add_manual,
            bg=CARD_ALT,
            fg=TEXT,
            activebackground=BORDER,
            activeforeground=TEXT,
            relief="flat",
            padx=12,
            pady=5,
            font=("Microsoft JhengHei UI", 9),
            cursor="hand2",
        ).pack(side="right")

        calib_row = tk.Frame(action_card, bg=CARD)
        calib_row.pack(fill="x")

        tk.Button(
            calib_row,
            text="校準位置",
            command=self.start_calibration,
            bg=CARD_ALT,
            fg=TEXT,
            activebackground=BORDER,
            activeforeground=TEXT,
            relief="flat",
            padx=12,
            pady=6,
            font=("Microsoft JhengHei UI", 9),
            cursor="hand2",
        ).pack(side="left")

        self.pos_label = tk.Label(
            calib_row,
            text="",
            bg=CARD,
            fg=MUTED,
            font=("Microsoft JhengHei UI", 8),
            anchor="w",
            padx=8,
        )
        self.pos_label.pack(side="left", fill="x", expand=True)

        self.run_btn = tk.Button(
            calib_row,
            text="開始",
            command=self.toggle_run,
            bg=GREEN,
            fg="#0B1912",
            activebackground="#55D993",
            relief="flat",
            padx=14,
            pady=6,
            font=("Microsoft JhengHei UI", 9, "bold"),
            cursor="hand2",
        )
        self.run_btn.pack(side="right")

        list_card = tk.Frame(
            self,
            bg=CARD,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=14,
            pady=12,
        )
        list_card.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        list_header = tk.Frame(list_card, bg=CARD)
        list_header.pack(fill="x", pady=(0, 8))
        tk.Label(
            list_header,
            text="| 清單",
            bg=CARD,
            fg=TEXT,
            font=("Microsoft JhengHei UI", 11, "bold"),
        ).pack(side="left")
        self.count_label = tk.Label(
            list_header,
            text="0",
            bg=CARD,
            fg=GREEN,
            font=("Consolas", 10, "bold"),
        )
        self.count_label.pack(side="right")

        canvas_wrap = tk.Frame(list_card, bg=CARD)
        canvas_wrap.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(canvas_wrap, bg=CARD, highlightthickness=0)
        scrollbar = ttk.Scrollbar(canvas_wrap, orient="vertical", command=self.canvas.yview)
        self.list_inner = tk.Frame(self.canvas, bg=CARD)
        self.list_inner.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas.create_window((0, 0), window=self.list_inner, anchor="nw", width=385)
        self.canvas.configure(yscrollcommand=scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        footer = tk.Frame(list_card, bg=CARD, pady=8)
        footer.pack(fill="x")
        tk.Button(
            footer,
            text="複製未處理",
            command=self.copy_pending,
            bg=CARD_ALT,
            fg=TEXT,
            activebackground=BORDER,
            activeforeground=TEXT,
            relief="flat",
            padx=10,
            pady=6,
            font=("Microsoft JhengHei UI", 9),
            cursor="hand2",
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            footer,
            text="匯出已處理",
            command=self.export_done,
            bg=CARD_ALT,
            fg=TEXT,
            activebackground=BORDER,
            activeforeground=TEXT,
            relief="flat",
            padx=10,
            pady=6,
            font=("Microsoft JhengHei UI", 9),
            cursor="hand2",
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            footer,
            text="清空",
            command=self.clear_all,
            bg=CARD_ALT,
            fg=RED,
            activebackground=BORDER,
            activeforeground=RED,
            relief="flat",
            padx=10,
            pady=6,
            font=("Microsoft JhengHei UI", 9),
            cursor="hand2",
        ).pack(side="right")

    def add_codes(self, new_codes):
        existing = {item["code"] for item in self.items}
        added = 0
        for code in new_codes:
            clean = code.strip().upper()
            if not clean or clean in existing:
                continue
            existing.add(clean)
            self.items.insert(
                0,
                {"code": clean, "status": "pending", "note": "待處理", "time": ""},
            )
            added += 1
        save_json(HISTORY_PATH, self.items)
        self.refresh_status_text()
        self.render_list()
        return added

    def paste_from_clipboard(self):
        raw = pyperclip.paste() or ""
        codes = extract_codes(raw)
        if not codes:
            self.set_banner("剪貼簿裡沒找到序號", "請確認複製內容包含 6~20 碼英數序號。")
            return
        added = self.add_codes(codes)
        self.set_banner(f"已加入 {added} 筆新序號", f"剪貼簿共辨識到 {len(codes)} 筆。")

    def fetch_from_site(self):
        self.fetch_btn.configure(state="disabled")
        self.set_banner("正在抓取網站兌換碼…", SITE_URL)

        def worker():
            try:
                codes = fetch_codes()
            except (OSError, ValueError) as exc:
                message = str(exc)
                self.ui.call(lambda: self.finish_fetch(None, message))
                return
            self.ui.call(lambda: self.finish_fetch(codes, None))

        threading.Thread(target=worker, daemon=True).start()

    def finish_fetch(self, codes, error):
        self.fetch_btn.configure(state="normal")
        if error:
            self.set_banner("網站抓取失敗", error)
            return
        added = self.add_codes(codes)
        self.set_banner(f"網站共 {len(codes)} 筆，新加入 {added} 筆", f"目前清單共 {len(self.items)} 筆。")

    def add_manual(self):
        raw = self.manual_entry.get().strip()
        if not raw:
            return
        codes = extract_codes(raw) or [raw.upper()]
        added = self.add_codes(codes)
        self.manual_entry.delete(0, "end")
        self.set_banner(f"手動加入 {added} 筆", f"目前清單共 {len(self.items)} 筆。")

    def remove_item(self, code):
        self.items = [it for it in self.items if it["code"] != code]
        save_json(HISTORY_PATH, self.items)
        self.refresh_status_text()
        self.render_list()

    def start_calibration(self):
        if self.running:
            return

        def worker():
            self.set_banner_async("校準第 1 步（3 秒）", "請把滑鼠停在【1. 兌換碼 >> 按鈕】上不要動...")
            time.sleep(3)
            p1 = pyautogui.position()
            self.config_data["input_pos"] = [p1.x, p1.y]

            self.set_banner_async("校準第 2 步（3 秒）", "請把滑鼠停在【2. 請少俠輸入兌換碼框】上不要動...")
            time.sleep(3)
            p2 = pyautogui.position()
            self.config_data["submit_pos"] = [p2.x, p2.y]

            self.set_banner_async("校準第 3 步（3 秒）", "請把滑鼠停在【3. Space 確認按鈕】上不要動...")
            time.sleep(3)
            p3 = pyautogui.position()
            self.config_data["third_pos"] = [p3.x, p3.y]

            save_json(CONFIG_PATH, self.config_data)
            self.ui.call(self.refresh_status_text)
            self.set_banner_async(
                "座標校準完成",
                f"1:({p1.x},{p1.y}) 2:({p2.x},{p2.y}) 3:({p3.x},{p3.y}) 已儲存。",
            )

        threading.Thread(target=worker, daemon=True).start()

    def toggle_run(self):
        if self.running:
            self.stop_flag = True
            self.set_banner("正在停止...", "完成目前這筆後就會暫停。")
            return

        if (
            not self.config_data.get("input_pos")
            or not self.config_data.get("submit_pos")
            or not self.config_data.get("third_pos")
        ):
            messagebox.showwarning("尚未校準", "請先點「校準位置」依序記錄 3 個位置。")
            return

        pending = [it for it in self.items if it["status"] == "pending"]
        if not pending:
            self.set_banner("清單都處理過了", "對照截圖資料夾確認結果，或貼上新的兌換碼。")
            return

        self.running = True
        self.stop_flag = False
        self.run_btn.configure(text="停止", bg=RED, fg="#FFFFFF")
        threading.Thread(target=self.run_worker, args=(pending,), daemon=True).start()

    def run_worker(self, pending):
        p1_x, p1_y = self.config_data["input_pos"]
        p2_x, p2_y = self.config_data["submit_pos"]
        p3_x, p3_y = self.config_data["third_pos"]
        wait_s = float(self.config_data.get("wait_seconds", 1.6))
        use_esc = bool(self.config_data.get("dismiss_esc", False))
        take_shot = bool(self.config_data.get("take_screenshot", True))

        done_count = 0
        fail_count = 0

        try:
            for sec in (3, 2, 1):
                if self.stop_flag:
                    break
                self.set_banner_async(f"{sec} 秒後開始執行", "滑鼠快速移到螢幕左上角可立即中斷。")
                time.sleep(1)

            for item in pending:
                if self.stop_flag:
                    break
                code = item["code"]
                self.set_banner_async(f"處理中：{code}", f"已完成 {done_count} / {len(pending)}")

                pyperclip.copy(code)
                pyautogui.click(p1_x, p1_y)
                time.sleep(0.5)

                pyautogui.click(p2_x, p2_y)
                time.sleep(0.15)
                pyautogui.click(p2_x, p2_y)
                time.sleep(0.15)
                pyautogui.keyDown("ctrl")
                time.sleep(0.08)
                pyautogui.press("a")
                time.sleep(0.06)
                pyautogui.keyUp("ctrl")
                pyautogui.press("backspace")
                time.sleep(0.08)
                pyautogui.keyDown("ctrl")
                time.sleep(0.08)
                pyautogui.press("v")
                time.sleep(0.08)
                pyautogui.keyUp("ctrl")
                time.sleep(0.2)

                pyautogui.click(p3_x, p3_y)
                time.sleep(wait_s)

                stamp = datetime.now().strftime("%m-%d %H:%M")
                if take_shot:
                    shot_name = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + code + ".png"
                    pyautogui.screenshot(str(SHOT_DIR / shot_name))

                if use_esc:
                    pyautogui.press("esc")
                    time.sleep(0.35)

                item["status"] = "done"
                item["time"] = stamp
                item["note"] = "已依序點擊 1->2(貼上)->3"
                done_count += 1
                save_json(HISTORY_PATH, self.items)
                self.ui.call(self.render_list)
                self.ui.call(self.refresh_status_text)

        except pyautogui.FailSafeException:
            fail_count += 1
            self.set_banner_async("已觸發緊急停止", "偵測到滑鼠移至螢幕左上角。")
        except Exception as exc:
            fail_count += 1
            self.set_banner_async("執行中斷", str(exc))
        finally:
            self.running = False
            self.ui.call(lambda: self.run_btn.configure(text="開始", bg=GREEN, fg="#0B1912"))
            if fail_count == 0:
                self.set_banner_async(
                    f"全部處理完成，共 {done_count} 筆",
                    f"已處理 {done_count}、中斷 {fail_count}。請對照截圖資料夾確認。",
                )

    def copy_pending(self):
        pending_codes = [it["code"] for it in self.items if it["status"] == "pending"]
        if not pending_codes:
            self.set_banner("沒有未處理序號", "清單中所有序號都已執行過。")
            return
        pyperclip.copy("\n".join(pending_codes))
        self.set_banner("已複製未處理清單", f"共 {len(pending_codes)} 筆放到剪貼簿。")

    def export_done(self):
        done_items = [it for it in self.items if it["status"] == "done"]
        if not done_items:
            self.set_banner("沒有已處理紀錄", "尚未完成任何序號。")
            return
        file_name = "done_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".txt"
        out_path = DATA_DIR / file_name
        lines = [it["code"] + "\t" + it["time"] + "\t" + it["note"] for it in done_items]
        out_path.write_text("\n".join(lines), encoding="utf-8")
        self.set_banner("已匯出紀錄", "檔案位置：" + out_path.name)

    def clear_all(self):
        if self.running or not self.items:
            return
        if messagebox.askyesno("確認清空", "確定要清空清單內所有序號紀錄嗎？"):
            self.items.clear()
            save_json(HISTORY_PATH, self.items)
            self.refresh_status_text()
            self.render_list()

    def open_settings(self):
        win = tk.Toplevel(self)
        win.title("設定")
        win.geometry("320x220")
        win.configure(bg=CARD)
        win.transient(self)
        win.grab_set()

        tk.Label(win, text="送出後等待秒數", bg=CARD, fg=TEXT, font=("Microsoft JhengHei UI", 9)).pack(
            anchor="w", padx=16, pady=(16, 4)
        )
        wait_var = tk.StringVar(value=str(self.config_data.get("wait_seconds", 1.6)))
        tk.Entry(win, textvariable=wait_var, bg=BG, fg=TEXT, insertbackground=TEXT, relief="flat").pack(
            fill="x", padx=16, ipady=4
        )

        esc_var = tk.BooleanVar(value=bool(self.config_data.get("dismiss_esc", False)))
        tk.Checkbutton(
            win,
            text="送出後按 Esc 關閉彈窗",
            variable=esc_var,
            bg=CARD,
            fg=TEXT,
            selectcolor=BG,
            activebackground=CARD,
            activeforeground=TEXT,
        ).pack(anchor="w", padx=16, pady=(12, 4))

        shot_var = tk.BooleanVar(value=bool(self.config_data.get("take_screenshot", True)))
        tk.Checkbutton(
            win,
            text="每筆送出後自動截圖存檔",
            variable=shot_var,
            bg=CARD,
            fg=TEXT,
            selectcolor=BG,
            activebackground=CARD,
            activeforeground=TEXT,
        ).pack(anchor="w", padx=16, pady=4)

        def save():
            try:
                self.config_data["wait_seconds"] = max(0.3, float(wait_var.get()))
            except ValueError:
                messagebox.showerror("格式錯誤", "等待秒數請填數字。", parent=win)
                return
            self.config_data["dismiss_esc"] = esc_var.get()
            self.config_data["take_screenshot"] = shot_var.get()
            save_json(CONFIG_PATH, self.config_data)
            win.destroy()

        tk.Button(
            win,
            text="儲存設定",
            command=save,
            bg=GOLD,
            fg=GOLD_DARK,
            relief="flat",
            pady=6,
            font=("Microsoft JhengHei UI", 9, "bold"),
        ).pack(fill="x", padx=16, pady=(14, 0))

    def set_banner(self, title, sub):
        self.banner_title.configure(text=title)
        self.banner_sub.configure(text=sub)

    def set_banner_async(self, title, sub):
        self.ui.call(lambda: self.set_banner(title, sub))

    def refresh_status_text(self):
        pending = sum(1 for it in self.items if it["status"] == "pending")
        done = sum(1 for it in self.items if it["status"] == "done")
        self.count_label.configure(text=f"{done} / {len(self.items)}")
        self.summary_label.configure(
            text=f"| 尚有 {pending} 筆待處理" if pending else "| 清單都處理過了"
        )
        p1 = self.config_data.get("input_pos")
        p2 = self.config_data.get("submit_pos")
        p3 = self.config_data.get("third_pos")
        if p1 and p2 and p3:
            self.pos_label.configure(text="已校準 3 個位置")
        else:
            self.pos_label.configure(text="尚未校準")

    def render_list(self):
        for child in self.list_inner.winfo_children():
            child.destroy()

        for item in self.items:
            row = tk.Frame(
                self.list_inner,
                bg=BG,
                highlightbackground=BORDER,
                highlightthickness=1,
                padx=10,
                pady=8,
            )
            row.pack(fill="x", pady=(0, 6))

            left = tk.Frame(row, bg=BG)
            left.pack(side="left", fill="x", expand=True)
            tk.Label(
                left,
                text=item["code"],
                bg=BG,
                fg=TEXT,
                font=("Consolas", 10, "bold"),
                anchor="w",
            ).pack(fill="x")
            sub = (item["time"] + "  " + item["note"]).strip()
            tk.Label(
                left,
                text=sub,
                bg=BG,
                fg=MUTED,
                font=("Microsoft JhengHei UI", 8),
                anchor="w",
            ).pack(fill="x")

            status_text = "已送出" if item["status"] == "done" else "待處理"
            status_color = GREEN if item["status"] == "done" else GOLD
            tk.Label(
                row,
                text=status_text,
                bg=BG,
                fg=status_color,
                font=("Microsoft JhengHei UI", 8, "bold"),
                padx=6,
            ).pack(side="left")

            tk.Button(
                row,
                text="X",
                command=lambda c=item["code"]: self.remove_item(c),
                bg=BG,
                fg=MUTED,
                activebackground=BG,
                activeforeground=RED,
                relief="flat",
                cursor="hand2",
            ).pack(side="right")


if __name__ == "__main__":
    app = RedeemHelperApp()
    app.mainloop()
