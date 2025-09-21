"""
Dynamic DCPath 탐색 - 사전 계산된 path map을 활용한 실시간 경로 탐색
"""

import ray
from typing import Dict, List
from core.data_structures import SubcktPathMap

@ray.remote
class DynamicDCPathFinder:
    """사전 계산된 subckt path map을 활용한 dynamic dcpath 탐색"""
    
    def __init__(self, path_maps: Dict[str, SubcktPathMap], 
                 instance_hierarchy: Dict):
        self.path_maps = path_maps
        self.instance_hierarchy = instance_hierarchy
        self.cache = {}  # instance별 경로 캐시
        
    def find_dynamic_paths(self, start_instance: str, signals: Dict,
                          time_window: float, output_delay: float) -> List[Dict]:
        """
        Instance에서 시작하는 dynamic path 탐색
        예: top.cpu0.alu0.adder0.mp0
        """
        
        # 1. Instance의 subckt type 확인
        subckt_type = self._get_subckt_type(start_instance)
        
        if subckt_type not in self.path_maps:
            return []
        
        path_map = self.path_maps[subckt_type]
        
        # 2. 캐시 확인
        cache_key = (start_instance, subckt_type)
        if cache_key in self.cache:
            base_paths = self.cache[cache_key]
        else:
            # 3. Instance context에서 경로 구성
            base_paths = self._instantiate_paths(start_instance, path_map)
            self.cache[cache_key] = base_paths
        
        # 4. Signal 조건으로 필터링
        dynamic_paths = []
        
        for path_info in base_paths:
            if self._check_dynamic_conditions(path_info, signals, 
                                             time_window, output_delay):
                dynamic_paths.append(path_info)
        
        return dynamic_paths
    
    def _get_subckt_type(self, instance_path: str) -> str:
        """Instance의 subckt type 추출"""
        # top.cpu0.alu0.adder0.mp0 -> adder
        parts = instance_path.split('.')
        
        # Hierarchy에서 찾기
        current = self.instance_hierarchy
        for part in parts[:-1]:  # 마지막은 MOS
            if part in current:
                current = current[part]
        
        return current.get('subckt_type', None)
    
    def _instantiate_paths(self, instance: str, 
                          path_map: SubcktPathMap) -> List[Dict]:
        """Subckt path를 instance context로 변환"""
        
        instantiated = []
        instance_prefix = '.'.join(instance.split('.')[:-1])
        
        # 모든 vdd->gnd 경로
        for (src, dst), paths in path_map.port_to_port_paths.items():
            # Port를 instance net으로 변환
            src_net = f"{instance_prefix}.{src}"
            dst_net = f"{instance_prefix}.{dst}"
            
            for path in paths:
                # MOS 이름도 instance 경로 추가
                instantiated_path = []
                for element in path:
                    if element.startswith('m'):  # MOS
                        instantiated_path.append(f"{instance_prefix}.{element}")
                    else:  # Net
                        instantiated_path.append(f"{instance_prefix}.{element}")
                
                instantiated.append({
                    'source': src_net,
                    'sink': dst_net,
                    'path': instantiated_path,
                    'original_path': path,
                    'subckt': path_map.subckt_name
                })
        
        return instantiated
    
    def _check_dynamic_conditions(self, path_info: Dict, signals: Dict,
                                 time_window: float, output_delay: float) -> bool:
        """Dynamic 조건 검사"""
        
        # Path의 모든 MOS gate signal 확인
        for element in path_info['path']:
            if '.m' in element:  # MOS
                # Gate signal 체크
                gate_signal = self._get_gate_signal(element, signals)
                if not self._has_valid_signal(gate_signal, time_window):
                    return False
        
        return True
    
    def _get_gate_signal(self, mos_instance: str, signals: Dict) -> List:
        """MOS의 gate signal 가져오기"""
        # 실제 구현에서는 mos의 gate net을 찾아서 signal 반환
        gate_net = mos_instance.replace('.m', '.gate_')
        return signals.get(gate_net, [])
    
    def _has_valid_signal(self, signal: List, time_window: float) -> bool:
        """시간 윈도우 내 유효 신호 확인"""
        if not signal:
            return False
        
        for time, value in signal:
            if 0 <= time <= time_window:
                return True
        
        return False

