document.addEventListener('DOMContentLoaded', () => {
    let token = localStorage.getItem('access_token');
    let currentUser = null;
    let selectedFiles = [];

    const loginModal = document.getElementById('login-modal');
    const loginForm = document.getElementById('login-form');
    const loginError = document.getElementById('login-error');
    const appContainer = document.getElementById('app-container');
    const btnLogout = document.getElementById('btn-logout');

    const navItems = document.querySelectorAll('.nav-item');
    const tabContents = document.querySelectorAll('.tab-content');

    const dropzone = document.getElementById('dropzone');
    const fileInput = document.getElementById('file-input');
    const fileListPreview = document.getElementById('file-list-preview');
    const btnStartAudit = document.getElementById('btn-start-audit');
    const chatMessages = document.getElementById('chat-messages');
    const reportActionButtons = document.getElementById('report-action-buttons');
    const btnDownloadDocx = document.getElementById('btn-download-docx');
    const btnDownloadXlsx = document.getElementById('btn-download-xlsx');
    const statusBadge = document.getElementById('status-badge');

    // Init App
    if (token) {
        fetchCurrentUser();
    } else {
        showLogin();
    }

    // Login Handle
    loginForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        loginError.textContent = '';
        const formData = new FormData();
        formData.append('username', document.getElementById('username').value);
        formData.append('password', document.getElementById('password').value);

        try {
            const res = await fetch('/api/users/login', {
                method: 'POST',
                body: formData
            });

            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || 'Ошибка авторизации');
            }

            const data = await res.json();
            token = data.access_token;
            localStorage.setItem('access_token', token);
            await fetchCurrentUser();
        } catch (err) {
            loginError.textContent = err.message;
        }
    });

    btnLogout.addEventListener('click', () => {
        localStorage.removeItem('access_token');
        token = null;
        currentUser = null;
        showLogin();
    });

    async function fetchCurrentUser() {
        try {
            const res = await fetch('/api/users/me', {
                headers: { 'Authorization': `Bearer ${token}` }
            });

            if (!res.ok) throw new Error('Сессия истекла');

            currentUser = await res.json();
            document.getElementById('current-username').textContent = currentUser.username;
            document.getElementById('current-role').textContent = currentUser.role === 'admin' ? 'Администратор' : 'Инженер';

            if (currentUser.role === 'admin') {
                document.querySelectorAll('.admin-only').forEach(el => el.classList.remove('hidden'));
            } else {
                document.querySelectorAll('.admin-only').forEach(el => el.classList.add('hidden'));
            }

            showApp();
            loadNTDTable();
            loadHistoryTable();
            if (currentUser.role === 'admin') loadUsersTable();

        } catch (err) {
            localStorage.removeItem('access_token');
            showLogin();
        }
    }

    function showLogin() {
        loginModal.classList.remove('hidden');
        appContainer.classList.add('hidden');
    }

    function showApp() {
        loginModal.classList.add('hidden');
        appContainer.classList.remove('hidden');
    }

    // Tab Navigation
    navItems.forEach(item => {
        item.addEventListener('click', () => {
            const targetTab = item.getAttribute('data-tab');
            navItems.forEach(n => n.classList.remove('active'));
            tabContents.forEach(t => t.classList.remove('active'));

            item.classList.add('active');
            document.getElementById(targetTab).classList.add('active');
        });
    });

    // File Drop & Select
    dropzone.addEventListener('click', () => fileInput.click());
    dropzone.addEventListener('dragover', (e) => { e.preventDefault(); dropzone.style.borderColor = '#2563eb'; });
    dropzone.addEventListener('dragleave', () => { dropzone.style.borderColor = '#334155'; });
    dropzone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropzone.style.borderColor = '#334155';
        handleFiles(e.dataTransfer.files);
    });

    fileInput.addEventListener('change', (e) => {
        handleFiles(e.target.files);
    });

    function handleFiles(files) {
        for (let file of files) {
            selectedFiles.push(file);
        }
        renderFilePreview();
    }

    function renderFilePreview() {
        fileListPreview.innerHTML = '';
        selectedFiles.forEach((f, idx) => {
            const item = document.createElement('div');
            item.className = 'file-item';
            item.innerHTML = `
                <span><i class="fa-solid fa-file"></i> ${f.name} (${(f.size/1024).toFixed(1)} КБ)</span>
                <button class="btn-icon" data-idx="${idx}"><i class="fa-solid fa-xmark"></i></button>
            `;
            item.querySelector('button').addEventListener('click', (e) => {
                e.stopPropagation();
                selectedFiles.splice(idx, 1);
                renderFilePreview();
            });
            fileListPreview.appendChild(item);
        });
    }

    // Run Audit
    btnStartAudit.addEventListener('click', async () => {
        if (selectedFiles.length === 0) {
            alert('Пожалуйста, загрузите хотя бы один исходный файл для проведения проверки.');
            return;
        }

        const mode = document.getElementById('select-mode').value;
        const ai_model = document.getElementById('select-model').value;

        btnStartAudit.disabled = true;
        btnStartAudit.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Выполняется инженерная проверка...';
        statusBadge.textContent = 'Обработка и аудит...';
        statusBadge.className = 'badge badge-warning';
        reportActionButtons.classList.add('hidden');

        appendChatMessage('robot', '<strong>Система аудита:</strong> Приняты исходные файлы. Начинаю автоматическую инженерную проверку согласно НТД РФ...');

        const formData = new FormData();
        selectedFiles.forEach(f => formData.append('files', f));
        formData.append('mode', mode);
        formData.append('ai_model', ai_model);

        try {
            const res = await fetch('/api/audit/run', {
                method: 'POST',
                headers: { 'Authorization': `Bearer ${token}` },
                body: formData
            });

            if (!res.ok) throw new Error('Ошибка при выполнении проверки');

            const data = await res.json();

            // Display live logs in dialog window
            data.logs.forEach(l => {
                const statusIcon = l.status === 'ВЫПОЛНЕНО' ? 'fa-check text-success' : 'fa-triangle-exclamation text-warning';
                appendChatMessage('robot', `<strong>Проверка: ${l.check_name}</strong><br>Статус: [${l.status}] - ${l.reason}`);
            });

            // Summary message
            let summaryMsg = `<strong>Экспертное заключение (ИИ Режим: ${data.mode}):</strong><br><br>${data.summary.replace(/\n/g, '<br>')}`;
            appendChatMessage('robot', summaryMsg);

            btnDownloadDocx.href = data.docx_url;
            btnDownloadXlsx.href = data.xlsx_url;
            reportActionButtons.classList.remove('hidden');

            statusBadge.textContent = 'Завершено';
            statusBadge.className = 'badge badge-success';
            loadHistoryTable();

        } catch (err) {
            appendChatMessage('robot', `<span style="color:var(--danger)"><strong>Ошибка:</strong> ${err.message}</span>`);
            statusBadge.textContent = 'Ошибка';
            statusBadge.className = 'badge badge-danger';
        } finally {
            btnStartAudit.disabled = false;
            btnStartAudit.innerHTML = '<i class="fa-solid fa-play"></i> Запустить инженерную проверку';
        }
    });

    function appendChatMessage(sender, text) {
        const msgDiv = document.createElement('div');
        msgDiv.className = `msg ${sender}-msg`;
        msgDiv.innerHTML = `
            <div class="msg-avatar"><i class="fa-solid fa-${sender === 'robot' ? 'robot' : 'user'}"></i></div>
            <div class="msg-body">${text}</div>
        `;
        chatMessages.appendChild(msgDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    // NTD Table Functions
    async function loadNTDTable() {
        try {
            const res = await fetch('/api/ntd', {
                headers: { 'Authorization': `Bearer ${token}` }
            });
            const docs = await res.json();
            const tbody = document.querySelector('#table-ntd tbody');
            tbody.innerHTML = '';

            docs.forEach(doc => {
                const tr = document.createElement('tr');
                const statusBadgeClass = doc.status === 'Активен' ? 'badge-success' : 'badge-danger';
                tr.innerHTML = `
                    <td><strong>${doc.code}</strong></td>
                    <td>${doc.title}</td>
                    <td>${doc.category}</td>
                    <td><span class="badge ${statusBadgeClass}">${doc.status}</span></td>
                    <td>${new Date(doc.last_verified).toLocaleDateString('ru-RU')}</td>
                    <td>
                        <button class="btn-icon btn-verify-ntd" data-id="${doc.id}" title="Проверить актуальность"><i class="fa-solid fa-rotate"></i></button>
                        ${currentUser.role === 'admin' ? `<button class="btn-icon btn-del-ntd" data-id="${doc.id}" title="Удалить"><i class="fa-solid fa-trash"></i></button>` : ''}
                    </td>
                `;

                tr.querySelector('.btn-verify-ntd').addEventListener('click', async () => {
                    await fetch(`/api/ntd/${doc.id}/verify-status`, { method: 'POST', headers: { 'Authorization': `Bearer ${token}` } });
                    loadNTDTable();
                });

                if (currentUser.role === 'admin') {
                    tr.querySelector('.btn-del-ntd').addEventListener('click', async () => {
                        if (confirm('Удалить документ из базы НТД?')) {
                            await fetch(`/api/ntd/${doc.id}`, { method: 'DELETE', headers: { 'Authorization': `Bearer ${token}` } });
                            loadNTDTable();
                        }
                    });
                }

                tbody.appendChild(tr);
            });
        } catch (err) {}
    }

    // Add NTD Modal/Prompt handler
    const btnAddNtd = document.getElementById('btn-add-ntd');
    if (btnAddNtd) {
        btnAddNtd.addEventListener('click', async () => {
            const code = prompt('Шифр НТД (например, СП 6.13130.2021):');
            if (!code) return;
            const title = prompt('Наименование документа:');
            const category = prompt('Категория (Электроснабжение, Пожарные системы, Сети связи и т.д.):', 'Электроснабжение');

            if (code && title) {
                await fetch('/api/ntd', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
                    body: JSON.stringify({ code, title, category: category || 'Общие', status: 'Активен' })
                });
                loadNTDTable();
            }
        });
    }

    // History Table Functions
    async function loadHistoryTable() {
        try {
            const res = await fetch('/api/audit/history', {
                headers: { 'Authorization': `Bearer ${token}` }
            });
            const tasks = await res.json();
            const tbody = document.querySelector('#table-history tbody');
            tbody.innerHTML = '';

            tasks.forEach(task => {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td>#${task.id}</td>
                    <td>${new Date(task.created_at).toLocaleString('ru-RU')}</td>
                    <td><span class="badge badge-info">${task.mode}</span></td>
                    <td>${(task.input_files || []).join(', ')}</td>
                    <td><span class="badge badge-success">${task.status}</span></td>
                    <td>
                        <a href="/api/audit/report/${task.id}/download/docx" class="btn btn-outline-docx btn-sm"><i class="fa-solid fa-file-word"></i> DOC</a>
                        <a href="/api/audit/report/${task.id}/download/xlsx" class="btn btn-outline-xlsx btn-sm"><i class="fa-solid fa-file-excel"></i> XLS</a>
                    </td>
                    <td>
                        <button class="btn-icon btn-del-task" data-id="${task.id}" title="Удалить"><i class="fa-solid fa-trash"></i></button>
                    </td>
                `;

                tr.querySelector('.btn-del-task').addEventListener('click', async () => {
                    if (confirm(`Удалить проверку #${task.id}?`)) {
                        await fetch(`/api/audit/task/${task.id}`, { method: 'DELETE', headers: { 'Authorization': `Bearer ${token}` } });
                        loadHistoryTable();
                    }
                });

                tbody.appendChild(tr);
            });
        } catch (err) {}
    }

    // Users Table Admin Functions
    async function loadUsersTable() {
        try {
            const res = await fetch('/api/users', {
                headers: { 'Authorization': `Bearer ${token}` }
            });
            const users = await res.json();
            const tbody = document.querySelector('#table-users tbody');
            tbody.innerHTML = '';

            users.forEach(u => {
                const tr = document.createElement('tr');
                const statusBadge = u.is_active ? '<span class="badge badge-success">Активен</span>' : '<span class="badge badge-danger">Заблокирован</span>';
                tr.innerHTML = `
                    <td>${u.id}</td>
                    <td><strong>${u.username}</strong></td>
                    <td>${u.role}</td>
                    <td>${statusBadge}</td>
                    <td>${new Date(u.created_at).toLocaleDateString('ru-RU')}</td>
                    <td>
                        <button class="btn-icon btn-toggle-user" data-id="${u.id}" title="${u.is_active ? 'Заблокировать' : 'Разблокировать'}"><i class="fa-solid fa-${u.is_active ? 'lock' : 'lock-open'}"></i></button>
                        <button class="btn-icon btn-pwd-user" data-id="${u.id}" title="Сменить пароль"><i class="fa-solid fa-key"></i></button>
                        ${u.username !== 'admin' ? `<button class="btn-icon btn-del-user" data-id="${u.id}" title="Удалить"><i class="fa-solid fa-trash"></i></button>` : ''}
                    </td>
                `;

                tr.querySelector('.btn-toggle-user').addEventListener('click', async () => {
                    await fetch(`/api/users/${u.id}`, {
                        method: 'PUT',
                        headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
                        body: JSON.stringify({ is_active: !u.is_active })
                    });
                    loadUsersTable();
                });

                tr.querySelector('.btn-pwd-user').addEventListener('click', async () => {
                    const newPwd = prompt(`Новый пароль для ${u.username}:`);
                    if (newPwd) {
                        await fetch(`/api/users/${u.id}`, {
                            method: 'PUT',
                            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
                            body: JSON.stringify({ password: newPwd })
                        });
                        alert('Пароль успешно обновлен');
                    }
                });

                if (u.username !== 'admin') {
                    tr.querySelector('.btn-del-user').addEventListener('click', async () => {
                        if (confirm(`Удалить пользователя ${u.username}?`)) {
                            await fetch(`/api/users/${u.id}`, { method: 'DELETE', headers: { 'Authorization': `Bearer ${token}` } });
                            loadUsersTable();
                        }
                    });
                }

                tbody.appendChild(tr);
            });
        } catch (err) {}
    }

    const btnAddUser = document.getElementById('btn-add-user');
    if (btnAddUser) {
        btnAddUser.addEventListener('click', async () => {
            const username = prompt('Логин нового пользователя:');
            if (!username) return;
            const password = prompt('Пароль:');
            if (!password) return;
            const role = prompt('Роль (user или admin):', 'user');

            if (username && password) {
                const res = await fetch('/api/users', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
                    body: JSON.stringify({ username, password, role: role || 'user' })
                });

                if (res.ok) {
                    loadUsersTable();
                } else {
                    const err = await res.json();
                    alert(err.detail || 'Ошибка создания пользователя');
                }
            }
        });
    }
});
