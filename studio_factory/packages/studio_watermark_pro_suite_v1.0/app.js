document.addEventListener('DOMContentLoaded', () => {
    // --- State Management --- 
    const state = {
        queue: [],
        currentIndex: -1,
        zoom: 1,
        watermark: {
            type: 'text',
            text: '© AI Factory Pro',
            font: 'Inter',
            color: '#ffffff',
            logoDataUrl: null,
            layout: 'anchor',
            anchor: 'center',
            opacity: 40,
            rotation: 0,
            scale: 25
        },
        resize: {
            width: 1080,
            height: 1080,
            fit: 'contain',
            format: 'image/jpeg',
            quality: 90
        },
        presets: []
    };

    // --- DOM Elements --- 
    const fileInput = document.getElementById('file-input');
    const btnBrowse = document.getElementById('btn-browse');
    const dropzoneOverlay = document.getElementById('dropzone-overlay');
    const previewCanvas = document.getElementById('preview-canvas');
    const ctx = previewCanvas.getContext('2d');
    const queueList = document.getElementById('queue-list');
    const queueCount = document.getElementById('queue-count');
    const btnProcessAll = document.getElementById('btn-process-all');
    const btnDownloadAll = document.getElementById('btn-download-all');
    const currentFilename = document.getElementById('current-filename');
    const currentDimensions = document.getElementById('current-dimensions');
    const toastContainer = document.getElementById('toast-container');

    // --- LocalStorage Persistence --- 
    function savePresetsToStorage() {
        localStorage.setItem('image_studio_presets', JSON.stringify(state.presets));
    }

    function loadPresetsFromStorage() {
        const saved = localStorage.getItem('image_studio_presets');
        if (saved) {
            try {
                state.presets = JSON.parse(saved);
                renderSavedPresets();
            } catch (e) {
                console.error('Failed to parse presets', e);
            }
        }
    }

    // --- Toast Notifications --- 
    function showToast(message, type = 'success') {
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.innerHTML = `<i class="fa-solid ${type === 'success' ? 'fa-circle-check' : 'fa-circle-exclamation'}"></i> ${message}`;
        toastContainer.appendChild(toast);
        setTimeout(() => {
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    }

    // --- Tab Switching --- 
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
            btn.classList.add('active');
            document.getElementById(btn.dataset.target).classList.add('active');
        });
    });

    // --- Watermark Controls Binding --- 
    document.querySelectorAll('[data-wm-type]').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('[data-wm-type]').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            state.watermark.type = btn.dataset.wmType;
            document.getElementById('wm-text-controls').style.display = state.watermark.type === 'text' ? 'block' : 'none';
            document.getElementById('wm-image-controls').style.display = state.watermark.type === 'image' ? 'block' : 'none';
            updatePreview();
        });
    });

    document.getElementById('wm-text').addEventListener('input', e => {
        state.watermark.text = e.target.value;
        updatePreview();
    });

    document.getElementById('wm-font').addEventListener('change', e => {
        state.watermark.font = e.target.value;
        updatePreview();
    });

    document.getElementById('wm-color').addEventListener('input', e => {
        state.watermark.color = e.target.value;
        updatePreview();
    });

    document.getElementById('wm-logo-file').addEventListener('change', e => {
        const file = e.target.files[0];
        if (file) {
            const reader = new FileReader();
            reader.onload = event => {
                state.watermark.logoDataUrl = event.target.result;
                updatePreview();
                showToast('Logo watermark loaded successfully');
            };
            reader.readAsDataURL(file);
        }
    });

    document.querySelectorAll('[data-wm-layout]').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('[data-wm-layout]').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            state.watermark.layout = btn.dataset.wmLayout;
            document.getElementById('anchor-controls').style.display = state.watermark.layout === 'anchor' ? 'block' : 'none';
            updatePreview();
        });
    });

    document.querySelectorAll('.anchor-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.anchor-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            state.watermark.anchor = btn.dataset.pos;
            updatePreview();
        });
    });

    // Range inputs
    const bindRange = (id, stateKey, subKey, unit = '') => {
        const input = document.getElementById(id);
        const display = document.getElementById(`val-${subKey}`);
        input.addEventListener('input', e => {
            state[stateKey][subKey] = parseFloat(e.target.value);
            if (display) display.textContent = e.target.value + unit;
            updatePreview();
        });
    };

    bindRange('wm-opacity', 'watermark', 'opacity', '%');
    bindRange('wm-rotation', 'watermark', 'rotation', '°');
    bindRange('wm-scale', 'watermark', 'scale', '%');
    bindRange('output-quality', 'resize', 'quality', '%');

    // --- Resize Controls Binding --- 
    document.querySelectorAll('.btn-preset').forEach(btn => {
        btn.addEventListener('click', () => {
            const w = parseInt(btn.dataset.w);
            const h = parseInt(btn.dataset.h);
            document.getElementById('resize-w').value = w;
            document.getElementById('resize-h').value = h;
            state.resize.width = w;
            state.resize.height = h;
            updatePreview();
            showToast(`Applied preset: ${w}x${h}`);
        });
    });

    document.getElementById('resize-w').addEventListener('input', e => {
        state.resize.width = parseInt(e.target.value) || 100;
        updatePreview();
    });

    document.getElementById('resize-h').addEventListener('input', e => {
        state.resize.height = parseInt(e.target.value) || 100;
        updatePreview();
    });

    document.getElementById('resize-fit').addEventListener('change', e => {
        state.resize.fit = e.target.value;
        updatePreview();
    });

    document.getElementById('output-format').addEventListener('change', e => {
        state.resize.format = e.target.value;
        updatePreview();
    });

    // --- File Handling & Queue --- 
    btnBrowse.addEventListener('click', () => fileInput.click());
    document.getElementById('canvas-viewport').addEventListener('click', (e) => {
        if (e.target.id === 'canvas-viewport' && state.queue.length === 0) {
            fileInput.click();
        }
    });

    fileInput.addEventListener('change', e => {
        handleFiles(e.target.files);
        fileInput.value = '';
    });

    window.addEventListener('dragover', e => e.preventDefault());
    window.addEventListener('drop', e => e.preventDefault());

    dropzoneOverlay.addEventListener('dragover', e => e.preventDefault());
    dropzoneOverlay.addEventListener('drop', e => {
        e.preventDefault();
        if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
            handleFiles(e.dataTransfer.files);
        }
    });

    function handleFiles(files) {
        Array.from(files).forEach(file => {
            if (!file.type.startsWith('image/')) return;
            const reader = new FileReader();
            reader.onload = event => {
                const img = new Image();
                img.onload = () => {
                    state.queue.push({
                        file: file,
                        name: file.name,
                        size: file.size,
                        width: img.width,
                        height: img.height,
                        dataUrl: event.target.result,
                        status: 'pending',
                        imgObj: img
                    });
                    updateQueueUI();
                    if (state.currentIndex === -1) {
                        switchImage(state.queue.length - 1);
                    }
                    dropzoneOverlay.classList.add('hidden');
                };
                img.src = event.target.result;
            };
            reader.readAsDataURL(file);
        });
        showToast(`Added ${files.length} file(s) to queue`);
    }

    function updateQueueUI() {
        queueCount.textContent = state.queue.length;
        btnProcessAll.disabled = state.queue.length === 0;
        btnDownloadAll.disabled = !state.queue.some(item => item.status === 'done');

        if (state.queue.length === 0) {
            queueList.innerHTML = `
                <div class="empty-queue">
                    <i class="fa-solid fa-images"></i>
                    <p>Queue is empty. Drop files to begin batching.</p>
                </div>
            `;
            dropzoneOverlay.classList.remove('hidden');
            return;
        }

        queueList.innerHTML = '';
        state.queue.forEach((item, index) => {
            const div = document.createElement('div');
            div.className = `queue-item ${index === state.currentIndex ? 'active' : ''}`;
            div.innerHTML = `
                <img src="${item.dataUrl}" alt="thumb">
                <div class="queue-item-info">
                    <div class="queue-item-name">${item.name}</div>
                    <div class="queue-item-meta">${item.width}x${item.height} • ${(item.size / 1024).toFixed(1)} KB</div>
                </div>
                <span class="queue-item-status status-${item.status}">
                    ${item.status === 'done' ? '<i class="fa-solid fa-check"></i>' : item.status === 'processing' ? '...' : item.status}
                </span>
            `;
            div.addEventListener('click', () => switchImage(index));
            queueList.appendChild(div);
        });
    }

    function switchImage(index) {
        state.currentIndex = index;
        updateQueueUI();
        updatePreview();
    }

    // --- Core Canvas Processing Engine --- 
    function drawProcessedImage(targetCanvas, item, customWidth, customHeight) {
        const img = item.imgObj;
        const targetW = customWidth || state.resize.width;
        const targetH = customHeight || state.resize.height;
        const fit = state.resize.fit;

        targetCanvas.width = targetW;
        targetCanvas.height = targetH;
        const tCtx = targetCanvas.getContext('2d');

        tCtx.clearRect(0, 0, targetW, targetH);

        // Background fill for contain mode
        if (fit === 'contain') {
            tCtx.fillStyle = '#ffffff';
            tCtx.fillRect(0, 0, targetW, targetH);
        }

        // Calculate aspect ratios
        let sw = img.width;
        let sh = img.height;
        let sx = 0;
        let sy = 0;
        let dx = 0;
        let dy = 0;
        let dw = targetW;
        let dh = targetH;

        const imgAspect = sw / sh;
        const targetAspect = targetW / targetH;

        if (fit === 'contain') {
            if (imgAspect > targetAspect) {
                dh = targetW / imgAspect;
                dy = (targetH - dh) / 2;
            } else {
                dw = targetH * imgAspect;
                dx = (targetW - dw) / 2;
            }
        } else if (fit === 'cover') {
            if (imgAspect > targetAspect) {
                sw = sh * targetAspect;
                sx = (img.width - sw) / 2;
            } else {
                sh = sw / targetAspect;
                sy = (img.height - sh) / 2;
            }
        }

        tCtx.drawImage(img, sx, sy, sw, sh, dx, dy, dw, dh);

        // Apply Watermark
        const wm = state.watermark;
        tCtx.save();
        tCtx.globalAlpha = wm.opacity / 100;

        if (wm.layout === 'tile') {
            // Diagonal Tile Pattern
            tCtx.font = `${Math.round(targetW * (wm.scale / 100) * 0.25)}px ${wm.font}`;
            tCtx.fillStyle = wm.color;
            tCtx.rotate((wm.rotation * Math.PI) / 180);
            
            const text = wm.type === 'text' ? wm.text : '';
            const spacing = 300;
            for (let x = -targetW; x < targetW * 2; x += spacing) {
                for (let y = -targetH; y < targetH * 2; y += spacing) {
                    tCtx.fillText(text, x, y);
                }
            }
        } else {
            // Anchored Watermark
            if (wm.type === 'text') {
                const fontSize = Math.round(targetW * (wm.scale / 100) * 0.1);
                tCtx.font = `bold ${fontSize}px ${wm.font}`;
                tCtx.fillStyle = wm.color;
                tCtx.textAlign = 'center';
                tCtx.textBaseline = 'middle';

                let x = targetW / 2;
                let y = targetH / 2;
                const pad = 40;

                if (wm.anchor.includes('left')) x = pad + fontSize;
                if (wm.anchor.includes('right')) x = targetW - pad - fontSize;
                if (wm.anchor.includes('top')) y = pad + fontSize;
                if (wm.anchor.includes('bottom')) y = targetH - pad - fontSize;

                tCtx.translate(x, y);
                tCtx.rotate((wm.rotation * Math.PI) / 180);
                tCtx.fillText(wm.text, 0, 0);
            } else if (wm.type === 'image' && wm.logoDataUrl) {
                const logo = new Image();
                logo.src = wm.logoDataUrl;
                // Synchronous draw if cached or rely on preview re-trigger
                const lWidth = targetW * (wm.scale / 100);
                const lHeight = (logo.height / logo.width) * lWidth;
                let x = (targetW - lWidth) / 2;
                let y = (targetH - lHeight) / 2;
                const pad = 40;

                if (wm.anchor.includes('left')) x = pad;
                if (wm.anchor.includes('right')) x = targetW - lWidth - pad;
                if (wm.anchor.includes('top')) y = pad;
                if (wm.anchor.includes('bottom')) y = targetH - lHeight - pad;

                tCtx.translate(x + lWidth / 2, y + lHeight / 2);
                tCtx.rotate((wm.rotation * Math.PI) / 180);
                tCtx.drawImage(logo, -lWidth / 2, -lHeight / 2, lWidth, lHeight);
            }
        }

        tCtx.restore();
    }

    function updatePreview() {
        if (state.currentIndex === -1 || state.queue.length === 0) {
            currentFilename.textContent = 'No image selected';
            currentDimensions.textContent = '0 x 0px';
            ctx.clearRect(0, 0, previewCanvas.width, previewCanvas.height);
            return;
        }

        const item = state.queue[state.currentIndex];
        currentFilename.textContent = item.name;
        currentDimensions.textContent = `${state.resize.width} x ${state.resize.height}px`;

        drawProcessedImage(previewCanvas, item);
    }

    // --- Batch Processing Execution --- 
    btnProcessAll.addEventListener('click', async () => {
        if (state.queue.length === 0) return;
        showToast('Starting batch processing...', 'success');
        btnProcessAll.disabled = true;

        for (let i = 0; i < state.queue.length; i++) {
            state.queue[i].status = 'processing';
            updateQueueUI();

            const item = state.queue[i];
            const tempCanvas = document.createElement('canvas');
            drawProcessedImage(tempCanvas, item);

            await new Promise(resolve => {
                tempCanvas.toBlob(blob => {
                    item.processedBlob = blob;
                    item.status = 'done';
                    resolve();
                }, state.resize.format, state.resize.quality / 100);
            });
            updateQueueUI();
        }

        showToast('Batch processing complete!');
        btnDownloadAll.disabled = false;
    });

    // --- ZIP Batch Download & Single Export --- 
    btnDownloadAll.addEventListener('click', async () => {
        const zip = new JSZip();
        const folder = zip.folder('watermarked_images');

        state.queue.forEach((item, index) => {
            if (item.processedBlob) {
                const ext = state.resize.format.split('/')[1];
                const nameWithoutExt = item.name.substring(0, item.name.lastIndexOf('.')) || item.name;
                folder.file(`${nameWithoutExt}_pro_${index + 1}.${ext}`, item.processedBlob);
            }
        });

        showToast('Generating ZIP package...');
        const content = await zip.generateAsync({ type: 'blob' });
        const url = URL.createObjectURL(content);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'ImageStudio_Batch_Export.zip';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        showToast('Download started successfully!');
    });

    // --- Preset Saving Management --- 
    document.getElementById('btn-save-preset').addEventListener('click', () => {
        const presetName = prompt('Enter a name for this preset configuration:', 'My Custom Preset');
        if (presetName) {
            const newPreset = {
                id: Date.now(),
                name: presetName,
                watermark: { ...state.watermark },
                resize: { ...state.resize }
            };
            state.presets.push(newPreset);
            savePresetsToStorage();
            renderSavedPresets();
            showToast(`Preset "${presetName}" saved!`);
        }
    });

    function renderSavedPresets() {
        const container = document.getElementById('saved-presets-list');
        if (state.presets.length === 0) {
            container.innerHTML = `<div class="empty-state-small">No saved presets yet. Configure your watermark &amp; click 'Save Preset'.</div>`;
            return;
        }

        container.innerHTML = '';
        state.presets.forEach(preset => {
            const div = document.createElement('div');
            div.className = 'btn-preset';
            div.style.display = 'flex';
            div.style.justifyContent = 'space-between';
            div.style.alignItems = 'center';
            div.innerHTML = `
                <span><i class="fa-solid fa-bookmark"></i> ${preset.name}</span>
                <i class="fa-solid fa-trash" style="color: var(--danger); cursor: pointer;"></i>
            `;
            div.querySelector('span').addEventListener('click', () => {
                state.watermark = { ...preset.watermark };
                state.resize = { ...preset.resize };
                // Sync UI elements
                document.getElementById('wm-text').value = state.watermark.text;
                document.getElementById('wm-font').value = state.watermark.font;
                document.getElementById('wm-color').value = state.watermark.color;
                document.getElementById('wm-opacity').value = state.watermark.opacity;
                document.getElementById('val-opacity').textContent = state.watermark.opacity + '%';
                document.getElementById('wm-rotation').value = state.watermark.rotation;
                document.getElementById('val-rotation').textContent = state.watermark.rotation + '°';
                document.getElementById('wm-scale').value = state.watermark.scale;
                document.getElementById('val-scale').textContent = state.watermark.scale + '%';
                document.getElementById('resize-w').value = state.resize.width;
                document.getElementById('resize-h').value = state.resize.height;
                document.getElementById('resize-fit').value = state.resize.fit;
                document.getElementById('output-format').value = state.resize.format;
                document.getElementById('output-quality').value = state.resize.quality;
                document.getElementById('val-quality').textContent = state.resize.quality + '%';
                updatePreview();
                showToast(`Loaded preset: ${preset.name}`);
            });
            div.querySelector('.fa-trash').addEventListener('click', (e) => {
                e.stopPropagation();
                state.presets = state.presets.filter(p => p.id !== preset.id);
                savePresetsToStorage();
                renderSavedPresets();
                showToast('Preset deleted');
            });
            container.appendChild(div);
        });
    }

    // --- Demo Assets Loader --- 
    document.getElementById('btn-load-demo').addEventListener('click', () => {
        // Generate sample high-res colored canvas placeholder assets
        const demoColors = ['#6366f1', '#10b981', '#f59e0b', '#ec4899'];
        demoColors.forEach((color, idx) => {
            const canvas = document.createElement('canvas');
            canvas.width = 1600;
            canvas.height = 1200;
            const c = canvas.getContext('2d');
            c.fillStyle = color;
            c.fillRect(0, 0, 1600, 1200);
            c.fillStyle = '#ffffff';
            c.font = 'bold 80px Inter';
            c.fillText(`Demo Asset #${idx + 1}`, 100, 200);

            canvas.toBlob(blob => {
                const file = new File([blob], `demo_image_${idx + 1}.jpg`, { type: 'image/jpeg' });
                const reader = new FileReader();
                reader.onload = e => {
                    const img = new Image();
                    img.onload = () => {
                        state.queue.push({
                            file: file,
                            name: file.name,
                            size: file.size,
                            width: img.width,
                            height: img.height,
                            dataUrl: e.target.result,
                            status: 'pending',
                            imgObj: img
                        });
                        updateQueueUI();
                        if (state.currentIndex === -1) {
                            switchImage(0);
                        }
                        dropzoneOverlay.classList.add('hidden');
                    };
                    img.src = e.target.result;
                };
                reader.readAsDataURL(file);
            }, 'image/jpeg');
        });
        showToast('Loaded 4 professional demo assets');
    });

    // --- Initialization --- 
    loadPresetsFromStorage();
});