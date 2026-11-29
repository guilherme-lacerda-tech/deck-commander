"""Roda NO DECK: controle do Deck (Steam Virtual Gamepad 28de:11ff) no Azahar, A do Deck = A do 3DS. Faz backup antes."""
import re
import shutil
import subprocess
import time
from pathlib import Path

F = Path.home() / ".var/app/org.azahar_emu.Azahar/config/azahar-emu/qt-config.ini"
if any(subprocess.run(["pgrep", "-x", n], capture_output=True).returncode == 0 for n in ("azahar", "azahar-qt", "azahar-room")):
    raise SystemExit("Azahar aberto: não mexo")
G = "guid:03000000de280000ff11000001000000,port:0"
B = lambda n: f'"button:{n},engine:sdl,{G}"'  # noqa: E731
H = lambda d: f'"direction:{d},engine:sdl,{G},hat:0"'  # noqa: E731
MAPA = {
    "button_a": B(0), "button_b": B(1), "button_x": B(2), "button_y": B(3),
    "button_l": B(4), "button_r": B(5), "button_select": B(6), "button_start": B(7), "button_home": B(10),
    "button_zl": f'"axis:2,direction:+,engine:sdl,{G},threshold:0.5"',
    "button_zr": f'"axis:5,direction:+,engine:sdl,{G},threshold:0.5"',
    "button_up": H("up"), "button_down": H("down"), "button_left": H("left"), "button_right": H("right"),
    "circle_pad": f'"axis_x:0,axis_y:1,deadzone:0.100000,engine:sdl,{G}"',
    "c_stick": f'"axis_x:3,axis_y:4,deadzone:0.100000,engine:sdl,{G}"',
}
shutil.copy2(F, F.with_name(f"qt-config.ini.antes-controle-{time.strftime('%Y%m%d-%H%M%S')}"))
s = F.read_text(encoding="utf-8")
for k, v in MAPA.items():
    chave = f"profiles\\1\\{k}"
    linha = f"{chave}={v}"
    pad = re.compile(rf"^{re.escape(chave)}=.*$", re.M)
    s = pad.sub(lambda m: linha, s, count=1) if pad.search(s) else s.replace("[Controls]\n", f"[Controls]\n{linha}\n", 1)
    s = re.sub(rf"^{re.escape(chave)}\\default=true$", lambda m, c=chave: c + "\\default=false", s, flags=re.M)
F.write_text(s, encoding="utf-8")
print("ok:", sum(1 for k in MAPA if f"profiles\\1\\{k}=" in s), "botões no controle do Deck")
