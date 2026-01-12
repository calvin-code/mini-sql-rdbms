/**
 * Mini SQL RDBMS - Frontend JavaScript
 * Handles SQL execution, results display, and user interactions
 */

// Document Ready
document.addEventListener('DOMContentLoaded', function() {
    setupEventListeners();
    setupKeyboardShortcuts();
});

// Setup Event Listeners
function setupEventListeners() {
    const executeBtn = document.getElementById('executeBtn');
    const clearBtn = document.getElementById('clearBtn');
    const historyBtn = document.getElementById('historyBtn');

    if (executeBtn) {
        executeBtn.addEventListener('click', executeSql);
    }
    if (clearBtn) {
        clearBtn.addEventListener('click', clearConsole);
    }
    if (historyBtn) {
        historyBtn.addEventListener('click', showQueryHistory);
    }
}

// Keyboard Shortcuts
function setupKeyboardShortcuts() {
    document.addEventListener('keydown', function(e) {
        // Ctrl/Cmd + Enter to execute
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
            e.preventDefault();
            executeSql();
        }
    });
}

// Execute SQL Query
async function executeSql() {
    const sqlInput = document.getElementById('sqlInput');
    const sql = sqlInput.value.trim();

    if (!sql) {
        showNotification('Please enter a SQL query', 'warning');
        return;
    }

    const btn = document.getElementById('executeBtn');
    const originalHtml = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Executing...';

    try {
        const response = await fetch('/execute', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ sql: sql })
        });

        const data = await response.json();

        btn.disabled = false;
        btn.innerHTML = originalHtml;

        if (data.success) {
            // Save to history
            saveToHistory(sql);

            if (data.columns && Array.isArray(data.data)) {
                displayTable(data.columns, data.data);
            } else if (data.message) {
                showNotification(data.message, 'success');
            } else {
                showNotification('Query executed successfully', 'success');
            }
        } else {
            showNotification(data.error || 'Unknown error', 'danger');
        }
    } catch (error) {
        btn.disabled = false;
        btn.innerHTML = originalHtml;
        showNotification('Error: ' + error.message, 'danger');
    }
}

// Display Results Table
function displayTable(columns, rows) {
    const container = document.getElementById('resultsContainer');

    let html = `<div class="card border-0 shadow-sm mt-4">
        <div class="card-header bg-success text-white fw-bold">
            <i class="fas fa-table me-2"></i>Results (${rows.length} rows)
        </div>
        <div class="table-responsive">
            <table class="table table-striped table-hover mb-0">
                <thead class="table-light">
                    <tr>`;

    columns.forEach(col => {
        html += `<th class="fw-bold">${escapeHtml(col)}</th>`;
    });

    html += `</tr></thead><tbody>`;

    if (rows.length === 0) {
        html += `<tr><td colspan="${columns.length}" class="text-center text-muted py-3">No rows found</td></tr>`;
    } else {
        rows.forEach(row => {
            html += '<tr>';
            columns.forEach(col => {
                const value = row[col];
                const displayValue = value === null || value === undefined
                    ? '<span class="badge bg-secondary">NULL</span>'
                    : escapeHtml(String(value));
                html += `<td>${displayValue}</td>`;
            });
            html += '</tr>';
        });
    }

    html += `</tbody></table></div></div>`;
    container.innerHTML = html;
}

// Show Notification
function showNotification(message, type = 'info') {
    const container = document.getElementById('resultsContainer');
    const icons = {
        'success': 'fa-check-circle',
        'danger': 'fa-exclamation-circle',
        'warning': 'fa-exclamation-triangle',
        'info': 'fa-info-circle'
    };

    const html = `<div class="alert alert-${type} alert-dismissible fade show d-flex align-items-center" role="alert">
        <i class="fas ${icons[type]} me-2"></i>
        <div>${escapeHtml(message)}</div>
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    </div>`;

    container.innerHTML = html;
}

// Clear Console
function clearConsole() {
    document.getElementById('sqlInput').value = '';
    document.getElementById('resultsContainer').innerHTML = '';
    document.getElementById('sqlInput').focus();
}

// Escape HTML
function escapeHtml(text) {
    const map = {
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#039;'
    };
    return text.replace(/[&<>"']/g, m => map[m]);
}

// Query History
let queryHistory = JSON.parse(localStorage.getItem('sqlHistory')) || [];

function saveToHistory(sql) {
    if (!queryHistory.includes(sql)) {
        queryHistory.unshift(sql);
        queryHistory = queryHistory.slice(0, 20); // Keep last 20 queries
        localStorage.setItem('sqlHistory', JSON.stringify(queryHistory));
    }
}

function showQueryHistory() {
    if (queryHistory.length === 0) {
        showNotification('No query history', 'info');
        return;
    }

    let html = `<div class="card border-0 shadow-sm mt-4">
        <div class="card-header bg-info text-white fw-bold">
            <i class="fas fa-history me-2"></i>Query History
        </div>
        <div class="list-group list-group-flush">`;

    queryHistory.forEach((query, index) => {
        html += `<button class="list-group-item list-group-item-action text-start" onclick="loadFromHistory('${escapeForJs(query)}')">
            <small class="text-muted">Query ${index + 1}:</small><br>
            <code style="font-size: 0.85rem;">${escapeHtml(query.substring(0, 80))}${query.length > 80 ? '...' : ''}</code>
        </button>`;
    });

    html += `</div></div>`;
    document.getElementById('resultsContainer').innerHTML = html;
}

function loadFromHistory(query) {
    document.getElementById('sqlInput').value = query;
    document.getElementById('sqlInput').focus();
}

function escapeForJs(text) {
    return text.replace(/'/g, "\\'").replace(/"/g, '\\"');
}

// Show Databases
async function showDatabases() {
    try {
        const response = await fetch('/execute', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ sql: 'SHOW DATABASES' })
        });
        const data = await response.json();
        if (data.success) {
            const dbs = data.data.map(d => d.Database || Object.values(d)[0]).join(', ');
            showNotification(`Databases: ${dbs || 'None'}`, 'info');
        } else {
            showNotification(data.error || 'Could not fetch databases', 'danger');
        }
    } catch (error) {
        showNotification('Error: ' + error.message, 'danger');
    }
}

// Show Tables
async function showTables() {
    try {
        const response = await fetch('/execute', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ sql: 'SHOW TABLES' })
        });
        const data = await response.json();
        if (data.success) {
            const tables = data.data.map(t => t.Table || Object.values(t)[0]).join(', ');
            showNotification(`Tables: ${tables || 'None'}`, 'info');
        } else {
            showNotification(data.error || 'Could not fetch tables', 'danger');
        }
    } catch (error) {
        showNotification('Error: ' + error.message, 'danger');
    }
}

// Utility: Format Bytes
function formatBytes(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}
        for (const col of columns) {
            const value = row[col];
            html += `<td>${escapeHtml(value !== null && value !== undefined ? value : '')}</td>`;
        }
        html += '</tr>';
    }

    html += '</tbody></table></div>';
    resultsContainer.innerHTML = html;
}

function clearConsole() {
    document.getElementById("sqlInput").value = '';
    document.getElementById("resultsContainer").innerHTML = '';
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
