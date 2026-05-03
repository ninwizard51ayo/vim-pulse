import curses
import os
import pygame
import time
import math
import numpy as np

# Текстовые строки для поддержки двух языков
LOCALES = {
    "RU": {
        "title": "VIM-PULSE",
        "controls": "j/k: Навигация | ←/→: Перемотка | Space: Пауза | l: Язык (RU/EN) | q: Выход",
        "no_files": "В этой папке нет MP3 файлов!",
        "playing": "ИГРАЕТ",
        "paused": "ПАУЗА",
    },
    "ENG": {
        "title": "VIM-PULSE",
        "controls": "j/k: Navigate | ←/→: Seek | Space: Pause | l: Lang (RU/EN) | q: Quit",
        "no_files": "No MP3 files found in this directory!",
        "playing": "PLAYING",
        "paused": "PAUSED",
    }
}

class VimPulseUltra:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.files = [f for f in sorted(os.listdir('.')) if f.endswith('.mp3')]
        self.current_idx = 0
        self.playing_idx = -1
        self.is_paused = False
        self.position = 0
        self.amplitude_map = []
        self.sample_rate = 44100
        
        # Язык по умолчанию
        self.lang = "RU"
        
        pygame.mixer.init(frequency=self.sample_rate)
        
        curses.curs_set(0)
        self.stdscr.nodelay(True)
        self.stdscr.timeout(40)
        self.stdscr.keypad(True)
        
        # Настройка прозрачного фона
        curses.start_color()
        curses.use_default_colors()
        
        curses.init_pair(1, curses.COLOR_MAGENTA, -1) 
        curses.init_pair(2, curses.COLOR_CYAN, -1)    
        curses.init_pair(3, curses.COLOR_WHITE, -1)   

    def analyze_track(self, filepath):
        try:
            sound = pygame.mixer.Sound(filepath)
            raw_array = pygame.sndarray.array(sound)
            if len(raw_array.shape) > 1:
                raw_array = raw_array.mean(axis=1)
            
            window_size = int(self.sample_rate * 0.05)
            amplitudes = []
            for i in range(0, len(raw_array), window_size):
                chunk = raw_array[i : i + window_size]
                if len(chunk) == 0: break
                rms = np.sqrt(np.mean(chunk**2))
                amplitudes.append(rms / 32768.0)
            return amplitudes
        except:
            return []

    def get_current_amp(self):
        if not self.amplitude_map or self.playing_idx == -1 or self.is_paused:
            return 0
        curr_time = self.position + (pygame.mixer.music.get_pos() / 1000)
        idx = int(curr_time / 0.05)
        return self.amplitude_map[idx] if idx < len(self.amplitude_map) else 0

    def draw_expanded_pulse(self):
        h, w = self.stdscr.getmaxyx()
        if self.playing_idx == -1: return
        center_y = h - 8
        amp = self.get_current_amp() * 40
        t = time.time() * 12

        for x in range(0, w - 1):
            norm_x = (x / w) * 2 * math.pi
            wave = (math.sin(norm_x * 2 + t) * 0.5 + 
                    math.sin(norm_x * 5 - t * 1.5) * 0.3 + 
                    math.cos(norm_x * 0.5 + t * 0.5) * 0.2)
            offset = wave * amp
            y_pos = int(center_y + offset)
            try:
                if 0 < y_pos < h:
                    char = "█" if abs(offset) > 5 else "▓" if abs(offset) > 2 else "▒"
                    self.stdscr.addch(y_pos, x, char, curses.color_pair(1))
            except: pass

    def play_song(self, start_pos=0, full_reload=True):
        if self.playing_idx == -1: return
        filepath = self.files[self.playing_idx]
        if full_reload:
            self.amplitude_map = self.analyze_track(filepath)
        pygame.mixer.music.load(filepath)
        pygame.mixer.music.play(start=start_pos)
        self.position = start_pos

    def draw_interface(self):
        self.stdscr.erase()
        h, w = self.stdscr.getmaxyx()
        
        # Получаем переводы для текущего языка
        loc = LOCALES[self.lang]

        # Заголовок и подсказки
        self.stdscr.addstr(1, 2, loc["title"], curses.A_BOLD | curses.color_pair(1))
        self.stdscr.addstr(2, 2, loc["controls"], curses.color_pair(3))

        # Список песен
        for idx, song in enumerate(self.files):
            if idx + 4 >= h - 15: break
            style = curses.color_pair(3)
            prefix = "  "
            if idx == self.current_idx: style |= curses.A_REVERSE
            if idx == self.playing_idx:
                style = curses.color_pair(2) | curses.A_BOLD
                prefix = "▶ "
            self.stdscr.addstr(idx + 4, 2, f"{prefix}{song[:w-10]}", style)

        # Визуализация
        self.draw_expanded_pulse()

        # Нижний статус-бар
        if self.playing_idx != -1:
            curr = self.position + (max(0, pygame.mixer.music.get_pos()) / 1000)
            mins, secs = divmod(int(curr), 60)
            status_text = loc["paused"] if self.is_paused else loc["playing"]
            
            info = f" {status_text} | {mins:02d}:{secs:02d} | {self.files[self.playing_idx]} "
            try:
                self.stdscr.addstr(h - 2, 0, info[:w-1].ljust(w-1), curses.A_REVERSE | curses.color_pair(2))
            except: pass
            
        self.stdscr.refresh()

    def run(self):
        if not self.files:
            # Если файлов нет, выводим ошибку в зависимости от языка
            print(LOCALES[self.lang]["no_files"])
            return

        while True:
            self.draw_interface()
            key = self.stdscr.getch()
            
            if key == ord('q'): 
                break
            elif key == ord('j'): 
                self.current_idx = (self.current_idx + 1) % len(self.files)
            elif key == ord('k'): 
                self.current_idx = (self.current_idx - 1) % len(self.files)
            elif key == ord('l'): # Смена языка
                self.lang = "ENG" if self.lang == "RU" else "RU"
            elif key == ord('\n'):
                self.playing_idx = self.current_idx
                self.play_song(0, True)
                self.is_paused = False
            elif key == ord(' '):
                if self.playing_idx != -1:
                    if self.is_paused: pygame.mixer.music.unpause()
                    else: pygame.mixer.music.pause()
                    self.is_paused = not self.is_paused
            elif key == curses.KEY_RIGHT:
                if self.playing_idx != -1:
                    curr = self.position + (pygame.mixer.music.get_pos() / 1000)
                    self.play_song(curr + 10, False)
            elif key == curses.KEY_LEFT:
                if self.playing_idx != -1:
                    curr = self.position + (pygame.mixer.music.get_pos() / 1000)
                    self.play_song(max(0, curr - 10), False)

if __name__ == "__main__":
    os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = "1"
    try:
        curses.wrapper(lambda stdscr: VimPulseUltra(stdscr).run())
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        pygame.mixer.quit()
