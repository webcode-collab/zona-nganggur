document.addEventListener('DOMContentLoaded', () => {
    // Initial State Store & Default Bilingual Dataset
    let state = {
        cues: [
            {
                id: 1,
                start: "00:00:01,000",
                end: "00:00:04,500",
                source: "Welcome to AI Factory Pro v2.0 subtitle localization suite.",
                target: "Welcome to AI Factory Pro v2.0 subtitle localization suite."
            },
            {
                id: 2,
                start: "00:00:05,000",
                end: "00:00:08,200",
                source: "This professional workstation streamlines global video translation.",
                target: "This professional workstation streamlines global video translation."
            },
            {
                id: 3,
                start: "00:00:08,500",
                end: "00:00:12,100",
                source: "Verify your reading speed, character counts, and timestamps in real-time.",
                target: "Verify your reading speed, character counts, and timestamps in real-time."
            }
        ],
        selectedCueId: null,
        theme: 'dark',
        autosave: true
    };

    // Load from LocalStorage if available
    const savedState = localStorage.getItem('srt_studio_state');
    if (savedState) {
        try {
            state = JSON.parse(savedState);
        } catch (e) {
            console.error('Failed to parse saved state:', e);
        }
    }

    // DOM Elements
    const cueTableBody = document.getElementById('cueTableBody');
    const searchInput = document.getElementById('searchInput');
    const autosaveStatus = document.getElementById('autosaveStatus');
    const toastContainer = document.getElementById('toastContainer');
    const inspectorBody = document.getElementById('inspectorBody');
    const exportDropdownBtn = document.getElementById('exportDropdownBtn');
    const exportMenu = document.getElementById('exportMenu');
    
    // Initialize UI
    applyTheme(state.theme);
    renderCueTable();
    updateStats();
    drawWaveform();

    // Tab Switching Logic
    const tabBtns = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');
    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            tabBtns.forEach(b => b.classList.remove('active'));
            tabContents.forEach(c => c.classList.remove('active'));
            btn.classList.add('active');
            const targetTab = document.getElementById(`tab${capitalize(btn.dataset.tab)}` );
            if (targetTab) targetTab.classList.add('active');
            if (btn.dataset.tab === 'timeline') {
                drawWaveform();
            }
        });
    });

    // Export Dropdown
    exportDropdownBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        exportMenu.classList.toggle('show');
    });
    document.addEventListener('click', () => exportMenu.classList.remove('show'));

    // Sample Demo Loader Button
    document.getElementById('loadSampleBtn').addEventListener('click', () => {
        state.cues = [
            {
                id: 1,
                start: "00:00:01,000",
                end: "00:00:03,800",
                source: "Good morning ladies and gentlemen, welcome to the tech summit.",
                target: "Good morning ladies and gentlemen, welcome to the tech summit."
            },
            {
                id: 2,
                start: "00:00:04,100",
                end: "00:00:07,500",
                source: "Today we are launching the next generation of automated translation tools.",
                target: "Today we are launching the next generation of automated translation tools."
            },
            {
                id: 3,
                start: "00:00:08,000",
                end: "00:00:11,200",
                source: "Our precision algorithm guarantees zero timeline overlap and perfect sync.",
                target: "Our precision algorithm guarantees zero timeline overlap and perfect sync."
            },
            {
                id: 4,
                start: "00:00:11,500",
                end: "00:00:15,000",
                source: "Let us explore the live workstation features and export options.",
                target: "Let us explore the live workstation features and export options."
            }
        ];
        saveAndRefresh();
        showToast('Sample bilingual demo dataset loaded successfully!', 'success');
    });

    // Theme Toggle
    document.getElementById('themeToggleBtn').addEventListener('click', () => {
        state.theme = state.theme === 'dark' ? 'light' : 'dark';
        applyTheme(state.theme);
        saveStateToLocalStorage();
    });

    function applyTheme(theme) {
        if (theme === 'light') {
            document.body.classList.remove('dark-theme');
            document.body.classList.add('light-theme');
            document.getElementById('themeToggleBtn').innerHTML = '<i class="fa-solid fa-sun"></i>';
        } else {
            document.body.classList.remove('light-theme');
            document.body.classList.add('dark-theme');
            document.getElementById('themeToggleBtn').innerHTML = '<i class="fa-solid fa-moon"></i>';
        }
    }

    // Render Cue Table
    function renderCueTable(filter = '') {
        cueTableBody.innerHTML = '';
        const filteredCues = state.cues.filter(c => 
            c.source.toLowerCase().includes(filter.toLowerCase()) ||
            c.target.toLowerCase().includes(filter.toLowerCase()) ||
            c.id.toString().includes(filter)
        );

        if (filteredCues.length === 0) {
            cueTableBody.innerHTML = `<tr><td colspan="5" style="text-align:center; color: var(--text-muted); padding: 30px;">No matching subtitle cues found.</td></tr>`;
            return;
        }

        filteredCues.forEach(cue => {
            const tr = document.createElement('tr');
            if (cue.id === state.selectedCueId) tr.classList.add('selected');
            tr.dataset.id = cue.id;

            // Validation calculations
            const charCount = cue.target.length;
            const durationMs = timecodeToMs(cue.end) - timecodeToMs(cue.start);
            const durationSec = durationMs > 0 ? durationMs / 1000 : 1;
            const cps = (charCount / durationSec).toFixed(1);

            let charBadgeClass = charCount <= 42 ? 'success' : 'danger';
            let cpsBadgeClass = cps <= 21 ? 'success' : 'warning';

            tr.innerHTML = `
                <td class="cue-id">${cue.id}</td>
                <td>
                    <div class="timecode-input-group">
                        <input type="text" class="timecode-input start-time" value="${cue.start}" data-id="${cue.id}">
                        <input type="text" class="timecode-input end-time" value="${cue.end}" data-id="${cue.id}">
                    </div>
                </td>
                <td><div class="source-text">${escapeHtml(cue.source)}</div></td>
                <td>
                    <textarea class="target-textarea" data-id="${cue.id}">${escapeHtml(cue.target)}</textarea>
                    <div class="cue-meta-badges">
                        <span class="badge ${charBadgeClass}">${charCount}/42 chars</span>
                        <span class="badge ${cpsBadgeClass}">${cps} CPS</span>
                    </div>
                </td>
                <td>
                    <button class="btn btn-sm btn-danger-soft delete-cue-btn" data-id="${cue.id}" title="Delete Cue">
                        <i class="fa-solid fa-trash"></i>
                    </button>
                </td>
            `;

            // Event Listeners for Row
            tr.addEventListener('click', (e) => {
                if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.tagName === 'BUTTON' || e.target.closest('button')) return;
                selectCue(cue.id);
            });

            cueTableBody.appendChild(tr);
        });

        // Attach input listeners
        document.querySelectorAll('.target-textarea').forEach(ta => {
            ta.addEventListener('input', (e) => {
                const id = parseInt(e.target.dataset.id);
                const cue = state.cues.find(c => c.id === id);
                if (cue) {
                    cue.target = e.target.value;
                    saveStateToLocalStorage();
                    // Live update badges
                    const parentTd = e.target.closest('td');
                    const badges = parentTd.querySelectorAll('.badge');
                    const charCount = cue.target.length;
                    const durationMs = timecodeToMs(cue.end) - timecodeToMs(cue.start);
                    const durationSec = durationMs > 0 ? durationMs / 1000 : 1;
                    const cps = (charCount / durationSec).toFixed(1);

                    badges[0].textContent = `${charCount}/42 chars`;
                    badges[0].className = `badge ${charCount <= 42 ? 'success' : 'danger'}`;
                    badges[1].textContent = `${cps} CPS`;
                    badges[1].className = `badge ${cps <= 21 ? 'success' : 'warning'}`;
                    updateStats();
                }
            });
        });

        document.querySelectorAll('.timecode-input').forEach(input => {
            input.addEventListener('change', (e) => {
                const id = parseInt(e.target.dataset.id);
                const cue = state.cues.find(c => c.id === id);
                if (cue) {
                    if (e.target.classList.contains('start-time')) {
                        cue.start = e.target.value;
                    } else {
                        cue.end = e.target.value;
                    }
                    saveAndRefresh();
                }
            });
        });

        document.querySelectorAll('.delete-cue-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const id = parseInt(e.currentTarget.dataset.id);
                state.cues = state.cues.filter(c => c.id !== id);
                renumberSequence();
                saveAndRefresh();
                showToast(`Cue #${id} deleted.`, 'success');
            });
        });
    }

    // Search filtering
    searchInput.addEventListener('input', (e) => {
        renderCueTable(e.target.value);
    });

    // Add New Cue
    document.getElementById('addNewCueBtn').addEventListener('click', () => {
        const lastCue = state.cues[state.cues.length - 1];
        const newStart = lastCue ? lastCue.end : "00:00:00,000";
        const newEnd = lastCue ? addMsToTimecode(lastCue.end, 3000) : "00:00:03,000";
        
        const newCue = {
            id: state.cues.length > 0 ? Math.max(...state.cues.map(c => c.id)) + 1 : 1,
            start: newStart,
            end: newEnd,
            source: "New source subtitle text placeholder.",
            target: "New target translation subtitle text."
        };
        state.cues.push(newCue);
        saveAndRefresh();
        showToast('New subtitle cue added.', 'success');
    });

    // Clear All Cues
    document.getElementById('clearAllBtn').addEventListener('click', () => {
        if (confirm('Are you sure you want to clear all subtitle cues?')) {
            state.cues = [];
            saveAndRefresh();
            showToast('All cues cleared.', 'error');
        }
    });

    // Select Cue & Inspector
    function selectCue(id) {
        state.selectedCueId = id;
        document.querySelectorAll('.cue-table tr').forEach(tr => {
            if (parseInt(tr.dataset.id) === id) {
                tr.classList.add('selected');
            } else {
                tr.classList.remove('selected');
            }
        });

        const cue = state.cues.find(c => c.id === id);
        if (cue) {
            inspectorBody.innerHTML = `
                <div class="inspector-group">
                    <label>Cue ID</label>
                    <input type="text" value="${cue.id}" disabled>
                </div>
                <div class="inspector-group">
                    <label>Start Timecode</label>
                    <input type="text" id="inspStart" value="${cue.start}">
                </div>
                <div class="inspector-group">
                    <label>End Timecode</label>
                    <input type="text" id="inspEnd" value="${cue.end}">
                </div>
                <div class="inspector-group">
                    <label>Source Subtitle</label>
                    <textarea rows="3" disabled>${cue.source}</textarea>
                </div>
                <div class="inspector-group">
                    <label>Target Translation</label>
                    <textarea rows="3" id="inspTarget">${cue.target}</textarea>
                </div>
            `;

            document.getElementById('inspTarget').addEventListener('input', (e) => {
                cue.target = e.target.value;
                saveStateToLocalStorage();
                renderCueTable(searchInput.value);
            });
            document.getElementById('inspStart').addEventListener('change', (e) => {
                cue.start = e.target.value;
                saveAndRefresh();
            });
            document.getElementById('inspEnd').addEventListener('change', (e) => {
                cue.end = e.target.value;
                saveAndRefresh();
            });
        }
    }

    // Modals Handling
    setupModal('timeShiftModalBtn', 'timeShiftModal');
    setupModal('findReplaceModalBtn', 'findReplaceModal');
    setupModal('shortcutsBtn', 'shortcutsModal');

    function setupModal(btnId, modalId) {
        const btn = document.getElementById(btnId);
        const modal = document.getElementById(modalId);
        if (!btn || !modal) return;

        btn.addEventListener('click', () => modal.classList.add('show'));
        modal.querySelectorAll('.close-modal, .closeModalBtn').forEach(el => {
            el.addEventListener('click', () => modal.classList.remove('show'));
        });
        modal.addEventListener('click', (e) => {
            if (e.target === modal) modal.classList.remove('show');
        });
    }

    // Precision Time-Shifter Feature
    document.getElementById('applyTimeShiftBtn').addEventListener('click', () => {
        const msOffset = parseInt(document.getElementById('shiftMsInput').value) || 0;
        state.cues.forEach(cue => {
            cue.start = addMsToTimecode(cue.start, msOffset);
            cue.end = addMsToTimecode(cue.end, msOffset);
        });
        document.getElementById('timeShiftModal').classList.remove('show');
        saveAndRefresh();
        showToast(`Successfully shifted all timestamps by ${msOffset} ms.`, 'success');
    });

    // Find & Replace Feature
    document.getElementById('applyFindReplaceBtn').addEventListener('click', () => {
        const findText = document.getElementById('findInput').value;
        const replaceText = document.getElementById('replaceInput').value;
        const useRegex = document.getElementById('regexToggle').checked;

        if (!findText) return;

        let count = 0;
        state.cues.forEach(cue => {
            if (useRegex) {
                try {
                    const regex = new RegExp(findText, 'g');
                    if (regex.test(cue.target)) {
                        cue.target = cue.target.replace(regex, replaceText);
                        count++;
                    }
                } catch (err) {
                    console.error('Invalid regex:', err);
                }
            } else {
                if (cue.target.includes(findText)) {
                    cue.target = cue.target.split(findText).join(replaceText);
                    count++;
                }
            }
        });

        document.getElementById('findReplaceModal').classList.remove('show');
        saveAndRefresh();
        showToast(`Replaced occurrences in ${count} cues.`, 'success');
    });

    // One-Click Auto-Fix Overlaps & Renumber
    document.getElementById('autoFixOverlapBtn').addEventListener('click', () => {
        for (let i = 0; i < state.cues.length - 1; i++) {
            const currentEndMs = timecodeToMs(state.cues[i].end);
            const nextStartMs = timecodeToMs(state.cues[i+1].start);
            if (currentEndMs >= nextStartMs) {
                // Fix by pushing next start 100ms after current end
                state.cues[i+1].start = msToTimecode(currentEndMs + 100);
                const currentDuration = timecodeToMs(state.cues[i+1].end) - timecodeToMs(state.cues[i+1].start);
                if (currentDuration < 1000) {
                    state.cues[i+1].end = msToTimecode(timecodeToMs(state.cues[i+1].start) + 3000);
                }
            }
        }
        saveAndRefresh();
        showToast('Auto-fixed timeline overlaps successfully!', 'success');
    });

    document.getElementById('renumberCuesBtn').addEventListener('click', () => {
        renumberSequence();
        saveAndRefresh();
        showToast('Cue sequence renumbered successfully.', 'success');
    });

    function renumberSequence() {
        state.cues.forEach((cue, index) => {
            cue.id = index + 1;
        });
    }

    // File Export Functions
    document.getElementById('exportSrtBtn').addEventListener('click', () => {
        const srtContent = state.cues.map(c => {
            return `${c.id}\n${c.start} --> ${c.end}\n${c.target}\n`;
        }).join('\n');
        downloadFile(srtContent, 'localization_output.srt', 'text/plain');
        showToast('Successfully exported as .SRT', 'success');
    });

    document.getElementById('exportVttBtn').addEventListener('click', () => {
        const vttContent = "WEBVTT - Exported by SRT Studio Pro\n\n" + state.cues.map(c => {
            // VTT uses periods for milliseconds: 00:00:01.000
            const vttStart = c.start.replace(',', '.');
            const vttEnd = c.end.replace(',', '.');
            return `${c.id}\n${vttStart} --> ${vttEnd}\n${c.target}\n`;
        }).join('\n');
        downloadFile(vttContent, 'localization_output.vtt', 'text/vtt');
        showToast('Successfully exported as WebVTT (.VTT)', 'success');
    });

    document.getElementById('exportJsonBtn').addEventListener('click', () => {
        const jsonContent = JSON.stringify(state, null, 2);
        downloadFile(jsonContent, 'subtitle_project.json', 'application/json');
        showToast('Project JSON exported.', 'success');
    });

    function downloadFile(content, filename, contentType) {
        const blob = new Blob([content], { type: contentType });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }

    // File Import Parser (.srt / .vtt)
    document.getElementById('importFile').addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = (event) => {
            const text = event.target.result;
            parseSubtitleFile(text);
        };
        reader.readAsText(file);
    });

    function parseSubtitleFile(text) {
        const lines = text.replace(/\r/g, '').split('\n');
        const newCues = [];
        let currentCue = null;
        let stateStep = 'id';

        for (let i = 0; i < lines.length; i++) {
            let line = lines[i].trim();
            if (line.startsWith('WEBVTT') || line === '') continue;

            if (line.includes('-->')) {
                const parts = line.split('-->');
                if (currentCue) {
                    currentCue.start = parts[0].trim().replace('.', ',');
                    currentCue.end = parts[1].trim().split(' ')[0].replace('.', ',');
                    stateStep = 'text';
                }
            } else if (stateStep === 'id' && !isNaN(line)) {
                currentCue = { id: parseInt(line), start: '', end: '', source: '', target: '' };
                stateStep = 'time';
            } else if (currentCue && stateStep === 'text') {
                if (line === '') {
                    newCues.push(currentCue);
                    currentCue = null;
                    stateStep = 'id';
                } else {
                    currentCue.source += (currentCue.source ? ' ' : '') + line;
                    currentCue.target += (currentCue.target ? ' ' : '') + line;
                }
            }
        }
        if (currentCue) newCues.push(currentCue);

        if (newCues.length > 0) {
            state.cues = newCues;
            saveAndRefresh();
            showToast(`Successfully imported ${newCues.length} subtitle cues.`, 'success');
        } else {
            showToast('Failed to parse subtitle file. Check format.', 'error');
        }
    }

    // Canvas Waveform Drawing
    function drawWaveform() {
        const canvas = document.getElementById('waveformCanvas');
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        // Draw background grid
        ctx.fillStyle = state.theme === 'light' ? '#f0f3f6' : '#21262d';
        ctx.fillRect(0, 0, canvas.width, canvas.height);

        // Draw simulated audio waveform bars
        ctx.fillStyle = state.theme === 'light' ? '#0969da' : '#1f6feb';
        const barWidth = 4;
        const gap = 2;
        const totalBars = Math.floor(canvas.width / (barWidth + gap));
        
        for (let i = 0; i < totalBars; i++) {
            const height = Math.sin(i * 0.1) * 40 + Math.random() * 30 + 20;
            ctx.fillRect(i * (barWidth + gap), canvas.height / 2 - height / 2, barWidth, height);
        }

        // Draw cue timing blocks overlay
        ctx.fillStyle = 'rgba(35, 134, 54, 0.4)';
        state.cues.forEach((cue, index) => {
            const startMs = timecodeToMs(cue.start);
            const endMs = timecodeToMs(cue.end);
            const totalDurationMs = 60000; // Assume 1 min scale for demo
            const startX = (startMs / totalDurationMs) * canvas.width;
            const width = Math.max(10, ((endMs - startMs) / totalDurationMs) * canvas.width);
            
            ctx.fillRect(startX, 10, width, 25);
            ctx.fillStyle = state.theme === 'light' ? '#24292f' : '#f0f6fc';
            ctx.font = '10px Inter';
            ctx.fillText(`#${cue.id}`, startX + 4, 27);
            ctx.fillStyle = 'rgba(35, 134, 54, 0.4)';
        });
    }

    // Helper Utilities
    function timecodeToMs(tc) {
        if (!tc) return 0;
        const parts = tc.replace(',', '.').split(':');
        if (parts.length < 3) return 0;
        const hours = parseFloat(parts[0]);
        const minutes = parseFloat(parts[1]);
        const secParts = parts[2].split('.');
        const seconds = parseFloat(secParts[0]);
        const millis = parseFloat(secParts[1] || 0);
        return (hours * 3600000) + (minutes * 60000) + (seconds * 1000) + millis;
    }

    function msToTimecode(ms) {
        const hours = Math.floor(ms / 3600000);
        ms %= 3600000;
        const minutes = Math.floor(ms / 60000);
        ms %= 60000;
        const seconds = Math.floor(ms / 1000);
        const millis = Math.floor(ms % 1000);
        return `${pad(hours, 2)}:${pad(minutes, 2)}:${pad(seconds, 2)},${pad(millis, 3)}`;
    }

    function addMsToTimecode(tc, offsetMs) {
        const ms = timecodeToMs(tc) + offsetMs;
        return msToTimecode(Math.max(0, ms));
    }

    function pad(num, size) {
        let s = num + "";
        while (s.length < size) s = "0" + s;
        return s;
    }

    function capitalize(str) {
        return str.charAt(0).toUpperCase() + str.slice(1);
    }

    function escapeHtml(str) {
        return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;");
    }

    function updateStats() {
        document.getElementById('statTotalCues').textContent = state.cues.length;
        
        let totalMs = 0;
        let totalCps = 0;
        let violations = 0;

        state.cues.forEach(cue => {
            const dur = timecodeToMs(cue.end) - timecodeToMs(cue.start);
            if (dur > totalMs) totalMs = dur;
            const cps = cue.target.length / (dur > 0 ? dur / 1000 : 1);
            totalCps += cps;
            if (cue.target.length > 42 || cps > 21) violations++;
        });

        document.getElementById('statDuration').textContent = msToTimecode(totalMs).split(',')[0];
        document.getElementById('statAvgCps').textContent = (state.cues.length > 0 ? (totalCps / state.cues.length).toFixed(1) : '0.0') + ' CPS';
        document.getElementById('statViolations').textContent = violations;
    }

    function saveStateToLocalStorage() {
        if (state.autosave) {
            localStorage.setItem('srt_studio_state', JSON.stringify(state));
            autosaveStatus.style.opacity = '1';
            setTimeout(() => { autosaveStatus.style.opacity = '0.7'; }, 1000);
        }
    }

    function saveAndRefresh() {
        saveStateToLocalStorage();
        renderCueTable(searchInput.value);
        updateStats();
        drawWaveform();
    }

    function showToast(message, type = 'success') {
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.innerHTML = `<i class="fa-solid ${type === 'success' ? 'fa-circle-check' : 'fa-triangle-exclamation'}"></i> ${message}`;
        toastContainer.appendChild(toast);
        setTimeout(() => {
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    }

    // Keyboard Shortcuts Listener
    document.addEventListener('keydown', (e) => {
        if ((e.ctrlKey || e.metaKey) && e.key === 's') {
            e.preventDefault();
            saveAndRefresh();
            showToast('Project progress saved to LocalStorage.', 'success');
        }
        if ((e.ctrlKey || e.metaKey) && e.key === 'e') {
            e.preventDefault();
            exportMenu.classList.toggle('show');
        }
        if ((e.ctrlKey || e.metaKey) && e.key === 'f') {
            e.preventDefault();
            searchInput.focus();
        }
    });
});