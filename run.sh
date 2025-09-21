# 기본 실행
python main.py \
    --netlist circuit.sp \
    --fet-info fet_connections.csv \
    --vdd-list vdd_nets.txt \
    --gnd-list gnd_nets.txt \
    --fsdb-list fsdb_files.txt \
    --output-dir ./results \
    --time-window 10.0 \
    --output-delay 0.1

# 고성능 실행 (많은 worker 사용)
python main.py \
    --netlist circuit.sp \
    --fet-info fet_connections.csv \
    --vdd-list vdd_nets.txt \
    --gnd-list gnd_nets.txt \
    --fsdb-list fsdb_files.txt \
    --output-dir ./results \
    --num-workers 100 \
    --batch-size 20 \
    --ray-num-cpus 200 \
    --cache-dir ./cache

# Debug 모드
python main.py \
    --netlist circuit.sp \
    --fet-info fet_connections.csv \
    --vdd-list vdd_nets.txt \
    --gnd-list gnd_nets.txt \
    --fsdb-list fsdb_files.txt \
    --output-dir ./debug_results \
    --debug \
    --log-level DEBUG \
    --checkpoint \
    --profile