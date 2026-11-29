"""adb install no HyperOS: o sistema mostra um aviso de confirmação; este script toca no botão de instalar."""
import re
import subprocess
import sys
import threading
import time

D, apk = sys.argv[1], sys.argv[2]
res = {}


def instalar():
    r = subprocess.run(["adb", "-s", D, "install", "-r", apk], capture_output=True, text=True, timeout=180)
    res["saida"] = (r.stdout + r.stderr).strip().splitlines()[-1:]


subprocess.run(["adb", "-s", D, "shell", "input keyevent KEYCODE_WAKEUP"])
t = threading.Thread(target=instalar)
t.start()
for _ in range(60):
    if not t.is_alive():
        break
    x = subprocess.run(["adb", "-s", D, "exec-out", "uiautomator dump /dev/tty"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace").stdout
    m = re.search(r'text="(Instalar|Continuar instalação|Continuar|Permitir|Install)"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', x)
    if m:
        x1, y1, x2, y2 = map(int, m.groups()[1:])
        subprocess.run(["adb", "-s", D, "shell", f"input tap {(x1 + x2) // 2} {(y1 + y2) // 2}"])
        print("toquei em:", m.group(1))
        time.sleep(2)
    time.sleep(0.7)
t.join()
print(apk.rsplit("/", 1)[-1], "->", res.get("saida"))
