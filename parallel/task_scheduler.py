"""
작업 스케줄링 - FSDB별 병렬 처리 조정
"""

import ray
from typing import List, Dict

@ray.remote
def process_fsdb_batch(fsdb_paths: List[str], path_finder_ref, 
                       config: Dict) -> List[Dict]:
    """FSDB 배치 처리"""

class TaskScheduler:
    """
    주요 기능:
    - FSDB 작업 분배
    - 부하 균형 조정
    - 진행 상황 추적
    """
    
    def schedule_fsdb_processing(self, fsdb_list: List[str], 
                                num_workers: int = None):
        """FSDB 처리 작업 스케줄링"""