// Apply theme immediately
const savedTheme = localStorage.getItem('cerberus-theme');
if (savedTheme === 'light') {
    document.body.classList.add('light-theme');
}

// Create floating particles
const particlesContainer = document.getElementById('particles');
for (let i = 0; i < 20; i++) {
    const particle = document.createElement('div');
    particle.className = 'particle';
    particle.style.left = Math.random() * 100 + '%';
    particle.style.animationDelay = Math.random() * 15 + 's';
    particle.style.animationDuration = (10 + Math.random() * 10) + 's';
    particlesContainer.appendChild(particle);
}

// Step management
function setStep(stepNum) {
    for (let i = 1; i <= 3; i++) {
        const el = document.getElementById('step' + i);
        el.classList.remove('active', 'done');
        if (i < stepNum) el.classList.add('done');
        if (i === stepNum) el.classList.add('active');
    }
    // Update progress bar: step 1 = 33%, step 2 = 66%, step 3 = 100%
    const progress = document.getElementById('progressBar');
    progress.style.width = Math.round((stepNum / 3) * 100) + '%';
}

// Get target URL from query parameter
const urlParams = new URLSearchParams(window.location.search);
const targetUrl = urlParams.get('url');

if (targetUrl) {
    const decodedUrl = decodeURIComponent(targetUrl);
    document.getElementById('targetUrl').textContent = decodedUrl;

    // Функция для получения и очистки HTML
    async function fetchAndCleanHTML(url) {
        try {
            const response = await fetch(url);
            if (!response.ok) return "";
            const html = await response.text();
            
            const parser = new DOMParser();
            const doc = parser.parseFromString(html, 'text/html');
            
            // Удаляем скрипты, стили, SVG и другие нетекстовые элементы
            doc.querySelectorAll('script, style, svg, noscript, iframe').forEach(el => el.remove());
            
            // Получаем чистый текст
            let text = doc.body ? doc.body.textContent : "";
            // Удаляем лишние пробелы и переносы
            text = text.replace(/\s+/g, ' ').trim();
            // Ограничиваем длину
            return text.substring(0, 15000);
        } catch (e) {
            console.error('Ошибка при получении HTML:', e);
            return "";
        }
    }

    // Step 1: Standard analysis (RKN, phishing, reputation)
    setStep(1);

    fetchAndCleanHTML(decodedUrl).then(cleanText => {
        fetch('http://localhost:8000/analyze', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                url: decodedUrl,
                html: cleanText
            })
        })
            .then(response => response.json())
            .then(data => {
                if (!data.success) {
                    console.error('Analysis failed:', data);
                    document.getElementById('targetUrl').textContent = 'Ошибка анализа. Перенаправление...';
                    setTimeout(() => {
                        window.location.href = decodedUrl;
                    }, 2000);
                    return;
                }

                // Step 2: ML analysis
                setStep(2);

                return fetch('http://localhost:8000/api/ml/analyze', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({
                        url: decodedUrl,
                        html: cleanText
                    })
                })
                    .then(mlResponse => mlResponse.json())
                    .then(mlData => {
                        console.log('ML analysis result:', mlData);

                        if (mlData.safe === false) {
                            // ML flagged as dangerous — redirect to risk page
                            const riskPage = chrome.runtime.getURL('frontend/risk.html');
                            const score = mlData.score || 0;
                            window.location.href = `${riskPage}?url=${encodeURIComponent(decodedUrl)}&reason=ml&score=${score}`;
                        } else {
                            // Step 3: All checks passed
                            setStep(3);
                            setTimeout(() => {
                                window.location.href = decodedUrl;
                            }, 500);
                        }
                    });
            })
            .catch(error => {
                console.error('Error:', error);
                document.getElementById('targetUrl').textContent = 'Ошибка соединения. Перенаправление...';
                setTimeout(() => {
                    window.location.href = decodedUrl;
                }, 2000);
            });
    });
} else {
    document.getElementById('targetUrl').textContent = 'URL не указан';
}
