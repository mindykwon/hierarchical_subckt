"""
Subckt별 Path 분석 - Bottom-up 방식으로 각 subckt의 경로 사전 계산
효율성의 핵심: 동일한 subckt type은 한 번만 분석
"""

import logging
import ray
import networkx as nx
from typing import Dict, List, Set, Tuple
from core.data_structures import SubcktDefinition, SubcktPathMap, PathSegment

@ray.remote
class SubcktPathAnalyzer:
    """Subckt별 path 분석 (bottom-up)"""
    
    def __init__(self, subckts: Dict[str, SubcktDefinition]):
        self.subckts = subckts
        self.path_maps = {}  # subckt_name: SubcktPathMap
        self.logger = logging.getLogger(self.__class__.__name__)
    
    def analyze_all_subckts(self) -> Dict[str, SubcktPathMap]:
        """모든 subckt를 bottom-up으로 분석"""
        
        # Level 순서대로 정렬 (leaf first)
        sorted_subckts = sorted(
            self.subckts.items(),
            key=lambda x: x[1].level
        )
        
        for subckt_name, subckt_def in sorted_subckts:
            self.logger.info(f"Analyzing {subckt_name} (level {subckt_def.level})")
            
            if subckt_def.level == 0:
                # Leaf subckt - MOS only
                path_map = self._analyze_leaf_subckt(subckt_def)
            else:
                # Hierarchical subckt
                path_map = self._analyze_hierarchical_subckt(subckt_def)
            
            self.path_maps[subckt_name] = path_map
        
        return self.path_maps
    
    def _analyze_leaf_subckt(self, subckt: SubcktDefinition) -> SubcktPathMap:
        """MOS만 있는 leaf subckt 분석"""
        
        path_map = SubcktPathMap(
            subckt_name=subckt.name,
            level=0,
            port_to_port_paths={},
            hierarchical_paths={},
            vdd_ports=set(),
            gnd_ports=set(),
            signal_ports=set()
        )
        
        # Port 분류
        for port, ptype in subckt.ports.items():
            if ptype == 'power':
                path_map.vdd_ports.add(port)
            elif ptype == 'ground':
                path_map.gnd_ports.add(port)
            else:
                path_map.signal_ports.add(port)
        
        # MOS 그래프 구성
        mos_graph = self._build_mos_graph(subckt)
        
        # 모든 source-sink 조합에 대해 경로 탐색
        sources = path_map.vdd_ports.union(path_map.signal_ports)
        sinks = path_map.gnd_ports.union(path_map.signal_ports)
        
        for source in sources:
            for sink in sinks:
                if source != sink:
                    paths = self._find_mos_paths(mos_graph, source, sink)
                    if paths:
                        path_map.port_to_port_paths[(source, sink)] = paths
        
        return path_map
    
    def _build_mos_graph(self, subckt: SubcktDefinition) -> nx.DiGraph:
        """MOS 연결 그래프 구성"""
        G = nx.DiGraph()
        
        # Nodes: ports + internal nets
        for port in subckt.ports:
            G.add_node(port, type='port')
        for net in subckt.internal_nets:
            G.add_node(net, type='internal')
        
        # Edges: MOS connections
        for mos_name, mos_info in subckt.transistors.items():
            drain = mos_info['drain']
            source = mos_info['source']
            gate = mos_info['gate']
            
            # Bidirectional for MOS
            G.add_edge(drain, source, mos=mos_name, gate=gate, type=mos_info['type'])
            G.add_edge(source, drain, mos=mos_name, gate=gate, type=mos_info['type'])
        
        return G
    
    def _find_mos_paths(self, graph: nx.DiGraph, source: str, sink: str) -> List[List[str]]:
        """DFS로 MOS 경로 탐색"""
        paths = []
        visited_edges = set()
        
        def dfs(current, target, path, visited_mos):
            if current == target:
                # 경로 완성 - MOS sequence로 저장
                mos_sequence = []
                for i in range(0, len(path)-1):
                    edge_data = graph.get_edge_data(path[i], path[i+1])
                    if edge_data and 'mos' in edge_data:
                        mos_sequence.append(edge_data['mos'])
                
                if mos_sequence:  # MOS가 있는 경로만
                    paths.append(mos_sequence)
                return
            
            for neighbor in graph.neighbors(current):
                edge_data = graph.get_edge_data(current, neighbor)
                if edge_data and 'mos' in edge_data:
                    mos = edge_data['mos']
                    
                    if mos not in visited_mos:
                        visited_mos.add(mos)
                        path.append(neighbor)
                        
                        dfs(neighbor, target, path, visited_mos)
                        
                        path.pop()
                        visited_mos.remove(mos)
        
        dfs(source, sink, [source], set())
        return paths
    
    def _analyze_hierarchical_subckt(self, subckt: SubcktDefinition) -> SubcktPathMap:
        """하위 subckt를 포함하는 계층적 subckt 분석"""
        
        path_map = SubcktPathMap(
            subckt_name=subckt.name,
            level=subckt.level,
            port_to_port_paths={},
            hierarchical_paths={},
            vdd_ports=set(),
            gnd_ports=set(), 
            signal_ports=set()
        )
        
        # Port 분류 (상속)
        for port, ptype in subckt.ports.items():
            if ptype == 'power':
                path_map.vdd_ports.add(port)
            elif ptype == 'ground':
                path_map.gnd_ports.add(port)
            else:
                path_map.signal_ports.add(port)
        
        # 1. 직접 MOS 경로 (현재 레벨)
        if subckt.transistors:
            direct_paths = self._find_direct_paths(subckt)
            path_map.port_to_port_paths.update(direct_paths)
        
        # 2. 하위 subckt 통과 경로
        hierarchical_paths = self._compose_hierarchical_paths(subckt)
        path_map.hierarchical_paths.update(hierarchical_paths)
        
        # 3. 직접 경로 + 계층 경로 조합
        combined_paths = self._combine_all_paths(path_map, subckt)
        path_map.port_to_port_paths.update(combined_paths)
        
        return path_map
    
    def _compose_hierarchical_paths(self, subckt: SubcktDefinition) -> Dict:
        """하위 subckt path를 조합하여 상위 경로 생성"""
        
        hierarchical_paths = {}
        
        for instance_name, (child_subckt_name, port_mapping) in subckt.child_instances.items():
            if child_subckt_name not in self.path_maps:
                continue
                
            child_path_map = self.path_maps[child_subckt_name]
            
            # 하위 subckt의 각 경로를 상위 context로 변환
            for (child_src, child_dst), child_paths in child_path_map.port_to_port_paths.items():
                
                # Port mapping 적용
                parent_src = self._map_child_port_to_parent(
                    child_src, instance_name, port_mapping, child_subckt_name
                )
                parent_dst = self._map_child_port_to_parent(
                    child_dst, instance_name, port_mapping, child_subckt_name
                )
                
                if parent_src and parent_dst:
                    # 경로 세그먼트 생성
                    for child_path in child_paths:
                        segment = PathSegment(
                            start_port=parent_src,
                            end_port=parent_dst,
                            internal_path=child_path,
                            subckt_name=child_subckt_name,
                            is_primitive=(child_path_map.level == 0)
                        )
                        
                        key = (parent_src, parent_dst)
                        if key not in hierarchical_paths:
                            hierarchical_paths[key] = []
                        hierarchical_paths[key].append([segment])
        
        return hierarchical_paths
    
    def _map_child_port_to_parent(self, child_port: str, instance_name: str,
                                  port_mapping: List[str], child_subckt_name: str) -> str:
        """하위 subckt port를 상위 net으로 매핑"""
        
        # child_subckt의 port 순서 가져오기
        if child_subckt_name in self.subckts:
            child_subckt = self.subckts[child_subckt_name]
            port_list = list(child_subckt.ports.keys())
            
            if child_port in port_list:
                port_idx = port_list.index(child_port)
                if port_idx < len(port_mapping):
                    return port_mapping[port_idx]
        
        return None
    
    def _combine_all_paths(self, path_map: SubcktPathMap, 
                           subckt: SubcktDefinition) -> Dict:
        """직접 경로와 계층 경로를 조합"""
        
        combined_paths = {}
        
        # Source ports
        sources = path_map.vdd_ports.union(path_map.signal_ports)
        # Sink ports  
        sinks = path_map.gnd_ports.union(path_map.signal_ports)
        
        for source in sources:
            for sink in sinks:
                if source == sink:
                    continue
                
                all_paths = []
                
                # 1. Direct paths (같은 레벨)
                if (source, sink) in path_map.port_to_port_paths:
                    all_paths.extend(path_map.port_to_port_paths[(source, sink)])
                
                # 2. Through child subckt
                for (start, end), segments_list in path_map.hierarchical_paths.items():
                    if start == source:
                        # end에서 sink로 가는 경로 찾기
                        if (end, sink) in path_map.port_to_port_paths:
                            for segment in segments_list:
                                for tail_path in path_map.port_to_port_paths[(end, sink)]:
                                    # Segment + tail 조합
                                    combined = self._merge_paths(segment, tail_path)
                                    all_paths.append(combined)
                        
                        elif end == sink:
                            # 이미 도착
                            for segment in segments_list:
                                all_paths.append(self._flatten_segment(segment))
                
                if all_paths:
                    combined_paths[(source, sink)] = all_paths
        
        return combined_paths
    
    def _merge_paths(self, segment_path: List[PathSegment], 
                    tail_path: List[str]) -> List[str]:
        """Segment path와 tail path 병합"""
        merged = []
        
        for segment in segment_path:
            merged.extend(segment.internal_path)
        
        merged.extend(tail_path)
        
        return merged
    
    def _flatten_segment(self, segment_path: List[PathSegment]) -> List[str]:
        """Segment path를 flat list로 변환"""
        flattened = []
        
        for segment in segment_path:
            flattened.extend(segment.internal_path)
        
        return flattened
    
    def _find_direct_paths(self, subckt: SubcktDefinition) -> Dict:
        """현재 레벨의 직접 MOS 경로"""
        # _analyze_leaf_subckt과 유사하지만 child instance 제외
        mos_only_graph = self._build_mos_only_graph(subckt)
        
        direct_paths = {}
        sources = set([p for p, t in subckt.ports.items() if t in ['power', 'signal']])
        sinks = set([p for p, t in subckt.ports.items() if t in ['ground', 'signal']])
        
        for source in sources:
            for sink in sinks:
                if source != sink:
                    paths = self._find_mos_paths(mos_only_graph, source, sink)
                    if paths:
                        direct_paths[(source, sink)] = paths
        
        return direct_paths
    
    def _build_mos_only_graph(self, subckt: SubcktDefinition) -> nx.DiGraph:
        """현재 레벨의 MOS만으로 그래프 구성 (child 제외)"""
        G = nx.DiGraph()
        
        # Add all nets
        for port in subckt.ports:
            G.add_node(port)
        for net in subckt.internal_nets:
            G.add_node(net)
        
        # Add only MOS edges (not child instances)
        for mos_name, mos_info in subckt.transistors.items():
            drain = mos_info['drain']
            source = mos_info['source']
            G.add_edge(drain, source, mos=mos_name)
            G.add_edge(source, drain, mos=mos_name)
        
        return G