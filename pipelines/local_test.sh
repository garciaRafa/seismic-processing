#!/usr/bin/env bash
# Full laptop test workflow (~3–5 min): layered model with and without a free
# surface → internal format → C++ semblance → figures.
set -euo pipefail
cd "$(dirname "$0")/.."

CFG=modeling/configs/layered_test.yaml
CDP=${CDP:-120}           # x = 1500 m (model center)

echo "== 1. modeling (Devito) =="
python modeling/run_modeling.py "$CFG"
python modeling/run_modeling.py "$CFG" --set simulation.free_surface=false --set dataset=layered_nofs_test

echo "== 2. internal format =="
python adapters/devito_to_interim.py layered_fs_test --min-fold 10
python adapters/devito_to_interim.py layered_nofs_test --min-fold 10

echo "== 3. C++ build =="
cmake -S cpp -B build -DCMAKE_BUILD_TYPE=Release > /dev/null
cmake --build build -j

echo "== 4. semblance =="
for ds in layered_fs_test layered_nofs_test; do
  ./build/sp_info data/interim/$ds
  ./build/sp_semblance --in data/interim/$ds --cdp "$CDP" --vmin 1300 --vmax 3500 --dv 20
done

echo "== 5. figures =="
python viz/plot_cdp.py layered_fs_test "$CDP" --compare layered_nofs_test
