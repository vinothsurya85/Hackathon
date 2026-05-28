"""
Specialized parsers for Windows patch-related logs
"""
import re
from typing import Dict, List, Optional
from datetime import datetime, timedelta


class WindowsPatchLogParser:
    """Parser for Windows Update and CBS logs"""
    
    ERROR_CODE_PATTERN = re.compile(r'(0x[0-9A-Fa-f]+|ERROR_[A-Z_]+)')
    KB_PATTERN = re.compile(r'(KB\d{6,7})')
    
    @staticmethod
    def extract_patch_operations(log_entries: List[Dict]) -> List[Dict]:
        """Extract patch install/update operations from log entries"""
        operations = []
        
        keywords = {
            'install': ['installing', 'installation', 'installed', 'apply'],
            'fail': ['failed', 'failure', 'error', '0x'],
            'download': ['downloading', 'downloaded', 'fetch'],
            'rollback': ['rollback', 'revert', 'uninstall']
        }
        
        for entry in log_entries:
            msg_lower = entry.get('message', '').lower()
            
            operation = {
                'timestamp': entry.get('timestamp'),
                'component': entry.get('component'),
                'action': None,
                'kb_article': None,
                'error_code': None,
                'status': 'unknown'
            }
            
            # Extract KB article
            kb_match = WindowsPatchLogParser.KB_PATTERN.search(entry.get('message', ''))
            if kb_match:
                operation['kb_article'] = kb_match.group(1)
            
            # Extract error code
            error_match = WindowsPatchLogParser.ERROR_CODE_PATTERN.search(entry.get('message', ''))
            if error_match:
                operation['error_code'] = error_match.group(1)
            
            # Determine action type
            for action, triggers in keywords.items():
                if any(trigger in msg_lower for trigger in triggers):
                    operation['action'] = action
                    if action == 'fail':
                        operation['status'] = 'failed'
                    elif action in ['install', 'download']:
                        operation['status'] = 'in_progress' if action == 'download' else 'completed'
                    break
            
            if operation['action']:
                operations.append(operation)
        
        return operations
    
    @staticmethod
    def identify_failure_patterns(operations: List[Dict]) -> Dict[str, List]:
        """Group failures by pattern for root cause analysis"""
        patterns = {
            'by_error_code': {},
            'by_kb_article': {},
            'by_component': {},
            'timeline': []
        }
        
        for op in operations:
            if op.get('status') == 'failed':
                # Group by error code
                ec = op.get('error_code', 'UNKNOWN')
                patterns['by_error_code'].setdefault(ec, []).append(op)
                
                # Group by KB article
                kb = op.get('kb_article', 'UNKNOWN')
                patterns['by_kb_article'].setdefault(kb, []).append(op)
                
                # Group by component
                comp = op.get('component', 'UNKNOWN')
                patterns['by_component'].setdefault(comp, []).append(op)
                
                # Add to timeline
                patterns['timeline'].append({
                    'time': op.get('timestamp'),
                    'kb': op.get('kb_article'),
                    'error': op.get('error_code'),
                    'component': op.get('component')
                })
        
        return patterns
    
    @staticmethod
    def calculate_patch_metrics(operations: List[Dict]) -> Dict[str, any]:
        """Calculate key patch management metrics"""
        total = len(operations)
        failed = sum(1 for op in operations if op.get('status') == 'failed')
        successful = sum(1 for op in operations if op.get('status') == 'completed')
        
        return {
            'total_operations': total,
            'success_rate': (successful / total * 100) if total > 0 else 0,
            'failure_rate': (failed / total * 100) if total > 0 else 0,
            'unique_kbs': len(set(op.get('kb_article') for op in operations if op.get('kb_article'))),
            'unique_errors': len(set(op.get('error_code') for op in operations if op.get('error_code')))
        }