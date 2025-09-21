"""
핵심 데이터 구조 정의
"""
from dataclasses import dataclass
from typing import Dict, List, Set, Tuple, Optional

@dataclass
class SubcktDefinition:
    """Subckt 정의 - 회로의 기본 단위"""
    name: str                               # Subckt 이름 (예: INV, NAND2)
    ports: Dict[str, str]                  # 포트명: 타입 ('power', 'ground', 'signal', etc.)
    internal_nets: Set[str]                # 내부 net 집합
    transistors: Dict[str, Dict]           # MOS 트랜지스터 정보
    child_instances: Dict[str, Tuple[str, List]]  # 하위 instance 정보
    level: int                              # 계층 레벨 (0=leaf)

@dataclass 
class PathSegment:
    """경로 세그먼트 - 계층적 경로의 한 부분"""
    start_port: str                        # 시작 포트
    end_port: str                          # 끝 포트
    internal_path: List[str]               # 내부 MOS/net 시퀀스
    subckt_name: str                       # 소속 subckt
    is_primitive: bool                     # MOS-only path 여부

@dataclass
class SubcktPathMap:
    """Subckt의 포트간 경로 맵"""
    subckt_name: str
    level: int
    port_to_port_paths: Dict[Tuple[str, str], List[List[str]]]      # 직접 경로
    hierarchical_paths: Dict[Tuple[str, str], List[List[PathSegment]]]  # 계층 경로
    vdd_ports: Set[str]                   # 전원 포트
    gnd_ports: Set[str]                   # 접지 포트
    signal_ports: Set[str]                # 신호 포트

@dataclass
class DynamicPath:
    """검출된 Dynamic DCPath 정보"""
    vdd: str
    gnd: str
    path: List[str]                       # MOS sequence
    mode: int                              # 1-4
    width_max: float
    width_sum: float
    start_time_max_width: float
    fsdb: str
    common_master: str
    detected_windows: List[int]