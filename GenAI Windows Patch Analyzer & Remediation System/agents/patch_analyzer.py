"""
Patch Analyzer Agent - Analyzes Windows patch compliance status
"""
from pathlib import Path
from typing import Dict, List, Optional
from utils.llm_client import llm_client
from utils.file_handler import (
    load_prompt_template, 
    save_markdown_report,
    get_infrastructure_data,
    parse_windows_update_log,
    parse_cbs_log
)
from utils.log_parser import WindowsPatchLogParser
from config import CRITICAL_CVSS_THRESHOLD


class PatchAnalyzerAgent:
    """Agent responsible for patch compliance analysis"""
    
    def __init__(self, system_name: str):
        self.system_name = system_name
        self.infrastructure = get_infrastructure_data()
        self.system_info = self.infrastructure.get("systems", {}).get(system_name, {})
    
    def analyze(self, include_cbs: bool = True) -> Dict[str, any]:
        """
        Perform comprehensive patch analysis
        
        Args:
            include_cbs: Whether to include CBS.log analysis
            
        Returns:
            Analysis results dictionary
        """
        results = {
            'system': self.system_name,
            'compliance_status': 'unknown',
            'missing_patches': [],
            'failed_patches': [],
            'critical_items': [],
            'recommendations': []
        }
        
        # Load log data
        wu_log_path = self.system_info.get('logs', {}).get('windows_update')
        cbs_log_path = self.system_info.get('logs', {}).get('cbs')
        
        wu_entries = parse_windows_update_log(wu_log_path) if wu_log_path else []
        cbs_entries = parse_cbs_log(cbs_log_path) if (cbs_log_path and include_cbs) else []
        
        # Extract and analyze operations
        all_entries = wu_entries + cbs_entries
        operations = WindowsPatchLogParser.extract_patch_operations(all_entries)
        patterns = WindowsPatchLogParser.identify_failure_patterns(operations)
        metrics = WindowsPatchLogParser.calculate_patch_metrics(operations)
        
        # Prepare context for AI analysis
        prompt_template = load_prompt_template("patch_analysis_prompt")
        context = {
            'system_name': self.system_name,
            'os_version': self.system_info.get('os_version'),
            'last_scan': self.system_info.get('last_patch_scan'),
            'operations_count': len(operations),
            'metrics': metrics,
            'failed_by_error': {k: len(v) for k, v in patterns['by_error_code'].items()},
            'failed_kbs': list(patterns['by_kb_article'].keys()),
            'critical_threshold': CRITICAL_CVSS_THRESHOLD
        }
        
        # Generate AI analysis
        prompt = prompt_template.format(**{k: str(v) for k, v in context.items()})
        ai_response = llm_client.generate_structured(
            prompt=prompt,
            schema_description="""{
                "compliance_status": "COMPLIANT|NON_COMPLIANT|PARTIAL",
                "missing_patches": [{"kb": "KB123456", "title": "...", "cvss": 8.5, "priority": "high"}],
                "failed_patches": [{"kb": "KB789012", "error_code": "0x8024402F", "failure_reason": "..."}],
                "critical_items": [{"item": "...", "risk": "...", "action": "..."}],
                "recommendations": ["Step 1...", "Step 2..."],
                "summary": "Executive summary text"
            }"""
        )
        
        # Merge results
        if 'error' not in ai_response:
            results.update(ai_response)
        
        # Add metrics
        results['metrics'] = metrics
        results['failure_patterns'] = {
            'top_errors': list(patterns['by_error_code'].keys())[:5],
            'recurring_kbs': [k for k, v in patterns['by_kb_article'].items() if len(v) > 1]
        }
        
        # Save report
        report_content = self._format_markdown_report(results)
        report_path = save_markdown_report("patch_analysis", report_content, self.system_name)
        results['report_path'] = str(report_path)
        
        return results
    
    def _format_markdown_report(self, data: Dict) -> str:
        """Format analysis results as markdown report"""
        return f"""# 🔍 Patch Analysis Report: {data['system']}

**Generated:** {data.get('generated', 'N/A')}  
**Compliance Status:** `{data.get('compliance_status', 'UNKNOWN')}`

---

## 📊 Summary
{data.get('summary', 'No summary available')}

## 📈 Metrics
| Metric | Value |
|--------|-------|
| Total Operations | {data.get('metrics', {}).get('total_operations', 0)} |
| Success Rate | {data.get('metrics', {}).get('success_rate', 0):.1f}% |
| Failure Rate | {data.get('metrics', {}).get('failure_rate', 0):.1f}% |
| Unique KBs | {data.get('metrics', {}).get('unique_kbs', 0)} |

## ⚠️ Missing Patches
{self._format_patch_list(data.get('missing_patches', []))}

## ❌ Failed Patches
{self._format_failed_list(data.get('failed_patches', []))}

## 🔴 Critical Items Requiring Attention
{self._format_critical_items(data.get('critical_items', []))}

## ✅ Recommended Actions
{self._format_recommendations(data.get('recommendations', []))}

---
*Report generated by GenAI Windows Patch Analyzer*
"""
    
    @staticmethod
    def _format_patch_list(patches: List[Dict]) -> str:
        if not patches:
            return "✅ No missing critical patches detected"
        
        lines = ["| KB Article | Title | CVSS | Priority |", "|------------|-------|------|----------|"]
        for p in patches:
            cvss = p.get('cvss', 'N/A')
            priority = '🔴' if p.get('priority') == 'critical' else '🟡' if p.get('priority') == 'high' else '🟢'
            lines.append(f"| {p.get('kb', 'N/A')} | {p.get('title', 'N/A')[:40]}... | {cvss} | {priority} |")
        return "\n".join(lines)
    
    @staticmethod
    def _format_failed_list(failures: List[Dict]) -> str:
        if not failures:
            return "✅ No recent patch failures detected"
        
        lines = ["| KB Article | Error Code | Reason |", "|------------|------------|--------|"]
        for f in failures:
            lines.append(f"| {f.get('kb', 'N/A')} | `{f.get('error_code', 'N/A')}` | {f.get('failure_reason', 'Unknown')[:50]}... |")
        return "\n".join(lines)
    
    @staticmethod
    def _format_critical_items(items: List[Dict]) -> str:
        if not items:
            return "✅ No critical items requiring immediate attention"
        
        return "\n".join([f"- **{i.get('item', 'Unknown')}**: {i.get('risk', 'N/A')}\n  → Action: {i.get('action', 'N/A')}" 
                         for i in items])
    
    @staticmethod
    def _format_recommendations(recs: List[str]) -> str:
        if not recs:
            return "No additional recommendations at this time"
        return "\n".join([f"{i+1}. {rec}" for i, rec in enumerate(recs)])