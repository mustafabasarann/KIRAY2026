// ============================================
// GLOBAL STATE VARIABLES (HOISTED)
// ============================================
// Stage & Round
const stages = ['A1', 'A2', 'A3'];
let currentStageIndex = 0;
let currentRound = 1;
let score = 0;

// System Status
let systemRunning = true;
let cameraActive = false;

// Movement
let panAngle = 0;
let tiltAngle = 0;
let pressedKeys = new Set();
let movementLoopRunning = false;
const MOVEMENT_SPEED = 1500; // (%75 Revize)

// Fire Control
let isArmed = false;
let isFiring = false;
let ammoCount = 150;
const maxAmmo = 200;

// Radar
let radarActive = false;
let hitTimeout;

// Gamepad
let gamepadConnected = false;
let gamepadIndex = null;

// Mod State (Manuel / Otonom)
let isManualMode = true;



// Settings
function openSettings() {
    document.getElementById('settingsModal').classList.add('active');
    addLog('Ayarlar paneli açıldı', 'info');
}

function closeSettings() {
    document.getElementById('settingsModal').classList.remove('active');
}

// ============================================
// MOD TOGGLE (Manuel / Otonom)
// ============================================
function toggleSystemMode() {
    if (!checkSystemRunning()) return;

    isManualMode = !isManualMode;
    applyModeDisplay();

    // Backend'e bildir
    if (window.backend && typeof window.backend.set_mode === 'function') {
        window.backend.set_mode(isManualMode ? 'manual' : 'auto');
    }

    addLog(`🔄 Mod değiştirildi: ${isManualMode ? 'MANUEL' : 'OTONOM'}`, isManualMode ? 'warning' : 'info');
}

function applyModeDisplay() {
    const modeDisplay = document.getElementById('systemModeDisplay');
    const modBox = document.getElementById('modDisplayBox');
    if (!modeDisplay) return;

    if (isManualMode) {
        modeDisplay.textContent = 'MANUEL';
        modeDisplay.style.color = 'var(--text-primary)';
        if (modBox) modBox.style.borderColor = 'var(--text-muted)';
    } else {
        modeDisplay.textContent = 'OTONOM';
        modeDisplay.style.color = 'var(--neon-green)';
        if (modBox) modBox.style.borderColor = 'var(--neon-green)';
    }
}

// ============================================
// EMNİYET TOGGLE (Disarmed / Armed)
// ============================================
function toggleArmState() {
    if (!checkSystemRunning()) return;

    isArmed = !isArmed;
    applyArmDisplay();
    updateFireStatus();

    if (window.backend) {
        if (isArmed && typeof window.backend.arm_system === 'function') {
            window.backend.arm_system();
        } else if (!isArmed && typeof window.backend.disarm_system === 'function') {
            window.backend.disarm_system();
        }
    }

    addLog(`🔒 Emniyet: ${isArmed ? 'ATIŞA HAZIR 🔴' : 'EMNİYET 🟡'}`, isArmed ? 'error' : 'warning');
}

function applyArmDisplay() {
    const armBtn = document.getElementById('armToggleBtn');
    const armVal = document.getElementById('lblArmStatus');
    const fireOverlayBtn = document.getElementById('camFireBtn');
    if (!armVal) return;

    if (isArmed) {
        armVal.textContent = 'ATIŞA HAZIR';
        if (armBtn) {
            armBtn.classList.add('armed');
            armBtn.querySelector('.cam-info-label').textContent = '🔓 EMNİYET';
        }
        if (fireOverlayBtn) fireOverlayBtn.classList.add('armed-active');
    } else {
        armVal.textContent = 'EMNİYET';
        if (armBtn) {
            armBtn.classList.remove('armed');
            armBtn.querySelector('.cam-info-label').textContent = '🔒 EMNİYET';
        }
        if (fireOverlayBtn) fireOverlayBtn.classList.remove('armed-active');
    }
}




// ============================================
// LOG POPUP SYSTEM
// ============================================
let logPinned = false;
let logTimeout = null;
const maxLogMessages = 10;

function addLog(message, type = 'info') {
    const logMessages = document.getElementById('logMessages');
    const logPopup = document.getElementById('logPopup');

    // Create timestamp
    const now = new Date();
    const timeStr = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}:${String(now.getSeconds()).padStart(2, '0')}`;

    // Create log message element
    const logElement = document.createElement('div');
    logElement.className = `log-message ${type}`;
    logElement.innerHTML = `
                <span class="log-time">${timeStr}</span>
                <span class="log-text">${message}</span>
            `;

    // Insert at the beginning
    logMessages.insertBefore(logElement, logMessages.firstChild);

    // Limit number of messages
    while (logMessages.children.length > maxLogMessages) {
        logMessages.removeChild(logMessages.lastChild);
    }

    // Show log popup
    showLog();
}

function showLog() {
    const logPopup = document.getElementById('logPopup');
    logPopup.classList.add('visible');

    // Clear existing timeout
    if (logTimeout) {
        clearTimeout(logTimeout);
    }

    // Auto-hide after 5 seconds if not pinned
    if (!logPinned) {
        logTimeout = setTimeout(() => {
            hideLog();
        }, 5000);
    }
}

function hideLog() {
    if (!logPinned) {
        const logPopup = document.getElementById('logPopup');
        logPopup.classList.remove('visible');
    }
}

function toggleLogPin() {
    logPinned = !logPinned;
    const logToggle = document.querySelector('.log-toggle');
    const logPopup = document.getElementById('logPopup');

    if (logPinned) {
        logToggle.classList.add('active');
        logPopup.classList.add('pinned');
        logPopup.classList.add('visible');
    } else {
        logToggle.classList.remove('active');
        logPopup.classList.remove('pinned');
        if (logTimeout) {
            clearTimeout(logTimeout);
        }
        logPopup.classList.remove('visible');
    }
}

function clearLogs() {
    const logMessages = document.getElementById('logMessages');
    logMessages.innerHTML = '';
    addLog('Log temizlendi', 'info');
}

// [REMOVED: duplicate toggleAccordion - active version is below at line ~986]

// Sistem durumu kontrolü - tüm fonksiyonlar için
function checkSystemRunning() {
    if (!systemRunning) {
        addLog('⚠️ Sistem kapalı! Önce sistemi başlatın.', 'error');
        return false;
    }
    return true;
}

// ============================================
// CONTROL TAB SYSTEM
// ============================================
let activeControlTab = 'keyboard';

function switchControlTab(tabId) {
    if (!checkSystemRunning()) return;

    activeControlTab = tabId;

    // Update tab buttons
    document.querySelectorAll('.control-tab').forEach(tab => {
        tab.classList.remove('active');
        if (tab.dataset.tab === tabId) {
            tab.classList.add('active');
        }
    });

    // Update tab content
    document.querySelectorAll('.control-tab-content').forEach(content => {
        content.classList.remove('active');
    });

    const tabMap = {
        'keyboard': 'tabKeyboard',
        'screen': 'tabScreen',
        'joystick': 'tabJoystick'
    };

    const activeTabContentId = tabMap[tabId];
    if (activeTabContentId) {
        document.getElementById(activeTabContentId).classList.add('active');
    }

    // Update badge
    const badgeText = {
        'keyboard': 'KLAVYE',
        'screen': 'EKRAN',
        'joystick': 'JOYSTICK'
    };
    document.getElementById('activeControlMethod').textContent = badgeText[tabId] || 'KLAVYE';

    addLog(`🎮 Kontrol Modu Değiştirildi: ${badgeText[tabId] || 'KLAVYE'}`, 'info');
}

// [REMOVED: duplicate moveDirection - active version is below at line ~1195]

// ============================================
// CONTINUOUS MOVEMENT - KEY HOLD SUPPORT (AŞAMA 1)
// ============================================


function startMovementLoop() {
    if (movementLoopRunning) return;
    movementLoopRunning = true;

    function loop() {
        if (pressedKeys.size === 0) {
            movementLoopRunning = false;
            // Hareketi durdur
            if (window.backend && typeof window.backend.move_manual === 'function') {
                window.backend.move_manual(0.0, 0.0);
            }
            return;
        }

        let azSpeed = 0.0;
        let elSpeed = 0.0;

        // Tuşlara göre hız hesapla (KULLANICI TALEBİ: YÖN TERSİNE ÇEVRİLDİ)
        if (pressedKeys.has('ArrowUp')) elSpeed += 1.0;    // YUKARI -> POZİTİF
        if (pressedKeys.has('ArrowDown')) elSpeed -= 1.0;  // AŞAĞI -> NEGATİF
        if (pressedKeys.has('ArrowLeft')) azSpeed -= 1.0;
        if (pressedKeys.has('ArrowRight')) azSpeed += 1.0;

        // Normalize diagonal movement
        if (azSpeed !== 0 && elSpeed !== 0) {
            azSpeed *= 0.707; // 1/√2
            elSpeed *= 0.707;
        }

        // Scale to motor speed
        azSpeed *= MOVEMENT_SPEED;
        elSpeed *= MOVEMENT_SPEED;

        // Send to backend
        if (window.backend && typeof window.backend.move_manual === 'function') {
            window.backend.move_manual(azSpeed, elSpeed);
        }

        requestAnimationFrame(loop);
    }

    loop();
}

// Keyboard event listeners for continuous movement
document.addEventListener('keydown', function (e) {
    if (!systemRunning) {
        return;
    }
    // if (stages[currentStageIndex] !== 'A1') {
    //     console.log('Aşama A1 değil, klavye devre dışı');
    //     return;
    // }

    const validKeys = ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'];
    if (!validKeys.includes(e.key)) {
        // Fire with Space
        if (e.key === ' ' || e.code === 'Space') {
            e.preventDefault();
            const fireBtn = document.getElementById('keyboardFireBtn');
            if (fireBtn) fireBtn.classList.add('active');
            fireWeapon();
        }
        return;
    }

    e.preventDefault();

    // Visual feedback
    const keyMap = {
        'ArrowUp': 'keyUp',
        'ArrowDown': 'keyDown',
        'ArrowLeft': 'keyLeft',
        'ArrowRight': 'keyRight'
    };
    const keyBtn = document.getElementById(keyMap[e.key]);
    if (keyBtn) keyBtn.classList.add('active');

    // Add to pressed keys (prevent repeat)
    if (!pressedKeys.has(e.key)) {
        pressedKeys.add(e.key);
        startMovementLoop();
    }
});

document.addEventListener('keyup', function (e) {
    const validKeys = ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'];
    if (validKeys.includes(e.key)) {
        // Remove visual feedback
        const keyMap = {
            'ArrowUp': 'keyUp',
            'ArrowDown': 'keyDown',
            'ArrowLeft': 'keyLeft',
            'ArrowRight': 'keyRight'
        };
        const keyBtn = document.getElementById(keyMap[e.key]);
        if (keyBtn) keyBtn.classList.remove('active');

        // Remove from pressed keys
        pressedKeys.delete(e.key);
    }

    // Fire button release
    if (e.key === ' ' || e.code === 'Space') {
        const fireBtn = document.getElementById('keyboardFireBtn');
        if (fireBtn) fireBtn.classList.remove('active');
    }
});

// ============================================
// GAMEPAD API - JOYSTICK / PS5
// ============================================


window.addEventListener('gamepadconnected', function (e) {
    gamepadConnected = true;
    gamepadIndex = e.gamepad.index;
    updateJoystickStatus(true, e.gamepad.id);
    addLog(`🎮 Joystick bağlandı: ${e.gamepad.id}`, 'success');
});

window.addEventListener('gamepaddisconnected', function (e) {
    gamepadConnected = false;
    gamepadIndex = null;
    updateJoystickStatus(false);
    addLog('🎮 Joystick bağlantısı kesildi', 'warning');
});

function updateJoystickStatus(connected, name = '') {
    const statusEl = document.getElementById('joystickStatus');
    const indicatorEl = document.getElementById('joystickIndicator');
    const dot = indicatorEl.querySelector('.indicator-dot');

    if (connected) {
        statusEl.textContent = `BAĞLI: ${name}`;
        statusEl.classList.add('connected');
        dot.classList.remove('searching');
        dot.classList.add('connected');
        indicatorEl.querySelector('span:last-child').textContent = 'Bağlı';
    } else {
        statusEl.textContent = 'JOYSTICK / PS5 KOLU ARANIYOR...';
        statusEl.classList.remove('connected');
        dot.classList.add('searching');
        dot.classList.remove('connected');
        indicatorEl.querySelector('span:last-child').textContent = 'Aranıyor...';
    }
}

// Gamepad polling loop
function pollGamepad() {
    if (!gamepadConnected || gamepadIndex === null) {
        // Bağlı değilken çok daha seyrek kontrol et (60fps boş döngü yerine 500ms)
        setTimeout(pollGamepad, 500);
        return;
    }

    const gamepad = navigator.getGamepads()[gamepadIndex];
    if (!gamepad) {
        setTimeout(pollGamepad, 500);
        return;
    }

    // Left stick for movement
    const deadzone = 0.2;
    const lx = gamepad.axes[0]; // Left-Right
    const ly = gamepad.axes[1]; // Up-Down

    if (Math.abs(lx) > deadzone || Math.abs(ly) > deadzone) {
        if (ly < -deadzone) moveDirection('up');
        if (ly > deadzone) moveDirection('down');
        if (lx < -deadzone) moveDirection('left');
        if (lx > deadzone) moveDirection('right');
    }

    // Fire button (usually X on PS5 / A on Xbox)
    if (gamepad.buttons[0].pressed) {
        fireWeapon();
    }

    requestAnimationFrame(pollGamepad);
}
pollGamepad(); // Start polling

// [REMOVED: duplicate updateStageControls - active version is below at line ~558]

// Initial log on page load
setTimeout(() => {
    addLog('Sistem başlatıldı', 'success');
    addLog('Bağlantı kuruldu', 'success');
}, 500);

// Target selection
function selectTarget(element) {
    document.querySelectorAll('.target-card').forEach(card => {
        card.classList.remove('selected');
    });
    element.classList.add('selected');

    // Update HUD
    const targetName = element.querySelector('.target-name').textContent;
    const distance = element.querySelector('.detail-value').textContent;

    const criticalHud = document.querySelector('.hud-value.critical');
    if (criticalHud) criticalHud.textContent = targetName;
    const hudValues = document.querySelectorAll('.hud-value');
    if (hudValues[0]) hudValues[0].textContent = distance;

    // Log the action
    const classification = element.classList.contains('enemy') ? 'Düşman' : 'Dost';
    addLog(`Hedef seçildi: ${targetName} (${classification})`, element.classList.contains('enemy') ? 'warning' : 'info');
}

// Mode toggle
function toggleMode(button) {
    button.classList.toggle('active');
    const modeIndicator = document.querySelector('.mode-indicator');

    if (button.classList.contains('active')) {
        modeIndicator.classList.remove('autonomous');
        modeIndicator.classList.add('manual');
        modeIndicator.innerHTML = '<span class="mode-icon">🎮</span><span>MANUEL</span>';
        addLog('Mod değiştirildi: MANUEL', 'warning');
    } else {
        modeIndicator.classList.remove('manual');
        modeIndicator.classList.add('autonomous');
        modeIndicator.innerHTML = '<span class="mode-icon">🤖</span><span>OTONOM</span>';
        addLog('Mod değiştirildi: OTONOM', 'info');
    }
}

// Stage & Round Management




function cycleStage() {
    currentStageIndex = (currentStageIndex + 1) % stages.length;
    const newStage = stages[currentStageIndex];
    const stageValueEl = document.getElementById('stageValue');
    if (stageValueEl) stageValueEl.textContent = newStage;

    // Phase Tracker güncelle
    updatePhaseTracker(newStage);

    // HAREKET KONTROL panelindeki stage kontrollerini güncelle
    updateStageControls(newStage);

    // Backend'e bildir
    if (window.backend && typeof window.backend.set_stage === 'function') {
        window.backend.set_stage(newStage);
    }

    // Visual feedback
    addLog(`Aşama değiştirildi: ${newStage}`, 'info');
}

function updatePhaseTracker(stage) {
    // Tüm phase-item'lardan active ve completed class'larını kaldır
    const phaseItems = document.querySelectorAll('.phase-item');
    phaseItems.forEach(item => {
        item.classList.remove('active', 'completed');
    });

    // Seçilen aşamaya göre aktif yap
    const p1 = document.getElementById('phase1');
    const p2 = document.getElementById('phase2');
    const p3 = document.getElementById('phase3');

    if (stage === 'A1') {
        if (p1) p1.classList.add('active');
    } else if (stage === 'A2') {
        if (p1) p1.classList.add('completed');
        if (p2) p2.classList.add('active');
    } else if (stage === 'A3') {
        if (p1) p1.classList.add('completed');
        if (p2) p2.classList.add('completed');
        if (p3) p3.classList.add('active');
    }
}


// ============================================
// STAGE 2 & 3 LOGIC
// ============================================

// updateStageControls: Aşamaya göre panel görünürlüğünü ayarlar
function updateStageControls(stage) {
    // Hide all stage controls safely
    const s1 = document.getElementById('stage1Controls');
    const s2 = document.getElementById('stage2Controls');
    const s3 = document.getElementById('stage3Controls');

    if (s1) s1.classList.add('hidden');
    if (s2) s2.classList.add('hidden');
    if (s3) s3.classList.add('hidden');

    const modeDisplay = document.getElementById('systemModeDisplay');
    const activeMethod = document.getElementById('activeControlMethod');

    // Show appropriate stage controls
    if (stage === 'A1') {
        if (s1) s1.classList.remove('hidden');
        if (activeMethod) activeMethod.textContent = 'KLAVYE';
    } else if (stage === 'A2') {
        if (s2) s2.classList.remove('hidden');
        if (activeMethod) activeMethod.textContent = 'OTONOM';
    } else if (stage === 'A3') {
        if (s3) s3.classList.remove('hidden');
        if (activeMethod) activeMethod.textContent = 'SEÇİCİ';
    }

    // Mevcut mod gösterimini koru (aşama geçişi modu sıfırlamasın)
    applyModeDisplay();
}

// Stage 2: Trigger Radar

window.showHitNotification = function (targetId, distance) {
    const notif = document.getElementById('hitNotification');
    const details = document.getElementById('hitDetails');

    if (!notif) return;

    // İçeriği güncelle
    details.textContent = `HEDEF ID: ${targetId} | MESAFE: ${distance.toFixed(1)}m`;

    // Göster
    notif.classList.add('visible');

    // Varsa eski sayacı iptal et
    if (hitTimeout) clearTimeout(hitTimeout);

    // 2 saniye sonra gizle
    hitTimeout = setTimeout(() => {
        notif.classList.remove('visible');
    }, 2000);

    // Log ekle
    addLog(`HEDEF VURULDU! ID: ${targetId} - Mesafe: ${distance.toFixed(1)}m`, 'success');
};

function triggerRadar() {
    if (!checkSystemRunning()) return;

    radarActive = true;
    const radarBtn = document.querySelector('.radar-trigger-btn');
    radarBtn.classList.add('active');
    radarBtn.textContent = '📡 TARANIYOR...';

    addLog('📡 Radar tetiklendi, otonom hedef taraması yapılıyor...', 'info');

    // Simulate finding target
    setTimeout(() => {
        if (!radarActive) return;
        if (!radarActive) return;
        // const randomDist = (Math.random() * 20 + 2).toFixed(1);
        // updateLiveDistance(randomDist); // REMOVED
        addLog(`🎯 En yakın hedef bulundu!`, 'success');
        radarBtn.textContent = '🔍 RADAR TETİKLE';
        radarBtn.classList.remove('active');
        radarActive = false;
    }, 2000);
}

// Removed updateLiveDistance function

function toggleFireMode() {
    const modeVal = document.getElementById('fireModeValue');
    const isAuto = modeVal.textContent === 'OTONOM';
    modeVal.textContent = isAuto ? 'MANUEL' : 'OTONOM';
    addLog(`⚙️ Sistem Modu: ${isAuto ? 'MANUEL' : 'OTONOM'}`, 'info');
    addLog(`Ateş modu değiştirildi: ${modeVal.textContent}`, 'info');
}

// Stage 3: Start Tracking
let trackingActive = false;
function startTracking() {
    if (!checkSystemRunning()) return;

    trackingActive = !trackingActive;
    const trackBtn = document.querySelector('.tracking-btn');

    // Backend'e gönder
    if (window.backend && typeof window.backend.set_stage3_tracking === 'function') {
        window.backend.set_stage3_tracking(trackingActive);
    }

    if (trackingActive) {
        trackBtn.classList.add('active');
        trackBtn.textContent = '🛑 TAKİBİ DURDUR';
        addLog('🎯 Hedef takibi (Start Tracking) başlatıldı.', 'success');
    } else {
        trackBtn.classList.remove('active');
        trackBtn.textContent = 'TAKİBİ BAŞLAT (START TRACKING)';
        addLog('🎯 Hedef takibi durduruldu.', 'warning');
    }
}

function updateStage3FireMode() {
    const mode = document.querySelector('input[name="stage3FireMode"]:checked').value;
    const manualBtn = document.getElementById('manualFireBtn');
    const isAuto = (mode === 'auto');

    // Backend'e gönder
    if (window.backend && typeof window.backend.set_stage3_auto_fire === 'function') {
        window.backend.set_stage3_auto_fire(isAuto);
    }

    if (mode === 'manual') {
        manualBtn.classList.add('visible');
        addLog('Ateş Modu: MANUEL seçildi. ATEŞ ET butonu aktif.', 'warning');
    } else {
        manualBtn.classList.remove('visible');
        addLog('Ateş Modu: OTONOM (AUTO) seçildi.', 'info');
    }
}

function manualFire() {
    if (!checkSystemRunning()) return;

    // Atışa yasak bölge kontrolü
    if (isInFireRestrictedZone()) {
        addLog('⛔ ATIŞ ENGELLENDİ! Atışa yasak bölgedesiniz.', 'error');
        return;
    }

    // Backend'e gönder
    if (window.backend && typeof window.backend.manual_fire === 'function') {
        window.backend.manual_fire();
    }
    addLog('🚀 MANUEL ATIŞ KOMUTU GÖNDERİLDİ!', 'error');
    fire(); // Re-use main fire logic
}

function validateCheckboxSelection() {
    const checkboxes = document.querySelectorAll('.target-checkbox');
    const checkedCount = Array.from(checkboxes).filter(c => c.checked).length;

    if (checkedCount > 5) {
        addLog('⚠️ Maksimum 5 hedef tipi seçebilirsiniz!', 'warning');
        return false;
    }
    if (checkedCount < 1) {
        addLog('⚠️ En az 1 hedef tipi seçmelisiniz!', 'warning');
        return false;
    }
    return true;
}

function saveTargetSettings() {
    if (!validateCheckboxSelection()) return;

    // Backend'e hedef kurallarını gönder
    const targets = [
        { type: 'BALON', chk: 'chkBalon', min: 'minBalon', max: 'maxBalon' },
        { type: 'BALISTIK', chk: 'chkBalistik', min: 'minBalistik', max: 'maxBalistik' },
        { type: 'HELIKOPTER', chk: 'chkHelikopter', min: 'minHelikopter', max: 'maxHelikopter' },
        { type: 'SAVAS_UCAGI', chk: 'chkSavasUcagi', min: 'minSavasUcagi', max: 'maxSavasUcagi' },
        { type: 'DRONE', chk: 'chkDrone', min: 'minDrone', max: 'maxDrone' }
    ];

    targets.forEach(t => {
        const enabled = document.getElementById(t.chk).checked;
        const minVal = parseFloat(document.getElementById(t.min).value);
        const maxVal = parseFloat(document.getElementById(t.max).value);

        if (window.backend) {
            if (typeof window.backend.set_stage3_target_enabled === 'function') {
                window.backend.set_stage3_target_enabled(t.type, enabled);
            }
            if (typeof window.backend.update_stage3_rule === 'function') {
                window.backend.update_stage3_rule(t.type, minVal, maxVal);
            }
        }
    });

    const saveBtn = document.querySelector('.save-settings-btn');
    const originalText = saveBtn.textContent;
    saveBtn.textContent = '✅ KAYDEDİLDİ';
    saveBtn.style.background = 'var(--color-success)';

    addLog('💾 Hedef ayarları kaydedildi', 'success');

    setTimeout(() => {
        saveBtn.textContent = originalText;
        saveBtn.style.background = '';
    }, 2000);
}

// HUD Güncelleme Fonksiyonları (Backend'den veri geldiğinde kullanılacak)
function updateHUD(data) {
    if (data.distance !== undefined) {
        // TF02 Pro LiDAR — geçersiz/bağlantı yok: 0 veya negatif
        const distValue = parseFloat(data.distance);
        let displayText = '';

        if (distValue <= 0) {
            displayText = 'LiDAR YOK';
            document.getElementById('hudDistance').textContent = 'LiDAR Yok';
            document.getElementById('headerDistance').textContent = displayText;
            document.getElementById('headerDistance').style.color = 'var(--color-critical)';
        } else {
            displayText = distValue.toFixed(2) + ' m';
            document.getElementById('hudDistance').textContent = distValue.toFixed(1) + 'm';
            document.getElementById('headerDistance').textContent = displayText;
            // Renk kodlama (şartname mesafe aralıklarına göre):
            // < 5m  → Çok yakın / angajman dışı → Kırmızı
            // 5-15m → Angajman penceresi         → Yeşil
            // > 15m → Çok uzak / angajman dışı  → Sarı
            if (distValue < 5.0) {
                document.getElementById('headerDistance').style.color = 'var(--color-critical)';
            } else if (distValue <= 15.0) {
                document.getElementById('headerDistance').style.color = 'var(--neon-green)';
            } else {
                document.getElementById('headerDistance').style.color = 'var(--color-warning)';
            }
        }
    }
    if (data.target !== undefined) {
        document.getElementById('hudTarget').textContent = data.target;
    }
    if (data.pan !== undefined) {
        document.getElementById('hudPan').textContent = data.pan + '°';
    }
    if (data.tilt !== undefined) {
        document.getElementById('hudTilt').textContent = data.tilt + '°';
    }
    if (data.direction !== undefined) {
        document.getElementById('hudDirection').textContent = data.direction;
    }
    if (data.speed !== undefined) {
        document.getElementById('hudSpeed').textContent = data.speed + ' km/h';
    }
}

function clearHUD() {
    document.getElementById('hudDistance').textContent = '-';
    document.getElementById('hudTarget').textContent = '-';
    document.getElementById('hudPan').textContent = '-';
    document.getElementById('hudTilt').textContent = '-';
    document.getElementById('hudDirection').textContent = '-';
    document.getElementById('hudSpeed').textContent = '-';
}

// Kamera aktiflik kontrolü
function setCameraActive(active) {
    cameraActive = active;
    const cameraFeed = document.querySelector('.camera-feed');

    if (active) {
        cameraFeed.classList.add('camera-active');
        addLog('📷 Kamera bağlantısı sağlandı', 'success');
    } else {
        cameraFeed.classList.remove('camera-active');
        clearHUD();
        addLog('📷 Kamera bağlantısı kesildi', 'warning');
    }
}

function cycleRound() {
    currentRound = (currentRound % 4) + 1; // Cycles 1 -> 2 -> 3 -> 4 -> 1
    /*
    document.getElementById('roundValue').textContent = currentRound;
    */
    // Visual feedback
    addLog(`Tur değiştirildi: ${currentRound}`, 'info');
}

function updateScore(points) {
    // Removed score animation logic as score element is gone
    /*
    const scoreElement = document.getElementById('scoreValue');
    if(!scoreElement) return;

    const targetScore = score + points; // Hedeflenen puan

    // Basit animasyonlu artış
    const interval = setInterval(() => {
        if (score < targetScore) {
            score += Math.ceil((targetScore - score) / 5); // Kademeli artış
            if (score > targetScore) score = targetScore;
            scoreElement.textContent = score;
        } else {
            clearInterval(interval);
            // Puan artış efekti
            scoreElement.style.transform = 'scale(1.2)';
            scoreElement.style.textShadow = '0 0 15px var(--color-success)';
            setTimeout(() => {
                scoreElement.style.transform = 'scale(1)';
                scoreElement.style.textShadow = 'none';
            }, 300);
        }
    }, 30);
    */
    score += points; // Just update internal variable
}

// Fire action
function fire() {
    // camera bar'daki yeni ateş butonuna animasyon ver
    const fireBtn = document.getElementById('camFireBtn') || document.querySelector('.fire-btn');

    if (fireBtn) {
        fireBtn.style.transform = 'scale(0.95)';
        fireBtn.style.boxShadow = '0 0 40px rgba(255, 59, 59, 0.9)';
        setTimeout(() => {
            fireBtn.style.transform = '';
            fireBtn.style.boxShadow = '';
        }, 200);
    }


    // Logic for Hit and Score
    const selectedCard = document.querySelector('.target-card.selected');

    if (selectedCard) {
        const targetName = selectedCard.querySelector('.target-name').textContent.toUpperCase();
        const distanceText = selectedCard.querySelector('.detail-value').textContent;
        const distance = parseFloat(distanceText);
        const stage = stages[currentStageIndex];

        let totalPoints = 0;

        if (stage === 'A1') {
            // A1 Puanlama: Yakın (5m): 5, Orta (10m): 10, Uzun (15m): 20
            if (distance <= 5) totalPoints = 5;
            else if (distance <= 10) totalPoints = 10;
            else totalPoints = 20;

            addLog(`🎯 A1 İMHA: ${targetName} (${distance}m) -> +${totalPoints} Puan`, 'success');
        }
        else if (stage === 'A2') {
            // A2 Puanlama: 1 hedef: 5, 2 hedef: 15, 3 hedef: 30 (tur başına toplam)
            // NOT: Tur başına biriktirmeli bir mantık
            if (typeof hitsInRound === 'undefined') window.hitsInRound = 0;
            window.hitsInRound++;

            if (window.hitsInRound === 1) totalPoints = 5;
            else if (window.hitsInRound === 2) totalPoints = 10; // 5 + 10 = 15 total
            else if (window.hitsInRound === 3) totalPoints = 15; // 15 + 15 = 30 total
            else totalPoints = 5; // Extra targets?

            addLog(`🎯 A2 İMHA: Tur ${currentRound}, Hedef #${window.hitsInRound} -> +${totalPoints} Puan`, 'success');
        }
        else if (stage === 'A3') {
            // A3 Puanlama
            if (targetName.includes('SAVAS_UCAGI')) totalPoints = 30;
            else if (targetName.includes('HELIKOPTER') || targetName.includes('BALISTIK')) totalPoints = 15;
            else totalPoints = 10;

            addLog(`🎯 A3 İMHA: ${targetName} -> +${totalPoints} Puan`, 'success');
        }

        updateScore(totalPoints);

        // Visual feedback on selected target box in camera
        // Since we don't have a direct link between list and camera boxes in this prototype yet, 
        // we'll flash all 'selected' boxes or the generic center.
        const visualTarget = document.querySelector('.target-box.selected');
        if (visualTarget) {
            visualTarget.style.border = '2px solid #fff';
            visualTarget.style.backgroundColor = 'rgba(255, 255, 255, 0.5)';
            setTimeout(() => {
                visualTarget.style.border = '';
                visualTarget.style.backgroundColor = '';
            }, 200);
        }

    } else {
        addLog('ATEŞ BAŞARISIZ! (Hedef Kilitlenmedi)', 'warning');
    }
}

// Next target selection
let currentTargetIndex = 0;
function nextTarget() {
    const targets = document.querySelectorAll('.target-card');
    currentTargetIndex = (currentTargetIndex + 1) % targets.length;
    selectTarget(targets[currentTargetIndex]);
    addLog(`Sonraki hedefe geçildi (${currentTargetIndex + 1}/${targets.length})`, 'info');
}

// System Start/Stop Toggle


function toggleSystem() {
    systemRunning = !systemRunning;
    const btn = document.getElementById('startStopBtn');
    const appContainer = document.querySelector('.app-container');
    const connectionDot = document.getElementById('connectionDot');
    const connectionText = document.getElementById('connectionText');

    if (systemRunning) {
        // Start system
        btn.classList.remove('stopped');
        btn.classList.add('running');
        btn.innerHTML = 'ACİL<br>DURDUR';
        appContainer.classList.remove('system-stopped');

        // Bağlantı durumunu güncelle - Yeşil
        connectionDot.classList.remove('disconnected');
        connectionDot.classList.add('connected');
        connectionText.textContent = 'Bağlı';

        // Footer güncelle
        const footerStatus = document.getElementById('footerFireStatus');
        if (footerStatus) {
            footerStatus.className = 'footer-fire-status ready';
            footerStatus.textContent = 'SİSTEM ÇALIŞIYOR';
        }

        addLog('✅ Sistem başlatıldı', 'success');
    } else {
        // Stop system
        btn.classList.remove('running');
        btn.classList.add('stopped');
        btn.innerHTML = 'SİSTEMİ<br>BAŞLAT';
        appContainer.classList.add('system-stopped');

        // Bağlantı durumunu güncelle - Kırmızı
        connectionDot.classList.remove('connected');
        connectionDot.classList.add('disconnected');
        connectionText.textContent = 'Bağlantı Sorunu';

        // Footer güncelle
        const footerStatus = document.getElementById('footerFireStatus');
        if (footerStatus) {
            footerStatus.className = 'footer-fire-status standby';
            footerStatus.textContent = 'SİSTEM DURDURULDU';
        }

        addLog('⛔ Sistem durduruldu', 'error');
    }
}



// Simulate moving targets
function animateTargets() {
    const targets = document.querySelectorAll('.target-box');
    targets.forEach((target, index) => {
        const currentLeft = parseFloat(target.style.left);
        const movement = Math.sin(Date.now() / 1000 + index) * 0.1;
        // Subtle movement simulation
    });
}

// Accordion Toggle
function toggleAccordion(header) {
    if (!systemRunning) return; // Sistem kapalıyken çalışmaz

    const item = header.parentElement;
    const isActive = item.classList.contains('active');
    const sidePanel = document.querySelector('.side-panel');
    const backBtn = document.querySelector('.panel-back-btn');
    const activeTitleSpan = backBtn.querySelector('.panel-active-title');

    // Deactivate all first
    document.querySelectorAll('.accordion-item').forEach(el => el.classList.remove('active'));

    if (!isActive) {
        // Activate the clicked item
        item.classList.add('active');

        // Enable Focus Mode (Expand Full Height)
        sidePanel.classList.add('expanded-mode');

        // Show Back Button with Title
        const title = header.querySelector('.accordion-title').innerText;
        activeTitleSpan.textContent = " - " + title;
        backBtn.classList.add('visible');

        addLog(`📂 Menü Açıldı: ${title.replace(/[^a-zA-ZğüşıöçĞÜŞİÖÇ ]/g, '').trim()}`, 'info');
    } else {
        // If clicking an already active item? 
        // In Focus Mode, maybe we ignore double click or it just stays open.
        // Or maybe we treat it as close? Let's treat as stay open for now or reset?
        // Standard behavior: clicking header again usually collapses.
        resetPanel();
    }
}

// Reset Panel (Back to List View)
function resetPanel() {
    const sidePanel = document.querySelector('.side-panel');
    const backBtn = document.querySelector('.panel-back-btn');

    // Disable Focus Mode
    sidePanel.classList.remove('expanded-mode');
    backBtn.classList.remove('visible');

    // Collapse all items? Or keep separate state?
    document.querySelectorAll('.accordion-item').forEach(el => el.classList.remove('active'));

    addLog('🔙 Menü kapatıldı (Genel Görünüm)', 'info');
}

// [REMOVED: animateTargets setInterval - fonksiyon içi hesaplama boştu, gereksiz 20fps CPU kullanımı]

// ============================================
// MOVEMENT CONTROL FUNCTIONS
// ============================================


function updatePan(value) {
    panAngle = parseInt(value);
    document.getElementById('panValue').textContent = panAngle + '°';
    document.getElementById('sliderPan').value = panAngle;
    document.getElementById('spinboxPan').value = panAngle;
    // addLog kaldırıldı: sürekli hareket sırasında log spam yapıyordu
}

function updateTilt(value) {
    tiltAngle = parseInt(value);
    document.getElementById('tiltValue').textContent = tiltAngle + '°';
    document.getElementById('sliderTilt').value = tiltAngle;
    document.getElementById('spinboxTilt').value = tiltAngle;
    // addLog kaldırıldı: sürekli hareket sırasında log spam yapıyordu
}

function moveUp() {
    tiltAngle = Math.min(tiltAngle + 5, 90);
    updateTilt(tiltAngle);
    addLog('Yukarı hareket', 'info');
}

function moveDown() {
    tiltAngle = Math.max(tiltAngle - 5, -45);
    updateTilt(tiltAngle);
    addLog('Aşağı hareket', 'info');
}

function moveLeft() {
    panAngle = Math.max(panAngle - 5, -180);
    updatePan(panAngle);
    addLog('Sola hareket', 'info');
}

function moveRight() {
    panAngle = Math.min(panAngle + 5, 180);
    updatePan(panAngle);
    addLog('Sağa hareket', 'info');
}

function centerPosition() {
    panAngle = 0;
    tiltAngle = 0;
    updatePan(0);
    updateTilt(0);
    addLog('Merkez pozisyona gidiliyor (0°, 0°)', 'success');
}

function stopMovement() {
    addLog('Hareket durduruldu', 'warning');
}

// ============================================
// FIRE CONTROL FUNCTIONS
// ============================================


function fireWeapon() {
    // 0. ATIŞA YASAK BÖLGE KONTROLÜ (EN ÖNCELİKLİ)
    if (isInFireRestrictedZone()) {
        addLog('⛔ ATIŞ ENGELLENDİ! Atışa yasak bölgedesiniz.', 'error');
        return;
    }

    // 1. Otonom moddayken manuel ateşleme kontrolü
    const modeVal = document.getElementById('systemModeDisplay') || document.getElementById('fireModeValue');
    if (modeVal && modeVal.textContent === 'OTONOM') {
        addLog('⚠️ Otonom mod aktif! Manuel ateş yetkisi sınırlandırıldı.', 'error');
        return;
    }

    // 2. Emniyet (Armed) kontrolü
    if (!isArmed) {
        addLog('⚠️ Sistem emniyet modunda! Önce sistemi atışa hazır hale getirin.', 'warning');
        return;
    }

    // 3. Mühimmat kontrolü
    if (ammoCount <= 0) {
        addLog('⛔ Mühimmat yok!', 'error');
        return;
    }

    isFiring = true;
    ammoCount--;

    // Increment Destroyed Counter Logic (null-safe)
    const counterEl = document.getElementById('destroyedCounter');
    if (counterEl) {
        let currentCount = parseInt(counterEl.textContent) || 0;
        counterEl.textContent = currentCount + 1;
    }

    updateFireStatus();
    addLog('🔥 ATEŞ!', 'error');

    // Visual feedback - camera bar fire button'a animasyon ver
    const btn = document.getElementById('camFireBtn') || document.getElementById('btnFire');
    if (btn) {
        btn.style.transform = 'scale(0.95)';
        setTimeout(() => {
            btn.style.transform = '';
            isFiring = false;
            updateFireStatus();
        }, 200);
    } else {
        setTimeout(() => { isFiring = false; updateFireStatus(); }, 200);
    }

}

// ============================================
// USER REQUESTS: NEW FUNCTIONS
// ============================================

// Maintenance Timer Logic
let maintenanceInterval = null;
let maintenanceSeconds = 0; // Starts at 00:00

function toggleMaintenanceTimer() {
    const btn = document.getElementById('btnStartMaintenance');
    const timerEl = document.getElementById('maintenanceTimer');

    if (maintenanceInterval) {
        // Stop it
        clearInterval(maintenanceInterval);
        maintenanceInterval = null;
        btn.textContent = 'DEVAM ET';
        addLog('Bakım sayacı durduruldu.', 'warning');
    } else {
        // Start it
        btn.textContent = 'DURDUR';
        addLog('Bakım sayacı başlatıldı.', 'success');

        maintenanceInterval = setInterval(() => {
            maintenanceSeconds++;
            const mins = Math.floor(maintenanceSeconds / 60);
            const secs = maintenanceSeconds % 60;
            timerEl.textContent = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
        }, 1000);
    }
}

// Save Min Distance Logic
function saveMinDistance() {
    const val = parseFloat(document.getElementById('minFireDistance').value);

    // Backend'e gönder
    if (window.backend && typeof window.backend.set_min_fire_distance === 'function') {
        window.backend.set_min_fire_distance(val);
    }

    addLog(`💾 Min Atış Mesafesi (${val}m) kaydedildi.`, 'success');

    // Visual feedback on button
    const btn = document.querySelector('.btn-mini-save');
    const originalText = btn.innerHTML;
    btn.innerHTML = '✅';
    setTimeout(() => {
        btn.innerHTML = originalText;
    }, 1500);
}

// ============================================
// YASAK BÖLGE KAYDETME FONKSİYONLARI
// ============================================

function saveMovementRestriction() {
    const settings = {
        active: document.getElementById('chkMoveRestrictionActive').checked,
        minPan: parseFloat(document.getElementById('moveRestMinPan').value),
        maxPan: parseFloat(document.getElementById('moveRestMaxPan').value),
        minTilt: parseFloat(document.getElementById('moveRestMinTilt').value),
        maxTilt: parseFloat(document.getElementById('moveRestMaxTilt').value)
    };

    if (window.backend && typeof window.backend.set_movement_restriction === 'function') {
        window.backend.set_movement_restriction(JSON.stringify(settings));
    }

    addLog(`🚫 Harekete Yasak Bölge ${settings.active ? 'AKTİF' : 'PASİF'} — Pan: ${settings.minPan}° / ${settings.maxPan}°, Tilt: ${settings.minTilt}° / ${settings.maxTilt}°`, settings.active ? 'warning' : 'info');

    // Görsel geri bildirim
    const btn = event.target;
    const originalText = btn.textContent;
    btn.textContent = '✅ KAYDEDİLDİ';
    btn.style.background = 'var(--color-success)';
    setTimeout(() => {
        btn.textContent = originalText;
        btn.style.background = '';
    }, 1500);
}

function saveFireRestriction() {
    const settings = {
        active: document.getElementById('chkFireRestrictionActive').checked,
        minPan: parseFloat(document.getElementById('fireRestMinPan').value),
        maxPan: parseFloat(document.getElementById('fireRestMaxPan').value),
        minTilt: parseFloat(document.getElementById('fireRestMinTilt').value),
        maxTilt: parseFloat(document.getElementById('fireRestMaxTilt').value)
    };

    if (window.backend && typeof window.backend.set_fire_restriction === 'function') {
        window.backend.set_fire_restriction(JSON.stringify(settings));
    }

    addLog(`🎯 Atışa Yasak Bölge ${settings.active ? 'AKTİF' : 'PASİF'} — Pan: ${settings.minPan}° / ${settings.maxPan}°, Tilt: ${settings.minTilt}° / ${settings.maxTilt}°`, settings.active ? 'warning' : 'info');

    // Görsel geri bildirim
    const btn = event.target;
    const originalText = btn.textContent;
    btn.textContent = '✅ KAYDEDİLDİ';
    btn.style.background = 'var(--color-success)';
    setTimeout(() => {
        btn.textContent = originalText;
        btn.style.background = '';
    }, 1500);
}

// [REMOVED: Sahte joystick simülasyonu - gerçek bağlantı gamepadconnected eventi ile algılanıyor]

function moveDirection(dir) {
    if (!checkSystemRunning()) return;

    const moveStep = 5;
    let azSpeed = 0;
    let elSpeed = 0;

    switch (dir) {
        case 'up': elSpeed = -1.0; break;         // TERS ÇEVRİLDİ
        case 'down': elSpeed = 1.0; break;        // TERS ÇEVRİLDİ
        case 'left': azSpeed = -1.0; break;
        case 'right': azSpeed = 1.0; break;
        case 'up-left': azSpeed = -0.7; elSpeed = -0.7; break;  // TERS
        case 'up-right': azSpeed = 0.7; elSpeed = -0.7; break;   // TERS
        case 'down-left': azSpeed = -0.7; elSpeed = 0.7; break;  // TERS
        case 'down-right': azSpeed = 0.7; elSpeed = 0.7; break;  // TERS
    }

    // Send to backend
    if (window.backend && typeof window.backend.move_manual === 'function') {
        window.backend.move_manual(azSpeed, elSpeed);
    }

    addLog(`Yön butonu tıklandı: ${dir} (Az: ${azSpeed}, El: ${elSpeed})`, 'info');
}


function stopFire() {
    isFiring = false;
    if (window.backend && typeof window.backend.stop_fire === 'function') {
        window.backend.stop_fire();
    }
    addLog('⚠️ Ateş kesildi!', 'warning');
    updateFireStatus(false);
}

function armSystem() {
    isArmed = true;
    updateFireStatus();
    addLog('✅ Sistem ARMED - Ateşe hazır', 'success');
}

function disarmSystem() {
    isArmed = false;
    isFiring = false;
    updateFireStatus();
    addLog('🔒 Sistem DISARMED - Güvenli', 'info');
}

function updateFireStatus() {
    // Ateş durumu - camera bar'daki buton
    const fireStatus = document.getElementById('lblFireStatus');
    const armStatus = document.getElementById('lblArmStatus');
    const ammoStatus = document.getElementById('lblAmmoStatus');
    const armBtn = document.getElementById('armToggleBtn');
    const footerStatus = document.getElementById('footerFireStatus');

    // --- Ateş Durumu ---
    if (fireStatus) {
        if (isFiring) {
            fireStatus.textContent = 'ATEŞLENİYOR';
        } else if (isArmed) {
            fireStatus.textContent = 'HAZIR';
        } else {
            fireStatus.textContent = 'EMNİYET';
        }
    }

    // --- Emniyet Durumu ---
    if (armStatus) {
        armStatus.textContent = isArmed ? 'ATIŞA HAZIR' : 'EMNİYET';
        // cam-arm-btn class güncelle
        if (armBtn) {
            if (isArmed) {
                armBtn.classList.add('armed');
                const lbl = armBtn.querySelector('.cam-info-label');
                if (lbl) lbl.textContent = '🔓 EMNİYET';
            } else {
                armBtn.classList.remove('armed');
                const lbl = armBtn.querySelector('.cam-info-label');
                if (lbl) lbl.textContent = '🔒 EMNİYET';
            }
        }
    }

    // --- Ammo ---
    if (ammoStatus) ammoStatus.textContent = `${ammoCount} / ${maxAmmo}`;

    // --- Footer (varsa) ---
    if (footerStatus) {
        if (isFiring) {
            footerStatus.textContent = 'ATEŞ EDİLİYOR';
            footerStatus.className = 'footer-fire-status firing';
        } else if (isArmed) {
            footerStatus.textContent = 'SİSTEM HAZIR';
            footerStatus.className = 'footer-fire-status ready';
        } else {
            footerStatus.textContent = 'SİSTEM DURDU';
            footerStatus.className = 'footer-fire-status stopped';
        }
    }
}


// ============================================
// VIDEO AND TELEMETRY UPDATE FUNCTIONS (Called by Python Backend)
// ============================================

// Track camera state to avoid log spam
let cameraWasActive = false;

// MJPEG Stream başlatma — Python backend'den çağrılır
window.startMJPEGStream = function (port) {
    const container = document.querySelector('.camera-feed');
    if (!container) return;

    let img = document.getElementById('videoFrame');
    if (!img) {
        img = document.createElement('img');
        img.id = 'videoFrame';
        img.style.cssText = 'position:absolute; inset:0; width:100%; height:100%; object-fit:cover; z-index:1; pointer-events:none; will-change:transform; transform:translateZ(0);';
        container.prepend(img);
    }

    // MJPEG stream URL — tarayıcı native olarak sürekli günceller
    const streamUrl = 'http://127.0.0.1:' + port + '/video_feed';
    img.src = streamUrl;

    img.onloadstart = function () {
        if (!cameraWasActive) {
            setCameraActiveInternal(true);
            cameraWasActive = true;
        }
    };

    // İlk frame yüklendiğinde de aktif olarak işaretle
    img.onload = function () {
        if (!cameraWasActive) {
            setCameraActiveInternal(true);
            cameraWasActive = true;
        }
    };

    img.onerror = function () {
        // Stream bağlantı hatası — 2 saniye sonra tekrar dene
        console.warn('[MJPEG] Stream bağlantı hatası, yeniden deneniyor...');
        setTimeout(function () {
            img.src = streamUrl + '?retry=' + Date.now();
        }, 2000);
    };

    console.log('[MJPEG] Stream başlatıldı: ' + streamUrl);
    addLog('📡 MJPEG video stream bağlandı', 'success');
};

// Backward compat: updateVideoFrame artık kullanılmıyor, ama çağrılırsa sessizce yok say
window.updateVideoFrame = function () { };

// Internal camera active (no log spam)
function setCameraActiveInternal(active) {
    cameraActive = active;
    const cameraFeed = document.querySelector('.camera-feed');
    if (active) {
        cameraFeed.classList.add('camera-active');
        addLog('📷 Kamera bağlantısı sağlandı', 'success');
    } else {
        cameraFeed.classList.remove('camera-active');
        clearHUD();
        addLog('📷 Kamera bağlantısı kesildi', 'warning');
        cameraWasActive = false;
    }
}

// Function to update telemetry (pan, tilt, distance) from backend
// Track fire restricted zone state to avoid log spam
let _wasInFireRestrictedZone = false;

window.updateTelemetry = function (az, el, dist) {
    updateHUD({
        pan: az.toFixed(1),
        tilt: el.toFixed(1),
        distance: dist.toFixed(1)
    });
    panAngle = az;
    tiltAngle = el;

    // Atışa yasak bölge kontrolü
    checkFireRestrictedZone(az, el);
};

/**
 * Frontend tarafında atışa yasak bölge kontrolü.
 * UI'daki fire restriction ayarlarını okur ve mevcut açıya göre uyarı gösterir.
 */
function checkFireRestrictedZone(az, el) {
    const overlay = document.getElementById('fireRestrictedOverlay');
    const detail = document.getElementById('fireRestrictedDetail');
    if (!overlay) return;

    // Checkbox aktif mi kontrol et
    const chk = document.getElementById('chkFireRestrictionActive');
    if (!chk || !chk.checked) {
        // Yasak bölge pasif — uyarıyı kaldır
        overlay.classList.remove('active');
        if (_wasInFireRestrictedZone) {
            _wasInFireRestrictedZone = false;
        }
        return;
    }

    // UI'dan sınır değerlerini oku
    const minPan = parseFloat(document.getElementById('fireRestMinPan').value) || -30;
    const maxPan = parseFloat(document.getElementById('fireRestMaxPan').value) || 30;
    const minTilt = parseFloat(document.getElementById('fireRestMinTilt').value) || -5;
    const maxTilt = parseFloat(document.getElementById('fireRestMaxTilt').value) || 30;

    // Backend mantığı ile aynı: izin verilen aralık dışındaysa yasak
    const isRestricted = (az < minPan || az > maxPan || el < minTilt || el > maxTilt);

    if (isRestricted) {
        overlay.classList.add('active');
        if (detail) {
            detail.textContent = `Az: ${az.toFixed(1)}° | El: ${el.toFixed(1)}°`;
        }
        // İlk girişte log bas (spam'i önlemek için)
        if (!_wasInFireRestrictedZone) {
            _wasInFireRestrictedZone = true;
            addLog(`⛔ ATIŞA YASAK BÖLGE! Az: ${az.toFixed(1)}°, El: ${el.toFixed(1)}°`, 'error');
        }
    } else {
        overlay.classList.remove('active');
        if (_wasInFireRestrictedZone) {
            _wasInFireRestrictedZone = false;
            addLog(`✅ Atışa yasak bölgeden çıkıldı. Az: ${az.toFixed(1)}°, El: ${el.toFixed(1)}°`, 'success');
        }
    }
}

/**
 * Mevcut açı atışa yasak bölgede mi? (Tüm ateş fonksiyonları tarafından kullanılır)
 * Backend ile aynı mantık: izin verilen aralık dışı = yasak
 */
function isInFireRestrictedZone() {
    const chk = document.getElementById('chkFireRestrictionActive');
    if (!chk || !chk.checked) return false;

    const minPan = parseFloat(document.getElementById('fireRestMinPan').value) || -30;
    const maxPan = parseFloat(document.getElementById('fireRestMaxPan').value) || 30;
    const minTilt = parseFloat(document.getElementById('fireRestMinTilt').value) || -5;
    const maxTilt = parseFloat(document.getElementById('fireRestMaxTilt').value) || 30;

    const az = panAngle;
    const el = tiltAngle;

    return (az < minPan || az > maxPan || el < minTilt || el > maxTilt);
}


// Function to Draw YOLO Detections overlay using Canvas 2D AND Update Side Panel List
let clearCanvasTimeout; // Temizleme sayacı
let _prevDetectionKey = ''; // Son frame'in hedef kimlik anahtarı (DOM diff için)

// Function to Draw YOLO Detections overlay using Canvas 2D AND Update Side Panel List
window.updateDetections = function (detections) {
    // 1. Yeni veri geldi, sayacı durdur!
    clearTimeout(clearCanvasTimeout);

    // 2. Çizim İşlemleri (Canvas — her frame yeniden çizilir, sorun yok)
    let canvas = document.getElementById('detectionCanvas');
    if (!canvas) {
        const cameraFeed = document.querySelector('.camera-feed');
        if (cameraFeed) {
            canvas = document.createElement('canvas');
            canvas.id = 'detectionCanvas';
            canvas.style.cssText = 'position:absolute; inset:0; width:100%; height:100%; pointer-events:none; z-index:2;';
            cameraFeed.appendChild(canvas);
        }
    }

    if (canvas) {
        const rect = canvas.getBoundingClientRect();
        const dpr = window.devicePixelRatio || 1;
        const targetW = Math.round(rect.width * dpr);
        const targetH = Math.round(rect.height * dpr);

        if (canvas.width !== targetW || canvas.height !== targetH) {
            canvas.width = targetW;
            canvas.height = targetH;
        }

        const ctx = canvas.getContext('2d');
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

        // Ekranı her halükarda temizle
        ctx.clearRect(0, 0, rect.width, rect.height);

        // Sadece liste doluysa çizime başla
        if (detections && detections.length > 0) {
            const cw = rect.width;
            const ch = rect.height;

            detections.forEach(det => {
                const [nx1, ny1, nx2, ny2] = det.bbox;

                const x = nx1 * cw;
                const y = ny1 * ch;
                const w = (nx2 - nx1) * cw;
                const h = (ny2 - ny1) * ch;

                let color = '#FFFF00';
                let shadowColor = 'rgba(255,255,0,0.5)';
                if (det.class_name === 'SAVAS_UCAGI' || det.class_name === 'HELIKOPTER') {
                    color = '#FF3B3B';
                    shadowColor = 'rgba(255,59,59,0.5)';
                } else if (det.class_name === 'ALLY_PLANE') {
                    color = '#00FF00';
                    shadowColor = 'rgba(0,255,0,0.5)';
                }

                ctx.strokeStyle = color;
                ctx.lineWidth = 2;
                ctx.shadowColor = shadowColor;
                ctx.shadowBlur = 10;
                ctx.strokeRect(x, y, w, h);
                ctx.shadowBlur = 0;

                const trackIdText = det.id >= 0 ? 'ID:' + det.id + ' ' : '';
                const labelText = trackIdText + det.class_name + ' (' + (det.confidence * 100).toFixed(0) + '%)';

                ctx.font = 'bold 11px Arial';
                const textWidth = ctx.measureText(labelText).width;
                const labelH = 16;
                const labelX = x;
                const labelY = y - labelH;

                ctx.fillStyle = color;
                ctx.fillRect(labelX, labelY, textWidth + 12, labelH);

                ctx.fillStyle = '#000000';
                ctx.fillText(labelText, labelX + 6, labelY + 12);
            });
        }
    }

    // 3. Yan Paneli AKILLI Güncelleme (DOM Diff — blinking yok)
    // Hedef listesi sadece hedef ID'leri değiştiğinde yeniden oluşturulur.
    // Aynı hedefler görünüyorsa sadece güven skoru metni güncellenir (DOM yıkılmaz).
    const targetListContent = document.querySelector('.target-list-content');
    if (targetListContent) {
        const currentCount = (detections && detections.length) ? detections.length : 0;

        const badge = document.getElementById('targetCountBadge');
        if (badge) badge.textContent = currentCount;

        // Hedef kimlik anahtarı oluştur (ID + sınıf listesi)
        const newKey = detections && detections.length > 0
            ? detections.map(d => (d.id >= 0 ? d.id : 'u') + '_' + d.class_name).join('|')
            : '';

        if (newKey !== _prevDetectionKey) {
            // Hedef listesi YAPISI değişti → DOM'u yeniden oluştur
            _prevDetectionKey = newKey;
            targetListContent.innerHTML = '';

            if (currentCount === 0) {
                targetListContent.innerHTML = '<div style="padding:10px; color:#666; text-align:center;">Hedef yok.</div>';
            } else {
                detections.forEach(det => {
                    const card = document.createElement('div');
                    let isEnemy = (det.class_name !== 'ALLY_PLANE' && det.class_name !== 'UNKNOWN');
                    let isFriend = (det.class_name === 'ALLY_PLANE');

                    let icon = '🎯';
                    if (det.class_name === 'ALLY_PLANE') icon = '🔵';
                    else if (det.class_name === 'UNKNOWN') icon = '❓';
                    else if (det.class_name === 'SAVAS_UCAGI') icon = '✈️';
                    else if (det.class_name === 'HELIKOPTER') icon = '🚁';
                    else if (det.class_name === 'BALISTIK') icon = '🚀';
                    else if (det.class_name === 'BALON') icon = '🎈';
                    else icon = '🛩️';

                    card.className = `target-card ${isEnemy ? 'enemy' : (isFriend ? 'friendly' : '')}`;
                    card.setAttribute('data-det-id', det.id >= 0 ? det.id : 'u');
                    card.onclick = function () { selectTargetWithBackend(det.id || 0); };

                    card.innerHTML = `
                                <div class="target-card-header">
                                    <div class="target-type">
                                        <span class="target-icon">${icon}</span>
                                        <span class="target-name">${det.class_name}</span>
                                    </div>
                                    <span class="target-badge ${isEnemy ? 'enemy' : (isFriend ? 'friendly' : '')}">${isEnemy ? 'DÜŞMAN' : (isFriend ? 'DOST' : 'BİLİNMİYOR')}</span>
                                </div>
                                <div class="target-card-details">
                                    <div class="target-detail">
                                        <span class="detail-label">Güven</span>
                                        <span class="detail-value det-conf">%${(det.confidence * 100).toFixed(0)}</span>
                                    </div>
                                    <div class="target-detail">
                                        <span class="detail-label">ID</span>
                                        <span class="detail-value">#${det.id >= 0 ? det.id : '-'}</span>
                                    </div>
                                </div>
                            `;
                    targetListContent.appendChild(card);
                });
            }
        } else if (currentCount > 0) {
            // Aynı hedefler — sadece güven skorlarını güncelle (DOM yıkılmaz, blinking yok)
            const confElements = targetListContent.querySelectorAll('.det-conf');
            detections.forEach((det, i) => {
                if (confElements[i]) {
                    const newConf = '%' + (det.confidence * 100).toFixed(0);
                    if (confElements[i].textContent !== newConf) {
                        confElements[i].textContent = newConf;
                    }
                }
            });
        }
    }

    // 4. ZAMANLAYICI (TIMEOUT): Eğer 500ms yeni veri gelmezse ekranı zorla temizle!
    clearCanvasTimeout = setTimeout(() => {
        _prevDetectionKey = ''; // DOM cache'i sıfırla
        let currentCanvas = document.getElementById('detectionCanvas');
        if (currentCanvas) {
            const ctx = currentCanvas.getContext('2d');
            ctx.clearRect(0, 0, currentCanvas.width, currentCanvas.height);
        }

        const sidePanel = document.querySelector('.target-list-content');
        if (sidePanel) {
            sidePanel.innerHTML = '<div style="padding:10px; color:#666; text-align:center;">Hedef yok.</div>';
        }
        const badgeElement = document.getElementById('targetCountBadge');
        if (badgeElement) badgeElement.textContent = '0';

    }, 500);
};

// ============================================
// QWEBCHANNEL BACKEND INTEGRATION
// ============================================

function toggleSystemWithBackend() {
    if (window.backend && typeof window.backend.toggle_system === 'function') {
        window.backend.toggle_system(!systemRunning);
    }
    toggleSystem();
}

function toggleModeWithBackend(button) {
    if (window.backend && typeof window.backend.set_mode === 'function') {
        toggleMode(button);
        const isManual = button.classList.contains('active');
        window.backend.set_mode(isManual ? 'MANUAL' : 'AUTONOMOUS');
    } else {
        toggleMode(button);
    }
}

// --- ADDED MISSING BINDINGS ---
function selectTargetWithBackend(targetId) {
    if (window.backend && typeof window.backend.select_target === 'function') {
        window.backend.select_target(targetId);
    }
    // UI visual selection logic if exists
    // selectTarget(targetId); // Assuming UI logic handles this or waits for backend confirmation
}

function fireWeaponWithBackend() {
    // Call the existing fireWeapon which is already patched to call backend
    if (!checkSystemRunning()) return;

    // Atışa yasak bölge kontrolü — backend'e komut bile göndermiyoruz
    if (isInFireRestrictedZone()) {
        addLog('⛔ ATIŞ ENGELLENDİ! Atışa yasak bölgedesiniz.', 'error');
        return;
    }

    fireWeapon();
    if (window.backend && typeof window.backend.fire === 'function') {
        window.backend.fire();
    }
    // Force update
    updateFireStatus(true);
}

function armSystemWithBackend() {
    if (window.backend && typeof window.backend.arm === 'function') {
        window.backend.arm();
    }
    armSystem(); // update UI
}

function disarmSystemWithBackend() {
    if (window.backend && typeof window.backend.disarm === 'function') {
        window.backend.disarm();
    }
    disarmSystem(); // update UI
}

// Overwrite movement functions to use backend
const originalMoveUp = moveUp;
moveUp = function () {
    if (window.backend && typeof window.backend.move_manual === 'function') {
        // Klavye ile uyumlu: Yukarı = +1.0
        window.backend.move_manual(0.0, 1.0);
    }
    originalMoveUp();
}

const originalMoveDown = moveDown;
moveDown = function () {
    if (window.backend && typeof window.backend.move_manual === 'function') {
        // Klavye ile uyumlu: Aşağı = -1.0
        window.backend.move_manual(0.0, -1.0);
    }
    originalMoveDown();
}

const originalMoveLeft = moveLeft;
moveLeft = function () {
    if (window.backend && typeof window.backend.move_manual === 'function') {
        window.backend.move_manual(-1.0, 0.0);
    }
    originalMoveLeft();
}

const originalMoveRight = moveRight;
moveRight = function () {
    if (window.backend && typeof window.backend.move_manual === 'function') {
        window.backend.move_manual(1.0, 0.0);
    }
    originalMoveRight();
}

// Fire Integration
const originalFireWeapon = fireWeapon;
fireWeapon = function () {
    if (window.backend && typeof window.backend.fire === 'function') {
        window.backend.fire();
    }
    originalFireWeapon();
}

// Center Position Integration
const originalCenterPosition = centerPosition;
centerPosition = function () {
    if (window.backend && typeof window.backend.stop_manual_move === 'function') {
        window.backend.stop_manual_move();
    }
    originalCenterPosition();
}

// Arm/Disarm Integration
const originalArmSystem = armSystem;
armSystem = function () {
    if (window.backend && typeof window.backend.arm === 'function') {
        window.backend.arm();
    }
    originalArmSystem();
}

const originalDisarmSystem = disarmSystem;
disarmSystem = function () {
    if (window.backend && typeof window.backend.disarm === 'function') {
        window.backend.disarm();
    }
    originalDisarmSystem();
}

/* ============================================
   FULLSCREEN SCALING LOGIC (REMOVED)
   CSS artık 100vw/100vh kullanıyor, JS scale gerekmez.
   ============================================ */