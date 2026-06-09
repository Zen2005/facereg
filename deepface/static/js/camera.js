function setupCamera() {
    const video = document.getElementById('video');
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        showStatus('Webcam access is not supported by your browser.', true);
        return;
    }

    navigator.mediaDevices.getUserMedia({ video: true })
        .then(stream => {
            video.srcObject = stream;
        })
        .catch(error => {
            showStatus('Unable to access webcam: ' + error.message, true);
        });
}

function delay(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

async function captureFrames(count = 3, delayMs = 250) {
    const frames = [];
    const video = document.getElementById('video');
    const canvas = document.getElementById('canvas');
    const context = canvas.getContext('2d');

    for (let i = 0; i < count; i++) {
        context.drawImage(video, 0, 0, canvas.width, canvas.height);
        frames.push(canvas.toDataURL('image/jpeg'));
        if (i < count - 1) {
            await delay(delayMs);
        }
    }

    return frames;
}

async function captureAndSend(url, extra = {}) {
    const button = document.getElementById('captureButton');
    button.disabled = true;
    showStatus('Capturing multiple frames, please stay still...', false);

    const frames = await captureFrames();
    const formData = new FormData();
    frames.forEach(frame => formData.append('frames[]', frame));

    if (extra.name) {
        formData.append('name', extra.name);
    }

    showStatus('Sending frames to server...', false);

    fetch(url, {
        method: 'POST',
        body: formData,
    })
        .then(response => response.json())
        .then(data => {
            showStatus(data.message, !data.success);
        })
        .catch(error => {
            showStatus('Error: ' + error.message, true);
        })
        .finally(() => {
            button.disabled = false;
        });
}

function showStatus(message, isError) {
    const status = document.getElementById('status');
    status.textContent = message;
    status.style.color = isError ? '#b00020' : '#006600';
}
