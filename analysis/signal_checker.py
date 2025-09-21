"""
Signal 조건 검사 - Dynamic DCPath 조건 (Mode 1-4) 검증
"""

from typing import Dict, List, Tuple

def check_dynamic_dcpath_conditions(path_info: Dict, signals: Dict, 
                                   mode: int, time_window: float, 
                                   output_delay: float) -> Tuple[bool, Dict]:
    """
    Dynamic DCPath 조건 검사
    mode 1-4에 따른 검사 수행
    """
    
    result = {
        'detected': False,
        'mode': mode,
        'width_max': 0,
        'width_sum': 0,
        'start_time_max_width': 0,
        'detected_windows': []
    }
    
    # Path의 MOS 타입 분류
    pmos_list = []
    nmos_list = []
    
    for element in path_info.get('path', []):
        if '.mp' in element:  # PMOS
            pmos_list.append(element)
        elif '.mn' in element:  # NMOS
            nmos_list.append(element)
    
    # Time window별 검사
    max_time = max([t for sig in signals.values() for t, _ in sig], default=0)
    num_windows = int(max_time / time_window) + 1
    
    for window_idx in range(num_windows):
        window_start = window_idx * time_window
        window_end = min((window_idx + 1) * time_window, max_time)
        
        # Mode별 조건 검사
        if mode == 1:
            # PMOS gate != 1, NMOS gate != 0
            condition_met = check_mode1_condition(
                pmos_list, nmos_list, signals, 
                window_start, window_end
            )
        elif mode == 2:
            # PMOS gate = 0, NMOS gate = 1
            condition_met = check_mode2_condition(
                pmos_list, nmos_list, signals,
                window_start, window_end
            )
        elif mode == 3:
            # Mode 1 + net signal != 0,1
            condition_met = check_mode3_condition(
                path_info, signals, window_start, window_end
            )
        elif mode == 4:
            # Mode 2 + net signal != 0,1
            condition_met = check_mode4_condition(
                path_info, signals, window_start, window_end
            )
        else:
            condition_met = False
        
        if condition_met:
            result['detected'] = True
            result['detected_windows'].append(window_idx)
            
            # Width 계산
            window_width = window_end - window_start
            result['width_sum'] += window_width
            
            if window_width > result['width_max']:
                result['width_max'] = window_width
                result['start_time_max_width'] = window_start
    
    return result['detected'], result

def check_mode1_condition(pmos_list: List[str], nmos_list: List[str], 
                         signals: Dict, start_time: float, end_time: float) -> bool:
    """Mode 1 조건 검사: PMOS gate != 1, NMOS gate != 0"""
    
    # 모든 PMOS의 gate가 1이 아닌지 확인
    for pmos in pmos_list:
        gate_net = get_gate_net_name(pmos)
        if gate_net in signals:
            has_non_one = False
            for time, value in signals[gate_net]:
                if start_time <= time <= end_time and value != 1.0:
                    has_non_one = True
                    break
            if not has_non_one:
                return False
    
    # 모든 NMOS의 gate가 0이 아닌지 확인
    for nmos in nmos_list:
        gate_net = get_gate_net_name(nmos)
        if gate_net in signals:
            has_non_zero = False
            for time, value in signals[gate_net]:
                if start_time <= time <= end_time and value != 0.0:
                    has_non_zero = True
                    break
            if not has_non_zero:
                return False
    
    return True

def check_mode2_condition(pmos_list: List[str], nmos_list: List[str],
                         signals: Dict, start_time: float, end_time: float) -> bool:
    """Mode 2 조건 검사: PMOS gate = 0, NMOS gate = 1"""
    
    # 모든 PMOS의 gate가 0인지 확인
    for pmos in pmos_list:
        gate_net = get_gate_net_name(pmos)
        if gate_net in signals:
            has_zero = False
            for time, value in signals[gate_net]:
                if start_time <= time <= end_time and value == 0.0:
                    has_zero = True
                    break
            if not has_zero:
                return False
    
    # 모든 NMOS의 gate가 1인지 확인
    for nmos in nmos_list:
        gate_net = get_gate_net_name(nmos)
        if gate_net in signals:
            has_one = False
            for time, value in signals[gate_net]:
                if start_time <= time <= end_time and value == 1.0:
                    has_one = True
                    break
            if not has_one:
                return False
    
    return True

def check_mode3_condition(path_info: Dict, signals: Dict,
                         start_time: float, end_time: float) -> bool:
    """Mode 3: Mode 1 + intermediate net != 0,1"""
    # 구현 생략 (Mode 1 + 추가 조건)
    return False

def check_mode4_condition(path_info: Dict, signals: Dict,
                         start_time: float, end_time: float) -> bool:
    """Mode 4: Mode 2 + intermediate net != 0,1"""
    # 구현 생략 (Mode 2 + 추가 조건)
    return False

def get_gate_net_name(mos_instance: str) -> str:
    """MOS instance의 gate net 이름 추출"""
    # 간단한 규칙: instance_path + "_gate"
    return f"{mos_instance}_gate"