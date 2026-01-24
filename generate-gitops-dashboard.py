#!/usr/bin/env python3
"""
Generate a comprehensive HTML dashboard for GitOps documentation.
This script reads all markdown files and creates a single-page dashboard.
"""

import os
import json
from pathlib import Path
import base64

# Documentation structure
DOCS_STRUCTURE = {
    'overview': {
        'title': '📖 Overview',
        'icon': '📖',
        'docs': [
            {'id': 'intro', 'title': 'Introducción', 'file': 'gitops-apps/README.md'},
            {'id': 'quick-ref', 'title': 'Referencia Rápida', 'file': 'gitops-apps/docs/QUICK-REFERENCE.md'},
            {'id': 'exec-summary', 'title': 'Resumen Ejecutivo', 'file': 'gitops-apps/docs/EXECUTIVE-SUMMARY.md'}
        ]
    },
    'strategies': {
        'title': '🎯 Estrategias',
        'icon': '🎯',
        'docs': [
            {'id': 'promotion', 'title': 'Estrategias de Promoción', 'file': 'gitops-apps/docs/PROMOTION-STRATEGIES.md'},
            {'id': 'applicationset', 'title': 'ApplicationSet Guide', 'file': 'gitops-apps/docs/APPLICATIONSET-GUIDE.md'},
            {'id': 'multi-repo', 'title': 'Multi-Repo Strategy', 'file': 'gitops-apps/docs/MULTI-REPO-STRATEGY.md'},
            {'id': 'multi-repo-diagrams', 'title': 'Multi-Repo Diagrams', 'file': 'gitops-apps/docs/MULTI-REPO-DIAGRAM.md'},
            {'id': 'azure-devops', 'title': 'Azure DevOps', 'file': 'gitops-apps/docs/AZURE-DEVOPS-PROMOTION.md'},
            {'id': 'argo-workflows', 'title': 'Argo Workflows', 'file': 'gitops-apps/docs/ARGO-WORKFLOWS-PROMOTION.md'},
            {'id': 'hybrid', 'title': 'Estrategia Híbrida', 'file': 'gitops-apps/docs/HYBRID-STRATEGY.md'},
            {'id': 'deployment-by-change', 'title': 'Deployment by Change Type', 'file': 'gitops-apps/docs/DEPLOYMENT-STRATEGY-BY-CHANGE-TYPE.md'}
        ]
    },
    'enterprise': {
        'title': '🏢 Enterprise Scale',
        'icon': '🏢',
        'docs': [
            {'id': 'enterprise-hybrid', 'title': 'Hybrid Enterprise', 'file': 'gitops-apps/docs/ENTERPRISE-SCALE-HYBRID.md'},
            {'id': 'comparison', 'title': 'POC vs Enterprise', 'file': 'examples/hybrid-enterprise-template/docs/COMPARISON.md'},
            {'id': 'hybrid-readme', 'title': 'Template README', 'file': 'examples/hybrid-enterprise-template/README.md'}
        ]
    },
    'migration': {
        'title': '🔄 Migración',
        'icon': '🔄',
        'docs': [
            {'id': 'migration-guide', 'title': 'Guía de Migración', 'file': 'examples/hybrid-enterprise-template/docs/MIGRATION-GUIDE.md'},
            {'id': 'migration-plan', 'title': 'Plan de Migración', 'file': 'gitops-apps/docs/MIGRATION-PLAN.md'}
        ]
    },
    'examples': {
        'title': '💻 Ejemplos',
        'icon': '💻',
        'docs': [
            {'id': 'applicationset-example', 'title': 'ApplicationSet Example', 'file': 'gitops-apps/argocd/applicationsets/all-apps-example.yaml', 'type': 'yaml'},
            {'id': 'enterprise-applicationset', 'title': 'Enterprise ApplicationSet', 'file': 'gitops-apps/argocd/applicationsets/enterprise-bu1-tier1.yaml', 'type': 'yaml'},
            {'id': 'multi-repo-applicationset', 'title': 'Multi-Repo ApplicationSet', 'file': 'gitops-apps/argocd/applicationsets/multi-repo-example.yaml', 'type': 'yaml'},
            {'id': 'app-config-metadata', 'title': 'App Config: metadata.yaml', 'file': 'examples/app-config-repo-structure/metadata.yaml', 'type': 'yaml'},
            {'id': 'app-config-version', 'title': 'App Config: version.yaml', 'file': 'examples/app-config-repo-structure/environments/dev/version.yaml', 'type': 'yaml'},
            {'id': 'app-config-settings', 'title': 'App Config: settings.yaml', 'file': 'examples/app-config-repo-structure/environments/dev/settings.yaml', 'type': 'yaml'},
            {'id': 'app-config-common', 'title': 'App Config: common.yaml', 'file': 'examples/app-config-repo-structure/base/common.yaml', 'type': 'yaml'},
            {'id': 'workflow-example', 'title': 'Argo Workflow', 'file': 'gitops-apps/workflows/hybrid-promote-staging.yaml', 'type': 'yaml'},
            {'id': 'ci-hybrid', 'title': 'CI/CD Hybrid', 'file': 'examples/hybrid-enterprise-template/content/.github/workflows/ci-hybrid.yaml', 'type': 'yaml'}
        ]
    }
}

def read_file_content(filepath):
    """Read file content, return empty string if file doesn't exist."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        print(f"Warning: File not found: {filepath}")
        return f"# Archivo no encontrado\n\nEl archivo `{filepath}` no se pudo cargar."
    except Exception as e:
        print(f"Error reading {filepath}: {e}")
        return f"# Error\n\nError al leer el archivo: {str(e)}"

def generate_dashboard():
    """Generate the complete HTML dashboard."""
    
    # Read all documentation files
    docs_data = {}
    for section_key, section in DOCS_STRUCTURE.items():
        docs_data[section_key] = {
            'title': section['title'],
            'icon': section['icon'],
            'docs': []
        }
        for doc in section['docs']:
            content = read_file_content(doc['file'])
            docs_data[section_key]['docs'].append({
                'id': doc['id'],
                'title': doc['title'],
                'content': content,
                'type': doc.get('type', 'markdown')
            })
    
    # Generate HTML
    html = generate_html_template(docs_data)
    
    # Write to file
    output_file = 'gitops-apps/docs/dashboard-complete.html'
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html)
    
    print(f"✅ Dashboard generated: {output_file}")
    print(f"📊 Total sections: {len(docs_data)}")
    total_docs = sum(len(section['docs']) for section in docs_data.values())
    print(f"📄 Total documents: {total_docs}")

def generate_html_template(docs_data):
    """Generate the complete HTML template with embedded data."""
    
    # Convert docs_data to JSON for embedding
    docs_json = json.dumps(docs_data, ensure_ascii=False, indent=2)
    
    return f'''<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>GitOps Hybrid Enterprise - Dashboard Completo</title>
    <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
    <style>
{get_css_styles()}
    </style>
</head>
<body>
    <div id="app"></div>
    
    <script>
        // Embedded documentation data
        const DOCS_DATA = {docs_json};
        
{get_javascript_code()}
    </script>
</body>
</html>'''

def get_css_styles():
    """Return CSS styles for the dashboard."""
    return '''
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        :root {
            --primary: #2563eb;
            --secondary: #7c3aed;
            --success: #10b981;
            --warning: #f59e0b;
            --danger: #ef4444;
            --dark: #1e293b;
            --light: #f8fafc;
            --card: #ffffff;
            --text: #0f172a;
            --text-muted: #64748b;
            --border: #e2e8f0;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.6;
            color: var(--text);
            background: var(--light);
        }
        
        .header {
            background: linear-gradient(135deg, var(--primary) 0%, var(--secondary) 100%);
            color: white;
            padding: 2rem;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            position: sticky;
            top: 0;
            z-index: 100;
        }
        
        .header h1 {
            font-size: 2rem;
            margin-bottom: 0.5rem;
        }
        
        .header p {
            opacity: 0.9;
        }
        
        .nav-tabs {
            display: flex;
            gap: 0.5rem;
            margin-top: 1.5rem;
            flex-wrap: wrap;
        }
        
        .nav-tab {
            background: rgba(255,255,255,0.1);
            border: 2px solid rgba(255,255,255,0.2);
            color: white;
            padding: 0.75rem 1.5rem;
            border-radius: 0.5rem;
            cursor: pointer;
            font-size: 0.95rem;
            transition: all 0.3s;
        }
        
        .nav-tab:hover {
            background: rgba(255,255,255,0.2);
        }
        
        .nav-tab.active {
            background: white;
            color: var(--primary);
        }
        
        .container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 2rem;
            display: grid;
            grid-template-columns: 280px 1fr;
            gap: 2rem;
        }
        
        .sidebar {
            position: sticky;
            top: 180px;
            height: fit-content;
        }
        
        .sidebar-section {
            background: var(--card);
            border-radius: 0.75rem;
            padding: 1.5rem;
            margin-bottom: 1.5rem;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }
        
        .sidebar-section h3 {
            font-size: 1rem;
            margin-bottom: 1rem;
        }
        
        .doc-list {
            list-style: none;
        }
        
        .doc-item {
            width: 100%;
            text-align: left;
            background: none;
            border: none;
            padding: 0.75rem;
            border-radius: 0.5rem;
            cursor: pointer;
            color: var(--text-muted);
            font-size: 0.9rem;
            transition: all 0.2s;
            display: block;
            margin-bottom: 0.25rem;
        }
        
        .doc-item:hover {
            background: var(--light);
            color: var(--primary);
        }
        
        .doc-item.active {
            background: var(--primary);
            color: white;
        }
        
        .metrics {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 1rem;
        }
        
        .metric-card {
            text-align: center;
            padding: 1rem;
            background: var(--light);
            border-radius: 0.5rem;
        }
        
        .metric-value {
            font-size: 1.75rem;
            font-weight: bold;
            color: var(--primary);
        }
        
        .metric-label {
            font-size: 0.8rem;
            color: var(--text-muted);
        }
        
        .content {
            background: var(--card);
            border-radius: 0.75rem;
            padding: 2rem;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
            min-height: 600px;
        }
        
        .content h1 {
            font-size: 2.5rem;
            margin-bottom: 1rem;
            border-bottom: 3px solid var(--primary);
            padding-bottom: 0.5rem;
        }
        
        .content h2 {
            font-size: 2rem;
            margin-top: 2rem;
            margin-bottom: 1rem;
        }
        
        .content h3 {
            font-size: 1.5rem;
            margin-top: 1.5rem;
            margin-bottom: 0.75rem;
        }
        
        .content p {
            margin-bottom: 1rem;
            line-height: 1.8;
        }
        
        .content ul, .content ol {
            margin-bottom: 1rem;
            padding-left: 2rem;
        }
        
        .content li {
            margin-bottom: 0.5rem;
        }
        
        .content code {
            background: var(--light);
            padding: 0.2rem 0.4rem;
            border-radius: 0.25rem;
            font-family: 'Courier New', monospace;
            font-size: 0.9em;
        }
        
        .content pre {
            background: var(--dark);
            color: #e2e8f0;
            padding: 1.5rem;
            border-radius: 0.5rem;
            overflow-x: auto;
            margin-bottom: 1rem;
        }
        
        .content pre code {
            background: none;
            padding: 0;
            color: inherit;
        }
        
        .content table {
            width: 100%;
            border-collapse: collapse;
            margin-bottom: 1.5rem;
        }
        
        .content th, .content td {
            padding: 0.75rem;
            text-align: left;
            border: 1px solid var(--border);
        }
        
        .content th {
            background: var(--light);
            font-weight: 600;
        }
        
        .content blockquote {
            border-left: 4px solid var(--primary);
            padding-left: 1rem;
            margin: 1rem 0;
            color: var(--text-muted);
            font-style: italic;
        }
        
        .content img {
            max-width: 100%;
            height: auto;
            border-radius: 0.5rem;
            margin: 1rem 0;
        }
        
        .loading {
            text-align: center;
            padding: 4rem;
            color: var(--text-muted);
        }
        
        @media (max-width: 1024px) {
            .container {
                grid-template-columns: 1fr;
            }
            .sidebar {
                position: static;
            }
        }
    '''

def get_javascript_code():
    """Return JavaScript code for the dashboard."""
    return '''
        // Initialize
        mermaid.initialize({ startOnLoad: false, theme: 'default' });
        
        let currentSection = 'overview';
        let currentDocId = null;
        
        // Render app
        function renderApp() {
            const app = document.getElementById('app');
            app.innerHTML = `
                <div class="header">
                    <h1>🚀 GitOps Hybrid Enterprise</h1>
                    <p>Documentación completa para 3000 desarrolladores y 1000 aplicaciones</p>
                    <div class="nav-tabs" id="nav-tabs"></div>
                </div>
                <div class="container">
                    <aside class="sidebar">
                        <div class="sidebar-section">
                            <h3>📚 Documentos</h3>
                            <div class="doc-list" id="doc-list"></div>
                        </div>
                        <div class="sidebar-section">
                            <h3>📊 Métricas</h3>
                            <div class="metrics">
                                <div class="metric-card">
                                    <div class="metric-value">1000+</div>
                                    <div class="metric-label">Apps</div>
                                </div>
                                <div class="metric-card">
                                    <div class="metric-value">3000</div>
                                    <div class="metric-label">Devs</div>
                                </div>
                                <div class="metric-card">
                                    <div class="metric-value">20x</div>
                                    <div class="metric-label">Escala</div>
                                </div>
                                <div class="metric-card">
                                    <div class="metric-value">52%</div>
                                    <div class="metric-label">Ahorro</div>
                                </div>
                            </div>
                        </div>
                    </aside>
                    <main class="content" id="content"></main>
                </div>
            `;
            
            renderNavTabs();
            renderDocList();
            loadFirstDoc();
        }
        
        function renderNavTabs() {
            const navTabs = document.getElementById('nav-tabs');
            navTabs.innerHTML = Object.keys(DOCS_DATA).map(key => {
                const section = DOCS_DATA[key];
                return `<button class="nav-tab ${key === currentSection ? 'active' : ''}" 
                               onclick="switchSection('${key}')">
                    ${section.icon} ${section.title}
                </button>`;
            }).join('');
        }
        
        function renderDocList() {
            const docList = document.getElementById('doc-list');
            const section = DOCS_DATA[currentSection];
            docList.innerHTML = section.docs.map(doc => {
                return `<button class="doc-item ${doc.id === currentDocId ? 'active' : ''}"
                               onclick="loadDoc('${doc.id}')">
                    ${doc.title}
                </button>`;
            }).join('');
        }
        
        function switchSection(sectionKey) {
            currentSection = sectionKey;
            currentDocId = null;
            renderNavTabs();
            renderDocList();
            loadFirstDoc();
        }
        
        function loadFirstDoc() {
            const section = DOCS_DATA[currentSection];
            if (section.docs.length > 0) {
                loadDoc(section.docs[0].id);
            }
        }
        
        function loadDoc(docId) {
            currentDocId = docId;
            const section = DOCS_DATA[currentSection];
            const doc = section.docs.find(d => d.id === docId);
            
            if (!doc) return;
            
            renderDocList();
            
            const content = document.getElementById('content');
            
            if (doc.type === 'yaml') {
                content.innerHTML = `
                    <h1>📄 ${doc.title}</h1>
                    <pre><code>${escapeHtml(doc.content)}</code></pre>
                `;
            } else {
                const html = marked.parse(doc.content);
                content.innerHTML = html;
                
                // Render mermaid diagrams
                const mermaidDivs = content.querySelectorAll('code.language-mermaid');
                mermaidDivs.forEach((div, index) => {
                    const code = div.textContent;
                    const id = `mermaid-${Date.now()}-${index}`;
                    const container = document.createElement('div');
                    container.id = id;
                    container.className = 'mermaid';
                    container.textContent = code;
                    div.parentElement.replaceWith(container);
                });
                
                if (mermaidDivs.length > 0) {
                    mermaid.init(undefined, '.mermaid');
                }
            }
            
            content.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
        
        function escapeHtml(text) {
            const map = {
                '&': '&amp;',
                '<': '&lt;',
                '>': '&gt;',
                '"': '&quot;',
                "'": '&#039;'
            };
            return text.replace(/[&<>"']/g, m => map[m]);
        }
        
        // Initialize app
        renderApp();
    '''

if __name__ == '__main__':
    generate_dashboard()
