cd "$(dirname "$0")/.."; OUT=${OUT:-/tmp/g}; mkdir -p $OUT
for g in body bezel plate tray ring plunger cap stand e_disp e_glass e_tab e_esp e_espmod e_amp e_ampterm e_mic e_sw e_spk e_spkmag; do
  ( openscad -o $OUT/$g.stl -D 'part="group"' -D "grp=\"$g\"" $@ housing.scad > $OUT/$g.log 2>&1 ) &
done; wait
