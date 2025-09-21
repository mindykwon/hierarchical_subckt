"""
Netlist 파서 - SPICE 형식 netlist를 파싱하여 계층 구조 추출
주요 기능:
- .subckt 정의 파싱
- Top level (subckt 없는) 요소 처리  
- Transistor/Instance 연결 정보 추출
- 계층 레벨 계산
"""

import re
from typing import Dict, List, Set, Tuple
from core.data_structures import SubcktDefinition


class NetlistParser:
    """
    입력: SPICE netlist 파일
    출력: Dict[str, SubcktDefinition]
    
    특징:
    - Top level은 .subckt/.ends 없이 처리
    - 다양한 netlist 형식 지원 (괄호/공백 구분)
    - Global net 처리
    - 자동 포트 타입 분류
    """
    
    def __init__(self):
        self.subckts = {}  # name: SubcktDefinition
        self.top_instances = {}  # top level instances
        self.top_transistors = {}  # top level transistors
        self.top_nets = set()  # top level nets
        self.global_nets = set()  # .global로 정의된 nets
        self.hierarchy_tree = {}  # subckt dependencies
        
    def parse_netlist(self, netlist_file: str, top_name: str = 'TOP') -> Dict[str, SubcktDefinition]:
        """
        Netlist 파싱하여 subckt 정의 추출
        Top level은 .subckt/.ends 없이 처리
        """
        
        current_subckt = None
        in_subckt = False
        
        with open(netlist_file, 'r') as f:
            for line in f:
                line = line.strip()
                
                # 주석 및 빈 라인 스킵
                if not line or line.startswith('*') or line.startswith('//'):
                    continue
                
                # .end statement는 netlist 끝을 의미 (처리 종료)
                if line.lower() == '.end':
                    break
                
                # Parameter, option 등 처리
                if line.startswith('.param') or line.startswith('.option'):
                    continue
                
                # Global nets 처리
                if line.startswith('.global'):
                    self._parse_global(line)
                    continue
                
                if line.startswith('.subckt'):
                    # Subckt 시작
                    in_subckt = True
                    parts = line.split()
                    subckt_name = parts[1]
                    ports = parts[2:]
                    
                    current_subckt = SubcktDefinition(
                        name=subckt_name,
                        ports=self._classify_ports(ports, subckt_name),
                        internal_nets=set(),
                        transistors={},
                        child_instances={},
                        level=-1  # 나중에 계산
                    )
                    
                elif line.startswith('.ends'):
                    # Subckt 끝
                    if current_subckt:
                        self.subckts[current_subckt.name] = current_subckt
                        current_subckt = None
                        in_subckt = False
                        
                elif in_subckt and current_subckt:
                    # Subckt 내부 요소
                    self._parse_element(line, current_subckt)
                    
                elif not in_subckt:
                    # Top level 요소 (subckt 밖)
                    self._parse_top_level_element(line)
        
        # Top level을 가상의 subckt로 생성
        self._create_top_subckt(top_name)
        
        # 계층 레벨 계산
        self._calculate_hierarchy_levels()
        
        return self.subckts
    
    def _parse_global(self, line: str):
        """Global net 선언 파싱"""
        parts = line.split()
        for net in parts[1:]:  # .global 이후의 모든 net
            self.global_nets.add(net)
            self.top_nets.add(net)
    
    def _parse_element(self, line: str, subckt: SubcktDefinition):
        """Subckt 내부 요소 파싱"""
        
        first_char = line[0].lower()
        
        if first_char == 'm':
            # Transistor
            self._parse_transistor(line, subckt)
        elif first_char == 'x':
            # Subckt instance
            self._parse_instance(line, subckt)
        elif first_char in ['r', 'c', 'l']:
            # Passive elements - 필요시 처리
            pass
        elif line.startswith('.'):
            # Directive - skip
            pass
    
    def _parse_top_level_element(self, line: str):
        """Top level 요소 파싱 (subckt 밖)"""
        
        # .end 이전의 모든 내용 처리
        first_char = line[0].lower()
        
        if first_char == 'm':
            # Top level transistor
            self._parse_top_transistor(line)
        elif first_char == 'x':
            # Top level instance
            self._parse_top_instance(line)
        elif first_char in ['v', 'i']:
            # Voltage/Current source
            self._parse_source(line)
        elif line.startswith('.connect'):
            # Connection statement
            self._parse_connection(line)
        elif first_char in ['r', 'c', 'l']:
            # Passive components
            self._parse_passive(line)
    
    def _parse_source(self, line: str):
        """전압/전류 소스 파싱"""
        parts = line.split()
        if len(parts) >= 3:
            # V1 net1 net2 value
            net1 = parts[1]
            net2 = parts[2]
            self.top_nets.add(net1)
            self.top_nets.add(net2)
    
    def _parse_passive(self, line: str):
        """수동소자 파싱 (R, C, L)"""
        parts = line.split()
        if len(parts) >= 3:
            # R1 net1 net2 value
            net1 = parts[1]
            net2 = parts[2]
            self.top_nets.add(net1)
            self.top_nets.add(net2)
    
    def _parse_transistor(self, line: str, subckt: SubcktDefinition):
        """Transistor 파싱 (subckt 내부)"""
        parts = line.split()
        name = parts[0]
        
        # Format variations:
        # m1 drain gate source bulk model params...
        # m1 (drain gate source bulk) model params...
        
        if '(' in parts[1]:
            # Parenthesis format
            conn_str = ' '.join(parts[1:])
            conn_match = re.match(r'\((.*?)\)', conn_str)
            if conn_match:
                connections = conn_match.group(1).split()
                remaining = conn_str[conn_match.end():].split()
                model = remaining[0] if remaining else 'nmos'
        else:
            # Space-separated format
            connections = parts[1:5] if len(parts) >= 5 else parts[1:4]
            model = parts[5] if len(parts) > 5 else parts[4] if len(parts) > 4 else 'nmos'
        
        # Determine type from model name
        mos_type = 'p' if 'p' in model.lower() else 'n'
        
        subckt.transistors[name] = {
            'drain': connections[0] if len(connections) > 0 else 'unknown',
            'gate': connections[1] if len(connections) > 1 else 'unknown',
            'source': connections[2] if len(connections) > 2 else 'unknown',
            'bulk': connections[3] if len(connections) > 3 else connections[2] if len(connections) > 2 else 'unknown',
            'type': mos_type
        }
        
        # Internal nets 수집 (port가 아닌 것만)
        for net in connections:
            if net not in subckt.ports and net not in self.global_nets:
                subckt.internal_nets.add(net)
    
    def _parse_top_transistor(self, line: str):
        """Top level transistor 파싱"""
        parts = line.split()
        name = parts[0]
        
        # Format 처리
        if '(' in parts[1]:
            conn_str = ' '.join(parts[1:])
            conn_match = re.match(r'\((.*?)\)', conn_str)
            if conn_match:
                connections = conn_match.group(1).split()
                remaining = conn_str[conn_match.end():].split()
                model = remaining[0] if remaining else 'nmos'
        else:
            connections = parts[1:5] if len(parts) >= 5 else parts[1:4]
            model = parts[5] if len(parts) > 5 else parts[4] if len(parts) > 4 else 'nmos'
        
        mos_type = 'p' if 'p' in model.lower() else 'n'
        
        self.top_transistors[name] = {
            'drain': connections[0] if len(connections) > 0 else 'unknown',
            'gate': connections[1] if len(connections) > 1 else 'unknown',
            'source': connections[2] if len(connections) > 2 else 'unknown',
            'bulk': connections[3] if len(connections) > 3 else connections[2] if len(connections) > 2 else 'unknown',
            'type': mos_type
        }
        
        # Top level nets 수집
        for net in connections:
            self.top_nets.add(net)
    
    def _parse_instance(self, line: str, subckt: SubcktDefinition):
        """Subckt instance 파싱 (subckt 내부)"""
        parts = line.split()
        instance_name = parts[0]
        
        # Format variations:
        # X1 net1 net2 net3 subckt_name
        # X1 (net1 net2 net3) subckt_name params...
        
        if '(' in parts[1]:
            # Parenthesis format
            conn_str = ' '.join(parts[1:])
            conn_match = re.match(r'\((.*?)\)', conn_str)
            if conn_match:
                connections = conn_match.group(1).split()
                remaining = conn_str[conn_match.end():].split()
                subckt_type = remaining[0] if remaining else 'unknown'
        else:
            # Find subckt name
            subckt_type = None
            connections = []
            
            for i, part in enumerate(parts[1:], 1):
                # Check if this could be subckt name
                if self._is_subckt_name(part):
                    subckt_type = part
                    connections = parts[1:i]
                    break
            
            if not subckt_type:
                # Assume last non-parameter is subckt name
                for i in range(len(parts)-1, 0, -1):
                    if not '=' in parts[i]:
                        subckt_type = parts[i]
                        connections = parts[1:i]
                        break
        
        subckt.child_instances[instance_name] = (subckt_type, connections)
        
        # Internal nets 수집
        for net in connections:
            if net not in subckt.ports and net not in self.global_nets:
                subckt.internal_nets.add(net)
    
    def _parse_top_instance(self, line: str):
        """Top level instance 파싱"""
        parts = line.split()
        instance_name = parts[0]
        
        # Format 처리 (위와 동일)
        if '(' in parts[1]:
            conn_str = ' '.join(parts[1:])
            conn_match = re.match(r'\((.*?)\)', conn_str)
            if conn_match:
                connections = conn_match.group(1).split()
                remaining = conn_str[conn_match.end():].split()
                subckt_type = remaining[0] if remaining else 'unknown'
        else:
            subckt_type = None
            connections = []
            
            for i, part in enumerate(parts[1:], 1):
                if self._is_subckt_name(part):
                    subckt_type = part
                    connections = parts[1:i]
                    break
            
            if not subckt_type:
                for i in range(len(parts)-1, 0, -1):
                    if not '=' in parts[i]:
                        subckt_type = parts[i]
                        connections = parts[1:i]
                        break
        
        self.top_instances[instance_name] = (subckt_type, connections)
        
        # Top level nets 수집
        for net in connections:
            self.top_nets.add(net)
    
    def _parse_connection(self, line: str):
        """Connection 문 파싱 (.connect net1 net2)"""
        parts = line.split()
        if len(parts) >= 3:
            net1 = parts[1]
            net2 = parts[2]
            self.top_nets.add(net1)
            self.top_nets.add(net2)
    
    def _is_subckt_name(self, token: str) -> bool:
        """토큰이 subckt 이름인지 판단"""
        # Heuristics for subckt name:
        # - Already defined in self.subckts
        # - All uppercase (e.g., INV, NAND2)
        # - Contains underscore with uppercase (e.g., FULL_ADDER)
        # - Starts with common prefixes (BUF, INV, NAND, NOR, MUX, etc.)
        
        if token in self.subckts:
            return True
        
        # Check if it's a parameter
        if '=' in token or token.startswith('.'):
            return False
        
        # Check common subckt patterns
        common_prefixes = ['INV', 'BUF', 'NAND', 'NOR', 'XOR', 'MUX', 
                          'DFF', 'LATCH', 'REG', 'ADDER', 'ALU']
        
        token_upper = token.upper()
        for prefix in common_prefixes:
            if token_upper.startswith(prefix):
                return True
        
        # All uppercase with reasonable length
        if token.isupper() and 2 <= len(token) <= 20:
            return True
        
        # Contains underscore with uppercase
        if '_' in token and any(c.isupper() for c in token):
            return True
        
        return False
    
    def _create_top_subckt(self, top_name: str):
        """Top level을 가상의 subckt로 생성"""
        
        # Top level ports 추출 (외부 인터페이스)
        top_ports = self._extract_top_ports()
        
        # Internal nets는 ports와 global이 아닌 모든 nets
        internal_nets = self.top_nets - set(top_ports.keys()) - self.global_nets
        
        top_subckt = SubcktDefinition(
            name=top_name,
            ports=top_ports,
            internal_nets=internal_nets,
            transistors=self.top_transistors,
            child_instances=self.top_instances,
            level=-1  # 나중에 계산
        )
        
        self.subckts[top_name] = top_subckt
    
    def _extract_top_ports(self) -> Dict[str, str]:
        """Top level ports 추출 (전원, 입출력 등)"""
        ports = {}
        
        # Global nets는 모두 port로 간주
        for net in self.global_nets:
            net_lower = net.lower()
            if any(p in net_lower for p in ['vdd', 'vcc', 'vint', 'vpwr']):
                ports[net] = 'power'
            elif any(p in net_lower for p in ['vss', 'gnd', 'vext', 'ground']):
                ports[net] = 'ground'
            elif 'clk' in net_lower or 'clock' in net_lower:
                ports[net] = 'clock'
            elif 'rst' in net_lower or 'reset' in net_lower:
                ports[net] = 'reset'
            else:
                ports[net] = 'signal'
        
        # Pad signals (외부 인터페이스)
        for net in self.top_nets:
            if '_pad' in net.lower() or 'pad_' in net.lower():
                if net not in ports:
                    ports[net] = 'signal'
        
        return ports
    
    def _classify_ports(self, ports: List[str], subckt_name: str = '') -> Dict[str, str]:
        """Port 타입 분류"""
        port_dict = {}
        
        for port in ports:
            port_lower = port.lower()
            
            if any(p in port_lower for p in ['vdd', 'vcc', 'vpwr', 'vint']):
                port_dict[port] = 'power'
            elif any(p in port_lower for p in ['vss', 'gnd', 'vext']):
                port_dict[port] = 'ground'
            elif 'clk' in port_lower or 'clock' in port_lower:
                port_dict[port] = 'clock'
            elif 'rst' in port_lower or 'reset' in port_lower:
                port_dict[port] = 'reset'
            else:
                port_dict[port] = 'signal'
        
        return port_dict
    
    def _calculate_hierarchy_levels(self):
        """Bottom-up으로 계층 레벨 계산"""
        
        def get_level(subckt_name):
            if subckt_name not in self.subckts:
                return 0
                
            subckt = self.subckts[subckt_name]
            
            # Already calculated
            if subckt.level >= 0:
                return subckt.level
            
            # Leaf subckt (MOS only)
            if not subckt.child_instances:
                subckt.level = 0
                return 0
            
            # Calculate based on children
            max_child_level = -1
            for instance_name, (child_subckt, _) in subckt.child_instances.items():
                if child_subckt in self.subckts:
                    child_level = get_level(child_subckt)
                    max_child_level = max(max_child_level, child_level)
            
            subckt.level = max_child_level + 1
            return subckt.level
        
        for subckt_name in self.subckts:
            get_level(subckt_name)
