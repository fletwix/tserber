// Цербер - Background Service Worker

// Список URL, которые не нужно перехватывать
const EXCLUDED_URLS = [
    'chrome://',
    'chrome-extension://',
    'about:',
    'edge://',
    'file://',
    'localhost',
    '127.0.0.1'
];

// Список запрещенных сайтов (экстремистский контент)
const BLACKLISTED_DOMAINS = [
    'instagram.com',
    'www.instagram.com',
    'facebook.com',
    'www.facebook.com',
    'whatsapp.com',
    'www.whatsapp.com',
    'web.whatsapp.com',
    'youtube.com',
    'www.youtube.com'
];

// Polling interval in milliseconds (5 seconds)
const POLL_INTERVAL = 5000;
const API_URL = 'http://localhost:8000';

let whitelistedDomains = [];
// Temporary allowed risk URLs (session only)
let allowedRiskUrls = new Set();
// Track tabs that are currently in the loading/verification phase
let processingTabs = new Set();

let rknBlacklist = new Set();
// Load massive local blacklist
async function loadBlacklist() {
    try {
        const url = chrome.runtime.getURL('rkn_blacklist.json');
        const response = await fetch(url);
        if (response.ok) {
            const domains = await response.json();
            rknBlacklist = new Set(domains);
            console.log(`Цербер: Loaded ${rknBlacklist.size} blacklisted domains.`);
        }
    } catch (error) {
        console.error('Failed to load local blacklist:', error);
    }
}
loadBlacklist();

// Fetch whitelist from backend
async function updateWhitelist() {
    try {
        const response = await fetch(`${API_URL}/whitelist`);
        if (response.ok) {
            whitelistedDomains = await response.json();
            await chrome.storage.local.set({ whitelistedDomains });
            console.log('Whitelist updated:', whitelistedDomains);
        }
    } catch (error) {
        console.error('Failed to update whitelist:', error);
    }
}

// Start polling
setInterval(updateWhitelist, POLL_INTERVAL);
updateWhitelist(); // Initial fetch

// Проверка, нужно ли перехватывать URL
function shouldIntercept(url) {
    if (!url) return false;

    // Check excluded URLs
    for (const excluded of EXCLUDED_URLS) {
        if (url.includes(excluded)) {
            return false;
        }
    }

    // Check whitelist
    try {
        const urlObj = new URL(url);
        const domain = urlObj.hostname;

        console.log(`Цербер: Checking URL ${url}, domain: ${domain}`);

        if (whitelistedDomains.includes(domain)) {
            console.log(`Цербер: Domain ${domain} is whitelisted directly.`);
            return false;
        }
        // Also check if any whitelisted domain is a suffix (e.g. subdomains)
        if (whitelistedDomains.some(d => domain.endsWith(d))) {
            console.log(`Цербер: Domain ${domain} matches whitelist suffix.`);
            return false;
        }

        // Check if explicitly allowed by user after warning
        if (allowedRiskUrls.has(domain) || allowedRiskUrls.has(url)) {
            console.log(`Цербер: Domain ${domain} is in allowedRiskUrls.`);
            return false;
        }

        // Check blacklist
        if (BLACKLISTED_DOMAINS.includes(domain) || rknBlacklist.has(domain)) {
            console.log(`Цербер: Domain ${domain} is BLACKLISTED (Risk).`);
            return 'risk';
        }

    } catch (e) {
        console.error('Error parsing URL:', e);
    }

    return url.startsWith('http://') || url.startsWith('https://');
}

// Получить URL страницы загрузки
function getLoadingPageUrl(targetUrl) {
    const loadingPage = chrome.runtime.getURL('frontend/loading.html');
    return `${loadingPage}?url=${encodeURIComponent(targetUrl)}`;
}

// Получить URL страницы риска
function getRiskPageUrl(targetUrl) {
    const riskPage = chrome.runtime.getURL('frontend/risk.html');
    return `${riskPage}?url=${encodeURIComponent(targetUrl)}&reason=rkn`;
}

// Проверка, обработан ли уже этот URL для этой вкладки
async function isUrlProcessed(tabId, url) {
    const key = `tab_${tabId}`;
    const result = await chrome.storage.session.get(key);
    return result[key] === url;
}

// Пометить URL как обработанный
async function markUrlProcessed(tabId, url) {
    const key = `tab_${tabId}`;
    await chrome.storage.session.set({ [key]: url });
}

// Очистить обработанный URL
async function clearProcessedUrl(tabId) {
    const key = `tab_${tabId}`;
    await chrome.storage.session.remove(key);
}

// Слушаем сообщения от фронтенда
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.action === 'allowRiskUrl') {
        try {
            const urlObj = new URL(message.url);
            allowedRiskUrls.add(urlObj.hostname);
            console.log('Цербер: Разрешен риск-URL:', message.url);
            sendResponse({ success: true });
        } catch (e) {
            console.error('Error allowing risk URL:', e);
            sendResponse({ success: false });
        }
    }
    return true; // Keep channel open
});

// Слушаем навигацию до того, как запрос будет отправлен
chrome.webNavigation.onBeforeNavigate.addListener(async (details) => {
    // Проверяем только основной фрейм
    if (details.frameId !== 0) return;

    const url = details.url;
    const tabId = details.tabId;

    const loadingUrl = chrome.runtime.getURL('frontend/loading.html');
    const riskUrl = chrome.runtime.getURL('frontend/risk.html');

    // Если это страницы расширения - не трогаем
    if (url.startsWith(loadingUrl) || url.startsWith(riskUrl)) {
        return;
    }

    // Проверяем статус перехвата
    const interceptStatus = shouldIntercept(url);

    // Если это риск-сайт
    if (interceptStatus === 'risk') {
        const isProcessed = await isUrlProcessed(tabId, url);

        // Если уже был обработан (значит прошла проверка загрузкой), показываем риск
        if (isProcessed) {
            console.log('Цербер: Проверка пройдена, показываем риск:', url);
            chrome.tabs.update(tabId, {
                url: getRiskPageUrl(url)
            });
            return;
        }

        // Если еще не обработан, отправляем на загрузку (проверку)
        console.log('Цербер: Подозрительный сайт, начинаем проверку:', url);

        // Помечаем как обработанный, чтобы после Loading вернуло сюда и мы показали Risk
        await markUrlProcessed(tabId, url);

        chrome.tabs.update(tabId, {
            url: getLoadingPageUrl(url)
        });
        return;
    }

    // Проверяем нужно ли перехватывать (стандартная проверка для белого списка)
    if (interceptStatus === true) {
        const isProcessed = await isUrlProcessed(tabId, url);

        if (isProcessed) {
            console.log('Цербер: Проверка пройдена (общий), пропускаем:', url);
            return;
        }

        // Запоминаем URL как обработанный
        await markUrlProcessed(tabId, url);
        console.log('Цербер: Перенаправляем на страницу загрузки:', url);

        // Перенаправляем на страницу загрузки
        chrome.tabs.update(tabId, {
            url: getLoadingPageUrl(url)
        });
    }
});

// Очищаем данные при закрытии вкладки
chrome.tabs.onRemoved.addListener(async (tabId) => {
    await clearProcessedUrl(tabId);
});

console.log('Цербер: Background service worker запущен');
