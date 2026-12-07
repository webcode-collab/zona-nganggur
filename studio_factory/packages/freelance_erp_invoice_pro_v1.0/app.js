document.addEventListener('DOMContentLoaded', () => {
    // DEFAULT INITIAL STATE
    const defaultState = {
        theme: 'light',
        settings: {
            senderName: 'TechFlow Agency',
            senderTaxId: 'US-982736192',
            senderAddress: '100 Silicon Way, Suite 400\nSan Francisco, CA 94107',
            currency: 'USD',
            brandColor: '#2563eb'
        },
        clients: [
            {
                id: 'cli-1',
                company: 'Acme Corporation',
                contact: 'John Doe',
                email: 'john@acme.com',
                phone: '+1 (555) 019-2834',
                taxId: 'US-123456789',
                address: '742 Evergreen Terrace\nSpringfield, OR 97477'
            },
            {
                id: 'cli-2',
                company: 'Stellar Tech Labs',
                contact: 'Sarah Jenkins',
                email: 'sarah@stellar.io',
                phone: '+1 (555) 839-2012',
                taxId: 'US-987654321',
                address: '500 Innovation Blvd\nAustin, TX 78701'
            }
        ],
        invoices: [
            {
                id: 'inv-1',
                number: 'INV-2025-001',
                type: 'invoice',
                clientId: 'cli-1',
                currency: 'USD',
                status: 'Paid',
                issueDate: '2025-01-10',
                dueDate: '2025-02-10',
                taxRate: 10,
                discountRate: 5,
                deposit: 0,
                notes: 'Thank you for your business. Payment received via Wire Transfer.',
                items: [
                    { description: 'Enterprise UI/UX Redesign', qty: 1, rate: 4500 },
                    { description: 'Frontend React Architecture', qty: 40, rate: 120 }
                ]
            },
            {
                id: 'inv-2',
                number: 'INV-2025-002',
                type: 'invoice',
                clientId: 'cli-2',
                currency: 'USD',
                status: 'Pending',
                issueDate: '2025-02-01',
                dueDate: '2025-03-01',
                taxRate: 8,
                discountRate: 0,
                deposit: 500,
                notes: 'Please remit payment within 30 days.',
                items: [
                    { description: 'Cloud Infrastructure Setup', qty: 1, rate: 2800 },
                    { description: 'DevOps Security Audit', qty: 1, rate: 1500 }
                ]
            }
        ]
    };

    // LOAD STATE FROM LOCALSTORAGE
    let appState = JSON.parse(localStorage.getItem('ai_factory_erp_state')) || defaultState;

    function saveState() {
        localStorage.setItem('ai_factory_erp_state', JSON.stringify(appState));
    }

    // DOM ELEMENTS
    const bodyEl = document.body;
    const themeToggleBtn = document.getElementById('themeToggle');
    const mobileToggle = document.getElementById('mobileToggle');
    const sidebar = document.getElementById('sidebar');
    const breadcrumb = document.getElementById('breadcrumb');
    const loadDemoBtn = document.getElementById('loadDemoBtn');
    const helpBtn = document.getElementById('helpBtn');
    const helpModal = document.getElementById('helpModal');
    const closeHelpModal = document.getElementById('closeHelpModal');
    const closeHelpBtn = document.getElementById('closeHelpBtn');
    const globalNewInvoiceBtn = document.getElementById('globalNewInvoiceBtn');

    // NAVIGATION TABS
    const navItems = document.querySelectorAll('.nav-item');
    const tabPanes = document.querySelectorAll('.tab-pane');

    // TOAST NOTIFICATION SYSTEM
    function showToast(message, type = 'success') {
        const container = document.getElementById('toastContainer');
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        let icon = '✓';
        if (type === 'error') icon = '✕';
        if (type === 'info') icon = 'ℹ';

        toast.innerHTML = `<span>${icon}</span> <span>${message}</span>`;
        container.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    }

    // THEME SETUP
    function applyTheme(theme) {
        if (theme === 'dark') {
            bodyEl.setAttribute('data-theme', 'dark');
            themeToggleBtn.querySelector('.sun-icon').style.display = 'none';
            themeToggleBtn.querySelector('.moon-icon').style.display = 'block';
        } else {
            bodyEl.removeAttribute('data-theme');
            themeToggleBtn.querySelector('.sun-icon').style.display = 'block';
            themeToggleBtn.querySelector('.moon-icon').style.display = 'none';
        }
        appState.theme = theme;
        saveState();
        setTimeout(renderDashboardChart, 50); // Redraw chart for theme colors
    }

    applyTheme(appState.theme);

    themeToggleBtn.addEventListener('click', () => {
        const currentTheme = bodyEl.getAttribute('data-theme');
        applyTheme(currentTheme === 'dark' ? 'light' : 'dark');
    });

    // NAVIGATION ROUTING
    navItems.forEach(item => {
        item.addEventListener('click', () => {
            const targetTab = item.getAttribute('data-tab');
            navItems.forEach(n => n.classList.remove('active'));
            tabPanes.forEach(p => p.classList.remove('active'));

            item.classList.add('active');
            document.getElementById(`tab-${targetTab}`).classList.add('active');
            breadcrumb.textContent = item.textContent.trim();

            if (window.innerWidth <= 768) {
                sidebar.classList.remove('open');
            }

            if (targetTab === 'dashboard') {
                renderDashboard();
            } else if (targetTab === 'clients') {
                renderClientDirectory();
            } else if (targetTab === 'ledger') {
                renderLedger();
            } else if (targetTab === 'invoices') {
                populateClientDropdowns();
                renderInvoicesTable();
                updateLivePreview();
            }
        });
    });

    mobileToggle.addEventListener('click', () => {
        sidebar.classList.toggle('open');
    });

    // MODAL CONTROLS
    helpBtn.addEventListener('click', () => helpModal.classList.add('active'));
    closeHelpModal.addEventListener('click', () => helpModal.classList.remove('active'));
    closeHelpBtn.addEventListener('click', () => helpModal.classList.remove('active'));

    // LOAD SAMPLE DEMO DATA
    loadDemoBtn.addEventListener('click', () => {
        appState = JSON.parse(JSON.stringify(defaultState));
        // Add extra demo invoice
        appState.invoices.push({
            id: 'inv-3',
            number: 'INV-2025-003',
            type: 'invoice',
            clientId: 'cli-2',
            currency: 'EUR',
            status: 'Overdue',
            issueDate: '2024-11-15',
            dueDate: '2024-12-15',
            taxRate: 19,
            discountRate: 0,
            deposit: 0,
            notes: 'Overdue payment notice. Immediate wire transfer required.',
            items: [{ description: 'European Cloud Migration', qty: 1, rate: 6200 }]
        });
        saveState();
        initApp();
        showToast('Sample demo data successfully loaded!', 'success');
    });

    globalNewInvoiceBtn.addEventListener('click', () => {
        document.querySelector('[data-tab="invoices"]').click();
        resetInvoiceForm();
    });

    document.getElementById('gotoInvoicesBtn').addEventListener('click', () => {
        document.querySelector('[data-tab="invoices"]').click();
    });

    // ========================================== 
    // 1. DASHBOARD & HTML5 CANVAS CHART
    // ========================================== 
    function renderDashboard() {
        let totalRev = 0;
        let paidRev = 0;
        let pendingRev = 0;
        let overdueRev = 0;
        let pendingCount = 0;
        let overdueCount = 0;

        appState.invoices.forEach(inv => {
            // Calculate total for each invoice
            let sub = 0;
            inv.items.forEach(item => sub += (item.qty * item.rate));
            let tax = sub * (inv.taxRate / 100);
            let disc = sub * (inv.discountRate / 100);
            let total = sub + tax - disc;

            if (inv.type === 'invoice') {
                totalRev += total;
                if (inv.status === 'Paid') {
                    paidRev += total;
                } else if (inv.status === 'Pending') {
                    pendingRev += total;
                    pendingCount++;
                } else if (inv.status === 'Overdue') {
                    overdueRev += total;
                    overdueCount++;
                }
            }
        });

        document.getElementById('kpiTotalRev').textContent = formatCurrency(totalRev, appState.settings.currency);
        document.getElementById('kpiPaidRev').textContent = formatCurrency(paidRev, appState.settings.currency);
        document.getElementById('kpiPendingRev').textContent = formatCurrency(pendingRev, appState.settings.currency);
        document.getElementById('kpiOverdueRev').textContent = formatCurrency(overdueRev, appState.settings.currency);

        const paidRate = totalRev > 0 ? Math.round((paidRev / totalRev) * 100) : 0;
        document.getElementById('kpiPaidPercent').textContent = `${paidRate}% collection rate`;
        document.getElementById('kpiPendingCount').textContent = `${pendingCount} invoices awaiting`;
        document.getElementById('kpiOverdueCount').textContent = `${overdueCount} overdue invoices`;

        // Recent Invoices Table
        const recentBody = document.querySelector('#recentInvoicesTable tbody');
        recentBody.innerHTML = '';
        appState.invoices.slice(-5).reverse().forEach(inv => {
            let sub = 0;
            inv.items.forEach(i => sub += (i.qty * i.rate));
            let tot = sub + (sub * inv.taxRate / 100) - (sub * inv.discountRate / 100);
            const client = appState.clients.find(c => c.id === inv.clientId);

            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td><strong>${inv.number}</strong></td>
                <td>${client ? client.company : 'Unknown'}</td>
                <td>${formatCurrency(tot, inv.currency)}</td>
                <td><span class="badge ${inv.status.toLowerCase()}">${inv.status}</span></td>
            `;
            recentBody.appendChild(tr);
        });

        renderDashboardChart();
    }

    function renderDashboardChart() {
        const canvas = document.getElementById('revenueCanvas');
        if (!canvas) return;
        const ctx = canvas.getContext('2d');

        const dpr = window.devicePixelRatio || 1;
        const rect = canvas.getBoundingClientRect();
        canvas.width = rect.width * dpr;
        canvas.height = rect.height * dpr;
        ctx.scale(dpr, dpr);

        ctx.clearRect(0, 0, rect.width, rect.height);

        // Monthly Mock Aggregating
        const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
        const paidData = [4200, 5800, 3900, 7200, 8900, 6400, 9100, 10200, 8400, 11500, 9800, 13400];
        const pendingData = [1200, 800, 2100, 1500, 900, 2400, 1100, 1800, 2200, 1400, 1900, 2500];

        const maxVal = 15000;
        const chartHeight = rect.height - 40;
        const chartWidth = rect.width - 50;
        const barWidth = (chartWidth / months.length) / 2.5;

        const isDark = bodyEl.hasAttribute('data-theme');
        ctx.fillStyle = isDark ? '#9ca3af' : '#64748b';
        ctx.font = '11px sans-serif';

        // Draw Grid Lines
        for (let i = 0; i <= 4; i++) {
            const y = 20 + (chartHeight / 4) * i;
            ctx.strokeStyle = isDark ? '#374151' : '#e2e8f0';
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(50, y);
            ctx.lineTo(rect.width - 20, y);
            ctx.stroke();

            const val = Math.round(maxVal - (maxVal / 4) * i);
            ctx.fillText('$' + (val >= 1000 ? (val/1000) + 'k' : val), 10, y + 4);
        }

        // Draw Bars
        months.forEach((m, idx) => {
            const x = 60 + idx * (chartWidth / months.length);
            
            // Paid Bar
            const paidH = (paidData[idx] / maxVal) * chartHeight;
            ctx.fillStyle = '#10b981';
            ctx.fillRect(x, 20 + chartHeight - paidH, barWidth, paidH);

            // Pending Bar
            const pendH = (pendingData[idx] / maxVal) * chartHeight;
            ctx.fillStyle = '#f59e0b';
            ctx.fillRect(x + barWidth + 2, 20 + chartHeight - pendH, barWidth, pendH);

            // Month Label
            ctx.fillStyle = isDark ? '#9ca3af' : '#64748b';
            ctx.fillText(m, x, rect.height - 10);
        });
    }

    // ========================================== 
    // 2. INVOICE & QUOTATION BUILDER & LIVE A4
    // ========================================== 
    const invoiceForm = document.getElementById('invoiceForm');
    const lineItemsContainer = document.getElementById('lineItemsContainer');
    const addLineItemBtn = document.getElementById('addLineItemBtn');
    let currentEditingInvoiceId = null;

    function populateClientDropdowns() {
        const select = document.getElementById('invClientSelect');
        select.innerHTML = '';
        appState.clients.forEach(c => {
            const opt = document.createElement('option');
            opt.value = c.id;
            opt.textContent = `${c.company} (${c.contact})`;
            select.appendChild(opt);
        });
    }

    function addLineItemRow(desc = '', qty = 1, rate = 100) {
        const row = document.createElement('div');
        row.className = 'line-item-row';
        row.innerHTML = `
            <input type="text" class="form-control item-desc" placeholder="Item description or service" value="${desc}" required>
            <input type="number" class="form-control item-qty" placeholder="Qty" value="${qty}" min="0.1" step="any" required>
            <input type="number" class="form-control item-rate" placeholder="Rate" value="${rate}" min="0" step="any" required>
            <input type="text" class="form-control item-amount" readonly value="$${(qty * rate).toFixed(2)}">
            <button type="button" class="delete-item-btn" title="Remove Item">&times;</button>
        `;

        row.querySelectorAll('input').forEach(input => {
            input.addEventListener('input', () => {
                const q = parseFloat(row.querySelector('.item-qty').value) || 0;
                const r = parseFloat(row.querySelector('.item-rate').value) || 0;
                row.querySelector('.item-amount').value = '$' + (q * r).toFixed(2);
                updateLivePreview();
            });
        });

        row.querySelector('.delete-item-btn').addEventListener('click', () => {
            if (lineItemsContainer.children.length > 1) {
                row.remove();
                updateLivePreview();
            } else {
                showToast('Invoice must contain at least one line item.', 'error');
            }
        });

        lineItemsContainer.appendChild(row);
    }

    addLineItemBtn.addEventListener('click', () => addLineItemRow('New Professional Service', 1, 150));

    // DOCUMENT TYPE TOGGLE
    document.querySelectorAll('.type-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.type-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            const type = btn.getAttribute('data-type');
            document.getElementById('prevDocTitle').textContent = type.toUpperCase();
            updateLivePreview();
        });
    });

    function updateLivePreview() {
        const sender = appState.settings;
        document.getElementById('prevSenderName').textContent = sender.senderName;
        document.getElementById('prevSenderDetails').innerHTML = `${sender.senderAddress.replace(/\n/g, '<br>')}<br>Tax ID: ${sender.senderTaxId}`;

        const invNum = document.getElementById('invNumber').value || 'INV-2025-001';
        const issueDate = document.getElementById('invIssueDate').value || new Date().toISOString().split('T')[0];
        const dueDate = document.getElementById('invDueDate').value || new Date().toISOString().split('T')[0];
        const currency = document.getElementById('invCurrency').value;
        const status = document.getElementById('invStatus').value;

        document.getElementById('prevInvNum').textContent = invNum;
        document.getElementById('prevIssueDate').textContent = issueDate;
        document.getElementById('prevDueDate').textContent = dueDate;

        const statusBadge = document.getElementById('prevStatusBadge');
        statusBadge.textContent = status;
        statusBadge.className = `status-badge-preview ${status.toLowerCase()}`;

        const clientId = document.getElementById('invClientSelect').value;
        const client = appState.clients.find(c => c.id === clientId);
        if (client) {
            document.getElementById('prevClientName').textContent = client.company;
            document.getElementById('prevClientAddress').innerHTML = `${client.address.replace(/\n/g, '<br>')}<br>Tax ID: ${client.taxId || 'N/A'}`;
        }

        // Render Line Items in Preview
        const prevItemsBody = document.getElementById('prevItemsTableBody');
        prevItemsBody.innerHTML = '';
        let subtotal = 0;

        lineItemsContainer.querySelectorAll('.line-item-row').forEach(row => {
            const desc = row.querySelector('.item-desc').value || 'Service';
            const qty = parseFloat(row.querySelector('.item-qty').value) || 0;
            const rate = parseFloat(row.querySelector('.item-rate').value) || 0;
            const amt = qty * rate;
            subtotal += amt;

            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>${desc}</td>
                <td class="text-right">${qty}</td>
                <td class="text-right">${formatCurrency(rate, currency)}</td>
                <td class="text-right">${formatCurrency(amt, currency)}</td>
            `;
            prevItemsBody.appendChild(tr);
        });

        const taxRate = parseFloat(document.getElementById('invTaxRate').value) || 0;
        const discountRate = parseFloat(document.getElementById('invDiscountRate').value) || 0;
        const deposit = parseFloat(document.getElementById('invDeposit').value) || 0;

        const taxAmt = subtotal * (taxRate / 100);
        const discAmt = subtotal * (discountRate / 100);
        const grandTotal = subtotal + taxAmt - discAmt - deposit;

        document.getElementById('prevSubtotal').textContent = formatCurrency(subtotal, currency);
        document.getElementById('prevTaxRateDisplay').textContent = taxRate;
        document.getElementById('prevTaxAmount').textContent = formatCurrency(taxAmt, currency);
        document.getElementById('prevDiscRateDisplay').textContent = discountRate;
        document.getElementById('prevDiscountAmount').textContent = '-' + formatCurrency(discAmt, currency);
        document.getElementById('prevDepositAmount').textContent = '-' + formatCurrency(deposit, currency);
        document.getElementById('prevGrandTotal').textContent = formatCurrency(grandTotal, currency);

        document.getElementById('prevNotes').textContent = document.getElementById('invNotes').value;

        // Set Stamp Box
        const stampBox = document.getElementById('prevStampBox');
        if (status === 'Paid') {
            stampBox.textContent = 'PAID IN FULL';
            stampBox.style.color = 'var(--success)';
            stampBox.style.borderColor = 'var(--success)';
            stampBox.style.display = 'block';
        } else if (status === 'Overdue') {
            stampBox.textContent = 'OVERDUE';
            stampBox.style.color = 'var(--danger)';
            stampBox.style.borderColor = 'var(--danger)';
            stampBox.style.display = 'block';
        } else {
            stampBox.style.display = 'none';
        }
    }

    ['invNumber', 'invIssueDate', 'invDueDate', 'invCurrency', 'invStatus', 'invClientSelect', 'invTaxRate', 'invDiscountRate', 'invDeposit', 'invNotes'].forEach(id => {
        document.getElementById(id).addEventListener('input', updateLivePreview);
        document.getElementById(id).addEventListener('change', updateLivePreview);
    });

    invoiceForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const type = document.querySelector('.type-btn.active').getAttribute('data-type');
        const items = [];
        lineItemsContainer.querySelectorAll('.line-item-row').forEach(row => {
            items.push({
                description: row.querySelector('.item-desc').value,
                qty: parseFloat(row.querySelector('.item-qty').value),
                rate: parseFloat(row.querySelector('.item-rate').value)
            });
        });

        const invoiceData = {
            id: currentEditingInvoiceId || 'inv-' + Date.now(),
            number: document.getElementById('invNumber').value,
            type: type,
            clientId: document.getElementById('invClientSelect').value,
            currency: document.getElementById('invCurrency').value,
            status: document.getElementById('invStatus').value,
            issueDate: document.getElementById('invIssueDate').value,
            dueDate: document.getElementById('invDueDate').value,
            taxRate: parseFloat(document.getElementById('invTaxRate').value),
            discountRate: parseFloat(document.getElementById('invDiscountRate').value),
            deposit: parseFloat(document.getElementById('invDeposit').value),
            notes: document.getElementById('invNotes').value,
            items: items
        };

        if (currentEditingInvoiceId) {
            const index = appState.invoices.findIndex(i => i.id === currentEditingInvoiceId);
            if (index !== -1) appState.invoices[index] = invoiceData;
            showToast('Invoice successfully updated!', 'success');
        } else {
            appState.invoices.push(invoiceData);
            showToast('Invoice successfully created and saved!', 'success');
        }

        currentEditingInvoiceId = null;
        saveState();
        renderInvoicesTable();
        renderDashboard();
    });

    document.getElementById('saveDraftBtn').addEventListener('click', () => {
        document.getElementById('invStatus').value = 'Pending';
        invoiceForm.requestSubmit();
    });

    function resetInvoiceForm() {
        currentEditingInvoiceId = null;
        document.getElementById('invNumber').value = 'INV-2025-00' + (appState.invoices.length + 1);
        document.getElementById('invIssueDate').value = new Date().toISOString().split('T')[0];
        const due = new Date();
        due.setDate(due.getDate() + 30);
        document.getElementById('invDueDate').value = due.toISOString().split('T')[0];
        lineItemsContainer.innerHTML = '';
        addLineItemRow('Professional Engineering & Advisory', 1, 2500);
        updateLivePreview();
    }

    function renderInvoicesTable() {
        const tbody = document.querySelector('#allInvoicesTable tbody');
        tbody.innerHTML = '';

        appState.invoices.forEach(inv => {
            let sub = 0;
            inv.items.forEach(i => sub += (i.qty * i.rate));
            let tot = sub + (sub * inv.taxRate / 100) - (sub * inv.discountRate / 100) - inv.deposit;
            const client = appState.clients.find(c => c.id === inv.clientId);

            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td><strong>${inv.number}</strong></td>
                <td>${client ? client.company : 'Unknown'}</td>
                <td>${formatCurrency(tot, inv.currency)}</td>
                <td><span class="badge ${inv.status.toLowerCase()}">${inv.status}</span></td>
                <td>
                    <button class="btn btn-sm btn-secondary edit-inv" data-id="${inv.id}">Edit</button>
                    <button class="btn btn-sm btn-secondary delete-inv" data-id="${inv.id}">Delete</button>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll('.edit-inv').forEach(btn => {
            btn.addEventListener('click', () => {
                const id = btn.getAttribute('data-id');
                loadInvoiceIntoForm(id);
            });
        });

        tbody.querySelectorAll('.delete-inv').forEach(btn => {
            btn.addEventListener('click', () => {
                const id = btn.getAttribute('data-id');
                appState.invoices = appState.invoices.filter(i => i.id !== id);
                saveState();
                renderInvoicesTable();
                renderDashboard();
                showToast('Invoice deleted successfully.', 'info');
            });
        });
    }

    function loadInvoiceIntoForm(id) {
        const inv = appState.invoices.find(i => i.id === id);
        if (!inv) return;
        currentEditingInvoiceId = inv.id;
        document.getElementById('invNumber').value = inv.number;
        document.getElementById('invCurrency').value = inv.currency;
        document.getElementById('invClientSelect').value = inv.clientId;
        document.getElementById('invStatus').value = inv.status;
        document.getElementById('invIssueDate').value = inv.issueDate;
        document.getElementById('invDueDate').value = inv.dueDate;
        document.getElementById('invTaxRate').value = inv.taxRate;
        document.getElementById('invDiscountRate').value = inv.discountRate;
        document.getElementById('invDeposit').value = inv.deposit;
        document.getElementById('invNotes').value = inv.notes;

        lineItemsContainer.innerHTML = '';
        inv.items.forEach(item => addLineItemRow(item.description, item.qty, item.rate));
        updateLivePreview();
        showToast(`Loaded invoice ${inv.number} into builder.`, 'info');
    }

    // PRINT / PDF
    document.getElementById('printPdfBtn').addEventListener('click', () => {
        window.print();
    });

    // ========================================== 
    // 3. CLIENT DIRECTORY CRM CRUD
    // ========================================== 
    const clientModal = document.getElementById('clientModal');
    const clientForm = document.getElementById('clientForm');

    document.getElementById('openAddClientModal').addEventListener('click', () => {
        clientForm.reset();
        document.getElementById('clientId').value = '';
        document.getElementById('clientModalTitle').textContent = 'Add New Client';
        clientModal.classList.add('active');
    });

    document.getElementById('closeClientModal').addEventListener('click', () => clientModal.classList.remove('active'));
    document.getElementById('cancelClientBtn').addEventListener('click', () => clientModal.classList.remove('active'));

    clientForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const id = document.getElementById('clientId').value;
        const clientData = {
            id: id || 'cli-' + Date.now(),
            company: document.getElementById('clientCompany').value,
            contact: document.getElementById('clientContact').value,
            email: document.getElementById('clientEmail').value,
            phone: document.getElementById('clientPhone').value,
            taxId: document.getElementById('clientTaxId').value,
            address: document.getElementById('clientAddress').value
        };

        if (id) {
            const idx = appState.clients.findIndex(c => c.id === id);
            if (idx !== -1) appState.clients[idx] = clientData;
            showToast('Client successfully updated!', 'success');
        } else {
            appState.clients.push(clientData);
            showToast('New client added to directory!', 'success');
        }

        clientModal.classList.remove('active');
        saveState();
        renderClientDirectory();
        populateClientDropdowns();
    });

    function renderClientDirectory(filter = '') {
        const tbody = document.querySelector('#clientDirectoryTable tbody');
        tbody.innerHTML = '';

        const filtered = appState.clients.filter(c => 
            c.company.toLowerCase().includes(filter.toLowerCase()) ||
            c.contact.toLowerCase().includes(filter.toLowerCase()) ||
            c.email.toLowerCase().includes(filter.toLowerCase()) ||
            (c.taxId && c.taxId.toLowerCase().includes(filter.toLowerCase()))
        );

        filtered.forEach(c => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td><strong>${c.company}</strong></td>
                <td>${c.contact}</td>
                <td>${c.email}<br><small style="color:var(--text-muted)">${c.phone || ''}</small></td>
                <td><code>${c.taxId || 'N/A'}</code></td>
                <td><small>${c.address.replace(/\n/g, '<br>')}</small></td>
                <td>
                    <button class="btn btn-sm btn-secondary edit-client" data-id="${c.id}">Edit</button>
                    <button class="btn btn-sm btn-secondary delete-client" data-id="${c.id}">Delete</button>
                </td>
            `;
            tbody.appendChild(tr);
        });

        tbody.querySelectorAll('.edit-client').forEach(btn => {
            btn.addEventListener('click', () => {
                const id = btn.getAttribute('data-id');
                const client = appState.clients.find(c => c.id === id);
                if (!client) return;
                document.getElementById('clientId').value = client.id;
                document.getElementById('clientCompany').value = client.company;
                document.getElementById('clientContact').value = client.contact;
                document.getElementById('clientEmail').value = client.email;
                document.getElementById('clientPhone').value = client.phone;
                document.getElementById('clientTaxId').value = client.taxId;
                document.getElementById('clientAddress').value = client.address;
                document.getElementById('clientModalTitle').textContent = 'Edit Client Details';
                clientModal.classList.add('active');
            });
        });

        tbody.querySelectorAll('.delete-client').forEach(btn => {
            btn.addEventListener('click', () => {
                const id = btn.getAttribute('data-id');
                appState.clients = appState.clients.filter(c => c.id !== id);
                saveState();
                renderClientDirectory();
                populateClientDropdowns();
                showToast('Client deleted successfully.', 'info');
            });
        });
    }

    document.getElementById('clientSearchInput').addEventListener('input', (e) => {
        renderClientDirectory(e.target.value);
    });

    // ========================================== 
    // 4. ACCOUNTING LEDGER & CSV EXPORT
    // ========================================== 
    function renderLedger() {
        const tbody = document.querySelector('#accountingLedgerTable tbody');
        tbody.innerHTML = '';

        let totalVol = 0;
        let totalCollected = 0;
        let totalTax = 0;

        appState.invoices.forEach(inv => {
            let sub = 0;
            inv.items.forEach(i => sub += (i.qty * i.rate));
            let tax = sub * (inv.taxRate / 100);
            let disc = sub * (inv.discountRate / 100);
            let tot = sub + tax - disc - inv.deposit;

            totalVol += tot;
            if (inv.status === 'Paid') totalCollected += tot;
            totalTax += tax;

            const client = appState.clients.find(c => c.id === inv.clientId);

            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>${inv.issueDate}</td>
                <td><strong>${inv.number}</strong></td>
                <td>${client ? client.company : 'Unknown'}</td>
                <td>${inv.type.toUpperCase()}</td>
                <td>${inv.currency}</td>
                <td>${formatCurrency(sub, inv.currency)}</td>
                <td>${formatCurrency(tax, inv.currency)}</td>
                <td><strong>${formatCurrency(tot, inv.currency)}</strong></td>
                <td><span class="badge ${inv.status.toLowerCase()}">${inv.status}</span></td>
            `;
            tbody.appendChild(tr);
        });

        document.getElementById('ledgerTotalVolume').textContent = formatCurrency(totalVol, appState.settings.currency);
        document.getElementById('ledgerTotalCollected').textContent = formatCurrency(totalCollected, appState.settings.currency);
        document.getElementById('ledgerTotalTax').textContent = formatCurrency(totalTax, appState.settings.currency);
    }

    document.getElementById('exportLedgerCsvBtn').addEventListener('click', () => {
        let csv = 'Issue Date,Document Number,Client,Type,Currency,Subtotal,Tax,Total,Status\n';
        appState.invoices.forEach(inv => {
            let sub = 0;
            inv.items.forEach(i => sub += (i.qty * i.rate));
            let tax = sub * (inv.taxRate / 100);
            let disc = sub * (inv.discountRate / 100);
            let tot = sub + tax - disc - inv.deposit;
            const client = appState.clients.find(c => c.id === inv.clientId);

            csv += `"${inv.issueDate}","${inv.number}","${client ? client.company : 'Unknown'}","${inv.type}","${inv.currency}",${sub.toFixed(2)},${tax.toFixed(2)},${tot.toFixed(2)},"${inv.status}"\n`;
        });

        const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.setAttribute('href', url);
        a.setAttribute('download', `accounting_ledger_${new Date().toISOString().split('T')[0]}.csv`);
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        showToast('Accounting ledger exported to CSV successfully!', 'success');
    });

    // ========================================== 
    // 5. BUSINESS SETTINGS FORM
    // ========================================== 
    const settingsForm = document.getElementById('settingsForm');
    document.getElementById('setSenderName').value = appState.settings.senderName;
    document.getElementById('setSenderTaxId').value = appState.settings.senderTaxId;
    document.getElementById('setSenderAddress').value = appState.settings.senderAddress;
    document.getElementById('setSenderCurrency').value = appState.settings.currency;
    document.getElementById('setBrandColor').value = appState.settings.brandColor;

    settingsForm.addEventListener('submit', (e) => {
        e.preventDefault();
        appState.settings.senderName = document.getElementById('setSenderName').value;
        appState.settings.senderTaxId = document.getElementById('setSenderTaxId').value;
        appState.settings.senderAddress = document.getElementById('setSenderAddress').value;
        appState.settings.currency = document.getElementById('setSenderCurrency').value;
        appState.settings.brandColor = document.getElementById('setBrandColor').value;

        document.documentElement.style.setProperty('--accent', appState.settings.brandColor);
        saveState();
        showToast('Business profile settings saved successfully!', 'success');
        updateLivePreview();
    });

    // UTILITY CURRENCY FORMATTER
    function formatCurrency(amount, currency = 'USD') {
        const symbols = { USD: '$', EUR: '€', GBP: '£', SGD: 'S$' };
        const sym = symbols[currency] || '$';
        return `${sym}${Number(amount).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
    }

    // KEYBOARD SHORTCUTS LISTENER
    document.addEventListener('keydown', (e) => {
        if ((e.ctrlKey || e.metaKey) && e.key === 's') {
            e.preventDefault();
            if (document.getElementById('tab-invoices').classList.contains('active')) {
                invoiceForm.requestSubmit();
            } else {
                showToast('Settings saved automatically.', 'info');
            }
        } else if ((e.ctrlKey || e.metaKey) && e.key === 'p') {
            e.preventDefault();
            document.querySelector('[data-tab="invoices"]').click();
            window.print();
        } else if ((e.ctrlKey || e.metaKey) && e.key === 'i') {
            e.preventDefault();
            globalNewInvoiceBtn.click();
        }
    });

    // INITIALIZE APP
    function initApp() {
        populateClientDropdowns();
        renderDashboard();
        renderClientDirectory();
        renderLedger();
        renderInvoicesTable();
        resetInvoiceForm();
    }

    initApp();
});