"""
Remediation Generator Agent - Creates step-by-step fix procedures
"""
from typing import Dict, List, Optional
from utils.llm_client import llm_client
from utils.file_handler import (
    load_prompt_template,
    save_markdown_report,
    get_error_code_database
)


class RemediationGeneratorAgent:
    """Agent for generating automated remediation runbooks"""
    
    # Standard remediation procedures library
    REMEDIATION_LIBRARY = {
        "reset_windows_update": {
            "title": "Reset Windows Update Components",
            "steps": [
                "Stop Windows Update services: `net stop wuauserv`, `net stop cryptSvc`, `net stop bits`, `net stop msiserver`",
                "Rename SoftwareDistribution folder: `ren C:\\Windows\\SoftwareDistribution SoftwareDistribution.old`",
                "Rename catroot2 folder: `ren C:\\Windows\\System32\\catroot2 catroot2.old`",
                "Reset service permissions: `sc.exe sdset wuauserv D:(A;;CCLCSWRPWPDTLOCRRC;;;SY)(A;;CCDCLCSWRPWPDTLOCRSDRCWDWO;;;BA)(A;;CCLCSWLOCRRC;;;AU)(A;;CCLCSWRPWPDTLOCRRC;;;PU)`",
                "Restart services: `net start wuauserv`, `net start cryptSvc`, `net start bits`, `net start msiserver`",
                "Force update detection: `wuauclt /detectnow /updatenow`"
            ],
            "validation": "Run `Get-WindowsUpdateLog` and verify no errors; check Windows Update UI for successful scan"
        },
        "clear_software_distribution": {
            "title": "Clear SoftwareDistribution Cache",
            "steps": [
                "Stop Windows Update service: `net stop wuauserv`",
                "Navigate to cache: `cd C:\\Windows\\SoftwareDistribution\\Download`",
                "Delete contents: `del /q /f /s *`",
                "Restart service: `net start wuauserv`",
                "Trigger detection: `wuauclt /detectnow`"
            ],
            "validation": "Verify Download folder is empty; Windows Update should re-download needed files"
        },
        "fix_component_store": {
            "title": "Repair Component Store (CBS)",
            "steps": [
                "Run DISM health check: `DISM /Online /Cleanup-Image /CheckHealth`",
                "Scan for corruption: `DISM /Online /Cleanup-Image /ScanHealth`",
                "Repair image: `DISM /Online /Cleanup-Image /RestoreHealth`",
                "Run SFC scan: `sfc /scannow`",
                "Reboot system if prompted"
            ],
            "validation": "SFC should report 'no integrity violations'; DISM should complete successfully"
        },
        "network_troubleshooting": {
            "title": "Network Configuration Fixes",
            "steps": [
                "Flush DNS: `ipconfig /flushdns`",
                "Reset Winsock: `netsh winsock reset`",
                "Reset TCP/IP: `netsh int ip reset`",
                "Verify WSUS/GPO settings: `gpresult /r | findstr -i windowsupdate`",
                "Test connectivity: `Test-NetConnection -ComputerName <wsus-server> -Port 8530`",
                "Check proxy settings: `netsh winhttp show proxy`"
            ],
            "validation": "Successful ping/HTTP test to update server; Windows Update scan completes"
        },
        "rollback_procedure": {
            "title": "Patch Rollback Procedure",
            "steps": [
                "Identify problematic KB: `Get-HotFix | Where-Object InstalledOn -gt (Get-Date).AddDays(-7)`",
                "Stop dependent services if needed",
                "Uninstall via DISM: `DISM /Online /Remove-Package /PackageName:Package_for_KB123456~...`",
                "Alternative: `wusa /uninstall /kb:123456 /quiet /norestart`",
                "Verify removal: `Get-HotFix -Id KB123456` should return error",
                "Document rollback in change management system"
            ],
            "validation": "KB no longer listed in installed updates; system stability confirmed"
        }
    }
    
    def __init__(self, system_name: str):
        self.system_name = system_name
        self.error_db = get_error_code_database()
    
    def generate_runbook(
        self, 
        failure_diagnosis: Dict,
        priority: str = "high"
    ) -> Dict[str, any]:
        """
        Generate step-by-step remediation runbook
        
        Args:
            failure_diagnosis: Output from FailureDiagnosisAgent
            priority: Remediation priority (critical/high/medium/low)
            
        Returns:
            Runbook with procedures, commands, and validation steps
        """
        results = {
            'system': self.system_name,
            'priority': priority,
            'procedures': [],
            'estimated_rto': None,
            'rollback_plan': {'triggers': [], 'procedure': []},
            'pre_checks': [],
            'rto_tips': [],
            'validation_steps': []
        }
        
        # Select relevant remediation templates based on diagnosis
        root_causes = failure_diagnosis.get('root_causes', [])
        error_codes = failure_diagnosis.get('analyzed_errors', [])
        
        selected_procedures = self._select_procedures(root_causes, error_codes)
        
        # Build procedure list with customization
        for proc_key in selected_procedures:
            if proc_key in self.REMEDIATION_LIBRARY:
                proc_template = self.REMEDIATION_LIBRARY[proc_key]
                results['procedures'].append({
                    'name': proc_template['title'],
                    'key': proc_key,
                    'steps': proc_template['steps'],
                    'validation': proc_template['validation'],
                    'estimated_time': self._estimate_time(proc_key),
                    'risk_level': self._assess_risk(proc_key)
                })
        
        # Generate AI-enhanced custom steps if needed
        if failure_diagnosis.get('next_steps'):
            prompt_template = load_prompt_template("remediation_prompt")
            context = {
                'system_name': self.system_name,
                'diagnosis_summary': failure_diagnosis.get('summary', ''),
                'root_causes': [rc.get('cause') for rc in root_causes],
                'error_codes': error_codes,
                'existing_procedures': [p['name'] for p in results['procedures']],
                'priority': priority
            }
            
            prompt = prompt_template.format(**{k: str(v) for k, v in context.items()})
            ai_response = llm_client.generate_structured(
                prompt=prompt,
                schema_description="""{
                    "custom_steps": [{"step": "...", "command": "...", "notes": "..."}],
                    "pre_checks": ["check1", "check2"],
                    "post_validation": ["validation1", "validation2"],
                    "rollback_triggers": ["condition1", "condition2"],
                    "rto_optimization_tips": ["tip1", "tip2"],
                    "estimated_total_time": "45 minutes"
                }"""
            )
            
            if 'error' not in ai_response:
                # Integrate AI suggestions
                if ai_response.get('custom_steps'):
                    results['procedures'].append({
                        'name': 'Custom Remediation Steps',
                        'key': 'custom',
                        'steps': [f"{s.get('step')}\n```powershell\n{s.get('command', '')}\n```\n*Note: {s.get('notes', '')}*" 
                                 for s in ai_response['custom_steps']],
                        'validation': "\n".join(ai_response.get('post_validation', [])),
                        'estimated_time': ai_response.get('estimated_total_time'),
                        'risk_level': 'medium'
                    })
                
                results['pre_checks'] = ai_response.get('pre_checks', [])
                results['rollback_plan'] = {
                    'triggers': ai_response.get('rollback_triggers', []),
                    'procedure': self.REMEDIATION_LIBRARY['rollback_procedure']['steps']
                }
                results['rto_tips'] = ai_response.get('rto_optimization_tips', [])
                results['estimated_rto'] = ai_response.get('estimated_total_time')
        
        # Add standard validation steps
        results['validation_steps'] = [
            "Verify Windows Update service status: `Get-Service wuauserv`",
            "Run update detection: `wuauclt /detectnow /updatenow`",
            "Check for pending reboots: `Get-ComputerInfo | Select-Object WindowsProductName, OsVersion`",
            "Review Event Viewer: Applications and Services Logs > Microsoft > Windows > WindowsUpdateClient",
            "Confirm patch installation: `Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 5`"
        ]
        
        # Save runbook report
        report_content = self._format_markdown_runbook(results)
        report_path = save_markdown_report("remediation_runbook", report_content, self.system_name)
        results['report_path'] = str(report_path)
        
        return results
    
    def _select_procedures(self, root_causes: List[Dict], error_codes: List[str]) -> List[str]:
        """Map diagnosis to appropriate remediation procedures"""
        procedures = []
        
        cause_keywords = " ".join([rc.get('cause', '').lower() for rc in root_causes])
        
        # Rule-based mapping
        if any(kw in cause_keywords for kw in ['corrupt', 'component store', 'cbs', 'sfc']):
            procedures.append('fix_component_store')
        
        if any(kw in cause_keywords for kw in ['network', 'timeout', 'connection', 'wsus']):
            procedures.append('network_troubleshooting')
        
        if any(kw in cause_keywords for kw in ['pending', 'reboot', 'restart']):
            procedures.append('reset_windows_update')  # Includes reboot handling
        
        # Error code based mapping
        for ec in error_codes:
            if ec in ['0x8024402F', '0x800F0922']:
                if 'network_troubleshooting' not in procedures:
                    procedures.append('network_troubleshooting')
            elif ec in ['0x80073712', '0x80070BC9']:
                if 'fix_component_store' not in procedures:
                    procedures.append('fix_component_store')
            elif ec in ['0x80240017', '0x80070005']:
                if 'reset_windows_update' not in procedures:
                    procedures.append('reset_windows_update')
        
        # Always include cache clear as general fix
        if 'clear_software_distribution' not in procedures:
            procedures.append('clear_software_distribution')
        
        return procedures[:4]  # Limit to top 4 procedures
    
    @staticmethod
    def _estimate_time(proc_key: str) -> str:
        """Estimate execution time for procedure"""
        estimates = {
            'reset_windows_update': '10-15 minutes',
            'clear_software_distribution': '5-10 minutes', 
            'fix_component_store': '20-45 minutes',
            'network_troubleshooting': '10-20 minutes',
            'rollback_procedure': '15-30 minutes',
            'custom': 'variable'
        }
        return estimates.get(proc_key, '15-30 minutes')
    
    @staticmethod
    def _assess_risk(proc_key: str) -> str:
        """Assess risk level of procedure"""
        risks = {
            'reset_windows_update': 'low',
            'clear_software_distribution': 'low',
            'fix_component_store': 'medium',  # DISM/SFC can be invasive
            'network_troubleshooting': 'low',
            'rollback_procedure': 'high',  # Removing patches can impact security
            'custom': 'medium'
        }
        return risks.get(proc_key, 'medium')
    
    def _format_markdown_runbook(self, data: Dict) -> str:
        """Format remediation runbook as markdown"""
        return f"""# 🔧 Remediation Runbook: {data['system']}

**Priority:** `{data['priority'].upper()}`  
**Estimated RTO:** {data.get('estimated_rto', 'TBD')}  
**Generated:** Automated procedure based on failure diagnosis

---

## ⚠️ Pre-Execution Checklist
{self._format_checklist(data.get('pre_checks', [
    "✅ Backup system state or create restore point",
    "✅ Document current patch status",
    "✅ Notify stakeholders of maintenance window",
    "✅ Verify administrative privileges"
]))}

## 🔄 Remediation Procedures

{self._format_procedures(data.get('procedures', []))}

## ✅ Post-Remediation Validation
{self._format_checklist(data.get('validation_steps', []))}

## 🔄 Rollback Plan
**Triggers for Rollback:**
{self._format_list(data.get('rollback_plan', {}).get('triggers', ['Procedure fails after 2 attempts', 'New errors appear in logs', 'System instability detected']))}

**Rollback Procedure:**
{self._format_steps(self.REMEDIATION_LIBRARY['rollback_procedure']['steps'])}

## ⚡ RTO Optimization Tips
{self._format_list(data.get('rto_tips', [
    "Run procedures during off-peak hours to reduce resource contention",
    "Use PowerShell remoting for parallel execution across multiple systems",
    "Pre-download patches to local cache when bandwidth allows",
    "Document each step for future automation opportunities"
]))}

---

> 📋 **Execution Notes:**
> - Test procedures in non-production environment first when possible
> - Monitor system resources during DISM/SFC operations
> - Keep change management tickets updated throughout execution
> - Escalate if procedures exceed estimated time by >50%

*Runbook generated by GenAI Windows Patch Analyzer*
"""
    
    @staticmethod
    def _format_procedures(procedures: List[Dict]) -> str:
        if not procedures:
            return "No procedures defined"
        
        sections = []
        for i, proc in enumerate(procedures, 1):
            risk_icon = "🔴" if proc.get('risk_level') == 'high' else "🟡" if proc.get('risk_level') == 'medium' else "🟢"
            sections.append(f"""### {i}. {risk_icon} {proc.get('name')}
**Estimated Time:** {proc.get('estimated_time')} | **Risk:** {proc.get('risk_level', 'unknown').upper()}

**Steps:**
{RemediationGeneratorAgent._format_steps(proc.get('steps', []))}

**Validation:**
> {proc.get('validation', 'No specific validation defined')}
""")
        return "\n".join(sections)
    
    @staticmethod
    def _format_steps(steps: List[str]) -> str:
        return "\n".join([f"{i+1}. {step}" for i, step in enumerate(steps)])
    
    @staticmethod
    def _format_checklist(items: List[str]) -> str:
        return "\n".join([f"- [ ] {item}" for item in items])
    
    @staticmethod
    def _format_list(items: List[str]) -> str:
        return "\n".join([f"- {item}" for item in items])