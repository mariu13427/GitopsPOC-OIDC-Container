// Initialize Mermaid
mermaid.initialize({ startOnLoad: false, theme: 'default' });

// Documentation structure
const documentation = {
    overview: {
        title: '📖 Overview',
        docs: [
            { id: 'intro', title: 'Introducción', file: 'README.md' },
            { id: 'quick-ref', title: 'Referencia Rápida', file: 'QUICK-REFERENCE.md' },
            { id: 'exec-summary', title: 'Resumen Ejecutivo', file: 'EXECUTIVE-SUMMARY.md' }
        ]
    },
    strategies: {
        title: '🎯 Estrategias',
        docs: [
            { id: 'promotion', title: 'Estrategias de Promoción', file: 'PROMOTION-STRATEGIES.md' },
            { id: 'applicationset', title: 'ApplicationSet Guide', file: 'APPLICATIONSET-GUIDE.md' },
            { id: 'azure-devops', title: 'Azure DevOps', file: 'AZURE-DEVOPS-PROMOTION.md' },
            { id: 'argo-workflows', title: 'Argo Workflows', file: 'ARGO-WORKFLOWS-PROMOTION.md' },
            { id: 'hybrid', title: 'Estrategia Híbrida', file: 'HYBRID-STRATEGY.md' }
        ]
    },
    enterprise: {
        title: '🏢 Enterprise Scale',
        docs: [
            { id: 'enterprise-hybrid', title: 'Hybrid Enterprise', file: 'ENTERPRISE-SCALE-HYBRID.md' },
            { id: 'comparison', title: 'POC vs Enterprise', file: '../examples/hybrid-enterprise-template/docs/COMPARISON.md' },
            { id: 'hybrid-readme', title: 'Template README', file: '../examples/hybrid-enterprise-template/README.md' }
        ]
    },
    migration: {
        title: '🔄 Migración',
        docs: [
            { id: 'migration-guide', title: 'Guía de Migración', file: '../examples/hybrid-enterprise-template/docs/MIGRATION-GUIDE.md' },
            { id: 'migration-plan', title: 'Plan de Migración', file: 'MIGRATION-PLAN.md' }
        ]
    },
    examples: {
        title: '💻 Ejemplos',
        docs: [
            { id: 'applicationset-example', title: 'ApplicationSet Example', file: '../argocd/applicationsets/all-apps-example.yaml', type: 'yaml' },
            { id: 'enterprise-applicationset', title: 'Enterprise ApplicationSet', file: '../argocd/applicationsets/enterprise-bu1-tier1.yaml', type: 'yaml' },
            { id: 'workflow-example', title: 'Argo Workflow', file: '../workflows/hybrid-promote-staging.yaml', type: 'yaml' },
            { id: 'ci-hybrid', title: 'CI/CD Hybrid', file: '../examples/hybrid-enterprise-template/content/.github/workflows/ci-hybrid.yaml', type: 'yaml' }
        ]
    }
};

// State
let currentSection = 'overview';
let currentDoc = null;

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    initializeNavigation();
    renderDocList('overview');
    loadDefaultDoc();
});

// Navigation
function initializeNavigation() {
    const navButtons = document.querySelectorAll('.nav-btn');
    navButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const section = btn.dataset.section;
            switchSection(section);
        });
    });
}

function switchSection(section) {
    currentSection = section;
    
    // Update nav buttons
    document.querySelectorAll('.nav-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.section === section);
    });
    
    // Render doc list for section
    renderDocList(section);
    
    // Load first doc in section
    const firstDoc = documentation[section].docs[0];
    loadDocument(firstDoc);
}

function renderDocList(section) {
    const docList = document.getElementById('doc-list');
    const docs = documentation[section].docs;
    
    docList.innerHTML = docs.map(doc => `
        <li>
            <button onclick="loadDocumentById('${section}', '${doc.id}')" 
                    id="doc-btn-${doc.id}"
                    class="${currentDoc?.id === doc.id ? 'active' : ''}">
                ${doc.title}
            </button>
        </li>
    `).join('');
}

function loadDocumentById(section, docId) {
    const doc = documentation[section].docs.find(d => d.id === docId);
    if (doc) {
        loadDocument(doc);
    }
}

function loadDefaultDoc() {
    loadDocument(documentation.overview.docs[0]);
}

// Document Loading
async function loadDocument(doc) {
    currentDoc = doc;
    
    // Update active state
    document.querySelectorAll('.doc-list button').forEach(btn => {
        btn.classList.remove('active');
    });
    const activeBtn = document.getElementById(`doc-btn-${doc.id}`);
    if (activeBtn) {
        activeBtn.classList.add('active');
    }
    
    // Show loading
    const contentDisplay = document.getElementById('content-display');
    contentDisplay.innerHTML = '<div class="loading">Cargando documento</div>';
    
    try {
        const basePath = 'gitops-apps/docs/';
        const filePath = doc.file.startsWith('../') ? doc.file.substring(3) : basePath + doc.file;
        
        // Fetch document
        const response = await fetch(filePath);
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        const content = await response.text();
        
        // Render based on type
        if (doc.type === 'yaml') {
            renderYAML(content);
        } else {
            renderMarkdown(content);
        }
    } catch (error) {
        contentDisplay.innerHTML = `
            <div style="padding: 2rem; text-align: center; color: #ef4444;">
                <h2>❌ Error al cargar el documento</h2>
                <p>${error.message}</p>
                <p style="margin-top: 1rem; color: #64748b;">
                    Archivo: ${doc.file}
                </p>
            </div>
        `;
    }
}

function renderMarkdown(content) {
    const contentDisplay = document.getElementById('content-display');
    
    // Convert markdown to HTML
    const html = marked.parse(content);
    contentDisplay.innerHTML = html;
    
    // Render mermaid diagrams
    const mermaidDivs = contentDisplay.querySelectorAll('code.language-mermaid');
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
    
    // Smooth scroll to top
    contentDisplay.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderYAML(content) {
    const contentDisplay = document.getElementById('content-display');
    contentDisplay.innerHTML = `
        <h1>📄 ${currentDoc.title}</h1>
        <pre><code class="language-yaml">${escapeHtml(content)}</code></pre>
    `;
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

// Search functionality (future enhancement)
function searchDocumentation(query) {
    // TODO: Implement search across all documents
    console.log('Searching for:', query);
}
