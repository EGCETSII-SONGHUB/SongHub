// Shared by the CSV Dropzone, the ZIP import and the GitHub import (#182).
window.songApplyValidatedCsv = function (response) {
    const filenameField = document.getElementById('song_temp_filename');
    const fileInput = document.getElementById('song_file_input');
    const preview = document.getElementById('song-dropzone-preview');
    if (filenameField) filenameField.value = response.filename || '';
    if (fileInput) fileInput.removeAttribute('required');
    if (preview) {
        const summary = response.summary || {};
        const avgStreams = Math.round(Number(summary.average_streams || summary.average_stream || 0));
        document.getElementById('song-preview-filename').textContent = response.filename || '';
        document.getElementById('song-preview-rows').textContent = String(response.rows || 0);
        document.getElementById('song-preview-artists').textContent = String(summary.number_of_artists || 0);
        document.getElementById('song-preview-streams').textContent = avgStreams.toLocaleString();
        preview.style.display = 'block';
    }
};

if (document.getElementById('songUploadDropzone') && typeof Dropzone !== 'undefined') {
    Dropzone.options.songUploadDropzone = {
        url: '/songdataset/file/upload',
        paramName: 'file',
        maxFiles: 1,
        maxFilesize: 50,
        acceptedFiles: '.csv,text/csv',
        init: function () {
            const dz = this;
            const alerts = document.getElementById('song-upload-alerts');
            const preview = document.getElementById('song-dropzone-preview');
            const filenameField = document.getElementById('song_temp_filename');
            const fileInput = document.getElementById('song_file_input');
            const clearBtn = document.getElementById('song-clear-csv');

            const showError = (msg) => {
                if (!alerts) return;
                alerts.textContent = msg;
                alerts.style.display = 'block';
            };

            const hideError = () => {
                if (!alerts) return;
                alerts.textContent = '';
                alerts.style.display = 'none';
            };

            this.on('success', function (file, response) {
                hideError();
                window.songApplyValidatedCsv(response);
            });

            this.on('success', function (file, response) {
                hideError();
                if (filenameField) filenameField.value = response.filename || '';
                if (fileInput) fileInput.removeAttribute('required');
                if (preview) {
                    const summary = response.summary || {};
                    const avgStreams = Math.round(Number(summary.average_streams || summary.average_stream || 0));
                    document.getElementById('song-preview-filename').textContent = response.filename || '';
                    document.getElementById('song-preview-rows').textContent = String(response.rows || 0);
                    document.getElementById('song-preview-artists').textContent = String(summary.number_of_artists || 0);
                    document.getElementById('song-preview-streams').textContent = avgStreams.toLocaleString();
                    preview.style.display = 'block';
                }
            });

            this.on('error', function (file, message) {
                if (filenameField) filenameField.value = '';
                if (fileInput) fileInput.setAttribute('required', 'required');
                if (preview) preview.style.display = 'none';
                const text = typeof message === 'string'
                    ? message
                    : (message && message.message) || 'Invalid CSV file';
                showError(text);
                this.removeFile(file);
            });

            if (clearBtn) {
                clearBtn.addEventListener('click', function () {
                    const currentName = filenameField ? filenameField.value : '';
                    dz.removeAllFiles(true);
                    if (filenameField) filenameField.value = '';
                    if (fileInput) fileInput.setAttribute('required', 'required');
                    if (preview) preview.style.display = 'none';
                    if (currentName) {
                        fetch('/songdataset/file/delete', {
                            method: 'POST',
                            headers: {'Content-Type': 'application/json'},
                            body: JSON.stringify({file: currentName}),
                        });
                    }
                });
            }
        }
    };
}

document.addEventListener('DOMContentLoaded', () => {
    const addAuthorBtn = document.getElementById('song-add-author');
    const authorsContainer = document.getElementById('song-authors-container');
    if (addAuthorBtn && authorsContainer) {
        let authorIdx = 0;
        addAuthorBtn.addEventListener('click', () => {
            const idx = authorIdx++;
            const block = document.createElement('div');
            block.className = 'row border rounded p-2 mb-2 bg-light';
            block.innerHTML = `
                <div class="col-md-4 mb-2">
                    <label class="form-label">Name *</label>
                    <input type="text" class="form-control" name="authors-${idx}-name" required>
                </div>
                <div class="col-md-4 mb-2">
                    <label class="form-label">Affiliation</label>
                    <input type="text" class="form-control" name="authors-${idx}-affiliation">
                </div>
                <div class="col-md-4 mb-2">
                    <label class="form-label">ORCID</label>
                    <input type="text" class="form-control" name="authors-${idx}-orcid" placeholder="0000-0000-0000-0000">
                </div>
                <div class="col-12">
                    <button type="button" class="btn btn-outline-danger btn-sm song-remove-author">Remove author</button>
                </div>
            `;
            block.querySelector('.song-remove-author').addEventListener('click', () => block.remove());
            authorsContainer.appendChild(block);
        });
    }
});


document.addEventListener('DOMContentLoaded', () => {
    const zipButton = document.getElementById('song-zip-import-btn');
    const zipInput = document.getElementById('song_zip_input');
    const importAlerts = document.getElementById('song-import-alerts');
    if (!zipButton || !zipInput) return;

    const showZipError = (msg) => {
        if (!importAlerts) return;
        importAlerts.textContent = msg;
        importAlerts.style.display = 'block';
    };

    const hideZipError = () => {
        if (!importAlerts) return;
        importAlerts.textContent = '';
        importAlerts.style.display = 'none';
    };

    zipButton.addEventListener('click', async () => {
        const file = zipInput.files[0];
        if (!file) {
            showZipError('Choose a .zip file first');
            return;
        }
        const formData = new FormData();
        formData.append('file', file);
        zipButton.disabled = true;
        hideZipError();
        try {
            const response = await fetch('/songdataset/import/zip', {method: 'POST', body: formData});
            const data = await response.json().catch(() => ({}));
            if (!response.ok) {
                showZipError(data.message || 'Could not import the ZIP file');
                return;
            }
            window.songApplyValidatedCsv(data);
            zipInput.value = '';
        } catch (error) {
            showZipError('Could not reach the server');
        } finally {
            zipButton.disabled = false;
        }
    });
});


// ---#182 GitHub import (AV) ---------------------------------------------
document.addEventListener('DOMContentLoaded', () => {
    const githubButton = document.getElementById('song-github-import-btn');
    const githubInput = document.getElementById('song_github_url');
    const importAlerts = document.getElementById('song-import-alerts');
    if (!githubButton || !githubInput) return;

    const showGithubError = (msg) => {
        if (!importAlerts) return;
        importAlerts.textContent = msg;
        importAlerts.style.display = 'block';
    };

    const hideGithubError = () => {
        if (!importAlerts) return;
        importAlerts.textContent = '';
        importAlerts.style.display = 'none';
    };

    githubButton.addEventListener('click', async () => {
        const url = githubInput.value.trim();
        if (!url) {
            showGithubError('Paste a GitHub URL first');
            return;
        }
        githubButton.disabled = true;
        hideGithubError();
        try {
            const response = await fetch('/songdataset/import/github', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({url}),
            });
            const data = await response.json().catch(() => ({}));
            if (!response.ok) {
                showGithubError(data.message || 'Could not import the CSV from GitHub');
                return;
            }
            window.songApplyValidatedCsv(data);
            githubInput.value = '';
        } catch (error) {
            showGithubError('Could not reach the server');
        } finally {
            githubButton.disabled = false;
        }
    });
});