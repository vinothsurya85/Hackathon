"""
File handling utilities for data loading and report generation
"""
import json
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any
from config import OUTPUT_DIR, DATA_DIR


def load_json_file(filepath: Path) -> Dict[str, Any]:
    """Load and parse JSON file"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError as e:
        print(f"⚠️ JSON parse error in {filepath}: {e}")
        return {}


def save_json_file(filepath: Path, data: Dict[str, Any]) -> bool:
    """Save dictionary to JSON file"""
    try:
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, default=str)
        return True
    except Exception as e:
        print(f"⚠️ Failed to save {filepath}: {e}")
        return False


def load_prompt_template(prompt_name: str) -> str:
    """Load prompt template from prompts directory"""
    prompt_path = Path(__file__).parent.parent / "prompts" / f"{prompt_name}.txt"
    try:
        with open(prompt_path, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        return f"⚠️ Prompt template '{prompt_name}.txt' not found"


def save_markdown_report(filename: str, content: str, system_name: Optional[str] = None) -> Path:
    """Save markdown report to output directory"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    if system_name:
        filepath = OUTPUT_DIR / f"{filename}_{system_name}_{timestamp}.md"
    else:
        filepath = OUTPUT_DIR / f"{filename}_{timestamp}.md"
    
    # Add metadata header
    full_content = f"""---
generated: {datetime.now().isoformat()}
system: {system_name or 'all'}
report_type: {filename}
---

{content}
"""
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(full_content)
    
    return filepath


def parse_windows_update_log(log_path: str) -> List[Dict[str, Any]]:
    """
    Parse WindowsUpdate.log entries
    Returns list of parsed log entries with key fields
    """
    entries = []
    
    try:
        with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                # Basic pattern: timestamp [component] message
                match = re.match(
                    r'(\d{4}-\d{2}-\d{2}[\sT]\d{2}:\d{2}:\d{2})\s+\[([^\]]+)\]\s+(.+)',
                    line.strip()
                )
                if match:
                    entries.append({
                        "timestamp": match.group(1),
                        "component": match.group(2),
                        "message": match.group(3),
                        "raw": line.strip()
                    })
    except FileNotFoundError:
        pass
    
    return entries


def parse_cbs_log(log_path: str) -> List[Dict[str, Any]]:
    """
    Parse CBS.log (Component Based Servicing) for patch operations
    """
    entries = []
    
    try:
        with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                # CBS log pattern: (timestamp) Component: Message
                match = re.match(
                    r'\(([^)]+)\)\s+([^\:]+):\s+(.+)',
                    line.strip()
                )
                if match:
                    entries.append({
                        "timestamp": match.group(1),
                        "component": match.group(2).strip(),
                        "message": match.group(3),
                        "raw": line.strip()
                    })
    except FileNotFoundError:
        pass
    
    return entries


def get_infrastructure_data() -> Dict[str, Any]:
    """Load system infrastructure metadata"""
    return load_json_file(Path(__file__).parent.parent / "data" / "infrastructure.json")


def get_error_code_database() -> Dict[str, Any]:
    """Load Windows Update error code reference database"""
    return load_json_file(Path(__file__).parent.parent / "data" / "error_codes.json")


def get_known_scenarios() -> List[Dict[str, Any]]:
    """Load known failure scenario patterns"""
    data = load_json_file(Path(__file__).parent.parent / "data" / "scenarios.json")
    return data.get("scenarios", [])