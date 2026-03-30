let statsChart;
let lastReviewData = "";
let lastHistoryData = "";
document.addEventListener('DOMContentLoaded', () => {
    initChart();
    updateLoop();
    bindEvents();
    loadConfig();
});

function initChart() {
    const ctx = document.getElementById('statsChart').getContext('2d');
    statsChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: ['Concluídos', 'Falhas', 'Restante'],
            datasets: [{
                data: [0, 0, 1],
                backgroundColor: ['#28a745', '#dc3545', '#333'],
                borderWidth: 0
            }]
        },
        options: {
            plugins: { legend: { display: false } },
            cutout: '70%'
        }
    });
}

async function updateLoop() {
    try {
        const response = await fetch('/api/state');
        const data = await response.json();
        
        // Atualiza Status Global
        const statusBadge = document.getElementById('global-status');
        statusBadge.innerHTML = data.is_running ? '<span class="dot running"></span> PROCESSANDO' : '<span class="dot"></span> STANDBY';
        statusBadge.className = data.is_running ? 'status-badge running' : 'status-badge';

        // Atualiza Tarefa Atual
        const currentTask = document.getElementById('current-task');
        if (data.current_file) {
            currentTask.classList.remove('hidden');
            document.getElementById('file-name').innerText = data.current_file.name;
            document.getElementById('stage-name').innerText = data.current_file.stage;
            document.querySelector('.progress-fill').style.width = data.current_file.progress + '%';
        } else {
            currentTask.classList.add('hidden');
        }

        // Atualiza Lista de Revisão (Arquivos incompatíveis)
        const reviewSection = document.getElementById('review-section');
        const reviewBody = document.querySelector('#review-list tbody');
        const currentReviewData = JSON.stringify(data.needs_review || []);
        
        if (data.needs_review && data.needs_review.length > 0) {
            reviewSection.classList.remove('hidden');
            if (lastReviewData !== currentReviewData) {
                reviewBody.innerHTML = data.needs_review.map(file => `
                    <tr>
                        <td>${file.name}</td>
                        <td>${file.reason}</td>
                        <td>
                            <button class="btn-action" onclick="handleAction(this, '${file.name}', 'ignore')">Ignorar</button>
                            <button class="btn-action orange" onclick="handleAction(this, '${file.name}', 'revisar')">Mover Revisar</button>
                        </td>
                    </tr>
                `).join('');
                lastReviewData = currentReviewData;
            }
        } else {
            reviewSection.classList.add('hidden');
            if (lastReviewData !== "[]") {
                reviewBody.innerHTML = "";
                lastReviewData = "[]";
            }
        }

        // Atualiza Lista de Histórico
        const tbody = document.querySelector('#file-list tbody');
        const currentHistoryData = JSON.stringify(data.history || []);
        if (lastHistoryData !== currentHistoryData) {
            tbody.innerHTML = data.history.map(file => `
                <tr>
                    <td>${file.name}</td>
                    <td><span class="badge ${file.status.toLowerCase()}">${file.status}</span></td>
                    <td><span class="text-small">${file.error || '-'}</span></td>
                </tr>
            `).join('');
            lastHistoryData = currentHistoryData;
        }

        // Atualiza Gráfico
        const total = data.stats.total || 1;
        statsChart.data.datasets[0].data = [
            data.stats.completed,
            data.stats.failed,
            Math.max(0, total - data.stats.completed - data.stats.failed)
        ];
        statsChart.update();

    } catch (e) { console.error("Erro no polling:", e); }
    setTimeout(updateLoop, 200);
}

async function handleAction(btnElement, fileName, action) {
    // Efeito Visual Imediato (Optimistic Update)
    btnElement.closest('tr').style.opacity = "0.3";
    btnElement.closest('tr').style.pointerEvents = "none";
    btnElement.innerHTML = "Aguarde...";

    await fetch('/api/action', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({file_name: fileName, action: action})
    });
}

function bindEvents() {
    document.getElementById('btn-start').onclick = () => fetch('/api/control?command=start', {method:'POST'});
    document.getElementById('btn-pause').onclick = () => fetch('/api/control?command=pause', {method:'POST'});
    document.getElementById('btn-reset').onclick = async () => {
        if (confirm("Deseja limpar todo o histórico e estatísticas?")) {
            await fetch('/api/reset', {method:'POST'});
        }
    };

    // Node Map Logic (N8n Style)
    document.querySelectorAll('.wf-node').forEach(node => {
        node.onclick = () => {
            // Remove active style from all nodes
            document.querySelectorAll('.wf-node').forEach(n => n.classList.remove('active'));
            // Hide all panels
            document.querySelectorAll('.node-panel').forEach(p => p.classList.add('hidden'));
            
            // Activate current node
            node.classList.add('active');
            const nodeId = node.dataset.node;
            document.getElementById('node-' + nodeId).classList.remove('hidden');
            
            // Update Title
            const labels = {
                'entrada': 'Propriedades: Origem',
                'compatibilidade': 'Propriedades: Filtro Veículo',
                'ia': 'Propriedades: Analisador IA',
                'glossario': 'Propriedades: Conversor Termos',
                'clickup': 'Propriedades: Destino (ClickUp)'
            };
            document.getElementById('props-title').innerText = labels[nodeId];
        };
    });

    // Add Glossary Row
    document.getElementById('btn-add-term').onclick = () => {
        addGlossaryRow('', '');
    };

    // Save All Workflow Configs
    document.getElementById('btn-save').onclick = async () => {
        const payload = {
            prompt: document.getElementById('prompt-area').value,
            groq_key: document.getElementById('api-groq').value,
            openai_key: document.getElementById('api-openai').value,
            gemini_key: document.getElementById('api-gemini').value,
            clickup_token: document.getElementById('api-clickup').value,
            list_id: document.getElementById('api-clickup-list').value,
            parent_id: document.getElementById('api-clickup-parent').value,
            clickup_tags: document.getElementById('api-clickup-tags').value,
            clickup_link: document.getElementById('api-clickup-link').value,
            clickup_description: document.getElementById('api-clickup-description').value,
            target_vehicle: document.getElementById('config-target-vehicle').value,
            year_range: document.getElementById('year-range').value,
            enable_filter: document.getElementById('config-enable-filter').checked ? "true" : "false",
            enable_ai: document.getElementById('config-enable-ai').checked ? "true" : "false",
            ai_provider: document.getElementById('config-ai-provider').value,
            ai_model: document.getElementById('config-ai-model').value,
            ai_temperature: parseFloat(document.getElementById('config-ai-temp').value),
            source_dir: document.getElementById('config-source-dir').value,
            processed_dir: document.getElementById('config-processed-dir').value,
            revisar_dir: document.getElementById('config-revisar-dir').value,
            chassi_dir: document.getElementById('config-chassi-dir').value
        };
        await fetch('/api/config', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(payload)
        });

        // Save Glossary
        const glossaryData = [];
        document.querySelectorAll('#glossary-tbody tr').forEach(tr => {
            const inputs = tr.querySelectorAll('input');
            if (inputs.length === 2 && inputs[0].value.trim() !== '') {
                glossaryData.push([inputs[0].value.trim(), inputs[1].value.trim()]);
            }
        });
        await fetch('/api/glossary', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(glossaryData)
        });

        alert("Todas as configurações do fluxo foram salvas com sucesso!");
    };

    // Lógica do Provedor de IA
    const providerSelect = document.getElementById('config-ai-provider');
    providerSelect.addEventListener('change', (e) => {
        updateAiUI(e.target.value);
    });
}

function updateAiUI(provider, selectedModel = null) {
    const groqAuth = document.getElementById('groq-auth-section');
    const openaiAuth = document.getElementById('openai-auth-section');
    const modelSelect = document.getElementById('config-ai-model');

    modelSelect.innerHTML = ''; // Clear models

    if (provider === 'openai') {
        groqAuth.classList.add('hidden');
        openaiAuth.classList.remove('hidden');
        document.getElementById('gemini-auth-section').classList.add('hidden');
        
        // Populate OpenAI models
        const models = [
            {value: 'gpt-5-pro', label: 'gpt-5 pro'},
            {value: 'gpt-5-mini', label: 'gpt-5 mini'},
            {value: 'gpt-5-nano', label: 'gpt-5 nano'},
            {value: 'gpt-5', label: 'gpt-5 (Próxima Geração)'},
            {value: 'gpt-4o', label: 'gpt-4o (Recomendado/Rápido)'},
            {value: 'gpt-4.5-preview', label: 'gpt-4.5-preview (GPT 5 / Avançado)'},
            {value: 'gpt-4o-2024-05-13', label: 'gpt-4o-2024-05-13'},
            {value: 'gpt-4o-2024-08-06', label: 'gpt-4o-2024-08-06'},
            {value: 'gpt-4o-mini', label: 'gpt-4o-mini (Barato / Volumes altos)'},
            {value: 'gpt-4o-mini-2024-07-18', label: 'gpt-4o-mini-2024-07-18'},
            {value: 'gpt-4-turbo', label: 'gpt-4-turbo (Veloz)'},
            {value: 'gpt-4-turbo-preview', label: 'gpt-4-turbo-preview'},
            {value: 'gpt-4-1106-preview', label: 'gpt-4-1106-preview'},
            {value: 'gpt-4-0125-preview', label: 'gpt-4-0125-preview'},
            {value: 'gpt-4', label: 'gpt-4 (Clássico/Estável)'},
            {value: 'gpt-4-0613', label: 'gpt-4-0613'},
            {value: 'gpt-3.5-turbo', label: 'gpt-3.5-turbo (Legado)'},
            {value: 'gpt-3.5-turbo-1106', label: 'gpt-3.5-turbo-1106'}
        ];
        models.forEach(m => modelSelect.add(new Option(m.label, m.value)));
        if (!selectedModel) selectedModel = 'gpt-4o';
    } else if (provider === 'gemini') {
        groqAuth.classList.add('hidden');
        openaiAuth.classList.add('hidden');
        document.getElementById('gemini-auth-section').classList.remove('hidden');
        
        const models = [
            {value: 'gemini-2.5-pro', label: 'Gemini 2.5 Pro (Avançado)'},
            {value: 'gemini-2.5-flash', label: 'Gemini 2.5 Flash (Rápido)'},
            {value: 'gemini-2.0-flash', label: 'Gemini 2.0 Flash'},
            {value: 'gemini-1.5-pro', label: 'Gemini 1.5 Pro'},
            {value: 'gemini-1.5-flash', label: 'Gemini 1.5 Flash'}
        ];
        models.forEach(m => modelSelect.add(new Option(m.label, m.value)));
        if (!selectedModel) selectedModel = 'gemini-2.5-flash';
    } else {
        groqAuth.classList.remove('hidden');
        openaiAuth.classList.add('hidden');
        document.getElementById('gemini-auth-section').classList.add('hidden');
        
        // Populate Groq models
        const models = [
            {value: 'llama-3.3-70b-versatile', label: 'llama-3.3-70b-versatile (Recomendado)'},
            {value: 'mixtral-8x7b-32768', label: 'mixtral-8x7b-32768'},
            {value: 'gemma2-9b-it', label: 'gemma2-9b-it'}
        ];
        models.forEach(m => modelSelect.add(new Option(m.label, m.value)));
        if (!selectedModel) selectedModel = 'llama-3.3-70b-versatile';
    }

    // Set model if valid
    const isModelValid = Array.from(modelSelect.options).some(o => o.value === selectedModel);
    modelSelect.value = isModelValid ? selectedModel : modelSelect.options[0].value;
}

function addGlossaryRow(deStr, paraStr) {
    const tbody = document.getElementById('glossary-tbody');
    const tr = document.createElement('tr');
    tr.innerHTML = `
        <td style="padding: 0; border: 1px solid var(--glass-border);"><input type="text" class="glossary-input" placeholder="Regex / Palavra" value="${deStr}"></td>
        <td style="padding: 0; border: 1px solid var(--glass-border); border-left: none;"><input type="text" class="glossary-input" placeholder="Substituto" value="${paraStr}"></td>
        <td style="text-align: center; border: 1px solid var(--glass-border); border-left: none;">
            <button type="button" class="btn-action badge failed" onclick="this.closest('tr').remove()" style="margin: 0;">X</button>
        </td>
    `;
    tbody.appendChild(tr);
}

async function loadConfig() {
    const response = await fetch('/api/config');
    const data = await response.json();
    document.getElementById('prompt-area').value = data.prompt || "";
    document.getElementById('api-groq').value = data.groq_key || "";
    document.getElementById('api-openai').value = data.openai_key || "";
    document.getElementById('api-gemini').value = data.gemini_key || "";
    document.getElementById('api-clickup').value = data.clickup_token || "";
    document.getElementById('api-clickup-list').value = data.list_id || "";
    document.getElementById('api-clickup-parent').value = data.parent_id || "";
    document.getElementById('api-clickup-tags').value = data.clickup_tags || "";
    document.getElementById('api-clickup-link').value = data.clickup_link || "";
    document.getElementById('api-clickup-description').value = data.clickup_description || "";
    document.getElementById('config-target-vehicle').value = data.target_vehicle || "";
    document.getElementById('year-range').value = data.year_range || "";
    document.getElementById('config-enable-filter').checked = (data.enable_filter !== "false");
    document.getElementById('config-enable-ai').checked = (data.enable_ai !== "false");
    
    document.getElementById('config-source-dir').value = data.source_dir || "";
    document.getElementById('config-processed-dir').value = data.processed_dir || "";
    document.getElementById('config-revisar-dir').value = data.revisar_dir || "";
    document.getElementById('config-chassi-dir').value = data.chassi_dir || "";
    
    // AI Default bindings
    const selectedProvider = data.ai_provider || "groq";
    document.getElementById('config-ai-provider').value = selectedProvider;
    updateAiUI(selectedProvider, data.ai_model);
    
    document.getElementById('config-ai-temp').value = data.ai_temperature !== undefined ? data.ai_temperature : 0.1;

    // Load Glossary
    const glRes = await fetch('/api/glossary');
    const glData = await glRes.json();
    const tbody = document.getElementById('glossary-tbody');
    tbody.innerHTML = ''; // clear
    if (glData && glData.length > 0) {
        glData.forEach(pair => addGlossaryRow(pair[0], pair[1]));
    } else {
        addGlossaryRow('', ''); // Add one empty row by default
    }
}
