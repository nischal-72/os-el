"""
Robust parsing utilities for /proc files.
"""
import re
from typing import Optional, Tuple


def parse_comm_from_stat(stat_line: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Safely parse comm (command name) from /proc/[pid]/stat.
    
    The comm field is enclosed in parentheses and may contain spaces,
    parentheses, and other special characters.
    
    Format: pid (comm) state ...
    
    Returns:
        (comm, rest_of_line) or (None, None) if parsing fails
    """
    # Find the last ')' to handle comm like "process (with) parens"
    last_paren = stat_line.rfind(')')
    if last_paren == -1:
        return None, None
    
    # Find first '(' before the last ')'
    first_paren = stat_line.find('(')
    if first_paren == -1 or first_paren >= last_paren:
        return None, None
    
    comm = stat_line[first_paren + 1:last_paren]
    rest = stat_line[last_paren + 2:]  # Skip ") "
    
    return comm, rest


def safe_read_file(path: str) -> Optional[str]:
    """
    Safely read a file, returning None on any error.
    """
    try:
        with open(path, 'r') as f:
            return f.read()
    except (FileNotFoundError, PermissionError, ProcessLookupError):
        return None
    except Exception:
        return None


def safe_read_lines(path: str) -> Optional[list]:
    """
    Safely read file lines, returning None on any error.
    """
    try:
        with open(path, 'r') as f:
            return f.readlines()
    except (FileNotFoundError, PermissionError, ProcessLookupError):
        return None
    except Exception:
        return None


def parse_key_value_file(content: str) -> dict:
    """
    Parse files with 'Key: Value' format (like /proc/[pid]/status).
    
    Returns dict of key -> value (as string).
    """
    result = {}
    for line in content.strip().split('\n'):
        if ':' in line:
            key, value = line.split(':', 1)
            result[key.strip()] = value.strip()
    return result


def parse_psi_line(line: str) -> Optional[dict]:
    """
    Parse PSI line format: "some avg10=X.XX avg60=X.XX avg300=X.XX total=XXXXXX"
    
    Returns dict with keys: avg10, avg60, avg300, total
    """
    if not line.startswith('some '):
        return None
    
    parts = line.strip().split()
    result = {}
    
    for part in parts[1:]:  # Skip 'some'
        if '=' in part:
            key, value = part.split('=')
            if key in ['avg10', 'avg60', 'avg300']:
                result[key] = float(value)
            elif key == 'total':
                result[key] = int(value)
    
    return result if len(result) == 4 else None


def get_num_cores() -> int:
    """
    Get number of CPU cores from /proc/cpuinfo.
    """
    try:
        with open('/proc/cpuinfo', 'r') as f:
            return sum(1 for line in f if line.startswith('processor'))
    except Exception:
        return 1  # Fallback
