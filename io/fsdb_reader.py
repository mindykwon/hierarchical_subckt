"""
FSDB Signal 추출 - 시뮬레이션 waveform 데이터 읽기
"""

import random
from typing import Dict, List, Tuple, Optional

def extract_signals(fsdb_path: str, net_list: List[str] = None) -> Dict[str, List[Tuple[float, float]]]:
    """
    FSDB에서 signal 추출 (더미 구현)
    실제로는 adv 툴을 사용하여 추출
    """
    
    # 더미 signal 생성 (테스트용)
    signals = {}
    
    # 실제 구현시:
    # import adv
    # fsdb_reader = adv.FsdbReader(fsdb_path)
    # for net in net_list:
    #     signals[net] = fsdb_reader.get_signal(net)
    
    # 테스트용 랜덤 신호 생성
    if net_list:
        for net in net_list:
            num_points = random.randint(10, 50)
            signal_data = []
            
            current_time = 0.0
            for _ in range(num_points):
                time = current_time
                value = random.choice([0.0, 0.5, 1.0])  # 0, X, 1
                signal_data.append((time, value))
                current_time += random.uniform(0.1, 1.0)
            
            signals[net] = signal_data
    
    return signals