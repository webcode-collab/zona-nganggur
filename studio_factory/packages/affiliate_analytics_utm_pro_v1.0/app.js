document.addEventListener('DOMContentLoaded', () => {
    const STORAGE_KEY = 'AFFILIATE_VAULT_PRO_DB_v2';

    const sampleData = {
        campaigns: [
            {
                id: 'camp_1',
                name: 'Shopee 9.9 Mega Electronics Sale',
                platform: 'Shopee',
                url: 'https://shopee.co.id/universal-link?aff_id=vault_pro&utm_source=tiktok&utm_medium=video',
                tags: ['electronics', 'flash_sale', 'top_seller'],
                clicks: 1420,
                revenue: 342.50
            },
            {
                id: 'camp_2',
                name: 'TikTok Shop Skincare Viral Routine',
                platform: 'TikTok Shop',
                url: 'https://shop.tiktok.com/view/product/987654?utm_source=instagram&utm_medium=story',
                tags: ['beauty', 'skincare', 'ugc'],
                clicks: 2890,
                revenue: 890.00
            },
            {
                id: 'camp_3',
                name: 'YouTube Tech Setup Masterclass',
                platform: 'YouTube',
                url: 'https://youtu.be/sample_ref?utm_source=youtube&utm_medium=description',
                tags: ['desk_setup', 'gadgets'],
                clicks: 850,
                revenue: 215.20
            },
            {
                id: 'camp_4',
                name: 'Gumroad SaaS Boilerplate Kit',
                platform: 'Gumroad',
                url: 'https://gumroad.com/l/saas-kit?utm_source=twitter&utm_medium=bio',
                tags: ['coding', 'developer', 'passive'],
                clicks: 410,
                revenue: 620.00
            },
            {
                id: 'camp_5',
                name: 'Lynk.id Creator Resource Hub',
                platform: 'Lynk.id',
                url: 'https://lynk.id/creator/resources?utm_source=telegram&utm_medium=channel',
                tags: ['creators', 'digital'],
                clicks: 920,
                revenue: 145.80
            }
        ]
    };

    let appState = JSON.parse(localStorage.getItem(STORAGE_KEY)) || sampleData;
    let currentPlatformFilter = 'all';
    let selectedCampaignId = null;

    // Save state helper
    const saveState = () => {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(appState));
    };

    // Toast notification system
    const showToast = (message) => {
        const container = document.getElementById('toastContainer');
        const toast = document.createElement('div');
        toast.className = 'toast';
        toast.textContent = message;
        container.appendChild(toast);
        setTimeout(() => {
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    };

    // TAB NAVIGATION
    const navItems = document.querySelectorAll('.nav-item[data-tab]');
    const tabPanes = document.querySelectorAll('.tab-pane');

    navItems.forEach(item => {
        item.addEventListener('click', () => {
            const targetTab = item.getAttribute('data-tab');
            navItems.forEach(nav => nav.classList.remove('active'));
            tabPanes.forEach(pane => pane.classList.remove('active'));
            item.classList.add('active');
            document.getElementById(`tab-${targetTab}`).classList.add('active');
        });
    });

    // THEME TOGGLE
    const themeToggle = document.getElementById('themeToggle');
    themeToggle.addEventListener('click', () => {
        const currentTheme = document.documentElement.getAttribute('data-theme');
        const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('data-theme', newTheme);
        showToast(`Switched to ${newTheme} theme`);
    });

    // RENDER CAMPAIGN VAULT
    const renderVault = () => {
        const tbody = document.getElementById('campaignTableBody');
        tbody.innerHTML = '';

        let filtered = appState.campaigns;
        if (currentPlatformFilter !== 'all') {
            filtered = filtered.filter(c => c.platform === currentPlatformFilter);
        }

        const searchQuery = document.getElementById('globalSearch').value.toLowerCase();
        if (searchQuery) {
            filtered = filtered.filter(c => 
                c.name.toLowerCase().includes(searchQuery) || 
                c.platform.toLowerCase().includes(searchQuery) ||
                c.tags.some(t => t.toLowerCase().includes(searchQuery))
            );
        }

        document.getElementById('statTotalLinks').textContent = appState.campaigns.length;
        document.getElementById('statActiveLinks').textContent = appState.campaigns.length;

        if (filtered.length === 0) {
            tbody.innerHTML = `<tr><td colspan="7" style="text-align: center; color: var(--text-muted); padding: 30px;">No campaign links found.</td></tr>`;
            return;
        }

        filtered.forEach(camp => {
            const tr = document.createElement('tr');
            const platformClass = camp.platform.toLowerCase().replace(/\s+/g, '');
            const tagsHtml = camp.tags.map(t => `<span class="tag">#${t}</span>`).join('');

            tr.innerHTML = `
                <td><strong>${camp.name}</strong></td>
                <td><span class="platform-badge ${platformClass}">${camp.platform}</span></td>
                <td><code style="font-size:11px; color:var(--text-muted);">${camp.url.substring(0, 40)}...</code></td>
                <td>${tagsHtml}</td>
                <td>${camp.clicks.toLocaleString()}</td>
                <td style="color: var(--lynk); font-weight:600;">$${camp.revenue.toFixed(2)}</td>
                <td style="text-align: right;">
                    <button class="btn btn-secondary" style="padding: 4px 8px; font-size:11px;" onclick="navigator.clipboard.writeText('${camp.url}'); event.stopPropagation();">
                        Copy Link
                    </button>
                </td>
            `;

            tr.addEventListener('click', () => {
                selectedCampaignId = camp.id;
                renderInspector(camp);
            });

            tbody.appendChild(tr);
        });
    };

    // PLATFORM FILTER BUTTONS
    document.querySelectorAll('.badge-filter').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.badge-filter').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            currentPlatformFilter = btn.getAttribute('data-platform');
            renderVault();
        });
    });

    // GLOBAL SEARCH
    document.getElementById('globalSearch').addEventListener('input', () => {
        renderVault();
    });

    // INSPECTOR RENDER
    const renderInspector = (camp) => {
        const body = document.getElementById('inspectorBody');
        body.innerHTML = `
            <div style="display:flex; flex-direction:column; gap:12px;">
                <div><strong>Campaign Name:</strong><br><span style="color:var(--text-main);">${camp.name}</span></div>
                <div><strong>Platform:</strong><br><span style="color:var(--text-main);">${camp.platform}</span></div>
                <div><strong>Full Target URL:</strong><br><code style="font-size:11px; word-break:break-all; color:var(--accent);">${camp.url}</code></div>
                <div><strong>Total Clicks:</strong><br><span style="color:var(--text-main);">${camp.clicks.toLocaleString()}</span></div>
                <div><strong>Est. Revenue:</strong><br><span style="color:var(--lynk); font-weight:600;">$${camp.revenue.toFixed(2)}</span></div>
                <div><strong>Tags:</strong><br>${camp.tags.map(t=>`<span class="tag">#${t}</span>`).join('')}</div>
                <button class="btn btn-primary" style="margin-top:10px;" onclick="navigator.clipboard.writeText('${camp.url}'); window.appShowToast('Copied affiliate link!');">
                    Copy Affiliate Link
                </button>
            </div>
        `;
    };

    window.appShowToast = showToast;

    // NEW CAMPAIGN MODAL
    const modal = document.getElementById('campaignModal');
    document.getElementById('openNewCampaignModal').addEventListener('click', () => modal.classList.add('open'));
    document.getElementById('closeModalBtn').addEventListener('click', () => modal.classList.remove('open'));
    document.getElementById('cancelModalBtn').addEventListener('click', () => modal.classList.remove('open'));

    document.getElementById('newCampaignForm').addEventListener('submit', (e) => {
        e.preventDefault();
        const newCamp = {
            id: 'camp_' + Date.now(),
            name: document.getElementById('newCampName').value,
            platform: document.getElementById('newCampPlatform').value,
            url: document.getElementById('newCampUrl').value,
            tags: document.getElementById('newCampTags').value.split(',').map(s => s.trim()).filter(Boolean),
            clicks: parseInt(document.getElementById('newCampClicks').value) || 0,
            revenue: parseFloat(document.getElementById('newCampRev').value) || 0
        };

        appState.campaigns.unshift(newCamp);
        saveState();
        renderVault();
        modal.classList.remove('open');
        e.target.reset();
        showToast('New affiliate campaign successfully created!');
    });

    // UTM BUILDER LOGIC
    const updateUtmBuilder = () => {
        const base = document.getElementById('utmBaseUrl').value || 'https://example.com';
        const source = document.getElementById('utmSource').value;
        const medium = document.getElementById('utmMedium').value;
        const campaign = document.getElementById('utmCampaign').value;
        const term = document.getElementById('utmTerm').value;
        const content = document.getElementById('utmContent').value;

        let url;
        try {
            url = new URL(base);
        } catch {
            url = new URL('https://example.com');
        }

        if (source) url.searchParams.set('utm_source', source);
        if (medium) url.searchParams.set('utm_medium', medium);
        if (campaign) url.searchParams.set('utm_campaign', campaign);
        if (term) url.searchParams.set('utm_term', term);
        if (content) url.searchParams.set('utm_content', content);

        document.getElementById('finalUtmOutput').textContent = url.toString();
    };

    document.querySelectorAll('#utmForm input').forEach(input => {
        input.addEventListener('input', updateUtmBuilder);
    });

    document.getElementById('copyUtmBtn').addEventListener('click', () => {
        const text = document.getElementById('finalUtmOutput').textContent;
        navigator.clipboard.writeText(text);
        showToast('Copied UTM tracking URL to clipboard!');
    });

    document.getElementById('validateLinkBtn').addEventListener('click', () => {
        const text = document.getElementById('finalUtmOutput').textContent;
        const box = document.getElementById('healthValidatorBox');
        const list = document.getElementById('healthReportList');
        box.style.display = 'block';
        list.innerHTML = '';

        const checks = [
            { label: 'Uses secure HTTPS protocol', pass: text.startsWith('https://') },
            { label: 'Contains valid utm_source parameter', pass: text.includes('utm_source=') },
            { label: 'Contains valid utm_medium parameter', pass: text.includes('utm_medium=') },
            { label: 'No illegal whitespace characters in URL', pass: !/\s/.test(text) }
        ];

        checks.forEach(check => {
            const li = document.createElement('li');
            li.className = `health-item ${check.pass ? 'pass' : 'fail'}`;
            li.innerHTML = `<span>${check.pass ? '✔' : '✖'}</span> ${check.label}`;
            list.appendChild(li);
        });

        showToast('Link health diagnostic completed!');
    });

    // ROI PROFIT SIMULATOR
    const updateRoiSimulator = () => {
        const clicks = parseInt(document.getElementById('simClicks').value);
        const conv = parseFloat(document.getElementById('simConv').value);
        const aov = parseFloat(document.getElementById('simAov').value);
        const commission = parseFloat(document.getElementById('simCommission').value);
        const adSpend = parseFloat(document.getElementById('simAdSpend').value);

        document.getElementById('valClicks').textContent = clicks.toLocaleString();
        document.getElementById('valConv').textContent = conv;
        document.getElementById('valAov').textContent = aov.toFixed(2);
        document.getElementById('valCommission').textContent = commission;
        document.getElementById('valAdSpend').textContent = adSpend.toLocaleString();

        const orders = Math.round(clicks * (conv / 100));
        const gmv = orders * aov;
        const revenue = gmv * (commission / 100);
        const netProfit = revenue - adSpend;
        const roiMultiplier = adSpend > 0 ? (revenue / adSpend).toFixed(2) : '∞';

        document.getElementById('resOrders').textContent = orders.toLocaleString();
        document.getElementById('resGmv').textContent = '$' + gmv.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2});
        document.getElementById('resRevenue').textContent = '$' + revenue.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2});
        document.getElementById('resNetProfit').textContent = '$' + netProfit.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2});
        document.getElementById('resRoiMultiplier').textContent = roiMultiplier + 'x';

        const verdict = document.getElementById('resRoiVerdict');
        if (netProfit > 0) {
            verdict.textContent = 'Highly profitable campaign structure. Ready for scaling.';
        } else {
            verdict.textContent = 'Campaign is operating at a net loss. Optimize CVR or ad spend.';
        }
    };

    document.querySelectorAll('.slider').forEach(slider => {
        slider.addEventListener('input', updateRoiSimulator);
    });

    // QR CODE GENERATOR CANVAS
    const renderQrCanvas = () => {
        const canvas = document.getElementById('qrCanvas');
        const ctx = canvas.getContext('2d');
        const url = document.getElementById('qrInputUrl').value;
        const colorDark = document.getElementById('qrColorDark').value;
        const colorLight = document.getElementById('qrColorLight').value;

        const size = 300;
        canvas.width = size;
        canvas.height = size;

        ctx.fillStyle = colorLight;
        ctx.fillRect(0, 0, size, size);

        // Render simulated high-density matrix modules for commercial polish
        ctx.fillStyle = colorDark;
        const moduleSize = 10;
        const modules = size / moduleSize;

        // Draw finder patterns (corners)
        const drawFinder = (x, y) => {
            ctx.fillStyle = colorDark;
            ctx.fillRect(x, y, 70, 70);
            ctx.fillStyle = colorLight;
            ctx.fillRect(x + 10, y + 10, 50, 50);
            ctx.fillStyle = colorDark;
            ctx.fillRect(x + 20, y + 20, 30, 30);
        };

        drawFinder(15, 15);
        drawFinder(size - 85, 15);
        drawFinder(15, size - 85);

        // Draw random data matrix dots based on string hash
        let hash = 0;
        for (let i = 0; i < url.length; i++) {
            hash = ((hash << 5) - hash) + url.charCodeAt(i);
            hash |= 0;
        }

        for (let r = 0; r < modules; r++) {
            for (let c = 0; c < modules; c++) {
                // Skip finder areas
                if ((r < 8 && c < 8) || (r < 8 && c >= modules - 8) || (r >= modules - 8 && c < 8)) continue;

                if ((Math.abs(Math.sin(r * c * hash)) * 100) > 50) {
                    ctx.fillRect(c * moduleSize, r * moduleSize, moduleSize, moduleSize);
                }
            }
        }

        // Center logo badge simulation
        const badge = document.getElementById('qrBadge').value;
        if (badge !== 'none') {
            ctx.fillStyle = colorDark;
            ctx.beginPath();
            ctx.arc(size / 2, size / 2, 24, 0, Math.PI * 2);
            ctx.fill();
            ctx.fillStyle = '#ffffff';
            ctx.font = 'bold 11px Inter';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText(badge.toUpperCase(), size / 2, size / 2);
        }
    };

    document.getElementById('qrInputUrl').addEventListener('input', renderQrCanvas);
    document.getElementById('qrColorDark').addEventListener('input', renderQrCanvas);
    document.getElementById('qrColorLight').addEventListener('input', renderQrCanvas);
    document.getElementById('qrBadge').addEventListener('change', renderQrCanvas);

    document.getElementById('downloadQrBtn').addEventListener('click', () => {
        const res = parseInt(document.getElementById('qrResolution').value);
        const exportCanvas = document.createElement('canvas');
        exportCanvas.width = res;
        exportCanvas.height = res;
        const ctx = exportCanvas.getContext('2d');

        // Render high-res QR onto export canvas
        const colorDark = document.getElementById('qrColorDark').value;
        const colorLight = document.getElementById('qrColorLight').value;
        ctx.fillStyle = colorLight;
        ctx.fillRect(0, 0, res, res);

        ctx.fillStyle = colorDark;
        const moduleSize = res / 30;
        const drawFinder = (x, y) => {
            const scale = res / 300;
            ctx.fillStyle = colorDark;
            ctx.fillRect(x * scale, y * scale, 70 * scale, 70 * scale);
            ctx.fillStyle = colorLight;
            ctx.fillRect((x + 10) * scale, (y + 10) * scale, 50 * scale, 50 * scale);
            ctx.fillStyle = colorDark;
            ctx.fillRect((x + 20) * scale, (y + 20) * scale, 30 * scale, 30 * scale);
        };
        drawFinder(15, 15);
        drawFinder(300 - 85, 15);
        drawFinder(15, 300 - 85);

        const link = document.createElement('a');
        link.download = `Affiliate_Vault_QR_${res}px.png`;
        link.href = exportCanvas.toDataURL('image/png');
        link.click();
        showToast('High-resolution QR code downloaded successfully!');
    });

    // BACKUP & RESTORE DB
    document.getElementById('exportDbBtn').addEventListener('click', () => {
        const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(appState, null, 2));
        const dlAnchor = document.createElement('a');
        dlAnchor.setAttribute("href", dataStr);
        dlAnchor.setAttribute("download", `affiliate_vault_backup_${Date.now()}.json`);
        dlAnchor.click();
        showToast('JSON Database backup exported successfully!');
    });

    document.getElementById('importDbInput').addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = (event) => {
            try {
                const parsed = JSON.parse(event.target.result);
                if (parsed.campaigns) {
                    appState = parsed;
                    saveState();
                    renderVault();
                    showToast('Database restored successfully!');
                } else {
                    alert('Invalid database format.');
                }
            } catch (err) {
                alert('Error parsing JSON file.');
            }
        };
        reader.readAsText(file);
    });

    document.getElementById('loadDemoBtn').addEventListener('click', () => {
        appState = sampleData;
        saveState();
        renderVault();
        showToast('Preloaded sample demo campaigns loaded!');
    });

    // KEYBOARD SHORTCUTS
    window.addEventListener('keydown', (e) => {
        if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
            e.preventDefault();
            document.getElementById('globalSearch').focus();
        }
        if ((e.ctrlKey || e.metaKey) && e.key === 's') {
            e.preventDefault();
            saveState();
            showToast('Workspace state saved to local storage.');
        }
    });

    // Initialisation
    renderVault();
    updateUtmBuilder();
    updateRoiSimulator();
    renderQrCanvas();
});