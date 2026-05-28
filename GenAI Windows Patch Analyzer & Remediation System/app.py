"""
GenAI Windows Patch Analyzer & Remediation System
Main Streamlit Application Entry Point
"""
import streamlit as st
from pathlib import Path
import json
from datetime import datetime

# Import components
from config import APP_TITLE, APP_ICON, CHAT_HISTORY_LIMIT
from utils.llm_client import llm_client
from utils.file_handler import get_infrastructure_data, save_markdown_report
from agents.patch_analyzer import PatchAnalyzerAgent
from agents.failure_diagnosis import FailureDiagnosisAgent
from agents.remediation_generator import RemediationGeneratorAgent
from agents.compliance_reporter import ComplianceReporterAgent


# Page configuration
st.set_page_config(
    page_title=APP_TITLE,
    page_icon=APP_ICON,
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better UX
st.markdown("""
<style>
    .report-header {font-size: 1.5rem; font-weight: bold; margin: 1rem 0;}
    .metric-card {background: #f0f2f6; padding: 1rem; border-radius: 0.5rem; margin: 0.5rem 0;}
    .success {color: #28a745;}
    .warning {color: #ffc107;}
    .error {color: #dc3545;}
    code {background: #f6f8fa; padding: 0.2rem 0.4rem; border-radius: 0.25rem;}
</style>
""", unsafe_allow_html=True)


def init_session_state():
    """Initialize Streamlit session state"""
    defaults = {
        'current_system': None,
        'selected_patches': [],
        'failure_logs': [],
        'last_diagnosis_context': None,
        'failure_scenario_results': [],
        'chat_history': [],
        'generated_reports': [],
        'ollama_status': False
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def check_ollama_connection():
    """Verify Ollama server availability"""
    if not st.session_state.ollama_status:
        st.session_state.ollama_status = llm_client.check_health()
    return st.session_state.ollama_status


def detect_intent(user_input: str) -> str:
    """Simple intent detection based on keywords"""
    input_lower = user_input.lower()
    
    if any(kw in input_lower for kw in ['analyze', 'status', 'compliance', 'missing', 'patch']):
        return 'analyze'
    elif any(kw in input_lower for kw in ['fail', 'error', 'diagnose', 'why', '0x']):
        return 'diagnose'
    elif any(kw in input_lower for kw in ['fix', 'remediate', 'runbook', 'resolve', 'how to']):
        return 'remediate'
    elif any(kw in input_lower for kw in ['report', 'summary', 'metrics', 'trend', 'executive']):
        return 'report'
    else:
        return 'general'


def route_to_agent(intent: str, system: str, context: dict) -> dict:
    """Route request to appropriate agent based on intent"""
    result = {'intent': intent, 'system': system, 'success': False, 'data': None, 'error': None}
    
    try:
        # Demo mode support: return synthetic data for UI MVP
        demo_mode = context.get('demo_mode')
        if intent == 'diagnose' and demo_mode in ('success', 'failure', 'all'):
            # Build demo payloads
            if demo_mode == 'success':
                data = {
                    'system': system,
                    'primary_root_cause': 'No critical failures detected',
                    'summary': 'All monitored updates applied successfully. Systems are healthy.',
                    'root_causes': [],
                    'confidence_scores': {},
                    'failure_details': [],
                    'pattern_matches': [],
                    'diagnostic_commands': []
                }
            elif demo_mode == 'failure':
                data = {
                    'system': system,
                    'primary_root_cause': 'Component store corruption',
                    'summary': 'Several updates failed due to component store errors and network timeouts.',
                    'root_causes': [
                        {'cause': 'Component store corruption', 'evidence': '0x80073712 observed in CBS logs', 'confidence': 0.92},
                        {'cause': 'Network timeouts', 'evidence': '0x8024402F during download', 'confidence': 0.78}
                    ],
                    'confidence_scores': {'Component store corruption': 0.92, 'Network timeouts': 0.78},
                    'failure_details': [
                        {'kb_article': 'KB5019999', 'error_code': '0x80073712', 'error_description': 'Component store corruption'},
                        {'kb_article': 'KB5020000', 'error_code': '0x8024402F', 'error_description': 'WSUS timeout'}
                    ],
                    'pattern_matches': [{'name': 'CBS Corruption', 'confidence': 0.9, 'description': 'Component store errors in CBS.log'}],
                    'diagnostic_commands': ['DISM /Online /Cleanup-Image /RestoreHealth', 'sfc /scannow']
                }
            else:  # all
                data = {
                    'system': system,
                    'primary_root_cause': 'Mixed findings (demo)',
                    'summary': 'Demo showing success and failure scenarios across systems.',
                    'root_causes': [
                        {'cause': 'Component store corruption', 'evidence': '0x80073712', 'confidence': 0.9},
                        {'cause': 'Pending reboot', 'evidence': 'Reboot required flag', 'confidence': 0.6},
                        {'cause': 'Network timeouts', 'evidence': '0x8024402F', 'confidence': 0.7}
                    ],
                    'confidence_scores': {'Component store corruption': 0.9, 'Pending reboot': 0.6, 'Network timeouts': 0.7},
                    'failure_details': [
                        {'kb_article': 'KB5011111', 'error_code': '0x80073712', 'error_description': 'Component store corruption'},
                        {'kb_article': 'KB5012222', 'error_code': '0x80070005', 'error_description': 'Access denied during install'},
                        {'kb_article': 'KB5013333', 'error_code': '0x8024402F', 'error_description': 'WSUS timeout'}
                    ],
                    'pattern_matches': [
                        {'name': 'CBS Corruption', 'confidence': 0.9, 'description': 'Component store errors'},
                        {'name': 'Pending Reboot Blockers', 'confidence': 0.6, 'description': 'Reboot required before install'}
                    ],
                    'diagnostic_commands': ['Get-WindowsUpdateLog', 'DISM /Online /Cleanup-Image /RestoreHealth']
                }

            result['data'] = data
            result['success'] = True
            return result
        if intent == 'analyze':
            agent = PatchAnalyzerAgent(system)
            result['data'] = agent.analyze()
            result['success'] = True
            
        elif intent == 'diagnose':
            agent = FailureDiagnosisAgent(system)
            # Extract error codes/KBs from context if available
            error_codes = context.get('error_codes', [])
            kb_articles = context.get('kb_articles', [])
            result['data'] = agent.diagnose(error_codes=error_codes, kb_articles=kb_articles)
            result['success'] = True
            
        elif intent == 'remediate':
            # Requires prior diagnosis - create a synthetic one if missing (MVP fallback)
            if not st.session_state.last_diagnosis_context:
                # Try to use demo_mode or infrastructure failure flags to synthesize a diagnosis
                demo_mode = context.get('demo_mode')
                infra = get_infrastructure_data()
                synthetic = None
                if demo_mode == 'failure' or (system and infra.get('systems', {}).get(system, {}).get('failure_scenario')):
                    synthetic = {
                        'system': system,
                        'summary': 'Auto-generated diagnosis (simulated failure)',
                        'root_causes': [
                            {'cause': 'Component store corruption', 'evidence': 'Simulated 0x80073712', 'confidence': 0.9}
                        ],
                        'analyzed_errors': ['0x80073712'],
                        'next_steps': ['Run DISM /RestoreHealth', 'Run sfc /scannow']
                    }
                else:
                    synthetic = {
                        'system': system,
                        'summary': 'Auto-generated diagnosis (no critical failures)',
                        'root_causes': [],
                        'analyzed_errors': [],
                        'next_steps': []
                    }

                st.session_state.last_diagnosis_context = synthetic

            agent = RemediationGeneratorAgent(system)
            result['data'] = agent.generate_runbook(
                failure_diagnosis=st.session_state.last_diagnosis_context,
                priority=context.get('priority', 'high')
            )
            result['success'] = True
            
        elif intent == 'report':
            scope = system if system != 'all' else 'all'
            agent = ComplianceReporterAgent(scope=scope)
            result['data'] = agent.generate_report(
                date_range_days=context.get('date_range', 30),
                include_trends=True
            )
            result['success'] = True
            
        else:
            # General query - use LLM directly
            response = llm_client.generate(
                prompt=f"User asked about Windows patching: {context.get('query', '')}\n\nProvide helpful guidance:",
                temperature=0.2
            )
            result['data'] = {'response': response}
            result['success'] = True
            
    except Exception as e:
        result['error'] = str(e)
    
    return result


def get_failure_scenario_systems() -> list:
    infra = get_infrastructure_data()
    return [name for name, info in infra.get('systems', {}).items() if info.get('failure_scenario')]


def run_failure_scenario_diagnostics(demo_mode: str = 'failure') -> list:
    results = []
    systems = get_failure_scenario_systems()
    for system in systems:
        response = route_to_agent('diagnose', system, {'demo_mode': demo_mode})
        if response.get('success') and response.get('data'):
            results.append(response['data'])
    return results


def render_failure_scenario_results(results: list):
    if not results:
        st.info('No failure scenario results are available.')
        return

    st.markdown('### 🚨 Failure Scenario Sweep Results')
    st.markdown(f'*Total systems evaluated:* {len(results)}')

    top_causes = {}
    for entry in results:
        for cause in entry.get('root_causes', []):
            top_causes[cause.get('cause', 'Unknown')] = top_causes.get(cause.get('cause', 'Unknown'), 0) + 1

    if top_causes:
        st.markdown('**Top root causes across failure servers:**')
        for cause, count in sorted(top_causes.items(), key=lambda x: x[1], reverse=True)[:5]:
            st.markdown(f'- {cause}: {count} servers')

    rows = []
    for entry in results:
        rows.append({
            'System': entry.get('system', 'N/A'),
            'Primary Root Cause': entry.get('primary_root_cause', 'N/A'),
            'Failures': len(entry.get('failure_details', [])),
            'Confidence': f"{max(entry.get('confidence_scores', {}).values(), default=0) * 100:.0f}%"
        })
    st.table(rows)


def render_chat_response(response: dict, intent: str):
    """Render agent response in chat interface"""
    if not response.get('success'):
        st.error(f"❌ Error: {response.get('error', 'Unknown error')}")
        return
    
    data = response.get('data', {})
    
    # Display report path if available
    if 'report_path' in data:
        st.success(f"✅ Report generated: `{Path(data['report_path']).name}`")
        with open(data['report_path'], 'r', encoding='utf-8') as f:
            report_content = f.read()
        st.download_button(
            label="📥 Download Report (Markdown)",
            data=report_content,
            file_name=Path(data['report_path']).name,
            mime="text/markdown"
        )
    
    # Display key insights based on intent
    if intent == 'analyze' and 'summary' in data:
        st.markdown(f"### 🔍 Analysis Summary\n{data['summary']}")
        if 'metrics' in data:
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Success Rate", f"{data['metrics'].get('success_rate', 0):.1f}%")
            with col2:
                st.metric("Failure Rate", f"{data['metrics'].get('failure_rate', 0):.1f}%")
            with col3:
                st.metric("Unique KBs", data['metrics'].get('unique_kbs', 0))
    
    elif intent == 'diagnose' and 'primary_root_cause' in data:
        st.markdown(f"### 🎯 Primary Root Cause\n**{data['primary_root_cause']}**")
        if 'confidence_scores' in data:
            st.markdown("#### Confidence Scores")
            for cause, conf in list(data['confidence_scores'].items())[:3]:
                st.progress(min(conf, 1.0), text=f"{cause}: {conf*100:.0f}%")
    
    elif intent == 'remediate' and 'procedures' in data:
        st.markdown(f"### 🔧 Remediation Procedures ({len(data['procedures'])} steps)")
        for i, proc in enumerate(data['procedures'][:3], 1):  # Show first 3
            with st.expander(f"{i}. {proc.get('name')} - {proc.get('estimated_time')}"):
                st.markdown(proc.get('steps', ['No steps defined'])[0][:200] + "...")
    
    elif intent == 'report' and 'executive_summary' in data:
        st.markdown(f"### 📊 Executive Summary\n{data['executive_summary']}")
        if 'aggregate_metrics' in data:
            m = data['aggregate_metrics']
            col1, col2 = st.columns(2)
            with col1:
                st.metric("Avg Compliance", f"{m.get('average_compliance_rate', 0):.1f}%")
                st.metric("Systems ≥90%", m.get('systems_above_90_pct', 0))
            with col2:
                st.metric("Failure Rate", f"{m.get('overall_failure_rate', 0):.1f}%")
                st.metric("Avg MTTP", f"{m.get('average_mean_time_to_patch', 0):.1f}h")
    
    # Show raw response for general queries
    elif 'response' in data:
        st.markdown(data['response'])


def main():
    """Main application entry point"""
    init_session_state()
    
    # Header
    st.title(f"{APP_ICON} {APP_TITLE}")
    st.markdown("*AI-powered Windows patch analysis, diagnosis, and remediation*")
    
    # Ollama status check
    if not check_ollama_connection():
        st.error("""
        🔴 **Ollama server not detected**
        
        Please ensure Ollama is running locally:
        ```bash
        ollama serve
        ```
        
        And pull the required model:
        ```bash
        ollama pull llama3.2
        ```
        """)
        st.stop()
    
    # Sidebar - System Selection
    with st.sidebar:
        st.header("🎯 Target System")
        
        infrastructure = get_infrastructure_data()
        systems = list(infrastructure.get('systems', {}).keys())
        
        selected_system = st.selectbox(
            "Select system to analyze",
            options=["all"] + systems,
            index=0 if "all" in ["all"] + systems else 0,
            key="system_selector"
        )
        
        st.session_state.current_system = selected_system if selected_system != "all" else None
        
        st.divider()
        
        st.header("⚙️ Analysis Options")
        priority = st.selectbox("Remediation Priority", ["critical", "high", "medium", "low"])
        date_range = st.slider("Report Date Range (days)", 7, 90, 30)
        demo_mode = st.selectbox("Demo Mode (MVP)", ["live", "success", "failure", "all"], index=0)
        
        st.divider()
        
        if st.button("🔄 Refresh System Data"):
            st.rerun()
    
    # Chat Interface
    st.subheader("💬 Patch Assistant")
    
    # Display chat history
    for message in st.session_state.chat_history[-CHAT_HISTORY_LIMIT:]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if "attachments" in message:
                for att in message["attachments"]:
                    st.caption(f"📎 {att}")
    
    # User input
    if prompt := st.chat_input("Ask about patch status, failures, or remediation..."):
        # Add user message to history
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # Process with AI
        with st.chat_message("assistant"):
            with st.spinner("🤖 Analyzing..."):
                intent = detect_intent(prompt)
                context = {
                    'query': prompt,
                    'priority': priority,
                    'date_range': date_range,
                    'demo_mode': demo_mode,
                    'error_codes': [],  # Could extract from prompt with regex
                    'kb_articles': []
                }
                
                response = route_to_agent(
                    intent=intent,
                    system=selected_system if selected_system != "all" else "all",
                    context=context
                )
                
                # Store diagnosis context for remediation flow
                if intent == 'diagnose' and response.get('success'):
                    st.session_state.last_diagnosis_context = response.get('data')
                
                # Render response
                render_chat_response(response, intent)
                
                # Add to history
                st.session_state.chat_history.append({
                    "role": "assistant", 
                    "content": f"✅ {intent.upper()} operation completed",
                    "attachments": [response.get('data', {}).get('report_path')] if response.get('data', {}).get('report_path') else []
                })
    
    # Quick Actions Panel
    with st.expander("⚡ Quick Actions", expanded=False):
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            if st.button("🔍 Analyze Patches", use_container_width=True):
                response = route_to_agent('analyze', selected_system if selected_system != 'all' else 'all', {})
                render_chat_response(response, 'analyze')
        
        with col2:
            if st.button("🩺 Diagnose Failures", use_container_width=True):
                response = route_to_agent('diagnose', selected_system if selected_system != 'all' else 'all', {'demo_mode': demo_mode})
                render_chat_response(response, 'diagnose')
        
        with col3:
            if st.button("🔧 Generate Runbook", use_container_width=True):
                response = route_to_agent('remediate', selected_system if selected_system != 'all' else 'all', {'priority': priority, 'demo_mode': demo_mode})
                render_chat_response(response, 'remediate')
        
        with col4:
            if st.button("📊 Compliance Report", use_container_width=True):
                response = route_to_agent('report', selected_system if selected_system != 'all' else 'all', {'date_range': date_range, 'demo_mode': demo_mode})
                render_chat_response(response, 'report')

    if st.button('🚨 Run Failure Scenario Sweep', use_container_width=True):
        st.session_state.failure_scenario_results = run_failure_scenario_diagnostics(demo_mode=demo_mode)
    
    if st.session_state.get('failure_scenario_results'):
        render_failure_scenario_results(st.session_state.failure_scenario_results)
    
    # Recent Reports Section
    if st.session_state.generated_reports:
        st.divider()
        st.subheader("📁 Recent Reports")
        for report in st.session_state.generated_reports[-5:]:
            st.caption(f"• {report}")


if __name__ == "__main__":
    main()