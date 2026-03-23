document.addEventListener('DOMContentLoaded', () => {
    const backBtn = document.getElementById('backBtn');
    const proceedBtn = document.getElementById('proceedBtn');

    // Get parameters from URL
    const urlParams = new URLSearchParams(window.location.search);
    const targetUrl = urlParams.get('url');
    const reason = urlParams.get('reason') || 'rkn';
    const score = urlParams.get('score');

    // Update reason display based on source
    const sourceEl = document.getElementById('blockSource');
    const warningEl = document.getElementById('warningText');
    const statusEl = document.getElementById('statusValue');

    if (reason === 'ml') {
        if (sourceEl) sourceEl.textContent = 'ML-анализ';
        if (warningEl) warningEl.textContent =
            `Данный ресурс был проанализирован системой машинного обучения и признан содержащим экстремистский контент. ` +
            `Уровень угрозы: ${score || '?'}%.`;
        if (statusEl) {
            statusEl.textContent = 'ЭКСТРЕМИЗМ';
            statusEl.style.color = '#f97316';
        }
    } else {
        // Default: RKN
        if (sourceEl) sourceEl.textContent = 'РКН (Роскомнадзор)';
        if (warningEl) warningEl.textContent =
            'Данный ресурс находится в реестре запрещенных сайтов. Содержит материалы, признанные экстремистскими или опасными.';
    }

    backBtn.addEventListener('click', () => {
        window.location.href = 'https://www.google.com';
    });

    proceedBtn.addEventListener('click', async () => {
        if (!targetUrl) return;

        try {
            await chrome.runtime.sendMessage({
                action: 'allowRiskUrl',
                url: targetUrl
            });
            window.location.href = decodeURIComponent(targetUrl);
        } catch (e) {
            console.error('Error proceeding:', e);
            window.location.href = decodeURIComponent(targetUrl);
        }
    });
});
