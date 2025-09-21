"""
파일 입출력 관리
"""

from typing import List


def load_fsdb_list(fsdb_list_file: str) -> List[str]:
    """FSDB 파일 리스트 로드"""
    fsdb_paths = []
    
    with open(fsdb_list_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                fsdb_paths.append(line)
    
    return fsdb_paths

