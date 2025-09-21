"""
메인 실행 파일 - 전체 플로우 조정
"""

import logging
import argparse
import time
from collections import defaultdict
from typing import Dict, List, Tuple
import pickle
import ray

from core.hierarchy_builder import build_instance_hierarchy, get_all_mos_instances
from core.netlist_parser import NetlistParser
from core.data_structures import SubcktDefinition, SubcktPathMap, PathSegment
from analysis.subckt_analyzer import SubcktPathAnalyzer
from analysis.path_finder import DynamicDCPathFinder
from analysis.signal_checker import check_dynamic_dcpath_conditions
from io.fsdb_reader import extract_signals
from io.file_handler import load_fsdb_list
from io.result_writer import save_results_to_csv
from parallel.ray_manager import RayManager
from parallel.task_scheduler import TaskScheduler


def main():
    """전체 실행 플로우"""

    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)

    # Ray 초기화
    ray.init()

    ray_manager = RayManager()
    ray_manager.initialize_ray()
    
    
    parser = argparse.ArgumentParser()
    parser.add_argument('--netlist', required=True, help='Transistor-level netlist')
    parser.add_argument('--fsdb-list', required=True, help='FSDB file list')
    parser.add_argument('--output-dir', default='./results')
    args = parser.parse_args()
    

    
    # ========== Phase 1: Netlist 파싱 및 계층 구조 추출 ==========
    logger.info("Parsing netlist and extracting hierarchy...")
    parser = NetlistParser()
    subckts = parser.parse_netlist(args.netlist)
    
    # 통계 출력
    level_stats = defaultdict(int)
    for subckt in subckts.values():
        level_stats[subckt.level] += 1
    
    logger.info(f"Found {len(subckts)} unique subckt definitions")
    for level in sorted(level_stats.keys()):
        logger.info(f"  Level {level}: {level_stats[level]} subckts")
    
    # ========== Phase 2: Bottom-up Path Analysis ==========
    logger.info("Analyzing subckt paths (bottom-up)...")
    # Subckt path analyzer 생성
    analyzer = SubcktPathAnalyzer.remote(subckts)
    # 모든 subckt 분석 (bottom-up)
    path_maps = ray.get(analyzer.analyze_all_subckts.remote())
    logger.info(f"Computed path maps for {len(path_maps)} subckts")
    
    # Path map 저장 (재사용을 위해)
    with open(f"{args.output_dir}/subckt_path_maps.pkl", 'wb') as f:
        pickle.dump(path_maps, f)
    logger.info(f"Saved path maps to {args.output_dir}/subckt_path_maps.pkl")
    
    # 메모리 효율성 계산
    total_paths = 0
    unique_paths = 0
    
    for pm in path_maps.values():
        for paths in pm.port_to_port_paths.values():
            total_paths += len(paths)
        unique_paths += len(pm.port_to_port_paths)
    
    logger.info(f"Total paths: {total_paths}, Unique path sets: {unique_paths}")
    
    # ========== Phase 3: Dynamic DCPath 탐색 (Path Map 재사용) ==========
    logger.info("Finding dynamic DC paths using cached subckt paths...")
    
    # Instance hierarchy 구축 (실제 chip의 instance tree)
    instance_hierarchy = build_instance_hierarchy(subckts)
    
    # Dynamic path finder 생성
    path_finder = DynamicDCPathFinder.remote(path_maps, instance_hierarchy)
    
    # FSDB별 signal 추출 및 경로 탐색
    fsdb_list = load_fsdb_list(args.fsdb_list)
    
    @ray.remote
    def process_fsdb_with_cache(fsdb_path: str, path_finder_ref, 
                            instance_hierarchy: Dict, time_window: float,
                            output_delay: float, mode: int):
        """FSDB 처리 - subckt cache 활용"""
        
        # Signal 추출
        all_nets = extract_all_nets_from_hierarchy(instance_hierarchy)
        signals = extract_signals(fsdb_path, all_nets)
        
        # 모든 MOS instance에 대해 경로 탐색
        all_instances = get_all_mos_instances(instance_hierarchy, 'TOP')
        
        results = []
        
        for instance in all_instances[:100]:  # 테스트용으로 100개만
            # Dynamic path 찾기
            paths = ray.get(
                path_finder_ref.find_dynamic_paths.remote(
                    instance, signals, time_window, output_delay
                )
            )
            
            # 각 경로에 대해 조건 검사
            for path_info in paths:
                detected, result = check_dynamic_dcpath_conditions(
                    path_info, signals, mode, time_window, output_delay
                )
                
                if detected:
                    result['fsdb'] = fsdb_path
                    result['vdd'] = path_info.get('source', '')
                    result['gnd'] = path_info.get('sink', '')
                    result['mos'] = ','.join(path_info.get('path', []))
                    results.append(result)
        
        return results

    def extract_all_nets_from_hierarchy(hierarchy: Dict) -> List[str]:
        """Hierarchy에서 모든 net 이름 추출"""
        nets = []
        
        def traverse(node: Dict, prefix: str = ''):
            # Nets 추가
            for net in node.get('nets', set()):
                full_net = f"{prefix}.{net}" if prefix else net
                nets.append(full_net)
            
            # 하위 탐색
            for name, child in node.get('instances', {}).items():
                child_prefix = f"{prefix}.{name}" if prefix else name
                traverse(child, child_prefix)
        
        traverse(hierarchy, 'TOP')
        return nets


    # 병렬 처리
    futures = []
    for fsdb in fsdb_list:
        future = process_fsdb_with_cache.remote(
            fsdb, path_finder,
            instance_hierarchy, 
            time_window=10.0,  # 10ns window
            output_delay=0.1,   # 100ps delay
            mode=1             # Mode 1 검사
        )
        futures.append(future)

    # 결과 수집
    all_results = []
    for future in futures:
        results = ray.get(future)
        all_results.extend(results)

    # 6. 결과 저장
    logger.info(f"Step 6: Saving {len(all_results)} results...")
    save_results_to_csv(all_results, "test_dcpath/results/dynamic_paths.csv")
    
    ray.shutdown()
    logger.info("Test completed successfully!")

if __name__ == "__main__":
    start_time = time.time()
    main()