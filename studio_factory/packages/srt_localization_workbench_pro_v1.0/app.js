document.addEventListener('DOMContentLoaded', () => {
    // Application State Store
    let state = {
        projectTitle: "Interstellar_Teaser_Loc_EN_ID.srt",
        cues: [],
        activeTab: "workspace",
        selectedCueId: null,
        isPlaying: false,
        currentTimeMs: 0,
        durationMs: 30000,
        theme: "dark"
    };

    // Initial Sample Bilingual SRT Data
    const sampleCues = [
        {
            id: 1,
            start: "00:00:01,000",
            end: "00:00:04,500",
            source: "Humanity was born on Earth. It was never meant to die here.",
            target: "Umat manusia lahir di Bumi. Mereka tidak pernah ditakdirkan mati di sini."
        },
        {
            id: 2,
            start: "00:00:05,000",
            end: "00:00:08,200",
            source: "We have to reach beyond our own solar system.",
            target: "Kita harus menggapai melampaui tata surya kita sendiri."
        },
        {
            id: 3,
            start: "00:00:09,000",
            end: "00:00:13,500",
            source: "The endurance test of the universe awaits those brave enough to explore.",
            target: "Ujian ketahanan alam semesta menanti mereka yang cukup berani untuk menjelajah."
        },
        {
            id: 4,
            start: "00:00:14,000",
            end: "00:00:18,800",
            source: "Mankind's next great leap is not across the stars, but through them.",
            target: "Lompatan besar umat manusia berikutnya bukanlah melintasi bintang, melainkan menembusnya."
        },
        {
            id: 5,
            start: "00:00:19,500",
            end: "00:00:24,000",
            source: "Prepare for launch sequence in T-minus ten seconds.",
            target: "Siapkan urutan peluncuran dalam T-minus sepuluh detik."
        }
    ];

    // Load state from LocalStorage if available
    const savedState = localStorage.getItem('substudio_pro_state');
    if (savedState) {
        try {
            const parsed = JSON.parse(savedState);
            state.cues = parsed.cues || sampleCues;
            state.projectTitle = parsed.projectTitle || state.projectTitle;
            state.theme = parsed.theme || "dark";
        } catch (e) {
            state.cues = sampleCues;
        }
    } else {
        state.cues = sampleCues;
    }

    // DOM Elements
    const cueTableBody = document.getElementById('cue-table-body');
    const projectTitleInput = document.getElementById('project-title-input');
    const globalSearch = document.getElementById('global-search');
    const inspectorDrawer = document.getElementById('inspector-drawer');
    const closeInspectorBtn = document.getElementById('close-inspector');
    const saveInspectorBtn = document.getElementById('save-inspector-btn');
    const themeToggleBtn = document.getElementById('theme-toggle-btn');
    const loadSampleBtn = document.getElementById('load-sample-btn');
    const helpBtn = document.getElementById('help-btn');
    const helpModal = document.getElementById('help-modal');
    const closeHelpModal = document.getElementById('close-help-modal');
    const exportDropdownBtn = document.getElementById('export-dropdown-btn');
    const exportMenu = document.getElementById('export-menu');
    const toastContainer = document.getElementById('toast-container');

    // Theme Initialization
    if (state.theme === "light") {
        document.body.classList.remove('dark-theme');
        document.body.classList.add('light-theme');
    } else {
        document.body.classList.remove('light-theme');
        document.body.classList.add('dark-theme');
    }

    projectTitleInput.value = state.projectTitle;

    // Save State Function with LocalStorage sync
    function saveState() {
        localStorage.setItem('substudio_pro_state', JSON.stringify({
            cues: state.cues,
            projectTitle: state.projectTitle,
            theme: state.theme
        }));
        showToast("Project saved to LocalStorage successfully", "success");
        renderAnalytics();
    }

    // Toast Notification System
    function showToast(message, type = "success") {
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.innerHTML = `
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                ${type === 'success' ? '<polyline points="20 6 9 17 4 12"></polyline>' : '<circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line>'}
            </svg>
            <span>${message}</span>
        `;
        toastContainer.appendChild(toast);
        setTimeout(() => {
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    }

    // Timecode Utilities
    function timecodeToMs(tc) {
        if (!tc) return 0;
        const parts = tc.replace(',', '.').split(':');
        if (parts.length < 3) return 0;
        const hours = parseFloat(parts[0]);
        const minutes = parseFloat(parts[1]);
        const secParts = parts[2].split('.');
        const seconds = parseFloat(secParts[0]);
        const millis = parseFloat(secParts[1] || 0);
        return (hours * 3600 + minutes * 60 + seconds) * 1000 + millis;
    }

    function msToTimecode(ms) {
        const totalSec = Math.floor(ms / 1000);
        const hours = Math.floor(totalSec / 3600);
        const minutes = Math.floor((totalSec % 3600) / 60);
        const seconds = totalSec % 60;
        const millis = Math.floor(ms % 1000);

        const pad = (n, z = 2) => String(n).padStart(z, '0');
        return `${pad(hours)}:${pad(minutes)}:${pad(seconds)},${pad(millis, 3)}`;
    }

    // Calculate CPS (Characters Per Second) and Line Validator
    function calculateCPS(targetText, startTc, endTc) {
        const startMs = timecodeToMs(startTc);
        const endMs = timecodeToMs(endTc);
        const durationSec = Math.max((endMs - startMs) / 1000, 0.1);
        const charCount = targetText.length;
        const cps = charCount / durationSec;
        const maxLineLen = Math.max(...targetText.split('\n').map(l => l.length));

        let status = 'optimal';
        let badgeClass = 'badge-green';
        let badgeText = `${cps.toFixed(1)} CPS (Optimal)`;

        if (maxLineLen > 42 || cps > 22) {
            status = 'danger';
            badgeClass = 'badge-red';
            badgeText = `${cps.toFixed(1)} CPS (Exceeds Limit!)`;
        } else if (cps > 18 || maxLineLen > 38) {
            status = 'amber';
            badgeClass = 'badge-amber';
            badgeText = `${cps.toFixed(1)} CPS (Warning)`;
        }

        return { cps, maxLineLen, badgeClass, badgeText, charCount };
    }

    // Render Cue Table
    function renderCueTable(filter = "") {
        cueTableBody.innerHTML = '';
        const filterLower = filter.toLowerCase();

        state.cues.forEach((cue, index) => {
            if (filter && !cue.source.toLowerCase().includes(filterLower) && !cue.target.toLowerCase().includes(filterLower)) {
                return;
            }

            const metrics = calculateCPS(cue.target, cue.start, cue.end);

            const tr = document.createElement('tr');
            tr.dataset.id = cue.id;
            tr.innerHTML = `
                <td class="col-no">${index + 1}</td>
                <td class="col-time">
                    <input type="text" class="timecode-input start-tc" value="${cue.start}">
                    <input type="text" class="timecode-input end-tc" value="${cue.end}">
                </td>
                <td class="col-source">
                    <textarea class="cue-textarea source-area" rows="2" readonly>${cue.source}</textarea>
                </td>
                <td class="col-target">
                    <textarea class="cue-textarea target-area" rows="2">${cue.target}</textarea>
                    <div class="cps-badge-wrapper">
                        <span class="badge ${metrics.badgeClass}">${metrics.badgeText}</span>
                        <span style="font-size:11px; color:var(--text-muted);">${metrics.charCount} chars</span>
                    </div>
                </td>
                <td class="col-actions">
                    <button class="btn btn-secondary inspect-cue-btn" title="Open in Inspector">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>
                    </button>
                </td>
            `;

            // Event listeners for inline editing
            const targetArea = tr.querySelector('.target-area');
            targetArea.addEventListener('input', (e) => {
                cue.target = e.target.value;
                const newMetrics = calculateCPS(cue.target, cue.start, cue.end);
                const badge = tr.querySelector('.badge');
                badge.className = `badge ${newMetrics.badgeClass}`;
                badge.textContent = newMetrics.badgeText;
                saveState();
            });

            const startInput = tr.querySelector('.start-tc');
            startInput.addEventListener('change', (e) => {
                cue.start = e.target.value;
                saveState();
                renderCueTable(globalSearch.value);
            });

            const endInput = tr.querySelector('.end-tc');
            endInput.addEventListener('change', (e) => {
                cue.end = e.target.value;
                saveState();
                renderCueTable(globalSearch.value);
            });

            const inspectBtn = tr.querySelector('.inspect-cue-btn');
            inspectBtn.addEventListener('click', () => {
                openInspector(cue.id);
            });

            cueTableBody.appendChild(tr);
        });

        renderAnalytics();
    }

    // Inspector Drawer Management
    function openInspector(cueId) {
        const cue = state.cues.find(c => c.id === cueId);
        if (!cue) return;
        state.selectedCueId = cueId;

        document.getElementById('ins-index').value = cue.id;
        document.getElementById('ins-start').value = cue.start;
        document.getElementById('ins-end').value = cue.end;
        const duration = (timecodeToMs(cue.end) - timecodeToMs(cue.start)) / 1000;
        document.getElementById('ins-duration').value = duration.toFixed(2) + ' s';
        document.getElementById('ins-source').value = cue.source;
        document.getElementById('ins-target').value = cue.target;

        updateInspectorMetrics(cue);
        inspectorDrawer.classList.add('open');
    }

    function updateInspectorMetrics(cue) {
        const metrics = calculateCPS(cue.target, cue.start, cue.end);
        document.getElementById('ins-char-count').textContent = `${metrics.charCount} / 42`;
        document.getElementById('ins-cps').textContent = `${metrics.cps.toFixed(1)} CPS`;
        const badge = document.getElementById('ins-badge');
        badge.className = `badge ${metrics.badgeClass}`;
        badge.textContent = metrics.badgeText.split('(')[1].replace(')', '');
    }

    document.getElementById('ins-target').addEventListener('input', (e) => {
        const cue = state.cues.find(c => c.id === state.selectedCueId);
        if (cue) {
            cue.target = e.target.value;
            updateInspectorMetrics(cue);
        }
    });

    saveInspectorBtn.addEventListener('click', () => {
        const cue = state.cues.find(c => c.id === state.selectedCueId);
        if (cue) {
            cue.start = document.getElementById('ins-start').value;
            cue.end = document.getElementById('ins-end').value;
            cue.target = document.getElementById('ins-target').value;
            saveState();
            renderCueTable(globalSearch.value);
            inspectorDrawer.classList.remove('open');
            showToast("Cue successfully updated", "success");
        }
    });

    closeInspectorBtn.addEventListener('click', () => {
        inspectorDrawer.classList.remove('open');
    });

    // QC Analytics & Metrics
    function renderAnalytics() {
        document.getElementById('stat-total-cues').textContent = state.cues.length;
        let totalCps = 0;
        let maxLen = 0;
        state.cues.forEach(c => {
            const m = calculateCPS(c.target, c.start, c.end);
            totalCps += m.cps;
            if (m.maxLineLen > maxLen) maxLen = m.maxLineLen;
        });

        const avgCps = state.cues.length > 0 ? (totalCps / state.cues.length).toFixed(1) : '0.0';
        document.getElementById('stat-avg-cps').textContent = avgCps;
        document.getElementById('stat-max-len').textContent = maxLen + ' chars';

        // Overlap Check
        let overlaps = 0;
        for (let i = 0; i < state.cues.length - 1; i++) {
            const currentEnd = timecodeToMs(state.cues[i].end);
            const nextStart = timecodeToMs(state.cues[i+1].start);
            if (currentEnd > nextStart) {
                overlaps++;
            }
        }
        document.getElementById('overlap-count-badge').textContent = `${overlaps} Overlaps Detected`;
    }

    // Millisecond Time-Shifter Feature
    function shiftTimestamps(offsetMs, direction) {
        const multiplier = direction === 'forward' ? 1 : -1;
        state.cues.forEach(cue => {
            let startMs = timecodeToMs(cue.start) + (offsetMs * multiplier);
            let endMs = timecodeToMs(cue.end) + (offsetMs * multiplier);
            if (startMs < 0) startMs = 0;
            if (endMs < startMs) endMs = startMs + 1000;
            cue.start = msToTimecode(startMs);
            cue.end = msToTimecode(endMs);
        });
        saveState();
        renderCueTable(globalSearch.value);
        showToast(`Successfully shifted all cues ${direction} by ${offsetMs}ms`, "success");
    }

    document.getElementById('shift-forward-btn').addEventListener('click', () => {
        const val = parseInt(document.getElementById('shift-offset-ms').value) || 500;
        shiftTimestamps(val, 'forward');
    });

    document.getElementById('shift-backward-btn').addEventListener('click', () => {
        const val = parseInt(document.getElementById('shift-offset-ms').value) || 500;
        shiftTimestamps(val, 'backward');
    });

    // Regex Find & Replace Feature
    document.getElementById('run-regex-btn').addEventListener('click', () => {
        const findPattern = document.getElementById('regex-find').value;
        const replaceStr = document.getElementById('regex-replace').value;
        if (!findPattern) {
            showToast("Please enter a find pattern", "error");
            return;
        }

        try {
            const regex = new RegExp(findPattern, 'g');
            let count = 0;
            state.cues.forEach(cue => {
                if (regex.test(cue.target)) {
                    cue.target = cue.target.replace(regex, replaceStr);
                    count++;
                }
            });
            saveState();
            renderCueTable(globalSearch.value);
            showToast(`Regex applied successfully across ${count} matching cues`, "success");
        } catch (e) {
            showToast("Invalid Regular Expression syntax", "error");
        }
    });

    // One-Click Overlap Fixer
    document.getElementById('fix-overlaps-btn').addEventListener('click', () => {
        let fixedCount = 0;
        for (let i = 0; i < state.cues.length - 1; i++) {
            let currentEndMs = timecodeToMs(state.cues[i].end);
            let nextStartMs = timecodeToMs(state.cues[i+1].start);
            if (currentEndMs > nextStartMs) {
                // Fix by pushing next start or pulling current end
                state.cues[i].end = msToTimecode(nextStartMs - 100);
                fixedCount++;
            }
        }
        saveState();
        renderCueTable(globalSearch.value);
        showToast(`Fixed ${fixedCount} overlapping timestamp intervals`, "success");
    });

    // Case Normalizer
    document.getElementById('sentence-case-btn').addEventListener('click', () => {
        state.cues.forEach(cue => {
            if (cue.target.length > 0) {
                cue.target = cue.target.charAt(0).toUpperCase() + cue.target.slice(1).toLowerCase();
            }
        });
        saveState();
        renderCueTable(globalSearch.value);
        showToast("Converted target subtitles to sentence case", "success");
    });

    document.getElementById('strip-html-btn').addEventListener('click', () => {
        state.cues.forEach(cue => {
            cue.target = cue.target.replace(/<[^>]*>/g, '');
        });
        saveState();
        renderCueTable(globalSearch.value);
        showToast("Stripped HTML formatting tags", "success");
    });

    // File Export (.SRT and .VTT)
    function exportFile(format) {
        let content = "";
        let filename = state.projectTitle;

        if (format === 'srt') {
            if (!filename.endsWith('.srt')) filename = filename.replace(/\.[^/.]+$/, "") + ".srt";
            state.cues.forEach((cue, index) => {
                content += `${index + 1}\n${cue.start} --> ${cue.end}\n${cue.target}\n\n`;
            });
        } else if (format === 'vtt') {
            if (!filename.endsWith('.vtt')) filename = filename.replace(/\.[^/.]+$/, "") + ".vtt";
            content = "WEBVTT - Exported via SRT Localization Studio Pro\n\n";
            state.cues.forEach((cue, index) => {
                const vttStart = cue.start.replace(',', '.');
                const vttEnd = cue.end.replace(',', '.');
                content += `${index + 1}\n${vttStart} --> ${vttEnd}\n${cue.target}\n\n`;
            });
        } else if (format === 'json') {
            if (!filename.endsWith('.json')) filename = filename.replace(/\.[^/.]+$/, "") + ".json";
            content = JSON.stringify(state.cues, null, 2);
        }

        const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);

        showToast(`Successfully exported ${filename}`, "success");
    }

    document.getElementById('export-srt').addEventListener('click', () => exportFile('srt'));
    document.getElementById('export-vtt').addEventListener('click', () => exportFile('vtt'));
    document.getElementById('export-json').addEventListener('click', () => exportFile('json'));

    exportDropdownBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        exportMenu.classList.toggle('show');
    });

    window.addEventListener('click', () => {
        exportMenu.classList.remove('show');
    });

    // Load Sample Demo Button
    loadSampleBtn.addEventListener('click', () => {
        state.cues = JSON.parse(JSON.stringify(sampleCues));
        state.projectTitle = "Interstellar_Teaser_Loc_EN_ID.srt";
        projectTitleInput.value = state.projectTitle;
        saveState();
        renderCueTable();
        showToast("Sample bilingual demo dataset loaded successfully", "success");
    });

    // Import File Parser (.SRT / .VTT)
    document.getElementById('import-file-input').addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (!file) return;
        state.projectTitle = file.name;
        projectTitleInput.value = file.name;

        const reader = new FileReader();
        reader.onload = (event) => {
            const text = event.target.result;
            parseSubtitles(text);
        };
        reader.readAsText(file);
    });

    function parseSubtitles(text) {
        const lines = text.replace(/\r/g, '').split('\n');
        const newCues = [];
        let currentCue = null;

        for (let i = 0; i < lines.length; i++) {
            let line = lines[i].trim();
            if (!line) {
                if (currentCue) {
                    newCues.push(currentCue);
                    currentCue = null;
                }
                continue;
            }

            if (!currentCue && /\d{1,2}:\d{2}:\d{2}[,.]\d{3}\s*-->\s*\d{1,2}:\d{2}:\d{2}[,.]\d{3}/.test(line)) {
                const parts = line.split(/-->/);
                currentCue = {
                    id: newCues.length + 1,
                    start: parts[0].trim().replace('.', ','),
                    end: parts[1].trim().replace('.', ','),
                    source: "",
                    target: ""
                };
            } else if (currentCue) {
                if (currentCue.target) {
                    currentCue.target += '\n' + line;
                } else {
                    currentCue.target = line;
                    currentCue.source = line;
                }
            }
        }
        if (currentCue) newCues.push(currentCue);

        if (newCues.length > 0) {
            state.cues = newCues;
            saveState();
            renderCueTable();
            showToast(`Successfully imported ${newCues.length} subtitle cues`, "success");
        } else {
            showToast("Failed to parse subtitle file. Invalid format.", "error");
        }
    }

    // Navigation Tabs
    const navItems = document.querySelectorAll('.nav-item[data-tab]');
    const tabPanes = document.querySelectorAll('.tab-pane');

    navItems.forEach(item => {
        item.addEventListener('click', () => {
            const tabName = item.dataset.tab;
            navItems.forEach(n => n.classList.remove('active'));
            item.classList.add('active');

            tabPanes.forEach(pane => {
                pane.classList.remove('active');
                if (pane.id === `tab-${tabName}`) {
                    pane.classList.add('active');
                }
            });
            state.activeTab = tabName;
            if (tabName === 'timeline') {
                drawWaveform();
                drawVideoCanvas();
            }
        });
    });

    // Theme Toggle
    themeToggleBtn.addEventListener('click', () => {
        if (state.theme === 'dark') {
            state.theme = 'light';
            document.body.classList.remove('dark-theme');
            document.body.classList.add('light-theme');
        } else {
            state.theme = 'dark';
            document.body.classList.remove('light-theme');
            document.body.classList.add('dark-theme');
        }
        saveState();
    });

    // Global Search Filter
    globalSearch.addEventListener('input', (e) => {
        renderCueTable(e.target.value);
    });

    // Project Title Change
    projectTitleInput.addEventListener('change', (e) => {
        state.projectTitle = e.target.value;
        saveState();
    });

    // Help Modal
    helpBtn.addEventListener('click', () => helpModal.classList.add('show'));
    closeHelpModal.addEventListener('click', () => helpModal.classList.remove('show'));
    helpModal.addEventListener('click', (e) => {
        if (e.target === helpModal) helpModal.classList.remove('show');
    });

    // HTML5 Canvas Video & Subtitle Preview Renderer
    const videoCanvas = document.getElementById('video-canvas');
    const ctx = videoCanvas.getContext('2d');
    const waveformCanvas = document.getElementById('waveform-canvas');
    const wCtx = waveformCanvas.getContext('2d');
    const canvasSubtitleDisplay = document.getElementById('canvas-subtitle-display');
    const timelineScrubber = document.getElementById('timeline-scrubber');
    const playBtn = document.getElementById('play-btn');
    const currentTimeCodeSpan = document.getElementById('current-time-code');

    function drawVideoCanvas() {
        ctx.fillStyle = '#111827';
        ctx.fillRect(0, 0, videoCanvas.width, videoCanvas.height);

        // Render simulated film frame graphics
        ctx.fillStyle = '#1f2937';
        ctx.fillRect(100, 100, videoCanvas.width - 200, videoCanvas.height - 200);

        ctx.fillStyle = '#4f46e5';
        ctx.font = 'bold 32px Inter, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('SRT STUDIO PRO - LIVE PREVIEW', videoCanvas.width / 2, videoCanvas.height / 2 - 20);

        ctx.fillStyle = '#94a3b8';
        ctx.font = '16px JetBrains Mono, monospace';
        ctx.fillText(`Timecode: ${msToTimecode(state.currentTimeMs)}`, videoCanvas.width / 2, videoCanvas.height / 2 + 20);

        // Find active cue
        const activeCue = state.cues.find(c => {
            const start = timecodeToMs(c.start);
            const end = timecodeToMs(c.end);
            return state.currentTimeMs >= start && state.currentTimeMs <= end;
        });

        if (activeCue) {
            canvasSubtitleDisplay.textContent = activeCue.target;
            canvasSubtitleDisplay.style.display = 'block';
        } else {
            canvasSubtitleDisplay.style.display = 'none';
        }
    }

    function drawWaveform() {
        wCtx.fillStyle = '#0f1117';
        wCtx.fillRect(0, 0, waveformCanvas.width, waveformCanvas.height);

        wCtx.strokeStyle = '#6366f1';
        wCtx.lineWidth = 2;
        wCtx.beginPath();

        const sliceWidth = waveformCanvas.width / 150;
        let x = 0;

        for (let i = 0; i < 150; i++) {
            const v = Math.random() * 60 + 10;
            const y = (waveformCanvas.height / 2) - (v / 2);
            if (i === 0) wCtx.moveTo(x, y);
            else wCtx.lineTo(x, y + v);
            x += sliceWidth;
        }
        wCtx.stroke();
    }

    // Playback loop simulation
    let playbackInterval = null;
    playBtn.addEventListener('click', () => {
        state.isPlaying = !state.isPlaying;
        if (state.isPlaying) {
            playBtn.innerHTML = '<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="4" width="4" height="16"></rect><rect x="14" y="4" width="4" height="16"></rect></svg>';
            playbackInterval = setInterval(() => {
                state.currentTimeMs += 100;
                if (state.currentTimeMs > state.durationMs) {
                    state.currentTimeMs = 0;
                    state.isPlaying = false;
                    clearInterval(playbackInterval);
                    playBtn.innerHTML = '<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg>';
                }
                timelineScrubber.value = (state.currentTimeMs / state.durationMs) * 100;
                currentTimeCodeSpan.textContent = msToTimecode(state.currentTimeMs);
                drawVideoCanvas();
            }, 100);
        } else {
            clearInterval(playbackInterval);
            playBtn.innerHTML = '<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg>';
        }
    });

    timelineScrubber.addEventListener('input', (e) => {
        const val = parseFloat(e.target.value);
        state.currentTimeMs = (val / 100) * state.durationMs;
        currentTimeCodeSpan.textContent = msToTimecode(state.currentTimeMs);
        drawVideoCanvas();
    });

    // Keyboard Shortcuts (Ctrl+S, Ctrl+F, Space)
    window.addEventListener('keydown', (e) => {
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
            e.preventDefault();
            saveState();
            exportFile('srt');
        } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'f') {
            e.preventDefault();
            globalSearch.focus();
        } else if (e.code === 'Space' && state.activeTab === 'timeline' && e.target.tagName !== 'INPUT' && e.target.tagName !== 'TEXTAREA') {
            e.preventDefault();
            playBtn.click();
        } else if (e.key === 'Escape') {
            inspectorDrawer.classList.remove('open');
            helpModal.classList.remove('show');
        }
    });

    // Initial Render
    renderCueTable();
    drawVideoCanvas();
    drawWaveform();
});