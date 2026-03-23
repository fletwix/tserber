// Цербер - Chrome Extension Frontend Logic

const API_URL = 'http://localhost:8000';

document.addEventListener('DOMContentLoaded', () => {
    initThemeToggle();
    initProtectionToggle();
    initFilterChips();
    initActionButtons();
    initCurrentPage();
});

// Theme toggle functionality
function initThemeToggle() {
    const themeToggle = document.getElementById('themeToggle');
    const savedTheme = localStorage.getItem('cerberus-theme');

    // Применяем сохранённую тему при загрузке
    if (savedTheme === 'light') {
        document.body.classList.add('light-theme');
    }

    themeToggle.addEventListener('click', () => {
        const isLight = document.body.classList.toggle('light-theme');
        localStorage.setItem('cerberus-theme', isLight ? 'light' : 'dark');
    });
}

// Получить текущий URL и HTML страницы
async function initCurrentPage() {
    try {
        // Получаем активную вкладку
        const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });

        if (tab && tab.url) {
            // Отображаем URL в интерфейсе
            document.getElementById('currentUrl').textContent = tab.url;

            // Check for restricted URLs
            if (tab.url.startsWith('chrome://') || tab.url.startsWith('edge://') || tab.url.startsWith('about:') || tab.url.startsWith('devtools://')) {
                console.log('Restricted URL, skipping analysis');
                updateStatus('rknStatus', { text: 'системная', class: 'neutral' });
                updateStatus('phishingStatus', { text: 'пропущено', class: 'neutral' });
                updateStatus('reputationStatus', { text: 'доверенная', class: 'success' });
                return;
            }

            // Получаем только чистый текст страницы через scripting API
            try {
                const results = await chrome.scripting.executeScript({
                    target: { tabId: tab.id },
                    func: () => {
                        if (!document.body) return "";
                        let clone = document.body.cloneNode(true);
                        clone.querySelectorAll('script, style, svg, noscript, iframe').forEach(el => el.remove());
                        let text = clone.textContent || "";
                        return text.replace(/\s+/g, ' ').trim().substring(0, 15000);
                    }
                });

                if (results && results[0] && results[0].result) {
                    const cleanText = results[0].result;

                    // Отправляем данные на бэкенд
                    await sendToBackend(tab.url, cleanText);
                }
            } catch (scriptError) {
                console.warn('Script execution failed (likely restricted domain):', scriptError);
                // Still try to send URL to backend for basic check if possible, or just exit
                await sendToBackend(tab.url, "");
            }
        }
    } catch (error) {
        console.error('Ошибка при получении данных страницы:', error);
        document.getElementById('currentUrl').textContent = 'Не удалось получить URL';
    }
}

// Отправка данных на FastAPI бэкенд
async function sendToBackend(url, html) {
    try {
        const response = await fetch(`${API_URL}/analyze`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                url: url,
                html: html,
                timestamp: new Date().toISOString()
            })
        });

        if (response.ok) {
            const data = await response.json();
            console.log('Ответ от сервера:', data);

            // Обновляем статусы на основе ответа сервера
            if (data.rkn_status) {
                updateStatus('rknStatus', data.rkn_status);
                if (data.rkn_status.class === 'danger') {
                    reportToOrg(url, 'RKN Blocked: ' + data.rkn_status.text);
                }
            }
            if (data.phishing_status) {
                updateStatus('phishingStatus', data.phishing_status);
                if (data.phishing_status.class === 'danger') {
                    reportToOrg(url, 'Phishing Detected: ' + data.phishing_status.text);
                }
            }
            if (data.reputation_status) {
                updateStatus('reputationStatus', data.reputation_status);
            }
        } else {
            console.error('Ошибка сервера:', response.status);
        }
    } catch (error) {
        console.error('Ошибка при отправке на бэкенд:', error);
    }
}

// Обновление статуса в UI
function updateStatus(elementId, status) {
    const element = document.getElementById(elementId);
    if (element) {
        element.textContent = status.text || status;
        element.className = 'metric-value ' + (status.class || 'success');
    }
}

// Protection toggle button
function initProtectionToggle() {
    const toggleBtn = document.getElementById('protectionToggle');
    const logoIndicator = document.querySelector('.logo-indicator');
    const currentPageCard = document.querySelector('.current-page-card');

    toggleBtn.addEventListener('click', () => {
        const isActive = toggleBtn.classList.contains('active');

        if (isActive) {
            toggleBtn.classList.remove('active');
            toggleBtn.classList.add('inactive');
            toggleBtn.textContent = 'Выключена';
            logoIndicator.style.background = '#6b7280';
            // Скрываем карточку с текущей страницей
            if (currentPageCard) {
                currentPageCard.style.display = 'none';
            }
        } else {
            toggleBtn.classList.remove('inactive');
            toggleBtn.classList.add('active');
            toggleBtn.textContent = 'Включена';
            logoIndicator.style.background = '#22c55e';
            // Показываем карточку с текущей страницей
            if (currentPageCard) {
                currentPageCard.style.display = 'block';
            }
        }
    });
}

// Filter mode chips
function initFilterChips() {
    const chips = document.querySelectorAll('.chip');

    chips.forEach(chip => {
        chip.addEventListener('click', () => {
            chips.forEach(c => c.classList.remove('active'));
            chip.classList.add('active');

            const mode = chip.dataset.mode;
            console.log('Filter mode changed to:', mode);
        });
    });
}

// Action buttons
function initActionButtons() {
    const reanalyzeBtn = document.getElementById('reanalyzeBtn');
    const whitelistBtn = document.getElementById('whitelistBtn');

    reanalyzeBtn.addEventListener('click', () => {
        reanalyzeBtn.textContent = 'Анализ...';
        reanalyzeBtn.disabled = true;

        setTimeout(() => {
            reanalyzeBtn.textContent = 'Переанализировать';
            reanalyzeBtn.disabled = false;
            console.log('Page reanalyzed');
        }, 1500);
    });

    whitelistBtn.addEventListener('click', async () => {
        const currentUrl = document.getElementById('currentUrl').textContent;

        if (!currentUrl || currentUrl === 'Не удалось получить URL' || currentUrl.startsWith('chrome://')) {
            whitelistBtn.textContent = 'Недоступно';
            setTimeout(() => whitelistBtn.textContent = 'Добавить в белый список', 2000);
            return;
        }

        console.log('Adding to whitelist:', currentUrl);
        whitelistBtn.disabled = true;

        try {
            const response = await fetch(`${API_URL}/whitelist`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ url: currentUrl })
            });

            if (response.ok) {
                const data = await response.json();
                console.log('Whitelisted:', data);
                whitelistBtn.textContent = 'Добавлено ✓';
                whitelistBtn.classList.remove('btn-secondary');
                whitelistBtn.classList.add('btn-success');
            } else {
                const errText = await response.text();
                console.error('Failed to whitelist. Status:', response.status, 'Body:', errText);
                whitelistBtn.textContent = 'Ошибка';
            }
        } catch (error) {
            console.error('Error whitelisting:', error);
            whitelistBtn.textContent = 'Ошибка сети';
        }

        setTimeout(() => {
            whitelistBtn.textContent = 'Добавить в белый список';
            whitelistBtn.disabled = false;
            whitelistBtn.classList.remove('btn-success');
            whitelistBtn.classList.add('btn-secondary');
        }, 2000);
    });

    initOrgConnection();
}

// --- Org Connection Logic ---

function initOrgConnection() {
    const connectBtn = document.getElementById('connectOrgBtn');
    const input = document.getElementById('inviteCodeInput');
    const disconnectedState = document.getElementById('orgDisconnectedState');
    const connectedState = document.getElementById('orgConnectedState');
    const orgNameDisplay = document.getElementById('orgNameDisplay');
    const errorText = document.getElementById('orgError');

    // Check saved state
    chrome.storage.local.get(['orgName', 'extensionId'], (result) => {
        if (result.orgName) {
            showConnected(result.orgName);
        } else {
            // Generate extension ID if not exists
            if (!result.extensionId) {
                const newId = crypto.randomUUID();
                chrome.storage.local.set({ extensionId: newId });
            }
        }
    });

    function showConnected(name) {
        disconnectedState.style.display = 'none';
        connectedState.style.display = 'block';
        orgNameDisplay.textContent = name;
    }

    connectBtn.addEventListener('click', async () => {
        const code = input.value.trim();
        if (!code) return;

        errorText.style.display = 'none';
        connectBtn.disabled = true;
        connectBtn.textContent = '...';

        try {
            // Get ID
            const stored = await chrome.storage.local.get(['extensionId']);
            let extId = stored.extensionId;
            if (!extId) {
                extId = crypto.randomUUID();
                await chrome.storage.local.set({ extensionId: extId });
            }

            const response = await fetch(`${API_URL}/api/org/join`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ invite_code: code, extension_id: extId })
            });

            if (response.ok) {
                const data = await response.json();
                chrome.storage.local.set({ orgName: data.org_name });
                showConnected(data.org_name);
            } else {
                errorText.style.display = 'block';
                errorText.textContent = response.status === 404 ? 'Организация не найдена' : 'Ошибка подключения';
            }
        } catch (e) {
            console.error(e);
            errorText.style.display = 'block';
            errorText.textContent = 'Ошибка сети';
        } finally {
            connectBtn.disabled = false;
            connectBtn.textContent = 'Войти';
        }
    });
}

async function reportToOrg(url, reason) {
    const stored = await chrome.storage.local.get(['extensionId', 'orgName']);
    if (!stored.extensionId || !stored.orgName) return;

    try {
        await fetch(`${API_URL}/api/report`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                extension_id: stored.extensionId,
                url: url,
                reason: reason
            })
        });
        console.log('Report sent to org');
    } catch (e) {
        console.error('Failed to send report', e);
    }
}
