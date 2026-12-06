export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/1000
for g in ${JOGOS:-gow1 gow2 dmc3 sotc}; do
  rm -rf /tmp/snap_$g; mkdir -p /tmp/snap_$g
  CMD=$(sed -n "s/.*exec env \(.*\)' > .*/\1/p" ~/Applications/${g}_nativo_2x.sh | head -1)
  distrobox enter dcbuild -- bash -lc "cd ~/native/ps2-auto && exec timeout -s INT ${SEG:-100} env PS2_PCSX2GS_SNAP=/tmp/snap_$g $CMD" > ~/native-logs/teste2x_$g.log 2>&1
  sleep 2; pkill -f "build/native-$g/ps2run"
  echo "$g: $(ls /tmp/snap_$g | wc -l) fotos; $(grep -ciE 'error|erro|falhou|abort|segfault' ~/native-logs/teste2x_$g.log) linhas de erro"
done
