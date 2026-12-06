#!/bin/bash
# Rebuild everything: STLs, preview renders. Needs: openscad, xvfb-run, python venv with trimesh/pyvista/manifold3d.
cd "$(dirname "$0")/.."
PY=.venv/bin/python
tools/export_stl.sh && $PY tools/postprocess_stl.py
OUT=/tmp/g      bash tools/export_groups.sh
OUT=/tmp/g_side bash tools/export_groups.sh -D 'sect="side"'
OUT=/tmp/g_top  bash tools/export_groups.sh -D 'sect="top"'
mkdir -p png
for v in hero back exploded section_side section_top; do
  xvfb-run -a -s "-screen 0 2000x1500x24" $PY tools/render.py $v png/raw_$v.png
done
