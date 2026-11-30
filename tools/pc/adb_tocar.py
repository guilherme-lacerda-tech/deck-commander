"""Toca num elemento da tela do Android pelo texto (uiautomator). Uso: tocar.py <serial> <texto> [<texto>...]"""
import re
import subprocess
import sys
import time

D = sys.argv[1]
for alvo in sys.argv[2:]:
    for _ in range(8):
        x = subprocess.run(["adb", "-s", D, "exec-out", "uiautomator dump /dev/tty"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace").stdout
        m = re.search(rf'text="{re.escape(alvo)}"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x)
        if m:
            a, b, c, d = map(int, m.groups())
            subprocess.run(["adb", "-s", D, "shell", f"input tap {(a + c) // 2} {(b + d) // 2}"])
            print("tocou:", alvo)
            time.sleep(2.5)
            break
        time.sleep(1.5)
    else:
        print("não achei:", alvo)
        sys.exit(1)
