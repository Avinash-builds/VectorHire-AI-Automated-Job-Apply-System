/* ═══════════════════════════════════════════════════════
   VectorHire — Main Application JavaScript
   Pipeline: Scraper → JD Analyzer → Skill Matcher → 
   Resume Gen → ATS Optimizer → Auto Apply → Dashboard
   ═══════════════════════════════════════════════════════ */

const API = '';

// ─── State ──────────────────────────────────────────
const state = {
    currentPage: 'pipeline',
    pipelineData: null,
    useGemini: true,
    generateResume: true,
    generateCoverLetter: true,
    predictInterview: false,
    isRunning: false,
};

// ─── Navigation ─────────────────────────────────────
function navigate(page) {
    state.currentPage = page;
    document.querySelectorAll('.nav-links a').forEach(a => a.classList.remove('active'));
    document.querySelector(`[data-page="${page}"]`)?.classList.add('active');
    renderPage(page);
}

// ─── Page Renderer ──────────────────────────────────
function renderPage(page) {
    const main = document.getElementById('app');
    switch(page) {
        case 'pipeline': renderPipeline(main); break;
        case 'dashboard': renderDashboard(main); break;
        case 'results': renderResults(main); break;
        default: renderPipeline(main);
    }
}

// ─── Pipeline Page ──────────────────────────────────
function renderPipeline(container) {
    container.innerHTML = `
        <div class="page-header">
            <h1>🚀 VectorHire Pipeline</h1>
            <p>Paste a job description and let AI analyze, match, and optimize everything for you</p>
        </div>

        <!-- Pipeline Flow Visualization -->
        <div class="pipeline-container">
            <div class="pipeline-steps" id="pipelineSteps">
                ${renderPipelineSteps()}
            </div>
        </div>

        <!-- JD Input -->
        <div class="jd-input-area">
            <div class="card">
                <div class="card-title">📋 Job Description</div>
                <textarea class="jd-textarea" id="jdInput" 
                    placeholder="Paste the full job description here...

Example:
We are looking for a Machine Learning Engineer with 3+ years of experience...
Required Skills: Python, TensorFlow, PyTorch, Docker, AWS...">${state.lastJD || ''}</textarea>
                
                <!-- Options -->
                <div style="display:flex; flex-wrap:wrap; gap:24px; margin-top:1.5rem;">
                    <div class="toggle-group">
                        <div class="toggle ${state.useGemini ? 'active' : ''}" onclick="toggleOption('useGemini', this)"></div>
                        <span class="toggle-label">⚡ Use Gemini AI</span>
                    </div>
                    <div class="toggle-group">
                        <div class="toggle ${state.generateResume ? 'active' : ''}" onclick="toggleOption('generateResume', this)"></div>
                        <span class="toggle-label">📝 Generate Resume</span>
                    </div>
                    <div class="toggle-group">
                        <div class="toggle ${state.generateCoverLetter ? 'active' : ''}" onclick="toggleOption('generateCoverLetter', this)"></div>
                        <span class="toggle-label">✉️ Cover Letter</span>
                    </div>
                    <div class="toggle-group">
                        <div class="toggle ${state.predictInterview ? 'active' : ''}" onclick="toggleOption('predictInterview', this)"></div>
                        <span class="toggle-label">🎓 Interview Prep</span>
                    </div>
                </div>

                <div class="btn-group">
                    <button class="btn btn-primary" id="runPipelineBtn" onclick="runPipeline()">
                        🚀 Run Full Pipeline
                    </button>
                    <button class="btn btn-secondary" onclick="runSingleStep('analyze-jd')">
                        📋 Analyze JD Only
                    </button>
                </div>
            </div>
        </div>

        <!-- Results -->
        <div class="results-panel ${state.pipelineData ? 'visible' : ''}" id="resultsPanel">
            ${state.pipelineData ? renderPipelineResults(state.pipelineData) : ''}
        </div>

        <!-- Loading -->
        <div id="loadingPanel" style="display:none;">
            <div class="spinner"></div>
            <p class="loading-text" id="loadingText">Analyzing job description...</p>
        </div>
    `;
}

function renderPipelineSteps() {
    const steps = [
        { icon: '📋', label: 'JD Analysis', key: 'jd' },
        { icon: '🎯', label: 'Skill Match', key: 'skills' },
        { icon: '📝', label: 'Resume Gen', key: 'resume' },
        { icon: '📊', label: 'ATS Score', key: 'ats' },
        { icon: '✉️', label: 'Cover Letter', key: 'cover' },
        { icon: '🎓', label: 'Interview', key: 'interview' },
    ];

    return steps.map((s, i) => {
        const stepState = getStepState(s.key);
        return `
            <div class="pipeline-step">
                <div class="step-icon ${stepState}">${s.icon}</div>
                <span class="step-label">${s.label}</span>
                ${stepState === 'done' ? `<span class="step-duration">${getStepDuration(s.key)}</span>` : ''}
            </div>
            ${i < steps.length - 1 ? `<div class="step-connector ${getConnectorState(i)}"></div>` : ''}
        `;
    }).join('');
}

function getStepState(key) {
    if (!state.pipelineData) return '';
    const steps = state.pipelineData.steps || [];
    const stepMap = { jd: 'JD Analysis', skills: 'Skill Matching', resume: 'Resume Generation', ats: 'ATS Optimization', cover: 'Cover Letter', interview: 'Interview Prep' };
    const found = steps.find(s => s.step === stepMap[key]);
    if (found) return found.status === '✅' ? 'done' : 'error';
    if (state.isRunning) {
        const doneCount = steps.filter(s => s.status === '✅').length;
        const stepIndex = Object.keys(stepMap).indexOf(key);
        if (stepIndex === doneCount) return 'active';
    }
    return '';
}

function getConnectorState(i) {
    if (!state.pipelineData) return '';
    const steps = state.pipelineData.steps || [];
    if (i < steps.filter(s => s.status === '✅').length) return 'done';
    if (state.isRunning && i === steps.filter(s => s.status === '✅').length) return 'active';
    return '';
}

function getStepDuration(key) {
    if (!state.pipelineData) return '';
    const steps = state.pipelineData.steps || [];
    const stepMap = { jd: 'JD Analysis', skills: 'Skill Matching', resume: 'Resume Generation', ats: 'ATS Optimization', cover: 'Cover Letter', interview: 'Interview Prep' };
    const found = steps.find(s => s.step === stepMap[key]);
    return found ? `${found.duration_ms}ms` : '';
}

// ─── Run Pipeline ───────────────────────────────────
async function runPipeline() {
    const jdText = document.getElementById('jdInput')?.value?.trim();
    if (!jdText) {
        showToast('Please paste a job description first', 'error');
        return;
    }

    state.lastJD = jdText;
    state.isRunning = true;
    state.pipelineData = null;

    const btn = document.getElementById('runPipelineBtn');
    btn.disabled = true;
    btn.innerHTML = '⏳ Running Pipeline...';

    document.getElementById('resultsPanel').classList.remove('visible');
    document.getElementById('loadingPanel').style.display = 'block';

    const loadingMessages = [
        '📋 Analyzing job description...',
        '🎯 Matching your skills...',
        '📝 Generating ATS resume...',
        '📊 Optimizing for ATS score...',
        '✉️ Writing cover letter...',
        '🎓 Preparing interview questions...',
    ];

    let msgIndex = 0;
    const msgInterval = setInterval(() => {
        msgIndex = (msgIndex + 1) % loadingMessages.length;
        const el = document.getElementById('loadingText');
        if (el) el.textContent = loadingMessages[msgIndex];
    }, 2500);

    try {
        const response = await fetch(`${API}/api/flow/run`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                jd_text: jdText,
                use_gemini: state.useGemini,
                generate_resume: state.generateResume,
                generate_cover_letter: state.generateCoverLetter,
                predict_interview: state.predictInterview,
                dry_run: true,
            }),
        });

        const data = await response.json();
        state.pipelineData = data;
        state.isRunning = false;

        clearInterval(msgInterval);
        document.getElementById('loadingPanel').style.display = 'none';

        // Re-render with results
        renderPipeline(document.getElementById('app'));
        showToast(`Pipeline complete in ${data.total_duration_ms}ms ✨`, 'success');

    } catch (error) {
        clearInterval(msgInterval);
        state.isRunning = false;
        document.getElementById('loadingPanel').style.display = 'none';
        btn.disabled = false;
        btn.innerHTML = '🚀 Run Full Pipeline';
        showToast(`Pipeline error: ${error.message}`, 'error');
    }
}

async function runSingleStep(step) {
    const jdText = document.getElementById('jdInput')?.value?.trim();
    if (!jdText) { showToast('Paste a job description first', 'error'); return; }

    try {
        showToast('🔄 Running analysis...', 'info');
        const res = await fetch(`${API}/api/flow/${step}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ jd_text: jdText, use_gemini: state.useGemini }),
        });
        const data = await res.json();
        state.pipelineData = { steps: [{ step: data.step, status: '✅', duration_ms: data.duration_ms }], pipeline_data: { [data.step]: data.data }, total_duration_ms: data.duration_ms };
        renderPipeline(document.getElementById('app'));
        showToast(`Done in ${data.duration_ms}ms ✨`, 'success');
    } catch (e) {
        showToast(`Error: ${e.message}`, 'error');
    }
}

// ─── Render Results ─────────────────────────────────
function renderPipelineResults(data) {
    if (!data || !data.pipeline_data) return '';
    const pd = data.pipeline_data;

    let html = `<div class="section-title">📊 Pipeline Results <span class="result-badge badge-green">${data.total_duration_ms}ms</span></div>`;

    // JD Analysis
    if (pd.jd_analysis) {
        const jd = pd.jd_analysis;
        html += `
        <div class="result-section">
            <div class="result-header" onclick="toggleResult(this)">
                <h3>📋 JD Analysis ${jd._engine === 'gemini' ? '<span class="result-badge badge-purple">Gemini</span>' : '<span class="result-badge badge-green">Local</span>'}</h3>
                <span>▼</span>
            </div>
            <div class="result-body open">
                ${jd.title ? `<p><strong>Title:</strong> ${jd.title}</p>` : ''}
                ${jd.company ? `<p><strong>Company:</strong> ${jd.company}</p>` : ''}
                ${jd.experience_required ? `<p><strong>Experience:</strong> ${typeof jd.experience_required === 'object' ? JSON.stringify(jd.experience_required) : jd.experience_required}</p>` : ''}
                ${jd.summary ? `<p style="color:var(--text-secondary);margin:0.5rem 0;">${jd.summary}</p>` : ''}
                ${jd.skills?.length ? `
                    <p style="margin-top:1rem;"><strong>Required Skills:</strong></p>
                    <div class="skill-tags">${jd.skills.map(s => `<span class="skill-tag skill-matched">${s}</span>`).join('')}</div>
                ` : ''}
                ${jd.tools?.length ? `
                    <p style="margin-top:0.5rem;"><strong>Tools:</strong></p>
                    <div class="skill-tags">${jd.tools.map(s => `<span class="skill-tag skill-partial">${s}</span>`).join('')}</div>
                ` : ''}
            </div>
        </div>`;
    }

    // Skill Matching
    if (pd.skill_matching) {
        const sm = pd.skill_matching;
        const score = sm.match_score || 0;
        const scoreColor = score >= 80 ? 'var(--accent-green)' : score >= 60 ? 'var(--accent-orange)' : 'var(--accent-red)';
        html += `
        <div class="result-section">
            <div class="result-header" onclick="toggleResult(this)">
                <h3>🎯 Skill Matching <span class="result-badge" style="background:${scoreColor}20;color:${scoreColor};">${score}% Match</span></h3>
                <span>▼</span>
            </div>
            <div class="result-body open">
                <div class="grid-2">
                    <div>
                        <p><strong>✅ Matched Skills (${sm.matched_skills?.length || 0}):</strong></p>
                        <div class="skill-tags">${(sm.matched_skills || []).map(s => `<span class="skill-tag skill-matched">${s}</span>`).join('')}</div>
                    </div>
                    <div>
                        <p><strong>⚠️ Missing Skills (${sm.missing_skills?.length || 0}):</strong></p>
                        <div class="skill-tags">${(sm.missing_skills || []).map(s => `<span class="skill-tag skill-missing">${s}</span>`).join('')}</div>
                    </div>
                </div>
                ${sm.recommendations?.length ? `
                    <p style="margin-top:1rem;"><strong>💡 Recommendations:</strong></p>
                    <ul style="color:var(--text-secondary);padding-left:1.5rem;margin-top:0.5rem;">
                        ${sm.recommendations.map(r => `<li>${r}</li>`).join('')}
                    </ul>
                ` : ''}
            </div>
        </div>`;
    }

    // Resume
    if (pd.resume) {
        const r = pd.resume;
        html += `
        <div class="result-section">
            <div class="result-header" onclick="toggleResult(this)">
                <h3>📝 Generated Resume ${r._engine === 'gemini' ? '<span class="result-badge badge-purple">Gemini</span>' : '<span class="result-badge badge-green">Local</span>'}</h3>
                <span>▼</span>
            </div>
            <div class="result-body">
                ${r.professional_summary ? `<p><strong>Summary:</strong></p><p style="color:var(--text-secondary);margin:0.5rem 0;">${r.professional_summary}</p>` : ''}
                ${r.skills_section?.length ? `
                    <p><strong>Skills:</strong></p>
                    <div class="skill-tags">${r.skills_section.map(s => `<span class="skill-tag skill-matched">${s}</span>`).join('')}</div>
                ` : ''}
                ${r.experience_bullets?.length ? `
                    <p style="margin-top:1rem;"><strong>Experience Bullets:</strong></p>
                    <ul style="color:var(--text-secondary);padding-left:1.5rem;">
                        ${r.experience_bullets.map(b => `<li>${b}</li>`).join('')}
                    </ul>
                ` : ''}
            </div>
        </div>`;
    }

    // ATS Optimization
    if (pd.optimization) {
        const o = pd.optimization;
        const atsScore = o.ats_score || 0;
        html += `
        <div class="result-section">
            <div class="result-header" onclick="toggleResult(this)">
                <h3>📊 ATS Optimization <span class="result-badge badge-green">${atsScore}% — Grade ${o.grade || 'N/A'}</span></h3>
                <span>▼</span>
            </div>
            <div class="result-body">
                <div class="score-gauge" style="background: conic-gradient(${atsScore >= 70 ? 'var(--accent-green)' : 'var(--accent-orange)'} ${atsScore * 3.6}deg, var(--bg-glass) 0);">
                    <div class="value">${atsScore}%<span class="label">ATS Score</span></div>
                </div>
                ${o.suggestions?.length ? `
                    <p><strong>💡 Suggestions:</strong></p>
                    <ul style="color:var(--text-secondary);padding-left:1.5rem;">
                        ${o.suggestions.map(s => `<li>${s}</li>`).join('')}
                    </ul>` : ''}
            </div>
        </div>`;
    }

    // Cover Letter
    if (pd.cover_letter) {
        html += `
        <div class="result-section">
            <div class="result-header" onclick="toggleResult(this)">
                <h3>✉️ Cover Letter</h3>
                <span>▼</span>
            </div>
            <div class="result-body">
                <div class="cover-letter-text">${pd.cover_letter}</div>
                <button class="btn btn-secondary" style="margin-top:1rem;" onclick="copyText('${encodeURIComponent(pd.cover_letter)}')">📋 Copy to Clipboard</button>
            </div>
        </div>`;
    }

    // Interview
    if (pd.interview) {
        const iv = pd.interview;
        const questions = iv.technical_questions || iv.questions || [];
        const behavioral = iv.behavioral_questions || [];
        html += `
        <div class="result-section">
            <div class="result-header" onclick="toggleResult(this)">
                <h3>🎓 Interview Prep <span class="result-badge badge-orange">${questions.length + behavioral.length} Questions</span></h3>
                <span>▼</span>
            </div>
            <div class="result-body">
                ${questions.length ? `<p><strong>Technical Questions:</strong></p>
                <div style="margin:0.5rem 0;">
                    ${questions.map((q,i) => `
                        <div class="card" style="margin-bottom:8px;padding:1rem;">
                            <strong>${i+1}. ${q.question}</strong>
                            ${q.tip ? `<p style="color:var(--text-secondary);margin-top:4px;font-size:0.85rem;">💡 ${q.tip}</p>` : ''}
                            ${q.difficulty ? `<span class="result-badge badge-orange" style="margin-top:4px;">${q.difficulty}</span>` : ''}
                        </div>`).join('')}
                </div>` : ''}
                ${iv.preparation_tips?.length ? `
                    <p style="margin-top:1rem;"><strong>📝 Preparation Tips:</strong></p>
                    <ul style="color:var(--text-secondary);padding-left:1.5rem;">
                        ${iv.preparation_tips.map(t => `<li>${t}</li>`).join('')}
                    </ul>` : ''}
            </div>
        </div>`;
    }

    return html;
}

// ─── Dashboard Page ─────────────────────────────────
async function renderDashboard(container) {
    container.innerHTML = `
        <div class="page-header">
            <h1>📊 Dashboard</h1>
            <p>Track your job search progress and application metrics</p>
        </div>
        <div id="dashboardContent"><div class="spinner"></div><p class="loading-text">Loading dashboard...</p></div>
    `;

    try {
        const res = await fetch(`${API}/api/flow/dashboard-stats`);
        const data = await res.json();
        const jobs = data.jobs || {};
        const apps = data.applications || {};

        document.getElementById('dashboardContent').innerHTML = `
            <div class="kpi-grid">
                <div class="kpi-card">
                    <div class="kpi-icon">💼</div>
                    <div class="kpi-value">${jobs.total || 0}</div>
                    <div class="kpi-label">Total Jobs</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-icon">🎯</div>
                    <div class="kpi-value">${Math.round(jobs.avg_match_score || 0)}%</div>
                    <div class="kpi-label">Avg Match</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-icon">📨</div>
                    <div class="kpi-value">${apps.total || 0}</div>
                    <div class="kpi-label">Applications</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-icon">📅</div>
                    <div class="kpi-value">${apps.today || 0}</div>
                    <div class="kpi-label">Today</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-icon">✅</div>
                    <div class="kpi-value">${jobs.by_status?.matched || 0}</div>
                    <div class="kpi-label">Matched</div>
                </div>
            </div>

            <div class="grid-2">
                <div class="card">
                    <div class="card-title">📊 Jobs by Status</div>
                    <div class="chart-container">
                        ${renderStatusChart(jobs.by_status || {})}
                    </div>
                </div>
                <div class="card">
                    <div class="card-title">🌐 Jobs by Platform</div>
                    <div class="chart-container">
                        ${renderPlatformChart(jobs.by_platform || {})}
                    </div>
                </div>
            </div>

            <div class="card" style="margin-top:1.5rem;">
                <div class="card-title">🔄 Application Funnel</div>
                ${renderFunnel(data.funnel || {})}
            </div>
        `;
    } catch (e) {
        document.getElementById('dashboardContent').innerHTML = `
            <div class="card" style="text-align:center;padding:3rem;">
                <p style="font-size:1.2rem;margin-bottom:1rem;">⚠️ Could not load dashboard data</p>
                <p style="color:var(--text-secondary);">${e.message}</p>
                <button class="btn btn-primary" style="margin-top:1rem;" onclick="renderDashboard(document.getElementById('app'))">🔄 Retry</button>
            </div>
        `;
    }
}

function renderStatusChart(data) {
    const total = Object.values(data).reduce((a, b) => a + b, 0) || 1;
    const colors = { new: '#7c3aed', matched: '#3b82f6', applied: '#10b981', rejected: '#ef4444', saved: '#f59e0b' };
    return `<div style="display:flex;flex-direction:column;gap:12px;">
        ${Object.entries(data).map(([k, v]) => `
            <div style="display:flex;align-items:center;gap:12px;">
                <span style="width:80px;font-size:0.85rem;color:var(--text-secondary);text-transform:capitalize;">${k}</span>
                <div style="flex:1;height:28px;background:var(--bg-glass);border-radius:14px;overflow:hidden;">
                    <div style="height:100%;width:${(v / total) * 100}%;background:${colors[k] || '#7c3aed'};border-radius:14px;display:flex;align-items:center;padding:0 12px;font-size:0.8rem;font-weight:600;min-width:40px;transition:width 1s ease;">${v}</div>
                </div>
            </div>
        `).join('')}
    </div>`;
}

function renderPlatformChart(data) {
    const max = Math.max(...Object.values(data), 1);
    return `<div style="display:flex;align-items:flex-end;gap:20px;height:180px;padding-top:20px;">
        ${Object.entries(data).map(([k, v]) => `
            <div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:8px;">
                <span style="font-weight:700;font-size:0.9rem;">${v}</span>
                <div style="width:100%;height:${(v / max) * 140}px;background:var(--gradient-primary);border-radius:8px 8px 0 0;min-height:8px;transition:height 1s ease;"></div>
                <span style="font-size:0.75rem;color:var(--text-secondary);text-transform:capitalize;">${k}</span>
            </div>
        `).join('')}
    </div>`;
}

function renderFunnel(data) {
    const stages = data.stages || {};
    const total = Object.values(stages).reduce((a, b) => a + b, 0) || 1;
    const order = ['pending', 'applied', 'viewed', 'interview', 'offer', 'accepted'];
    const icons = { pending: '⏳', applied: '📨', viewed: '👁️', interview: '🎤', offer: '🎉', accepted: '✅' };
    return `<div style="padding:1rem 0;">
        ${order.filter(s => stages[s]).map((s, i) => {
            const count = stages[s] || 0;
            const width = Math.max(20, (count / total) * 100);
            return `<div style="display:flex;align-items:center;gap:16px;margin-bottom:8px;">
                <span style="width:100px;font-size:0.85rem;color:var(--text-secondary);">${icons[s] || ''} ${s}</span>
                <div style="flex:1;height:32px;background:var(--bg-glass);border-radius:8px;overflow:hidden;">
                    <div style="height:100%;width:${width}%;background:var(--gradient-primary);border-radius:8px;display:flex;align-items:center;padding:0 12px;font-size:0.85rem;font-weight:600;transition:width 1s ease;">${count}</div>
                </div>
            </div>`;
        }).join('')}
        ${!Object.keys(stages).length ? '<p style="text-align:center;color:var(--text-muted);padding:2rem;">No application data yet. Run the pipeline to get started!</p>' : ''}
    </div>`;
}

// ─── Results Page (Previous Results) ────────────────
function renderResults(container) {
    if (!state.pipelineData) {
        container.innerHTML = `
            <div class="page-header">
                <h1>📋 Results</h1>
                <p>Run the pipeline first to see results here</p>
            </div>
            <div class="card" style="text-align:center;padding:4rem;">
                <p style="font-size:3rem;margin-bottom:1rem;">🚀</p>
                <p style="font-size:1.2rem;">No pipeline results yet</p>
                <p style="color:var(--text-secondary);margin-top:0.5rem;">Go to Pipeline and paste a job description to get started</p>
                <button class="btn btn-primary" style="margin-top:1.5rem;" onclick="navigate('pipeline')">Go to Pipeline</button>
            </div>`;
        return;
    }

    container.innerHTML = `
        <div class="page-header">
            <h1>📋 Pipeline Results</h1>
            <p>Complete analysis from your last pipeline run</p>
        </div>
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-icon">⏱️</div>
                <div class="kpi-value">${state.pipelineData.total_duration_ms}ms</div>
                <div class="kpi-label">Total Time</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-icon">✅</div>
                <div class="kpi-value">${state.pipelineData.steps?.filter(s => s.status === '✅').length || 0}</div>
                <div class="kpi-label">Steps Passed</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-icon">🎯</div>
                <div class="kpi-value">${state.pipelineData.pipeline_data?.skill_matching?.match_score || 0}%</div>
                <div class="kpi-label">Match Score</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-icon">📊</div>
                <div class="kpi-value">${state.pipelineData.pipeline_data?.optimization?.ats_score || 0}%</div>
                <div class="kpi-label">ATS Score</div>
            </div>
        </div>
        ${renderPipelineResults(state.pipelineData)}
    `;
}

// ─── UI Helpers ─────────────────────────────────────
function toggleOption(key, el) {
    state[key] = !state[key];
    el.classList.toggle('active');
}

function toggleResult(header) {
    const body = header.nextElementSibling;
    body.classList.toggle('open');
    const arrow = header.querySelector('span:last-child');
    arrow.textContent = body.classList.contains('open') ? '▼' : '▶';
}

function copyText(encoded) {
    const text = decodeURIComponent(encoded);
    navigator.clipboard.writeText(text).then(() => showToast('Copied to clipboard! ✅', 'success'));
}

function showToast(message, type = 'info') {
    const container = document.getElementById('toastContainer');
    const icons = { success: '✅', error: '❌', info: 'ℹ️' };
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `<span>${icons[type]}</span> ${message}`;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 4000);
}

// ─── Initialize ─────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    navigate('pipeline');
});
