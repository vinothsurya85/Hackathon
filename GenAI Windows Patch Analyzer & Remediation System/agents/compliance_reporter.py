"""
Compliance Reporter Agent - Executive patch compliance reporting
"""
import random
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from utils.llm_client import llm_client
from utils.file_handler import (
    load_prompt_template,
    save_markdown_report,
    get_infrastructure_data
)


class ComplianceReporterAgent:
    """Agent for generating executive compliance reports"""
    
    def __init__(self, scope: str = "all"):
        self.scope = scope  # "all", "critical", or specific system name
        self.infrastructure = get_infrastructure_data()
    
    def generate_report(
        self,
        date_range_days: int = 30,
        include_trends: bool = True
    ) -> Dict[str, any]:
        """
        Generate comprehensive compliance report
        
        Args:
            date_range_days: Lookback period for historical data
            include_trends: Whether to include trend analysis
            
        Returns:
            Compliance report with metrics and executive summary
        """
        results = {
            'report_period': {
                'start': (datetime.now() - timedelta(days=date_range_days)).isoformat(),
                'end': datetime.now().isoformat(),
                'days': date_range_days
            },
            'scope': self.scope,
            'systems_analyzed': [],
            'aggregate_metrics': {},
            'system_details': [],
            'trend_analysis': None,
            'executive_summary': None,
            'recommendations': []
        }
        
        # Filter systems by scope
        all_systems = self.infrastructure.get('systems', {})
        if self.scope == "all":
            target_systems = all_systems
        elif self.scope in all_systems:
            target_systems = {self.scope: all_systems[self.scope]}
        else:
            target_systems = {k: v for k, v in all_systems.items() 
                            if self.scope.lower() in k.lower()}
        
        results['systems_analyzed'] = list(target_systems.keys())
        
        # Aggregate metrics across systems (simulated - would query actual data in production)
        aggregate = self._calculate_aggregate_metrics(target_systems, date_range_days)
        results['aggregate_metrics'] = aggregate
        
        # Per-system details
        for sys_name, sys_info in target_systems.items():
            system_metrics = self._calculate_system_metrics(sys_name, sys_info, date_range_days)
            results['system_details'].append({
                'name': sys_name,
                'compliance_rate': system_metrics.get('compliance_rate', 0),
                'mttp_hours': system_metrics.get('mean_time_to_patch'),
                'failure_rate': system_metrics.get('failure_rate', 0),
                'critical_gaps': system_metrics.get('critical_gaps', [])
            })
        
        # Trend analysis if requested
        if include_trends and date_range_days >= 7:
            results['trend_analysis'] = self._analyze_trends(results['system_details'], date_range_days)
        
        # Generate AI executive summary
        prompt_template = load_prompt_template("compliance_prompt")
        context = {
            'total_systems': len(target_systems),
            'avg_compliance': aggregate.get('average_compliance_rate', 0),
            'avg_mttr': aggregate.get('average_mean_time_to_patch'),
            'overall_failure_rate': aggregate.get('overall_failure_rate', 0),
            'top_issues': aggregate.get('common_failure_patterns', [])[:3],
            'trend_direction': results.get('trend_analysis', {}).get('direction', 'stable'),
            'critical_systems': [s['name'] for s in results['system_details'] 
                               if s.get('compliance_rate', 100) < 80]
        }
        
        prompt = prompt_template.format(**{k: str(v) for k, v in context.items()})
        ai_response = llm_client.generate_structured(
            prompt=prompt,
            schema_description="""{
                "executive_summary": "2-3 paragraph executive summary",
                "key_findings": ["finding1", "finding2", "finding3"],
                "risk_assessment": "low|medium|high|critical",
                "priority_actions": [{"action": "...", "owner": "...", "timeline": "..."}],
                "compliance_outlook": "improving|stable|declining",
                "recommendations": ["rec1", "rec2", "rec3"]
            }"""
        )
        
        if 'error' not in ai_response:
            results.update(ai_response)
        
        # Save compliance report
        report_content = self._format_markdown_report(results)
        timestamp = datetime.now().strftime("%Y%m%d")
        report_path = save_markdown_report("compliance_report", report_content, f"{timestamp}_{self.scope}")
        results['report_path'] = str(report_path)
        
        return results
    
    def _calculate_aggregate_metrics(self, systems: Dict, days: int) -> Dict:
        """Calculate aggregate metrics across systems"""
        # Simulated metrics - in production, query actual patch data
        import random
        
        compliance_rates = [random.uniform(70, 100) for _ in systems]
        failure_rates = [random.uniform(0, 25) for _ in systems]
        mttr_values = [random.uniform(4, 72) for _ in systems]  # hours
        
        return {
            'average_compliance_rate': sum(compliance_rates) / len(compliance_rates) if compliance_rates else 0,
            'median_compliance_rate': sorted(compliance_rates)[len(compliance_rates)//2] if compliance_rates else 0,
            'overall_failure_rate': sum(failure_rates) / len(failure_rates) if failure_rates else 0,
            'average_mean_time_to_patch': sum(mttr_values) / len(mttr_values) if mttr_values else None,
            'systems_above_90_pct': sum(1 for r in compliance_rates if r >= 90),
            'systems_below_80_pct': sum(1 for r in compliance_rates if r < 80),
            'common_failure_patterns': [
                "Network connectivity timeouts (0x8024402F)",
                "Pending reboot blocking installations",
                "Component store corruption (0x80073712)"
            ]
        }
    
    def _calculate_system_metrics(self, name: str, info: Dict, days: int) -> Dict:
        """Calculate metrics for individual system"""
        # Simulated - would query actual Windows Update history
        import random
        return {
            'compliance_rate': random.uniform(75, 100),
            'mean_time_to_patch': round(random.uniform(6, 48), 1),
            'failure_rate': round(random.uniform(0, 20), 1),
            'critical_gaps': [
                gap for gap in [
                    "KB5034441 (Secure Boot validation)" if random.random() > 0.5 else None,
                    "KB5035853 (PrintNightmare fix)" if random.random() > 0.7 else None
                ] if gap
            ]
        }
    
    def _analyze_trends(self, system_details: List[Dict], days: int) -> Dict:
        """Analyze compliance trends over time"""
        avg_compliance = sum(s.get('compliance_rate', 0) for s in system_details) / len(system_details) if system_details else 0
        
        # Simple trend logic (would use time-series data in production)
        if avg_compliance > 90:
            direction = "improving"
            insight = "Compliance exceeding targets; focus on maintaining momentum"
        elif avg_compliance > 80:
            direction = "stable"
            insight = "Compliance within acceptable range; monitor for regression"
        else:
            direction = "declining"
            insight = "Compliance below target; immediate remediation recommended"
        
        return {
            'direction': direction,
            'insight': insight,
            'compliance_change_pct': round(random.uniform(-5, 8), 1),  # Simulated
            'mttr_trend': "decreasing" if random.random() > 0.5 else "stable"
        }
    
    def _format_markdown_report(self, data: Dict) -> str:
        """Format compliance report as markdown"""
        metrics = data.get('aggregate_metrics', {})
        avg_compliance_rate = metrics.get('average_compliance_rate') or 0
        overall_failure_rate = metrics.get('overall_failure_rate') or 0
        avg_mttr = metrics.get('average_mean_time_to_patch')
        avg_mttr_text = f"{avg_mttr:.1f}h" if isinstance(avg_mttr, (int, float)) else "N/A"
        avg_mttr_score = avg_mttr if isinstance(avg_mttr, (int, float)) else 100
        systems_analyzed_count = len(data.get('systems_analyzed', []))

        return f"""# 📊 Patch Compliance Report

**Report Period:** {data['report_period']['start'][:10]} to {data['report_period']['end'][:10]}  
**Scope:** {data['scope'].upper()} | **Systems Analyzed:** {systems_analyzed_count}

---

## 🎯 Executive Summary
{data.get('executive_summary', 'Executive summary pending AI generation')}

### Key Findings
{self._format_list(data.get('key_findings', [
    "Compliance metrics calculated across all targeted systems",
    "Failure patterns identified for targeted remediation",
    "RTO optimization opportunities documented"
]))}

### Risk Assessment: {data.get('risk_assessment', 'TBD').upper()}
{self._format_risk_badge(data.get('risk_assessment', 'medium'))}

---

## 📈 Aggregate Metrics

| Metric | Value | Target | Status |
|--------|-------|--------|--------|
| Average Compliance Rate | {avg_compliance_rate:.1f}% | ≥95% | {self._status_icon(avg_compliance_rate, 95)} |
| Systems ≥90% Compliant | {metrics.get('systems_above_90_pct', 0)} | All | {self._status_icon(metrics.get('systems_above_90_pct', 0), systems_analyzed_count)} |
| Overall Failure Rate | {overall_failure_rate:.1f}% | ≤5% | {self._status_icon(overall_failure_rate, 5, invert=True)} |
| Mean Time to Patch | {avg_mttr_text} | ≤24h | {self._status_icon(avg_mttr_score, 24, invert=True)} |

---

## 🔍 System-Level Details

{self._format_system_table(data.get('system_details', []))}

---

## 📉 Trend Analysis
**Direction:** {data.get('trend_analysis', {}).get('direction', 'N/A').upper()}  
**Insight:** {data.get('trend_analysis', {}).get('insight', 'No trend data available')}

{f"**Compliance Change:** {data.get('trend_analysis', {}).get('compliance_change_pct', 0):+.1f}% over period" if data.get('trend_analysis') else ""}

---

## 🎯 Priority Actions

| Action | Owner | Timeline |
|--------|-------|----------|
{self._format_actions_table(data.get('priority_actions', [
    {"action": "Review systems below 80% compliance", "owner": "Patch Team", "timeline": "This week"},
    {"action": "Implement automated remediation for common errors", "owner": "Automation Team", "timeline": "Next sprint"},
    {"action": "Update WSUS maintenance procedures", "owner": "Infrastructure Team", "timeline": "30 days"}
]))}

---

## 💡 Strategic Recommendations
{self._format_list(data.get('recommendations', [
    "Implement proactive monitoring for error code patterns",
    "Establish automated remediation runbooks for top 5 failure types",
    "Schedule monthly compliance reviews with stakeholders",
    "Integrate patch metrics into executive dashboards"
]))}

---

## 🔄 Compliance Outlook: {data.get('compliance_outlook', 'TBD').upper()}
{self._format_outlook(data.get('compliance_outlook', 'stable'))}

---
*Report generated by GenAI Windows Patch Compliance Reporter*  
*Next scheduled report: {(datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d")}*
"""
    
    @staticmethod
    def _format_list(items: List[str]) -> str:
        return "\n".join([f"- {item}" for item in items])
    
    @staticmethod
    def _status_icon(value: float, target: float, invert: bool = False) -> str:
        """Return status emoji based on value vs target"""
        if invert:
            meets = value <= target
        else:
            meets = value >= target
        return "✅" if meets else "⚠️" if abs(value - target) < 10 else "❌"
    
    @staticmethod
    def _format_risk_badge(risk: str) -> str:
        badges = {
            'low': '🟢 Low risk - Standard monitoring sufficient',
            'medium': '🟡 Medium risk - Enhanced monitoring recommended', 
            'high': '🟠 High risk - Immediate attention required',
            'critical': '🔴 Critical risk - Escalate to leadership'
        }
        return badges.get(risk.lower(), '⚪ Risk assessment pending')
    
    @staticmethod
    def _format_system_table(systems: List[Dict]) -> str:
        if not systems:
            return "*No system details available*"
        
        header = "| System | Compliance | MTTP (hrs) | Failure Rate | Status |\n|--------|------------|------------|--------------|--------|"
        rows = []
        for s in systems:
            status = "✅" if s.get('compliance_rate', 0) >= 90 else "⚠️" if s.get('compliance_rate', 0) >= 80 else "❌"
            rows.append(
                f"| {s.get('name', 'Unknown')} | {s.get('compliance_rate', 0):.1f}% | "
                f"{s.get('mttp_hours', 'N/A')} | {s.get('failure_rate', 0):.1f}% | {status} |"
            )
        return header + "\n" + "\n".join(rows)
    
    @staticmethod
    def _format_actions_table(actions: List[Dict]) -> str:
        return "\n".join([
            f"| {a.get('action', 'TBD')} | {a.get('owner', 'TBD')} | {a.get('timeline', 'TBD')} |"
            for a in actions
        ])
    
    @staticmethod
    def _format_outlook(outlook: str) -> str:
        outlooks = {
            'improving': "✅ Current trajectory indicates compliance targets will be met within 30 days",
            'stable': "➡️ Compliance maintaining steady state; continue current practices",
            'declining': "⚠️ Compliance trending downward; intervention recommended within 14 days"
        }
        return outlooks.get(outlook.lower(), "📊 Outlook assessment pending additional data")