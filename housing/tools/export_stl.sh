#!/bin/bash
# Export every printable part in its print orientation (raw), then bed-place + check in Python.
cd "$(dirname "$0")/.."
mkdir -p /tmp/raw stl
for p in body front_bezel back_plate display_ring deck_tray button_plunger button_cap stand; do
  openscad -o /tmp/raw/$p.stl -D "part=\"$p\"" housing.scad > /tmp/raw/$p.log 2>&1 &
done; wait
