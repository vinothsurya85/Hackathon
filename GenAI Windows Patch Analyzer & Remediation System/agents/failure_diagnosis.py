"""
Failure Diagnosis Agent - AI-powered root cause analysis for patch failures
"""
from typing import Dict, List, Optional
from utils.llm_client import llm_client
from utils.file_handler import (
    load_prompt_template,
    save_markdown_report,
    get_error_code_database,
    get_known_scenarios,
    parse_windows_update_log,
    parse_cbs_log
)
from utils.log_parser import WindowsPatchLogParser


class FailureDiagnosisAgent:
    """Agent for diagnosing Windows Update patch failures"""
    
    # Common Windows Update error codes reference
    COMMON_ERRORS = {
        "0x8024402F": "Connection timeout - WSUS/server unreachable",
        "0x80070BC9": "Pending reboot required before installation",
        "0x80070005": "Access denied - permission issue",
        "0x80073712": "Component store corruption",
        "0x800F0922": "VPN/secure connection interference",
        "0x80240017": "Applicable update not found",
    }
    
    def __init__(self, system_name: str):
        self.system_name = system_name
        self.error_db = get_error_code_database()
        self.scenarios = get_known_scenarios()
    
    def diagnose(self, error_codes: List[str] = None, kb_articles: List[str] = None) -> Dict[str, any]:
        """Perform root cause analysis on patch failures"""
        results = {
            'system': self.system_name,
            'analyzed_errors': error_codes or [],
            'root_causes': [],
            'confidence_scores': {},
            'remediation_hints': [],
            'pattern_matches': []
        }
        
        # Load and parse logs
        wu_entries = parse_windows_update_log(f"C:/Windows/Logs/WindowsUpdate/WindowsUpdate.log")
        cbs_entries = parse_cbs_log(f"C:/Windows/Logs/CBS/CBS.log")
        
        operations = WindowsPatchLogParser.extract_patch_operations(wu_entries + cbs_entries)
        failures = [op for op in operations if op.get('status') == 'failed']
        
        # Filter to requested errors/KBs if specified
        if error_codes:
            failures = [f for f in failures if f.get('error_code') in error_codes]
        if kb_articles:
            failures = [f for f in failures if f.get('kb_article') in kb_articles]
        
        # Enrich failures with error database info
        for failure in failures:
            ec = failure.get('error_code', '')
            failure['error_description'] = self.error_db.get('codes', {}).get(ec, {}).get('description') or \
                                          self.COMMON_ERRORS.get(ec, 'Unknown error')
            failure['suggested_fix'] = self.error_db.get('codes', {}).get(ec, {}).get('remediation')
        
        # Check against known scenarios
        pattern_matches = []
        for scenario in self.scenarios:
            if self._match_scenario(failures, scenario):
                pattern_matches.append({
                    'scenario_id': scenario.get('id'),
                    'name': scenario.get('name'),
                    'confidence': scenario.get('confidence', 0.8),
                    'description': scenario.get('description')
                })
                results['remediation_hints'].extend(scenario.get('remediation_steps', []))
        
        results['pattern_matches'] = pattern_matches
        
        # Prepare AI diagnosis prompt
        prompt_template = load_prompt_template("failure_diagnosis_prompt")
        context = {
            'system_name': self.system_name,
            'failure_count': len(failures),
            'unique_errors': list(set(f.get('error_code') for f in failures if f.get('error_code'))),
            'unique_kbs': list(set(f.get('kb_article') for f in failures if f.get('kb_article'))),
            'error_details': [
                f"{f.get('kb_article', 'N/A')}: {f.get('error_code')} - {f.get('error_description')}"
                for f in failures[:10]
            ],
            'matched_patterns': [p['name'] for p in pattern_matches],
            'common_causes': [
                "Network connectivity issues",
                "Corrupt Windows Update components", 
                "Disk space constraints",
                "Antivirus/Security software interference",
                "Group Policy restrictions",
                "Pending system reboot",
                "Component store corruption"
            ]
        }
        
        # Generate AI diagnosis
        prompt = prompt_template.format(**{k: str(v) for k, v in context.items()})
        ai_response = llm_client.generate_structured(
            prompt=prompt,
            schema_description="""{
                "root_causes": [{"cause": "...", "evidence": "...", "confidence": 0.95}],
                "primary_root_cause": "Most likely cause",
                "contributing_factors": ["factor1", "factor2"],
                "diagnostic_commands": ["command1", "command2"],
                "next_steps": ["step1", "step2"],
                "estimated_resolution_time": "15-30 minutes",
                "summary": "Executive diagnosis summary"
            }"""
        )
        
        # Merge AI results
        if 'error' not in ai_response:
            results.update(ai_response)
            # Normalize root_causes items to ensure consistent keys
            normalized_rc = []
            for rc in results.get('root_causes', []):
                if isinstance(rc, str):
                    normalized = {'cause': rc, 'evidence': '', 'confidence': 0.5}
                elif isinstance(rc, dict):
                    normalized = {
                        'cause': rc.get('cause') or rc.get('name') or 'Unknown',
                        'evidence': rc.get('evidence', '') or rc.get('details', ''),
                        'confidence': float(rc.get('confidence', 0.5)) if rc.get('confidence') is not None else 0.5
                    }
                else:
                    normalized = {'cause': str(rc), 'evidence': '', 'confidence': 0.5}
                normalized_rc.append(normalized)

            results['root_causes'] = normalized_rc
            # Populate confidence_scores mapping
            for rc in results.get('root_causes', []):
                results['confidence_scores'][rc.get('cause')] = rc.get('confidence', 0.5)
            # Ensure a primary root cause is present
            if not results.get('primary_root_cause') and results.get('root_causes'):
                results['primary_root_cause'] = results['root_causes'][0].get('cause')
        
        results['failure_details'] = failures[:20]
        
        # Save diagnosis report
        report_content = self._format_markdown_report(results)
        report_path = save_markdown_report("failure_diagnosis", report_content, self.system_name)
        results['report_path'] = str(report_path)
        
        return results
    
    def _match_scenario(self, failures: List[Dict], scenario: Dict) -> bool:
        """Check if failures match a known scenario pattern"""
        scenario_errors = scenario.get('error_codes', [])
        scenario_kbs = scenario.get('kb_articles', [])
        scenario_components = scenario.get('components', [])
        
        for f in failures:
            if (f.get('error_code') in scenario_errors or
                f.get('kb_article') in scenario_kbs or
                f.get('component') in scenario_components):
                return True
        return False
    
    def _format_markdown_report(self, data: Dict) -> str:
        """Format diagnosis as markdown report"""
        return f"""# 🩺 Failure Diagnosis Report: {data['system']}

**Primary Root Cause:** {data.get('primary_root_cause', 'Under investigation')}  
**Estimated Resolution Time:** {data.get('estimated_resolution_time', 'N/A')}

---

## 📋 Executive Summary
{data.get('summary', 'No summary available')}

## 🔍 Analyzed Failures
| KB Article | Error Code | Description |
|------------|------------|-------------|
{self._format_failure_table(data.get('failure_details', []))}

## 🎯 Identified Root Causes
{self._format_root_causes(data.get('root_causes', []))}

### Confidence Scores
{self._format_confidence_scores(data.get('confidence_scores', {}))}

## 🔗 Pattern Matches
{self._format_pattern_matches(data.get('pattern_matches', []))}

## 🛠️ Diagnostic Commands
```powershell
{self._format_commands(data.get('diagnostic_commands', []))}
```

---

## 🔜 Next Steps
{self._format_list(data.get('next_steps', []))}

## 💡 Recommendations
{self._format_list(data.get('contributing_factors', []))}

---
*Report generated by GenAI Windows Patch Failure Diagnosis*
"""

    @staticmethod
    def _format_failure_table(failures: List[Dict]) -> str:
        if not failures:
            return "| No failures found | | |"
        rows = []
        for f in failures:
            kb = f.get('kb_article', 'N/A')
            code = f.get('error_code', 'N/A')
            desc = f.get('error_description', f.get('raw', ''))
            rows.append(f"| {kb} | {code} | {desc} |")
        return "\n".join(rows)

    @staticmethod
    def _format_root_causes(root_causes: List[Dict]) -> str:
        if not root_causes:
            return "*No root causes identified*"
        return "\n".join([f"- **{rc.get('cause', 'Unknown')}**: {rc.get('evidence', '')}" for rc in root_causes])

    @staticmethod
    def _format_confidence_scores(scores: Dict) -> str:
        if not scores:
            return "*No confidence scores available*"
        return "\n".join([f"- {k}: {v:.2f}" for k, v in scores.items()])

    @staticmethod
    def _format_pattern_matches(matches: List[Dict]) -> str:
        if not matches:
            return "*No pattern matches detected*"
        return "\n".join([f"- **{m.get('name', 'Unnamed')}** (confidence: {m.get('confidence', 0)}): {m.get('description', '')}" for m in matches])

    @staticmethod
    def _format_commands(commands: List[str]) -> str:
        if not commands:
            return "# No diagnostic commands available"
        return "\n".join(commands)

    @staticmethod
    def _format_list(items: List[str]) -> str:
        if not items:
            return "*None*"
        return "\n".join([f"- {i}" for i in items])