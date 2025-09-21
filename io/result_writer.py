"""
결과 저장 - Dynamic DCPath 검출 결과를 파일로 저장
"""

import csv
from typing import List, Dict

def save_results_to_csv(results: List[Dict], output_file: str):
    """결과를 CSV 파일로 저장"""
    
    import csv
    
    headers = [
        'vdd', 'gnd', 'common_master', 'path_master', 
        'mos', 'gate', 'output', 'mode', 
        'width_max', 'width_sum', 'start_time_max_width', 'fsdb'
    ]
    
    with open(output_file, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(results)
    
    print(f"Results saved to {output_file}")
