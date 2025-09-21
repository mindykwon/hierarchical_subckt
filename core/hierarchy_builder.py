"""
Instance Hierarchy 구축 - 전체 칩의 instance tree 생성
"""
from typing import Dict, List, Set, Tuple

def build_instance_hierarchy(subckts: Dict, top_module: str = 'TOP') -> Dict:
    """
    전체 chip의 instance hierarchy tree 구축
    실제 netlist에서 instance 경로 추출
    """
    
    hierarchy = {
        'subckt_type': top_module,
        'instances': {},
        'transistors': {},
        'nets': set()
    }
    
    def build_recursive(current_subckt_name: str, current_hierarchy: Dict, 
                       instance_path: str = 'TOP'):
        """재귀적으로 hierarchy 구축"""
        
        if current_subckt_name not in subckts:
            return
        
        subckt_def = subckts[current_subckt_name]
        
        # Transistors 추가
        for mos_name in subckt_def.transistors:
            current_hierarchy['transistors'][mos_name] = {
                'path': f"{instance_path}.{mos_name}",
                'type': subckt_def.transistors[mos_name]['type']
            }
        
        # Child instances 추가
        for instance_name, (child_subckt, port_mapping) in subckt_def.child_instances.items():
            child_hierarchy = {
                'subckt_type': child_subckt,
                'instances': {},
                'transistors': {},
                'nets': set()
            }
            
            current_hierarchy['instances'][instance_name] = child_hierarchy
            
            # 재귀 호출
            child_path = f"{instance_path}.{instance_name}"
            build_recursive(child_subckt, child_hierarchy, child_path)
    
    # Top module부터 시작
    if top_module in subckts:
        build_recursive(top_module, hierarchy, 'TOP')
    
    return hierarchy

def get_all_mos_instances(instance_hierarchy: Dict, prefix: str = '') -> List[str]:
    """
    Hierarchy에서 모든 MOS instance 경로 추출
    """
    mos_instances = []
    
    def traverse(node: Dict, path: str):
        # 현재 노드의 transistors
        for mos_name in node.get('transistors', {}):
            full_path = f"{path}.{mos_name}" if path else mos_name
            mos_instances.append(full_path)
        
        # 하위 instances 탐색
        for instance_name, child_node in node.get('instances', {}).items():
            child_path = f"{path}.{instance_name}" if path else instance_name
            traverse(child_node, child_path)
    
    traverse(instance_hierarchy, prefix)
    return mos_instances
